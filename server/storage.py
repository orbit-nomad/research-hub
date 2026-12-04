from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import sqlite3
from threading import local


SEEDS = Path(__file__).with_name("seeds")
_local = local()
_data_dir = Path("data").resolve()
HUB_FILE = "research_hub.sqlite3"
IDEAS_FILE = "ideas.sqlite3"


class APIError(Exception):
    def __init__(self, status, code, message, details=None):
        super().__init__(message)
        self.status, self.code, self.details = status, code, details or {}


def not_found(message="Resource not found"):
    return APIError(404, "not_found", message)


def invalid(field, reason):
    return APIError(400, "validation_failed", "Invalid input", {field: reason})


def now_iso():
    return iso_utc(datetime.now(timezone.utc))


def iso_utc(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value.removesuffix("Z") + "+00:00" if value.endswith("Z") else value)
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def seed(name):
    with (SEEDS / (name + ".json")).open(encoding="utf-8") as handle:
        return json.load(handle)


def dumps(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def decoded_row(row):
    obj = dict(row)
    for key in list(obj):
        if key.endswith("_json"):
            value = obj.pop(key)
            obj[key[:-5]] = json.loads(value) if value is not None else None
    return obj


def private_dir(data_dir):
    path = Path(data_dir).expanduser().resolve()
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.chmod(0o700)
    return path


def _private_file(path):
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    os.fchmod(fd, 0o600)
    return fd


def lock_data_dir(data_dir):
    fd = _private_file(private_dir(data_dir) / ".server.lock")
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(fd)
        raise RuntimeError("Another server is using the data directory") from None
    return fd


def _connect(path):
    os.close(_private_file(path))
    db = sqlite3.connect(path, isolation_level=None)
    try:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=5000")
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA recursive_triggers=ON")
        db.execute("PRAGMA synchronous=" + ("FULL" if path.name == IDEAS_FILE else "NORMAL"))
        db.create_function("casefold", 1, lambda value: value.casefold() if value else "")
        if path.name == IDEAS_FILE:
            db.create_function("has_tag", 2, lambda tags, name: int(any(
                isinstance(tag, str) and tag.casefold() == name for tag in json.loads(tags))))
        return db
    except BaseException:
        db.close()
        raise


def bind_data_dir(data_dir):
    path = Path(data_dir).resolve()
    if getattr(_local, "data_dir", None) != path:
        close_connections()
        _local.data_dir = path


def migrate(data_dir):
    global _data_dir
    path = private_dir(data_dir)
    for name, migrations in ((HUB_FILE, (HUB_SCHEMA, HUB_INDEXES, HUB_PROVIDER_CHANNELS)), (IDEAS_FILE, (IDEAS_SCHEMA,))):
        db = _connect(path / name)
        try:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version > len(migrations):
                raise RuntimeError("Unsupported schema version in " + name)
            if db.execute("PRAGMA journal_mode=WAL").fetchone()[0].lower() != "wal":
                raise RuntimeError("Could not enable WAL in " + name)
            for revision, schema in enumerate(migrations[version:], version + 1):
                try:
                    db.executescript("BEGIN IMMEDIATE;\n" + schema + f"\nPRAGMA user_version={revision};\nCOMMIT;")
                except BaseException:
                    db.rollback()
                    raise
        finally:
            db.close()
    _data_dir = path
    bind_data_dir(path)


def _db(name):
    path = getattr(_local, "data_dir", _data_dir) / name
    connections = getattr(_local, "connections", None)
    if connections is None:
        connections = _local.connections = {}
    if path not in connections:
        connections[path] = _connect(path)
    return connections[path]


def hub_db():
    return _db(HUB_FILE)


def ideas_db():
    return _db(IDEAS_FILE)


def close_connections():
    for db in getattr(_local, "connections", {}).values():
        db.close()
    _local.connections = {}
    _local.demo = False


def demo_snapshot():
    """Enable a seed-only read model for the current HTTP connection."""
    if not getattr(_local, "demo", False):
        hub_db().execute("ATTACH DATABASE ':memory:' AS demo")
        _local.demo = True


def is_demo():
    return getattr(_local, "demo", False)


def display_table(name):
    return "demo." + name if is_demo() else name


def load_display_table(name, rows):
    db = hub_db()
    db.execute(f"CREATE TABLE demo.{name} AS SELECT * FROM main.{name} WHERE 0")
    for row in rows:
        columns = ",".join(row)
        binds = ",".join("?" for _ in row)
        db.execute(f"INSERT INTO demo.{name} ({columns}) VALUES ({binds})", tuple(row.values()))


@contextmanager
def tx(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise


@contextmanager
def read_snapshot(db):
    if db.in_transaction:
        yield db
        return
    db.execute("BEGIN")
    try:
        yield db
    finally:
        db.rollback()


_STATE_DEFAULTS = {
    "snapshot_key": None, "source_mode": "seed", "last_attempt_at": None,
    "last_success_at": None, "last_error": None, "etag": None,
    "last_modified": None, "item_count": 0, "consecutive_failures": 0,
}


def source_state_get(source, db=None):
    db = db if db is not None else hub_db()
    row = db.execute("SELECT * FROM source_state WHERE source=?", (source,)).fetchone()
    return dict(row) if row else dict(_STATE_DEFAULTS, source=source)


def source_state_set(source, db=None, **changes):
    db = db if db is not None else hub_db()
    if not changes.keys() <= _STATE_DEFAULTS.keys():
        raise ValueError("Unknown source state fields")
    values = dict(_STATE_DEFAULTS, **changes)
    columns = ",".join(values)
    updates = ",".join(key + "=excluded." + key for key in changes) or "source=excluded.source"
    db.execute(
        "INSERT INTO source_state(source," + columns + ") VALUES (" +
        ",".join("?" for _ in range(len(values) + 1)) + ") ON CONFLICT(source) DO UPDATE SET " + updates,
        (source, *values.values()),
    )
    return source_state_get(source, db)


def source_block(source, interval=1800, db=None):
    if is_demo() and (source in ("radar", "jiqizhixin", "zaihua") or source.startswith("ccfddl:")):
        return {"source_mode": "seed", "updated_at": None, "stale": False, "last_error": None}
    state = source_state_get(source, db)
    updated = state["last_success_at"]
    age = (datetime.now(timezone.utc) - datetime.fromisoformat(updated[:-1] + "+00:00")).total_seconds() if updated else 0
    return {"source_mode": state["source_mode"], "updated_at": updated,
            "stale": state["source_mode"] == "cached" and age > 2 * interval,
            "last_error": state["last_error"]}


def aggregate_sources(blocks, items=()):
    blocks = list(blocks)
    modes = [block["source_mode"] for block in blocks] + [item["source_mode"] for item in items]
    return {"source_mode": min(modes, key=("seed", "cached", "live").index) if modes else "seed",
            "updated_at": max((b["updated_at"] for b in blocks if b["updated_at"]), default=None),
            "stale": any(b["stale"] for b in blocks),
            "last_error": next((b["last_error"] for b in blocks if b["last_error"]), None)}


def upsert(db, table, row, *, key="id", skip=False):
    columns = ",".join(row)
    binds = ",".join("?" for _ in row)
    action = "NOTHING" if skip else "UPDATE SET " + ",".join(
        column + "=excluded." + column for column in row if column != key)
    db.execute(f"INSERT INTO {table} ({columns}) VALUES ({binds}) ON CONFLICT({key}) DO {action}",
               tuple(row.values()))


def like_term(value):
    return "%" + value.casefold().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def page(db, table, where, args, order, limit, offset=0, columns="*"):
    clause = " WHERE " + " AND ".join(where) if where else ""
    with read_snapshot(db):
        total = db.execute("SELECT count(*) FROM " + table + clause, args).fetchone()[0]
        rows = db.execute("SELECT " + columns + " FROM " + table + clause + " ORDER BY " + order +
                          " LIMIT ? OFFSET ?", (*args, limit, offset)).fetchall()
    return rows, {"total": total, "limit": limit, "offset": offset}


HUB_INDEXES = """
CREATE INDEX idx_gpu_samples_node_ts ON gpu_samples(node_id, ts);
CREATE INDEX idx_gpu_samples_retention ON gpu_samples(ts);
CREATE INDEX idx_quota_retention ON agent_quota_history(captured_at);
CREATE INDEX idx_quota_route_history ON agent_quota_history(agent_id, channel_id, source, id);
CREATE INDEX idx_jobs_finished ON jobs(finished_at) WHERE status IN ('succeeded','failed','cancelled');
"""


_CHANNELS_SCHEMA = """
CREATE TABLE channels (
  id            TEXT PRIMARY KEY,              -- slug, e.g. 'claude-cli', 'anthropic-official', 'relay-1'
  agent_id      TEXT NOT NULL CHECK (agent_id IN (__PROVIDER_IDS__)),
  kind          TEXT NOT NULL CHECK (kind IN ('local_cli','official_api','relay')),
  label         TEXT NOT NULL,
  protocol      TEXT NOT NULL CHECK (protocol IN ('cli','anthropic','openai','deepseek','gemini')),
  base_url      TEXT,                          -- required for relay; default per protocol for official_api
  model         TEXT,
  api_key       TEXT,                          -- SECRET, never returned
  balance_style TEXT NOT NULL DEFAULT 'none' CHECK (balance_style IN ('none','deepseek','openai_billing','newapi_user','custom_json')),
  balance_url   TEXT,                          -- custom_json only
  balance_path  TEXT,                          -- custom_json dotted path, e.g. 'data.balance'
  enabled       INTEGER NOT NULL DEFAULT 1,
  is_default    INTEGER NOT NULL DEFAULT 0 CHECK (is_default IN (0, 1)),
  env_locked    INTEGER NOT NULL DEFAULT 0,
  created_at    TEXT NOT NULL,
  updated_at    TEXT NOT NULL
);
"""
_CHANNELS_DEFAULT_INDEX = "CREATE UNIQUE INDEX uq_channels_default ON channels(is_default) WHERE is_default = 1;\n"
_LEGACY_CHANNEL_IDS = "'claude_code','codex','antigravity','deepseek_harness','custom'"
HUB_PROVIDER_CHANNELS = """
ALTER TABLE channels RENAME TO channels_v2;
""" + _CHANNELS_SCHEMA.replace("__PROVIDER_IDS__", _LEGACY_CHANNEL_IDS + ",'gemini','copilot','cursor','openrouter','kimi'") + """
INSERT INTO channels SELECT * FROM channels_v2 ORDER BY rowid;
DROP TABLE channels_v2;
""" + _CHANNELS_DEFAULT_INDEX

HUB_SCHEMA = r"""
-- settings ---------------------------------------------------------------
CREATE TABLE settings (
  key         TEXT PRIMARY KEY,               -- dotted path, e.g. 'zotero.mode'
  value_json  TEXT NOT NULL,
  is_secret   INTEGER NOT NULL DEFAULT 0,
  updated_at  TEXT NOT NULL
);

-- per-source fetch state (radar, arxiv, ccfddl, jiqizhixin, zaihua, s2) ----
CREATE TABLE source_state (
  source           TEXT PRIMARY KEY,          -- logical source, e.g. 'ccfddl:cvpr'
  snapshot_key     TEXT,                      -- fingerprint of URL and representation, no credentials
  source_mode      TEXT NOT NULL DEFAULT 'seed' CHECK (source_mode IN ('live','cached','seed')),
  last_attempt_at  TEXT,
  last_success_at  TEXT,
  last_error       TEXT,
  etag             TEXT,
  last_modified    TEXT,
  item_count       INTEGER NOT NULL DEFAULT 0,
  consecutive_failures INTEGER NOT NULL DEFAULT 0
);

-- jobs ---------------------------------------------------------------------
CREATE TABLE jobs (
  id           TEXT PRIMARY KEY,               -- uuid4 hex
  kind         TEXT NOT NULL,                  -- radar_refresh|reading_generate|news_refresh|deadlines_refresh|agents_refresh|zotero_save|ideas_sync|collab_run
  ref_id       TEXT,                           -- paper id, run id, ...
  status       TEXT NOT NULL CHECK (status IN ('queued','running','succeeded','failed','cancelled')),
  progress     REAL NOT NULL DEFAULT 0,        -- 0..1
  message      TEXT,
  result_json  TEXT,
  error        TEXT,
  attempts     INTEGER NOT NULL DEFAULT 0,
  created_at   TEXT NOT NULL,
  started_at   TEXT,
  finished_at  TEXT
);
CREATE INDEX idx_jobs_kind_ref ON jobs(kind, ref_id, status);

-- papers -------------------------------------------------------------------
CREATE TABLE papers (
  id                 TEXT PRIMARY KEY,         -- arXiv id without version, e.g. '2503.01234'
  title              TEXT NOT NULL,
  authors_json       TEXT NOT NULL DEFAULT '[]',  -- ["First Last", ...]
  abstract           TEXT NOT NULL DEFAULT '',
  venue              TEXT NOT NULL,            -- canonical: AAAI|ACL|CVPR|ICCV|ICLR|ICML|NeurIPS|ACM MM
  venue_year         INTEGER NOT NULL,
  distinction        TEXT NOT NULL CHECK (distinction IN ('oral','spotlight','highlight','award')),
  distinction_detail TEXT,                     -- 'Best Paper', 'Outstanding Paper', 'Best Paper Honorable Mention', ...
  ccf_rank           TEXT NOT NULL DEFAULT 'A',
  verified_by        TEXT NOT NULL,            -- 'whitelist'|'openreview'|'arxiv_comment'|'radar_label'|'seed'
  evidence           TEXT,                     -- matched string or URL proving the distinction
  topics_json        TEXT NOT NULL DEFAULT '[]', -- ['embodied','world_model','video_gen','deep_learning']
  arxiv_url          TEXT NOT NULL,
  pdf_url            TEXT NOT NULL,
  project_url        TEXT,
  code_url           TEXT,
  published_at       TEXT,                     -- arXiv v1 date
  first_seen_at      TEXT NOT NULL,            -- first time radar listed it
  bibtex             TEXT,                     -- captured from radar when available
  source_mode        TEXT NOT NULL CHECK (source_mode IN ('live','cached','seed')),
  created_at         TEXT NOT NULL,
  updated_at         TEXT NOT NULL
);
CREATE INDEX idx_papers_venue ON papers(venue, venue_year);
CREATE INDEX idx_papers_seen ON papers(first_seen_at DESC);

-- radar candidates that FAILED the venue filter (kept for audit/debug, not shown in UI)
CREATE TABLE radar_rejects (
  arxiv_id    TEXT PRIMARY KEY,
  title       TEXT,
  reason      TEXT NOT NULL,                   -- 'no_venue'|'venue_not_allowed'|'distinction_missing'|'too_old'|'workshop'
  raw_label   TEXT,
  seen_at     TEXT NOT NULL
);

-- daily radar ordering ("每日" list) ----------------------------------------
CREATE TABLE radar_days (
  day       TEXT NOT NULL,                     -- 'YYYY-MM-DD' local date of refresh
  paper_id  TEXT NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
  position  INTEGER NOT NULL,
  PRIMARY KEY (day, paper_id)
);

-- deep readings ------------------------------------------------------------
CREATE TABLE readings (
  paper_id      TEXT PRIMARY KEY REFERENCES papers(id) ON DELETE CASCADE,
  status        TEXT NOT NULL CHECK (status IN ('queued','running','ready','failed')),
  generator     TEXT NOT NULL CHECK (generator IN ('llm','offline','seed')),
  channel_id    TEXT,
  model         TEXT,
  language      TEXT NOT NULL DEFAULT 'zh',
  version       INTEGER NOT NULL DEFAULT 1,    -- increments on every regeneration
  sections_json TEXT NOT NULL DEFAULT '[]',    -- see §6.4 Section object
  partial       INTEGER NOT NULL DEFAULT 0,    -- 1 if some sections were filled by offline template
  followups_source_mode TEXT,                  -- §12 retrieval mode: live|cached|seed
  content_hash  TEXT,                          -- sha256 of sections_json
  job_id        TEXT,
  error         TEXT,
  started_at    TEXT,
  completed_at  TEXT
);
CREATE TABLE reading_idea_sync (
  paper_id TEXT PRIMARY KEY REFERENCES readings(paper_id) ON DELETE CASCADE,
  reading_version INTEGER NOT NULL
);

-- deadlines ----------------------------------------------------------------
CREATE TABLE deadlines (
  id                   TEXT PRIMARY KEY,       -- '{conf_key}-{year}-{round_idx}', e.g. 'cvpr-2027-0'
  conf_key             TEXT NOT NULL,          -- cvpr|iccv|neurips|icml|iclr|aaai|ijcai|acl|siggraph|acmmm
  conf_title           TEXT NOT NULL,          -- 'CVPR'
  conf_full_name       TEXT,
  year                 INTEGER NOT NULL,
  round_label          TEXT,                   -- 'Round 1', 'Main', comment from CCFDDL
  abstract_deadline_utc TEXT,                  -- ISO UTC or NULL
  deadline_utc         TEXT,                   -- ISO UTC or NULL ('TBD')
  original_abstract_text TEXT,                 -- verbatim '2026-11-07 23:59:59'
  original_deadline_text TEXT,
  original_timezone    TEXT NOT NULL,          -- 'AoE' | 'UTC-7' | 'UTC+8' ...
  conf_dates           TEXT,                   -- 'June 11-15, 2027'
  place                TEXT,
  link                 TEXT,                   -- official site
  dblp                 TEXT,
  ccf_rank             TEXT NOT NULL DEFAULT 'A',
  category             TEXT,                   -- CCFDDL 'sub' e.g. 'AI', 'CG', 'MX'
  source_mode          TEXT NOT NULL CHECK (source_mode IN ('live','cached','seed')),
  updated_at           TEXT NOT NULL
);
CREATE INDEX idx_deadlines_time ON deadlines(deadline_utc);

-- news ---------------------------------------------------------------------
CREATE TABLE news (
  id            TEXT PRIMARY KEY,              -- '{source}:{sha1(guid or url)[:16]}'
  source        TEXT NOT NULL CHECK (source IN ('jiqizhixin','zaihua')),
  title         TEXT NOT NULL,
  summary       TEXT NOT NULL DEFAULT '',      -- plain text, ≤ 600 chars
  url           TEXT NOT NULL,
  author        TEXT,
  image_url     TEXT,
  published_at  TEXT,
  fetched_at    TEXT NOT NULL,
  source_mode   TEXT NOT NULL CHECK (source_mode IN ('live','cached','seed'))
);
CREATE INDEX idx_news_pub ON news(published_at DESC);

-- telemetry ----------------------------------------------------------------
CREATE TABLE gpu_nodes (
  id            TEXT PRIMARY KEY,              -- slug ^[a-z0-9][a-z0-9_-]{0,31}$ ; 'local' reserved
  name          TEXT NOT NULL,
  kind          TEXT NOT NULL CHECK (kind IN ('local','ssh','http','demo')),
  ssh_target    TEXT,                          -- 'user@host' (validated, no spaces/leading '-')
  ssh_port      INTEGER,
  push_token_hash TEXT,                        -- sha256 of per-node token (http kind)
  enabled       INTEGER NOT NULL DEFAULT 1,
  last_seen_at  TEXT,
  last_error    TEXT,
  created_at    TEXT NOT NULL
);
CREATE TABLE gpu_samples (
  node_id       TEXT NOT NULL REFERENCES gpu_nodes(id) ON DELETE CASCADE,
  gpu_index     INTEGER NOT NULL,
  ts            TEXT NOT NULL,
  uuid          TEXT,
  name          TEXT,
  util_pct      REAL,
  mem_used_mb   REAL,
  mem_total_mb  REAL,
  temp_c        REAL,
  power_w       REAL,
  power_limit_w REAL,
  processes_json TEXT NOT NULL DEFAULT '[]',   -- [{"pid":123,"name":"python","mem_mb":20480}]
  PRIMARY KEY (node_id, gpu_index, ts)
);
CREATE TABLE runs (
  id            TEXT PRIMARY KEY,              -- uuid4 hex
  run_key       TEXT NOT NULL UNIQUE,          -- client-supplied stable key, e.g. 'wm-v3-seed1'
  name          TEXT NOT NULL,
  project       TEXT,
  node_id       TEXT,
  status        TEXT NOT NULL CHECK (status IN ('running','finished','failed','crashed','paused')),
  config_json   TEXT NOT NULL DEFAULT '{}',
  summary_json  TEXT NOT NULL DEFAULT '{}',    -- latest value per metric key, maintained on ingest
  tags_json     TEXT NOT NULL DEFAULT '[]',
  is_demo       INTEGER NOT NULL DEFAULT 0,
  started_at    TEXT NOT NULL,
  updated_at    TEXT NOT NULL,
  finished_at   TEXT
);
CREATE TABLE metrics (
  run_id   TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
  key      TEXT NOT NULL,                      -- 'train/loss', 'eval/fvd', ... ^[\w./-]{1,64}$
  step     INTEGER NOT NULL,
  value    REAL NOT NULL,
  ts       TEXT NOT NULL,
  PRIMARY KEY (run_id, key, step)              -- re-posting a step overwrites (idempotent)
);

-- agents & channels --------------------------------------------------------
""" + _CHANNELS_SCHEMA.replace("__PROVIDER_IDS__", _LEGACY_CHANNEL_IDS) + _CHANNELS_DEFAULT_INDEX + r"""
CREATE TABLE agent_quota_history (
  id           INTEGER PRIMARY KEY,
  agent_id     TEXT NOT NULL,
  channel_id   TEXT,                           -- NULL for account-level (CLI/Orca) quota
  captured_at  TEXT NOT NULL,
  status       TEXT NOT NULL,
  primary_used_pct REAL,
  windows_json TEXT NOT NULL DEFAULT '[]',
  balance_json TEXT,
  source       TEXT NOT NULL
);
CREATE INDEX idx_quota_history ON agent_quota_history(agent_id, channel_id, captured_at, id);

-- assistant ----------------------------------------------------------------
CREATE TABLE assistant_sessions (
  id          TEXT PRIMARY KEY,                -- uuid4 hex
  title       TEXT NOT NULL,
  paper_id    TEXT REFERENCES papers(id) ON DELETE SET NULL,
  channel_id  TEXT,
  created_at  TEXT NOT NULL,
  updated_at  TEXT NOT NULL
);
CREATE TABLE assistant_messages (
  id          TEXT PRIMARY KEY,                -- uuid4 hex
  session_id  TEXT NOT NULL REFERENCES assistant_sessions(id) ON DELETE CASCADE,
  position    INTEGER NOT NULL,                -- increasing within each session
  role        TEXT NOT NULL CHECK (role IN ('system','user','assistant')),
  content     TEXT NOT NULL DEFAULT '',
  channel_id  TEXT,
  agent_id    TEXT,
  model       TEXT,
  status      TEXT NOT NULL CHECK (status IN ('pending','streaming','done','error','cancelled')),
  error       TEXT,
  tokens_in   INTEGER,
  tokens_out  INTEGER,
  created_at  TEXT NOT NULL,
  completed_at TEXT,
  UNIQUE (session_id, position)
);
CREATE UNIQUE INDEX uq_session_active_assistant ON assistant_messages(session_id)
  WHERE role = 'assistant' AND status IN ('pending','streaming');

CREATE TABLE collab_runs (
  id            TEXT PRIMARY KEY,
  goal          TEXT NOT NULL,
  mode          TEXT NOT NULL CHECK (mode IN ('parallel','staged')),
  paper_id      TEXT REFERENCES papers(id) ON DELETE SET NULL,
  status        TEXT NOT NULL CHECK (status IN ('queued','running','paused','succeeded','failed','cancelled')),
  pause_reason  TEXT,                          -- 'quota_exhausted:codex' ...
  plan_json     TEXT NOT NULL,                 -- normalized participants & stages (see §6.6)
  synthesizer_channel_id TEXT,
  synthesis     TEXT,
  created_at    TEXT NOT NULL,
  updated_at    TEXT NOT NULL,
  finished_at   TEXT
);
CREATE TABLE collab_turns (
  id          TEXT PRIMARY KEY,
  run_id      TEXT NOT NULL REFERENCES collab_runs(id) ON DELETE CASCADE,
  stage       INTEGER NOT NULL,                -- 0-based; parallel mode: all participants stage 0, synthesis stage = last
  role        TEXT NOT NULL CHECK (role IN ('planner','critic','coder','verifier','researcher','synthesizer')),
  agent_id    TEXT NOT NULL,
  channel_id  TEXT NOT NULL,
  status      TEXT NOT NULL CHECK (status IN ('pending','running','done','error','skipped','paused','cancelled')),
  prompt      TEXT NOT NULL,
  output      TEXT NOT NULL DEFAULT '',
  error       TEXT,
  started_at  TEXT,
  finished_at TEXT
);
CREATE INDEX idx_turns_run ON collab_turns(run_id, stage);

-- zotero queue -------------------------------------------------------------
CREATE TABLE zotero_queue (
  id             TEXT PRIMARY KEY,             -- uuid4 hex
  paper_id       TEXT NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
  mode           TEXT NOT NULL CHECK (mode IN ('api','webdav')),
  status         TEXT NOT NULL CHECK (status IN ('queued','sent','duplicate','failed')),
  dedup_key      TEXT NOT NULL,                -- 'arxiv:2503.01234'
  destination_id TEXT NOT NULL,                -- stable identity of library or WebDAV inbox, without credentials
  write_token    TEXT,                         -- random 32-hex Zotero write token, reused across retries
  zotero_item_key TEXT,                        -- api mode
  remote_path    TEXT,                         -- webdav mode: '/ResearchHubInbox/arxiv-2503.01234.ris'
  attempts       INTEGER NOT NULL DEFAULT 0,
  next_attempt_at TEXT,
  last_error     TEXT,
  created_at     TEXT NOT NULL,
  updated_at     TEXT NOT NULL,
  UNIQUE (mode, destination_id, dedup_key)
);
"""

IDEAS_SCHEMA = r"""
CREATE TABLE ideas (
  id                INTEGER PRIMARY KEY AUTOINCREMENT,
  uid               TEXT NOT NULL UNIQUE,          -- uuid4 hex, stable across devices/exports
  origin_type       TEXT NOT NULL CHECK (origin_type IN ('paper_followup','manual','news')),
  -- immutable provenance (set once at insert) --
  original_excerpt  TEXT NOT NULL DEFAULT '',      -- verbatim §13 sub-idea (or news snippet); '' for manual
  original_hash     TEXT NOT NULL DEFAULT '',      -- sha256(normalized excerpt)
  paper_id          TEXT,                          -- arXiv id (no FK: different DB)
  paper_title       TEXT,
  venue             TEXT,                          -- 'CVPR'
  venue_year        INTEGER,
  distinction       TEXT,
  paper_url         TEXT,
  source_url        TEXT,                          -- news url for origin_type='news'
  reading_version   INTEGER,                       -- readings.version the excerpt came from
  -- editable working state --
  title             TEXT NOT NULL,
  body              TEXT NOT NULL DEFAULT '',      -- markdown (KaTeX allowed)
  tags_json         TEXT NOT NULL DEFAULT '[]',
  status            TEXT NOT NULL DEFAULT 'seed' CHECK (status IN ('seed','validating','experimenting','archived')),
  pinned            INTEGER NOT NULL DEFAULT 0,
  revision          INTEGER NOT NULL DEFAULT 1,    -- == latest idea_versions.revision
  created_at        TEXT NOT NULL,
  updated_at        TEXT NOT NULL,
  updated_by_device TEXT,                          -- client device_id (localStorage uuid)
  deleted_at        TEXT,                          -- tombstone for cross-device sync
  CHECK (origin_type <> 'paper_followup' OR (paper_id IS NOT NULL AND original_hash <> ''))
);
CREATE UNIQUE INDEX uq_ideas_followup ON ideas(paper_id, original_hash) WHERE origin_type = 'paper_followup';
CREATE INDEX idx_ideas_updated ON ideas(updated_at DESC);

CREATE TABLE idea_versions (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  idea_id     INTEGER NOT NULL REFERENCES ideas(id) ON DELETE RESTRICT,
  revision    INTEGER NOT NULL,
  title       TEXT NOT NULL,
  body        TEXT NOT NULL,
  tags_json   TEXT NOT NULL,
  status      TEXT NOT NULL,
  pinned      INTEGER NOT NULL,
  deleted_at  TEXT,
  change_kind TEXT NOT NULL CHECK (change_kind IN ('create','edit','restore','auto_sync','delete','undelete')),
  restored_from INTEGER,                            -- revision number when change_kind='restore'
  device_id   TEXT,
  created_at  TEXT NOT NULL,
  UNIQUE (idea_id, revision)
);

-- immutability guarantees (enforced in DB, tested in test_ideas.py) --
CREATE TRIGGER trg_ideas_provenance_immutable
BEFORE UPDATE ON ideas
WHEN OLD.id IS NOT NEW.id OR OLD.original_excerpt IS NOT NEW.original_excerpt OR OLD.original_hash IS NOT NEW.original_hash
  OR OLD.origin_type IS NOT NEW.origin_type OR OLD.paper_id IS NOT NEW.paper_id
  OR OLD.paper_title IS NOT NEW.paper_title OR OLD.venue IS NOT NEW.venue
  OR OLD.venue_year IS NOT NEW.venue_year OR OLD.distinction IS NOT NEW.distinction
  OR OLD.paper_url IS NOT NEW.paper_url OR OLD.source_url IS NOT NEW.source_url
  OR OLD.reading_version IS NOT NEW.reading_version
  OR OLD.created_at IS NOT NEW.created_at OR OLD.uid IS NOT NEW.uid
BEGIN SELECT RAISE(ABORT, 'idea provenance is immutable'); END;

CREATE TRIGGER trg_ideas_no_delete BEFORE DELETE ON ideas
BEGIN SELECT RAISE(ABORT, 'ideas must be tombstoned'); END;

CREATE TRIGGER trg_idea_versions_no_update BEFORE UPDATE ON idea_versions
BEGIN SELECT RAISE(ABORT, 'idea_versions is append-only'); END;
CREATE TRIGGER trg_idea_versions_no_delete BEFORE DELETE ON idea_versions
BEGIN SELECT RAISE(ABORT, 'idea_versions is append-only'); END;
"""
