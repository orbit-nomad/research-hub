"""SQLite-backed experiment API for the Research Hub HTTP server."""
import hmac
import json
import math
import os
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import re
import sqlite3
import time
from urllib.parse import parse_qs, urlsplit
from uuid import UUID


MAX_LINES = 20000
STALE_SECONDS = 90


def database():
    directory = Path(os.environ.get("RESEARCH_HUB_DATA_DIR", "data"))
    directory.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(directory / "experiments.sqlite3", timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS runs (
            id TEXT PRIMARY KEY, name TEXT NOT NULL, host TEXT NOT NULL,
            started REAL NOT NULL, updated REAL NOT NULL,
            finished REAL, status TEXT NOT NULL DEFAULT 'running',
            progress REAL, exit_code INTEGER, seq INTEGER NOT NULL DEFAULT 0
        );
        CREATE INDEX IF NOT EXISTS recent_runs ON runs(updated DESC);
        CREATE TABLE IF NOT EXISTS logs (
            run_id TEXT NOT NULL, seq INTEGER NOT NULL, text TEXT NOT NULL,
            PRIMARY KEY (run_id, seq)
        );
        CREATE TABLE IF NOT EXISTS hosts (
            id TEXT PRIMARY KEY, name TEXT NOT NULL, updated REAL NOT NULL,
            gpus TEXT NOT NULL, note TEXT NOT NULL
        );
    """)
    return conn


class Invalid(ValueError):
    pass


def string(value, limit, field):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise Invalid("Invalid " + field)
    return value


def number(value, lo, hi, field):
    if type(value) not in (float, int) or not math.isfinite(value) or not lo <= value <= hi:
        raise Invalid("Invalid " + field)
    return value


def timestamp(value):
    return number(value, 946684800, time.time() + 300, "timestamp")


def iso(value):
    return datetime.fromtimestamp(value, timezone.utc).isoformat() if value is not None else None


def save_host(conn, name, at, payload):
    devices = payload.get("gpus")
    if not isinstance(devices, list) or len(devices) > 128:
        raise Invalid("Invalid GPU inventory")
    result = []
    for device in devices:
        if not isinstance(device, dict):
            raise Invalid("Invalid GPU")
        gpu = {"name": string(device.get("name"), 160, "GPU name"),
               "index": number(device.get("index"), 0, 1024, "GPU index")}
        for key, limit in (("utilization", 100), ("memory_used_mb", 10000000),
                           ("memory_total_mb", 10000000), ("temperature_c", 200)):
            value = device.get(key)
            gpu[key] = number(value, 0, limit, key) if value is not None else None
        result.append(gpu)
    note = payload.get("note", "")
    if not isinstance(note, str) or len(note) > 500:
        raise Invalid("Invalid inventory note")
    conn.execute("""INSERT INTO hosts VALUES (?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET
                    updated=excluded.updated,gpus=excluded.gpus,note=excluded.note
                    WHERE excluded.updated >= hosts.updated""",
                 (name, name, at, json.dumps(result), note))


def ingest(conn, data):
    try:
        rid = str(UUID(data["id"]))
    except (TypeError, ValueError, AttributeError, KeyError):
        raise Invalid("Invalid run id")
    host = string(data.get("host"), 200, "host")
    name = string(data.get("name"), 300, "name")
    started = timestamp(data.get("started"))
    events = data.get("events")
    if not isinstance(events, list) or not 1 <= len(events) <= 150:
        raise Invalid("Expected 1 to 150 events")
    conn.execute("INSERT OR IGNORE INTO runs(id,name,host,started,updated) VALUES(?,?,?,?,?)",
                 (rid, name, host, started, started))
    row = conn.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
    if (row["host"], row["name"], row["started"]) != (host, name, started):
        raise Invalid("Run metadata conflict")
    cursor = row["seq"]
    status = row["status"]
    updated = row["updated"]
    progress = row["progress"]
    finished = row["finished"]
    exit_code = row["exit_code"]
    logs = []
    for event in events:
        if not isinstance(event, dict) or type(event.get("seq")) is not int:
            raise Invalid("Invalid event sequence")
        seq = event["seq"]
        if seq <= cursor:
            continue
        if seq != cursor + 1 or status != "running":
            raise Invalid("Unexpected event sequence or finished run")
        kind = event.get("kind")
        at = timestamp(event.get("at"))
        value = event.get("value")
        if kind == "log" and isinstance(value, str) and len(value) <= 4000:
            logs.append((rid, seq, value))
        elif kind == "progress":
            progress = number(value, 0, 100, "progress")
        elif kind == "heartbeat" and isinstance(value, dict):
            save_host(conn, host, at, value)
        elif kind == "exit" and type(value) is int and -255 <= value <= 255:
            status = "succeeded" if value == 0 else "interrupted" if value < 0 else "failed"
            finished = at
            exit_code = value
        elif kind != "start" or seq != 1:
            raise Invalid("Invalid event")
        cursor = seq
        updated = max(updated, at)
    if cursor == row["seq"]:
        return {"ack": cursor}
    conn.execute("""UPDATE runs SET updated=?, seq=?, progress=?, finished=?, status=?, exit_code=?
                    WHERE id=?""", (updated, cursor, progress, finished, status, exit_code, rid))
    if logs:
        conn.executemany("INSERT INTO logs VALUES(?,?,?)", logs)
    # Only batches that grow the log can push it past the retention limit.
    if logs and cursor > MAX_LINES:
        conn.execute("""
            DELETE FROM logs WHERE run_id = ? AND seq < (
                SELECT seq FROM logs WHERE run_id = ? ORDER BY seq DESC LIMIT 1 OFFSET ?
            )
        """, (rid, rid, MAX_LINES - 1))
    return {"ack": cursor}


def snapshot():
    with closing(database()) as conn:
        conn.execute("BEGIN")
        return _snapshot(conn)


def _snapshot(conn):
    now = time.time()
    hosts = [{"id": r["id"], "name": r["name"], "online": now-r["updated"] < STALE_SECONDS,
              "updated_at": iso(r["updated"]), "gpus": json.loads(r["gpus"]), "note": r["note"]}
             for r in conn.execute("SELECT * FROM hosts ORDER BY updated DESC")]
    runs = []
    for r in conn.execute("SELECT * FROM runs ORDER BY updated DESC LIMIT 100"):
        logs = conn.execute("SELECT text FROM logs WHERE run_id=? ORDER BY seq DESC LIMIT 4",
                            (r["id"],)).fetchall()
        run = {k: r[k] for k in ("id", "name", "host", "status", "progress", "exit_code")}
        run.update(started_at=iso(r["started"]), updated_at=iso(r["updated"]),
                   finished_at=iso(r["finished"]), logs=[line["text"] for line in reversed(logs)])
        if run["status"] == "running" and now-r["updated"] >= STALE_SECONDS:
            run["status"] = "stale"
        runs.append(run)
    return {"runs": runs, "hosts": hosts, "updated_at": iso(now)}


def send(handler, code, result):
    body = json.dumps(result, ensure_ascii=False).encode()
    handler.send_response(code)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def dispatch(handler):
    url = urlsplit(handler.path)
    if url.path != "/api/experiments" and not url.path.startswith("/api/experiments/"):
        return False
    try:
        if handler.command == "POST" and url.path in ("/api/experiments/events", "/api/experiments/host"):
            token = os.environ.get("RESEARCH_HUB_AGENT_TOKEN", "")
            if not token or not hmac.compare_digest(handler.headers.get("Authorization", "").encode(),
                                                    ("Bearer " + token).encode()):
                send(handler, 401, {"error": "Agent token required"})
                return True
            length = int(handler.headers.get("Content-Length", "0"))
            if length < 1 or length > 3000000:
                raise Invalid("Invalid payload length")
            data = json.loads(handler.rfile.read(length))
            if not isinstance(data, dict):
                raise Invalid("Expected a JSON object")
            with closing(database()) as conn, conn:
                if url.path.endswith("/host"):
                    save_host(conn, string(data.get("host"), 200, "host"), timestamp(data.get("at")), data)
                    result = {"ok": True}
                else:
                    result = ingest(conn, data)
        elif handler.command == "GET" and url.path == "/api/experiments":
            result = snapshot()
        elif handler.command == "GET" and (match := re.fullmatch(r"/api/experiments/([0-9a-f-]{36})/logs", url.path)):
            after = max(0, min(2**63-1, int(parse_qs(url.query).get("after", ["0"])[0])))
            with closing(database()) as conn:
                if not conn.execute("SELECT 1 FROM runs WHERE id=?", (match[1],)).fetchone():
                    send(handler, 404, {"error": "Unknown run"})
                    return True
                rows = conn.execute("SELECT seq,text FROM logs WHERE run_id=? AND seq>? ORDER BY seq LIMIT 500",
                                    (match[1], after)).fetchall()
                result = {"lines": [dict(r) for r in rows], "next": rows[-1]["seq"] if rows else after}
        else:
            send(handler, 404, {"error": "Unknown endpoint"})
            return True
        send(handler, 200, result)
    except (Invalid, ValueError, OverflowError) as err:
        send(handler, 400, {"error": str(err)})
    except sqlite3.Error:
        send(handler, 503, {"error": "Experiment storage unavailable"})
    return True
