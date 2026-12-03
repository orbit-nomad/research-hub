from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
from html.parser import HTMLParser
import http.client
import ipaddress
import json
import os
from queue import Empty, Queue
import re
import socket
from threading import BoundedSemaphore, Event, Thread, Timer
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPHandler, HTTPSHandler, HTTPRedirectHandler, ProxyHandler, Request, build_opener
import zlib

from .config import http_url


class OfflineError(OSError):
    pass


class FetchError(OSError):
    pass


class SizeLimitError(FetchError):
    pass


class ParsedItems(list):
    def __init__(self, rows=(), *, skipped=0):
        super().__init__(rows)
        self.skipped = skipped


_runtime = ContextVar("network runtime", default=(False, None))
_dns_slots = BoundedSemaphore(8)
UA = "ResearchHub/1.0 (+https://github.com/orbit-nomad/research-hub)"
_CREDENTIAL_HEADERS = {"authorization", "proxy-authorization", "cookie", "x-api-key", "api-key",
                       "zotero-api-key", "x-goog-api-key", "destination"}


def configure(cfg):
    _runtime.set((cfg.offline, cfg.http_timeout))


def is_offline():
    return _runtime.get()[0] or os.environ.get("RH_OFFLINE") == "1"


def origin(url):
    if not http_url(url):
        raise FetchError("Invalid HTTP(S) URL")
    parsed = urlsplit(url)
    return parsed.scheme, parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80)


def _remaining(deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("Outbound request timed out")
    return remaining


def _resolve(host, port, deadline):
    if not _dns_slots.acquire(timeout=_remaining(deadline)):
        raise TimeoutError("Outbound DNS lookup timed out")
    result = Queue(maxsize=1)

    def resolve():
        try:
            result.put(socket.getaddrinfo(host, port, type=socket.SOCK_STREAM))
        except OSError as exc:
            result.put(exc)
        finally:
            _dns_slots.release()

    try:
        Thread(target=resolve, daemon=True).start()
    except BaseException:
        _dns_slots.release()
        raise
    try:
        addresses = result.get(timeout=_remaining(deadline))
    except Empty:
        raise TimeoutError("Outbound DNS lookup timed out") from None
    if isinstance(addresses, OSError):
        raise addresses
    return addresses


def _connect_to(host, port, deadline, allow_private, source_address=None):
    results = _resolve(host, port, deadline)
    addresses = []
    for family, kind, protocol, _, address in results:
        ip = ipaddress.ip_address(address[0].split("%")[0])
        ip = getattr(ip, "ipv4_mapped", None) or ip
        if allow_private or ip.is_global and not ip.is_multicast:
            addresses.append((family, kind, protocol, address))
    if not addresses:
        raise FetchError("Outbound address is not public")
    error = None
    for index, (family, kind, protocol, address) in enumerate(addresses):
        sock = socket.socket(family, kind, protocol)
        try:
            remaining = _remaining(deadline)
            sock.settimeout(min(2., remaining) if index + 1 < len(addresses) else remaining)
            if source_address:
                sock.bind(source_address)
            sock.connect(address)
            sock.settimeout(_remaining(deadline))
            return sock
        except OSError as exc:
            error = exc
            sock.close()
    raise error


class _Redirect(HTTPRedirectHandler):
    max_redirections = 5
    max_repeats = 2

    def __init__(self, credentialed, redirect_origin):
        self.credentialed = credentialed
        self.redirect_origin = redirect_origin

    def redirect_request(self, request, fp, code, msg, headers, newurl):
        destination = origin(newurl)
        if self.redirect_origin and destination != self.redirect_origin:
            raise FetchError("Redirect left the configured origin")
        if self.credentialed:
            raise FetchError("Redirect refused for credentialed request")
        next_request = super().redirect_request(request, fp, code, msg, headers, newurl)
        if next_request and origin(request.full_url) != destination:
            for header in ("If-none-match", "If-modified-since"):
                next_request.remove_header(header)
        return next_request

    def http_error_302(self, req, fp, code, msg, headers):
        try:
            target = headers.get("Location") or headers.get("URI")
            if not target:
                return None
            new_url = urljoin(req.full_url, target)
            redirected = self.redirect_request(req, fp, code, msg, headers, new_url)
            if not redirected:
                return None
            visited = redirected.redirect_dict = getattr(req, "redirect_dict", {})
            if (sum(visited.values()) >= self.max_redirections or
                    visited.get(new_url, 0) >= self.max_repeats):
                raise FetchError("Too many outbound redirects")
            visited[new_url] = visited.get(new_url, 0) + 1
        finally:
            fp.close()
        return self.parent.open(redirected, timeout=req.timeout)

    http_error_301 = http_error_303 = http_error_307 = http_error_308 = http_error_302


def _stop_socket(sock):
    try:
        sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass


def _opener(deadline, credentialed, trusted_origin, redirect_origin, timers, sockets):
    def connection_factory(base, scheme):
        class Connection(base):
            def __init__(self, host, **kwargs):
                super().__init__(host, **kwargs)
                configured = (scheme, self.host.lower(), self.port) == trusted_origin
                self._create_connection = lambda address, timeout=None, source_address=None: _connect_to(
                    address[0], address[1], deadline, configured, source_address)

            def connect(self):
                super().connect()
                sockets.append(self.sock)
                try:
                    timer = Timer(_remaining(deadline), _stop_socket, (self.sock,))
                    timer.daemon = True
                    timers.append(timer)
                    timer.start()
                except BaseException:
                    self.close()
                    raise

        return Connection

    class HTTP(HTTPHandler):
        def http_open(self, req):
            return self.do_open(connection_factory(http.client.HTTPConnection, "http"), req)

    class HTTPS(HTTPSHandler):
        def https_open(self, req):
            return self.do_open(connection_factory(http.client.HTTPSConnection, "https"), req,
                                context=self._context, check_hostname=self._check_hostname)

    return build_opener(ProxyHandler({}), _Redirect(credentialed, redirect_origin), HTTP(), HTTPS())


@dataclass
class Response:
    status: int
    headers: object
    body: bytes
    url: str

    def text(self):
        charset = (self.headers.get_content_charset() if hasattr(self.headers, "get_content_charset") else None)
        if not charset:
            match = re.search(r"charset\s*=\s*[\"']?([\w.-]+)", self.headers.get("Content-Type", ""), re.I)
            charset = match[1] if match else "utf-8-sig"
        try:
            return self.body.decode(charset, errors="replace")
        except LookupError:
            return self.body.decode("utf-8-sig", errors="replace")

    def json(self):
        return json.loads(self.text())


def _bytes(response, deadline, max_bytes):
    length = response.headers.get("Content-Length", "")
    if length.isdecimal() and int(length) > max_bytes:
        raise SizeLimitError("Outbound response exceeds byte cap")
    encoding = response.headers.get("Content-Encoding", "identity").lower().strip()
    if encoding not in ("identity", "gzip"):
        raise FetchError("Unsupported outbound content encoding")
    inflater = zlib.decompressobj(16 + zlib.MAX_WBITS) if encoding == "gzip" else None
    wire = decoded = 0
    while True:
        remaining = _remaining(deadline)
        raw = getattr(getattr(response, "fp", None), "raw", None)
        sock = getattr(raw, "_sock", None)
        if sock is not None:
            sock.settimeout(remaining)
        chunk = response.read1(min(65536, max_bytes - wire + 1))
        if not chunk:
            break
        wire += len(chunk)
        if wire > max_bytes:
            raise SizeLimitError("Outbound response exceeds byte cap")
        try:
            if inflater:
                if inflater.eof:
                    inflater = zlib.decompressobj(16 + zlib.MAX_WBITS)
                parts = []
                produced = 0
                while chunk:
                    part = inflater.decompress(chunk, max_bytes - decoded - produced + 1)
                    parts.append(part)
                    produced += len(part)
                    if decoded + produced > max_bytes or inflater.unconsumed_tail:
                        raise SizeLimitError("Decoded response exceeds byte cap")
                    chunk = inflater.unused_data
                    if chunk:
                        inflater = zlib.decompressobj(16 + zlib.MAX_WBITS)
                chunk = b"".join(parts)
        except zlib.error:
            raise FetchError("Invalid gzip response") from None
        decoded += len(chunk)
        if decoded > max_bytes:
            raise SizeLimitError("Decoded response exceeds byte cap")
        if chunk:
            yield chunk
    if inflater is not None and not inflater.eof:
        raise FetchError("Truncated gzip response")
    if length.isdecimal() and wire != int(length):
        raise FetchError("Truncated outbound response")


def _retry_delay(headers, *, maximum=30):
    value = headers.get("Retry-After") if headers else None
    if value:
        try:
            delay = float(value) if value.isdecimal() else (
                parsedate_to_datetime(value) - datetime.now(timezone.utc)
            ).total_seconds()
            return max(0, min(maximum, delay))
        except (ValueError, TypeError, OverflowError):
            pass
    return 1.5


@contextmanager
def _request(url, method, headers, data, timeout, etag, last_modified, allow_private, pinned_origin, cancel=None):
    if is_offline():
        raise OfflineError("Outbound network is disabled")
    request_origin = origin(url)
    trusted_origin = request_origin if allow_private else None
    redirect_origin = origin(pinned_origin) if pinned_origin else None
    if redirect_origin and request_origin != redirect_origin:
        raise FetchError("Request left the configured origin")
    if timeout is None:
        timeout = _runtime.get()[1] or float(os.environ.get("RH_HTTP_TIMEOUT", "12"))
    headers = {"User-Agent": UA, "Accept-Encoding": "gzip", **(headers or {})}
    if etag:
        headers["If-None-Match"] = etag
    if last_modified:
        headers["If-Modified-Since"] = last_modified
    credentialed = bool({key.lower() for key in headers} & _CREDENTIAL_HEADERS)
    deadline = time.monotonic() + timeout
    request = Request(url, data=data, headers=headers, method=method)
    timers = []
    sockets = []
    stopped = Event()

    def watch():
        while not stopped.wait(.1):
            if cancel.is_set():
                for sock in list(sockets):
                    _stop_socket(sock)

    if cancel is not None:
        Thread(target=watch, daemon=True, name="rh-stream-cancel").start()
    try:
        yield request, _opener(deadline, credentialed, trusted_origin, redirect_origin, timers, sockets), deadline
    finally:
        stopped.set()
        for timer in timers:
            timer.cancel()


def fetch(url, *, method="GET", headers=None, data=None, timeout=None, max_bytes=8_000_000,
          etag=None, last_modified=None, retries=1, allow_private=False, pinned_origin=None):
    method = method.upper()
    with _request(url, method, headers, data, timeout, etag, last_modified, allow_private, pinned_origin) as request:
        return _fetch(*request, method, max_bytes, retries)


def _fetch(request, opener, deadline, method, max_bytes, retries):
    attempts = retries + 1 if method in ("GET", "HEAD") else 1
    for attempt in range(attempts):
        delay = 1.5
        try:
            with opener.open(request, timeout=_remaining(deadline)) as response:
                body = b"" if method == "HEAD" or response.status == 204 else b"".join(
                    _bytes(response, deadline, max_bytes))
                return Response(response.status, response.headers, body, response.url)
        except HTTPError as exc:
            exc.close()
            if exc.code == 304:
                return Response(exc.code, exc.headers, b"", exc.url)
            if attempt + 1 == attempts or not (exc.code == 429 or 500 <= exc.code <= 599):
                raise HTTPError(exc.url, exc.code, "Upstream HTTP error", exc.headers, None) from None
            delay = _retry_delay(exc.headers)
        except FetchError:
            raise
        except (URLError, OSError, http.client.HTTPException):
            if attempt + 1 == attempts:
                raise FetchError("Outbound HTTP request failed") from None
        if delay >= _remaining(deadline):
            raise TimeoutError("Outbound retry exceeds time budget")
        time.sleep(delay)
    raise FetchError("No outbound attempts configured")


def fetch_json(url, **kwargs):
    return fetch(url, **kwargs).json()


def stream_sse(url, *, method="GET", headers=None, data=None, body=None, timeout=None, max_bytes=8_000_000,
               allow_private=False, pinned_origin=None, cancel=None):
    if data is not None and body is not None:
        raise ValueError("Specify either data or body")
    data = data if data is not None else body
    method = "POST" if data is not None and method == "GET" else method.upper()
    with _request(url, method, {"Accept": "text/event-stream", **(headers or {})},
                  data, timeout, None, None, allow_private, pinned_origin, cancel) as request:
        yield from _stream(*request, max_bytes)


def _stream(request, opener, deadline, max_bytes):
    try:
        with opener.open(request, timeout=_remaining(deadline)) as response:
            pending = b""
            lines = []
            frame_size = 0
            for chunk in _bytes(response, deadline, max_bytes):
                pending += chunk
                # If a read ends in CR, wait to see whether the next byte is LF.
                complete = pending[:-1] if pending.endswith(b"\r") else pending
                start = 0
                for ending in re.finditer(rb"\r\n|\r|\n", complete):
                    line = complete[start:ending.start()]
                    start = ending.end()
                    if line.startswith(b"data:"):
                        frame_size += len(line)
                        if frame_size > 512 * 1024:
                            raise SizeLimitError("Outbound event exceeds byte cap")
                        lines.append(line[5:].removeprefix(b" "))
                    elif not line:
                        if lines:
                            yield b"\n".join(lines).decode("utf-8", "replace")
                            lines.clear()
                        frame_size = 0
                pending = pending[start:]
                if len(pending) > 512 * 1024:
                    raise SizeLimitError("Outbound event line exceeds byte cap")
            pending = pending.removesuffix(b"\r")
            if pending.startswith(b"data:"):
                frame_size += len(pending)
                if frame_size > 512 * 1024:
                    raise SizeLimitError("Outbound event exceeds byte cap")
                lines.append(pending[5:].removeprefix(b" "))
            if lines:
                yield b"\n".join(lines).decode("utf-8", "replace")
    except HTTPError as exc:
        exc.close()
        raise HTTPError(exc.url, exc.code, "Upstream HTTP error", exc.headers, None) from None


def snapshot_key(url, variant=""):
    return hashlib.sha256((url + "\0" + variant).encode()).hexdigest()


def fetch_snapshot(url, state, *, available=False, variant="", **kwargs):
    key = snapshot_key(url, variant)
    validators = ({field: state[field] for field in ("etag", "last_modified") if state.get(field)}
                  if available and state.get("snapshot_key") == key else {})
    response = fetch(url, **validators, **kwargs)
    if response.status == 304 and not validators:
        response = fetch(url, **kwargs)
        if response.status == 304:
            raise FetchError("Upstream returned 304 without a matching snapshot")
    return response, key


def success_fields(response, key, now, count):
    fields = {"snapshot_key": key, "source_mode": "live", "last_attempt_at": now,
              "last_success_at": now, "last_error": None, "item_count": count, "consecutive_failures": 0}
    for header, field in (("ETag", "etag"), ("Last-Modified", "last_modified")):
        value = response.headers.get(header)
        if response.status != 304 or value:
            fields[field] = value
    return fields


@dataclass
class Element:
    tag: str
    attrs: dict
    parent: object = field(default=None, repr=False)
    children: list = field(default_factory=list)
    content: list = field(default_factory=list)

    def has_class(self, name):
        return name in self.attrs.get("class", "").split()

    def text(self):
        if self.tag in ("script", "style"):
            return ""
        text = "".join(item if isinstance(item, str) else item.text() for item in self.content)
        return "\n" + text + "\n" if self.tag in _BLOCKS else text

    def find_all(self, tag=None, class_name=None, attrs=None, predicate=None):
        found = []
        for child in self.children:
            if (not tag or child.tag == tag) and (not class_name or child.has_class(class_name)) and (
                    not attrs or all(key in child.attrs and (value is None or child.attrs[key] == value)
                                     for key, value in attrs.items())) and (not predicate or predicate(child)):
                found.append(child)
            found.extend(child.find_all(tag, class_name, attrs, predicate))
        return found


_BLOCKS = {"br", "p", "article", "section", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "details"}
_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}


class HTMLCollector(HTMLParser):
    def __init__(self, tag=None, class_name=None, attrs=None, predicate=None):
        super().__init__(convert_charrefs=True)
        self.root = Element("", {})
        self._stack = [self.root]
        self._selector = (tag, class_name, attrs, predicate)

    @property
    def elements(self):
        return self.root.find_all(*self._selector)

    def handle_starttag(self, tag, attrs):
        parent = self._stack[-1]
        child = Element(tag, {key: value or "" for key, value in attrs}, parent)
        parent.children.append(child)
        parent.content.append(child)
        if tag not in _VOID and len(self._stack) < 128:
            self._stack.append(child)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in _VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for i in range(len(self._stack) - 1, 0, -1):
            if self._stack[i].tag == tag:
                del self._stack[i:]
                break

    def handle_data(self, data):
        self._stack[-1].content.append(data)


def html_tree(text):
    parser = HTMLCollector()
    parser.feed(text)
    parser.close()
    return parser.root


def strip_html(text):
    return " ".join(html_tree(text).text().split())
