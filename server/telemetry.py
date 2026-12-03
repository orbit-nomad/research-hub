from __future__ import annotations

from copy import deepcopy
import csv
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from hashlib import sha256
import io
import ipaddress
from itertools import groupby
import json
import math
from pathlib import Path
import re
import secrets
import shutil
import time
from uuid import uuid4

from . import storage
from .config import Config, redact, settings

_cfg = Config()
GPU_FIELDS = ("index", "uuid", "name", "util_pct", "mem_used_mb", "mem_total_mb", "temp_c", "power_w", "power_limit_w")
GPU_QUERY = "--query-gpu=index,uuid,name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw,power.limit"
PROCESS_QUERY = "--query-compute-apps=gpu_uuid,pid,process_name,used_memory"
CSV = "--format=csv,noheader,nounits"
NODE = r"[a-z0-9][a-z0-9_-]{0,31}"
RUN_KEY = r"[\w.-]{1,96}"
METRIC = r"[\w./-]{1,64}"
STATUSES = ("running", "finished", "failed", "crashed", "paused")


def _number(value, field, maximum=1e15):
    if type(value) not in (int, float) or abs(value) > maximum or not math.isfinite(value):
        raise storage.invalid(field, "expected finite number in range")
    return value


def _text(value, field, limit=200):
    if not isinstance(value, str) or not value.strip() or len(value) > limit or any(ord(c) < 32 for c in value):
        raise storage.invalid(field, "invalid text")
    return value


def _pattern(value, pattern, field):
    if not isinstance(value, str) or not re.fullmatch(pattern, value):
        raise storage.invalid(field, "invalid identifier")
    return value


def _fields(body, names):
    if unknown := body.keys() - set(names.split()):
        raise storage.invalid(sorted(unknown)[0], "unknown field")


def _port(value):
    if type(value) is not int or not 1 <= value <= 65535:
        raise storage.invalid("ssh_port", "expected port 1–65535")
    return value


def validate_ssh_target(target):
    value = _text(target, "ssh_target", 255)
    user, sep, host = value.rpartition("@")
    if sep and not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}", user):
        raise storage.invalid("ssh_target", "invalid SSH user")
    if host.startswith("-") or "%" in host:
        raise storage.invalid("ssh_target", "invalid SSH host")
    if ":" in host:
        try:
            ipaddress.IPv6Address(host.strip("[]"))
            if "[" in host or "]" in host:
                if not re.fullmatch(r"\[[0-9A-Fa-f:.]+\]", host):
                    raise ValueError
        except ValueError:
            raise storage.invalid("ssh_target", "invalid IPv6 address") from None
    elif not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,62})(?:\.[A-Za-z0-9][A-Za-z0-9-]{0,62})*\.?", host):
        raise storage.invalid("ssh_target", "invalid SSH hostname")
    return value


def _read_num(value):
    value = value.strip()
    if value in ("[N/A]", "[Not Supported]", "N/A", ""):
        return None
    try:
        number = float(value)
        return number if math.isfinite(number) and abs(number) <= 1e15 else None
    except ValueError:
        return None


def parse_nvidia_smi(gpu_csv, process_csv=""):
    processes = {}
    for row in csv.reader(io.StringIO(process_csv), skipinitialspace=True):
        if len(row) != 4:
            continue
        uuid, pid, name, mem = row
        if pid.isdecimal() and len(pid) <= 10:
            processes.setdefault(uuid, []).append({"pid": int(pid), "name": name[:200], "mem_mb": _read_num(mem)})
    gpus = []
    for row in csv.reader(io.StringIO(gpu_csv), skipinitialspace=True):
        if len(row) != len(GPU_FIELDS) or not row[0].strip().isdecimal() or len(row[0].strip()) > 3:
            continue
        index, uuid, name, *numbers = row
        gpu = dict(zip(GPU_FIELDS, [int(index), uuid.strip()[:128], name.strip()[:200], *map(_read_num, numbers)]))
        gpu["processes"] = processes.get(gpu["uuid"], [])[:256]
        gpus.append(gpu)
    return gpus


def _date(value=None):
    if value is None:
        return storage.now_iso()
    if not isinstance(value, str) or not re.match(r"^\d{4}-\d{2}-\d{2}T", value) or len(value) > 48:
        raise storage.invalid("ts", "expected ISO timestamp")
    try:
        return storage.iso_utc(value)
    except (ValueError, OverflowError):
        raise storage.invalid("ts", "expected ISO timestamp") from None


def _threshold(seconds):
    return storage.iso_utc(datetime.now(timezone.utc) - timedelta(seconds=seconds))


def initialize(cfg):
    global _cfg
    _cfg = cfg
    db = storage.hub_db()
    with storage.tx(db):
        for item in cfg.ssh_nodes.split(","):
            if not item.strip():
                continue
            name, sep, target = item.strip().partition("=")
            if not sep:
                raise ValueError("RH_SSH_NODES entries require name=target")
            _pattern(name, NODE, "id")
            if name == "local":
                raise ValueError("local node ID is reserved")
            port = 22
            match = re.fullmatch(r"(.+\]|[^:]+):(\d+)", target)
            if match:
                target, port = match[1], _port(int(match[2]))
            storage.upsert(db, "gpu_nodes", {"id": name, "name": name, "kind": "ssh", "ssh_target": validate_ssh_target(target),
                                            "ssh_port": port, "created_at": storage.now_iso()}, skip=True)
        if not db.execute("SELECT 1 FROM runs LIMIT 1").fetchone():
            for run in _demo()["runs"]:
                fields = {key: run[key] for key in ("id", "run_key", "name", "project", "node_id", "status", "started_at", "updated_at")}
                fields.update(is_demo=1, **{key + "_json": storage.dumps(run[key]) for key in ("config", "summary", "tags")})
                storage.upsert(db, "runs", fields, skip=True)


@lru_cache(maxsize=1)
def _demo():
    return storage.seed("telemetry_demo")


def _is_demo(db):
    return _cfg.demo or not db.execute(
        "SELECT 1 FROM gpu_nodes WHERE enabled=1 AND kind<>'demo' AND last_seen_at>=? LIMIT 1", (_threshold(300),)).fetchone()


def _display_demo():
    nodes = deepcopy(_demo()["nodes"])
    phase = time.time() / 20
    for node in nodes:
        node["last_seen_at"] = storage.now_iso()
        for gpu in node["gpus"]:
            delta = math.sin(phase + gpu["index"])
            gpu["util_pct"] = min(100, max(0, round(gpu["util_pct"] + 3 * delta)))
            gpu["temp_c"] = round(gpu["temp_c"] + delta, 1)
    return nodes


def _health(gpu):
    temp = gpu["temp_c"] or 0
    mem = 100 * (gpu["mem_used_mb"] or 0) / gpu["mem_total_mb"] if gpu["mem_total_mb"] else 0
    return "critical" if temp >= 85 or mem >= 98 else "warning" if temp >= 78 or mem >= 90 else "ok"


def _node_row(db, node_id):
    row = db.execute("SELECT * FROM gpu_nodes WHERE id=?", (node_id,)).fetchone()
    if row is None:
        raise storage.not_found("GPU node not found")
    return row


def _public_node(row, *, db=None, cfg=None):
    db = db if db is not None else storage.hub_db()
    cfg = cfg or settings()
    interval = cfg.get("telemetry.ssh_poll_seconds" if row["kind"] == "ssh" else "telemetry.local_poll_seconds")
    timestamp = db.execute("SELECT max(ts) FROM gpu_samples WHERE node_id=?", (row["id"],)).fetchone()[0]
    samples = db.execute("SELECT * FROM gpu_samples WHERE node_id=? AND ts=? ORDER BY gpu_index", (row["id"], timestamp))
    gpus = []
    for sample in samples:
        gpu = storage.decoded_row(sample)
        gpu["index"] = gpu.pop("gpu_index")
        gpu.pop("node_id")
        gpu.pop("ts")
        gpu["health"] = _health(gpu)
        gpus.append(gpu)
    return {**{key: row[key] for key in ("id", "name", "kind", "ssh_target", "ssh_port", "last_seen_at", "last_error")},
            "enabled": bool(row["enabled"]), "online": bool(row["enabled"] and row["last_seen_at"] and
            row["last_seen_at"] > _threshold(3 * interval)), "is_demo": False,
            "source_mode": "live" if row["last_seen_at"] else "cached", "gpus": gpus}


def _node_list():
    db = storage.hub_db()
    demo = _is_demo(db)
    actual = [_public_node(row, db=db) for row in db.execute("SELECT * FROM gpu_nodes WHERE kind<>'demo' ORDER BY id")]
    items = (_display_demo() if demo else []) + actual
    last_seen = max((row["last_seen_at"] for row in actual if row["last_seen_at"]), default=None)
    return {"items": items, "is_demo": demo, "source_mode": "seed" if demo else "live",
            "updated_at": last_seen, "stale": False, "last_error": next(
                (row["last_error"] for row in actual if row["last_error"]), None)}


def _node_write(body, node_id=None):
    create = node_id is None
    _fields(body, "id name kind ssh_target ssh_port" if create else "name ssh_target ssh_port enabled rotate_token")
    db = storage.hub_db()
    token = None
    with storage.tx(db):
        if create:
            node_id = _pattern(body.get("id"), NODE, "id")
            if node_id == "local":
                raise storage.invalid("id", "reserved ID")
            if db.execute("SELECT 1 FROM gpu_nodes WHERE id=?", (node_id,)).fetchone():
                raise storage.APIError(409, "already_exists", "GPU node already exists")
            kind = body.get("kind")
            if kind not in ("http", "ssh"):
                raise storage.invalid("kind", "expected http or ssh")
            fields = {"id": node_id, "kind": kind, "created_at": storage.now_iso(),
                      "name": _text(body.get("name"), "name")}
        else:
            row = _node_row(db, node_id)
            kind = row["kind"]
            fields = {}
            if "name" in body:
                fields["name"] = _text(body["name"], "name")
        for flag in ("enabled", "rotate_token"):
            if flag in body and type(body[flag]) is not bool:
                raise storage.invalid(flag, "expected boolean")
        if "enabled" in body:
            fields["enabled"] = int(body["enabled"])
        if kind == "ssh":
            if create or "ssh_target" in body:
                fields["ssh_target"] = validate_ssh_target(body.get("ssh_target"))
            if create or "ssh_port" in body:
                fields["ssh_port"] = _port(body.get("ssh_port", 22))
        elif "ssh_target" in body or "ssh_port" in body:
            raise storage.invalid("ssh_target", "SSH fields require an SSH node")
        if body.get("rotate_token") and kind != "http":
            raise storage.invalid("rotate_token", "only HTTP nodes have push tokens")
        if kind == "http" and (create or body.get("rotate_token")):
            token = secrets.token_urlsafe(32)
            fields["push_token_hash"] = sha256(token.encode()).hexdigest()
        if create:
            storage.upsert(db, "gpu_nodes", fields)
        elif fields:
            db.execute("UPDATE gpu_nodes SET " + ",".join(k + "=?" for k in fields) + " WHERE id=?",
                       (*fields.values(), node_id))
        result = _public_node(_node_row(db, node_id), db=db)
        if token:
            result["push_token"] = token
        return result


def _validate_report(body):
    _fields(body, "gpus hostname ts")
    if "hostname" in body:
        _text(body["hostname"], "hostname")
    gpus = body.get("gpus")
    if not isinstance(gpus, list) or not 1 <= len(gpus) <= 128:
        raise storage.invalid("gpus", "expected 1–128 GPUs")
    indexes = set()
    for gpu in gpus:
        if not isinstance(gpu, dict):
            raise storage.invalid("gpus", "expected objects")
        _fields(gpu, " ".join(GPU_FIELDS) + " processes")
        index = gpu.get("index")
        if type(index) is not int or not 0 <= index <= 1023 or index in indexes:
            raise storage.invalid("index", "invalid or duplicate GPU index")
        indexes.add(index)
        for field in ("uuid", "name"):
            if gpu.get(field) is not None:
                _text(gpu[field], field)
        for field in GPU_FIELDS[3:]:
            if gpu.get(field) is not None:
                _number(gpu[field], field)
        processes = gpu.get("processes", [])
        if not isinstance(processes, list) or len(processes) > 256:
            raise storage.invalid("processes", "expected up to 256 processes")
        for proc in processes:
            if not isinstance(proc, dict) or type(proc.get("pid")) is not int or not 0 <= proc["pid"] <= 2**31 - 1:
                raise storage.invalid("processes", "invalid process")
            _fields(proc, "pid name mem_mb")
            _text(proc.get("name"), "name")
            if proc.get("mem_mb") is not None:
                _number(proc["mem_mb"], "mem_mb")
    timestamp = _date(body.get("ts"))
    if timestamp > _threshold(-300):
        raise storage.invalid("ts", "sample timestamp is more than five minutes in the future")
    return gpus, timestamp


def ingest_report(node, body, *, push=True):
    node_id = node if isinstance(node, str) else node["id"]
    db = storage.hub_db()
    gpus, timestamp = _validate_report(body)
    with storage.tx(db):
        row = _node_row(db, node_id)
        if not row["enabled"] or push and row["kind"] != "http":
            raise storage.APIError(403, "forbidden", "This node does not accept reports")
        previous = db.execute("SELECT max(ts) FROM gpu_samples WHERE node_id=?", (node_id,)).fetchone()[0]
        # Treat each timestamp as a complete snapshot, including idempotent replacements.
        db.execute("DELETE FROM gpu_samples WHERE node_id=? AND ts=?", (node_id, timestamp))
        for gpu in gpus:
            db.execute("INSERT INTO gpu_samples VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                       (node_id, gpu["index"], timestamp, *(gpu.get(k) for k in GPU_FIELDS[1:]),
                        storage.dumps(gpu.get("processes", []))))
        if previous is None or timestamp >= previous:
            db.execute("UPDATE gpu_nodes SET last_seen_at=?,last_error=NULL WHERE id=?", (storage.now_iso(), node_id))
    return len(gpus)


def _poll(node_id, argv, timeout):
    from .agents_hud import run_command
    try:
        gpus = run_command([*argv, GPU_QUERY, CSV], timeout)
        try:
            apps = run_command([*argv, PROCESS_QUERY, CSV], timeout)
        except (OSError, TimeoutError):
            apps = ""
        parsed = parse_nvidia_smi(gpus, apps)
        if not parsed:
            raise OSError("No GPU samples were returned")
        return ingest_report(node_id, {"gpus": parsed}, push=False)
    except (OSError, TimeoutError, storage.APIError) as exc:
        storage.hub_db().execute("UPDATE gpu_nodes SET last_error=? WHERE id=?", (redact(str(exc))[:240], node_id))
        return 0


def poll_local():
    executable = shutil.which("nvidia-smi")
    if not executable:
        return 0
    storage.upsert(storage.hub_db(), "gpu_nodes", {"id": "local", "name": "Local GPUs", "kind": "local",
                                                  "created_at": storage.now_iso()}, skip=True)
    if not _node_row(storage.hub_db(), "local")["enabled"]:
        return 0
    return _poll("local", [executable], 5)


def poll_ssh(node):
    target = validate_ssh_target(node["ssh_target"])
    port = _port(node["ssh_port"] or 22)
    return _poll(node["id"], ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "-o",
                              "StrictHostKeyChecking=accept-new", "-p", str(port), "--", target, "nvidia-smi"], 12)


def _stride(points, maximum):
    if len(points) <= maximum:
        return points
    if maximum == 1:
        return points[-1:]
    return [points[i * (len(points) - 1) // (maximum - 1)] for i in range(maximum)]


def _stride_rows(rows, count, maximum, *, skip=0):
    if count <= maximum:
        return [list(row)[skip:] for row in rows]
    targets = (count - 1,) if maximum == 1 else (
        i * (count - 1) // (maximum - 1) for i in range(maximum))
    targets = iter(targets)
    target = next(targets)
    output = []
    for position, row in enumerate(rows):
        if position == target:
            output.append(list(row)[skip:])
            target = next(targets, None)
            if target is None:
                break
    return output


def _history(ctx, id):
    db = storage.hub_db()
    minutes = ctx.number("minutes", 60, lo=1, hi=2880)
    index = ctx.number("gpu_index", hi=1023)
    if _is_demo(db) and any(node["id"] == id for node in _demo()["nodes"]):
        gpus = next(n["gpus"] for n in _display_demo() if n["id"] == id)
        return {"node_id": id, "series": [{"gpu_index": g["index"], "points": [
            [storage.now_iso(), g["util_pct"], g["mem_used_mb"], g["temp_c"]]]} for g in gpus
            if index is None or g["index"] == index]}
    _node_row(db, id)
    args = [id, _threshold(minutes * 60)]
    clause = " FROM gpu_samples WHERE node_id=? AND ts>=?"
    if index is not None:
        clause += " AND gpu_index=?"
        args.append(index)
    with storage.read_snapshot(db):
        counts = dict(db.execute("SELECT gpu_index,count(*)" + clause + " GROUP BY gpu_index", args))
        rows = db.execute("SELECT gpu_index,ts,util_pct,mem_used_mb,temp_c" + clause + " ORDER BY gpu_index,ts", args)
        series = [{"gpu_index": i, "points": _stride_rows(points, counts[i], 240, skip=1)}
                  for i, points in groupby(rows, key=lambda row: row[0])]
    return {"node_id": id, "series": series}


def _run_row(db, run_id):
    row = db.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
    if row is not None:
        return _public_run(row)
    if _is_demo(db):
        for run in _demo()["runs"]:
            if run["id"] == run_id:
                return deepcopy(run)
    raise storage.not_found("Run not found")


def _public_run(row):
    return dict(storage.decoded_row(row), is_demo=bool(row["is_demo"]))


def _run_fields(body, allowed):
    _fields(body, allowed)
    result = {}
    for key in ("name", "project", "node_id"):
        if key in body:
            result[key] = _text(body[key], key) if body[key] is not None or key == "name" else None
    if "tags" in body:
        tags = body["tags"]
        if not isinstance(tags, list) or len(tags) > 32:
            raise storage.invalid("tags", "expected at most 32 tags")
        result["tags_json"] = storage.dumps([_text(tag, "tags", 64) for tag in tags])
    if "config" in body:
        if not isinstance(body["config"], dict) or len(storage.dumps(body["config"]).encode()) > 65536:
            raise storage.invalid("config", "expected JSON object up to 64 KB")
        result["config_json"] = storage.dumps(body["config"])
    if "status" in body:
        if body["status"] not in STATUSES:
            raise storage.invalid("status", "unknown run status")
        result["status"] = body["status"]
        result["finished_at"] = None if body["status"] == "running" else storage.now_iso()
    return result


def _upsert_run(db, run_key, fields):
    db.execute("DELETE FROM runs WHERE is_demo=1")
    row = db.execute("SELECT id FROM runs WHERE run_key=?", (run_key,)).fetchone()
    now = storage.now_iso()
    if row:
        run_id = row[0]
        changes = dict(fields, updated_at=now)
        db.execute("UPDATE runs SET " + ",".join(k + "=?" for k in changes) + " WHERE id=?",
                   (*changes.values(), run_id))
    else:
        run_id = uuid4().hex
        values = {"id": run_id, "run_key": run_key, "name": run_key, "status": "running",
                  "started_at": now, "updated_at": now, **fields}
        storage.upsert(db, "runs", values)
    return run_id, not bool(row)


def _run_list(ctx=None, *, limit=50, active=False):
    db = storage.hub_db()
    demo = _is_demo(db)
    status = ctx.csv("status", STATUSES) if ctx else ("running",) if active else ()
    project, query = (ctx.text("project"), ctx.text("q", "")) if ctx else (None, "")
    page = ctx.paging() if ctx else {"limit": limit, "offset": 0}
    if demo and (_cfg.demo or not db.execute("SELECT 1 FROM runs WHERE is_demo=0 LIMIT 1").fetchone()):
        term = query.casefold()
        items = [row for row in _demo()["runs"] if (not status or row["status"] in status) and
                 (project is None or row["project"] == project) and
                 (not term or term in " ".join([row["name"], row["project"] or "", *row["tags"]]).casefold())]
        return {"items": deepcopy(items[page["offset"]:page["offset"] + page["limit"]]), "total": len(items), **page}
    where, args = ["is_demo=0"], []
    if status:
        where.append("status IN (" + ",".join("?" for _ in status) + ")")
        args.extend(status)
    if project is not None:
        where.append("project=?")
        args.append(project)
    if query:
        where.append(r"casefold(name || ' ' || coalesce(project,'') || ' ' || tags_json) LIKE ? ESCAPE '\'")
        args.append(storage.like_term(query))
    rows, paging = storage.page(db, "runs", where, args, "updated_at DESC,id", **page)
    return {"items": [_public_run(row) for row in rows], **paging}


def ingest_metrics(body):
    _fields(body, "run_id run_key points")
    run_id, run_key = body.get("run_id"), body.get("run_key")
    if ("run_id" in body) == ("run_key" in body):
        raise storage.invalid("run_id", "provide exactly one run_id or run_key")
    if "run_id" in body:
        _pattern(run_id, r"[a-f0-9]{32}", "run_id")
    else:
        _pattern(run_key, RUN_KEY, "run_key")
    points = body.get("points")
    if not isinstance(points, list) or not 1 <= len(points) <= 5000:
        raise storage.invalid("points", "expected 1–5000 points")
    accepted, errors = [], []
    for index, point in enumerate(points):
        try:
            if not isinstance(point, dict):
                raise storage.invalid("point", "expected object")
            _fields(point, "key step value ts")
            key = _pattern(point.get("key"), METRIC, "key")
            step = point.get("step")
            if type(step) is not int or not 0 <= step <= 2**53 - 1:
                raise storage.invalid("step", "expected nonnegative safe integer")
            value = _number(point.get("value"), "value", 1e308)
            accepted.append((key, step, value, _date(point.get("ts"))))
        except storage.APIError as exc:
            if len(errors) < 20:
                errors.append({"index": index, "reason": next(iter(exc.details.values()), str(exc))})
    db = storage.hub_db()
    with storage.tx(db):
        if run_key is not None:
            run_id, _ = _upsert_run(db, run_key, {})
        row = db.execute("SELECT summary_json FROM runs WHERE id=? AND is_demo=0", (run_id,)).fetchone()
        if row is None:
            raise storage.not_found("Run not found")
        summary = json.loads(row[0])
        db.executemany("""INSERT INTO metrics VALUES (?,?,?,?,?)
                          ON CONFLICT(run_id,key,step) DO UPDATE SET value=excluded.value, ts=excluded.ts""",
                       ((run_id, *point) for point in accepted))
        for key, step, value, _ in accepted:
            if step >= summary.get(key, {}).get("step", -1):
                summary[key] = {"step": step, "value": value}
        if accepted:
            db.execute("UPDATE runs SET summary_json=?,updated_at=? WHERE id=?",
                       (storage.dumps(summary), storage.now_iso(), run_id))
    return {"run_id": run_id, "accepted": len(accepted), "rejected": len(points)-len(accepted), "errors": errors}


def _series(ctx, id, *, list_only=False):
    db = storage.hub_db()
    run = _run_row(db, id)
    demo = _demo()["metrics"].get(id, {}) if run["is_demo"] else {}
    if run["is_demo"] and not _is_demo(db):
        raise storage.not_found("Run not found")
    keys = sorted(demo) if demo else [row[0] for row in db.execute("SELECT DISTINCT key FROM metrics WHERE run_id=? ORDER BY key", (id,))]
    if list_only:
        return {**run, "metric_keys": keys}
    requested = ctx.text("keys", max_length=2000)
    if requested:
        requested = [_pattern(k.strip(), METRIC, "keys") for k in requested.split(",")]
        keys = [k for k in keys if k in requested]
    since = ctx.number("since_step", 0)
    maximum = ctx.number("max_points", 500, lo=1, hi=5000)
    series = []
    with storage.read_snapshot(db):
        for key in keys:
            if demo:
                points = _stride([p for p in demo[key] if p[0] >= since], maximum)
            else:
                conditions = " FROM metrics WHERE run_id=? AND key=? AND step>=?"
                args = (id, key, since)
                if maximum == 1:
                    points = [list(row) for row in db.execute("SELECT step,value" + conditions + " ORDER BY step DESC LIMIT 1", args)]
                else:
                    count = db.execute("SELECT count(*)" + conditions, args).fetchone()[0]
                    rows = db.execute("SELECT step,value" + conditions + " ORDER BY step", args)
                    points = _stride_rows(rows, count, maximum)
            series.append({"key": key, "points": points})
    return {"run_id": id, "series": series}


def overview():
    dataset = _node_list()
    online = [node for node in dataset["items"] if node["online"] and node["is_demo"] == dataset["is_demo"]]
    gpus = [gpu for node in online for gpu in node["gpus"]]
    util = [gpu["util_pct"] for gpu in gpus if gpu["util_pct"] is not None]
    gpu = {"nodes_online": len(online), "gpus_total": len(gpus), "gpus_busy": sum(x >= 10 for x in util),
           "avg_util_pct": round(sum(util)/max(len(util),1),1), "hottest_c": max((g["temp_c"] or 0 for g in gpus), default=0),
           "is_demo": dataset["is_demo"]}
    return gpu, _run_list(limit=4, active=True)["items"], {k: dataset[k] for k in (
        "source_mode", "updated_at", "stale", "last_error")}


def register_routes(router):
    from .app import HTTPResponse

    root = "/api/telemetry"
    route = lambda method, path: router.add(method, root + path)
    route("GET", "/nodes")(lambda ctx: _node_list())
    route("POST", "/nodes")(lambda ctx: HTTPResponse(201, _node_write(ctx.body)))
    route("PATCH", "/nodes/{id}")(lambda ctx, id: _node_write(ctx.body, id))
    route("GET", "/nodes/{id}/history")(_history)
    route("GET", "/runs")(_run_list)
    route("GET", "/runs/{id}")(lambda ctx, id: _series(ctx, id, list_only=True))
    route("GET", "/runs/{id}/metrics")(_series)
    route("POST", "/metrics")(lambda ctx: ingest_metrics(ctx.body))

    @route("GET", "/nodes/{id}")
    def node(ctx, id):
        return next((row for row in _node_list()["items"] if row["id"] == id), None) or _public_node(
            _node_row(storage.hub_db(), id))

    @route("DELETE", "/nodes/{id}")
    def delete_node(ctx, id):
        if id == "local":
            raise storage.invalid("id", "local node cannot be deleted")
        if not storage.hub_db().execute("DELETE FROM gpu_nodes WHERE id=?", (id,)).rowcount:
            raise storage.not_found("GPU node not found")
        return HTTPResponse(204)

    @route("POST", "/nodes/{id}/report")
    def report(ctx, id):
        ingest_report(id, ctx.body)
        return HTTPResponse(204)

    @route("POST", "/runs")
    def write_run(ctx):
        run_key = _pattern(ctx.body.get("run_key"), RUN_KEY, "run_key")
        fields = _run_fields(ctx.body, "run_key name project node_id status config tags")
        if fields.get("status", "running") != "running":
            raise storage.invalid("status", "upsert accepts running status")
        db = storage.hub_db()
        with storage.tx(db):
            run_id, created = _upsert_run(db, run_key, fields)
            return HTTPResponse(201 if created else 200, _run_row(db, run_id))

    @route("PATCH", "/runs/{id}")
    def edit_run(ctx, id):
        fields = _run_fields(ctx.body, "status name tags")
        db = storage.hub_db()
        with storage.tx(db):
            fields["updated_at"] = storage.now_iso()
            if not db.execute("UPDATE runs SET " + ",".join(k + "=?" for k in fields) + " WHERE id=? AND is_demo=0",
                              (*fields.values(), id)).rowcount:
                raise storage.not_found("Run not found")
            return _run_row(db, id)

    @route("DELETE", "/runs/{id}")
    def delete_run(ctx, id):
        if not storage.hub_db().execute("DELETE FROM runs WHERE id=? AND is_demo=0", (id,)).rowcount:
            raise storage.not_found("Run not found")
        return HTTPResponse(204)

    @route("GET", "/agent-script")
    def script(ctx):
        source = Path(__file__).resolve().parent.parent / "scripts" / "gpu_push_agent.py"
        if not source.is_file():
            raise storage.not_found("Agent script not found")
        return HTTPResponse(200, source.read_text(encoding="utf-8"), {"Content-Type": "text/x-python; charset=utf-8"})
