"""Secret privacy, auth/CORS, static hardening, payload limits and stdlib-only layout."""

from __future__ import annotations

import ast
import html.parser
import importlib.util
import logging
from pathlib import Path
import sys
import tempfile
import unittest
from urllib.parse import quote

from tests.helpers import ROOT, ServerHarness

from server import app as app_module


class HtmlProbe(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


class PrivacyAndAuthTests(unittest.TestCase):
    API_KEY = "sk-super-secret-key-1234567890"
    DAV_PASSWORD = "webdav-super-password-123456"
    RELAY_KEY = "relay-secret-key-abcdefghij"
    ACCESS_TOKEN = "access-token-for-tests-123"
    TELEMETRY_TOKEN = "telemetry-token-for-tests-456"

    def setUp(self):
        self.harness = ServerHarness(
            offline=True, access_token=self.ACCESS_TOKEN,
            telemetry_token=self.TELEMETRY_TOKEN,
            cors_origins=["https://allowed.example"],
        )
        self.addCleanup(self.harness.close)
        configured = self.harness.put("/api/settings", {"zotero": {
            "api_key": self.API_KEY, "webdav_password": self.DAV_PASSWORD,
            "webdav_url": "https://dav.example.com/dav/", "webdav_user": "dav-user",
        }})
        self.assertEqual(configured.status, 200, configured.text)
        created = self.harness.post("/api/channels", {
            "id": "secret-relay", "agent_id": "custom", "kind": "relay",
            "label": "Secret Relay", "protocol": "openai",
            "base_url": "https://relay.example.com/v1", "api_key": self.RELAY_KEY,
        })
        self.assertEqual(created.status, 201, created.text)

    def test_get_endpoints_never_return_configured_secrets(self):
        secrets = (self.API_KEY, self.DAV_PASSWORD, self.RELAY_KEY)
        paper = self.harness.get("/api/papers?limit=1").json()["items"][0]["id"]
        paths = [
            "/api/health", "/api/settings", "/api/overview", "/api/search?q=test",
            "/api/papers", "/api/papers/" + paper, "/api/papers/%s/reading" % paper,
            "/api/papers/%s/context" % paper, "/api/papers/%s/citation" % paper,
            "/api/ideas", "/api/zotero/status", "/api/zotero/queue", "/api/agents",
            "/api/channels", "/api/telemetry/nodes", "/api/telemetry/runs",
            "/api/deadlines", "/api/news", "/api/widget?size=large",
            "/api/widget/script?server=" + quote("https://example.com", safe=""),
            "/api/assistant/sessions", "/api/collab/runs", "/api/collab/presets",
            "/api/jobs", "/api/settings",
        ]
        for path in paths:
            with self.subTest(path=path):
                response = self.harness.get(path)
                self.assertIn(response.status, (200,), path)
                for secret in secrets:
                    self.assertNotIn(secret, response.text, path)
        settings = self.harness.get("/api/settings").json()["settings"]["zotero"]
        self.assertTrue(settings["api_key"]["has_value"])
        self.assertTrue(settings["api_key"]["masked"].startswith(self.API_KEY[:4]))
        self.assertNotIn(self.API_KEY, settings["api_key"]["masked"])
        channels = self.harness.get("/api/channels").json()["items"]
        relay = next(item for item in channels if item["id"] == "secret-relay")
        self.assertTrue(relay["has_api_key"])
        self.assertNotIn(self.RELAY_KEY, relay["api_key_masked"])

    def test_errors_and_logs_do_not_echo_secrets(self):
        errors = [
            ("POST", "/api/ideas", b'{"title":"' + self.API_KEY.encode() + b'","bad":1}'),
            ("POST", "/api/channels", b'{"label":"x"}'),
            ("GET", "/api/papers/9999.99999?token=" + self.API_KEY.encode().decode(), None),
        ]
        records = []

        class Collector(logging.Handler):
            def emit(self, record):
                records.append(self.format(record))

        logger = logging.getLogger("research_hub")
        old_level = logger.level
        handler = Collector()
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.DEBUG)
        try:
            for method, path, body in errors:
                if method == "GET":
                    response = self.harness.get(path)
                else:
                    response = self.harness.request(
                        method, path, body=body,
                        headers={"Content-Type": "application/json"})
                self.assertGreaterEqual(response.status, 400)
                self.assertNotIn(self.API_KEY, response.text)
                self.assertNotIn(self.DAV_PASSWORD, response.text)
        finally:
            logger.removeHandler(handler)
            logger.setLevel(old_level)
        joined = "\n".join(records)
        self.assertNotIn(self.API_KEY, joined)
        self.assertNotIn(self.DAV_PASSWORD, joined)

    def test_bearer_auth_and_open_health(self):
        self.assertEqual(self.harness.get("/api/health", auth=False).status, 200)
        unauthenticated = self.harness.get("/api/papers", auth=False)
        self.assertEqual(unauthenticated.status, 401)
        self.assertEqual(unauthenticated.header("WWW-Authenticate"), "Bearer")
        wrong = self.harness.get("/api/papers", headers={"Authorization": "Bearer wrong"}, auth=False)
        self.assertEqual(wrong.status, 401)
        self.assertEqual(self.harness.get("/api/papers").status, 200)

    def test_cors_preflight_and_state_change_origin_denial(self):
        evil = self.harness.options("/api/papers", {
            "Origin": "https://evil.example", "Access-Control-Request-Method": "GET"})
        self.assertEqual(evil.status, 403, evil.text)
        allowed = self.harness.options("/api/papers", {
            "Origin": "https://allowed.example", "Access-Control-Request-Method": "GET"})
        self.assertEqual(allowed.status, 204, allowed.text)
        self.assertEqual(allowed.header("Access-Control-Allow-Origin"), "https://allowed.example")
        self.assertIn("Origin", allowed.header("Vary"))
        denied = self.harness.post(
            "/api/ideas", {"title": "blocked"},
            headers={"Origin": "https://evil.example"})
        self.assertEqual(denied.status, 403, denied.text)
        accepted = self.harness.post(
            "/api/ideas", {"title": "allowed"},
            headers={"Origin": "https://allowed.example"})
        self.assertEqual(accepted.status, 201, accepted.text)


class StaticAndFramingTests(unittest.TestCase):
    def setUp(self):
        self.harness = ServerHarness(offline=True)
        self.addCleanup(self.harness.close)

    def test_static_headers_csp_and_no_inline_script(self):
        index = self.harness.get("/")
        self.assertEqual(index.status, 200)
        csp = index.header("Content-Security-Policy")
        self.assertIn("default-src 'self'", csp)
        self.assertIn("script-src 'self'", csp)
        self.assertNotIn("script-src 'self' 'unsafe-inline'", csp)
        for header, expected in (
            ("X-Content-Type-Options", "nosniff"),
            ("Referrer-Policy", "no-referrer"),
            ("X-Frame-Options", "DENY"),
            ("Cross-Origin-Opener-Policy", "same-origin"),
        ):
            self.assertEqual(index.header(header), expected)

        probe = HtmlProbe()
        probe.feed((ROOT / "web" / "index.html").read_text(encoding="utf-8"))
        scripts = [attrs for tag, attrs in probe.tags if tag == "script"]
        self.assertTrue(scripts)
        for attrs in scripts:
            self.assertIn("src", attrs, "inline script found in web/index.html")
        for tag, attrs in probe.tags:
            for name in attrs:
                self.assertFalse(name.lower().startswith("on"), "%s has inline handler %s" % (tag, name))
        for tag, attrs in probe.tags:
            if tag == "link" and attrs.get("rel") in ("stylesheet", "manifest", "icon"):
                href = attrs.get("href", "")
                if href.startswith("/"):
                    self.assertTrue((ROOT / "web" / href.lstrip("/")).exists(), href)
            if tag == "script" and attrs.get("src", "").startswith("/"):
                src = attrs["src"].lstrip("/")
                self.assertTrue((ROOT / "web" / src).exists(), src)

        head = self.harness.request("HEAD", "/")
        self.assertEqual(head.status, 200)
        self.assertEqual(head.body, b"")
        sw = self.harness.get("/sw.js")
        self.assertEqual(sw.header("Service-Worker-Allowed"), "/")
        self.assertIn("javascript", sw.header("Content-Type"))

    def test_path_traversal_dotfiles_nul_and_symlink_escape(self):
        attacks = [
            "/../server/config.py",
            "/%2e%2e/server/config.py",
            "/js/%2e%2e/%2e%2e/server/config.py",
            "/js/..%2f..%2fserver/config.py",
            "/js/app.js%00.png",
            "/.env",
            "/server/config.py",
        ]
        for path in attacks:
            with self.subTest(path=path):
                response = self.harness.get(path)
                self.assertEqual(response.status, 404, path)
                self.assertNotIn(b"ACCESS_TOKEN", response.body)

        web_root = self.harness.server.web_root
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "web"
            (root / "js").mkdir(parents=True)
            outside = Path(directory) / "secret.txt"
            outside.write_text("TOP-SECRET", encoding="utf-8")
            (root / "js" / "leak.js").symlink_to(outside)
            self.harness.server.web_root = root
            try:
                response = self.harness.get("/js/leak.js")
                self.assertEqual(response.status, 404)
                self.assertNotIn(b"TOP-SECRET", response.body)
            finally:
                self.harness.server.web_root = web_root

    def test_oversized_body_invalid_json_and_query_limits(self):
        request = (
            "POST /api/ideas HTTP/1.1\r\n"
            "Host: 127.0.0.1:%d\r\n"
            "Content-Type: application/json\r\n"
            "Content-Length: %d\r\n\r\n" % (self.harness.port, 1024 * 1024 + 1)
        ).encode()
        self.assertEqual(self.harness.raw_http_status(request), 413)

        invalid = self.harness.request(
            "POST", "/api/ideas", body=b"{not-json",
            headers={"Content-Type": "application/json"})
        self.assertEqual(invalid.status, 400)
        self.assertEqual(invalid.json()["error"]["code"], "invalid_json")

        # Repeating a query parameter is rejected before dispatch.
        self.assertEqual(self.harness.get("/api/papers?limit=1&limit=2").status, 400)
        self.assertEqual(self.harness.get("/api/papers?limit=" + "9" * 100).status, 400)

    def test_search_and_filters_are_parameterized(self):
        for path in (
            "/api/search?q=" + quote("' OR 1=1 --", safe=""),
            "/api/search?q=" + quote("%_\\", safe=""),
            "/api/papers?q=" + quote("100%_", safe=""),
            "/api/ideas?q=" + quote("%' OR '1'='1", safe=""),
            "/api/ideas?tag=" + quote("x%_", safe=""),
        ):
            with self.subTest(path=path):
                response = self.harness.get(path)
                self.assertEqual(response.status, 200, response.text)


class RepositoryComplianceTests(unittest.TestCase):
    def test_python_sources_are_stdlib_only_on_python_39(self):
        local = {"server", "tests", "scripts"}
        failures = []
        for directory in ("server", "scripts", "tests"):
            for path in sorted((ROOT / directory).glob("*.py")):
                tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
                for node in ast.walk(tree):
                    names = []
                    if isinstance(node, ast.Import):
                        names = [alias.name.split(".")[0] for alias in node.names]
                    elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                        names = [node.module.split(".")[0]]
                    for name in names:
                        if name in local or name in sys.builtin_module_names:
                            continue
                        spec = importlib.util.find_spec(name)
                        if spec is None:
                            failures.append((str(path), name, "missing"))
                        elif "site-packages" in (spec.origin or "") or "dist-packages" in (spec.origin or ""):
                            failures.append((str(path), name, spec.origin))
        self.assertEqual(failures, [], "third-party imports found")

    def test_no_node_package_or_runtime_databases_are_tracked(self):
        self.assertFalse((ROOT / "package.json").exists())
        self.assertFalse((ROOT / "package-lock.json").exists())
        self.assertFalse((ROOT / "node_modules").exists())
        self.assertEqual(list((ROOT / "web").rglob("package.json")), [])
        self.assertEqual(list((ROOT / "data").glob("*.sqlite3")) if (ROOT / "data").exists() else [], [])

    def test_required_layout_files_exist(self):
        for relative in (
            "server/__init__.py", "server/app.py", "server/storage.py", "server/ideas.py",
            "server/papers.py", "server/feeds.py", "server/assistant.py", "server/agents_hud.py",
            "server/telemetry.py", "server/zotero.py", "server/widget.py",
            "web/index.html", "web/manifest.webmanifest", "web/sw.js",
            "clients/ios/research_hub_widget.js",
            "scripts/gpu_push_agent.py", "scripts/zotero_webdav_sync.py",
            "docs/PLAN.md", "tests/__init__.py", "tests/helpers.py",
        ):
            self.assertTrue((ROOT / relative).exists(), relative)
        template = (ROOT / "clients" / "ios" / "research_hub_widget.js").read_text(encoding="utf-8")
        self.assertIn('const BASE = "__RESEARCH_HUB_URL__";', template)
        self.assertIn('const TOKEN = "__RESEARCH_HUB_TOKEN__";', template)


if __name__ == "__main__":
    unittest.main()
