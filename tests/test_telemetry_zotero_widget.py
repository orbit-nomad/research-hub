"""Telemetry parsing/ingest, Zotero transports, the Mac sync script and the widget."""

from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest import mock
from urllib.parse import quote
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from tests.helpers import ServerHarness, StorageSandbox, load_script

from server import net, papers, storage, telemetry, zotero
from server.config import Settings


GPU_CSV = (
    "0, GPU-aaaa, NVIDIA H100 80GB HBM3, 97, 71234, 81559, 67, 612.3, [N/A]\n"
    "1, GPU-bbbb, NVIDIA A100-SXM4-40GB, [N/A], 0, 40960, [Not Supported], [N/A], 250\n"
)
APPS_CSV = "GPU-aaaa, 4242, python, 70000\nGPU-bbbb, 99, train.py, 20000\n"


class TelemetryParsingTests(unittest.TestCase):
    def test_nvidia_smi_csv_na_and_process_parsing(self):
        gpus = telemetry.parse_nvidia_smi(GPU_CSV, APPS_CSV)
        self.assertEqual(len(gpus), 2)
        first, second = gpus
        self.assertEqual(first["index"], 0)
        self.assertEqual(first["util_pct"], 97.0)
        self.assertIsNone(first["power_limit_w"])
        self.assertEqual(first["processes"], [{"pid": 4242, "name": "python", "mem_mb": 70000.0}])
        self.assertIsNone(second["util_pct"])
        self.assertIsNone(second["temp_c"])
        self.assertEqual(second["power_limit_w"], 250.0)
        self.assertEqual(second["processes"][0]["pid"], 99)

        module = load_script("scripts/gpu_push_agent.py")
        pushed = module.parse_gpu_csv(GPU_CSV)
        self.assertEqual(pushed[0]["index"], 0)
        self.assertTrue(module.parse_number("[N/A]") is None)
        self.assertEqual(module.parse_number("[Not Supported]"), None)
        self.assertEqual(module.parse_number(" 612.3 "), 612.3)
        apps = module.parse_apps_csv(APPS_CSV)
        module.attach_processes(pushed, apps)
        self.assertEqual(pushed[0]["processes"][0]["name"], "python")


class TelemetryApiTests(unittest.TestCase):
    def setUp(self):
        self.harness = ServerHarness(offline=True)
        self.addCleanup(self.harness.close)

    def test_gpu_report_auth_token_rotation_and_history(self):
        created = self.harness.post("/api/telemetry/nodes", {
            "id": "gpu-test", "name": "Test GPU", "kind": "http",
        })
        self.assertEqual(created.status, 201, created.text)
        body = created.json()
        token = body["push_token"]
        self.assertTrue(token)
        self.assertEqual(body["id"], "gpu-test")

        listed = self.harness.get("/api/telemetry/nodes")
        self.assertNotIn(token, listed.text)
        self.assertIn("gpu-test", [node["id"] for node in listed.json()["items"]])

        report = {"gpus": [{
            "index": 0, "uuid": "GPU-aaaa", "name": "NVIDIA H100", "util_pct": 97,
            "mem_used_mb": 71234, "mem_total_mb": 81559, "temp_c": 67,
            "power_w": 612.3, "power_limit_w": 700,
            "processes": [{"pid": 4242, "name": "python", "mem_mb": 70000}],
        }], "hostname": "gpu-box"}
        good = self.harness.post("/api/telemetry/nodes/gpu-test/report", report,
                                 headers={"Authorization": "Bearer " + token}, auth=False)
        self.assertEqual(good.status, 204, good.text)
        bad = self.harness.post("/api/telemetry/nodes/gpu-test/report", report,
                                headers={"Authorization": "Bearer wrong"}, auth=False)
        self.assertEqual(bad.status, 401, bad.text)

        history = self.harness.get("/api/telemetry/nodes/gpu-test/history?minutes=60")
        self.assertEqual(history.status, 200, history.text)
        series = history.json()["series"]
        self.assertEqual(series[0]["gpu_index"], 0)
        self.assertEqual(series[0]["points"][0][2], 71234)

        rotated = self.harness.patch("/api/telemetry/nodes/gpu-test", {"rotate_token": True})
        self.assertEqual(rotated.status, 200, rotated.text)
        new_token = rotated.json()["push_token"]
        self.assertNotEqual(new_token, token)
        old = self.harness.post("/api/telemetry/nodes/gpu-test/report", report,
                                headers={"Authorization": "Bearer " + token}, auth=False)
        self.assertEqual(old.status, 401, old.text)
        new = self.harness.post("/api/telemetry/nodes/gpu-test/report", report,
                                headers={"Authorization": "Bearer " + new_token}, auth=False)
        self.assertEqual(new.status, 204, new.text)

        self.assertEqual(self.harness.delete("/api/telemetry/nodes/local").status, 400)
        self.assertEqual(self.harness.delete("/api/telemetry/nodes/gpu-test").status, 204)

    def test_metrics_batch_downsampling_summary_and_nonfinite(self):
        run = self.harness.post("/api/telemetry/runs", {
            "run_key": "test-run-1", "name": "Test Run", "project": "qa", "tags": ["unit"],
        })
        self.assertEqual(run.status, 201, run.text)
        run_id = run.json()["id"]
        points = [{"key": "train/loss", "step": step, "value": 1.0 / (step + 1)}
                  for step in range(500)]
        ingest = self.harness.post("/api/telemetry/metrics", {"run_id": run_id, "points": points})
        self.assertEqual(ingest.status, 200, ingest.text)
        self.assertEqual(ingest.json()["accepted"], 500)
        self.assertEqual(ingest.json()["rejected"], 0)

        detail = self.harness.get("/api/telemetry/runs/" + run_id).json()
        self.assertEqual(detail["summary"]["train/loss"]["step"], 499)
        self.assertEqual(detail["metric_keys"], ["train/loss"])
        series = self.harness.get(
            "/api/telemetry/runs/%s/metrics?max_points=10" % run_id).json()["series"][0]
        self.assertEqual(len(series["points"]), 10)
        self.assertEqual(series["points"][0][0], 0)
        self.assertEqual(series["points"][-1][0], 499)

        # A non-finite JSON number must be rejected before persistence.
        raw = b'{"run_id":"' + run_id.encode() + b'","points":[{"key":"x","step":1,"value":NaN}]}'
        invalid = self.harness.request(
            "POST", "/api/telemetry/metrics", body=raw,
            headers={"Content-Type": "application/json"}, auth=False)
        self.assertEqual(invalid.status, 400, invalid.text)
        self.assertEqual(invalid.json()["error"]["code"], "validation_failed")

        # A non-numeric per-point value is a per-point rejection, not a 500.
        mixed = self.harness.post("/api/telemetry/metrics", {
            "run_id": run_id,
            "points": [
                {"key": "eval/fvd", "step": 0, "value": 12.5},
                {"key": "eval/fvd", "step": 1, "value": "NaN"},
            ],
        })
        self.assertEqual(mixed.status, 200, mixed.text)
        self.assertEqual(mixed.json()["accepted"], 1)
        self.assertEqual(mixed.json()["rejected"], 1)
        self.assertEqual(mixed.json()["errors"][0]["index"], 1)

        missing = self.harness.post("/api/telemetry/metrics", {
            "points": [{"key": "a", "step": 0, "value": 1}],
        })
        self.assertEqual(missing.status, 400, missing.text)


class ApiStub:
    def __init__(self):
        self.items = []
        self.calls = []
        stub = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _send(self, code, payload=b"", headers=None):
                self.send_response(code)
                for key, value in (headers or {}).items():
                    self.send_header(key, value)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(payload)

            def do_GET(self):
                stub.calls.append(("GET", self.path, dict(self.headers)))
                data = stub.items if "qmode=everything" in self.path else []
                self._send(200, json.dumps(data).encode(), {"Content-Type": "application/json"})

            def do_POST(self):
                stub.calls.append(("POST", self.path, dict(self.headers)))
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length))
                for item in body:
                    item = dict(item, key="ITEM1234")
                    stub.items.append(item)
                self._send(200, json.dumps({"successful": {"0": {"key": "ITEM1234"}}}).encode(),
                           {"Content-Type": "application/json"})

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)


class WebDavStub:
    def __init__(self):
        self.files = {}
        stub = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _send(self, code, payload=b"", headers=None):
                self.send_response(code)
                for key, value in (headers or {}).items():
                    self.send_header(key, value)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(payload)

            def do_PROPFIND(self):
                depth = self.headers.get("Depth", "1")
                base = "/dav/ResearchHubInbox/"
                responses = [
                    '<d:response><d:href>%s</d:href><d:propstat><d:prop>'
                    '<d:resourcetype><d:collection/></d:resourcetype>'
                    "</d:prop></d:propstat></d:response>" % base]
                if depth != "0":
                    for name in sorted(stub.files):
                        responses.append(
                            '<d:response><d:href>%s%s</d:href><d:propstat><d:prop>'
                            "<d:resourcetype/></d:prop></d:propstat></d:response>" % (base, name))
                body = ('<?xml version="1.0"?><d:multistatus xmlns:d="DAV:">'
                        + "".join(responses) + "</d:multistatus>").encode()
                self._send(207, body, {"Content-Type": "application/xml"})

            def do_MKCOL(self):
                self._send(201)

            def do_PUT(self):
                name = self.path.rsplit("/", 1)[-1]
                if name in stub.files and self.headers.get("If-None-Match") == "*":
                    self._send(412)
                    return
                stub.files[name] = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                self._send(201)

            def do_GET(self):
                name = self.path.rsplit("/", 1)[-1]
                if name in stub.files:
                    self._send(200, stub.files[name])
                else:
                    self._send(404)

            def do_MOVE(self):
                self._send(201)

            def do_DELETE(self):
                self._send(204)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)


class ZoteroTransportTests(unittest.TestCase):
    def _prepare_paper(self):
        sandbox = StorageSandbox()
        sandbox.__enter__()
        self.addCleanup(sandbox.__exit__, None, None, None)
        row = next(iter(papers._seed_papers()))
        with storage.tx(storage.hub_db()):
            storage.upsert(storage.hub_db(), "papers", row)
        return papers.get_paper(row["id"])

    def test_build_ris_fields_and_crlf(self):
        paper = self._prepare_paper()
        ris = zotero.build_ris(paper)
        self.assertIn("TY  - CONF\r\n", ris)
        self.assertIn("TI  - " + paper["title"], ris)
        self.assertIn("T2  - %s %s" % (paper["venue"], paper["venue_year"]), ris)
        self.assertIn("N1  - ResearchHub-Key: arxiv:" + paper["id"], ris)
        self.assertIn("ER  - \r\n", ris)
        self.assertNotIn("\n", ris.replace("\r\n", ""), "RIS must use CRLF line endings")

    def test_zotero_api_stub_sent_and_duplicate(self):
        paper = self._prepare_paper()
        stub = ApiStub()
        self.addCleanup(stub.close)
        Settings().patch({"zotero": {
            "mode": "api", "api_key": "abc123", "library_id": "123",
            "library_type": "user",
        }})
        direct = self._direct_fetch

        with mock.patch.dict(os.environ, {"RH_OFFLINE": "0"}), \
                mock.patch.object(net, "is_offline", return_value=False), \
                mock.patch.object(zotero, "API_BASE", "http://127.0.0.1:%d" % stub.port), \
                mock.patch.object(net, "fetch", side_effect=direct):
            sent = zotero.save(paper["id"], "api")
            self.assertEqual(sent["status"], "sent", sent)
            self.assertEqual(sent["zotero_item_key"], "ITEM1234")
            self.assertEqual(stub.calls[0][0], "GET")
            self.assertEqual(stub.calls[1][0], "POST")
            posted = stub.items[0]
            self.assertEqual(posted["itemType"], "conferencePaper")
            self.assertEqual(posted["extra"], "ResearchHub-Key: arxiv:" + paper["id"])
            self.assertEqual({k.lower(): v for k, v in stub.calls[1][2].items()}.get("zotero-api-key"), "abc123")

            # Remove the queue row to exercise the remote dedup branch.
            storage.hub_db().execute("DELETE FROM zotero_queue")
            duplicate = zotero.save(paper["id"], "api")
            self.assertEqual(duplicate["status"], "duplicate", duplicate)
            self.assertEqual(duplicate["zotero_item_key"], "ITEM1234")

    def test_zotero_webdav_stub_sidecar_ris_and_duplicate(self):
        paper = self._prepare_paper()
        stub = WebDavStub()
        self.addCleanup(stub.close)
        Settings().patch({"zotero": {
            "mode": "webdav", "webdav_url": "http://127.0.0.1:%d/dav" % stub.port,
            "webdav_user": "user", "webdav_password": "pass", "webdav_inbox": "ResearchHubInbox",
        }})
        with mock.patch.dict(os.environ, {"RH_OFFLINE": "0"}), \
                mock.patch.object(net, "is_offline", return_value=False):
            sent = zotero.save(paper["id"], "webdav")
            self.assertEqual(sent["status"], "sent", sent)
            self.assertEqual(sent["remote_path"], "/dav/ResearchHubInbox/arxiv-%s.ris" % paper["id"])
            self.assertIn("arxiv-%s.json" % paper["id"], stub.files)
            self.assertIn("arxiv-%s.ris" % paper["id"], stub.files)
            self.assertIn(b"ResearchHub-Key: arxiv:" + paper["id"].encode(),
                          stub.files["arxiv-%s.ris" % paper["id"]])

            storage.hub_db().execute("DELETE FROM zotero_queue")
            duplicate = zotero.save(paper["id"], "webdav")
            self.assertEqual(duplicate["status"], "duplicate", duplicate)

    @staticmethod
    def _direct_fetch(url, *, method="GET", headers=None, data=None, **kwargs):
        request = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
        with urllib.request.urlopen(request, timeout=5) as response:
            return net.Response(response.status, response.headers, response.read(), response.url)


class PushAgentConfigTests(unittest.TestCase):
    def test_agent_rejects_public_plain_http_and_unsigned_url_parts(self):
        module = load_script("scripts/gpu_push_agent.py")
        parser = module.build_parser()
        good = parser.parse_args(["--server", "https://rh.example.com", "--node", "gpu-1", "--once", "--token", "t"])
        self.assertEqual(module.resolve(good)["node"], "gpu-1")
        for argv in (
            ["--server", "http://public.example.com", "--node", "gpu-1"],
            ["--server", "https://user:pass@rh.example.com", "--node", "gpu-1"],
            ["--server", "https://rh.example.com/?x=1", "--node", "gpu-1"],
            ["--server", "https://rh.example.com", "--node", "Not A Slug"],
        ):
            with self.subTest(argv=argv):
                with self.assertRaises(module.ConfigError):
                    module.resolve(parser.parse_args(argv))

    def test_agent_refuses_redirect_with_bearer_token(self):
        module = load_script("scripts/gpu_push_agent.py")

        class RedirectHandler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                self.send_response(302)
                self.send_header("Location", "http://127.0.0.1:1/leak")
                self.send_header("Content-Length", "0")
                self.end_headers()

        server = ThreadingHTTPServer(("127.0.0.1", 0), RedirectHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with self.assertRaises(module.ReportError):
                module.post_report("http://127.0.0.1:%d" % server.server_address[1],
                                   "gpu-1", "SECRET-TOKEN", {"gpus": []}, 2)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


class SyncScriptConfigTests(unittest.TestCase):
    def test_webdav_config_rejects_unsafe_urls_and_inbox(self):
        module = load_script("scripts/zotero_webdav_sync.py")
        parser = module.build_parser()
        env = {"RH_WEBDAV_PASSWORD": "secret"}
        with mock.patch.dict(os.environ, env):
            good = module.resolve_config(parser.parse_args([
                "--webdav-url", "https://dav.example.com/dav", "--user", "u"]))
            self.assertEqual(good["inbox"], "ResearchHubInbox")
            for argv in (
                ["--webdav-url", "http://dav.example.com/dav", "--user", "u"],
                ["--webdav-url", "https://u:p@dav.example.com/dav", "--user", "u"],
                ["--webdav-url", "https://dav.example.com/dav?x=1", "--user", "u"],
                ["--webdav-url", "https://dav.example.com/dav", "--user", "u",
                 "--inbox", "../escape"],
                ["--webdav-url", "https://dav.example.com/dav", "--user", "u",
                 "--inbox", "a/b"],
            ):
                with self.subTest(argv=argv):
                    with self.assertRaises(module.ConfigError):
                        module.resolve_config(parser.parse_args(argv))


class SyncScriptRedirectTests(unittest.TestCase):
    def test_redirect_handler_refuses_cross_host_and_https_downgrade(self):
        module = load_script("scripts/zotero_webdav_sync.py")
        handler = module._SameHostRedirectHandler()
        request = urllib.request.Request("https://dav.example.com/dav/")
        for target in ("https://other.example.com/dav/", "http://dav.example.com/dav/"):
            with self.subTest(target=target):
                with self.assertRaises(urllib.error.HTTPError):
                    handler.redirect_request(request, None, 302, "Found", {}, target)


class SyncScriptTests(unittest.TestCase):
    class FakeDav:
        def __init__(self):
            self.moved = []
            self.deleted = []
            self.files = [
                {"name": "arxiv-2501.03841.ris", "url": "https://dav.example/ris", "href": "/dav/ris"},
                {"name": "arxiv-2501.03841.json", "url": "https://dav.example/json", "href": "/dav/json"},
            ]

        def list_files(self):
            return list(self.files)

        def download(self, url):
            if url.endswith("ris"):
                return (b"TY  - CONF\r\nTI  - Fixture title\r\nER  - \r\n")
            return json.dumps({"dedup_key": "arxiv:2501.03841", "paper_id": "2501.03841",
                               "title": "Fixture title"}).encode()

        def ensure_processed(self):
            return "https://dav.example/processed"

        def move_to_processed(self, url, name, processed):
            self.moved.append(name)
            return True

        def delete(self, url):
            self.deleted.append(url)
            return True

    class FakeZotero:
        base = "http://127.0.0.1:23119"

        def __init__(self, *, ping=True, match=None):
            self._ping = ping
            self._match = match
            self.imported = []

        def ping(self):
            return self._ping

        def api_available(self):
            return True

        def find_match(self, *args):
            return self._match

        def import_ris(self, data):
            self.imported.append(data)
            return [{"key": "NEWITEM"}]

    def test_offline_leaves_inbox_untouched_and_dedup_import(self):
        module = load_script("scripts/zotero_webdav_sync.py")
        with tempfile.TemporaryDirectory() as directory:
            state = os.path.join(directory, "state.json")
            ledger = module.Ledger(state)
            dav = self.FakeDav()
            syncer = module.Syncer(dav, self.FakeZotero(ping=False), ledger)
            self.assertEqual(syncer.run_once(), "offline")
            self.assertEqual(dav.moved, [])
            self.assertEqual(dav.deleted, [])
            self.assertEqual(syncer.imported, 0)

            dedup = self.FakeDav()
            syncer = module.Syncer(dedup, self.FakeZotero(match={"key": "EXISTING"}), ledger)
            self.assertEqual(syncer.run_once(), "ok")
            self.assertEqual(syncer.imported, 0)
            self.assertEqual(syncer.skipped, 1)
            self.assertEqual(dedup.moved, ["arxiv-2501.03841.ris", "arxiv-2501.03841.json"])
            self.assertEqual(ledger.entries["arxiv:2501.03841"]["status"], "imported")

            fresh = self.FakeDav()
            ledger2 = module.Ledger(os.path.join(directory, "state2.json"))
            syncer = module.Syncer(fresh, self.FakeZotero(match=None), ledger2)
            self.assertEqual(syncer.run_once(), "ok")
            self.assertEqual(syncer.imported, 1)
            self.assertEqual(ledger2.entries["arxiv:2501.03841"]["status"], "imported")


class WidgetTests(unittest.TestCase):
    def setUp(self):
        self.harness = ServerHarness(offline=True)
        self.addCleanup(self.harness.close)

    def test_widget_byte_cap_etag_and_304(self):
        response = self.harness.get("/api/widget?size=large")
        self.assertEqual(response.status, 200, response.text)
        self.assertLessEqual(len(response.body), 2048)
        self.assertLessEqual(int(response.header("Content-Length")), 2048)
        self.assertTrue(response.header("ETag").startswith('"w/'))
        self.assertIn("no-cache", response.header("Cache-Control"))
        self.assertIn("Authorization", response.header("Vary"))
        payload = response.json()
        self.assertEqual(payload["v"], 1)
        self.assertIn("ag", payload)
        self.assertEqual([row["k"] for row in payload["ag"]], ["cc", "cx", "ag", "ds", "gm", "cp"])
        self.assertIn("gpu", payload)

        cached = self.harness.get("/api/widget?size=large",
                                  headers={"If-None-Match": response.header("ETag")})
        self.assertEqual(cached.status, 304)
        self.assertEqual(cached.body, b"")

        for size in ("large", "medium", "small", "lock"):
            with self.subTest(size=size):
                item = self.harness.get("/api/widget?size=" + size)
                self.assertEqual(item.status, 200)
                self.assertLessEqual(len(item.body), 2048)
        self.assertEqual(self.harness.get("/api/widget?size=huge").status, 400)

    def test_widget_script_injects_safe_javascript_literal(self):
        response = self.harness.get("/api/widget/script?server=" + quote("https://example.com", safe=""))
        self.assertEqual(response.status, 200, response.text)
        self.assertIn('const BASE = "https://example.com";', response.text)
        self.assertIn('const TOKEN = "";', response.text)
        self.assertIn("inline; filename=", response.header("Content-Disposition"))

        injected = 'https://evil.example/";globalThis.pwned=1;/*'
        response = self.harness.get("/api/widget/script?server=" + quote(injected, safe=""))
        self.assertEqual(response.status, 200, response.text)
        self.assertIn('const BASE = "https://evil.example/\\";globalThis.pwned=1;/*";', response.text)
        self.assertNotIn('const BASE = "https://evil.example/";globalThis.pwned=1;/*";', response.text)

        self.assertEqual(self.harness.get(
            "/api/widget/script?server=" + quote("javascript:alert(1)", safe="")).status, 400)
        self.assertEqual(self.harness.get(
            "/api/widget/script?server=" + quote("https://example.com/?q=1", safe="")).status, 400)


if __name__ == "__main__":
    unittest.main()
