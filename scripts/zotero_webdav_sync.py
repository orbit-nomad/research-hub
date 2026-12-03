#!/usr/bin/env python3
"""Research Hub - standalone Zotero WebDAV inbox synchroniser.

The Research Hub server drops `arxiv-<id>.json` sidecars and `arxiv-<id>.ris`
readiness markers into a WebDAV inbox.  This script runs on the Mac that has
Zotero Desktop installed, watches that inbox, imports new RIS records through
Zotero's local connector and moves processed pairs into `processed/`.

Design constraints (docs/PLAN.md 6.10):
  * 100% standalone, Python standard library only.  Never imports `server`.
  * Python 3.9+ compatible (no match, no runtime PEP-604 unions).
  * Zotero offline => leave the inbox completely untouched so items are
    imported automatically once Zotero comes back.
  * Three-stage dedup: local JSON ledger -> Zotero 7 local API -> title hash.
  * Persist an in-flight ledger record *before* POSTing to the connector, and
    reconcile ambiguous sends before ever retrying them.

CLI:
  python3 scripts/zotero_webdav_sync.py --webdav-url URL --user NAME [--watch]

Exit codes: 0 ok, 2 configuration error, 3 WebDAV authentication error.
"""

from __future__ import annotations

import argparse
import base64
import datetime as _dt
import hashlib
import ipaddress
import json
import logging
import os
import posixpath
import re
import signal
import sys
import tempfile
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import uuid
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional, Tuple

try:  # POSIX only; macOS always has it.
    import fcntl  # type: ignore
except ImportError:  # pragma: no cover - non-POSIX fallback
    fcntl = None  # type: ignore


LOG = logging.getLogger("rh.zotero_sync")

USER_AGENT = "ResearchHub/1.0 (+https://github.com/orbit-nomad/research-hub) ZoteroWebDAVSync"
DAV_NS = "{DAV:}"
RIS_CONTENT_TYPE = "application/x-research-info-systems"
ARXIV_ID_RE = re.compile(r"(?<!\d)(\d{4}\.\d{4,5})(?:v\d+)?(?!\d)")
ARXIV_ANY_RE = re.compile(r"arxiv\s*:\s*(\d{4}\.\d{4,5})", re.IGNORECASE)
RIS_LINE_RE = re.compile(r"^([A-Z][A-Z0-9])  -(?: (.*))?$")

# Connection defaults (all short: this runs every minute).
CONNECTOR_TIMEOUT = 4.0
LOCAL_API_TIMEOUT = 4.0
WEBDAV_TIMEOUT = 30.0
MAX_DOWNLOAD = 8 * 1024 * 1024


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------


class ConfigError(Exception):
    """Invalid CLI/environment configuration -> exit 2."""


class WebDAVAuthError(Exception):
    """401/403 from the WebDAV server -> exit 3."""


class DavError(Exception):
    """Non-auth WebDAV/network failure."""


class ImportError_(Exception):
    """Zotero connector import failed."""


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def now_ts() -> float:
    return time.time()


def normalize_title(value: Any) -> str:
    """Unicode-normalised, punctuation-free, case-folded title key."""
    if not value:
        return ""
    text = unicodedata.normalize("NFKC", str(value)).casefold()
    chars: List[str] = []
    for ch in text:
        chars.append(ch if ch.isalnum() else " ")
    return " ".join("".join(chars).split())


def title_hash(value: Any) -> str:
    norm = normalize_title(value)
    if not norm:
        return ""
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def short(text: Any, limit: int = 90) -> str:
    s = " ".join(str(text or "").split())
    return s if len(s) <= limit else s[: limit - 1] + "\u2026"


def _numeric(value: Any) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    m = re.search(r"[-+]?\d+(?:\.\d+)?", str(value))
    if not m:
        return None
    try:
        return float(m.group(0))
    except ValueError:
        return None


def _int_or_none(value: Any) -> Optional[int]:
    num = _numeric(value)
    return int(num) if num is not None else None


def _year_of(value: Any) -> Optional[int]:
    if value is None:
        return None
    m = re.search(r"(19|20)\d{2}", str(value))
    if not m:
        return None
    try:
        return int(m.group(0))
    except ValueError:
        return None


def _author_keys(value: Any) -> List[str]:
    """Last-name-ish keys from a list of strings or dicts."""
    out: List[str] = []
    if not isinstance(value, list):
        return out
    for author in value:
        if isinstance(author, dict):
            name = author.get("lastName") or author.get("family") or author.get("name") or ""
        else:
            name = str(author)
        norm = normalize_title(name)
        if norm:
            out.append(norm.split()[-1] if len(norm.split()) > 1 else norm)
    return out


# ---------------------------------------------------------------------------
# WebDAV
# ---------------------------------------------------------------------------


def _quote_path(value: str) -> str:
    return urllib.parse.quote(value, safe="/")


def join_url(base: str, *parts: str) -> str:
    base = base.rstrip("/")
    encoded = "/".join(_quote_path(str(p).strip("/")) for p in parts if str(p).strip("/"))
    return base + ("/" + encoded if encoded else "")


class _SameHostRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Never forward Basic-auth credentials to a different WebDAV host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old = urllib.parse.urlsplit(req.full_url)
        new = urllib.parse.urlsplit(newurl)
        if new.netloc != old.netloc or new.scheme != old.scheme or new.scheme not in ("http", "https"):
            raise urllib.error.HTTPError(
                newurl, code, "refusing cross-host or downgraded WebDAV redirect", headers, fp
            )
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class DavClient:
    """Minimal WebDAV client over urllib (PROPFIND/GET/MOVE/DELETE/MKCOL)."""

    def __init__(self, base_url: str, user: str, password: str, inbox: str,
                 timeout: float = WEBDAV_TIMEOUT) -> None:
        self.base_url = base_url.rstrip("/")
        self.user = user
        self.password = password
        self.inbox = inbox
        self.timeout = timeout
        self._opener = urllib.request.build_opener(_SameHostRedirectHandler())
        self._auth = "Basic " + base64.b64encode(
            ("%s:%s" % (user, password)).encode("utf-8")
        ).decode("ascii")

        # Tolerate callers that already point --webdav-url at the inbox folder.
        base_path = urllib.parse.urlsplit(self.base_url).path.rstrip("/")
        wanted = "/" + _quote_path(inbox.strip("/")) if inbox.strip("/") else ""
        if wanted and (base_path == wanted or base_path.endswith(wanted)):
            self.inbox_url = self.base_url
        else:
            self.inbox_url = join_url(self.base_url, inbox)

    # -- low-level ------------------------------------------------------
    def _request(self, method: str, url: str, *, body: Optional[bytes] = None,
                 headers: Optional[Dict[str, str]] = None,
                 timeout: Optional[float] = None) -> Tuple[int, Dict[str, str], bytes]:
        hdrs = {
            "Authorization": self._auth,
            "User-Agent": USER_AGENT,
            "Accept": "*/*",
        }
        if headers:
            hdrs.update(headers)
        req = urllib.request.Request(url, data=body, headers=hdrs, method=method)
        try:
            with self._opener.open(req, timeout=timeout or self.timeout) as resp:
                data = resp.read(MAX_DOWNLOAD + 1)
                status = getattr(resp, "status", None) or resp.getcode()
                resp_headers = {str(k).lower(): str(v) for k, v in resp.headers.items()}
                return int(status), resp_headers, data
        except urllib.error.HTTPError as exc:
            raw = b""
            try:
                raw = exc.read(MAX_DOWNLOAD + 1)
            except Exception:  # pragma: no cover - defensive
                pass
            if exc.code in (401, 403):
                raise WebDAVAuthError(
                    "WebDAV authentication failed (HTTP %s) for %s"
                    % (exc.code, urllib.parse.urlsplit(url).path)
                ) from exc
            raise DavError("WebDAV %s %s -> HTTP %s" % (method, url, exc.code)) from exc
        except urllib.error.URLError as exc:
            raise DavError("WebDAV %s %s failed: %s" % (method, url, exc.reason)) from exc
        except (TimeoutError, OSError) as exc:
            raise DavError("WebDAV %s %s failed: %s" % (method, url, exc)) from exc

    # -- operations -----------------------------------------------------
    def propfind(self, depth: int = 1) -> Tuple[int, bytes]:
        body = (
            '<?xml version="1.0" encoding="utf-8"?>'
            '<d:propfind xmlns:d="DAV:"><d:prop>'
            "<d:resourcetype/><d:getcontentlength/><d:getlastmodified/>"
            "</d:prop></d:propfind>"
        ).encode("utf-8")
        status, _headers, data = self._request(
            "PROPFIND",
            self.inbox_url.rstrip("/") + "/",
            body=body,
            headers={"Depth": str(depth), "Content-Type": "application/xml; charset=utf-8"},
        )
        if status not in (200, 207):
            raise DavError("PROPFIND inbox returned HTTP %s" % status)
        if len(data) > MAX_DOWNLOAD:
            raise DavError("PROPFIND response too large")
        return status, data

    def list_files(self) -> List[Dict[str, str]]:
        _status, body = self.propfind(depth=1)
        try:
            root = ET.fromstring(body)
        except ET.ParseError as exc:
            raise DavError("invalid WebDAV PROPFIND XML: %s" % exc) from exc

        inbox_path = urllib.parse.unquote(urllib.parse.urlsplit(self.inbox_url).path).rstrip("/")
        out: List[Dict[str, str]] = []
        for response in root.iter(DAV_NS + "response"):
            href_el = response.find(DAV_NS + "href")
            if href_el is None or not (href_el.text or "").strip():
                continue
            href = href_el.text.strip()
            path = urllib.parse.unquote(urllib.parse.urlsplit(href).path)
            path = path.rstrip("/")
            if path == inbox_path:
                continue
            rel = path[len(inbox_path):].lstrip("/") if inbox_path and path.startswith(inbox_path) else path
            if not rel:
                continue
            # Depth:1 should never include these, but some servers recurse.
            if rel == "processed" or rel.startswith("processed/") or "/processed/" in "/" + rel:
                continue

            is_collection = False
            res_type = response.find(DAV_NS + "propstat/" + DAV_NS + "prop/" + DAV_NS + "resourcetype")
            if res_type is not None and res_type.find(DAV_NS + "collection") is not None:
                is_collection = True
            if is_collection or rel.endswith("/"):
                continue

            name = posixpath.basename(rel)
            if "/" in rel:
                # Nested collection: ignore, the inbox is flat by contract.
                continue
            if not name or name.startswith("."):
                continue
            file_url = urllib.parse.urljoin(self.inbox_url.rstrip("/") + "/", href)
            expected = urllib.parse.urlsplit(self.inbox_url)
            actual = urllib.parse.urlsplit(file_url)
            if (actual.scheme, actual.netloc) != (expected.scheme, expected.netloc):
                LOG.warning("ignoring WebDAV href on a foreign origin: %s", short(file_url, 120))
                continue
            out.append({
                "name": name,
                "href": href,
                "url": file_url,
                "rel": rel,
            })
        out.sort(key=lambda f: f["name"].lower())
        return out

    def download(self, url: str) -> bytes:
        status, _headers, data = self._request("GET", url)
        if status not in (200, 206):
            raise DavError("GET %s returned HTTP %s" % (url, status))
        if len(data) > MAX_DOWNLOAD:
            raise DavError("file too large: %s" % url)
        return data

    def ensure_processed(self) -> str:
        processed = self.inbox_url.rstrip("/") + "/processed"
        try:
            status, _headers, _body = self._request("MKCOL", processed + "/")
            if status in (201, 204, 200, 301):
                LOG.debug("created WebDAV processed collection")
        except DavError as exc:
            # 405 Method Not Allowed == already exists on most servers, but our
            # DavClient folds the status into the message; treat it as benign.
            if "HTTP 405" not in str(exc) and "HTTP 301" not in str(exc):
                LOG.debug("MKCOL processed: %s", exc)
        return processed

    def move_to_processed(self, file_url: str, name: str, processed_url: str) -> bool:
        destination = processed_url.rstrip("/") + "/" + urllib.parse.quote(name, safe="")
        try:
            status, _headers, _body = self._request(
                "MOVE", file_url,
                headers={"Destination": destination, "Overwrite": "T"},
            )
            if status in (200, 201, 204):
                return True
            LOG.warning("MOVE %s -> HTTP %s", name, status)
        except WebDAVAuthError:
            raise
        except DavError as exc:
            LOG.warning("MOVE %s failed: %s", name, exc)
        return False

    def delete(self, file_url: str) -> bool:
        try:
            status, _headers, _body = self._request("DELETE", file_url)
            return status in (200, 202, 204, 404)
        except WebDAVAuthError:
            raise
        except DavError as exc:
            LOG.warning("DELETE %s failed: %s", file_url, exc)
            return False


# ---------------------------------------------------------------------------
# Zotero Desktop: connector + local API
# ---------------------------------------------------------------------------


def _direct_opener() -> urllib.request.OpenerDirector:
    # Loopback must never go through a corporate/HTTP proxy.
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


class ZoteroLocal:
    def __init__(self, port: int) -> None:
        if not (1 <= int(port) <= 65535):
            raise ConfigError("--zotero-port must be 1..65535")
        self.base = "http://127.0.0.1:%d" % int(port)
        self._opener = _direct_opener()
        self._api_available: Optional[bool] = None

    # -- connector ------------------------------------------------------
    def ping(self, timeout: float = 2.0) -> bool:
        req = urllib.request.Request(
            self.base + "/connector/ping",
            headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/json"},
            method="GET",
        )
        try:
            with self._opener.open(req, timeout=timeout) as resp:
                status = getattr(resp, "status", None) or resp.getcode()
                resp.read(4096)
                return 200 <= int(status) < 300
        except Exception:
            return False

    def import_ris(self, ris_bytes: bytes) -> List[Dict[str, Any]]:
        session = "rh-" + uuid.uuid4().hex
        url = self.base + "/connector/import?session=" + urllib.parse.quote(session, safe="")
        req = urllib.request.Request(
            url,
            data=ris_bytes,
            headers={
                "Content-Type": RIS_CONTENT_TYPE,
                "User-Agent": USER_AGENT,
                "Accept": "application/json",
            },
            method="POST",
        )
        try:
            with self._opener.open(req, timeout=CONNECTOR_TIMEOUT + 10) as resp:
                status = int(getattr(resp, "status", None) or resp.getcode())
                body = resp.read(MAX_DOWNLOAD)
        except urllib.error.HTTPError as exc:
            detail = b""
            try:
                detail = exc.read(2048)
            except Exception:
                pass
            raise ImportError_(
                "connector import HTTP %s%s"
                % (exc.code, (": " + short(detail.decode("utf-8", "replace"), 160)) if detail else "")
            ) from exc
        except urllib.error.URLError as exc:
            raise ImportError_("connector import failed: %s" % (exc.reason,)) from exc
        except (TimeoutError, OSError) as exc:
            raise ImportError_("connector import failed: %s" % (exc,)) from exc

        if status != 201:
            raise ImportError_("connector import returned HTTP %s (expected 201)" % status)
        if not body.strip():
            LOG.warning("connector returned 201 with an empty body; treating as success")
            return []
        try:
            parsed = json.loads(body.decode("utf-8", "replace"))
        except ValueError as exc:
            raise ImportError_("connector returned invalid JSON: %s" % exc) from exc
        if isinstance(parsed, dict):
            parsed = parsed.get("items", [])
        if not isinstance(parsed, list):
            raise ImportError_("connector returned unexpected JSON shape")
        if not parsed:
            LOG.warning("connector returned 201 with zero items; treating as success")
        return [item for item in parsed if isinstance(item, dict)]

    # -- Zotero 7 local API --------------------------------------------
    def api_available(self) -> bool:
        if self._api_available is not None:
            return self._api_available
        url = self.base + "/api/users/0/items?limit=1&format=json"
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/json",
                "Zotero-API-Version": "3",
            },
            method="GET",
        )
        try:
            with self._opener.open(req, timeout=LOCAL_API_TIMEOUT) as resp:
                status = int(getattr(resp, "status", None) or resp.getcode())
                resp.read(4096)
                self._api_available = 200 <= status < 300
        except urllib.error.HTTPError as exc:
            self._api_available = exc.code in (200, 304)
        except Exception:
            self._api_available = False
        if not self._api_available:
            LOG.info("Zotero 7 local API not available; using ledger + title hash only")
        return self._api_available

    def search(self, query: str, limit: int = 25) -> List[Dict[str, Any]]:
        if not query:
            return []
        url = self.base + "/api/users/0/items?q=" + urllib.parse.quote(query, safe="") \
            + "&limit=%d&format=json" % max(1, min(100, limit))
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/json",
                "Zotero-API-Version": "3",
            },
            method="GET",
        )
        try:
            with self._opener.open(req, timeout=LOCAL_API_TIMEOUT) as resp:
                body = resp.read(MAX_DOWNLOAD)
        except Exception as exc:
            LOG.info("Zotero local API search failed: %s", exc)
            return []
        try:
            parsed = json.loads(body.decode("utf-8", "replace"))
        except ValueError:
            return []
        if isinstance(parsed, dict):
            parsed = parsed.get("items", [])
        if not isinstance(parsed, list):
            return []
        out: List[Dict[str, Any]] = []
        for item in parsed:
            if isinstance(item, dict):
                data = item.get("data") if isinstance(item.get("data"), dict) else item
                out.append(data)
        return out

    def find_match(self, arxiv_id: Optional[str], title: Optional[str],
                   year: Optional[int] = None,
                   authors: Optional[List[str]] = None) -> Optional[Dict[str, Any]]:
        """Return the matching Zotero item data, or None."""
        if not self.api_available():
            return None
        queries: List[str] = []
        if arxiv_id:
            queries.append(arxiv_id)
        if title:
            norm = normalize_title(title)
            if norm and norm not in queries:
                queries.append(norm)
        seen_queries = set()
        author_keys = set(_author_keys(authors or []))
        for query in queries:
            if not query or query in seen_queries:
                continue
            seen_queries.add(query)
            for data in self.search(query):
                if _item_matches(data, arxiv_id, title, year, author_keys):
                    return data
        return None


def _item_matches(data: Dict[str, Any], arxiv_id: Optional[str], title: Optional[str],
                  year: Optional[int], author_keys: set) -> bool:
    if not isinstance(data, dict):
        return False
    text_fields = []
    for key in ("extra", "url", "DOI", "archiveID", "callNumber"):
        val = data.get(key)
        if val:
            text_fields.append(str(val))
    for note in data.get("notes") or []:
        if isinstance(note, dict) and note.get("note"):
            text_fields.append(str(note.get("note")))
    haystack = " ".join(text_fields)
    if arxiv_id:
        for match in ARXIV_ID_RE.finditer(haystack):
            if match.group(1) == arxiv_id:
                return True
        if arxiv_id in haystack:
            return True

    item_title = normalize_title(data.get("title"))
    wanted_title = normalize_title(title)
    if not item_title or not wanted_title or item_title != wanted_title:
        return False

    item_year = _year_of(data.get("date"))
    if year is not None and item_year is not None and year != item_year:
        return False

    item_authors = set(_author_keys(data.get("creators")))
    if author_keys and item_authors and not (author_keys & item_authors):
        return False
    return True


# ---------------------------------------------------------------------------
# RIS parsing + ledger
# ---------------------------------------------------------------------------


def parse_ris(text: str) -> Dict[str, Any]:
    """Very tolerant RIS reader; only needs title/id/authors/year."""
    record: Dict[str, Any] = {"authors": [], "keywords": [], "notes": []}
    tag_map = {"TI": "title", "T1": "title", "AU": "authors", "A1": "authors",
               "PY": "year", "Y1": "year", "DA": "date", "T2": "venue",
               "JO": "venue", "AB": "abstract", "UR": "url", "DO": "doi",
               "N1": "notes", "KW": "keywords"}
    current_tag: Optional[str] = None
    for raw_line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw_line.rstrip()
        if not line.strip():
            current_tag = None
            continue
        m = RIS_LINE_RE.match(line)
        if m:
            tag = m.group(1).upper()
            value = (m.group(2) or "").strip()
            current_tag = tag
            field = tag_map.get(tag)
            if field in ("authors", "keywords", "notes"):
                if value:
                    record[field].append(value)
            elif field:
                record[field] = (str(record.get(field) or "") + " " + value).strip()
            continue
        if current_tag in ("TI", "T1", "AB") and line.startswith(" "):
            field = tag_map.get(current_tag)
            if field:
                record[field] = (str(record.get(field) or "") + " " + line.strip()).strip()
    record["year"] = _year_of(record.get("year") or record.get("date"))
    record["title"] = " ".join(str(record.get("title") or "").split())
    record["authors"] = [str(a) for a in record.get("authors") or []]
    record["arxiv_id"] = extract_arxiv_id(record)
    return record


def extract_arxiv_id(record: Dict[str, Any]) -> Optional[str]:
    chunks: List[str] = []
    for key in ("notes", "keywords", "url", "doi", "title"):
        val = record.get(key)
        if isinstance(val, list):
            chunks.extend(str(v) for v in val)
        elif val:
            chunks.append(str(val))
    text = " ".join(chunks)
    for match in ARXIV_ANY_RE.finditer(text):
        return match.group(1)
    for match in ARXIV_ID_RE.finditer(text):
        return match.group(1)
    return None


def _sidecar_value(sidecar: Optional[Dict[str, Any]], *keys: str) -> Any:
    if not isinstance(sidecar, dict):
        return None
    for key in keys:
        if key in sidecar and sidecar[key] not in (None, ""):
            return sidecar[key]
    for nested_key in ("paper", "data", "item"):
        nested = sidecar.get(nested_key)
        if isinstance(nested, dict):
            for key in keys:
                if key in nested and nested[key] not in (None, ""):
                    return nested[key]
    return None


def sidecar_arxiv_id(sidecar: Optional[Dict[str, Any]]) -> Optional[str]:
    for key in ("arxiv_id", "arxivId", "arxiv", "id", "paper_id"):
        val = _sidecar_value(sidecar, key)
        if val:
            match = ARXIV_ID_RE.search(str(val))
            if match:
                return match.group(1)
    dedup = _sidecar_value(sidecar, "dedup_key", "dedupKey")
    if dedup:
        match = ARXIV_ID_RE.search(str(dedup))
        if match:
            return match.group(1)
    return None


def sidecar_title(sidecar: Optional[Dict[str, Any]]) -> str:
    val = _sidecar_value(sidecar, "title", "paper_title", "name")
    return " ".join(str(val).split()) if val else ""


def sidecar_year(sidecar: Optional[Dict[str, Any]]) -> Optional[int]:
    return _year_of(_sidecar_value(sidecar, "year", "published", "date"))


def sidecar_authors(sidecar: Optional[Dict[str, Any]]) -> List[Any]:
    val = _sidecar_value(sidecar, "authors", "author")
    if isinstance(val, list):
        return [v for v in val if v]
    if isinstance(val, str) and val:
        return [part.strip() for part in val.split(",") if part.strip()]
    return []


class Ledger:
    """Atomic JSON dedup ledger + single-watcher in-flight journal."""

    def __init__(self, path: str) -> None:
        self.path = os.path.abspath(os.path.expanduser(path))
        self.dir = os.path.dirname(self.path) or "."
        self.entries: Dict[str, Dict[str, Any]] = {}
        self.data: Dict[str, Any] = {"version": 1, "entries": {}}
        self.load()

    def load(self) -> None:
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
        except FileNotFoundError:
            raw = {}
        except (OSError, ValueError) as exc:
            LOG.warning("could not read state %s (%s); starting a new ledger", self.path, exc)
            raw = {}
        entries = raw.get("entries") if isinstance(raw, dict) else None
        if not isinstance(entries, dict):
            entries = {}
        self.data = raw if isinstance(raw, dict) else {"version": 1}
        self.data["version"] = 1
        self.data["entries"] = entries
        self.entries = entries

    def save(self) -> None:
        os.makedirs(self.dir, mode=0o700, exist_ok=True)
        try:
            os.chmod(self.dir, 0o700)
        except OSError:
            pass
        self.data["updated_at"] = utc_now_iso()
        fd, tmp = tempfile.mkstemp(prefix=".zotero_sync_state.", suffix=".tmp", dir=self.dir)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(self.data, fh, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
                fh.flush()
                os.fsync(fh.fileno())
            os.chmod(tmp, 0o600)
            os.replace(tmp, self.path)
        except Exception:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    # -- lookups --------------------------------------------------------
    def find(self, dedup_key: Optional[str], thash: Optional[str]) -> Optional[Tuple[str, Dict[str, Any]]]:
        if dedup_key and dedup_key in self.entries:
            return dedup_key, self.entries[dedup_key]
        if thash:
            for key, rec in self.entries.items():
                if isinstance(rec, dict) and rec.get("title_hash") == thash:
                    return key, rec
        return None

    def put(self, key: str, record: Dict[str, Any]) -> None:
        self.entries[key] = record

    def remove(self, key: str) -> None:
        self.entries.pop(key, None)

    def mark_imported(self, key: str, record: Dict[str, Any]) -> None:
        rec = self.entries.get(key)
        if rec is None:
            rec = dict(record)
            self.entries[key] = rec
        rec.update(record)
        rec["status"] = "imported"
        rec["imported_at"] = utc_now_iso()
        rec["attempts"] = int(rec.get("attempts") or 0)
        rec.pop("last_error", None)


def acquire_lock(state_path: str):
    """Exclusive single-watcher lock; returns (file handle, path) or None."""
    directory = os.path.dirname(os.path.abspath(state_path)) or "."
    os.makedirs(directory, mode=0o700, exist_ok=True)
    lock_path = os.path.abspath(state_path) + ".lock"
    fh = open(lock_path, "a+", encoding="utf-8")
    if fcntl is not None:
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            fh.close()
            return None
    fh.seek(0)
    fh.truncate()
    fh.write("%d %s\n" % (os.getpid(), utc_now_iso()))
    fh.flush()
    return fh


def release_lock(fh) -> None:
    if not fh:
        return
    try:
        if fcntl is not None:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    except OSError:
        pass
    try:
        fh.close()
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Sync engine
# ---------------------------------------------------------------------------


class Syncer:
    def __init__(self, dav: DavClient, zotero: ZoteroLocal, ledger: Ledger,
                 dry_run: bool = False) -> None:
        self.dav = dav
        self.zotero = zotero
        self.ledger = ledger
        self.dry_run = dry_run
        self.processed_url: Optional[str] = None
        self.imported = 0
        self.skipped = 0
        self.processed = 0

    # -- WebDAV file grouping ------------------------------------------
    def _group_files(self) -> List[Tuple[Dict[str, str], Optional[Dict[str, str]]]]:
        files = self.dav.list_files()
        ris: Dict[str, Dict[str, str]] = {}
        sidecars: Dict[str, Dict[str, str]] = {}
        for item in files:
            name = item["name"]
            lower = name.lower()
            if lower.endswith(".ris"):
                ris[name[:-4].lower()] = item
            elif lower.endswith(".json"):
                sidecars[name[:-5].lower()] = item
        pairs: List[Tuple[Dict[str, str], Optional[Dict[str, str]]]] = []
        for stem in sorted(ris):
            pairs.append((ris[stem], sidecars.get(stem)))
        return pairs

    # -- ledger helpers -------------------------------------------------
    def _key(self, arxiv_id: Optional[str], thash: str, stem: str) -> str:
        if arxiv_id:
            return "arxiv:" + arxiv_id
        if thash:
            return "title:" + thash
        return "file:" + stem.lower()

    # -- reconciliation -------------------------------------------------
    def _reconcile(self, record: Dict[str, Any]) -> Optional[str]:
        """Return 'imported', 'retry' or 'pending' for an in-flight record."""
        if not self.zotero.api_available():
            return "pending"
        match = self.zotero.find_match(
            record.get("arxiv_id"),
            record.get("title"),
            record.get("year"),
            record.get("authors") or [],
        )
        if match:
            keys = [str(match.get("key"))] if match.get("key") else []
            record["zotero_item_keys"] = keys
            return "imported"
        return "retry"

    # -- quarantine -----------------------------------------------------
    def _quarantine(self, ris: Dict[str, str], sidecar: Optional[Dict[str, str]]) -> None:
        if self.dry_run:
            LOG.info("[dry-run] would move %s%s to processed/", ris["name"],
                     " + " + sidecar["name"] if sidecar else "")
            return
        if self.processed_url is None:
            self.processed_url = self.dav.ensure_processed()
        moved = self.dav.move_to_processed(ris["url"], ris["name"], self.processed_url)
        if not moved:
            LOG.warning("MOVE unavailable for %s; falling back to DELETE", ris["name"])
            self.dav.delete(ris["url"])
        self.processed += 1
        if sidecar:
            moved_sidecar = self.dav.move_to_processed(
                sidecar["url"], sidecar["name"], self.processed_url
            )
            if not moved_sidecar:
                LOG.warning("MOVE unavailable for sidecar %s; falling back to DELETE", sidecar["name"])
                self.dav.delete(sidecar["url"])

    # -- one RIS pair ---------------------------------------------------
    def _handle_pair(self, ris_file: Dict[str, str],
                     sidecar_file: Optional[Dict[str, str]]) -> None:
        ris_bytes = self.dav.download(ris_file["url"])
        ris_text = ris_bytes.decode("utf-8", "replace")
        ris = parse_ris(ris_text)

        sidecar: Optional[Dict[str, Any]] = None
        if sidecar_file:
            try:
                raw_sidecar = self.dav.download(sidecar_file["url"])
                parsed = json.loads(raw_sidecar.decode("utf-8", "replace"))
                if isinstance(parsed, dict):
                    sidecar = parsed
                else:
                    LOG.warning("sidecar %s is not a JSON object; ignoring", sidecar_file["name"])
            except (DavError, ValueError) as exc:
                LOG.warning("could not read sidecar %s: %s", sidecar_file["name"], exc)

        arxiv_id = sidecar_arxiv_id(sidecar) or ris.get("arxiv_id")
        title = sidecar_title(sidecar) or ris.get("title") or ""
        year = sidecar_year(sidecar) or ris.get("year")
        authors = sidecar_authors(sidecar) or ris.get("authors") or []
        thash = title_hash(title)
        stem = ris_file["name"][:-4]
        key = self._key(arxiv_id, thash, stem)
        label = arxiv_id or short(title, 60) or ris_file["name"]

        found = self.ledger.find(key, thash)
        if found:
            found_key, record = found
            status = str(record.get("status") or "")
            if status == "imported":
                LOG.info("already imported: %s (%s)", label, found_key)
                self.skipped += 1
                self._quarantine(ris_file, sidecar_file)
                return
            if status in ("importing", "ambiguous"):
                outcome = self._reconcile(record)
                if outcome == "imported":
                    LOG.info("reconciled in-flight import: %s", label)
                    record["status"] = "imported"
                    record["imported_at"] = utc_now_iso()
                    record.pop("last_error", None)
                    if not self.dry_run:
                        self.ledger.save()
                    self._quarantine(ris_file, sidecar_file)
                    return
                if outcome == "pending":
                    record["status"] = "ambiguous"
                    record["last_error"] = "connector state unverified; local API unavailable"
                    if not self.dry_run:
                        self.ledger.save()
                    LOG.warning(
                        "ambiguous in-flight import left untouched: %s (local API "
                        "unavailable; will not retry to avoid a duplicate)", label,
                    )
                    self.skipped += 1
                    return
                LOG.info("local API confirms %s was not imported; retrying", label)
                key = found_key
                # fall through to import
            elif status == "failed":
                next_retry = _numeric(record.get("next_retry_at"))
                if next_retry is not None and next_retry > now_ts():
                    LOG.info("previous import failed for %s; retrying after %s",
                             label, _dt.datetime.fromtimestamp(next_retry).isoformat(timespec="seconds"))
                    self.skipped += 1
                    return
                key = found_key

        # Zotero 7 local API dedup (also catches imports from before the ledger).
        match = self.zotero.find_match(arxiv_id, title, year, authors)
        if match:
            LOG.info("Zotero library already contains %s; skipping import", label)
            record = {
                "dedup_key": key, "title": title, "title_hash": thash,
                "arxiv_id": arxiv_id, "year": year, "authors": authors,
                "file": ris_file["name"], "sidecar": sidecar_file["name"] if sidecar_file else None,
                "zotero_item_keys": [str(match.get("key"))] if match.get("key") else [],
            }
            if not self.dry_run:
                self.ledger.mark_imported(key, record)
                self.ledger.save()
            self.skipped += 1
            self._quarantine(ris_file, sidecar_file)
            return

        if self.dry_run:
            LOG.info("[dry-run] would import %s (%s)", label, ris_file["name"])
            self.imported += 1
            return

        # Persist in-flight *before* the irreversible POST.
        record = {
            "dedup_key": key,
            "status": "importing",
            "title": title,
            "title_hash": thash,
            "arxiv_id": arxiv_id,
            "year": year,
            "authors": authors,
            "file": ris_file["name"],
            "sidecar": sidecar_file["name"] if sidecar_file else None,
            "started_at": utc_now_iso(),
            "attempts": int((self.ledger.entries.get(key) or {}).get("attempts") or 0) + 1,
        }
        self.ledger.put(key, record)
        self.ledger.save()

        try:
            items = self.zotero.import_ris(ris_bytes)
        except ImportError_ as exc:
            LOG.error("import failed for %s: %s", label, exc)
            self._handle_import_failure(key, record, str(exc))
            if record.get("status") == "imported":
                # The POST landed but its response was lost; reconcile and
                # quarantine immediately instead of waiting for the next cycle.
                self._quarantine(ris_file, sidecar_file)
            return

        item_keys: List[str] = []
        for item in items:
            for item_key in ("key", "itemKey", "id"):
                if item.get(item_key):
                    item_keys.append(str(item[item_key]))
                    break
        record["zotero_item_keys"] = item_keys
        LOG.info("imported %s (%d item%s)", label, len(items), "" if len(items) == 1 else "s")
        self.ledger.mark_imported(key, record)
        self.ledger.save()
        self.imported += 1
        self._quarantine(ris_file, sidecar_file)

    def _handle_import_failure(self, key: str, record: Dict[str, Any], message: str) -> None:
        # A 4xx from the connector is permanent; a transport failure is
        # ambiguous because the POST may have reached Zotero.
        permanent = bool(re.search(r"HTTP (400|404|409|413|415|422)\b", message))
        if not permanent:
            outcome = self._reconcile(record)
            if outcome == "imported":
                LOG.info("import response was lost but Zotero has the item; reconciled")
                record["status"] = "imported"
                record["imported_at"] = utc_now_iso()
                self.ledger.save()
                self.imported += 1
                return
            if outcome == "pending":
                record["status"] = "ambiguous"
                record["last_error"] = message
                self.ledger.save()
                LOG.warning("import outcome unknown; left pending as ambiguous "
                            "(local API unavailable): %s", record.get("file"))
                return
        record["status"] = "failed"
        record["last_error"] = short(message, 240)
        attempts = int(record.get("attempts") or 1)
        record["next_retry_at"] = now_ts() + min(6 * 3600, 300 * (2 ** min(attempts, 5)))
        self.ledger.save()
        self.skipped += 1

    # -- cycle ----------------------------------------------------------
    def run_once(self) -> str:
        self.imported = 0
        self.skipped = 0
        self.processed = 0
        if not self.zotero.ping():
            LOG.warning(
                "Zotero Desktop connector is offline at %s; inbox left untouched "
                "(items will catch up automatically when Zotero is back online)",
                self.zotero.base,
            )
            return "offline"

        # Reconcile crash leftovers before touching any new file.
        self._reconcile_pending_entries()

        pairs = self._group_files()
        LOG.info("WebDAV inbox has %d RIS pair%s", len(pairs), "" if len(pairs) == 1 else "s")
        for ris_file, sidecar_file in pairs:
            try:
                self._handle_pair(ris_file, sidecar_file)
            except WebDAVAuthError:
                raise
            except (DavError, OSError) as exc:
                LOG.error("failed to process %s: %s", ris_file["name"], exc)
                self.skipped += 1
            except Exception as exc:  # keep the watcher alive on one bad pair
                LOG.exception("unexpected error processing %s: %s", ris_file["name"], exc)
                self.skipped += 1
        if not self.dry_run:
            self.ledger.save()
        LOG.info("cycle done: imported=%d skipped=%d quarantined=%d",
                 self.imported, self.skipped, self.processed)
        return "ok"

    def _reconcile_pending_entries(self) -> None:
        pending = [(k, v) for k, v in self.ledger.entries.items()
                   if isinstance(v, dict) and v.get("status") in ("importing", "ambiguous")]
        if not pending:
            return
        available = self.zotero.api_available()
        for key, record in pending:
            if not available:
                if record.get("status") != "ambiguous":
                    record["status"] = "ambiguous"
                    LOG.warning("crash left an in-flight import (%s); marking ambiguous "
                                "until the Zotero local API can verify it", key)
                continue
            match = self.zotero.find_match(
                record.get("arxiv_id"), record.get("title"),
                record.get("year"), record.get("authors") or [],
            )
            if match:
                record["status"] = "imported"
                record["imported_at"] = utc_now_iso()
                record["zotero_item_keys"] = [str(match.get("key"))] if match.get("key") else []
                LOG.info("reconciled pending import %s via local API", key)
            else:
                # Verified absent -> safe to retry on the next file pass.
                record["status"] = "failed"
                record["last_error"] = "in-flight import was not found in Zotero; safe to retry"
                record["next_retry_at"] = 0
        if not self.dry_run:
            self.ledger.save()


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="zotero_webdav_sync.py",
        description=(
            "Research Hub - import Zotero WebDAV inbox RIS records into Zotero "
            "Desktop, with ledger/local-API/title dedup and processed/ quarantine."
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--webdav-url", default=os.environ.get("RH_WEBDAV_URL"),
                        help="WebDAV base URL (env: RH_WEBDAV_URL)")
    parser.add_argument("--user", default=os.environ.get("RH_WEBDAV_USER"),
                        help="WebDAV username (env: RH_WEBDAV_USER)")
    parser.add_argument("--password-env", default="RH_WEBDAV_PASSWORD",
                        help="name of the environment variable holding the WebDAV password")
    parser.add_argument("--inbox", default=os.environ.get("RH_WEBDAV_INBOX", "ResearchHubInbox"),
                        help="inbox collection name/path inside the WebDAV root")
    parser.add_argument("--watch", action="store_true", help="run forever, polling the inbox")
    parser.add_argument("--interval", type=float, default=60.0, help="watch interval in seconds")
    parser.add_argument("--once", action="store_true", help="run a single cycle (default)")
    parser.add_argument("--dry-run", action="store_true",
                        help="report what would happen without importing or moving anything")
    parser.add_argument("--zotero-port", type=int, default=23119,
                        help="Zotero Desktop local connector port")
    parser.add_argument("--state", default="~/.research_hub/zotero_sync_state.json",
                        help="JSON dedup ledger / in-flight journal path")
    parser.add_argument("--verbose", "-v", action="store_true", help="debug logging")
    return parser


def resolve_config(args: argparse.Namespace) -> Dict[str, Any]:
    if args.watch and args.once:
        raise ConfigError("--watch and --once are mutually exclusive")
    if args.interval is None or args.interval < 1:
        raise ConfigError("--interval must be >= 1 second")
    if not (1 <= int(args.zotero_port) <= 65535):
        raise ConfigError("--zotero-port must be 1..65535")
    webdav_url = (args.webdav_url or "").strip()
    if not webdav_url:
        raise ConfigError("--webdav-url is required (or set RH_WEBDAV_URL)")
    parsed = urllib.parse.urlsplit(webdav_url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ConfigError("--webdav-url must be an absolute http(s) URL")
    if parsed.username or parsed.password:
        raise ConfigError("--webdav-url must not embed credentials; use --user / --password-env")
    if parsed.query or parsed.fragment:
        raise ConfigError("--webdav-url must not contain a query string or fragment")
    if parsed.scheme == "http":
        host = (parsed.hostname or "").lower()
        try:
            address = ipaddress.ip_address(host)
            private = address.is_loopback or address.is_private
        except ValueError:
            private = host == "localhost"
        if not private:
            raise ConfigError("plain HTTP WebDAV is allowed only for loopback/private LAN hosts")
    user = (args.user or "").strip()
    if not user:
        raise ConfigError("--user is required (or set RH_WEBDAV_USER)")

    password_env = (args.password_env or "").strip()
    if not password_env or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,127}", password_env):
        raise ConfigError("--password-env must name an environment variable")
    password = os.environ.get(password_env)
    if not password:
        raise ConfigError(
            "WebDAV password environment variable %s is not set" % password_env
        )

    inbox = (args.inbox or "").strip()
    if not inbox:
        raise ConfigError("--inbox must not be empty")
    if (len(inbox) > 120 or inbox in (".", "..") or ".." in inbox or
            any(ch in "/\\\x00" or ord(ch) < 32 for ch in inbox)):
        raise ConfigError("--inbox must be a safe single directory name")
    state = os.path.abspath(os.path.expanduser(args.state))
    return {
        "webdav_url": webdav_url,
        "user": user,
        "password": password,
        "inbox": inbox.strip("/"),
        "state": state,
        "watch": bool(args.watch),
        "interval": float(args.interval),
        "dry_run": bool(args.dry_run),
        "zotero_port": int(args.zotero_port),
    }


def configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(message)s", "%H:%M:%S"))
    root = logging.getLogger("rh")
    root.handlers[:] = [handler]
    root.setLevel(level)
    root.propagate = False


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    configure_logging(args.verbose)
    try:
        cfg = resolve_config(args)
    except ConfigError as exc:
        LOG.error("configuration error: %s", exc)
        return 2

    try:
        lock_handle = acquire_lock(cfg["state"])
    except OSError as exc:
        LOG.error("configuration error: cannot use state path %s (%s)", cfg["state"], exc)
        return 2
    if lock_handle is None:
        LOG.warning("another zotero_webdav_sync.py is already running (lock: %s.lock)", cfg["state"])
        return 0

    stop = threading.Event()

    def _stop(_signum, _frame):
        stop.set()

    try:
        signal.signal(signal.SIGINT, _stop)
        signal.signal(signal.SIGTERM, _stop)
    except (ValueError, OSError):  # pragma: no cover - non-main thread
        pass

    try:
        ledger = Ledger(cfg["state"])
        dav = DavClient(cfg["webdav_url"], cfg["user"], cfg["password"], cfg["inbox"])
        zotero = ZoteroLocal(cfg["zotero_port"])
        syncer = Syncer(dav, zotero, ledger, dry_run=cfg["dry_run"])
        LOG.info("Research Hub Zotero sync -> %s/%s (state: %s%s)",
                 dav.inbox_url, "", cfg["state"], ", dry-run" if cfg["dry_run"] else "")

        if not cfg["watch"]:
            try:
                syncer.run_once()
            except WebDAVAuthError as exc:
                LOG.error("%s", exc)
                return 3
            except DavError as exc:
                LOG.error("%s", exc)
                return 1
            return 0

        while not stop.is_set():
            started = time.monotonic()
            try:
                syncer.run_once()
            except WebDAVAuthError as exc:
                LOG.error("%s", exc)
                return 3
            except DavError as exc:
                LOG.error("%s", exc)
            except Exception as exc:  # never let the watcher die silently
                LOG.exception("unexpected cycle failure: %s", exc)
            elapsed = time.monotonic() - started
            wait = max(1.0, cfg["interval"] - elapsed)
            LOG.debug("next poll in %.0fs", wait)
            stop.wait(wait)
        LOG.info("stopped")
        return 0
    finally:
        release_lock(lock_handle)


if __name__ == "__main__":
    sys.exit(main())
