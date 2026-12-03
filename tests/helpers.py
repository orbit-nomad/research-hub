"""Shared, stdlib-only test helpers for the Research Hub suite."""

from __future__ import annotations

from dataclasses import dataclass
import importlib.util
import json
import os
from pathlib import Path
import shutil
import socket
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from server import storage  # noqa: E402  (after sys.path bootstrap)


_ENV_KEYS = (
    "RH_OFFLINE", "RH_ACCESS_TOKEN", "RH_TELEMETRY_TOKEN", "RH_CORS_ORIGINS",
    "RH_PUBLIC_URL", "RH_DATA_DIR", "RH_SCHEDULER", "RH_DEMO", "RH_HOST", "RH_PORT",
)


class StorageSandbox:
    """A temporary data directory migrated to the shipped schema."""

    def __init__(self):
        self.path = Path(tempfile.mkdtemp(prefix="rh-test-data-"))

    def __enter__(self):
        storage.migrate(self.path)
        return self.path

    def __exit__(self, exc_type, exc, tb):
        storage.close_connections()
        shutil.rmtree(self.path, ignore_errors=True)


@dataclass
class HttpResponse:
    status: int
    headers: dict
    body: bytes
    url: str = ""

    def json(self):
        if not self.body:
            return None
        return json.loads(self.body.decode("utf-8"))

    @property
    def text(self):
        return self.body.decode("utf-8", "replace")

    def header(self, name, default=""):
        for key, value in self.headers.items():
            if key.lower() == name.lower():
                return value
        return default


class ServerHarness:
    """Boot the real server in a thread with an isolated data directory.

    ``offline`` boots with ``--offline --no-scheduler`` (the default for the
    suite).  Passing ``offline=False`` is only used for assistant/collaboration
    tests where the app must be past its live-call gate; no outbound request is
    made unless a test explicitly patches a driver.
    """

    def __init__(self, *, offline=True, access_token=None, telemetry_token=None,
                 cors_origins=None, demo=False, extra_env=None):
        self._saved_env = {key: os.environ.get(key) for key in _ENV_KEYS}
        for key in _ENV_KEYS:
            os.environ.pop(key, None)
        if offline:
            os.environ["RH_OFFLINE"] = "1"
        if access_token:
            os.environ["RH_ACCESS_TOKEN"] = access_token
        if telemetry_token:
            os.environ["RH_TELEMETRY_TOKEN"] = telemetry_token
        if cors_origins:
            os.environ["RH_CORS_ORIGINS"] = ",".join(cors_origins)
        for key, value in (extra_env or {}).items():
            os.environ[key] = str(value)
        self.data_dir = Path(tempfile.mkdtemp(prefix="rh-test-server-"))
        self.access_token = access_token
        self.offline = offline
        self.server = None
        self.thread = None
        try:
            from server.app import build_server
            from server.config import load_config
            argv = ["--data-dir", str(self.data_dir), "--port", "0", "--no-scheduler"]
            if offline:
                argv.append("--offline")
            if demo:
                argv.append("--demo")
            cfg = load_config(argv)
            self.server = build_server(cfg)
            self.port = self.server.server_address[1]
            self.base = "http://127.0.0.1:%d" % self.port
            self.thread = threading.Thread(
                target=self.server.serve_forever, name="rh-test-server", daemon=True)
            self.thread.start()
        except BaseException:
            self._restore_env()
            shutil.rmtree(self.data_dir, ignore_errors=True)
            raise

    # -- lifecycle -----------------------------------------------------
    def _restore_env(self):
        for key, value in self._saved_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def close(self):
        if self.server is not None:
            try:
                self.server.shutdown()
            except Exception:
                pass
            try:
                self.server.server_close()
            except Exception:
                pass
            self.server = None
        if self.thread is not None:
            self.thread.join(timeout=10)
            self.thread = None
        storage.close_connections()
        self._restore_env()
        shutil.rmtree(self.data_dir, ignore_errors=True)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()

    # -- database convenience -----------------------------------------
    def db(self):
        storage.bind_data_dir(self.data_dir)
        return storage.hub_db()

    def ideas_db(self):
        storage.bind_data_dir(self.data_dir)
        return storage.ideas_db()

    def set_setting(self, key, value):
        db = self.db()
        with storage.tx(db):
            db.execute(
                "INSERT INTO settings(key,value_json,is_secret,updated_at) VALUES(?,?,?,?) "
                "ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json, updated_at=excluded.updated_at",
                (key, storage.dumps(value), int(key in ("zotero.api_key", "zotero.webdav_password")),
                 storage.now_iso()))

    # -- HTTP ----------------------------------------------------------
    def request(self, method, path, body=None, *, json_body=None,
                headers=None, auth=True, timeout=20):
        hdrs = dict(headers or {})
        if auth and self.access_token and not any(k.lower() == "authorization" for k in hdrs):
            hdrs["Authorization"] = "Bearer " + self.access_token
        payload = None
        if json_body is not None:
            payload = json.dumps(json_body, ensure_ascii=False, allow_nan=False).encode("utf-8")
            hdrs.setdefault("Content-Type", "application/json; charset=utf-8")
        elif body is not None:
            payload = body if isinstance(body, bytes) else str(body).encode("utf-8")
        req = urllib.request.Request(self.base + path, data=payload, headers=hdrs, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                return HttpResponse(response.status, dict(response.headers), response.read(), response.geturl())
        except urllib.error.HTTPError as exc:
            try:
                data = exc.read()
            except Exception:
                data = b""
            return HttpResponse(exc.code, dict(exc.headers or {}), data, self.base + path)

    def get(self, path, **kwargs):
        return self.request("GET", path, **kwargs)

    def post(self, path, json_body=None, **kwargs):
        return self.request("POST", path, json_body=json_body, **kwargs)

    def patch(self, path, json_body=None, **kwargs):
        return self.request("PATCH", path, json_body=json_body, **kwargs)

    def put(self, path, json_body=None, **kwargs):
        return self.request("PUT", path, json_body=json_body, **kwargs)

    def delete(self, path, **kwargs):
        return self.request("DELETE", path, **kwargs)

    def options(self, path, headers=None):
        return self.request("OPTIONS", path, headers=headers, auth=False)

    def raw_http_status(self, request_bytes, timeout=8):
        """Send a raw request over a socket and return the parsed status code."""
        sock = socket.create_connection(("127.0.0.1", self.port), timeout=timeout)
        try:
            sock.sendall(request_bytes)
            chunks = []
            while True:
                data = sock.recv(65536)
                if not data:
                    break
                chunks.append(data)
                if b"\r\n\r\n" in b"".join(chunks):
                    break
            head = b"".join(chunks).split(b"\r\n\r\n", 1)[0]
            first = head.split(b"\r\n", 1)[0].decode("latin-1", "replace")
            return int(first.split(" ")[1])
        finally:
            sock.close()

    def wait_until(self, predicate, *, timeout=10, interval=0.03, message="condition"):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            value = predicate()
            if value:
                return value
            time.sleep(interval)
        raise AssertionError("timed out waiting for " + message)


# ``request`` accepts raw ``body`` bytes as well as a structured ``json_body``.


def load_script(relative_path):
    """Import one of the standalone scripts/ modules without installing it."""
    path = ROOT / relative_path
    name = "rh_test_" + path.stem + "_" + uuid.uuid4().hex[:8]
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_fake_cli(directory, *, output="FAKE-REPLY", sleep=0.0, exit_code=0):
    """Write a tiny stdin->stdout CLI used as a local model channel."""
    path = Path(directory) / ("fake_cli_%s.py" % uuid.uuid4().hex[:8])
    path.write_text(
        "import sys, time\n"
        "prompt = sys.stdin.read()\n"
        "if %r:\n    time.sleep(%r)\n"
        "sys.stdout.write(%r + ':' + (prompt.strip().splitlines()[-1] if prompt.strip() else ''))\n"
        "sys.stdout.flush()\n"
        "raise SystemExit(%d)\n" % (sleep, sleep, output, exit_code),
        encoding="utf-8")
    return path


def find_paper_without_reading(harness):
    response = harness.get("/api/papers?limit=100")
    assert response.status == 200, response.text
    for item in response.json()["items"]:
        if item.get("reading_status") == "none":
            return item
    raise AssertionError("seed papers unexpectedly all have readings")


def freeze_agents_hud_open():
    """Keep the quota gate deterministic and avoid spawning live probes."""
    from server import agents_hud
    agents_hud._last = time.monotonic()
    return agents_hud


def install_exhausted_agent(agent_id="codex", used=100):
    """Inject a deterministic exhausted account snapshot for gate tests."""
    from server import agents_hud
    agents_hud._last = time.monotonic()
    item = dict(agents_hud._snapshot.get(agent_id) or agents_hud._blank(agent_id))
    item.update(
        windows=[{"kind": "session_5h", "used_pct": used, "window_minutes": 300,
                  "resets_at": None, "reset_label": None}],
        primary_used_pct=used, status="exhausted", exhausted=True, source_mode="live",
        source="local_files", detected=True, auth_route="account",
    )
    agents_hud._snapshot[agent_id] = item
    return agents_hud
