from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import math
import mimetypes
import os
from pathlib import Path
import platform
import re
import socket
import sqlite3
import sys
from threading import Event, Lock, Thread
import time
from urllib.parse import parse_qs, unquote, urlsplit
from uuid import uuid4

from . import __version__, feeds, ideas, net, papers, storage
from .config import Settings, is_loopback, load_config, redact, remember_secrets, remember_stored_secrets
from .storage import APIError, invalid, not_found


LOG = logging.getLogger("research_hub")
CLIENT_DISCONNECTS = (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, TimeoutError)
WEB_ROOT = Path(__file__).resolve().parent.parent / "web"
SECURITY = {
    "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; "
       "font-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
STATIC_EXTENSIONS = {".html", ".js", ".css", ".json", ".webmanifest", ".svg", ".png", ".ico",
                     ".woff2", ".woff", ".ttf", ".txt"}
STATIC_TYPES = {".webmanifest": "application/manifest+json", ".js": "text/javascript", ".woff2": "font/woff2"}
_SLUG = r"[A-Za-z0-9_-]{1,96}"
_SAFE_ID = r"[0-9]{1,19}"
_METHODS = ("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS")
_STATE_CHANGES = {"POST", "PUT", "PATCH", "DELETE"}
_ALLOWED_ORIGIN_HEADERS = {"authorization", "content-type", "if-none-match", "last-event-id"}
_INGEST_PATH = re.compile(r"/api/telemetry/(?:metrics|runs|nodes/[a-z0-9][a-z0-9_-]{0,31}/report)\Z")


def _shape(value, depth=0):
    if depth > 20:
        raise invalid("body", "JSON nesting exceeds 20 levels")
    if type(value) is float and not math.isfinite(value):
        raise invalid("body", "numbers must be finite")
    if isinstance(value, str):
        try:
            value.encode("utf-8")
        except UnicodeEncodeError:
            raise invalid("body", "invalid Unicode string") from None
    if isinstance(value, dict):
        for key, item in value.items():
            _shape(key, depth + 1)
            _shape(item, depth + 1)
    elif isinstance(value, list):
        for item in value:
            _shape(item, depth + 1)


def validate(body, schema=None):
    """Validate a JSON object against field types or predicates."""
    if not isinstance(body, dict):
        raise invalid("body", "expected a JSON object")
    _shape(body)
    if schema is None:
        return body
    for key, value in body.items():
        if key not in schema:
            raise invalid(key, "unknown field")
        rule = schema[key]
        if isinstance(rule, type):
            valid = type(value) is rule
        elif isinstance(rule, tuple):
            valid = type(value) in rule
        else:
            valid = rule(value)
        if not valid:
            raise invalid(key, "invalid type or value")
    return body


def safe_join(web_root, url_path):
    root = os.path.realpath(web_root)
    path = unquote(url_path)
    if "\0" in path or "\\" in path or any(segment.startswith(".") for segment in path.split("/")):
        return None
    resolved = os.path.realpath(os.path.join(root, path.lstrip("/")))
    if os.path.commonpath([root, resolved]) != root:
        return None
    suffix = Path(resolved).suffix.lower()
    if suffix not in STATIC_EXTENSIONS or Path(path).suffix.lower() not in STATIC_EXTENSIONS:
        return None
    if any(segment.startswith(".") for segment in Path(resolved).relative_to(root).parts):
        return None
    return Path(resolved)


class Router:
    def __init__(self):
        self.routes = []

    def add(self, method, path, handler=None):
        def register(callback):
            pattern = path
            if not hasattr(path, "fullmatch"):
                defaults = {"paper_id": papers.ARXIV_ID, "idea_id": _SAFE_ID, "revision": _SAFE_ID}
                segments = []
                for piece in path.split("/"):
                    if piece.startswith("{") and piece.endswith("}"):
                        name = piece[1:-1]
                        segments.append(f"(?P<{name}>{defaults.get(name, _SLUG)})")
                    else:
                        segments.append(re.escape(piece))
                pattern = re.compile("/".join(segments))
            self.routes.append((method.upper(), pattern, callback))
            return callback
        return register(handler) if handler is not None else register

    route = add

    def methods(self, path):
        methods = {verb for verb, pattern, _ in self.routes if pattern.fullmatch(path)}
        if "GET" in methods:
            methods.add("HEAD")
        return methods

    def match(self, method, path):
        method = "GET" if method == "HEAD" else method
        for verb, pattern, handler in self.routes:
            if match := pattern.fullmatch(path):
                if method == verb:
                    return handler, match.groupdict()
        if self.methods(path):
            raise APIError(405, "method_not_allowed", "Method is not available for this route")
        raise not_found()


@dataclass
class HTTPResponse:
    status: int
    data: object = None
    headers: dict = field(default_factory=dict)


@dataclass
class Context:
    handler: object
    path: str
    query: dict
    body: dict
    params: dict

    @property
    def server(self):
        return self.handler.server

    @property
    def cfg(self):
        return self.server.cfg

    @property
    def jobs(self):
        return self.server.jobs

    @property
    def settings(self):
        return self.server.settings

    @property
    def public_url(self):
        return self.settings.get("widget.public_url") or self.handler.request_origin()

    def text(self, key, default=None, *, max_length=200):
        value = self.query.get(key, default)
        if value is not None and (len(value) > max_length or "\0" in value):
            raise invalid(key, f"expected up to {max_length} characters")
        return value

    def number(self, key, default=None, *, lo=0, hi=2**63 - 1, clamp=False):
        value = self.query.get(key)
        if value is None:
            return default
        return _integer(value, key, lo, hi, clamp=clamp)

    def bool(self, key, default=None):
        value = self.query.get(key)
        if value is None:
            return default
        if value not in ("true", "false"):
            raise invalid(key, "expected true or false")
        return value == "true"

    def csv(self, key, choices):
        value = self.text(key, max_length=500)
        if value is None:
            return ()
        values = tuple(dict.fromkeys(part.strip() for part in value.split(",")))
        if any(part not in choices for part in values):
            raise invalid(key, "unknown filter value")
        return values

    def paging(self, default=50, maximum=200):
        return {"limit": self.number("limit", default, lo=1, hi=maximum, clamp=True),
                "offset": self.number("offset", 0)}


def _integer(value, field, lo, hi, *, clamp=False):
    if not re.fullmatch(r"[0-9]{1,19}", value):
        raise invalid(field, "expected a bounded integer")
    number = int(value)
    if number < lo or number > hi and not clamp:
        raise invalid(field, f"expected an integer between {lo} and {hi}")
    return min(number, hi)


class Job:
    def __init__(self, job_id, runner):
        self.id, self.runner = job_id, runner

    def update(self, progress, message=None):
        storage.hub_db().execute("UPDATE jobs SET progress=?,message=? WHERE id=?",
                                 (max(0., min(1., progress)), redact(message)[:400] if message else None, self.id))


class JobRunner:
    LONG = {"reading_generate", "collab_run"}
    SOURCES = {"radar_refresh", "news_refresh", "deadlines_refresh", "zotero_retry", "gpu_poll_ssh"}

    def __init__(self, cfg, capacity=32):
        self.cfg, self.capacity = cfg, capacity
        self._lock = Lock()
        self._active = {}
        self._closed = False
        self._short = ThreadPoolExecutor(max_workers=1, thread_name_prefix="rh-refresh")
        self._sources = ThreadPoolExecutor(max_workers=1, thread_name_prefix="rh-source")
        self._long = ThreadPoolExecutor(max_workers=2, thread_name_prefix="rh-worker")

    def submit(self, kind, ref_id, fn, *, prepare=None):
        db = storage.hub_db()
        key = kind, ref_id
        with self._lock:
            if key in self._active:
                raise APIError(409, "job_already_running", "This job is already active",
                               {"job": get_job(self._active[key])})
            if self._closed or len(self._active) >= self.capacity:
                raise APIError(503, "busy", "Job queue is full")
            if kind == "gpu_poll_ssh" and any(active[0] == kind for active in self._active):
                raise APIError(503, "busy", "An SSH poll is already queued")
            if kind in self.LONG | self.SOURCES and len(self._active) >= max(1, self.capacity - 1):
                raise APIError(503, "busy", "Job queue is full")
            job_id = uuid4().hex
            with storage.tx(db):
                db.execute("INSERT INTO jobs(id,kind,ref_id,status,created_at) VALUES (?,?,?,'queued',?)",
                           (job_id, kind, ref_id, storage.now_iso()))
                if prepare:
                    prepare(db, job_id)
                queued = get_job(job_id)
            self._active[key] = job_id
            pool = self._long if kind in self.LONG else self._sources if kind in self.SOURCES else self._short
            pool.submit(self._run, key, job_id, fn)
            return queued

    def _run(self, key, job_id, fn):
        storage.bind_data_dir(self.cfg.data_dir)
        net.configure(self.cfg)
        try:
            db = storage.hub_db()
            try:
                db.execute("UPDATE jobs SET status='running',started_at=?,attempts=attempts+1 WHERE id=?",
                           (storage.now_iso(), job_id))
                result = fn(Job(job_id, self))
                db.execute("""UPDATE jobs SET status='succeeded',progress=1,result_json=?,finished_at=?,
                              message=NULL WHERE id=?""", (storage.dumps(result), storage.now_iso(), job_id))
            except Exception as exc:
                db.execute("UPDATE jobs SET status='failed',error=?,finished_at=? WHERE id=?",
                           (redact(str(exc))[:400], storage.now_iso(), job_id))
                if not isinstance(exc, APIError):
                    LOG.exception("Job failed (%s)", key[0])
        finally:
            storage.close_connections()
            with self._lock:
                self._active.pop(key, None)

    def close(self):
        with self._lock:
            self._closed = True
        self._long.shutdown(wait=True)
        self._sources.shutdown(wait=True)
        self._short.shutdown(wait=True)


def get_job(job_id):
    row = storage.hub_db().execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    if row is None:
        raise not_found("Job not found")
    return storage.decoded_row(row)


def _queue_reading(runner, paper_id, channel_id=None, force=False):
    paper = papers.get_paper(paper_id)
    if not paper["abstract"].strip():
        raise APIError(422, "unprocessable", "Paper has no abstract to read")
    channel = papers.choose_channel(channel_id)
    if channel_id and not channel:
        raise APIError(409, "not_configured", "Reading channel is disabled or missing")
    papers.check_channel(channel, explicit=channel_id is not None)
    reading = {}

    def prepare(db, job_id):
        current = papers.get_reading(paper_id)
        if current["status"] == "ready" and not force:
            raise APIError(409, "invalid_state", "Reading is already ready")
        papers.queue_reading(db, paper_id, job_id)
        reading.update(papers.get_reading(paper_id))

    job = runner.submit("reading_generate", paper_id,
                        lambda ctx: papers.generate_reading(paper_id, channel_id, force, ctx), prepare=prepare)
    return {"job": job, "reading": reading}


def _refresh_radar(job, cfg):
    result = papers.refresh_radar(job, cfg)
    count = Settings().get("papers.auto_read_count")
    for paper_id in result["reading_candidates"][:count]:
        try:
            _queue_reading(job.runner, paper_id)
        except APIError:
            continue
    return result


def _interrupted():
    db = storage.hub_db()
    with storage.tx(db):
        db.execute("""UPDATE jobs SET status='failed',error='Interrupted by server restart',finished_at=?
                      WHERE status IN ('queued','running')""", (storage.now_iso(),))
        db.execute("""UPDATE readings SET status=CASE WHEN version>0 THEN 'ready' ELSE 'failed' END,
                     error=CASE WHEN version>0 THEN NULL ELSE 'Interrupted by server restart' END
                     WHERE status IN ('queued','running')""")
        db.execute("""UPDATE assistant_messages SET status='error',error='Interrupted by server restart',completed_at=?
                      WHERE status IN ('pending','streaming')""", (storage.now_iso(),))
        db.execute("""UPDATE collab_runs SET status='paused',pause_reason='interrupted',updated_at=?
                      WHERE status IN ('queued','running')""", (storage.now_iso(),))
        db.execute("""UPDATE collab_turns SET status='paused',error='Interrupted by server restart'
                      WHERE status='running'""")


class Scheduler(Thread):
    def __init__(self, server):
        super().__init__(name="rh-scheduler", daemon=True)
        self.server = server
        self.stop_event = Event()
        self._ticks = {}

    def stop(self):
        self.stop_event.set()
        if self.is_alive():
            self.join()

    def _submit(self, kind, ref_id, fn):
        try:
            self.server.jobs.submit(kind, ref_id, fn)
            return True
        except APIError:
            return False

    def _periodic(self, kind, interval, fn, ref_id=None):
        key = kind, ref_id
        now = time.monotonic()
        if now >= self._ticks.get(key, 0) and self._submit(kind, ref_id, fn):
            self._ticks[key] = now + interval

    @staticmethod
    def _due(source, seconds):
        info = storage.source_state_get(source)
        last = info["last_attempt_at"]
        if not last:
            return True
        added = seconds * (2 ** min(12, max(0, info["consecutive_failures"] - 2)) - 1)
        interval = seconds + min(21600, added)
        return (datetime.now(timezone.utc) - datetime.fromisoformat(last[:-1] + "+00:00")).total_seconds() >= interval

    def tick(self):
        cfg, settings = self.server.cfg, self.server.settings
        self._periodic("ideas_sync", 300, lambda job: ideas.sync_ready(pending_only=True))
        local = datetime.now()
        if local.strftime("%H:%M") >= "03:30" and self._ticks.get("retention") != local.date():
            if self._submit("retention", None, _retention):
                self._ticks["retention"] = local.date()
        if not (cfg.offline or cfg.demo):
            state = storage.source_state_get("radar")
            last = state["last_attempt_at"]
            attempted_day = datetime.fromisoformat(last[:-1] + "+00:00").astimezone().date() if last else None
            scheduled = (local.strftime("%H:%M") >= settings.get("papers.refresh_time")
                         and attempted_day != local.date() and self._ticks.get("radar-day") != local.date())
            boot_due = self._ticks.get("radar-boot") is None and self._due("radar", 86400)
            if scheduled or boot_due:
                if self._submit("radar_refresh", None, lambda job: _refresh_radar(job, cfg)):
                    self._ticks["radar-boot"] = True
                    self._ticks["radar-day"] = local.date()
            due_news = [key for key in feeds.NEWS_LABELS if self._due(key, settings.get("news.refresh_minutes") * 60)]
            if due_news:
                self._submit("news_refresh", None, lambda job: feeds.refresh_news(job, cfg, sources=due_news))
            due_deadlines = [key for key in feeds.CONFERENCES if self._due("ccfddl:" + key, 43200)]
            if due_deadlines:
                self._submit("deadlines_refresh", None,
                             lambda job: feeds.refresh_deadlines(job, cfg, conferences=due_deadlines))
        modules = self.server.modules
        if "assistant" in modules:
            modules["assistant"].prune_operations()
        if "agents_hud" in modules:
            self._periodic("agents_refresh", settings.get("quota.refresh_seconds"),
                           lambda job: modules["agents_hud"].snapshot(force=True))
        if "telemetry" in modules and not cfg.demo:
            telemetry = modules["telemetry"]
            self._periodic("gpu_poll_local", settings.get("telemetry.local_poll_seconds"), lambda job: telemetry.poll_local())
            if not cfg.offline:
                nodes = storage.hub_db().execute("SELECT * FROM gpu_nodes WHERE kind='ssh' AND enabled=1 ORDER BY id").fetchall()
                live_keys = {("gpu_poll_ssh", row["id"]) for row in nodes}
                for key in list(self._ticks):
                    if isinstance(key, tuple) and key[0] == "gpu_poll_ssh" and key not in live_keys:
                        del self._ticks[key]
                nodes.sort(key=lambda row: self._ticks.get(("gpu_poll_ssh", row["id"]), 0))
                for row in nodes:
                    node = dict(row)
                    self._periodic("gpu_poll_ssh", settings.get("telemetry.ssh_poll_seconds"),
                                   lambda job, node=node: telemetry.poll_ssh(node), node["id"])
        if "zotero" in modules and not cfg.offline:
            self._periodic("zotero_retry", 300, lambda job: modules["zotero"].retry_failed())

    def run(self):
        storage.bind_data_dir(self.server.cfg.data_dir)
        net.configure(self.server.cfg)
        try:
            while not self.stop_event.is_set():
                try:
                    self.tick()
                except Exception:
                    LOG.exception("Scheduler tick failed")
                self.stop_event.wait(5)
        finally:
            storage.close_connections()


def _retention(job):
    db = storage.hub_db()
    counts = {}
    for table, field, age, clause in (
        ("gpu_samples", "ts", "-2 days", ""), ("agent_quota_history", "captured_at", "-30 days", ""),
        ("jobs", "finished_at", "-14 days", " AND status IN ('succeeded','failed','cancelled')"),
    ):
        counts[table] = 0
        cutoff = db.execute("SELECT strftime('%Y-%m-%dT%H:%M:%SZ','now',?)", (age,)).fetchone()[0]
        while True:
            with storage.tx(db):
                cursor = db.execute(f"""DELETE FROM {table} WHERE rowid IN (
                    SELECT rowid FROM {table} WHERE {field}<?{clause} ORDER BY {field} LIMIT 2000)""", (cutoff,))
            counts[table] += cursor.rowcount
            if cursor.rowcount < 2000:
                break
    return counts


def _health(ctx):
    dbs = {"hub": storage.hub_db(), "ideas": storage.ideas_db()}
    return {"ok": True, "version": __version__, "time": storage.now_iso(), "offline": ctx.cfg.offline,
            "scheduler": ctx.cfg.scheduler, "auth_required": bool(ctx.cfg.access_token), "python": platform.python_version(),
            "dbs": {name: "ok" if db.execute("SELECT 1").fetchone()[0] else "error" for name, db in dbs.items()}}


def _jobs(ctx):
    kind = ctx.text("kind")
    status = ctx.csv("status", ("queued", "running", "succeeded", "failed", "cancelled"))
    where, args = [], []
    if kind:
        where.append("kind=?")
        args.append(kind)
    if status:
        where.append("status IN (" + ",".join("?" for _ in status) + ")")
        args.extend(status)
    rows, paging = storage.page(storage.hub_db(), "jobs", where, args, "created_at DESC, id DESC", **ctx.paging())
    return {"items": [storage.decoded_row(row) for row in rows], **paging}


def _paper_list(ctx):
    day = ctx.text("day")
    if day and day != "latest":
        try:
            date.fromisoformat(day)
        except ValueError:
            raise invalid("day", "expected YYYY-MM-DD or latest") from None
    topic = ctx.text("topic")
    if topic is not None and topic not in ("embodied", "world_model", "video_gen", "deep_learning"):
        raise invalid("topic", "unknown topic")
    return papers.list_papers(venue=ctx.csv("venue", papers._venues()),
                              distinction=ctx.csv("distinction", ("oral", "spotlight", "highlight", "award")),
                              year=ctx.number("year", lo=2000, hi=2100), topic=topic, q=ctx.text("q", ""),
                              has_reading=ctx.bool("has_reading"), day=day, sort=ctx.text("sort", "seen"),
                              **ctx.paging())


def _idea_list(ctx):
    cursor = ctx.number("after_change")
    paging = ctx.paging()
    if cursor is not None:
        if ctx.query.keys() - {"after_change", "limit"}:
            raise invalid("after_change", "use only after_change and limit for cursor sync")
        return ideas.list_ideas(after_change=cursor, limit=paging["limit"])
    origin = ctx.text("origin_type")
    if origin is not None and origin not in ("manual", "news", "paper_followup"):
        raise invalid("origin_type", "unknown idea origin")
    return ideas.list_ideas(status=ctx.csv("status", ideas.STATUSES), q=ctx.text("q", ""),
                           paper_id=ctx.text("paper_id"), tag=ctx.text("tag", max_length=32), origin_type=origin,
                           include_deleted=ctx.bool("include_deleted", False), updated_since=ctx.text("updated_since"),
                           **paging)


def _overview(ctx):
    pm = papers.list_papers(day="latest", limit=6)
    dm = feeds.list_deadlines(limit=200)
    nm = feeds.list_news(limit=6)
    seeded = storage.seed("telemetry_demo")
    nodes, runs = seeded["nodes"], seeded["runs"]
    gpu_source = storage.aggregate_sources([])
    agents = []
    agent_source = storage.aggregate_sources([])
    if "agents_hud" in ctx.server.modules:
        snapshot = ctx.server.modules["agents_hud"].snapshot()
        agents = snapshot.get("items", snapshot.get("agents", [])) if isinstance(snapshot, dict) else snapshot
        if isinstance(snapshot, dict) and "source_mode" in snapshot:
            agent_source = {key: snapshot.get(key) for key in agent_source}
    telemetry = ctx.server.modules.get("telemetry")
    if telemetry and hasattr(telemetry, "overview"):
        gpu, runs, gpu_source = telemetry.overview()
    else:
        gpus = [gpu for node in nodes for gpu in node["gpus"]]
        gpu = {"nodes_online": len(nodes), "gpus_total": len(gpus),
               "gpus_busy": sum(gpu["util_pct"] >= 10 for gpu in gpus),
               "avg_util_pct": round(sum(gpu["util_pct"] for gpu in gpus) / max(1, len(gpus)), 1),
               "hottest_c": max((gpu["temp_c"] for gpu in gpus), default=0), "is_demo": True}
    return {"agents": agents, "gpu": gpu, "runs": [run for run in runs if run["status"] == "running"][:4],
            "deadlines": [row for row in dm["items"] if row["seconds_left"] is not None and row["seconds_left"] > 0][:4],
            "papers": pm["items"], "ideas": ideas.list_ideas(limit=4)["items"], "news": nm["items"],
            "sources": {**{key: {field: dataset[field] for field in agent_source}
                           for key, dataset in (("radar", pm), ("news", nm), ("deadlines", dm))},
                        "agents": agent_source, "gpu": gpu_source}}


_ACTIONS = {
    "toggle_theme": ("切换主题", "Toggle theme light dark"),
    "detect_quotas": ("检测额度", "Detect agent quotas"),
    "refresh_radar": ("刷新论文雷达", "Refresh paper radar"),
    "open_widget_setup": ("打开小组件设置", "Open widget setup"),
    "open_assistant": ("打开助手", "Open assistant"),
    "sync_zotero": ("同步 Zotero", "Sync Zotero library"),
}


def _search(ctx):
    q = (ctx.text("q", "") or "").strip()
    if not q:
        raise invalid("q", "required search text")
    datasets = {
        "papers": ("title", "authors_json || ' ' || venue || ' ' || abstract", "venue || ' ' || venue_year", "first_seen_at", ""),
        "deadlines": ("conf_title", "COALESCE(conf_full_name,'') || ' ' || COALESCE(place,'') || ' ' || year",
                      "year || ' · ' || COALESCE(place,'')", "updated_at", ""),
        "news": ("title", "summary || ' ' || source", "source", "COALESCE(published_at,fetched_at)", ""),
        "ideas": ("title", "body || ' ' || tags_json", "status", "updated_at", " WHERE deleted_at IS NULL"),
    }
    types = ctx.csv("types", (*datasets, "actions")) or (*datasets, "actions")
    limit = ctx.number("limit", 6, lo=1, hi=20, clamp=True)
    needle = storage.like_term(q)
    now = datetime.now(timezone.utc).timestamp()
    groups = []
    for name in types:
        if name == "actions":
            rows = [{"id": key, "title": title, "subtitle": subtitle, "route": "action:" + key,
                     "score": float(2 * (q.casefold() in title.casefold()) + (q.casefold() in (subtitle + key).casefold()))}
                    for key, (title, subtitle) in _ACTIONS.items()]
            items = sorted((row for row in rows if row["score"]), key=lambda item: (-item["score"], item["id"]))[:limit]
        else:
            title, other, subtitle, stamp, clause = datasets[name]
            db = storage.ideas_db() if name == "ideas" else storage.hub_db()
            table = name if name == "ideas" else storage.display_table(name)
            query = f"""SELECT *, hits + MAX(0.0, 0.25 - MAX(0, ? - CAST(strftime('%s', stamp) AS INTEGER)) / 31104000.0)
                        AS score FROM (SELECT id,{title} AS title,{subtitle} AS subtitle,{stamp} AS stamp,
                        2 * (casefold({title}) LIKE ? ESCAPE '\\') + (casefold({other}) LIKE ? ESCAPE '\\') AS hits
                        FROM {table}{clause}) WHERE hits>0 ORDER BY score DESC, stamp DESC, id LIMIT ?"""
            items = [{"id": str(row["id"]), "title": row["title"], "subtitle": row["subtitle"],
                      "route": f"#/{name}/{row['id']}", "score": float(row["score"] or row["hits"])}
                     for row in db.execute(query, (now, needle, needle, limit))]
        groups.append({"type": name, "items": items})
    return {"q": q, "groups": groups}


def register_core(router):
    get = lambda path, callback: router.add("GET", "/api" + path, callback)
    post = lambda path, callback: router.add("POST", "/api" + path, callback)
    get("/health", _health)
    get("/settings", lambda ctx: ctx.settings.public_view())
    router.add("PUT", "/api/settings", lambda ctx: ctx.settings.patch(ctx.body))
    get("/overview", _overview)
    get("/search", _search)
    get("/jobs", _jobs)
    get("/jobs/{id}", lambda ctx, id: get_job(id))
    get("/papers", _paper_list)
    get("/papers/{paper_id}", lambda ctx, paper_id: papers.get_paper(paper_id))
    get("/papers/{paper_id}/reading", lambda ctx, paper_id: papers.get_reading(paper_id))
    get("/papers/{paper_id}/context", lambda ctx, paper_id: papers.paper_context(paper_id))
    get("/papers/{paper_id}/citation", lambda ctx, paper_id: papers.citation(paper_id, ctx.text("format", "bibtex")))

    @router.add("POST", "/api/papers/{paper_id}/reading")
    def reading(ctx, paper_id):
        validate(ctx.body, {"force": bool, "channel_id": lambda x: x is None or isinstance(x, str) and bool(re.fullmatch(_SLUG, x))})
        current = papers.get_reading(paper_id)
        force = ctx.body.get("force", False)
        if current["status"] == "ready" and not force:
            return current
        try:
            return HTTPResponse(202, _queue_reading(ctx.jobs, paper_id, ctx.body.get("channel_id"), force))
        except APIError as exc:
            if exc.code == "invalid_state" and not force:
                return papers.get_reading(paper_id)
            raise

    def refresh(ctx, kind, fn):
        validate(ctx.body, {})
        if ctx.cfg.offline or ctx.cfg.demo:
            raise APIError(503, "offline", "Live refresh is disabled")
        return HTTPResponse(202, {"job": ctx.jobs.submit(kind, None, fn)})

    post("/papers/refresh", lambda ctx: refresh(ctx, "radar_refresh", lambda job: _refresh_radar(job, ctx.cfg)))
    post("/news/refresh", lambda ctx: refresh(ctx, "news_refresh", lambda job: feeds.refresh_news(job, ctx.cfg)))
    post("/deadlines/refresh", lambda ctx: refresh(ctx, "deadlines_refresh", lambda job: feeds.refresh_deadlines(job, ctx.cfg)))
    get("/news", lambda ctx: feeds.list_news(source=ctx.csv("source", feeds.NEWS_LABELS), q=ctx.text("q", ""),
                                            since=ctx.text("since"), **ctx.paging()))
    get("/deadlines", lambda ctx: feeds.list_deadlines(conf=ctx.csv("conf", feeds.CONFERENCES),
                                                      include_past=ctx.bool("include_past", False),
                                                      limit=ctx.number("limit", 50, lo=1, hi=200, clamp=True)))
    get("/ideas", _idea_list)
    post("/ideas", lambda ctx: HTTPResponse(201, ideas.create_idea(ctx.body)))
    get("/ideas/{idea_id}", lambda ctx, idea_id: ideas.get_idea(_integer(idea_id, "idea_id", 1, 2**63 - 1)))
    router.add("PATCH", "/api/ideas/{idea_id}",
               lambda ctx, idea_id: ideas.mutate_idea(_integer(idea_id, "idea_id", 1, 2**63 - 1), ctx.body))
    router.add("DELETE", "/api/ideas/{idea_id}", lambda ctx, idea_id: ideas.mutate_idea(
        _integer(idea_id, "idea_id", 1, 2**63 - 1), {"base_revision": ctx.number("base_revision", lo=1)}, "delete"))
    get("/ideas/{idea_id}/versions", lambda ctx, idea_id: ideas.list_versions(
        _integer(idea_id, "idea_id", 1, 2**63 - 1), **ctx.paging()))
    get("/ideas/{idea_id}/versions/{revision}", lambda ctx, idea_id, revision: ideas.get_version(
        _integer(idea_id, "idea_id", 1, 2**63 - 1), _integer(revision, "revision", 1, 2**63 - 1)))
    for kind in ("restore", "undelete"):
        post("/ideas/{idea_id}/" + kind, lambda ctx, idea_id, kind=kind: ideas.mutate_idea(
            _integer(idea_id, "idea_id", 1, 2**63 - 1), ctx.body, kind))

    @router.add("POST", "/api/ideas/sync-from-papers")
    def sync_papers(ctx):
        validate(ctx.body, {"paper_id": lambda x: x is None or isinstance(x, str) and bool(re.fullmatch(papers.ARXIV_ID, x))})
        return ideas.sync_ready(ctx.body.get("paper_id"))


class _RedactingFormatter(logging.Formatter):
    def format(self, record):
        return redact(super().format(record))


def _redact_json(value):
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, list):
        return [_redact_json(item) for item in value]
    if isinstance(value, dict):
        return {key: _redact_json(item) for key, item in value.items()}
    return value


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "ResearchHub/" + __version__
    sys_version = ""

    def setup(self):
        self.request.settimeout(12)
        super().setup()

    def handle_one_request(self):
        self._clean_path = ""
        self._cors = None
        self._sent = False
        storage.bind_data_dir(self.server.cfg.data_dir)
        net.configure(self.server.cfg)
        try:
            super().handle_one_request()
        except CLIENT_DISCONNECTS:
            self.close_connection = True
        finally:
            storage.close_connections()

    def log_message(self, format, *args):
        # The stdlib request log normally includes the raw request target.
        LOG.debug("HTTP request from %s", self.client_address[0])

    def log_request(self, code="-", size="-"):
        if isinstance(code, int):
            code = str(code)
        LOG.info("%s %s %s", self.command or "-", redact(self._clean_path or "/"), code)

    def send_error(self, code, message=None, explain=None):
        self.close_connection = True
        code = 405 if code == 501 else int(code)
        names = {400: "bad_request", 404: "not_found", 405: "method_not_allowed", 413: "payload_too_large"}
        if not hasattr(self, "request_version"):
            self.request_version = self.default_request_version
        self._json(code, {"error": {"code": names.get(code, "bad_request"),
                                   "message": self.responses.get(code, ("Invalid request",))[0], "details": {}}})

    def send_response(self, code, message=None):
        self._sent = True
        super().send_response(code, message)
        for key, value in SECURITY.items():
            self.send_header(key, value)
        if self._cors:
            self.send_header("Access-Control-Allow-Origin", self._cors)
        if self.server.cfg.cors_origins and self._clean_path.startswith("/api/"):
            self.send_header("Vary", "Origin")

    def _send(self, status, data=b"", headers=None):
        self.send_response(status)
        headers = headers or {}
        if headers.get("Content-Type", "").startswith("text/html"):
            self.send_header("Content-Security-Policy", CSP)
        if self.close_connection:
            self.send_header("Connection", "close")
        for key, value in headers.items():
            self.send_header(key, value)
        if status not in (204, 304):
            self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD" and status not in (204, 304):
            self.wfile.write(data)

    def _json(self, status, obj=None, headers=None):
        extra = {"Content-Type": "application/json; charset=utf-8", "Cache-Control": "private, no-store"}
        extra.update(headers or {})
        public = _redact_json(obj)
        if isinstance(obj, dict) and "push_token" in obj and status in (200, 201) and (
                self.command in ("POST", "PATCH")
                and re.fullmatch(r"/api/telemetry/nodes(?:/[a-z0-9][a-z0-9_-]{0,31})?", self._clean_path)):
            public["push_token"] = obj["push_token"]
            extra["Cache-Control"] = "no-store"
        body = b"" if status in (204, 304) else storage.dumps(public).encode("utf-8")
        self._send(status, body, extra)

    def request_origin(self):
        authority = self.headers.get("Host", "").lower()
        public = urlsplit(self.server.cfg.public_url)
        scheme = public.scheme if authority == public.netloc.lower() else "http"
        return scheme + "://" + authority

    def _verify_host(self):
        hosts = self.headers.get_all("Host") or []
        if len(hosts) != 1 or hosts[0].lower() not in self.server.authorities:
            raise APIError(400, "bad_request", "Invalid Host header")

    def _framing(self, maximum):
        transfer = self.headers.get_all("Transfer-Encoding")
        lengths = self.headers.get_all("Content-Length") or []
        if transfer or len(lengths) > 1 or lengths and not re.fullmatch(r"[0-9]{1,20}", lengths[0]):
            raise APIError(400, "bad_request", "Invalid request framing")
        value = int(lengths[0]) if lengths else 0
        if value > maximum:
            raise APIError(413, "payload_too_large", "Request body exceeds byte cap")
        return value

    def handle_expect_100(self):
        try:
            path = self.path.partition("?")[0]
            maximum = self._body_limit(path)
            self._verify_host()
            self._framing(maximum)
            self._origin(path.startswith("/api/"))
            if path.startswith("/api/"):
                self._authorize(path)
        except APIError as exc:
            self.close_connection = True
            self._error(exc)
            return False
        return super().handle_expect_100()

    def _body_limit(self, path):
        telemetry = re.fullmatch(r"/api/telemetry/(?:metrics|nodes/[a-z0-9][a-z0-9_-]{0,31}/report)", path)
        return (4 if self.command == "POST" and telemetry else 1) * 1024 * 1024

    def _body(self, length):
        if not length:
            return {}
        deadline = time.monotonic() + 12
        data = bytearray()
        try:
            while len(data) < length:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError
                self.connection.settimeout(remaining)
                chunk = self.rfile.read1(min(65536, length - len(data)))
                if not chunk:
                    raise APIError(400, "bad_request", "Incomplete request body")
                data.extend(chunk)
        except TimeoutError:
            raise APIError(400, "bad_request", "Request body timed out") from None
        finally:
            self.connection.settimeout(12)
        try:
            body = json.loads(data.decode("utf-8"))
        except (ValueError, RecursionError):
            raise APIError(400, "invalid_json", "Invalid JSON body") from None
        return validate(body)

    def _origin(self, api):
        values = self.headers.get_all("Origin") or []
        if len(values) > 1:
            raise APIError(403, "forbidden", "Origin is not allowed")
        origin = values[0] if values else None
        if origin and origin in self.server.cfg.cors_origins and api:
            self._cors = origin
        if origin and self.command in _STATE_CHANGES and origin != self.request_origin() and not self._cors:
            raise APIError(403, "forbidden", "Origin is not allowed")

    def _preflight(self, path):
        method = self.headers.get("Access-Control-Request-Method", "")
        request_headers = self.headers.get("Access-Control-Request-Headers", "")
        headers = {part.strip().lower() for part in request_headers.split(",") if part.strip()}
        allowed = self.server.router.methods(path)
        if not self._cors or method not in allowed or not headers <= _ALLOWED_ORIGIN_HEADERS:
            raise APIError(403, "forbidden", "CORS preflight is not allowed")
        self._send(204, headers={"Access-Control-Allow-Methods": ", ".join(sorted(allowed)),
                                 "Access-Control-Allow-Headers": ", ".join(sorted(headers)),
                                 "Cache-Control": "no-store"})

    def _authorize(self, path):
        cfg = self.server.cfg
        if path == "/api/health" and self.command in ("GET", "HEAD"):
            return
        auth = self.headers.get_all("Authorization") or []
        match = re.fullmatch(r"Bearer ([^\s]+)", auth[0], re.I) if len(auth) == 1 else None
        provided = match[1].encode("utf-8") if match else b""
        matches = lambda token: bool(token) and hmac.compare_digest(provided, token.encode("utf-8"))
        if self.command == "POST" and _INGEST_PATH.fullmatch(path):
            if matches(cfg.access_token) or matches(cfg.telemetry_token):
                return
            node_match = re.fullmatch(r"/api/telemetry/nodes/([^/]+)/report", path)
            token_hash = None
            if node_match:
                row = storage.hub_db().execute("SELECT push_token_hash FROM gpu_nodes WHERE id=? AND enabled=1",
                                               (node_match[1],)).fetchone()
                token_hash = row[0] if row else None
            if token_hash and provided:
                from hashlib import sha256
                if hmac.compare_digest(sha256(provided).hexdigest(), token_hash):
                    return
            if not any((cfg.telemetry_token, cfg.access_token, token_hash)):
                if is_loopback(self.client_address[0]):
                    return
                raise APIError(403, "forbidden", "Telemetry ingestion requires loopback or a token")
        elif not cfg.access_token or matches(cfg.access_token):
            return
        raise APIError(401, "unauthorized", "A valid bearer token is required")

    def _static(self, path):
        if self.command not in ("GET", "HEAD"):
            raise APIError(405, "method_not_allowed", "Static files support GET and HEAD")
        fixed = {"/": "/index.html", "/sw.js": "/sw.js", "/manifest.webmanifest": "/manifest.webmanifest"}
        name = fixed.get(path)
        if not name and path.startswith(("/styles/", "/js/", "/icons/", "/vendor/")):
            name = path
        target = safe_join(self.server.web_root, name) if name else None
        if not target or not target.is_file():
            self._send(404, b"<!doctype html><meta charset=utf-8><title>Not found</title><h1>Not found</h1>",
                       {"Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store"})
            return
        try:
            with target.open("rb") as handle:
                info = os.fstat(handle.fileno())
                mime = STATIC_TYPES.get(target.suffix) or mimetypes.guess_type(target.name)[0] or "application/octet-stream"
                if mime.startswith("text/") or mime in ("application/json", "application/manifest+json"):
                    mime += "; charset=utf-8"
                headers = {"Content-Type": mime, "Cache-Control": "no-cache" if path in fixed else "public, max-age=3600"}
                if path == "/sw.js":
                    headers["Service-Worker-Allowed"] = "/"
                if path not in fixed:
                    etag = f'"{info.st_mtime_ns:x}-{info.st_size:x}"'
                    headers["ETag"] = etag
                    if any(token.strip() in ("*", etag, "W/" + etag)
                           for token in self.headers.get("If-None-Match", "").split(",")):
                        self._send(304, headers=headers)
                        return
                self._send(200, handle.read(), headers)
        except FileNotFoundError:
            raise not_found() from None

    def _error(self, exc):
        headers = {"WWW-Authenticate": "Bearer"} if exc.status == 401 else {}
        if exc.status == 405 and self._clean_path:
            allowed = (self.server.router.methods(self._clean_path) if self._clean_path.startswith("/api/")
                       else {"GET", "HEAD"})
            if allowed:
                headers["Allow"] = ", ".join(sorted(allowed))
        self._json(exc.status, {"error": {"code": exc.code, "message": str(exc), "details": exc.details}}, headers)

    def _dispatch(self):
        self._verify_host()
        if not self.path.startswith("/") or self.path.startswith("//") or "#" in self.path:
            raise APIError(400, "bad_request", "Invalid request target")
        path, _, raw_query = self.path.partition("?")
        self._clean_path = path
        api = path == "/api" or path.startswith("/api/")
        length = self._framing(self._body_limit(path))
        self._origin(api)
        if self.command not in _STATE_CHANGES and length:
            raise APIError(400, "bad_request", "Unexpected request body")
        if not api:
            self._static(path)
            return
        if self.command == "OPTIONS":
            self._preflight(path)
            return
        self._authorize(path)
        fn, params = self.server.router.match(self.command, path)
        try:
            pairs = parse_qs(raw_query, keep_blank_values=True, max_num_fields=60, errors="strict")
        except (ValueError, UnicodeError):
            raise APIError(400, "bad_request", "Invalid query string") from None
        if any(len(values) != 1 for values in pairs.values()):
            raise APIError(400, "bad_request", "Repeated query parameter")
        body = self._body(length)
        context = Context(self, path, {key: values[0] for key, values in pairs.items()}, body, params)
        if self.server.cfg.demo and self.command in ("GET", "HEAD") and (
                path in ("/api/overview", "/api/search", "/api/news", "/api/deadlines", "/api/papers", "/api/widget")
                or path.startswith("/api/papers/")):
            storage.demo_snapshot()
            papers.load_demo()
            feeds.load_demo()
        result = fn(context, **params)
        if self._sent:
            return
        if not isinstance(result, HTTPResponse):
            result = HTTPResponse(200, result)
        if isinstance(result.data, bytes) or (isinstance(result.data, str) and
                not result.headers.get("Content-Type", "").startswith("application/json")):
            data = result.data
            if isinstance(data, str):
                data = redact(data).encode("utf-8")
            elif result.headers.get("Content-Type", "").startswith(("text/", "application/javascript")):
                data = redact(data.decode("utf-8")).encode("utf-8")
            self._send(result.status, data, result.headers)
        else:
            self._json(result.status, result.data, result.headers)

    def _handle(self):
        try:
            self._dispatch()
        except CLIENT_DISCONNECTS:
            self.close_connection = True
        except APIError as exc:
            self.close_connection = True
            if not self._sent:
                self._error(exc)
        except sqlite3.OperationalError as exc:
            self.close_connection = True
            if self._sent:
                return
            if "locked" in str(exc) or "busy" in str(exc):
                self._error(APIError(503, "busy", "Database is busy"))
            else:
                LOG.exception("Database request failed")
                self._error(APIError(500, "internal_error", "Request failed"))
        except Exception:
            self.close_connection = True
            LOG.exception("Request failed")
            if not self._sent:
                self._error(APIError(500, "internal_error", "Request failed"))

    do_GET = do_HEAD = do_OPTIONS = do_POST = do_PUT = do_PATCH = do_DELETE = _handle


def _authorities(cfg, port):
    hosts = {cfg.host.lower()}
    if is_loopback(cfg.host) or cfg.host in ("0.0.0.0", "::"):
        hosts.update(("localhost", "127.0.0.1", "::1"))
    if cfg.host in ("0.0.0.0", "::"):
        hosts.update((socket.gethostname().lower(), socket.getfqdn().lower()))
        try:
            hosts.update(info[4][0] for info in socket.getaddrinfo(socket.gethostname(), None))
        except OSError:
            pass
    result = set()
    for host in hosts:
        address = f"[{host}]" if ":" in host else host
        result.add(f"{address}:{port}")
        if port == 80:
            result.add(address)
    public = urlsplit(cfg.public_url)
    if public.netloc:
        result.add(public.netloc.lower())
    return result


class Server(ThreadingHTTPServer):
    # Wait for in-flight requests before releasing the process lock.
    daemon_threads = False
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], CLIENT_DISCONNECTS):
            super().handle_error(request, client_address)

    def __init__(self, cfg):
        self.cfg = cfg
        self.settings = Settings()
        self.router = Router()
        self.web_root = WEB_ROOT
        self.modules = {}
        self.jobs = None
        self.scheduler = None
        self.data_lock = None
        if ":" in cfg.host:
            self.address_family = socket.AF_INET6
        super().__init__((cfg.host, cfg.port), Handler)
        self.authorities = _authorities(cfg, self.server_address[1])

    def server_close(self):
        if self.scheduler:
            self.scheduler.stop()
        for module in self.modules.values():
            if hasattr(module, "stop"):
                module.stop()
        super().server_close()
        if self.jobs:
            self.jobs.close()
        for module in reversed(tuple(self.modules.values())):
            if hasattr(module, "shutdown"):
                module.shutdown()
        if self.data_lock is not None:
            os.close(self.data_lock)
            self.data_lock = None


def _mark_offline():
    db = storage.hub_db()
    with storage.tx(db):
        for table in ("papers", "news", "deadlines", "source_state"):
            db.execute(f"UPDATE {table} SET source_mode='cached' WHERE source_mode='live'")


def build_server(cfg):
    if not is_loopback(cfg.host) and not cfg.access_token:
        raise ValueError("RH_ACCESS_TOKEN is required for non-loopback binds")
    fd = storage.lock_data_dir(cfg.data_dir)
    server = None
    try:
        storage.migrate(cfg.data_dir)
        net.configure(cfg)
        remember_stored_secrets()
        remember_secrets(cfg.access_token, cfg.telemetry_token)
        _interrupted()
        if cfg.offline:
            _mark_offline()
        papers.load_seeds()
        feeds.load_seeds()
        try:
            ideas.sync_ready(pending_only=True)
        except Exception:
            LOG.exception("Startup idea sync deferred")
        server = Server(cfg)
        server.data_lock = fd
        server.jobs = JobRunner(cfg)
        register_core(server.router)
        for name in ("zotero", "agents_hud", "assistant", "telemetry", "widget"):
            module = papers._optional(name)
            if module is None:
                continue
            server.modules[name] = module
            if hasattr(module, "initialize"):
                module.initialize(cfg)
            if hasattr(module, "register_routes"):
                module.register_routes(server.router)
        if cfg.scheduler:
            server.scheduler = Scheduler(server)
            server.scheduler.start()
        return server
    except BaseException:
        if server is None:
            os.close(fd)
        else:
            server.server_close()
        raise
    finally:
        storage.close_connections()


def main(argv=None):
    cfg = load_config(argv)
    handler = logging.StreamHandler()
    handler.setFormatter(_RedactingFormatter("%(asctime)s %(levelname)s %(message)s"))
    logging.basicConfig(level=cfg.log_level, handlers=[handler])
    try:
        with build_server(cfg) as server:
            LOG.info("Research Hub listening on %s:%s", cfg.host, server.server_address[1])
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
    except (ValueError, OSError, RuntimeError) as exc:
        LOG.error("%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.modules["server.app"] = sys.modules[__name__]
    raise SystemExit(main())
