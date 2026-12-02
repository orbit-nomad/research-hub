"""Quota metadata and durable delivery tests. No provider credentials or network needed."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import ai_quota as q


class QuotaTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        patches = [
            patch.dict(os.environ, {"RESEARCH_HUB_DATA_DIR": self.temp.name}),
            patch.object(q, "now", return_value=datetime(2026, 1, 1, tzinfo=timezone.utc)),
        ]
        self.clock = patches[-1].start()
        self.addCleanup(patches[-1].stop)
        patches[0].start()
        self.addCleanup(patches[0].stop)
        self.send = Mock()
        module = types.SimpleNamespace(providers=lambda: [
            {"id": "openai", "label": "OpenAI API", "model": "test", "configured": True}
        ], generate=self.send)
        modules = patch.dict(sys.modules, {"ai_providers": module})
        modules.start()
        self.addCleanup(modules.stop)

    def view(self):
        return q.snapshot()["providers"][0]

    def test_snapshot_keeps_quota_reads_read_only(self):
        with q.connection() as writer:
            writer.execute("BEGIN IMMEDIATE")
            item = self.view()
            self.assertEqual(item["schedule"], {
                "auto_hi": True, "next_reset_at": None, "interval_hours": None,
            })
            self.assertIsNone(item["last_ping"])
            self.assertEqual(writer.execute("SELECT COUNT(*) FROM quotas").fetchone()[0], 0)

    def test_snapshot_scopes_observations_and_selects_latest_reset(self):
        import ai_providers

        ai_providers.providers = lambda: [
            {"id": "openai", "account_id": "active", "configured": True}
        ]
        q.observe("openai", {"X-Ratelimit-Remaining-Requests": "6", "X-Ratelimit-Limit-Requests": "10"})
        q.observe("openai", {"X-Ratelimit-Remaining-Requests": "3", "X-Ratelimit-Limit-Requests": "10"},
                  account_id="active")
        with q.connection() as db:
            db.executemany("INSERT INTO resets VALUES(?,?,?,?,?)", [
                ("openai:active", "2025-12-29T00:00:00Z", "manual", "failed", "2025-12-30T00:00:00Z"),
                ("openai:active", "2025-12-30T00:00:00Z", "manual", "sent", "2025-12-31T00:00:00Z"),
                ("openai", "2025-12-31T00:00:00Z", "manual", "failed", "2026-01-01T00:00:00Z"),
            ])
        item = self.view()
        self.assertEqual(item["windows"][0]["remaining"], 3)
        self.assertEqual(item["last_ping"]["status"], "sent")
        self.clock.return_value += timedelta(hours=2)
        self.assertEqual(self.view()["status"], "stale")

    def test_unknown_and_nonexhausted_do_not_send(self):
        q.observe("openai", {"Retry-After": "5"}, 429)
        self.assertEqual(self.view()["status"], "unknown")
        q.observe("openai", {"X-Ratelimit-Remaining-Requests": "5", "X-Ratelimit-Limit-Requests": "8",
                             "X-Ratelimit-Reset-Requests": "2m30s"})
        self.assertEqual(self.view()["windows"][0]["used_percent"], 37.5)
        self.assertIsNone(self.view()["next_ping_at"])
        q.tick()
        self.send.assert_not_called()

    def test_one_hi_concurrently_and_on_restart(self):
        headers = {"x-ratelimit-remaining-requests": "0", "x-ratelimit-reset-requests": "1s"}
        q.observe("openai", headers)
        self.clock.return_value += timedelta(seconds=2)
        self.send.side_effect = lambda *a: q.observe("openai", headers)
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda _: q.tick(), range(4)))
        self.send.assert_called_once_with("openai", [{"role":"user", "content":"hi"}])
        self.assertEqual(self.view()["last_ping"]["status"], "sent")
        self.clock.return_value += timedelta(minutes=1)
        q.tick()
        self.assertIsNone(self.view()["next_ping_at"])
        self.assertEqual(self.send.call_count, 1)

    def test_manual_schedule_skips_backlog_and_records_ambiguous_failure(self):
        q.configure("openai", auto_hi=True, next_reset_at="2025-12-30T00:00:00Z", interval_hours=24)
        self.send.side_effect = TimeoutError
        q.tick()
        q.tick()
        self.assertEqual(self.send.call_count, 1)
        item = self.view()
        self.assertEqual(item["schedule"]["next_reset_at"], "2026-01-02T00:00:00Z")
        self.assertEqual(item["last_ping"]["status"], "failed")
        q.configure("openai", auto_hi=False)
        self.assertIsNone(self.view()["next_ping_at"])

    def test_read_only_codex_protocol(self):
        fake = Path(self.temp.name) / "codex"
        fake.write_text("""#!/usr/bin/env python3
import sys,json
def read(): return json.loads(sys.stdin.readline())
assert sys.argv[1:] == ['app-server']
assert read()['method'] == 'initialize'
print(json.dumps({'id':1, 'result':{'userAgent':'test'}}),flush=True)
assert read()['method'] == 'initialized'
assert read()['method'] == 'account/rateLimits/read'
print(json.dumps({'id':2,'result':{'rateLimits':{'primary':{'usedPercent':100,'resetsAt':1800000000}}}}),flush=True)
""")
        fake.chmod(0o700)
        headers = q._codex_headers(str(fake))
        self.assertEqual(headers, {"x-hub-quota-primary-used-percent": 100, "x-hub-quota-primary-reset": 1800000000})

    def test_claude_read_only_protocol(self):
        import ai_providers

        fake = Path(self.temp.name) / "claude"
        fake.write_text("""#!/usr/bin/env python3
import json,sys
req = json.loads(sys.stdin.readline())
assert req['type'] == 'control_request' and req['request']['subtype'] == 'get_usage'
print(json.dumps({'type':'control_response','response':{'request_id':req['request_id'],'response':{
    'rate_limits_available':True,'rate_limits':{
        'five_hour':{'utilization':79.2,'resets_at':'2026-01-01T05:00:00Z'},
        'seven_day_opus':{'utilization':100,'resets_at':'2026-01-07T00:00:00Z'}
    }}}}),flush=True)
""")
        fake.chmod(0o700)
        ai_providers._cli_env = os.environ.copy
        ai_providers.providers = lambda: [{'id': 'claude-cli', 'label': 'Claude', 'configured': True}]
        headers = q._claude_headers(str(fake))
        q.observe('claude-cli', headers)
        item = self.view()
        self.assertEqual([79.2, 100], [w['used_percent'] for w in item['windows']])
        self.assertIsNone(item['next_ping_at'])

    def test_reset_dates_require_timezone(self):
        with self.assertRaises(ValueError):
            q.configure("openai", auto_hi=True, next_reset_at="2026-01-02T00:00:00")
        with self.assertRaises(ValueError):
            q.configure("openai", auto_hi=True, interval_hours=2)


if __name__ == "__main__":
    unittest.main()
