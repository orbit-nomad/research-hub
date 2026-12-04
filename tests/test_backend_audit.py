from __future__ import annotations

from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
import hashlib
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from server import agents_hud, app, assistant, feeds, ideas, net, papers, storage, telemetry, widget, zotero
from server.config import Config, Settings
from tests.helpers import ServerHarness, StorageSandbox


class DisconnectTests(unittest.TestCase):
    def test_header_disconnect_closes_request_and_sqlite(self):
        for error in app.CLIENT_DISCONNECTS:
            with self.subTest(error=error):
                handler = object.__new__(app.Handler)
                handler.server = SimpleNamespace(cfg=Config())
                with patch.object(app.BaseHTTPRequestHandler, "handle_one_request", side_effect=error), \
                        patch.object(storage, "bind_data_dir"), patch.object(net, "configure"), \
                        patch.object(storage, "close_connections") as close:
                    handler.handle_one_request()
                close.assert_called_once()
                self.assertTrue(handler.close_connection)

    def test_sse_disconnect_releases_subscriber_slot(self):
        for error in app.CLIENT_DISCONNECTS:
            with self.subTest(error=error):
                handler = Mock()
                handler.send_response.side_effect = error
                ctx = SimpleNamespace(handler=handler, text=lambda *args, **kwargs: "-1")
                slots = Mock()
                with patch.object(assistant, "_operation", return_value=None), patch.object(assistant, "_subscribers", slots):
                    assistant._serve_events(ctx, "message-1", "message", lambda ident: {})
                slots.release.assert_called_once()


class QuotaDetectionTests(unittest.TestCase):
    def test_local_claude_and_deepseek_route_detection(self):
        with TemporaryDirectory() as temp, patch.dict(os.environ, {}, clear=True):
            home = Path(temp)
            settings_dir = home / ".claude"
            settings_dir.mkdir()
            settings = settings_dir / "settings.json"
            profile_dir = home / ".dsh" / "profiles" / "desktop"
            profile_dir.mkdir(parents=True)
            profile = profile_dir / "cordis.patch.yml"
            settings.write_text(json.dumps({"env": {"ANTHROPIC_AUTH_TOKEN": "private-example",
                                                     "ANTHROPIC_BASE_URL": "https://relay.example/v1"}}))
            profile.write_text("  config:\n    provider: deepseek # local selection\n    token: keep-private\n")
            detect = agents_hud.LocalFilesAdapter.auth_route
            self.assertEqual(detect("claude_code", home), "relay")
            self.assertEqual(detect("deepseek_harness", home), "api")
            settings.write_text(json.dumps({"env": {"ANTHROPIC_API_KEY": "private-example"}}))
            self.assertEqual(detect("claude_code", home), "api")
            profile.unlink()
            self.assertEqual(detect("deepseek_harness", home), "none")
            with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "private-example"}):
                self.assertEqual(detect("deepseek_harness", home), "api")

    def test_selected_antigravity_identity_and_matching_quota(self):
        antigravity = {"accounts": [{"id": "selected", "email": "alice@example.com"}],
                       "currentAccount": {"email": None}, "activeAccountId": "missing",
                       "selectedAccountId": "selected", "agyInstalled": True}
        quotas = {"other": {"session": {"usedPercent": 99}}}
        record = {"result": {"antigravity": antigravity, "rateLimits": {"antigravityAccounts": quotas}}}
        selected = agents_hud.OrcaAdapter.parse(record)["antigravity"]
        self.assertEqual(selected["account_label"], "a***@example.com")
        self.assertEqual(selected["auth_route"], "account")
        self.assertEqual(selected["windows"], [])
        quotas["selected"] = {"session": {"usedPercent": 17}}
        self.assertEqual(agents_hud.OrcaAdapter.parse(record)["antigravity"]["windows"][0]["used_pct"], 17)

    def test_deepseek_automatic_balance_probes_are_same_origin(self):
        base = {"protocol": "deepseek", "balance_style": "none", "api_key": "private-example",
                "agent_id": "deepseek_harness", "base_url": None, "kind": "official_api"}
        with patch.object(net, "fetch_json", return_value={"is_available": True,
                          "balance_infos": [{"currency": "CNY", "total_balance": "9.25"}]}) as fetch:
            self.assertEqual(agents_hud.OfficialBalanceAdapter().fetch(base)["balance"]["amount"], 9.25)
            self.assertEqual(fetch.call_args.args[0], "https://api.deepseek.com/user/balance")
        channel = dict(base, kind="relay", base_url="https://relay.example/v1", protocol="openai")
        with patch.object(net, "fetch_json", return_value={"data": {"quota": 500000, "used_quota": 0}}) as fetch:
            self.assertEqual(agents_hud.OfficialBalanceAdapter().fetch(channel)["balance"]["amount"], 1)
            self.assertEqual(fetch.call_args.args[0], "https://relay.example/api/user/self")
            self.assertEqual(fetch.call_args.kwargs["pinned_origin"], "https://relay.example/api/user/self")

    def test_codex_invalid_records_do_not_hide_older_valid_windows(self):
        with TemporaryDirectory() as temp:
            home = Path(temp)
            directory = home / "sessions" / "2026" / "12" / "04"
            directory.mkdir(parents=True)
            (directory / "run.jsonl").write_text(
                '{"payload":{"rate_limits":{"primary":{"used_percent":24}}}}\n'
                '{"payload":{"rate_limits":["bad"]}}\n["rate_limits"]\n')
            windows, _ = agents_hud.LocalFilesAdapter.codex_limits(home)
            self.assertEqual(windows[0]["used_pct"], 24)

    def test_expired_upstream_quota_reports_are_removed(self):
        reports = {("codex", "expired"): ("2000-01-01T00:00:00Z", 0.),
                   ("codex", "elapsed"): (None, 0.),
                   ("codex", "active"): ("2099-01-01T00:00:00Z", 0.)}
        with StorageSandbox(), patch.object(agents_hud, "_reported", reports):
            agents_hud._state()
        self.assertEqual(set(reports), {("codex", "active")})

    def test_a_balance_from_before_channel_rotation_does_not_block_dispatch(self):
        with StorageSandbox():
            db = storage.hub_db()
            record = {"id": "deepseek-test", "agent_id": "deepseek_harness", "kind": "official_api",
                      "label": "Test", "protocol": "deepseek", "api_key": "old-key",
                      "created_at": storage.now_iso(), "updated_at": storage.now_iso()}
            storage.upsert(db, "channels", record)
            account = dict(db.execute("SELECT * FROM channels WHERE id=?", (record["id"],)).fetchone())
            identity = "channel:" + record["id"] + ":" + agents_hud._balance_identity(account)
            cached = {record["id"]: {"exhausted": True, "identity": identity}}
            with patch.object(agents_hud, "_balances", cached), patch.object(agents_hud, "_snapshot", {}), \
                    patch.object(agents_hud, "_cfg", Config(offline=True)):
                self.assertFalse(agents_hud.gate("deepseek_harness", record["id"]).open)
                db.execute("UPDATE channels SET api_key='new-key' WHERE id=?", (record["id"],))
                self.assertTrue(agents_hud.gate("deepseek_harness", record["id"]).open)


class BackgroundTests(unittest.TestCase):
    def test_finished_stream_cache_evicts_by_age_and_count(self):
        with patch.object(assistant, "_operations", {}), patch.object(assistant, "_FINISHED_OPERATIONS", 2):
            for ident in ("one", "two", "three"):
                assistant._operation(ident, create=True).publish("done", {}, terminal=True)
            live = assistant._operation("live", create=True)
            self.assertNotIn("one", assistant._operations)
            with patch.object(assistant, "_OPERATION_TTL", -1):
                assistant.prune_operations()
            self.assertEqual(assistant._operations, {"live": live})

    def test_stream_byte_budget_can_reset_to_database_state(self):
        with patch.object(assistant, "_EVENT_BYTES", 100):
            buffer = assistant.ChunkBuffer()
            initial = buffer.cursor
            for _ in range(4):
                buffer.publish("delta", {"text": "中" * 12})
            self.assertTrue(buffer.slice(initial)[0])
            self.assertLessEqual(buffer.retained_bytes, 100)
            buffer.publish("done", {"message": "中" * 1000}, terminal=True)
            self.assertTrue(buffer.slice(-1)[0])
            self.assertEqual(buffer.retained_bytes, 0)
            self.assertIsNotNone(buffer.stopped_at)

    def test_ssh_poll_leaves_short_jobs_free_and_does_not_pile_up(self):
        with StorageSandbox() as path:
            runner = app.JobRunner(Config(data_dir=path))
            started, release, short = Event(), Event(), Event()

            def blocked(job):
                started.set()
                release.wait(3)

            try:
                runner.submit("gpu_poll_ssh", "node-a", blocked)
                self.assertTrue(started.wait(2))
                with self.assertRaises(storage.APIError) as busy:
                    runner.submit("gpu_poll_ssh", "node-b", blocked)
                self.assertEqual(busy.exception.code, "busy")
                runner.submit("agents_refresh", None, lambda job: short.set())
                self.assertTrue(short.wait(2))
            finally:
                release.set()
                runner.close()

    def test_job_start_failure_is_persisted(self):
        with StorageSandbox() as path:
            db = storage.hub_db()
            db.executescript("""CREATE TRIGGER reject_job_start BEFORE UPDATE ON jobs
                WHEN NEW.status='running' BEGIN SELECT RAISE(ABORT, 'mock start failure'); END;""")
            runner = app.JobRunner(Config(data_dir=path))
            with self.assertLogs(app.LOG, level="ERROR"):
                try:
                    job = runner.submit("fake", None, Mock())
                finally:
                    runner.close()
            self.assertEqual(app.get_job(job["id"])["status"], "failed")

    def test_scheduler_drops_removed_nodes_and_prioritizes_least_recent(self):
        with StorageSandbox() as path:
            for name in ("a", "b"):
                storage.upsert(storage.hub_db(), "gpu_nodes", {
                    "id": name, "name": name, "kind": "ssh", "created_at": storage.now_iso()})
            server = SimpleNamespace(cfg=Config(data_dir=path), settings=Settings(),
                                     modules={"telemetry": Mock(), "assistant": Mock()})
            scheduler = app.Scheduler(server)
            intervals = []
            with patch.object(scheduler, "_periodic", side_effect=lambda kind, _, fn, ref_id=None:
                              intervals.append((kind, ref_id))), patch.object(scheduler, "_submit", return_value=True):
                scheduler._ticks.update({("gpu_poll_ssh", "a"): 20, ("gpu_poll_ssh", "b"): 10, ("gpu_poll_ssh", "gone"): 1})
                scheduler.tick()
            self.assertEqual([ref_id for kind, ref_id in intervals if kind == "gpu_poll_ssh"], ["b", "a"])
            self.assertNotIn(("gpu_poll_ssh", "gone"), scheduler._ticks)
            server.modules["assistant"].prune_operations.assert_called_once()


class DataTests(unittest.TestCase):
    def test_v1_hub_upgrades_without_losing_rows(self):
        with TemporaryDirectory() as root:
            path = Path(root) / storage.HUB_FILE
            with sqlite3.connect(path) as old:
                old.executescript(storage.HUB_SCHEMA + "\nPRAGMA user_version=1;")
                old.execute("INSERT INTO settings VALUES ('appearance.theme', '\"dark\"', 0, '2026-12-04T00:00:00Z')")
                old.execute("""INSERT INTO channels(id,agent_id,kind,label,protocol,api_key,is_default,env_locked,created_at,updated_at)
                               VALUES ('gemini-official','antigravity','official_api','Gemini API','gemini','migration-secret',
                                       1,1,'2026-12-04T00:00:00Z','2026-12-04T00:00:00Z')""")
                old.execute("""INSERT INTO assistant_sessions(id,title,channel_id,created_at,updated_at)
                               VALUES ('existing','Existing','gemini-official','2026-12-04T00:00:00Z','2026-12-04T00:00:00Z')""")
            try:
                storage.migrate(root)
                db = storage.hub_db()
                self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 3)
                self.assertEqual(Settings().get("appearance.theme"), "dark")
                channel = db.execute("SELECT * FROM channels WHERE id='gemini-official'").fetchone()
                self.assertEqual((channel["agent_id"], channel["api_key"], channel["is_default"]), ("antigravity", "migration-secret", 1))
                self.assertEqual(db.execute("SELECT channel_id FROM assistant_sessions WHERE id='existing'").fetchone()[0],
                                 channel["id"])
                db.execute("UPDATE channels SET agent_id='gemini' WHERE id='gemini-official'")
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute("UPDATE channels SET agent_id='invalid' WHERE id='gemini-official'")
                indexes = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='index'")}
                self.assertTrue({"idx_gpu_samples_node_ts", "idx_gpu_samples_retention", "idx_quota_retention",
                                 "idx_quota_route_history", "idx_jobs_finished", "uq_channels_default"} <= indexes)
            finally:
                storage.close_connections()

    def test_read_snapshot_is_consistent_and_can_nest_inside_write(self):
        with StorageSandbox() as root:
            db = storage.hub_db()
            sql = "SELECT count(*) FROM settings"
            with storage.read_snapshot(db):
                self.assertEqual(db.execute(sql).fetchone()[0], 0)
                with sqlite3.connect(root / storage.HUB_FILE) as writer:
                    writer.execute("INSERT INTO settings VALUES ('the.key','null',0,'2026-12-04T00:00:00Z')")
                self.assertEqual(db.execute(sql).fetchone()[0], 0)
            self.assertEqual(db.execute(sql).fetchone()[0], 1)
            with storage.tx(db):
                with storage.read_snapshot(db):
                    db.execute("UPDATE settings SET value_json='true'")
            self.assertEqual(db.execute("SELECT value_json FROM settings").fetchone()[0], "true")

    def test_batched_retention_preserves_live_samples_and_active_jobs(self):
        with StorageSandbox():
            db = storage.hub_db()
            db.execute("INSERT INTO gpu_nodes(id,name,kind,created_at) VALUES ('n','Node','http',?)", (storage.now_iso(),))
            db.executemany("INSERT INTO gpu_samples(node_id,gpu_index,ts) VALUES ('n',?,'2000-01-01T00:00:00Z')",
                           ((i,) for i in range(2002)))
            db.execute("INSERT INTO gpu_samples(node_id,gpu_index,ts) VALUES ('n',0,?)", (storage.now_iso(),))
            db.execute("""INSERT INTO jobs(id,kind,status,created_at,finished_at) VALUES
                          ('expired','job','failed','2000-01-01T00:00:00Z','2000-01-01T00:00:00Z'),
                          ('new','job','running','2000-01-01T00:00:00Z',NULL)""")
            counts = app._retention(None)
            self.assertEqual((counts["gpu_samples"], counts["jobs"]), (2002, 1))
            self.assertEqual(db.execute("SELECT count(*) FROM gpu_samples").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT id FROM jobs").fetchone()[0], "new")

    def test_gpu_snapshots_replace_and_history_is_bounded(self):
        with StorageSandbox(), patch.object(telemetry, "_cfg", Config()):
            db = storage.hub_db()
            db.execute("INSERT INTO gpu_nodes(id,name,kind,created_at) VALUES ('n','Node','http',?)", (storage.now_iso(),))
            now = datetime.now(timezone.utc)
            start = now - timedelta(minutes=25)
            points = [storage.iso_utc(start + timedelta(seconds=i)) for i in range(251)]
            db.executemany("INSERT INTO gpu_samples(node_id,gpu_index,ts,util_pct) VALUES ('n',0,?,?)",
                           ((stamp, i) for i, stamp in enumerate(points)))
            newest = {"ts": points[-1], "gpus": [{"index": 0, "util_pct": 41}, {"index": 1, "util_pct": 50}]}
            telemetry.ingest_report("n", newest)
            newest["gpus"] = [{"index": 0, "util_pct": 42}]
            telemetry.ingest_report("n", newest)
            telemetry.ingest_report("n", {"ts": points[0], "gpus": [{"index": 0, "util_pct": 12}]})
            ctx = SimpleNamespace(number=lambda key, default=None, **kw: default)
            history = telemetry._history(ctx, "n")["series"]
            self.assertEqual(len(history), 1)
            self.assertEqual(len(history[0]["points"]), 240)
            self.assertEqual(history[0]["points"][0][:2], [points[0], 12])
            self.assertEqual(history[0]["points"][-1][:2], [points[-1], 42])
            with self.assertRaises(storage.APIError):
                telemetry.ingest_report("n", {"gpus": []})
            with self.assertRaises(storage.APIError):
                telemetry.ingest_report("n", {"ts": storage.iso_utc(now + timedelta(hours=1)), "gpus": [{"index": 0}]})

    def test_streaming_downsampling_preserves_stride_including_last_only(self):
        points = [[step, step / 10] for step in range(5000)]
        for maximum in (1, 7, 240, 5000):
            self.assertEqual(telemetry._stride_rows(iter(points), len(points), maximum), telemetry._stride(points, maximum))

    def test_idea_since_reports_out_of_range_timestamp_as_validation_error(self):
        with StorageSandbox(), self.assertRaises(storage.APIError) as raised:
            ideas.list_ideas(updated_since="0001-01-01T00:00:00+01:00")
        self.assertEqual(raised.exception.details["updated_since"], "expected ISO datetime")


class FeedAndPaperTests(unittest.TestCase):
    def test_rss_skips_entries_without_links_and_resolves_relative_links(self):
        rows = feeds.parse_rss("""<rss><channel><item><title>Missing</title></item><item><title>Valid</title>
                                <link> /item </link></item></channel></rss>""", base_url="https://news.example/feed.xml")
        self.assertEqual(rows.skipped, 1)
        self.assertEqual([row["url"] for row in rows], ["https://news.example/item"])

    def test_feed_304_preserves_validated_payload_count(self):
        with StorageSandbox():
            db = storage.hub_db()
            row = {"source": "jiqizhixin", "source_mode": "cached", "fetched_at": storage.now_iso(),
                   "id": "one", "title": "One", "url": "https://news.example/one"}
            storage.upsert(db, "news", row)
            storage.upsert(db, "news", dict(row, id="older"))
            storage.source_state_set("jiqizhixin", db, item_count=1)
            response = net.Response(304, {}, b"", "https://news.example/feed.xml")
            with patch.object(net, "fetch_snapshot", return_value=(response, "snapshot")):
                result = feeds._refresh_one("jiqizhixin", "news", "jiqizhixin", "source", [("url", False)], None, replace=False)
            self.assertEqual(result["item_count"], 1)

    def test_explicit_deadline_offset_is_preserved(self):
        self.assertEqual(feeds.deadline_utc("2027-01-05T09:00:00+00:00", "AoE"), "2027-01-05T09:00:00Z")

    def test_sse_handles_mixed_eol_split_utf8_and_oversized_frames(self):
        from unittest.mock import MagicMock
        response = MagicMock()
        response.__enter__.return_value = response
        opener = Mock()
        opener.open.return_value = response
        chunks = (b"data: \xe4", b"\xb8\xad\r", b"\ndata: second\r\r", b"data: last\n\n")
        with patch.object(net, "_bytes", return_value=iter(chunks)):
            self.assertEqual(list(net._stream(None, opener, float("inf"), 8_000_000)), ["中\nsecond", "last"])
        with patch.object(net, "_bytes", return_value=iter((b"data: " + b"a" * (520 * 1024),))):
            with self.assertRaises(net.SizeLimitError):
                list(net._stream(None, opener, float("inf"), 8_000_000))

    def test_venue_distinction_ignores_negation_and_unrelated_clauses(self):
        self.assertIsNone(papers.classify_venue({"comment": "CVPR 2025; previous version was oral"}, current_year=2026))
        self.assertIsNone(papers.classify_venue({"comment": "CVPR 2025 not selected as oral"}, current_year=2026))
        self.assertEqual(papers.classify_venue({"comment": "CVPR 2025 (Oral)"}, current_year=2026)["distinction"], "oral")

    def test_malformed_followups_preserve_good_citations(self):
        subject = {"id": "2501.00001", "title": "Subject", "published_at": "2025-01-01T00:00:00Z"}
        result = papers.classify_followups(subject, [None, {"citingPaper": None},
            {"citingPaper": {"title": "Valid", "authors": [None, {}], "publicationDate": "invalid", "year": 2026}}], [])
        self.assertEqual([row["title"] for row in result["真正后续工作"]], ["Valid"])

    def test_radar_caps_candidate_work_and_upstream_batches(self):
        with StorageSandbox():
            candidates = net.ParsedItems(
                {"arxiv_id": f"2601.{i:05d}", "title": f"Candidate {i}", "raw_label": ""} for i in range(610))
            response = net.Response(200, {}, b"radar", Config.radar_url)
            with patch.object(net, "fetch_snapshot", return_value=(response, "snapshot")), \
                    patch.object(papers, "parse_radar_html", return_value=candidates), \
                    patch.object(papers, "_arxiv_query", return_value=[]) as enrich:
                result = papers.refresh_radar()
            self.assertEqual((result["truncated"], result["rejected"], enrich.call_count), (110, 500, 5))


class ApiTests(unittest.TestCase):
    def test_settings_group_queries_only_its_own_persisted_keys(self):
        with StorageSandbox():
            db = storage.hub_db()
            db.execute("INSERT INTO settings VALUES ('internal.followups.1','null',0,?)", (storage.now_iso(),))
            statements = []
            db.set_trace_callback(statements.append)
            self.assertEqual(Settings().get("quota")["warn_pct"], 70)
            read = next(sql for sql in statements if sql.startswith("SELECT"))
            self.assertIn("WHERE key IN", read)
            self.assertNotIn("zotero.", read)
            self.assertNotIn("internal.followups.", read)

    def test_settings_can_repost_read_only_zotero_fields_and_reject_changes(self):
        with patch.dict(os.environ, {"RH_ZOTERO_LIBRARY_ID": "123"}), ServerHarness() as server:
            changes = {"appearance": {"theme": "dark"}, "papers": {"auto_read_count": 0},
                       "quota": {"pause_all_on_exhaustion": False},
                       "zotero": {"library_id": "123", "mode": "webdav", "webdav_url": "https://dav.example",
                                  "webdav_user": "tester", "webdav_password": "private-fixture", "webdav_inbox": "Papers"}}
            response = server.request("PUT", "/api/settings", json_body=changes)
            self.assertEqual(response.status, 200, response.text)
            result = response.json()["settings"]
            self.assertEqual(result["appearance"]["theme"], "dark")
            self.assertFalse(result["quota"]["pause_all_on_exhaustion"])
            self.assertEqual(result["papers"]["auto_read_count"], 0)
            self.assertTrue(result["zotero"]["webdav_password"]["has_value"])
            self.assertNotIn("private-fixture", response.text)
            denied = server.request("PUT", "/api/settings", json_body={
                "appearance": {"theme": "light"}, "zotero": {"library_id": "999"}})
            self.assertEqual(denied.status, 409)
            self.assertEqual(server.request("GET", "/api/settings").json()["settings"]["appearance"]["theme"], "dark")

    def test_malformed_zotero_replies_become_retryable_failures(self):
        cfg = {"library_type": "user", "library_id": "123", "collection_key": ""}
        paper = {"id": "2501.00001", "title": "Test", "authors": [], "venue": "NeurIPS", "venue_year": 2025,
                 "arxiv_url": "https://arxiv.org/abs/2501.00001"}
        for body in (b"[]", b'{"successful":{"0":{"key":42}}}'):
            with patch.object(zotero, "_check_api", return_value=None), \
                    patch.object(zotero, "_api", return_value=net.Response(200, {}, body, "")):
                with self.assertRaises(zotero.ItemFailure) as raised:
                    zotero._save_api(cfg, paper, {"write_token": "deterministic"})
            self.assertEqual(raised.exception.status, 502)

    def test_retry_after_date_supports_longer_zotero_budget(self):
        header = {"Retry-After": format_datetime(datetime.now(timezone.utc) + timedelta(minutes=12), usegmt=True)}
        self.assertEqual(net._retry_delay(header), 30)
        self.assertGreater(net._retry_delay(header, maximum=86400), 710)

    def test_widget_unicode_and_byte_exact_etag_304(self):
        self.assertEqual(widget._seconds("not-a-timestamp"), 0)
        with ServerHarness() as server:
            self.assertEqual(server.request("POST", "/api/ideas", json_body={"title": "研究🔬" * 45}).status, 201)
            first = server.request("GET", "/api/widget?size=large")
            self.assertEqual(first.status, 200)
            self.assertLessEqual(len(first.body), 2048)
            json.loads(first.body.decode("utf-8", errors="strict"))
            self.assertEqual(first.header("ETag"), '"w/' + hashlib.sha1(first.body).hexdigest()[:16] + '"')
            cached = server.request("GET", "/api/widget?size=large", headers={"If-None-Match": first.header("ETag")})
            self.assertEqual((cached.status, cached.body, cached.header("Content-Length")), (304, b"", ""))
