from __future__ import annotations

import base64
import binascii
from calendar import monthrange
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
import selectors
import shutil
import signal
import sqlite3
import subprocess
from threading import Event, Lock, Thread
import time
from urllib.parse import urlencode, urlsplit
from urllib.error import HTTPError

from . import net, storage
from .config import AGENT_DEFAULTS, PROVIDER_DEFAULT_ENABLED, Config, redact, remember_secrets, settings

PROVIDER_CATALOG = {
    agent: {"agent_id": agent, "name": name, "short_mark": mark, "accent_hex": accent, "group": group,
            "default_enabled": PROVIDER_DEFAULT_ENABLED[agent], "auth_methods": methods,
            "cli_binary": AGENT_DEFAULTS[agent][1][0] if agent in AGENT_DEFAULTS else None, "docs_hint": hint}
    for agent, name, mark, accent, group, methods, hint in (
        ("claude_code", "Claude Code", "CC", "#D97757", "cli", ["oauth", "api_key", "relay"], "Sign in with Claude Code."),
        ("codex", "Codex", "CX", "#6C75EF", "cli", ["oauth", "api_key"], "Sign in with Codex CLI."),
        ("antigravity", "Antigravity", "AG", "#4894EB", "cli", ["orca", "cli"], "Sign in with Orca or agy."),
        ("deepseek_harness", "DeepSeek Harness", "DS", "#4D6BFE", "cli", ["api_key", "relay"], "Set DEEPSEEK_API_KEY or configure a relay."),
        ("gemini", "Gemini", "GM", "#4285F4", "cli", ["oauth-personal", "api-key", "vertex-ai"], "Choose an authentication method in Gemini CLI."),
        ("copilot", "GitHub Copilot", "CP", "#8957E5", "cloud", ["oauth", "token"], "Sign in with GitHub Copilot or set GH_TOKEN."),
        ("cursor", "Cursor", "CR", "#617285", "cloud", ["local"], "Install Cursor and sign in through the app."),
        ("openrouter", "OpenRouter", "OR", "#6C5CE7", "api", ["api_key"], "Set OPENROUTER_API_KEY or configure an OpenRouter channel."),
        ("kimi", "Kimi / Moonshot", "KM", "#31837D", "api", ["api_key"], "Set MOONSHOT_API_KEY or configure a Moonshot channel."),
    )
}
AGENTS = {agent: info["name"] for agent, info in PROVIDER_CATALOG.items()}
WINDOW_LABELS = {"session_5h": "Session (5h)", "weekly": "Weekly (7d)", "monthly": "Monthly", "daily": "Daily",
                 "weekly_opus": "Opus (7d)", "weekly_sonnet": "Sonnet (7d)", "pro_24h": "Pro (24h)",
                 "flash_24h": "Flash (24h)", "flash_lite_24h": "Flash Lite (24h)", "premium": "Premium",
                 "chat": "Chat", "completions": "Completions", "api_key": "API Key"}
GEMINI_TIERS = ("pro_24h", "flash_24h", "flash_lite_24h")
DEMO_PLANS = {"claude_code": "Pro", "codex": "Plus", "antigravity": "Standard", "deepseek_harness": "API",
              "gemini": "standard-tier", "copilot": "pro"}
LOG = logging.getLogger(__name__)
_cfg = Config()
_lock = Lock()
_snapshot = {}
_balances = {}
_reported = {}
_refresh = None
_refresh_target = None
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


def run_command(argv, timeout, *, env=None):
    with subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                          start_new_session=True, env=env) as process:
        deadline = time.monotonic() + timeout
        out = bytearray()
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ)
                while selector.select(max(0., deadline - time.monotonic())):
                    chunk = os.read(process.stdout.fileno(), 65536)
                    if not chunk:
                        break
                    out.extend(chunk)
                    if len(out) > 4_000_000:
                        raise OSError("Command output exceeds byte cap")
                    if time.monotonic() >= deadline:
                        raise TimeoutError("Command timed out")
                else:
                    raise TimeoutError("Command timed out")
            process.wait(timeout=max(0., deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            raise TimeoutError("Command timed out") from None
        finally:
            if process.returncode is None:
                stop_process(process)
        if process.returncode:
            raise OSError(f"Command exited with status {process.returncode}")
        return out.decode("utf-8", "replace")


def mask_email(text):
    return re.sub(r"([\w.!#$%&'*+/=?^`{}~-])[\w.!#$%&'*+/=?^`{}~-]*@([\w-]+(?:\.[\w-]+)*)",
                  r"\1***@\2", str(text or ""))


def _safe_text(value, limit=160):
    return mask_email(redact(value))[:limit] or None if isinstance(value, str) else None


def _masked_identity(value):
    if isinstance(value, str) and mask_email(value) != value:
        return _safe_text(value)
    return None


def _object(value):
    return value if isinstance(value, dict) else {}


def _rows(value):
    return value if isinstance(value, list) else []


def _read_json(path):
    try:
        with path.open("rb") as handle:
            return _object(json.loads(handle.read(262144)))
    except (OSError, ValueError, RecursionError):
        return {}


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


def _pace(window, now=None):
    used, minutes, reset = window["used_pct"], window["window_minutes"], window["resets_at"]
    pace = delta = status = None
    if reset and minutes and minutes > 0:
        now = now or datetime.now(timezone.utc)
        until_reset = (datetime.fromisoformat(reset.replace("Z", "+00:00")) - now).total_seconds()
        elapsed = min(100., max(0., 100. * (1. - until_reset / 60. / minutes)))
        pace = round(elapsed, 1)
        delta = round(used - pace, 1)
        if 0 < elapsed < 100 and used > elapsed:
            status = "projected_exhaust"
        elif delta >= 12:
            status = "ahead"
        elif delta <= -12:
            status = "behind"
        else:
            status = "on_track"
    return dict(window, label=WINDOW_LABELS.get(window["kind"], "Usage"), remaining_pct=round(max(0., 100. - used), 1),
                pace_pct=pace, pace_delta_pct=delta, pace_status=status)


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
    return _pace({"kind": kind, "used_pct": used,
                  "window_minutes": _number(raw.get("windowMinutes", raw.get("window_minutes"))),
                  "resets_at": reset, "reset_label": _safe_text(raw.get("resetDescription"), 80)})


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


def _model_quota(model_id, tier, raw):
    if not (model := _safe_text(model_id, 90)):
        return None
    fraction = _number(raw.get("remainingFraction", raw.get("remaining_fraction")))
    remaining = 100 * fraction if fraction is not None else _number(raw.get("remaining_pct"))
    if remaining is None and (used := _number(raw.get("used_pct", raw.get("usedPercent")))) is not None:
        remaining = 100 - used
    reset = _timestamp(raw.get("resetTime", raw.get("resets_at", raw.get("resetsAt"))))
    if remaining is not None and 0 <= remaining <= 100:
        used = (1 - fraction) * 100 if fraction is not None else 100 - remaining
        return {"model_id": model, "tier": _safe_text(tier, 80) or "model", "used_pct": round(used, 1),
                "remaining_pct": round(remaining, 1), "resets_at": reset}
    return None


def _orca_models(rate):
    models = []
    for field in ("modelQuotas", "model_quotas", "modelRateLimits", "models", "groups", "groupRateLimits"):
        raw = rate.get(field)
        entries = raw.items() if isinstance(raw, dict) else ((None, row) for row in _rows(raw))
        for key, row in entries:
            row = _object(row)
            model = row.get("model_id") or row.get("modelId") or row.get("displayName") or row.get("name") or key
            quota = _object(row.get("quotaInfo") or row.get("remaining")) or row
            tier = row.get("tier") or row.get("group") or row.get("window")
            if entry := _model_quota(model, tier, quota):
                models.append(entry)
            for raw_bucket in _rows(row.get("buckets")):
                bucket = _object(raw_bucket)
                quota = {**bucket, **_object(bucket.get("remaining"))}
                if entry := _model_quota(bucket.get("displayName") or bucket.get("bucketId") or model, tier or model, quota):
                    models.append(entry)
    return models[:64]


class AntigravityAdapter:
    @staticmethod
    def select(rates, identity, current, listed, known_id):
        quotas = rates.get("antigravityAccounts") or []
        if isinstance(quotas, dict):
            quotas = [dict(row, accountId=row.get("accountId") or ident) for ident, row in quotas.items()
                      if isinstance(row, dict)]
        ids = {current["accountId"]} if current.get("accountId") else set()
        if not current.get("email") or str(current["email"]).casefold() == str(listed.get("email", "")).casefold():
            ids.update(ident for ident in (listed.get("id") or known_id,) if ident)
        selected = next((row for row in _rows(quotas) if isinstance(row, dict)
                         and (identity and str(row.get("email", "")).casefold() == str(identity).casefold()
                              or row.get("accountId", row.get("id")) in ids)), {})
        if not selected and not identity and not ids and len(quotas) == 1:
            selected = _object(quotas[0])
        rate = _object(selected.get("rateLimits") or selected.get("quota")) or selected
        return rate, _orca_models(rate) or (_orca_models(selected) if rate is not selected else [])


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
            models = []
            if key == "antigravity":
                rate, models = AntigravityAdapter.select(rates, identity, current, listed, known_id)
            windows = [item for raw, kind in (("session", "session_5h"), ("weekly", "weekly"), ("monthly", "monthly"),
                                               ("daily", "daily")) if (item := _window(kind, rate.get(raw)))]
            if not windows:
                for raw in rate.get("windows", []):
                    if isinstance(raw, dict) and (window := _window(_safe_text(raw.get("kind"), 40) or "session_5h", raw)):
                        windows.append(window)
            plan = _safe_text(rate.get("planType"))
            label = " · ".join(filter(None, (_safe_text(identity), plan)))[:160]
            route = "account" if (windows or known_id or default.get("hasAuth") or
                                  accounts.get("agyInstalled") and not accounts.get("chatAgySignedOut")) else "none"
            if str(default.get("authKind", "")).lower() in ("api_key", "apikey") and not windows:
                route = "api"
            found[agent] = {"windows": windows, "account_label": label or None, "auth_route": route,
                            "account_key": _account_id(identity or known_id or default.get("providerAccountId")),
                            "reported_status": _safe_text(rate.get("status"), 40), "error": _safe_text(rate.get("error"), 240),
                            "version": _safe_text(accounts.get("chatAgyVersion")), "detected": bool(accounts.get("agyInstalled")),
                            "plan_type": plan, "model_quotas": models,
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
            doc = _read_json(filename)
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
    def locations(home):
        return {
            "claude_code": [Path(os.environ.get("CLAUDE_CONFIG_DIR", home / ".claude"))],
            "codex": [Path(os.environ.get("CODEX_HOME", home / ".codex"))],
            "antigravity": list((home / ".gemini").glob("antigravity*")),
            "deepseek_harness": [home / ".dsh", *home.glob(".deepseek*")],
            "gemini": [home / ".gemini"],
            "copilot": [Path(os.environ.get("XDG_CONFIG_HOME", home / ".config")) / "github-copilot"],
            "cursor": [Path("/Applications/Cursor.app"), home / ".cursor",
                       home / "Library/Application Support/Cursor"],
        }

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

    def fetch(self, agent_id, processes=(), *, inspect_processes=True):
        home = Path.home()
        executable, _ = detect_cli(agent_id)
        homes = self.locations(home).get(agent_id, [])
        windows, checked_at, route, version = [], None, self.auth_route(agent_id, home), None
        if executable and inspect_processes:
            try:
                version = _safe_text(run_command([executable, "--version"], 5).splitlines()[0])
            except (OSError, IndexError):
                pass
        active = bool(executable and Path(executable).name in processes)
        if agent_id == "codex":
            auth = _read_json(homes[0] / "auth.json")
            mode = auth.get("auth_mode")
            route = "api" if mode in ("apikey", "api_key") else "account" if (
                mode in ("chatgpt", "account") or _object(auth.get("tokens")).get("access_token")
                or auth.get("access_token")) else "none"
            if inspect_processes:
                windows, checked_at = self.codex_limits(homes[0])
            if windows and route == "none":
                route = "account"
            active = active or bool(checked_at and _age(checked_at) < 180)
        config_present = any(p.is_dir() for p in homes)
        detected = bool(executable or (agent_id in ("gemini", "copilot", "cursor") and config_present))
        return {"detected": detected, "install": {"cli_path": mask_email(redact(executable)) if executable else None, "version": version,
                "config_dir_present": config_present}, "auth_route": route, "active": active,
                "windows": windows, "checked_at": checked_at, "last_activity_at": checked_at}


OFFICIAL_BASES = {"anthropic": "https://api.anthropic.com", "openai": "https://api.openai.com",
                  "deepseek": "https://api.deepseek.com", "gemini": "https://generativelanguage.googleapis.com"}


def _credential(value):
    return value if isinstance(value, str) and 0 < len(value) <= 16384 and all(33 <= ord(c) <= 126 for c in value) else None


def _probe_json(url, token=None, *, payload=None, form=None, headers=None, timeout=4):
    if net.is_offline():
        return {}
    headers = dict(headers or {})
    if token:
        headers["Authorization"] = "Bearer " + token
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = storage.dumps(payload).encode()
    if form is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        data = urlencode(form).encode()
    try:
        return _object(net.fetch_json(url, method="GET" if data is None else "POST", headers=headers,
                                      data=data, timeout=timeout, retries=0, max_bytes=262144, pinned_origin=url))
    except HTTPError as exc:
        signal = (exc.headers.get("WWW-Authenticate", "") if exc.headers else "").lower()
        return {"error": "unsupported_client"} if "unsupported_client" in signal or "ineligibletiererror" in signal else {}
    except (OSError, ValueError, RecursionError):
        return {}


def _oauth_result(token, *, account=None, **fields):
    return dict(auth_route="account", detected=True, checked_at=storage.now_iso(),
                account_key=_account_id(account or token), source="oauth", **fields)


class ClaudeAdapter:
    @staticmethod
    def parse(document):
        windows = []
        for key, kind, minutes in (("five_hour", "session_5h", 300), ("seven_day", "weekly", 10080),
                                   ("seven_day_opus", "weekly_opus", 10080), ("seven_day_sonnet", "weekly_sonnet", 10080)):
            row = _object(document.get(key))
            if window := _window(kind, {"used_percent": row.get("utilization"), "resets_at": row.get("resets_at"),
                                         "window_minutes": minutes}):
                windows.append(window)
        return windows

    def fetch(self, home, *, online=True):
        if LocalFilesAdapter.auth_route("claude_code", home) in ("api", "relay"):
            return {}
        folder = LocalFilesAdapter.locations(home)["claude_code"][0]
        credentials = _read_json(folder / ".credentials.json")
        oauth = _object(credentials.get("claudeAiOauth")) or credentials
        token = _credential(oauth.get("accessToken") or oauth.get("access_token"))
        remember_secrets(token, oauth.get("refreshToken") or oauth.get("refresh_token"))
        if not token:
            return {}
        document = _probe_json("https://api.anthropic.com/api/oauth/usage", token,
                               headers={"anthropic-beta": "oauth-2025-04-20"}) if online else {}
        return _oauth_result(token, windows=self.parse(document), plan_type=_safe_text(oauth.get("subscriptionType")))


def _credits(balance=None, currency=None, granted=None, topped_up=None, unlimited=None, **fields):
    return {"balance": _number(balance), "currency": currency, "granted": _number(granted),
            "topped_up": _number(topped_up), "unlimited": unlimited if isinstance(unlimited, bool) else None, **fields}


class CodexAdapter:
    @staticmethod
    def parse(document):
        windows = []
        rate = _object(document.get("rate_limit"))
        for key, fallback in (("primary_window", "session_5h"), ("secondary_window", "weekly")):
            row = _object(rate.get(key))
            seconds = _number(row.get("limit_window_seconds"))
            minutes = seconds / 60 if seconds and seconds > 0 else _number(row.get("window_minutes"))
            kind = "monthly" if minutes and minutes >= 28 * 1440 else fallback
            if window := _window(kind, dict(row, resets_at=row.get("reset_at", row.get("resets_at")),
                                             resets_in_seconds=row.get("reset_after_seconds"),
                                             window_minutes=minutes), storage.now_iso()):
                windows.append(window)
        credit = _object(document.get("credits"))
        available = credit.get("has_credits")
        credits = _credits(credit.get("balance"), "USD", unlimited=credit.get("unlimited"),
                           has_credits=available if isinstance(available, bool) else None) if credit else None
        return {"windows": windows, "credits": credits, "plan_type": _safe_text(document.get("plan_type"))}

    def fetch(self, home, *, online=True):
        folder = LocalFilesAdapter.locations(home)["codex"][0]
        auth = _read_json(folder / "auth.json")
        tokens = _object(auth.get("tokens"))
        token = _credential(tokens.get("access_token") or auth.get("access_token"))
        remember_secrets(token, tokens.get("refresh_token"), tokens.get("id_token"), auth.get("refresh_token"),
                         auth.get("id_token"), auth.get("OPENAI_API_KEY"))
        if not token or auth.get("auth_mode") in ("api_key", "apikey"):
            return {}
        account = _credential(tokens.get("account_id") or auth.get("account_id"))
        headers = {"ChatGPT-Account-Id": account} if account else {}
        document = _probe_json("https://chatgpt.com/backend-api/wham/usage", token, headers=headers) if online else {}
        return _oauth_result(token, account=account, **self.parse(document))


class GeminiAdapter:
    CODE_ASSIST = "https://cloudcode-pa.googleapis.com/v1internal:"
    TOKEN_URL = "https://oauth2.googleapis.com/token"
    METADATA = {"ideType": "IDE_UNSPECIFIED", "platform": "PLATFORM_UNSPECIFIED", "pluginType": "GEMINI"}
    DEPRECATED = "Gemini CLI quota is unavailable for this consumer account."

    def __init__(self):
        self._renewed = None

    @staticmethod
    def _claims(token):
        if not isinstance(token, str):
            return {}
        try:
            payload = token.split(".")[1]
            return _object(json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))))
        except (IndexError, ValueError, binascii.Error, RecursionError):
            return {}

    @staticmethod
    def _client_credentials(executable):
        client_id = _credential(os.environ.get("GEMINI_OAUTH_CLIENT_ID"))
        secret = _credential(os.environ.get("GEMINI_OAUTH_CLIENT_SECRET"))
        if client_id and secret:
            return client_id, secret
        if executable:
            real = Path(executable).resolve()
            oauth = "dist/src/code_assist/oauth2.js"
            for root in real.parents:
                paths = (root / "gemini-cli-core", root / "node_modules/@google/gemini-cli-core",
                         root / "lib/node_modules/@google/gemini-cli-core",
                         root / "lib/node_modules/@google/gemini-cli/node_modules/@google/gemini-cli-core",
                         root / "libexec/lib/node_modules/@google/gemini-cli/node_modules/@google/gemini-cli-core",
                         root / "share/gemini-cli/node_modules/@google/gemini-cli-core")
                for path in paths:
                    try:
                        with (path / oauth).open(encoding="utf-8") as stream:
                            content = stream.read(262144)
                    except (OSError, UnicodeError):
                        continue
                    pairs = dict(re.findall(r"""\b(OAUTH_CLIENT_(?:ID|SECRET))\s*=\s*['"]([^'"\s]+)['"]""", content))
                    if pairs.keys() >= {"OAUTH_CLIENT_ID", "OAUTH_CLIENT_SECRET"}:
                        return _credential(pairs["OAUTH_CLIENT_ID"]), _credential(pairs["OAUTH_CLIENT_SECRET"])
        return None, None

    @staticmethod
    def _unsupported(document):
        candidates = [document.get("error"), document.get("error_description"), *_rows(document.get("ineligibleTiers"))]
        for entry in candidates:
            fields = (tuple(entry.get(key) for key in ("reasonCode", "reasonMessage", "status", "message"))
                      if isinstance(entry, dict) else (entry,))
            for value in fields:
                if not isinstance(value, str):
                    continue
                value = value.lower()
                if (re.search(r"unsupported[ _-]*client|ineligible[ _-]*tier[ _-]*error", value)
                        or "no longer supported" in value and "gemini code assist" in value
                        or all(word in value for word in ("migrate", "antigravity", "gemini"))):
                    return True
        return False

    @staticmethod
    def parse(document):
        models = {}
        for bucket in _rows(document.get("buckets")):
            bucket = _object(bucket)
            model_id = bucket.get("modelId")
            if not isinstance(model_id, str):
                continue
            name = model_id.lower()
            tier = ("flash_lite_24h" if "flash-lite" in name else "flash_24h" if "flash" in name
                    else "pro_24h" if "pro" in name else "model")
            fraction = _number(bucket.get("remainingFraction"))
            if fraction is None or not 0 <= fraction <= 1:
                continue
            model = _model_quota(model_id, tier, bucket)
            if model and (model_id not in models or fraction < models[model_id][0]):
                models[model_id] = fraction, model
        windows = []
        for tier in GEMINI_TIERS:
            worst = min((entry for entry in models.values() if entry[1]["tier"] == tier),
                        key=lambda entry: entry[0], default=None)
            if worst:
                _, bucket = worst
                windows.append(_window(tier, {"used_percent": bucket["used_pct"], "resets_at": bucket["resets_at"],
                                              "window_minutes": 1440}))
        return {"windows": windows, "model_quotas": [model for _, model in models.values()]}

    def _renew_access(self, refresh):
        identity = _account_id(refresh)
        if self._renewed:
            previous, token, until = self._renewed
            if identity == previous and time.monotonic() < until:
                return token, False
            self._renewed = None
        client, secret = self._client_credentials(None)
        if not (client and secret):
            client, secret = self._client_credentials(detect_cli("gemini")[0])
        if not (client and secret):
            return None, False
        remember_secrets(client, secret)
        response = _probe_json(self.TOKEN_URL, form={"client_id": client, "client_secret": secret,
                                                     "refresh_token": refresh, "grant_type": "refresh_token"}, timeout=2)
        token = _credential(response.get("access_token"))
        remember_secrets(token, response.get("refresh_token"), response.get("id_token"))
        lifetime = _number(response.get("expires_in"))
        if token and lifetime and lifetime > 30:
            self._renewed = identity, token, time.monotonic() + min(86400, lifetime - 30)
        return token, self._unsupported(response)

    def fetch(self, home, *, online=True):
        folder = home / ".gemini"
        selected = _object(_object(_read_json(folder / "settings.json").get("security")).get("auth")).get("selectedType")
        if selected in ("api-key", "gemini-api-key", "vertex-ai") or (not selected and os.environ.get("GEMINI_API_KEY")):
            return {"auth_route": "api", "detected": True, "auth_method": "vertex-ai" if selected == "vertex-ai" else "api-key"}
        credentials = _read_json(folder / "oauth_creds.json")
        accounts = _read_json(folder / "google_accounts.json")
        token = _credential(credentials.get("access_token"))
        refresh = _credential(credentials.get("refresh_token"))
        id_token = credentials.get("id_token")
        remember_secrets(token, refresh, id_token)
        claims = self._claims(id_token)
        identity = claims.get("email") or accounts.get("active")
        domain = _safe_text(claims.get("hd"))
        if not (token or refresh or selected == "oauth-personal" or identity):
            return {}
        result = _oauth_result(token, account=identity or refresh, account_label=_masked_identity(identity),
                               hosted_domain=domain, auth_method="oauth-personal")
        if not online or net.is_offline():
            return result
        expiry = _timestamp(credentials.get("expiry_date"))
        if not token or expiry and expiry <= storage.now_iso():
            token, deprecated = self._renew_access(refresh) if refresh else (None, False)
            if deprecated:
                return dict(result, error=self.DEPRECATED)
        else:
            self._renewed = None
        if not token:
            return dict(result, error="Gemini CLI sign-in needs to be refreshed.")
        assist = _probe_json(self.CODE_ASSIST + "loadCodeAssist", token, payload={"metadata": self.METADATA}, timeout=2)
        paid = _safe_text(_object(assist.get("paidTier")).get("name"))
        tier = _safe_text(_object(assist.get("currentTier")).get("id"))
        result["plan_type"] = paid or tier
        managed = paid or domain or tier in ("standard-tier", "legacy-tier")
        if self._unsupported(assist) and not managed:
            return dict(result, error=self.DEPRECATED)
        project = assist.get("cloudaicompanionProject")
        if isinstance(project, dict):
            project = project.get("id") or project.get("projectId")
        if not isinstance(project, str) or not project.strip():
            document = _probe_json("https://cloudresourcemanager.googleapis.com/v1/projects", token, timeout=2)
            for row in map(_object, _rows(document.get("projects"))):
                candidate = row.get("projectId")
                labels = _object(row.get("labels"))
                if isinstance(candidate, str) and (candidate.startswith("gen-lang-client")
                                                  or "generative-language" in labels
                                                  or "generative-language" in labels.values()):
                    project = candidate
                    break
        quota = _probe_json(self.CODE_ASSIST + "retrieveUserQuota", token,
                            payload={"project": project.strip()} if isinstance(project, str) and project.strip() else {},
                            timeout=2)
        if self._unsupported(quota) and not managed:
            return dict(result, error=self.DEPRECATED)
        parsed = self.parse(quota)
        return dict(result, **parsed, error=None if parsed["windows"] else "Gemini CLI quota is currently unavailable.")


class CopilotAdapter:
    @staticmethod
    def _app_token(folder):
        for host, entry in _read_json(folder / "apps.json").items():
            if host.split(":", 1)[0].lower() != "github.com":
                continue
            data = _object(entry)
            if token := _credential(data.get("oauth_token") or data.get("access_token")):
                return token
        return None

    @staticmethod
    def parse(document):
        snapshots = _object(document.get("quota_snapshots"))
        reset = _timestamp(document.get("quota_reset_date_utc") or document.get("quota_reset_date"))
        minutes = None
        if reset:
            end = datetime.fromisoformat(reset.replace("Z", "+00:00"))
            month, year = (end.month - 1, end.year) if end.month > 1 else (12, end.year - 1)
            if year >= 1:
                start = end.replace(year=year, month=month, day=min(end.day, monthrange(year, month)[1]))
                minutes = (end - start).total_seconds() / 60
        windows = []
        for key, kind in (("premium_interactions", "premium"), ("chat", "chat"), ("completions", "completions")):
            row = _object(snapshots.get(key))
            total, left = _number(row.get("entitlement")), _number(row.get("remaining"))
            remaining = _number(row.get("percent_remaining"))
            if row.get("unlimited") is True:
                continue
            if remaining is None and total and total > 0 and left is not None:
                remaining = 100 * left / total
            if remaining is not None and 0 <= remaining <= 100:
                window = _window(kind, {"used_percent": round(100 - remaining, 1), "resets_at": reset,
                                        "window_minutes": minutes})
                windows.append(dict(window, entitlement=total, remaining=left))
        return {"windows": windows, "plan_type": _safe_text(document.get("copilot_plan"))}

    def fetch(self, home, *, online=True):
        folder = LocalFilesAdapter.locations(home)["copilot"][0]
        token = (_credential(os.environ.get("GH_TOKEN")) or _credential(os.environ.get("GITHUB_TOKEN"))
                 or self._app_token(folder))
        remember_secrets(token)
        if not token:
            return {}
        document = _probe_json("https://api.github.com/copilot_internal/user", token,
                               headers={"Accept": "application/json"}) if online else {}
        return _oauth_result(token, **self.parse(document))


class CursorAdapter:
    def fetch(self, home, *, online=True):
        detected = any(path.is_dir() for path in LocalFilesAdapter.locations(home)["cursor"])
        auth = (home / ".cursor/auth.json").is_file()
        for folder in (home / "Library/Application Support/Cursor", home / ".config/Cursor"):
            detected |= folder.is_dir()
            db = folder / "User/globalStorage/state.vscdb"
            if auth or not db.is_file():
                continue
            try:
                connection = sqlite3.connect(db.as_uri() + "?mode=ro&immutable=1", uri=True)
                try:
                    auth = connection.execute("SELECT 1 FROM ItemTable WHERE key IN (?, ?) LIMIT 1",
                                              ("cursorAuth/accessToken", "cursorAuth/refreshToken")).fetchone() is not None
                finally:
                    connection.close()
            except sqlite3.Error:
                pass
        return {"detected": detected, "auth_route": "account" if auth else "none"}


class OpenRouterAdapter:
    BASE = "https://openrouter.ai"
    KEY = "OPENROUTER_API_KEY"

    @staticmethod
    def parse(document):
        row = _object(document.get("data"))
        used, limit, left = (_number(row.get(key)) for key in ("usage", "limit", "limit_remaining"))
        if left is None and used is not None and limit is not None:
            left = _number(limit - used)
        free = row.get("is_free_tier")
        credits = _credits(left, "USD", limit, usage=used, limit=limit, limit_remaining=left,
                           is_free_tier=free if isinstance(free, bool) else None)
        percent = min(100., max(0., 100 * (1 - left / limit))) if limit and limit > 0 and left is not None else None
        return dict(credits=credits, used_pct=round(percent, 1) if percent is not None else None,
                    exhausted=left is not None and left <= 0, plan_type="free" if free is True else "paid" if free is False else None)

    def fetch(self, key):
        document = _probe_json(self.BASE + "/api/v1/auth/key", key)
        return self.parse(document) if _object(document.get("data")) else {}


class KimiAdapter:
    BASE = "https://api.moonshot.cn"
    KEY = "MOONSHOT_API_KEY"

    @staticmethod
    def parse(document):
        row = _object(document.get("data"))
        amount, voucher, cash = (_number(row.get(key)) for key in ("available_balance", "voucher_balance", "cash_balance"))
        credits = _credits(amount, "CNY", voucher, cash, available_balance=amount, voucher_balance=voucher, cash_balance=cash)
        return dict(credits=credits, used_pct=None, exhausted=amount is not None and amount <= 0)

    def fetch(self, key):
        document = _probe_json(self.BASE + "/v1/users/me/balance", key)
        return self.parse(document) if _object(document.get("data")) else {}


ACCOUNT_ADAPTERS = {"claude_code": ClaudeAdapter, "codex": CodexAdapter, "gemini": GeminiAdapter,
                    "copilot": CopilotAdapter, "cursor": CursorAdapter}
WALLET_ADAPTERS = {"openrouter": OpenRouterAdapter, "kimi": KimiAdapter}
_gemini = GeminiAdapter()


def _wallet(channel):
    adapter = WALLET_ADAPTERS.get(channel.get("agent_id"))
    if (adapter and channel["kind"] == "relay" and channel["api_key"] and channel["base_url"]
            and channel["balance_style"] == "none"):
        if net.origin(channel["base_url"]) == net.origin(adapter.BASE):
            return adapter()
    return None


def _wallet_balance(result):
    credits = result["credits"]
    balance = {**credits, "amount": credits["balance"]} if credits["balance"] is not None else None
    return dict(result, balance=balance, checked_at=storage.now_iso())


class CodexBarCLIAdapter:
    # Explicit sources keep automatic browser-cookie discovery out of this bridge.
    SOURCES = {"claude_code": ("claude", "oauth"), "codex": ("codex", "oauth"),
               "gemini": ("gemini", "api"), "copilot": ("copilot", "api"),
               "deepseek_harness": ("deepseek", "api"), "openrouter": ("openrouter", "api"),
               "kimi": ("moonshot", "api")}

    @staticmethod
    def parse(document):
        aliases = {provider: agent for agent, (provider, _) in CodexBarCLIAdapter.SOURCES.items()}
        tiers = {"gemini": GEMINI_TIERS, "copilot": ("premium", "chat", "completions")}
        result = {}
        rows = document if isinstance(document, list) else _object(document).get("items", [document])
        for raw in _rows(rows):
            row = _object(raw)
            provider = row.get("provider")
            if not isinstance(provider, str):
                continue
            agent = aliases.get(provider, provider)
            if agent not in AGENTS or agent in result:
                continue
            usage = _object(row.get("usage"))
            windows = []
            for slot, kind in zip(("primary", "secondary", "tertiary"),
                                  tiers.get(agent, ("session_5h", "weekly", "weekly_opus"))):
                if window := _window(kind, usage.get(slot)):
                    windows.append(window)
            identity = _object(usage.get("identity"))
            plan = _safe_text(identity.get("loginMethod") or usage.get("loginMethod"))
            raw_credits = _object(row.get("credits"))
            balance = _number(raw_credits.get("remaining"))
            credits = _credits(balance, "USD") if balance is not None else None
            if windows or credits:
                result[agent] = {"windows": windows, "credits": credits, "plan_type": plan, "detected": True,
                                 "account_label": _masked_identity(identity.get("accountEmail") or usage.get("accountEmail")),
                                 "checked_at": _timestamp(usage.get("updatedAt")) or storage.now_iso(),
                                 "source": "codexbar_cli"}
        return result

    def fetch(self, agent, executable):
        if not executable or net.is_offline() or agent not in self.SOURCES:
            return {}
        provider, source = self.SOURCES[agent]
        env = {key: os.environ[key] for key in ("PATH", "HOME", "USER", "LANG", "TMPDIR", "XDG_CONFIG_HOME",
                                                "CODEX_HOME", "CLAUDE_CONFIG_DIR") if key in os.environ}
        try:
            document = json.loads(run_command([executable, "usage", "--json", "--provider", provider, "--source", source],
                                              8, env=env))
            return self.parse(document).get(agent, {})
        except (OSError, ValueError, RecursionError):
            return {}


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


class DeepSeekAdapter:
    @staticmethod
    def parse(document):
        record = _object(next(iter(_rows(document.get("balance_infos"))), None))
        amount = _number(record.get("total_balance"))
        balance = None
        if amount is not None:
            balance = {"amount": amount, "currency": _safe_text(record.get("currency"), 8) or "USD",
                       "granted": _number(record.get("granted_balance")), "topped_up": _number(record.get("topped_up_balance"))}
        return balance, document.get("is_available") is False


class OfficialBalanceAdapter:
    def fetch(self, channel):
        if adapter := _wallet(channel):
            result = adapter.fetch(channel["api_key"])
            return _wallet_balance(result) if result else None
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
            balance, exhausted = DeepSeekAdapter.parse(_object(get(base + "/user/balance", base)))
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
    provider = PROVIDER_CATALOG[agent_id]
    return {"agent_id": agent_id, "name": AGENTS[agent_id], "detected": False,
            "short_mark": provider["short_mark"], "accent_hex": provider["accent_hex"], "provider_group": provider["group"],
            "enabled": provider["default_enabled"], "plan_type": None, "model_quotas": [], "credits": None,
            "pace_status": None,
            "install": {"cli_path": None, "version": None, "config_dir_present": False},
            "auth_route": "none", "account_label": None, "status": "unknown", "exhausted": False,
            "rate_limited": False, "active": False, "primary_used_pct": None, "windows": [], "balance": None,
            "burn_rate_pct_per_hour": None, "resets_at": None, "last_activity_at": None, "channels": [],
            "source": "local_files", "source_mode": "cached", "checked_at": None, "error": None}


class SeedAdapter:
    def fetch(self):
        now = datetime.now(timezone.utc)
        reset = storage.iso_utc(now + timedelta(hours=2))
        items = {agent: dict(_blank(agent), detected=True, auth_route="account", source="seed", source_mode="seed",
                             plan_type=plan, checked_at=storage.iso_utc(now)) for agent, plan in DEMO_PLANS.items()}
        for agent, used in zip(DEMO_PLANS, (42, 81, 28, 16)):
            items[agent]["windows"] = [_window("session_5h", {"window_minutes": 300, "used_percent": used, "resets_at": reset})]
        buckets = [{"modelId": model, "remainingFraction": remaining,
                    "resetTime": storage.iso_utc(now + timedelta(hours=hours))}
                   for model, remaining, hours in (("gemini-3.1-pro-preview", .62, 10), ("gemini-3.8-flash", .83, 15),
                                                  ("gemini-3.5-flash-lite", .94, 16))]
        items["gemini"].update(GeminiAdapter.parse({"buckets": buckets}))
        items["copilot"]["windows"] = [_window("premium", {"used_percent": 64, "window_minutes": 30 * 1440,
                                                           "resets_at": storage.iso_utc(now + timedelta(days=12))})]
        return items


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
    stable_windows = [{key: window[key] for key in ("kind", "used_pct", "window_minutes", "resets_at", "reset_label")}
                      for window in windows]
    encoded_windows = storage.dumps(stable_windows)
    encoded_balance = storage.dumps(balance) if balance is not None else None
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


def _account_probe(agent, online=True):
    if agent == "gemini":
        return _gemini.fetch(Path.home(), online=online)
    if adapter := ACCOUNT_ADAPTERS.get(agent):
        return adapter().fetch(Path.home(), online=online)
    if agent in WALLET_ADAPTERS:
        adapter = WALLET_ADAPTERS[agent]()
        if key := _credential(os.environ.get(adapter.KEY)):
            wallet = adapter.fetch(key) if online else {}
            return dict(_wallet_balance(wallet) if wallet else {}, auth_route="api", detected=True, source="official_api")
    return {}


def _merge_provider(agent, local, orca, account, bridge, previous, *, orca_ready, thresholds):
    item = dict(_blank(agent), **(local or {}))
    if not local and not (orca or account or bridge) and previous:
        return dict(previous, source_mode="cached", stale=True), ""
    orca_windows = _valid_windows(orca.get("windows", []))
    account_windows = _valid_windows(account.get("windows", []))
    local_windows = _valid_windows(item["windows"])
    local_configured = item["auth_route"] in ("api", "relay") or account.get("auth_method") in ("api-key", "vertex-ai")
    if local_configured:
        quota, source, windows = {}, "local_files", []
    elif orca_windows:
        quota, source, windows = orca, "orca", orca_windows
        if orca.get("account_key") and orca["account_key"] == account.get("account_key"):
            quota = {**account, **orca, "plan_type": orca.get("plan_type") or account.get("plan_type")}
    elif account_windows or account.get("credits") or account.get("auth_route") == "api":
        quota, source, windows = account, account["source"], account_windows
    elif local_windows:
        quota, source, windows = account if not orca.get("account_label") else orca, "local_files", local_windows
    elif bridge and account.get("error") != GeminiAdapter.DEPRECATED:
        quota, source, windows = bridge, "codexbar_cli", _valid_windows(bridge["windows"])
    elif orca.get("auth_route") == "account" or orca.get("model_quotas"):
        quota, source, windows = orca, "orca", []
    else:
        quota, source, windows = account, account.get("source", "local_files"), []

    item["detected"] |= bool(orca.get("detected") or account.get("detected") or quota.get("detected"))
    item["install"]["version"] = item["install"]["version"] or orca.get("version")
    item.update(windows=windows, source=source, source_mode="live", stale=False)
    for key in ("account_label", "plan_type", "model_quotas", "credits", "balance", "error", "auth_method", "hosted_domain"):
        if key in quota:
            item[key] = quota[key]
    if local_configured and "auth_method" in account:
        item.update(auth_method=account["auth_method"], auth_route="api")
    elif not local_configured and quota.get("auth_route") not in (None, "none"):
        item["auth_route"] = quota["auth_route"]
    if (not local_configured and not windows and not quota.get("error") and not account.get("account_key")
            and previous.get("windows") and (not orca_ready and previous.get("source") == "orca" or local is None)):
        item.update(windows=_valid_windows(previous["windows"]), source=previous["source"], source_mode="cached",
                    stale=True, checked_at=previous.get("checked_at"), account_label=previous.get("account_label"))
    item["checked_at"] = item["checked_at"] or quota.get("checked_at") or storage.now_iso()
    item["primary_used_pct"] = item["windows"][0]["used_pct"] if item["windows"] else quota.get("used_pct")
    blocked = [w for w in item["windows"] if w["used_pct"] >= thresholds["auto_pause_threshold"]]
    item["resets_at"] = _reset(blocked) if blocked else item["windows"][0]["resets_at"] if item["windows"] else None
    item["status"] = _status(item["windows"], quota.get("exhausted"), item["primary_used_pct"], thresholds)
    if not item["detected"] and item["auth_route"] == "none" and not item["windows"]:
        item["status"] = "unavailable"
    elif item["status"] == "unknown" and item["balance"] and item["balance"]["amount"] > 0:
        item["status"] = "ok"
    item["exhausted"] = item["status"] == "exhausted"
    return item, quota.get("account_key", "")


def _refresh_worker(done, target):
    global _snapshot, _balances, _last, _refresh, _refresh_target
    storage.bind_data_dir(_cfg.data_dir)
    net.configure(_cfg)
    try:
        db = storage.hub_db()
        prefs = settings()
        thresholds = prefs.get("quota")
        selected = (target,) if target else tuple(AGENTS)
        enabled = {agent for agent in selected if prefs.get(f"agents.{agent}.enabled")}
        channels = [dict(r) for r in db.execute("SELECT * FROM channels WHERE enabled=1 ORDER BY is_default DESC,id")]
        online = not (net.is_offline() or _cfg.demo)
        channel_keys = {ch["id"]: "channel:" + ch["id"] + ":" + _balance_identity(ch) for ch in channels}
        tasks = {}

        def submit(key, fn, *args):
            previous = _probes.get(key)
            tasks[key] = previous if previous is not None and not previous.done() else _pool.submit(_run_probe, fn, *args)

        if online and enabled.intersection(("claude_code", "codex", "antigravity")):
            submit("orca", OrcaAdapter().fetch)
        if enabled:
            submit("ps", _process_names)
        for agent in selected:
            if agent in enabled and (agent in ACCOUNT_ADAPTERS or agent in WALLET_ADAPTERS):
                submit("account:" + agent, _account_probe, agent, online)
        for agent in selected:
            if agent in enabled:
                submit("local:" + agent, _local_probe, agent, tasks["ps"])
        if online:
            for ch in [row for row in channels if (row["agent_id"] in enabled or target is None and row["agent_id"] not in AGENTS)
                       and (_balance_style(row) != "none" or _wallet(row))][:16]:
                submit(channel_keys[ch["id"]], OfficialBalanceAdapter().fetch, ch)
            if executable := shutil.which("codexbar"):
                for agent in selected:
                    if agent in enabled and agent in CodexBarCLIAdapter.SOURCES:
                        submit("bridge:" + agent, CodexBarCLIAdapter().fetch, agent, executable)
        for key in tuple(_probes):
            if _probes[key].done():
                del _probes[key]
        _probes.update(tasks)
        wait(tasks.values(), timeout=9.5)
        results = {}
        for key, future in tasks.items():
            if future.done() and not future.cancelled():
                try:
                    results[key] = future.result()
                except Exception:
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
                stale = not results.get(key) if key in tasks else balance.get("stale", False)
                balances[ident] = dict(balance, stale=stale, identity=key)
        updated = dict(prior)
        for agent in enabled:
            item, identity = _merge_provider(agent, results.get("local:" + agent), orca.get(agent, {}),
                                             results.get("account:" + agent, {}), results.get("bridge:" + agent, {}),
                                             prior.get(agent, {}), orca_ready="orca" in results, thresholds=thresholds)
            if item["windows"] and not item.get("stale"):
                item["burn_rate_pct_per_hour"] = _history(db, item, identity=identity)
            updated[agent] = item
        for ch in channels:
            balance = balances.get(ch["id"])
            if balance and channel_keys[ch["id"]] in results and not balance["stale"]:
                source = "official_api" if ch["kind"] == "official_api" else "relay"
                status = _status([], balance["exhausted"], balance["used_pct"], thresholds)
                _history(db, dict(agent_id=ch["agent_id"], primary_used_pct=balance["used_pct"], windows=[],
                                  balance=balance["balance"], status=status, source=source), ch["id"])
        with _lock:
            _snapshot, _balances = updated, balances
            if target is None:
                _last = time.monotonic()
    except Exception:
        LOG.warning("Agent refresh failed")
    finally:
        storage.close_connections()
        with _lock:
            _refresh = _refresh_target = None
            done.set()


def _start_refresh(target=None):
    global _refresh, _refresh_target
    with _lock:
        if _refresh is None and _pool is not None and not _stopping:
            _refresh = Event()
            _refresh_target = target
            Thread(target=_refresh_worker, args=(_refresh, target), daemon=True, name="rh-quota-refresh").start()
        return _refresh, _refresh_target


def initialize(cfg):
    global _cfg, _pool, _snapshot, _balances, _last, _stopping, _gemini
    _cfg = cfg
    _gemini = GeminiAdapter()
    _stopping = False
    _pool = ThreadPoolExecutor(max_workers=16, thread_name_prefix="rh-quota-probe")
    agents = {}
    for ident in AGENTS:
        agent = {**_blank(ident), **LocalFilesAdapter().fetch(ident, inspect_processes=False)}
        account = _account_probe(ident, online=False)
        agent["detected"] |= bool(account.get("detected"))
        if agent["auth_route"] == "none" and account:
            agent["auth_route"] = account["auth_route"]
        for key in ("account_label", "auth_method", "hosted_domain"):
            if key in account:
                agent[key] = account[key]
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
    # CodexBar may select a different account from the assistant's CLI.
    windows = _valid_windows(agent["windows"]) if local and agent.get("source") != "codexbar_cli" else []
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
    status = _status(windows, exhausted, used, thresholds)
    if status == "unknown" and balance.get("credits") and balance["credits"]["balance"] is not None:
        status = "ok"
    return GateResult(not blocked, "quota_exhausted:" + agent_id if blocked else None, reset, agent_id, status)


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
            if settings().get(f"agents.{agent_id}.enabled") and (
                    active[agent_id] or PROVIDER_CATALOG[agent_id]["group"] == "cli"):
                check = _route(active[agent_id], agents.get(agent_id, _blank(agent_id)), balances, reports, quota)
                if not check.open:
                    block = check
                    break
    stale_reset = any(window["resets_at"] and window["resets_at"] <= now
                      for ident, item in agents.items() if settings().get(f"agents.{ident}.enabled")
                      for window in item["windows"])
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


def providers():
    with _lock:
        detected = {agent_id: bool(item["detected"]) for agent_id, item in _snapshot.items()}
    if _cfg.demo:
        detected.update(dict.fromkeys(DEMO_PLANS, True))
    for row in storage.hub_db().execute("SELECT DISTINCT agent_id FROM channels WHERE enabled=1 AND kind!='local_cli'"):
        detected[row["agent_id"]] = True
    prefs = settings()
    return {"items": [dict(deepcopy(info), enabled=prefs.get(f"agents.{agent_id}.enabled"),
                           detected=detected.get(agent_id, False)) for agent_id, info in PROVIDER_CATALOG.items()],
            "codexbar_cli_available": bool(shutil.which("codexbar"))}


def snapshot(force=False, agent_id=None):
    if force:
        deadline = time.monotonic() + 9.95
        while True:
            event, target = _start_refresh(agent_id)
            if event is None or not event.wait(max(0., deadline - time.monotonic())) or target in (None, agent_id):
                break
    quota, channels, agents, balances, reports, active, block, _ = _state()
    demo = SeedAdapter().fetch() if _cfg.demo else {}
    prefs = settings()
    enabled = {ident for ident in AGENTS if prefs.get(f"agents.{ident}.enabled")}
    items = []
    for ident in AGENTS:
        item = deepcopy(demo.get(ident) or agents.get(ident) or _blank(ident))
        if ident not in enabled:
            items.append(dict(_blank(ident), detected=item["detected"], install=item["install"], enabled=False,
                              status="disabled", source_mode="seed" if _cfg.demo else "cached"))
            continue
        route = active[ident]
        item["windows"] = [_pace(window) for window in _valid_windows(item["windows"])]
        if not _cfg.demo:
            selected = _route(route, item, balances, reports, quota)
            item["channels"] = [
                {"channel_id": ch["id"], "kind": ch["kind"],
                 "status": _route(ch, item, balances, reports, quota).status,
                 "balance": balances.get(ch["id"], {}).get("balance")}
                for ch in channels if ch["agent_id"] == ident]
            if route and route["kind"] != "local_cli":
                balance = balances.get(route["id"], {})
                wallet = balance.get("balance")
                credits = balance.get("credits") or (_credits(wallet["amount"], wallet["currency"], wallet.get("granted"),
                                                              wallet.get("topped_up")) if wallet else None)
                item.update(auth_route="relay" if route["kind"] == "relay" else "api", windows=[],
                            balance=wallet, credits=credits, primary_used_pct=balance.get("used_pct"),
                            model_quotas=[], account_label=None, plan_type=balance.get("plan_type"),
                            source="relay" if route["kind"] == "relay" else "official_api",
                            source_mode="live" if balance and not balance.get("stale") else "cached",
                            checked_at=balance.get("checked_at"), detected=True, error=None, resets_at=None)
                item.pop("hosted_domain", None)
                item.pop("auth_method", None)
                item["status"] = selected.status
            else:
                if item["windows"]:
                    item["primary_used_pct"] = item["windows"][0]["used_pct"]
                elif not item["balance"]:
                    item["primary_used_pct"] = None
                if (selected.status != "unknown" or
                        item["source"] not in ("codexbar_cli", "official_api") and item["status"] != "unavailable"):
                    item["status"] = selected.status
            item["exhausted"] = item["status"] == "exhausted"
            item["rate_limited"] = (ident, route["id"] if route else None) in reports and not selected.open
            if not selected.open or not _valid_windows(item["windows"]):
                item["resets_at"] = selected.resets_at
            item["stale"] = item.get("stale", False) or _age(item["checked_at"]) > quota["refresh_seconds"] * 2
        else:
            item["status"] = _status(item["windows"], False, None, quota)
            if item["windows"]:
                item["primary_used_pct"] = item["windows"][0]["used_pct"]
                item["resets_at"] = item["windows"][0]["resets_at"]
        item["pace_status"] = item["windows"][0]["pace_status"] if item["windows"] else None
        items.append(item)
    current = [item for item in items if item["enabled"]]
    mode = "seed" if _cfg.demo else "cached" if any(item["source_mode"] == "cached" for item in current) else "live"
    summary = {"total_providers": len(items), "enabled_providers": len(enabled),
               "active_providers": sum(item["active"] or item["auth_route"] != "none" for item in current)}
    summary.update({f"{label}_count": sum(item["status"] == status for item in current)
                    for label, status in (("healthy", "ok"), ("warning", "warning"), ("critical", "critical"),
                                          ("exhausted", "exhausted"))})
    return {"items": items, "paused": bool(block), "pause_reason": block.reason if block else None,
            "display_mode": quota["display_mode"], "codexbar_cli_available": bool(shutil.which("codexbar")),
            "summary": summary,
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
    router.add("GET", "/api/agents/providers", lambda ctx: providers())
    router.add("GET", "/api/agents/{agent_id}", lambda ctx, agent_id: agent(agent_id))

    @router.add("POST", "/api/agents/refresh")
    def refresh(ctx):
        validate(ctx.body, {"agent_id": lambda value: value is None or isinstance(value, str) and value in AGENTS})
        return snapshot(force=True, agent_id=ctx.body.get("agent_id"))
