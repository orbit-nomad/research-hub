from __future__ import annotations

import argparse
from copy import deepcopy
from dataclasses import dataclass
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import shutil
from threading import RLock
from urllib.parse import quote, quote_plus, urlsplit

from . import storage


DEFAULT_JIQIZHIXIN_RSS = "https://raw.githubusercontent.com/osnsyc/Wechat-Scholar/main/channels/gh_dbc0a5474692.xml"
AGENT_DEFAULTS = {
    "claude_code": ("RH_CLAUDE_BIN", ["claude", "-p", "--output-format", "text"], "stdin"),
    "codex": ("RH_CODEX_BIN", ["codex", "exec", "--skip-git-repo-check", "--color", "never", "-"], "stdin"),
    "antigravity": ("RH_AGY_BIN", ["agy", "--print", "--output-format", "text"], "arg"),
    "deepseek_harness": ("RH_DEEPSEEK_HARNESS_BIN", ["dsh", "--profile", "headless", "-"], "stdin"),
    "gemini": ("RH_GEMINI_BIN", ["gemini", "-p"], "arg"),
    "copilot": ("RH_COPILOT_BIN", ["copilot"], "stdin"),
}
PROVIDER_DEFAULT_ENABLED = dict.fromkeys((*AGENT_DEFAULTS, "cursor", "openrouter", "kimi"), True)
DEFAULT_SETTINGS = {
    "appearance": {"theme": "system"},
    "papers": {"refresh_time": "07:30", "auto_read_count": 3, "reading_channel_id": None,
               "reading_language": "zh", "venues": ["AAAI", "ACL", "CVPR", "ICCV", "ICLR", "ICML", "NeurIPS", "ACM MM"]},
    "zotero": {"mode": "auto", "api_key": "", "library_id": "", "library_type": "user", "collection_key": "",
               "webdav_url": "", "webdav_user": "", "webdav_password": "", "webdav_inbox": "ResearchHubInbox"},
    "quota": {"refresh_seconds": 60, "warn_pct": 70, "critical_pct": 90, "auto_pause_threshold": 98,
              "pause_all_on_exhaustion": True, "display_mode": "used"},
    "agents": {key: {"enabled": enabled, "cli_argv": AGENT_DEFAULTS.get(key, (None, [], "stdin"))[1],
                     "prompt_via": AGENT_DEFAULTS.get(key, (None, [], "stdin"))[2], "timeout_s": 600}
               for key, enabled in PROVIDER_DEFAULT_ENABLED.items()},
    "telemetry": {"local_poll_seconds": 10, "ssh_poll_seconds": 30},
    "news": {"refresh_minutes": 30},
    "widget": {"public_url": ""},
}
_SETTINGS_ENVS = {f"zotero.{key}": "RH_ZOTERO_" + key.upper()
                  for key in ("api_key", "library_id", "library_type", "collection_key")}
_SETTINGS_ENVS.update({f"zotero.webdav_{key}": "RH_WEBDAV_" + key.upper()
                       for key in ("url", "user", "password", "inbox")})
_SETTINGS_ENVS["widget.public_url"] = "RH_PUBLIC_URL"
SECRET_PATHS = {"zotero.api_key", "zotero.webdav_password"}
_ENV_SECRETS = {"RH_ACCESS_TOKEN", "RH_TELEMETRY_TOKEN", "RH_RELAY_API_KEY", "RH_ZOTERO_API_KEY",
                "RH_WEBDAV_PASSWORD", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "DEEPSEEK_API_KEY", "GEMINI_API_KEY",
                "GEMINI_OAUTH_CLIENT_ID", "GEMINI_OAUTH_CLIENT_SECRET", "GITHUB_TOKEN", "GH_TOKEN",
                "OPENROUTER_API_KEY", "MOONSHOT_API_KEY"}
_secrets = set()
_secret_lock = RLock()


@dataclass
class Config:
    host: str = "127.0.0.1"
    port: int = 8765
    data_dir: Path = Path("data")
    scheduler: bool = True
    offline: bool = False
    demo: bool = False
    log_level: str = "INFO"
    access_token: str = ""
    public_url: str = ""
    cors_origins: tuple = ()
    http_timeout: float = 12
    radar_url: str = "https://embodied-ai-radar.com/index.html"
    jiqizhixin_rss_url: str = DEFAULT_JIQIZHIXIN_RSS
    rss_relay: tuple = ()
    zaihua_tg_channel: str = "zaihuapd"
    tg_base: str = "https://t.me/s/"
    ccfddl_base: str = "https://raw.githubusercontent.com/ccfddl/ccf-deadlines/main/conference"
    orca_bin: str = ""
    telemetry_token: str = ""
    ssh_nodes: str = ""
    relay_base_url: str = ""
    relay_api_key: str = ""
    relay_protocol: str = "openai"


def _csv(value):
    return tuple(part.strip() for part in value.split(",") if part.strip())


def is_loopback(host):
    if host.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def http_url(value, *, origin_only=False):
    try:
        parsed = urlsplit(value)
        port = parsed.port
        return bool(parsed.scheme in ("http", "https") and parsed.hostname and
                    not parsed.username and "@" not in parsed.netloc and
                    not re.search(r"[\s\\\x00-\x1f\x7f]", value) and port != 0 and
                    (not origin_only or not (parsed.path or parsed.query or parsed.fragment)))
    except (ValueError, TypeError):
        return False


def load_config(argv=None):
    env = os.environ
    parser = argparse.ArgumentParser(description="Research Hub")
    parser.add_argument("--host", default=env.get("RH_HOST", Config.host))
    parser.add_argument("--port", type=int, default=env.get("RH_PORT", Config.port))
    parser.add_argument("--data-dir", type=Path, default=env.get("RH_DATA_DIR", Config.data_dir))
    parser.add_argument("--no-scheduler", dest="scheduler", action="store_false", default=env.get("RH_SCHEDULER") != "0")
    parser.add_argument("--offline", action="store_true", default=env.get("RH_OFFLINE") == "1")
    parser.add_argument("--demo", action="store_true", default=env.get("RH_DEMO") == "1")
    parser.add_argument("--log-level", type=str.upper, choices=("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"),
                        default=env.get("RH_LOG_LEVEL", Config.log_level))
    cfg = Config(**vars(parser.parse_args(argv)))
    cfg.data_dir = cfg.data_dir.expanduser().resolve()
    for field in ("access_token", "public_url", "radar_url", "jiqizhixin_rss_url", "zaihua_tg_channel",
                  "tg_base", "ccfddl_base", "telemetry_token", "ssh_nodes", "relay_base_url",
                  "relay_api_key", "relay_protocol"):
        setattr(cfg, field, env.get("RH_" + field.upper(), getattr(cfg, field)))
    cfg.cors_origins = _csv(env.get("RH_CORS_ORIGINS", ""))
    cfg.rss_relay = _csv(env.get("RH_RSS_RELAY", ""))
    cfg.orca_bin = env.get("RH_ORCA_BIN") or shutil.which("orca") or "/Applications/Orca.app/Contents/Resources/bin/orca"
    cfg.telemetry_token = cfg.telemetry_token or cfg.access_token
    try:
        cfg.http_timeout = float(env.get("RH_HTTP_TIMEOUT", Config.http_timeout))
        if not math.isfinite(cfg.http_timeout) or cfg.http_timeout <= 0:
            raise ValueError
    except ValueError:
        parser.error("RH_HTTP_TIMEOUT must be a positive finite number")
    if not 0 <= cfg.port <= 65535:
        parser.error("Port must be between 0 and 65535")
    if not is_loopback(cfg.host) and not cfg.access_token:
        parser.error("RH_ACCESS_TOKEN is required for non-loopback binds")
    if cfg.public_url and not http_url(cfg.public_url):
        parser.error("RH_PUBLIC_URL must be an HTTP(S) URL without credentials")
    if any(not http_url(origin, origin_only=True) for origin in cfg.cors_origins):
        parser.error("RH_CORS_ORIGINS must contain exact HTTP(S) origins")
    if not re.fullmatch(r"[A-Za-z0-9_]{1,64}", cfg.zaihua_tg_channel):
        parser.error("RH_ZAIHUA_TG_CHANNEL must be a Telegram channel slug")
    remember_secrets(cfg.access_token, cfg.telemetry_token)
    return cfg


def mask_secret(value):
    if not value:
        return ""
    return value[:4] + "…" + value[-4:] if len(value) >= 10 else "••••"


def remember_secrets(*values):
    with _secret_lock:
        _secrets.update(value for value in values if isinstance(value, str) and value)


def redaction_candidates():
    with _secret_lock:
        secrets = _secrets.union(os.environ.get(key, "") for key in _ENV_SECRETS)
    return {part for secret in secrets if secret for part in
            (secret, quote(secret, safe=""), quote_plus(secret), json.dumps(secret, ensure_ascii=False)[1:-1])}


def redact(text):
    value = str(text)
    variants = redaction_candidates()
    if variants:
        pattern = "|".join(re.escape(item) for item in sorted(variants, key=len, reverse=True))
        value = re.sub(pattern, "[redacted]", value)
    return re.sub(r"(?i)\b(Bearer|Basic)[ \t]+[A-Za-z0-9._~+/-]+=*", r"\1 [redacted]", value)


def _flatten(node, prefix=""):
    for key, value in node.items():
        path = (prefix + "." if prefix else "") + key
        if isinstance(value, dict):
            yield from _flatten(value, path)
        else:
            yield path, value


def _nested(flat):
    output = {}
    for path, value in flat.items():
        node = output
        segments = path.split(".")
        for segment in segments[:-1]:
            node = node.setdefault(segment, {})
        node[segments[-1]] = value
    return output


class Settings:
    def __init__(self, db=None, environ=None):
        self.db = db
        environ = os.environ if environ is None else environ
        self.defaults = dict(_flatten(deepcopy(DEFAULT_SETTINGS)))
        self.overrides = {path: environ[key] for path, key in _SETTINGS_ENVS.items() if key in environ}
        for agent, (key, argv, _) in AGENT_DEFAULTS.items():
            if environ.get(key):
                self.overrides[f"agents.{agent}.cli_argv"] = [environ[key], *argv[1:]]

    def _db(self):
        return self.db if self.db is not None else storage.hub_db()

    def _effective(self, keys=None):
        keys = tuple(self.defaults if keys is None else keys)
        if not keys:
            return {}
        sql = "SELECT key,value_json FROM settings WHERE key IN (" + ",".join("?" for _ in keys) + ")"
        persisted = {row["key"]: json.loads(row["value_json"]) for row in self._db().execute(sql, keys)}
        return {key: self.overrides.get(key, persisted.get(key, self.defaults[key])) for key in keys}

    def get(self, path, default=None):
        if path in self.overrides:
            return deepcopy(self.overrides[path])
        if path in self.defaults:
            row = self._db().execute("SELECT value_json FROM settings WHERE key=?", (path,)).fetchone()
            return json.loads(row[0]) if row else deepcopy(self.defaults[path])
        keys = (key for key in self.defaults if key.startswith(path + "."))
        node = _nested(self._effective(keys))
        for part in path.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node

    def public_view(self):
        values = self._effective()
        for key in SECRET_PATHS:
            value = values[key]
            remember_secrets(value)
            values[key] = {"has_value": bool(value), "masked": mask_secret(value)}
        return {"settings": _nested(values), "locked_by_env": sorted(self.overrides), "warnings": []}

    def patch(self, changes):
        def flatten_patch(node, prefix=""):
            for key, value in node.items():
                path = f"{prefix}.{key}" if prefix else key
                if path in self.defaults:
                    yield path, value
                elif "." not in key and isinstance(value, dict) and any(
                        field.startswith(path + ".") for field in self.defaults):
                    yield from flatten_patch(value, path)
                else:
                    raise storage.invalid(path, "unknown setting")

        if not isinstance(changes, dict):
            raise storage.invalid("settings", "expected object")
        updates = dict(flatten_patch(changes))
        for path in (updates.keys() & self.overrides.keys()) - SECRET_PATHS:
            if updates[path] == self.overrides[path] and path.startswith("zotero."):
                del updates[path]
        locked = sorted(updates.keys() & self.overrides.keys())
        if locked:
            raise storage.APIError(409, "locked_by_env", "Setting is locked by the environment", {"fields": locked})
        for path, value in updates.items():
            self._validate(path, value)
        db = self._db()
        with storage.tx(db):
            remember_secrets(*(self.get(key) for key in SECRET_PATHS), *(updates.get(key) for key in SECRET_PATHS))
            for key, value in updates.items():
                storage.upsert(db, "settings", {"key": key, "value_json": storage.dumps(value),
                                               "is_secret": int(key in SECRET_PATHS), "updated_at": storage.now_iso()},
                               key="key", skip=False)
        return self.public_view()

    def _validate(self, path, value):
        default = self.defaults[path]
        suffix = path.rsplit(".", 1)[-1]
        if suffix in ("cli_argv", "prompt_via"):
            raise storage.invalid(path, "local operator configuration only")
        valid = type(value) is type(default)
        if path == "papers.reading_channel_id":
            valid = value is None or isinstance(value, str) and bool(re.fullmatch(r"[\w-]{1,96}", value))
        elif valid and isinstance(value, list):
            valid = len(value) <= 10 and all(isinstance(item, str) and item in
                                            set(default) | {"IJCAI", "SIGGRAPH"} for item in value)
        elif valid and isinstance(value, str):
            choices = {"appearance.theme": ("system", "light", "dark"),
                       "zotero.mode": ("api", "webdav", "auto"),
                       "zotero.library_type": ("user", "group"), "quota.display_mode": ("used", "remaining")}
            valid = len(value) <= 4096 and not any(ord(c) < 32 for c in value)
            if path in choices:
                valid = valid and value in choices[path]
            if suffix.endswith("_url"):
                valid = valid and (value == "" or http_url(value))
            if suffix == "refresh_time":
                valid = valid and bool(re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", value))
            if suffix == "reading_language":
                valid = valid and value == "zh"
        elif valid and type(value) is int:
            lo, hi = (0, 20) if suffix == "auto_read_count" else (1, 86400)
            if suffix.endswith("_pct") or suffix == "auto_pause_threshold":
                lo, hi = 0, 100
            valid = lo <= value <= hi
        if not valid:
            raise storage.invalid(path, "invalid value")


def settings():
    return Settings()


def remember_stored_secrets():
    db = storage.hub_db()
    remember_secrets(*(settings().get(key) for key in SECRET_PATHS),
                     *(row[0] for row in db.execute("SELECT api_key FROM channels WHERE api_key IS NOT NULL")))
