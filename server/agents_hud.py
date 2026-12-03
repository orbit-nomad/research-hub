from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, wait
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import json
import logging
import math
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
from threading import Event, Lock, Thread
import time
from urllib.parse import urlencode, urlsplit

from . import net, storage
from .config import AGENT_DEFAULTS, Config, redact, settings

AGENTS = {"claude_code": "Claude Code", "codex": "Codex", "antigravity": "Antigravity",
          "deepseek_harness": "DeepSeek Harness"}
LOG = logging.getLogger(__name__)
_cfg = Config()
_lock = Lock()
_snapshot = {}
_balances = {}
_reported = {}
_refresh = None
_probes = {}
_pool = None
_last = 0.
_stopping = False


def stop_process(process):
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        process.wait()
        return
    try:
        process.wait(timeout=1)
    except subprocess.TimeoutExpired:
        pass
    finally:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait()


def run_command(argv, timeout):
    with subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
                          start_new_session=True) as process:
        try:
            out, _ = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            stop_process(process)
            process.communicate()
            raise TimeoutError("Command timed out") from None
        if process.returncode:
            raise OSError(f"Command exited with status {process.returncode}")
        return out[:4_000_000].decode("utf-8", "replace")


def mask_email(text):
    return re.sub(r"([\w.!#$%&'*+/=?^{}~-])[\w.!#$%&'*+/=?^{}~-]*@([\w.-]+\.[A-Za-z]{2,})",
                  r"\1***@\2", str(text or ""))


def _number(value):
    try:
        number = float(value) if not isinstance(value, bool) else math.nan
        return number if math.isfinite(number) else None
    except (TypeError, ValueError, OverflowError):
        return None


def _timestamp(value):
    try:
        if isinstance(value, str) and not value.isdecimal():
            return storage.iso_utc(value)
        seconds = _number(value)
        if seconds is not None:
            return storage.iso_utc(datetime.fromtimestamp(seconds / 1000 if seconds > 1e11 else seconds, timezone.utc))
    except (ValueError, OSError, OverflowError):
        pass
    return None


def _window(kind, raw, event_at=None):
    if not isinstance(raw, dict):
        return None
    used = _number(raw.get("usedPercent", raw.get("used_percent")))
    if used is None or used < 0 or used > 1000:
        return None
    reset = _timestamp(raw.get("resetsAt", raw.get("resets_at")))
    relative = _number(raw.get("resets_in_seconds"))
    if not reset and event_at and relative is not None and 0 <= relative <= 366 * 86400:
        reset = storage.iso_utc(datetime.fromisoformat(event_at[:-1] + "+00:00") + timedelta(seconds=relative))
    return {"kind": kind, "used_pct": used, "window_minutes": _number(raw.get("windowMinutes", raw.get("window_minutes"))),
            "resets_at": reset, "reset_label": mask_email(raw.get("resetDescription"))[:80] or None}


def detect_cli(agent_id):
    argv = list(settings().get(f"agents.{agent_id}.cli_argv") or ())
    if not argv:
        return None, []
    executable = shutil.which(argv[0])
    if not executable and agent_id == "deepseek_harness" and argv[0] == "dsh":
        return shutil.which("deepseek-harness"), argv
    return executable, argv


def _account_id(value):
    return hashlib.sha256(str(value).encode()).hexdigest()[:16] if value else ""


class OrcaAdapter:
    @staticmethod
    def parse(document):
        result = document.get("result", {})
        rates = result.get("rateLimits") or {}
        found = {}
        for agent, key in (("claude_code", "claude"), ("codex", "codex"), ("antigravity", "antigravity")):
            accounts = result.get(key) or {}
            default = accounts.get("systemDefault") or {}
            known_id = accounts.get("activeAccountId") or accounts.get("selectedAccountId")
            listed = next((row for ident in (known_id, accounts.get("selectedAccountId")) if ident
                           for row in accounts.get("accounts") or [] if row.get("id") == ident), {})
            current = accounts.get("currentAccount") or {}
            identity = current.get("email") or listed.get("email") or default.get("email")
            rate = rates.get(key) or {}
            if key == "antigravity":
                quotas = rates.get("antigravityAccounts") or []
                if isinstance(quotas, dict):
                    quotas = [dict(row, accountId=row.get("accountId") or ident) for ident, row in quotas.items()
                              if isinstance(row, dict)]
                ids = {current["accountId"]} if current.get("accountId") else set()
                if not current.get("email") or str(current["email"]).casefold() == str(listed.get("email", "")).casefold():
                    ids.update(ident for ident in (listed.get("id") or known_id,) if ident)
                rate = next((row for row in quotas if isinstance(row, dict)
                             and (identity and str(row.get("email", "")).casefold() == str(identity).casefold()
                                  or row.get("accountId", row.get("id")) in ids)), {})
                if not rate and not identity and not ids and len(quotas) == 1 and isinstance(quotas[0], dict):
                    rate = quotas[0]
                rate = rate.get("rateLimits") or rate.get("quota") or rate
            windows = [item for raw, kind in (("session", "session_5h"), ("weekly", "weekly"), ("monthly", "monthly"),
                                               ("daily", "daily")) if (item := _window(kind, rate.get(raw)))]
            if not windows:
                for raw in rate.get("windows", []):
                    if isinstance(raw, dict) and (window := _window(raw.get("kind", "session_5h"), raw)):
                        windows.append(window)
            label = " · ".join(filter(None, (mask_email(identity), mask_email(rate.get("planType")))))[:160]
            route = "account" if (windows or known_id or default.get("hasAuth") or
                                  accounts.get("agyInstalled") and not accounts.get("chatAgySignedOut")) else "none"
            if str(default.get("authKind", "")).lower() in ("api_key", "apikey") and not windows:
                route = "api"
            found[agent] = {"windows": windows, "account_label": label or None, "auth_route": route,
                            "account_key": _account_id(identity or known_id or default.get("providerAccountId")),
                            "reported_status": rate.get("status"), "error": redact(mask_email(rate.get("error")))[:240] or None,
                            "version": accounts.get("chatAgyVersion"), "detected": bool(accounts.get("agyInstalled")),
                            "checked_at": _timestamp(rate.get("updatedAt")) or storage.now_iso()}
        return found

    def fetch(self):
        if not _cfg.orca_bin or net.is_offline():
            return {}
        return self.parse(json.loads(run_command([_cfg.orca_bin, "account", "list", "--json"], 8)))


class LocalFilesAdapter:
    @staticmethod
    def auth_route(agent_id, home):
        if agent_id == "claude_code":
            filename = Path(os.environ.get("CLAUDE_CONFIG_DIR", home / ".claude")) / "settings.json"
            try:
                with filename.open("rb") as handle:
                    doc = json.loads(handle.read(262144))
            except (OSError, ValueError):
                doc = {}
            if not isinstance(doc, dict):
                doc = {}
            local_env = doc.get("env")
            local_env = local_env if isinstance(local_env, dict) else {}

            def get(key):
                return local_env.get(key, os.environ.get(key))

            if any(str(get(key)).lower() in ("1", "true") for key in (
                    "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY")):
                return "api"
            endpoint = get("ANTHROPIC_BASE_URL")
            has_credentials = get("ANTHROPIC_API_KEY") or get("ANTHROPIC_AUTH_TOKEN") or doc.get("apiKeyHelper")
            if has_credentials:
                try:
                    if isinstance(endpoint, str) and endpoint and net.origin(endpoint) != net.origin(OFFICIAL_BASES["anthropic"]):
                        return "relay"
                except OSError:
                    return "none"
                return "api"
        elif agent_id == "deepseek_harness":
            if os.environ.get("DEEPSEEK_API_KEY"):
                return "api"
            profile = Path(os.environ.get("DSH_HOME", home / ".dsh")) / "profiles" / "desktop" / "cordis.patch.yml"
            try:
                with profile.open("rb") as handle:
                    selectors = re.findall(rb"""(?im)^\s*provider:[ \t]*['"]?(deepseek|relay|openrouter|newapi)\b""",
                                           handle.read(65536))
                if selectors:
                    return "api" if selectors[-1].lower() == b"deepseek" else "relay"
            except OSError:
                pass
        return "none"

    @staticmethod
    def codex_limits(home):
        base = home / "sessions"
        paths = sorted(base.glob("*/*/*/*.jsonl"), key=lambda p: str(p), reverse=True)[:24]
        for path in paths:
            try:
                with path.open("rb") as stream:
                    length = path.stat().st_size
                    stream.seek(max(0, length - 262144))
                    if stream.tell():
                        stream.readline()
                    lines = stream.read(262144).splitlines()
                for line in reversed(lines):
                    if b'"rate_limits"' not in line:
                        continue
                    try:
                        entry = json.loads(line)
                    except ValueError:
                        continue
                    if not isinstance(entry, dict):
                        continue
                    payload = entry.get("payload") or entry
                    if not isinstance(payload, dict):
                        continue
                    limits = payload.get("rate_limits") or {}
                    if not isinstance(limits, dict):
                        continue
                    if limits.get("limit_id") not in (None, "codex"):
                        continue
                    stamp = _timestamp(entry.get("timestamp")) or _timestamp(path.stat().st_mtime)
                    windows = []
                    for key, fallback in (("primary", "session_5h"), ("secondary", "weekly")):
                        raw = limits.get(key)
                        if not isinstance(raw, dict):
                            continue
                        minutes = _number(raw.get("window_minutes"))
                        kind = "monthly" if minutes and minutes >= 28 * 1440 else fallback
                        if item := _window(kind, raw, stamp):
                            windows.append(item)
                    if windows:
                        return windows, stamp
            except OSError:
                continue
        return [], None

    def fetch(self, agent_id, processes):
        home = Path.home()
        executable, _ = detect_cli(agent_id)
        homes = {
            "claude_code": [home / ".claude"], "codex": [Path(os.environ.get("CODEX_HOME", home / ".codex"))],
            "antigravity": list((home / ".gemini").glob("antigravity*")),
            "deepseek_harness": [home / ".dsh", *home.glob(".deepseek*")],
        }
        windows, checked_at, route, version = [], None, self.auth_route(agent_id, home), None
        if executable:
            try:
                version = run_command([executable, "--version"], 5).splitlines()[0][:160]
            except (OSError, IndexError):
                pass
        active = bool(executable and Path(executable).name in processes)
        if agent_id == "codex":
            folder = homes[agent_id][0]
            try:
                with (folder / "auth.json").open("rb") as handle:
                    mode = json.loads(handle.read(262144)).get("auth_mode")
                route = "account" if mode in ("chatgpt", "account") else "api" if mode in ("apikey", "api_key") else "none"
            except (OSError, ValueError, AttributeError):
                pass
            windows, checked_at = self.codex_limits(folder)
            if windows and route == "none":
                route = "account"
            active = active or bool(checked_at and _age(checked_at) < 180)
        return {"detected": bool(executable), "install": {"cli_path": executable, "version": version,
                "config_dir_present": any(p.is_dir() for p in homes[agent_id])}, "auth_route": route, "active": active,
                "windows": windows, "checked_at": checked_at, "last_activity_at": checked_at}


OFFICIAL_BASES = {"anthropic": "https://api.anthropic.com", "openai": "https://api.openai.com",
                  "deepseek": "https://api.deepseek.com", "gemini": "https://generativelanguage.googleapis.com"}


def _balance_style(channel):
    style = channel["balance_style"]
    if style != "none" or not channel["api_key"]:
        return style
    if channel["kind"] == "official_api" and channel["protocol"] == "deepseek":
        return "deepseek"
    if channel["kind"] == "relay" and channel["agent_id"] == "deepseek_harness":
        return "newapi_user"
    return "none"


def _balance_identity(channel):
    fields = ("agent_id", "kind", "protocol", "base_url", "api_key", "balance_style", "balance_url", "balance_path")
    return hashlib.sha256(storage.dumps([channel[field] for field in fields]).encode()).hexdigest()


class OfficialBalanceAdapter:
    def fetch(self, channel):
        style = _balance_style(channel)
        base = (channel["base_url"] or OFFICIAL_BASES.get(channel["protocol"]) or "").rstrip("/")
        key = channel["api_key"]

        def get(url, credential_origin):
            headers = {"Authorization": "Bearer " + key} if key and net.origin(url) == net.origin(credential_origin) else {}
            return net.fetch_json(url, headers=headers, timeout=4, retries=0, pinned_origin=url,
                                  allow_private=channel["kind"] == "relay" and bool(base) and net.origin(url) == net.origin(base))

        balance, used, exhausted = None, None, False
        if style == "deepseek" and channel["kind"] == "official_api" and channel["protocol"] == "deepseek":
            base = OFFICIAL_BASES["deepseek"]
            obj = get(base + "/user/balance", base)
            record = (obj.get("balance_infos") or [{}])[0]
            amount = _number(record.get("total_balance"))
            if amount is not None:
                balance = {"amount": amount, "currency": str(record.get("currency", "USD"))[:8],
                           "granted": _number(record.get("granted_balance")), "topped_up": _number(record.get("topped_up_balance"))}
            exhausted = obj.get("is_available") is False
        elif style == "openai_billing" and base:
            endpoint = re.sub(r"/v1$", "", base) + "/dashboard/billing/"
            hard = _number(get(endpoint + "subscription", base).get("hard_limit_usd"))
            today = datetime.now(timezone.utc).date()
            date_query = urlencode({"start_date": today - timedelta(days=99), "end_date": today + timedelta(days=1)})
            spent = _number(get(endpoint + "usage?" + date_query, base).get("total_usage"))
            if hard is not None and spent is not None:
                balance = {"amount": hard - spent / 100, "currency": "USD", "granted": hard, "topped_up": None}
                used = 100 * spent / (100 * hard) if hard > 0 else None
        elif style == "newapi_user" and base:
            parts = urlsplit(base)
            obj = get(f"{parts.scheme}://{parts.netloc}/api/user/self", base).get("data", {})
            quota, spent = _number(obj.get("quota")), _number(obj.get("used_quota"))
            if quota is not None:
                balance = {"amount": quota / 500000, "currency": "USD", "granted": None, "topped_up": None}
                if spent is not None and quota + spent > 0:
                    used = 100 * spent / (spent + quota)
        elif style == "custom_json" and channel["balance_url"] and channel["balance_path"]:
            url = channel["balance_url"]
            obj = get(url, base) if base else net.fetch_json(url, timeout=4, retries=0)
            for segment in channel["balance_path"].split("."):
                obj = obj.get(segment) if isinstance(obj, dict) else None
            amount = _number(obj.get("amount", obj.get("balance"))) if isinstance(obj, dict) else _number(obj)
            if amount is not None:
                balance = {"amount": amount, "currency": str(obj.get("currency", "USD"))[:8] if isinstance(obj, dict) else "USD",
                           "granted": None, "topped_up": None}
        return {"balance": balance, "used_pct": used,
                "exhausted": exhausted or bool(balance and balance["amount"] <= 0), "checked_at": storage.now_iso()}


def _age(stamp):
    if not stamp:
        return math.inf
    return max(0, (datetime.now(timezone.utc) - datetime.fromisoformat(stamp[:-1] + "+00:00")).total_seconds())


def _blank(agent_id):
    return {"agent_id": agent_id, "name": AGENTS[agent_id], "detected": False,
            "install": {"cli_path": None, "version": None, "config_dir_present": False},
            "auth_route": "none", "account_label": None, "status": "unknown", "exhausted": False,
            "rate_limited": False, "active": False, "primary_used_pct": None, "windows": [], "balance": None,
            "burn_rate_pct_per_hour": None, "resets_at": None, "last_activity_at": None, "channels": [],
            "source": "local_files", "source_mode": "cached", "checked_at": None, "error": None}


class SeedAdapter:
    def fetch(self):
        return {agent: dict(_blank(agent), detected=True, auth_route="account", source="seed", source_mode="seed",
                            windows=[{"kind": "session_5h", "window_minutes": 300, "used_pct": used,
                                      "resets_at": storage.iso_utc(datetime.now(timezone.utc) + timedelta(hours=2)),
                                      "reset_label": None}], checked_at=storage.now_iso())
                for agent, used in zip(AGENTS, (42, 81, 28, 16))}


@dataclass(frozen=True)
class GateResult:
    open: bool
    reason: str = None
    resets_at: str = None
    agent_id: str = None
    status: str = "ok"

    @property
    def allowed(self):
        return self.open

    @property
    def ok(self):
        return self.open


def _valid_windows(windows):
    now = storage.now_iso()
    return [w for w in windows if not w["resets_at"] or w["resets_at"] > now]


def _reset(windows):
    return max((w["resets_at"] for w in windows), default=None) if all(w["resets_at"] for w in windows) else None


def _status(windows, exhausted, used, thresholds):
    used = max([w["used_pct"] for w in windows] + ([used] if used is not None else [-1]))
    if exhausted or used >= 100:
        return "exhausted"
    if used < 0:
        return "unknown"
    if used >= thresholds["critical_pct"]:
        return "critical"
    return "warning" if used >= thresholds["warn_pct"] else "ok"


def _history(db, item, channel_id=None, identity=""):
    value = item["primary_used_pct"]
    windows = item["windows"]
    balance = item["balance"]
    label = item["source"] + ("@" + identity if identity else "")
    channel = channel_id
    last = db.execute("""SELECT * FROM agent_quota_history WHERE agent_id=? AND channel_id IS ? AND source=?
                         ORDER BY id DESC LIMIT 1""", (item["agent_id"], channel, label)).fetchone()
    burn = None
    stamp = storage.now_iso()
    if last and windows and identity:
        prior = json.loads(last["windows_json"])
        for window in windows[:1]:
            match = next((w for w in prior if w["kind"] == window["kind"] and
                          w["resets_at"] and w["resets_at"] == window["resets_at"]), None)
            elapsed = _age(last["captured_at"])
            if match and elapsed >= 30 and window["used_pct"] >= match["used_pct"]:
                burn = round((window["used_pct"] - match["used_pct"]) * 3600 / elapsed, 2)
    encoded_windows, encoded_balance = storage.dumps(windows), storage.dumps(balance) if balance is not None else None
    if not (last and _age(last["captured_at"]) < 300 and
            (last["primary_used_pct"], last["windows_json"], last["balance_json"], last["status"]) ==
            (value, encoded_windows, encoded_balance, item["status"])):
        db.execute("""INSERT INTO agent_quota_history(agent_id,channel_id,captured_at,status,primary_used_pct,
                      windows_json,balance_json,source) VALUES(?,?,?,?,?,?,?,?)""",
                   (item["agent_id"], channel, stamp, item["status"], value, encoded_windows, encoded_balance, label))
    return burn


def _run_probe(fn, *args):
    net.configure(_cfg)
    storage.bind_data_dir(_cfg.data_dir)
    try:
        return fn(*args)
    finally:
        storage.close_connections()


def _process_names():
    try:
        return {Path(line.strip().split(None, 1)[-1]).name for line in
                run_command(["ps", "-Ao", "pid,comm"], 3).splitlines() if line.strip()}
    except OSError:
        return set()


def _local_probe(agent, processes_future):
    try:
        processes = processes_future.result(timeout=3.2)
    except Exception:
        processes = set()
    return LocalFilesAdapter().fetch(agent, processes)


def _refresh_worker(done):
    global _snapshot, _balances, _last, _refresh
    storage.bind_data_dir(_cfg.data_dir)
    net.configure(_cfg)
    try:
        db = storage.hub_db()
        thresholds = settings().get("quota")
        channels = [dict(r) for r in db.execute("SELECT * FROM channels WHERE enabled=1 ORDER BY is_default DESC,id")]
        channel_keys = {ch["id"]: "channel:" + ch["id"] + ":" + _balance_identity(ch) for ch in channels}
        tasks = {}
        for key, fn, args in [
            ("orca", OrcaAdapter().fetch, ()),
            ("ps", _process_names, ()),
        ]:
            tasks[key] = _probes.get(key)
            if tasks[key] is None or tasks[key].done():
                tasks[key] = _pool.submit(_run_probe, fn, *args)
        for agent in AGENTS:
            key = "local:" + agent
            tasks[key] = _probes.get(key)
            if tasks[key] is None or tasks[key].done():
                tasks[key] = _pool.submit(_run_probe, _local_probe, agent, tasks["ps"])
        if not net.is_offline():
            for ch in [row for row in channels if _balance_style(row) != "none"][:16]:
                key = channel_keys[ch["id"]]
                tasks[key] = _probes.get(key)
                if tasks[key] is None or tasks[key].done():
                    tasks[key] = _pool.submit(_run_probe, OfficialBalanceAdapter().fetch, ch)
        _probes.clear()
        _probes.update(tasks)
        wait(tasks.values(), timeout=9.5)
        results = {}
        for key, future in tasks.items():
            if future.done() and not future.cancelled():
                try:
                    results[key] = future.result()
                except (OSError, ValueError, TypeError, AttributeError):
                    continue
            elif not future.running():
                future.cancel()
        orca = results.get("orca", {})
        with _lock:
            prior, prior_balances = deepcopy(_snapshot), deepcopy(_balances)
        balances = {}
        for ch in channels:
            ident = ch["id"]
            key = channel_keys[ident]
            previous = prior_balances.get(ident, {})
            balance = results.get(key) or (previous if previous.get("identity") == key else None)
            if balance:
                balances[ident] = dict(balance, stale=key not in results, identity=key)
        updated = {}
        for agent in AGENTS:
            local = results.get("local:" + agent)
            quota = orca.get(agent, {})
            if local is None and not quota and agent in prior:
                updated[agent] = dict(prior[agent], source_mode="cached", stale=True)
                continue
            item = dict(_blank(agent), **(local or {}))
            orca_windows = _valid_windows(quota.get("windows", []))
            local_route = item["auth_route"]
            local_configured = agent in ("claude_code", "deepseek_harness") and local_route in ("api", "relay")
            windows = [] if local_configured else orca_windows or _valid_windows(item["windows"])
            source = "orca" if not local_configured and (orca_windows or not windows
                                                        and quota.get("auth_route") == "account") else "local_files"
            item.update(windows=windows, source=source, source_mode="live", stale=False)
            if quota:
                if not local_configured and quota["auth_route"] != "none":
                    item["auth_route"] = quota["auth_route"]
                item.update(account_label=quota["account_label"], detected=item["detected"] or quota["detected"],
                            checked_at=quota["checked_at"] if source == "orca" else item["checked_at"],
                            error=quota["error"] if source == "orca" else None)
                item["install"]["version"] = item["install"]["version"] or quota["version"]
            previous = prior.get(agent, {})
            if not local_configured and not item["windows"] and previous.get("windows") and (
                    "orca" not in results and previous.get("source") == "orca" or local is None):
                item.update(windows=_valid_windows(previous["windows"]), source=previous["source"], source_mode="cached",
                            stale=True, checked_at=previous.get("checked_at"), account_label=previous.get("account_label"))
            item["checked_at"] = item["checked_at"] or storage.now_iso()
            item["primary_used_pct"] = item["windows"][0]["used_pct"] if item["windows"] else None
            blocked = [w for w in item["windows"] if w["used_pct"] >= thresholds["auto_pause_threshold"]]
            item["resets_at"] = _reset(blocked) if blocked else item["windows"][0]["resets_at"] if item["windows"] else None
            item["status"] = _status(item["windows"], False, None, thresholds)
            if not item["detected"] and item["auth_route"] == "none" and not item["windows"]:
                item["status"] = "unavailable"
            item["exhausted"] = item["status"] == "exhausted"
            item["burn_rate_pct_per_hour"] = _history(db, item, identity=quota.get("account_key", "")) if item["windows"] else None
            updated[agent] = item
        for ch in channels:
            balance = balances.get(ch["id"])
            if balance and not balance["stale"]:
                source = "official_api" if ch["kind"] == "official_api" else "relay"
                status = _status([], balance["exhausted"], balance["used_pct"], thresholds)
                _history(db, dict(agent_id=ch["agent_id"], primary_used_pct=balance["used_pct"], windows=[],
                                  balance=balance["balance"], status=status, source=source), ch["id"])
        with _lock:
            _snapshot, _balances, _last = updated, balances, time.monotonic()
    except Exception:
        LOG.exception("Agent refresh failed")
    finally:
        storage.close_connections()
        with _lock:
            _refresh = None
            done.set()


def _start_refresh():
    global _refresh
    with _lock:
        if _refresh is None and _pool is not None and not _stopping:
            _refresh = Event()
            Thread(target=_refresh_worker, args=(_refresh,), daemon=True, name="rh-quota-refresh").start()
        return _refresh


def initialize(cfg):
    global _cfg, _pool, _snapshot, _balances, _last, _stopping
    _cfg = cfg
    _stopping = False
    _pool = ThreadPoolExecutor(max_workers=12, thread_name_prefix="rh-quota-probe")
    agents = {}
    for ident in AGENTS:
        path, _ = detect_cli(ident)
        agent = _blank(ident)
        agent["detected"] = bool(path)
        agent["install"]["cli_path"] = path
        agent["auth_route"] = LocalFilesAdapter.auth_route(ident, Path.home())
        agents[ident] = agent
    _snapshot, _balances, _last = agents, {}, 0.
    _reported.clear()


def shutdown():
    global _pool, _stopping
    with _lock:
        _stopping = True
        current = _refresh
    if current:
        current.wait(10)
    if _pool:
        _pool.shutdown(wait=True, cancel_futures=True)
        _pool = None
    _probes.clear()


def report_exhaustion(agent_id, channel_id=None, resets_at=None):
    with _lock:
        _reported[(agent_id, channel_id)] = (resets_at, time.monotonic() + 300)
    _start_refresh()


def clear_channel(channel_id):
    with _lock:
        _balances.pop(channel_id, None)
        for key in list(_reported):
            if key[1] == channel_id:
                _reported.pop(key, None)


def _route(channel, agent, balances, reports, thresholds):
    agent_id = agent["agent_id"]
    ident = channel["id"] if channel else None
    local = not channel or channel["kind"] == "local_cli"
    windows = _valid_windows(agent["windows"]) if local else []
    balance = balances.get(ident, {}) if not local else {}
    floor = thresholds["auto_pause_threshold"]
    blocks = [w for w in windows if w["used_pct"] >= floor]
    used = balance.get("used_pct")
    rate = reports.get((agent_id, ident)) or (reports.get((agent_id, None)) if local else None)
    rated = rate and (rate[0] and rate[0] > storage.now_iso() or not rate[0] and rate[1] > time.monotonic())
    exhausted = bool(balance.get("exhausted")) or bool(rated) or any(w["used_pct"] >= 100 for w in blocks)
    blocked = bool(blocks) or exhausted or used is not None and used >= floor
    resets = [w["resets_at"] for w in blocks]
    if rated:
        resets.append(rate[0])
    if not local and blocked and not rated:
        resets.append(None)
    reset = max(resets) if resets and all(resets) else None
    return GateResult(not blocked, "quota_exhausted:" + agent_id if blocked else None, reset, agent_id,
                      _status(windows, exhausted, used, thresholds))


def _state(*, refresh=False):
    quota = settings().get("quota")
    configured = storage.hub_db().execute("SELECT * FROM channels WHERE enabled=1 ORDER BY is_default DESC,id").fetchall()
    channels = [{key: row[key] for key in ("id", "agent_id", "kind", "is_default")} for row in configured]
    with _lock:
        now = storage.now_iso()
        monotonic = time.monotonic()
        for key, (reset, expiry) in tuple(_reported.items()):
            if reset <= now if reset else expiry <= monotonic:
                del _reported[key]
        agents, balances, reports, age = deepcopy(_snapshot), deepcopy(_balances), dict(_reported), time.monotonic() - _last
    balances = {row["id"]: balances[row["id"]] for row in configured if row["id"] in balances
                and balances[row["id"]].get("identity") == "channel:" + row["id"] + ":" + _balance_identity(row)}
    active = {}
    for agent_id in AGENTS:
        active[agent_id] = next((ch for ch in channels if ch["agent_id"] == agent_id and ch["is_default"]), None)
        if active[agent_id] is None:
            items = [ch for ch in channels if ch["agent_id"] == agent_id]
            active[agent_id] = next((ch for ch in items if ch["kind"] == "local_cli"), items[0] if items else None)
    block = None
    if quota["pause_all_on_exhaustion"]:
        for agent_id in AGENTS:
            if settings().get(f"agents.{agent_id}.enabled"):
                check = _route(active[agent_id], agents.get(agent_id, _blank(agent_id)), balances, reports, quota)
                if not check.open:
                    block = check
                    break
    stale_reset = any(w["resets_at"] and w["resets_at"] <= storage.now_iso()
                      for item in agents.values() for w in item["windows"])
    if refresh and (age >= quota["refresh_seconds"] or stale_reset) and not _cfg.offline:
        _start_refresh()
    return quota, channels, agents, balances, reports, active, block, age


def gate(agent_id, channel_id=None):
    quota, channels, agents, balances, reports, active, block, _ = _state(refresh=True)
    if block:
        return block
    channel = next((ch for ch in channels if ch["id"] == channel_id), None) if channel_id else active.get(agent_id)
    agent = agents.get(agent_id) or (_blank(agent_id) if agent_id in AGENTS else {"agent_id": agent_id, "windows": []})
    return _route(channel, agent, balances, reports, quota)


def require_gate(agent_id, channel_id=None):
    result = gate(agent_id, channel_id)
    if not result.open:
        raise storage.APIError(409, "agent_quota_exhausted", "Model quota is exhausted",
                               {"agent_id": result.agent_id, "status": result.status, "resets_at": result.resets_at})


def snapshot(force=False):
    if force:
        event = _start_refresh()
        if event:
            event.wait(9.95)
    quota, channels, agents, balances, reports, active, block, age = _state()
    demo = SeedAdapter().fetch() if _cfg.demo else {}
    items = []
    for agent_id in AGENTS:
        item = deepcopy(demo.get(agent_id) or agents.get(agent_id) or _blank(agent_id))
        route = active[agent_id]
        item["windows"] = _valid_windows(item["windows"])
        if not _cfg.demo:
            selected = _route(route, item, balances, reports, quota)
            item["channels"] = [
                {"channel_id": ch["id"], "kind": ch["kind"],
                 "status": _route(ch, item, balances, reports, quota).status,
                 "balance": balances.get(ch["id"], {}).get("balance")}
                for ch in channels if ch["agent_id"] == agent_id]
            if route and route["kind"] != "local_cli":
                balance = balances.get(route["id"], {})
                item.update(auth_route="relay" if route["kind"] == "relay" else "api", windows=[],
                            balance=balance.get("balance"), primary_used_pct=balance.get("used_pct"),
                            source="relay" if route["kind"] == "relay" else "official_api",
                            source_mode="live" if balance and not balance.get("stale") else "cached",
                            checked_at=balance.get("checked_at"))
            else:
                item["primary_used_pct"] = item["windows"][0]["used_pct"] if item["windows"] else None
            if selected.status != "unknown" or item["status"] != "unavailable":
                item["status"] = selected.status
            item["exhausted"] = item["status"] == "exhausted"
            item["rate_limited"] = (agent_id, route["id"] if route else None) in reports and not selected.open
            if not selected.open or not _valid_windows(item["windows"]):
                item["resets_at"] = selected.resets_at
            item["stale"] = item.get("stale", False) or age > quota["refresh_seconds"] * 2
        else:
            item["primary_used_pct"] = item["windows"][0]["used_pct"]
            item["status"] = _status(item["windows"], False, None, quota)
            item["resets_at"] = item["windows"][0]["resets_at"]
        items.append(item)
    mode = "seed" if _cfg.demo else "cached" if any(item["source_mode"] == "cached" for item in items) else "live"
    return {"items": items, "paused": bool(block), "pause_reason": block.reason if block else None,
            "thresholds": {key: quota[key] for key in ("warn_pct", "critical_pct", "auto_pause_threshold")},
            "refresh_seconds": quota["refresh_seconds"], "source_mode": mode,
            "updated_at": max((x["checked_at"] for x in items if x["checked_at"]), default=None),
            "last_error": next((x["error"] for x in items if x["error"]), None), "stale": any(x.get("stale") for x in items)}


def agent(agent_id):
    if agent_id not in AGENTS:
        raise storage.not_found("Agent not found")
    item = next(row for row in snapshot()["items"] if row["agent_id"] == agent_id)
    cutoff = storage.iso_utc(datetime.now(timezone.utc) - timedelta(hours=48))
    db = storage.hub_db()
    item["history"] = [dict(row) for row in db.execute(
        """SELECT captured_at,primary_used_pct,status FROM agent_quota_history
           WHERE agent_id=? AND captured_at>=? ORDER BY captured_at DESC,id DESC LIMIT 3000""", (agent_id, cutoff))]
    return item


def register_routes(router):
    from .app import validate

    router.add("GET", "/api/agents", lambda ctx: snapshot())
    router.add("GET", "/api/agents/{agent_id}", lambda ctx, agent_id: agent(agent_id))

    @router.add("POST", "/api/agents/refresh")
    def refresh(ctx):
        validate(ctx.body, {"agent_id": lambda value: value is None or isinstance(value, str) and value in AGENTS})
        return snapshot(force=True)
