"""Observe provider-reported quota windows and send at most one hi per reset."""

import contextlib
import contextvars
import json
import math
import os
import re
import select
import shutil
import sqlite3
import subprocess
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

UTC = timezone.utc
PINGING = contextvars.ContextVar("quota_ping_in_progress", default=False)
BASE = Path(__file__).resolve().parents[1]
PROVIDERS = {"openai", "anthropic", "gemini", "compatible", "codex-cli", "gemini-cli", "claude-cli", "deepseek-harness"}
SCOPES = {
    "openai": "API 请求、Token 限速", "anthropic": "API 请求、Token 限速",
    "compatible": "接口返回的限速窗口", "gemini": "Gemini API 项目配额",
    "codex-cli": "Codex 账号限额", "claude-cli": "Claude Code 登录账号限额",
    "gemini-cli": "Gemini CLI 登录账号限额",
    "deepseek-harness": "DeepSeek Harness API 账户",
}


def now():
    return datetime.now(UTC)


def iso(dt):
    return dt.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_time(value):
    if isinstance(value, (float, int)) or str(value).isdigit():
        return datetime.fromtimestamp(float(value), UTC)
    dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("重置时间需要包含时区")
    return dt.astimezone(UTC)


@contextlib.contextmanager
def connection():
    directory = Path(os.environ.get("RESEARCH_HUB_DATA_DIR", BASE / "data"))
    directory.mkdir(parents=True, exist_ok=True)
    with contextlib.closing(sqlite3.connect(directory / "quota.sqlite3", timeout=10)) as db:
        db.row_factory = sqlite3.Row
        db.executescript("""
            CREATE TABLE IF NOT EXISTS quotas (
                provider TEXT PRIMARY KEY, windows TEXT NOT NULL DEFAULT '[]',
                auto_hi INTEGER NOT NULL DEFAULT 1, observed_reset TEXT,
                manual_reset TEXT, interval_hours REAL, last_poll TEXT
            );
            CREATE TABLE IF NOT EXISTS resets (
                provider TEXT, reset_at TEXT, source TEXT NOT NULL,
                status TEXT NOT NULL, at TEXT NOT NULL, PRIMARY KEY(provider, reset_at)
            );
            CREATE INDEX IF NOT EXISTS resets_latest ON resets(provider, at DESC);
        """)
        with db:
            yield db


def ensure(db, provider):
    if provider.partition(":")[0] not in PROVIDERS:
        raise ValueError("未知的 AI 供应商")
    db.execute("INSERT OR IGNORE INTO quotas(provider) VALUES(?)", (provider,))


def number(value):
    try:
        n = float(value)
        return n if math.isfinite(n) and n >= 0 else None
    except (ValueError, TypeError):
        return None


def reset_time(value, at):
    if not value:
        return None
    try:
        value = str(value)
        if re.fullmatch(r"(?:\d+(?:\.\d+)?(?:ms|[dhms]))+", value):
            scale = {"d": 86400, "h": 3600, "m": 60, "s": 1, "ms": 0.001}
            seconds = sum(float(n) * scale[u] for n, u in re.findall(r"(\d+(?:\.\d+)?)(ms|[dhms])", value))
            return iso(at + timedelta(seconds=math.ceil(seconds)))
        return iso(parse_time(value))
    except (OSError, OverflowError, ValueError):
        return None


def observe(provider, headers, status=200, observed_at=None, account_id=""):
    """Store whitelisted metrics. Retry-After and token charges alone do not identify quota windows."""
    if not headers or provider not in PROVIDERS:
        return
    at = parse_time(observed_at) if observed_at else now()
    h = {str(k).lower(): v for k, v in headers.items()}
    windows = []
    if provider.endswith("-cli"):
        for name in ("primary", "secondary", "five_hour", "seven_day", "seven_day_opus", "seven_day_sonnet"):
            prefix = f"x-hub-quota-{name}-"
            pct = number(h.get(prefix + "used-percent"))
            reset = reset_time(h.get(prefix + "reset"), at)
            if pct is not None and pct <= 100:
                windows.append(dict(name=name, limit=None, remaining=None, used_percent=pct, reset_at=reset))
    elif provider in {"openai", "anthropic", "compatible", "gemini"}:
        for name in ("requests", "tokens", "input-tokens", "output-tokens", "project-tokens"):
            if provider == "anthropic":
                prefix = f"anthropic-ratelimit-{name}-"
                limit, left, reset = (h.get(prefix + key) for key in ("limit", "remaining", "reset"))
            else:
                limit, left, reset = (h.get(f"x-ratelimit-{key}-{name}") for key in ("limit", "remaining", "reset"))
            remaining, capacity = number(left), number(limit)
            if remaining is None and capacity is None:
                continue
            pct = None if not capacity or remaining is None else 100 * (1 - min(1, remaining / capacity))
            windows.append(dict(name=name, limit=capacity, remaining=remaining,
                                used_percent=pct, reset_at=reset_time(reset, at)))
    if not windows:
        return
    observed = iso(at)
    for w in windows:
        w["observed_at"] = observed
    scope = account_scope(provider, account_id)
    with connection() as db:
        ensure(db, scope)
        old = db.execute("SELECT windows,observed_reset FROM quotas WHERE provider=?", (scope,)).fetchone()
        prior = json.loads(old["windows"])
        if prior and prior[0]["observed_at"] > observed:
            return
        if not provider.endswith("-cli"):
            # API responses can report requests and tokens independently. Keep a
            # missing window until its reset, or for one hour if no reset is known.
            names = {w["name"] for w in windows}
            for window in prior:
                if window["name"] in names:
                    continue
                expires = parse_time(window["reset_at"]) if window["reset_at"] else (
                    parse_time(window["observed_at"]) + timedelta(hours=1))
                if expires > at:
                    windows.append(window)
        exhausted = [w for w in windows if w["name"] not in ("seven_day_opus", "seven_day_sonnet")
                     and (w["remaining"] == 0 or w["used_percent"] == 100)]
        pending = old["observed_reset"]
        if not PINGING.get():
            if any(w["reset_at"] is None for w in exhausted):
                pending = None
            else:
                due = max((w["reset_at"] for w in exhausted if w["reset_at"] >= observed), default=None)
                # A replenishment report may arrive before a due greeting is reserved.
                if due or not pending or pending > observed:
                    pending = due
        db.execute("UPDATE quotas SET windows=?, observed_reset=? WHERE provider=?",
                   (json.dumps(windows), pending, scope))


def account_scope(provider, account_id):
    return f"{provider}:{account_id}" if account_id else provider


def configure(provider, *, auto_hi, next_reset_at=None, interval_hours=None, account_id=None):
    from scripts.hub_settings import provider_account
    account = provider_account(provider, account_id)
    provider = account_scope(provider, account["id"] if account else "")
    if not isinstance(auto_hi, bool):
        raise ValueError("auto_hi 需要布尔值")
    try:
        reset = iso(parse_time(next_reset_at)) if next_reset_at else None
    except (TypeError, ValueError, OSError, OverflowError):
        raise ValueError("重置时间必须为有效的带时区日期") from None
    hours = None if interval_hours in (None, "") else number(interval_hours)
    if interval_hours not in (None, "") and (not hours or not reset or hours * 3600 < 1):
        raise ValueError("重复周期需要有效的首次重置时间和至少一秒的间隔")
    if hours:
        try:
            parse_time(reset) + timedelta(hours=hours)
        except OverflowError:
            raise ValueError("重复周期超出日期范围") from None
    with connection() as db:
        ensure(db, provider)
        db.execute("UPDATE quotas SET auto_hi=?,manual_reset=?,interval_hours=? WHERE provider=?",
                   (int(auto_hi), reset, hours, provider))
    return {"auto_hi": auto_hi, "next_reset_at": reset, "interval_hours": hours}


def snapshot():
    from scripts.ai_providers import providers
    listed = providers()
    clock = now()
    stamp = iso(clock)
    if not listed:
        return {"providers": [], "checked_at": stamp}
    scopes = [account_scope(entry["id"], entry.get("account_id")) for entry in listed]
    with connection() as db:
        values = ','.join('(?)' for _ in scopes)
        rows = {
            row["scope"]: dict(row) for row in db.execute(f"""
                WITH selected(scope) AS (VALUES {values})
                SELECT s.scope, q.windows, q.auto_hi, q.manual_reset, q.interval_hours,
                       q.observed_reset, r.at, r.status, r.source, r.reset_at
                FROM selected AS s
                LEFT JOIN quotas AS q ON q.provider = s.scope
                LEFT JOIN resets AS r ON r.rowid = (
                    SELECT rowid FROM resets WHERE provider = s.scope
                    ORDER BY at DESC, rowid DESC LIMIT 1
                )
            """, scopes)
        }
    result = []
    for entry, scope in zip(listed, scopes):
        pid = entry["id"]
        row = rows[scope]
        windows = json.loads(row["windows"] or "[]")
        last = {key: row[key] for key in ("at", "status", "source", "reset_at")} if row["at"] else None
        auto = row["auto_hi"] is None or bool(row["auto_hi"])
        due = row["manual_reset"] or row["observed_reset"]
        status = "unknown"
        if not entry["configured"]:
            status = "unconfigured"
        elif windows:
            latest = parse_time(windows[0]["observed_at"])
            expired = all(w["reset_at"] and w["reset_at"] <= stamp for w in windows)
            status = "stale" if expired or clock - latest > timedelta(hours=1) else "observed"
        result.append({**entry, "scope": SCOPES[pid], "status": status, "windows": windows,
                       "schedule": {"auto_hi": auto, "next_reset_at": row["manual_reset"],
                                    "interval_hours": row["interval_hours"]},
                       "next_ping_at": due if auto and entry["configured"] else None,
                       "last_ping": last})
    return {"providers": result, "checked_at": stamp}


def _codex_headers(executable):
    """Read-only Codex App Server request over its documented JSONL stdio transport."""
    p = subprocess.Popen([executable, "app-server"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL)
    deadline = time.monotonic() + 12
    buffer = b""

    def send(message):
        p.stdin.write(json.dumps(message).encode() + b"\n")
        p.stdin.flush()

    def response(wanted):
        nonlocal buffer
        while time.monotonic() < deadline:
            while b"\n" in buffer:
                line, buffer = buffer.split(b"\n", 1)
                event = json.loads(line)
                if event.get("id") == wanted:
                    return event.get("result") or {}
            if not select.select([p.stdout], [], [], max(0, deadline - time.monotonic()))[0]:
                break
            chunk = os.read(p.stdout.fileno(), 16384)
            if not chunk or len(buffer) + len(chunk) > 2_000_000:
                break
            buffer += chunk
        return {}

    try:
        send({"method": "initialize", "id": 1, "params": {
            "clientInfo": {"name": "research_hub", "title": "Research Hub", "version": "1.0"},
            "capabilities": {}}})
        if not response(1):
            return {}
        send({"method": "initialized"})
        send({"method": "account/rateLimits/read", "id": 2, "params": {}})
        limits = response(2).get("rateLimits") or {}
        headers = {}
        for name in ("primary", "secondary"):
            window = limits.get(name) or {}
            if "usedPercent" in window:
                headers[f"x-hub-quota-{name}-used-percent"] = window["usedPercent"]
                headers[f"x-hub-quota-{name}-reset"] = window.get("resetsAt")
        return headers
    finally:
        p.terminate()
        try:
            p.wait(2)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
        p.stdin.close()
        p.stdout.close()


def _claude_headers(executable):
    """Read Claude Code's own usage control response without sending a prompt."""
    from scripts.ai_providers import _cli_env

    args = [executable, "--print", "--input-format", "stream-json", "--output-format", "stream-json",
            "--verbose", "--tools", "", "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}',
            "--setting-sources", "", "--settings", '{"disableAllHooks":true}', "--no-session-persistence"]
    with tempfile.TemporaryDirectory(prefix="hub-quota-") as working:
        p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             cwd=working, env=_cli_env())
        deadline = time.monotonic() + 16
        pending = b""
        try:
            request = {"type": "control_request", "request_id": "hub-usage",
                       "request": {"subtype": "get_usage", "skip_behaviors": True}}
            p.stdin.write(json.dumps(request).encode() + b"\n")
            p.stdin.flush()
            while time.monotonic() < deadline:
                if not select.select([p.stdout], [], [], max(0, deadline - time.monotonic()))[0]:
                    break
                chunk = os.read(p.stdout.fileno(), 16384)
                if not chunk or len(pending) + len(chunk) > 2_000_000:
                    break
                pending += chunk
                while b"\n" in pending:
                    line, pending = pending.split(b"\n", 1)
                    if not line.strip():
                        continue
                    event = json.loads(line)
                    response = event.get("response", {})
                    if event.get("type") == "control_response" and response.get("request_id") == "hub-usage":
                        return _claude_usage(response.get("response") or {})
            return {}
        finally:
            p.terminate()
            try:
                p.wait(2)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
            p.stdin.close()
            p.stdout.close()


def _claude_usage(payload):
    limits = payload.get("rate_limits") if payload.get("rate_limits_available") is True else None
    if not isinstance(limits, dict):
        return {}
    headers = {}
    for name in ("five_hour", "seven_day", "seven_day_opus", "seven_day_sonnet"):
        window = limits.get(name)
        if isinstance(window, dict) and type(window.get("utilization")) in (int, float):
            headers[f"x-hub-quota-{name}-used-percent"] = window["utilization"]
            headers[f"x-hub-quota-{name}-reset"] = window.get("resets_at")
    return headers


def poll_account(provider, command, reader, force=False):
    binary = shutil.which(command)
    if not binary:
        return False
    with connection() as db:
        ensure(db, provider)
        if force:
            db.execute("UPDATE quotas SET last_poll=? WHERE provider=?", (iso(now()), provider))
        else:
            cutoff = iso(now() - timedelta(minutes=5))
            changed = db.execute("UPDATE quotas SET last_poll=? WHERE provider=? AND "
                                 "(last_poll IS NULL OR last_poll<=?)", (iso(now()), provider, cutoff))
            if not changed.rowcount:
                return False
    try:
        headers = reader(binary)
        observe(provider, headers)
        return bool(headers)
    except (OSError, ValueError, TypeError, AttributeError):
        return False


def poll_now():
    """Actively query all installed local CLI agents in parallel for fresh quota windows."""
    from concurrent.futures import ThreadPoolExecutor
    from scripts.ai_providers import providers

    listed = {p["id"]: p for p in providers() if p["configured"]}
    jobs = []
    if "codex-cli" in listed:
        jobs.append(("codex-cli", "codex", _codex_headers))
    if "claude-cli" in listed:
        jobs.append(("claude-cli", "claude", _claude_headers))
    if jobs:
        with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
            list(pool.map(lambda item: poll_account(item[0], item[1], item[2], force=True), jobs))
    return snapshot()


def reserve(provider, stamp):
    """Commit receipt before sending; ambiguous delivery on process death never replays."""
    with connection() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM quotas WHERE provider=?", (provider,)).fetchone()
        if not row or not row["auto_hi"]:
            return
        manual = row["manual_reset"]
        due = manual or row["observed_reset"]
        if not due or due > stamp:
            return
        next_manual = None
        if manual and row["interval_hours"]:
            step = timedelta(hours=row["interval_hours"])
            elapsed = parse_time(stamp) - parse_time(manual)
            due_dt = parse_time(manual) + (elapsed // step) * step
            due = iso(due_dt)
            next_manual = iso(due_dt + step)
        remaining_observed = row["observed_reset"]
        if remaining_observed and remaining_observed <= stamp:
            remaining_observed = None
        db.execute("UPDATE quotas SET manual_reset=?,observed_reset=? WHERE provider=?",
                   (next_manual, remaining_observed, provider))
        inserted = db.execute("INSERT OR IGNORE INTO resets VALUES(?,?,?,?,?)",
                              (provider, due, "manual" if manual else "observed", "reserved", stamp))
        return due if inserted.rowcount else None


def tick():
    from scripts.ai_providers import generate, providers
    listed = {p["id"]: p for p in providers() if p["configured"]}
    if "codex-cli" in listed:
        poll_account("codex-cli", "codex", _codex_headers)
    if "claude-cli" in listed:
        poll_account("claude-cli", "claude", _claude_headers)
    for pid, entry in listed.items():
        identity = entry.get("account_id")
        scope = account_scope(pid, identity)
        due = reserve(scope, iso(now()))
        if not due:
            continue
        context = PINGING.set(True)
        try:
            options = {"account_id": identity} if identity is not None and not pid.endswith("-cli") else {}
            generate(pid, [{"role": "user", "content": "hi"}], **options)
            status = "sent"
        except Exception:
            status = "failed"
        finally:
            PINGING.reset(context)
        with connection() as db:
            db.execute("UPDATE resets SET status=?, at=? WHERE provider=? AND reset_at=?",
                       (status, iso(now()), scope, due))
