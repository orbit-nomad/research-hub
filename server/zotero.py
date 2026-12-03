from __future__ import annotations

from base64 import b64encode
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import re
import shlex
from threading import Lock
from urllib.error import HTTPError
from urllib.parse import quote, unquote, urlencode, urljoin, urlsplit
from uuid import uuid4
from xml.etree import ElementTree as ET

from . import net, papers, storage
from .assistant import _url
from .config import redact, remember_secrets, settings

API_BASE = "https://api.zotero.org"
MAX_ATTEMPTS = 5
_active = set()
_lock = Lock()
_SYNC = "python3 scripts/zotero_webdav_sync.py --watch"
_PUBLIC_FIELDS = ("id", "mode", "status", "dedup_key", "zotero_item_key", "remote_path", "attempts", "last_error", "updated_at")


def dedup_key(paper):
    arxiv = papers.arxiv_id(paper.get("id") or paper.get("arxiv_url"))
    if not arxiv:
        raise storage.invalid("paper_id", "valid arXiv identity required")
    return "arxiv:" + arxiv


def build_ris(paper):
    venue = f"{paper['venue']} {paper['venue_year']}"
    fields = [("TY", "CONF"), ("TI", paper["title"]), *(("AU", author) for author in paper["authors"]),
              ("PY", paper["venue_year"]), ("DA", (paper.get("published_at") or "")[:10].replace("-", "/")),
              ("T2", venue), ("AB", paper.get("abstract")), ("UR", paper["arxiv_url"]), ("L1", paper["pdf_url"]),
              ("DO", paper.get("doi")), *(("KW", topic) for topic in paper.get("topics", [])),
              ("N1", "ResearchHub-Key: " + dedup_key(paper))]
    return "\r\n".join(f"{name}  - {' '.join(str(value).split())}" for name, value in fields if value) + "\r\nER  - \r\n"


def _cfg():
    return settings().get("zotero")


def _api_valid(cfg):
    return bool(cfg["api_key"] and re.fullmatch(r"[0-9]{1,32}", cfg["library_id"]) and
                cfg["library_type"] in ("user", "group") and
                (not cfg["collection_key"] or re.fullmatch(r"[A-Z0-9]{8}", cfg["collection_key"])))


def _dav_url(cfg):
    if not cfg["webdav_url"] or not re.fullmatch(r"[^/\\?#%\x00-\x1f]{1,120}", cfg["webdav_inbox"]) or (
            cfg["webdav_inbox"] in (".", "..") or ":" in cfg["webdav_user"]):
        return None
    try:
        base = _url(cfg["webdav_url"], "webdav_url", relay=True)
    except storage.APIError:
        return None
    return base + "/" + quote(cfg["webdav_inbox"], safe="") + "/"


def _mode(cfg, wanted):
    if wanted not in ("auto", "api", "webdav"):
        raise storage.invalid("mode", "expected auto, api or webdav")
    chosen = cfg["mode"] if wanted == "auto" else wanted
    if chosen == "auto":
        chosen = "api" if _api_valid(cfg) else "webdav" if _dav_url(cfg) else "none"
    if chosen == "api" and _api_valid(cfg) or chosen == "webdav" and _dav_url(cfg):
        return chosen
    raise storage.APIError(409, "not_configured", "Zotero destination is not configured")


def _destination(cfg, mode):
    resource = cfg["library_type"] + ":" + cfg["library_id"] if mode == "api" else _dav_url(cfg) + "|" + cfg["webdav_user"]
    return sha256((mode + ":" + resource).encode()).hexdigest()[:32]


def _api(cfg, url, *, method="GET", body=None, write_token=None):
    key = cfg["api_key"]
    remember_secrets(key)
    headers = {"Zotero-API-Key": key, "Zotero-API-Version": "3"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    if write_token:
        headers["Zotero-Write-Token"] = write_token
    return net.fetch(API_BASE + url, method=method, headers=headers, retries=0, pinned_origin=API_BASE,
                     data=storage.dumps(body).encode() if body is not None else None)


def _dav(cfg, url, *, method="GET", headers=None, data=None):
    root = _dav_url(cfg)
    assert root is not None
    if net.origin(url) != net.origin(root) or not urlsplit(url).path.startswith(urlsplit(root).path):
        raise storage.APIError(502, "upstream_error", "WebDAV URL escaped the configured inbox")
    headers = dict(headers or {})
    if cfg["webdav_user"] or cfg["webdav_password"]:
        auth = b64encode((cfg["webdav_user"] + ":" + cfg["webdav_password"]).encode()).decode()
        remember_secrets(cfg["webdav_password"], auth)
        headers["Authorization"] = "Basic " + auth
    return net.fetch(url, method=method, headers=headers, data=data, retries=0, pinned_origin=root, allow_private=True)


def _ensure_inbox(cfg):
    url = _dav_url(cfg)
    try:
        _dav(cfg, url, method="PROPFIND", headers={"Depth": "0"})
    except HTTPError as exc:
        if exc.code != 404:
            raise
        try:
            _dav(cfg, url, method="MKCOL")
        except HTTPError as create:
            if create.code not in (405, 409, 412):
                raise
            _dav(cfg, url, method="PROPFIND", headers={"Depth": "0"})


def _pending(cfg):
    root = _dav_url(cfg)
    data = _dav(cfg, root, method="PROPFIND", headers={"Depth": "1"}).body
    doc = ET.fromstring(data)
    origin = net.origin(root)
    path = unquote(urlsplit(root).path)
    files = set()
    for href in doc.findall(".//{DAV:}href"):
        link = urljoin(root, href.text or "")
        try:
            if net.origin(link) != origin:
                continue
        except OSError:
            continue
        raw = unquote(urlsplit(link).path)
        tail = raw.removeprefix(path)
        if raw.startswith(path) and re.fullmatch(r"arxiv-\d{4}\.\d{4,5}\.ris", tail):
            files.add(tail)
    return len(files)


def _row(ident, db=None):
    db = db if db is not None else storage.hub_db()
    row = db.execute("SELECT * FROM zotero_queue WHERE id=?", (ident,)).fetchone()
    if row is None:
        raise storage.not_found("Zotero queue item not found")
    return dict(row)


def _public(row):
    return {key: row[key] for key in _PUBLIC_FIELDS}


def _items_path(cfg):
    kind = "groups" if cfg["library_type"] == "group" else "users"
    return f"/{kind}/{cfg['library_id']}/items"


def _matches(data, paper):
    if not isinstance(data, dict):
        return False
    key = dedup_key(paper)
    arxiv = paper["id"]
    if papers.arxiv_id(data.get("url")) == arxiv or str(data.get("DOI", "")).casefold() == "10.48550/arxiv." + arxiv:
        return True
    fields = [data.get("extra", ""), *(row.get("tag", "") for row in (data.get("tags") or []) if isinstance(row, dict))]
    return any(re.search(r"(?<![\w.])" + re.escape(key) + r"(?![\w.])", str(text), re.I) for text in fields)


def _check_api(cfg, paper):
    query = urlencode({"q": paper["id"], "qmode": "everything", "limit": 100})
    rows = _api(cfg, _items_path(cfg) + "?" + query).json()
    if not isinstance(rows, list):
        raise ValueError("Unexpected Zotero search response")
    for row in rows:
        if isinstance(row, dict) and _matches(row.get("data", row), paper):
            return row.get("key") or row.get("data", {}).get("key")
    return None


def _zotero_item(paper, cfg):
    creators = []
    for author in paper["authors"]:
        name = str(author).strip().rsplit(" ", 1)
        creator = {"firstName": name[0], "lastName": name[-1]} if len(name) == 2 else {"name": name[0]}
        creators.append(dict(creator, creatorType="author"))
    return {"itemType": "conferencePaper", "title": paper["title"], "creators": creators,
            "abstractNote": paper.get("abstract", ""), "date": (paper.get("published_at") or "")[:10] or str(paper["venue_year"]),
            "conferenceName": f"{paper['venue']} {paper['venue_year']}", "url": paper["arxiv_url"],
            "extra": "ResearchHub-Key: " + dedup_key(paper), "tags": [{"tag": topic} for topic in paper.get("topics", [])],
            "collections": [cfg["collection_key"]] if cfg["collection_key"] else []}


class ItemFailure(Exception):
    def __init__(self, status, headers=None):
        self.status = status
        self.headers = headers or {}
        super().__init__(f"Zotero upstream returned {status}")


def _save_api(cfg, paper, row):
    if key := _check_api(cfg, paper):
        return {"status": "duplicate", "zotero_item_key": key}
    try:
        response = _api(cfg, _items_path(cfg), method="POST", body=[_zotero_item(paper, cfg)],
                        write_token=row["write_token"])
    except HTTPError as exc:
        if exc.code == 412 and (key := _check_api(cfg, paper)):
            return {"status": "duplicate", "zotero_item_key": key}
        raise
    result = response.json()
    if not isinstance(result, dict) or any(
            field in result and not isinstance(result[field], dict)
            for field in ("failed", "successful", "success", "unchanged")):
        raise ItemFailure(502, response.headers)
    error = result.get("failed", {}).get("0")
    if error:
        code = error.get("code") if isinstance(error, dict) else None
        status = int(code) if re.fullmatch(r"[45]\d{2}", str(code)) else 502
        if status == 412 and (key := _check_api(cfg, paper)):
            return {"status": "duplicate", "zotero_item_key": key}
        raise ItemFailure(status, response.headers)
    item = (result.get("successful") or {}).get("0") or {}
    key = (item.get("key") if isinstance(item, dict) else None) or result.get("success", {}).get("0") or (
        result.get("unchanged", {}).get("0"))
    if not isinstance(key, str) or not re.fullmatch(r"[A-Z0-9]{8}", key):
        raise ItemFailure(502, response.headers)
    return {"status": "sent", "zotero_item_key": key}


def _verify_sidecar(response, ident):
    obj = response.json()
    return isinstance(obj, dict) and obj.get("dedup_key") == "arxiv:" + ident


def _save_dav(cfg, paper, row):
    _ensure_inbox(cfg)
    root = _dav_url(cfg)
    ident = paper["id"]
    name = "arxiv-" + ident
    key = dedup_key(paper)
    body = {"dedup_key": key, "paper_id": ident, "title": paper["title"], "venue": paper["venue"],
            "venue_year": paper["venue_year"], "url": paper["arxiv_url"], "created_at": row["created_at"]}
    resources = [(name + ".json", storage.dumps(body).encode(), "application/json"),
                 (name + ".ris", build_ris(paper).encode(), "application/x-research-info-systems")]
    duplicate = False
    for filename, data, content_type in resources:
        link = root + filename
        try:
            _dav(cfg, link, method="PUT", headers={"If-None-Match": "*", "Content-Type": content_type}, data=data)
        except HTTPError as exc:
            if exc.code != 412:
                raise
            response = _dav(cfg, link)
            match = (_verify_sidecar(response, ident) if filename.endswith(".json") else
                     bool(re.search(r"^N1  - ResearchHub-Key: " + re.escape(key) + r"\r?$", response.text(), re.M)))
            if not match:
                raise ItemFailure(409) from None
            duplicate = True
    path = unquote(urlsplit(root + name + ".ris").path)
    return {"status": "duplicate" if duplicate else "sent", "remote_path": path}


def _source(mode, *, success=False, error=None, count=None):
    state = storage.source_state_get("zotero:" + mode)
    now = storage.now_iso()
    fields = {"last_attempt_at": now, "last_error": error, "source_mode": "live" if success else "cached",
              "consecutive_failures": 0 if success else state["consecutive_failures"] + 1}
    if success:
        fields["last_success_at"] = now
    if count is not None:
        fields["item_count"] = count
    storage.source_state_set("zotero:" + mode, **fields)


def _later(seconds):
    return storage.iso_utc(datetime.now(timezone.utc) + timedelta(seconds=seconds))


def _claim(ident, cfg, *, manual=False, retry=False):
    db = storage.hub_db()
    with _lock:
        if ident in _active:
            return _public(_row(ident, db))
        with storage.tx(db):
            row = _row(ident, db)
            if row["status"] in ("sent", "duplicate"):
                return _public(row)
            if not manual and (row["status"] == "failed" or row["next_attempt_at"] and row["next_attempt_at"] > storage.now_iso()):
                return _public(row)
            if _destination(cfg, _mode(cfg, row["mode"])) != row["destination_id"]:
                raise storage.APIError(409, "not_configured", "The original Zotero destination is unavailable")
            if net.is_offline():
                raise storage.APIError(503, "offline", "Zotero is unavailable in offline mode")
            attempts = (0 if retry and row["status"] == "failed" else row["attempts"]) + 1
            db.execute("""UPDATE zotero_queue SET status='queued',attempts=?,updated_at=?,next_attempt_at=NULL WHERE id=?""",
                       (attempts, storage.now_iso(), ident))
            _active.add(ident)
    try:
        paper = papers.get_paper(row["paper_id"])
        mode = row["mode"]
        try:
            result = (_save_api if mode == "api" else _save_dav)(cfg, paper, row)
            if mode == "webdav":
                try:
                    _source(mode, success=True, count=_pending(cfg))
                except (OSError, ValueError, ET.ParseError):
                    _source(mode, success=True)
            else:
                _source(mode, success=True)
            fields = dict(result, last_error=None, next_attempt_at=None)
            rejected = None
        except (HTTPError, ItemFailure, OSError, ValueError, ET.ParseError) as exc:
            status = exc.code if isinstance(exc, HTTPError) else exc.status if isinstance(exc, ItemFailure) else 502
            temporary = status in (408, 412, 429) or 500 <= status <= 599
            message = f"Zotero upstream returned HTTP {status}" if isinstance(exc, (HTTPError, ItemFailure)) else "Zotero response was unavailable or invalid"
            _source(mode, error=message)
            delay = min(3600, 60 * 2**min(attempts - 1, 6))
            headers = getattr(exc, "headers", {}) or {}
            retry_after = headers.get("Backoff") or headers.get("Retry-After")
            if retry_after:
                delay = max(delay, net._retry_delay({"Retry-After": retry_after}, maximum=86400))
            queued = temporary and attempts < MAX_ATTEMPTS
            fields = {"status": "queued" if queued else "failed", "last_error": message,
                      "next_attempt_at": _later(delay) if queued else None}
            rejected = None if queued else storage.APIError(502, "upstream_error", message, {"upstream": "zotero", "status": status})
        fields["updated_at"] = storage.now_iso()
        db.execute("UPDATE zotero_queue SET " + ",".join(key + "=?" for key in fields) + " WHERE id=?",
                   (*fields.values(), ident))
        if rejected:
            raise rejected
        return _public(_row(ident, db))
    finally:
        with _lock:
            _active.discard(ident)


def save(paper_id, mode="auto"):
    paper = papers.get_paper(paper_id)
    cfg = _cfg()
    mode = _mode(cfg, mode)
    destination = _destination(cfg, mode)
    key = dedup_key(paper)
    db = storage.hub_db()
    with storage.tx(db):
        row = db.execute("SELECT id FROM zotero_queue WHERE mode=? AND destination_id=? AND dedup_key=?",
                         (mode, destination, key)).fetchone()
        ident = row["id"] if row else uuid4().hex
        if not row:
            if net.is_offline():
                raise storage.APIError(503, "offline", "Zotero is unavailable in offline mode")
            now = storage.now_iso()
            storage.upsert(db, "zotero_queue", {"id": ident, "paper_id": paper_id, "mode": mode, "status": "queued",
                           "dedup_key": key, "destination_id": destination, "write_token": uuid4().hex,
                           "created_at": now, "updated_at": now})
    item = _claim(ident, cfg)
    if item["status"] == "failed":
        raise storage.APIError(502, "upstream_error", item["last_error"] or "Zotero save failed", {"upstream": "zotero"})
    return item


def retry_failed():
    if net.is_offline():
        return {"attempted": 0}
    db = storage.hub_db()
    rows = db.execute("""SELECT id FROM zotero_queue WHERE status='queued' AND attempts<? AND
                         (next_attempt_at IS NULL OR next_attempt_at<=?) ORDER BY updated_at,id LIMIT 10""",
                      (MAX_ATTEMPTS, storage.now_iso())).fetchall()
    count = 0
    for row in rows:
        try:
            _claim(row["id"], _cfg())
            count += 1
        except storage.APIError:
            continue
    cfg = _cfg()
    if _dav_url(cfg):
        try:
            _source("webdav", success=True, count=_pending(cfg))
        except (OSError, ValueError, ET.ParseError):
            pass
    return {"attempted": count}


def status():
    cfg = _cfg()
    try:
        effective = _mode(cfg, "auto")
    except storage.APIError:
        effective = "none"
    api = storage.source_state_get("zotero:api")
    dav = storage.source_state_get("zotero:webdav")
    queue = {state: 0 for state in ("queued", "failed", "sent", "duplicate")}
    queue.update({row[0]: row[1] for row in storage.hub_db().execute("SELECT status,count(*) FROM zotero_queue GROUP BY status")})
    dav_url = _dav_url(cfg)
    command = _SYNC
    if dav_url:
        command += " --webdav-url " + shlex.quote(cfg["webdav_url"]) + " --inbox " + shlex.quote(cfg["webdav_inbox"])
        if cfg["webdav_user"]:
            command += " --user " + shlex.quote(cfg["webdav_user"])
    return {"mode": cfg["mode"], "effective_mode": effective,
            "api": {"configured": _api_valid(cfg), "library_id": cfg["library_id"], "library_type": cfg["library_type"],
                    "has_api_key": bool(cfg["api_key"]), "last_ok_at": api["last_success_at"], "last_error": api["last_error"]},
            "webdav": {"configured": bool(dav_url), "url": cfg["webdav_url"] if dav_url else "", "inbox": cfg["webdav_inbox"],
                       "pending_remote": dav["item_count"] if dav["last_success_at"] and dav_url else None,
                       "last_ok_at": dav["last_success_at"], "last_error": dav["last_error"]},
            "queue": queue, "sync_command": command}


def _test(mode):
    cfg = _cfg()
    mode = _mode(cfg, mode)
    if net.is_offline():
        return {"ok": False, "detail": "Offline mode"}
    try:
        if mode == "api":
            _api(cfg, "/keys/current")
            _source(mode, success=True)
        else:
            _ensure_inbox(cfg)
            _source(mode, success=True, count=_pending(cfg))
        return {"ok": True, "detail": "Zotero destination is reachable"}
    except (OSError, ValueError, ET.ParseError) as exc:
        detail = "Upstream HTTP " + str(exc.code) if isinstance(exc, HTTPError) else "Could not reach Zotero"
        _source(mode, error=detail)
        return {"ok": False, "detail": detail}


def register_routes(router):
    from .app import HTTPResponse, validate

    router.add("GET", "/api/zotero/status", lambda ctx: status())

    @router.add("POST", "/api/zotero/save")
    def save_route(ctx):
        validate(ctx.body, {"paper_id": lambda val: isinstance(val, str) and bool(re.fullmatch(papers.ARXIV_ID, val)),
                            "mode": str})
        if "paper_id" not in ctx.body:
            raise storage.invalid("paper_id", "required")
        item = save(ctx.body["paper_id"], ctx.body.get("mode", "auto"))
        return HTTPResponse(202 if item["status"] == "queued" else 200, item)

    @router.add("GET", "/api/zotero/queue")
    def queue(ctx):
        statuses = ctx.csv("status", ("queued", "sent", "duplicate", "failed"))
        where = ["q.status IN (" + ",".join("?" for _ in statuses) + ")"] if statuses else []
        rows, paging = storage.page(storage.hub_db(), "zotero_queue q JOIN papers p ON q.paper_id=p.id", where,
                                    statuses, "q.updated_at DESC,q.id", columns="q.*,p.title AS paper_title", **ctx.paging())
        return {"items": [dict(_public(row), paper_title=row["paper_title"], paper_id=row["paper_id"]) for row in rows], **paging}

    @router.add("POST", "/api/zotero/queue/{id}/retry")
    def retry(ctx, id):
        validate(ctx.body, {})
        item = _claim(id, _cfg(), manual=True, retry=True)
        return HTTPResponse(202 if item["status"] == "queued" else 200, item)

    @router.add("POST", "/api/zotero/test")
    def test(ctx):
        validate(ctx.body, {"mode": lambda value: value in ("api", "webdav")})
        if "mode" not in ctx.body:
            raise storage.invalid("mode", "required")
        return _test(ctx.body["mode"])
