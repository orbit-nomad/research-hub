"""Quota adapters, channel secrets, chat streaming and multi-agent collaboration."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest import mock

from tests.helpers import (
    ServerHarness, StorageSandbox, freeze_agents_hud_open, install_exhausted_agent,
    write_fake_cli,
)

from server import agents_hud, assistant, storage


class AgentAdapterTests(unittest.TestCase):
    def test_orca_envelope_parses_windows_and_masks_emails(self):
        document = {
            "ok": True,
            "result": {
                "claude": {
                    "systemDefault": {"hasAuth": True, "email": "hunter@gmail.com"},
                    "activeAccountId": "a1",
                    "accounts": [{"id": "a1", "email": "hunter@gmail.com"}],
                },
                "codex": {"systemDefault": {"hasAuth": True, "email": "codex@example.com"}},
                "antigravity": {
                    "agyInstalled": True, "chatAgyVersion": "2.1",
                    "currentAccount": {"email": "bob@example.com"},
                },
                "rateLimits": {
                    "claude": {
                        "session": {"usedPercent": 42, "windowMinutes": 300,
                                    "resetsAt": 1760000000000, "resetDescription": "4:10 AM"},
                        "weekly": {"usedPercent": 71, "windowMinutes": 10080},
                    },
                    "codex": {"session": {"usedPercent": 81}},
                    "antigravityAccounts": [{
                        "email": "bob@example.com",
                        "rateLimits": {"session": {"usedPercent": 28}},
                    }],
                },
            },
        }
        parsed = agents_hud.OrcaAdapter.parse(document)
        self.assertIn("claude_code", parsed)
        self.assertEqual([w["kind"] for w in parsed["claude_code"]["windows"]],
                         ["session_5h", "weekly"])
        self.assertEqual(parsed["claude_code"]["windows"][0]["used_pct"], 42)
        self.assertEqual(parsed["claude_code"]["account_label"], "h***@gmail.com")
        self.assertEqual(parsed["codex"]["windows"][0]["used_pct"], 81)
        self.assertEqual(parsed["antigravity"]["windows"][0]["used_pct"], 28)
        self.assertTrue(parsed["antigravity"]["detected"])
        self.assertTrue(parsed["claude_code"]["windows"][0]["resets_at"].endswith("Z"))

    def test_codex_session_jsonl_fallback_limits(self):
        with tempfile.TemporaryDirectory() as home:
            path = Path(home) / "sessions" / "2026" / "12" / "01" / "s.jsonl"
            path.parent.mkdir(parents=True)
            event = {
                "timestamp": "2026-12-01T00:00:00Z",
                "payload": {"rate_limits": {
                    "primary": {"used_percent": 81, "window_minutes": 300, "resets_in_seconds": 3600},
                    "secondary": {"used_percent": 40, "window_minutes": 10080},
                }},
            }
            path.write_text(json.dumps(event) + "\n", encoding="utf-8")
            windows, checked = agents_hud.LocalFilesAdapter.codex_limits(Path(home))
            self.assertEqual([w["kind"] for w in windows], ["session_5h", "weekly"])
            self.assertEqual(windows[0]["used_pct"], 81)
            self.assertEqual(windows[0]["reset_label"], None)
            self.assertIsNotNone(checked)

    def test_local_cli_detection_finds_fake_executable(self):
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / "claude"
            executable.write_text("#!/bin/sh\necho 1.2.3\n", encoding="utf-8")
            executable.chmod(0o755)
            with StorageSandbox():
                with mock.patch.dict(os.environ, {"PATH": directory + os.pathsep + os.environ.get("PATH", "")}):
                    found, argv = agents_hud.detect_cli("claude_code")
                self.assertEqual(found, str(executable))
                self.assertEqual(argv[0], "claude")

    def test_official_and_custom_balance_parsing(self):
        deepseek = {
            "kind": "official_api", "protocol": "deepseek", "balance_style": "deepseek",
            "base_url": None, "api_key": "secret",
        }
        with mock.patch.object(agents_hud.net, "fetch_json", return_value={
                "is_available": True,
                "balance_infos": [{"currency": "CNY", "total_balance": "38.2",
                                   "granted_balance": "0", "topped_up_balance": "38.2"}]}):
            result = agents_hud.OfficialBalanceAdapter().fetch(deepseek)
        self.assertEqual(result["balance"]["amount"], 38.2)
        self.assertEqual(result["balance"]["currency"], "CNY")
        self.assertFalse(result["exhausted"])

        with mock.patch.object(agents_hud.net, "fetch_json", return_value={
                "is_available": False, "balance_infos": [{"total_balance": "0"}]}):
            result = agents_hud.OfficialBalanceAdapter().fetch(deepseek)
        self.assertTrue(result["exhausted"])

        seen = []

        def fake_fetch(url, *, headers=None, **kwargs):
            seen.append((url, dict(headers or {})))
            return {"data": {"balance": 5, "currency": "USD"}}

        custom = {
            "kind": "relay", "protocol": "openai", "balance_style": "custom_json",
            "base_url": "https://relay.example.com/v1", "api_key": "secret",
            "balance_url": "https://other.example.com/balance", "balance_path": "data.balance",
        }
        with mock.patch.object(agents_hud.net, "fetch_json", side_effect=fake_fetch):
            result = agents_hud.OfficialBalanceAdapter().fetch(custom)
        self.assertEqual(result["balance"]["amount"], 5)
        self.assertNotIn("Authorization", seen[0][1])


class AssistantChatTests(unittest.TestCase):
    def setUp(self):
        self.harness = ServerHarness(offline=False)
        self.addCleanup(self.harness.close)
        freeze_agents_hud_open()
        self.fake = write_fake_cli(self.harness.data_dir, output="FAKE-REPLY")
        self.channel_id = "fake-codex"
        response = self.harness.post("/api/channels", {
            "id": self.channel_id, "agent_id": "codex", "kind": "local_cli",
            "label": "Fake Codex", "protocol": "cli",
        })
        self.assertEqual(response.status, 201, response.text)
        self.harness.set_setting("agents.codex.cli_argv", [sys.executable, str(self.fake)])
        self.session = self.harness.post("/api/assistant/sessions", {
            "title": "test", "channel_id": self.channel_id,
        }).json()["session"]

    def _send(self, text="ping"):
        return self.harness.post(
            "/api/assistant/sessions/%s/messages" % self.session["id"],
            {"content": text, "channel_id": self.channel_id, "include_paper_context": False},
        )

    def test_single_agent_chat_poll_cursor_and_sse(self):
        response = self._send("ping")
        self.assertEqual(response.status, 202, response.text)
        payload = response.json()
        self.assertEqual(payload["assistant_message"]["status"], "pending")
        self.assertEqual(payload["poll_url"],
                         "/api/assistant/messages/%s" % payload["assistant_message"]["id"])
        message_id = payload["assistant_message"]["id"]

        self.harness.wait_until(
            lambda: self.harness.get("/api/assistant/messages/" + message_id).json()["message"]["status"]
            not in ("pending", "streaming"), message="chat completion")
        poll = self.harness.get("/api/assistant/messages/%s?after_seq=-1" % message_id).json()
        self.assertEqual(poll["message"]["status"], "done")
        self.assertIn("FAKE-REPLY", poll["message"]["content"])
        self.assertTrue(any("FAKE-REPLY" in chunk["text"] for chunk in poll["chunks"]))
        self.assertGreaterEqual(poll["next_seq"], 0)

        second = self.harness.get(
            "/api/assistant/messages/%s?after_seq=%s" % (message_id, poll["next_seq"])).json()
        self.assertEqual(second["chunks"], [])
        self.assertFalse(second["reset"])

        stream = self.harness.get("/api/assistant/messages/%s/stream" % message_id)
        self.assertEqual(stream.status, 200)
        self.assertIn("text/event-stream", stream.header("Content-Type"))
        self.assertIn("event: done", stream.text)
        self.assertIn("FAKE-REPLY", stream.text)

        # A pruned buffer must produce an authoritative reset snapshot.
        assistant._forget(message_id)
        reset = self.harness.get("/api/assistant/messages/%s/stream" % message_id)
        self.assertIn("event: reset", reset.text)
        self.assertIn("FAKE-REPLY", reset.text)

    def test_chat_busy_conflict(self):
        db = self.harness.db()
        now = storage.now_iso()
        with storage.tx(db):
            db.execute(
                "INSERT INTO assistant_messages(id,session_id,position,role,content,status,created_at)"
                " VALUES(?,?,?,'assistant','','pending',?)",
                ("pendingbusy" + "0" * 20, self.session["id"], 99, now))
        response = self._send("should conflict")
        self.assertEqual(response.status, 409, response.text)
        self.assertEqual(response.json()["error"]["code"], "chat_busy")

    def test_channel_crud_masks_secret_and_preserves_it(self):
        secret = "sk-test-secret-1234567890"
        created = self.harness.post("/api/channels", {
            "id": "relay-secret", "agent_id": "custom", "kind": "relay",
            "label": "Relay", "protocol": "openai",
            "base_url": "https://relay.example.com/v1", "api_key": secret,
        })
        self.assertEqual(created.status, 201, created.text)
        body = created.json()
        self.assertNotIn("api_key", body)
        self.assertTrue(body["has_api_key"])
        self.assertEqual(body["api_key_masked"], secret[:4] + "…" + secret[-4:])
        self.assertNotIn(secret, created.text)

        listed = self.harness.get("/api/channels")
        self.assertNotIn(secret, listed.text)
        patched = self.harness.patch("/api/channels/relay-secret", {"label": "Relay 2"})
        self.assertEqual(patched.status, 200, patched.text)
        self.assertEqual(patched.json()["label"], "Relay 2")
        self.assertTrue(patched.json()["has_api_key"])
        self.assertNotIn(secret, patched.text)

        self.assertEqual(self.harness.delete("/api/channels/relay-secret").status, 204)
        self.assertEqual(self.harness.get("/api/channels/relay-secret").status, 405)
        self.assertNotIn("relay-secret", [c["id"] for c in self.harness.get("/api/channels").json()["items"]])
        # local_cli must be a registered agent using the CLI protocol.
        bad = self.harness.post("/api/channels", {
            "id": "bad-local", "agent_id": "custom", "kind": "local_cli",
            "label": "Bad", "protocol": "cli",
        })
        self.assertEqual(bad.status, 400, bad.text)

    def test_quota_exhaustion_gate_returns_409(self):
        install_exhausted_agent("codex", used=100)
        response = self._send("blocked")
        self.assertEqual(response.status, 409, response.text)
        error = response.json()["error"]
        self.assertEqual(error["code"], "agent_quota_exhausted")
        self.assertEqual(error["details"]["agent_id"], "codex")
        self.assertEqual(error["details"]["status"], "exhausted")


class CollaborationTests(unittest.TestCase):
    def setUp(self):
        self.harness = ServerHarness(offline=False)
        self.addCleanup(self.harness.close)
        freeze_agents_hud_open()
        # Keep local CLI detection deterministic even on a machine with no
        # Claude/Codex installation; the actual driver is patched per test.
        for agent in ("codex", "claude_code"):
            self.harness.set_setting("agents.%s.cli_argv" % agent, [sys.executable])
        for channel_id, agent in (("fake-planner", "codex"), ("fake-critic", "claude_code")):
            response = self.harness.post("/api/channels", {
                "id": channel_id, "agent_id": agent, "kind": "local_cli",
                "label": channel_id, "protocol": "cli",
            })
            self.assertEqual(response.status, 201, response.text)

    def _create(self, mode):
        participants = [
            {"agent_id": "codex", "channel_id": "fake-planner", "role": "planner", "stage": 0},
            {"agent_id": "claude_code", "channel_id": "fake-critic", "role": "critic",
             "stage": 0 if mode == "parallel" else 1},
        ]
        response = self.harness.post("/api/collab/runs", {
            "goal": "stress-test the hypothesis", "mode": mode,
            "participants": participants, "synthesizer_channel_id": "fake-planner",
        })
        return response

    def _wait_terminal(self, run_id):
        def ready():
            payload = self.harness.get("/api/collab/runs/" + run_id).json()
            return payload if payload["status"] not in ("queued", "running") else None
        return self.harness.wait_until(ready, message="collab terminal state")

    def test_parallel_and_staged_collaboration(self):
        seen = []

        def fake_stream(channel_id, messages, timeout=600, **kwargs):
            seen.append((channel_id, messages))
            yield "[%s] response" % channel_id

        with mock.patch.object(assistant, "stream", side_effect=fake_stream):
            parallel = self._create("parallel")
            self.assertEqual(parallel.status, 202, parallel.text)
            run = self._wait_terminal(parallel.json()["run"]["id"])
            self.assertEqual(run["status"], "succeeded")
            self.assertEqual(len(run["turns"]), 3)
            self.assertTrue(all(turn["status"] == "done" for turn in run["turns"]))
            self.assertIsNotNone(run["synthesis"])
            self.assertEqual(run["plan"]["stages"][0][0]["channel_id"], "fake-planner")

            staged = self._create("staged")
            self.assertEqual(staged.status, 202, staged.text)
            run = self._wait_terminal(staged.json()["run"]["id"])
            self.assertEqual(run["status"], "succeeded")
            self.assertEqual([turn["stage"] for turn in run["turns"]], [0, 1, 2])
            self.assertTrue(all(turn["status"] == "done" for turn in run["turns"]))
            handoff_prompts = [messages for channel, messages in seen if channel == "fake-critic"]
            self.assertTrue(handoff_prompts)
            self.assertIn("Prior turns", handoff_prompts[-1][-1]["content"])
            self.assertIn("[fake-planner] response", handoff_prompts[-1][-1]["content"])

    def test_custom_relay_channel_can_join_collaboration(self):
        response = self.harness.post("/api/channels", {
            "id": "custom-relay", "agent_id": "custom", "kind": "relay",
            "label": "Custom Relay", "protocol": "openai",
            "base_url": "https://relay.example.com/v1",
        })
        self.assertEqual(response.status, 201, response.text)

        def fake_stream(channel_id, messages, timeout=600, **kwargs):
            yield "[%s] custom response" % channel_id

        with mock.patch.object(assistant, "stream", side_effect=fake_stream):
            created = self.harness.post("/api/collab/runs", {
                "goal": "custom relay review", "mode": "parallel",
                "participants": [{"agent_id": "custom", "channel_id": "custom-relay",
                                  "role": "critic", "stage": 0}],
                "synthesizer_channel_id": "custom-relay",
            })
            self.assertEqual(created.status, 202, created.text)
            final = self._wait_terminal(created.json()["run"]["id"])
        self.assertEqual(final["status"], "succeeded")
        self.assertEqual(final["turns"][0]["agent_id"], "custom")

    def test_pause_on_exhausted_agent_and_resume_with_skip(self):
        def blocking_stream(channel_id, messages, timeout=600, **kwargs):
            if channel_id == "fake-critic":
                raise storage.APIError(
                    409, "agent_quota_exhausted", "Model quota is exhausted",
                    {"agent_id": "claude_code", "status": "exhausted", "resets_at": None})
            yield "[fake-planner] response"

        with mock.patch.object(assistant, "stream", side_effect=blocking_stream):
            created = self._create("parallel")
            self.assertEqual(created.status, 202, created.text)
            run = self._wait_terminal(created.json()["run"]["id"])
        self.assertEqual(run["status"], "paused")
        self.assertTrue(run["pause_reason"].startswith("quota_exhausted:"))
        statuses = {turn["role"]: turn["status"] for turn in run["turns"]}
        # Parallel workers race: the planner may finish or may still be
        # pending when the critic trips the gate.  The critic must pause.
        self.assertIn(statuses["planner"], ("done", "pending"))
        self.assertEqual(statuses["critic"], "paused")
        self.assertEqual(statuses["synthesizer"], "pending")

        def normal_stream(channel_id, messages, timeout=600, **kwargs):
            yield "[%s] recovered" % channel_id

        with mock.patch.object(assistant, "stream", side_effect=normal_stream):
            resumed = self.harness.post(
                "/api/collab/runs/%s/resume" % run["id"], {"skip_agents": ["claude_code"]})
            self.assertEqual(resumed.status, 202, resumed.text)
            final = self._wait_terminal(run["id"])
        self.assertEqual(final["status"], "succeeded")
        statuses = {turn["role"]: turn["status"] for turn in final["turns"]}
        self.assertEqual(statuses["planner"], "done")
        self.assertEqual(statuses["critic"], "skipped")
        self.assertEqual(statuses["synthesizer"], "done")
        self.assertEqual(final["synthesis"], "[fake-planner] recovered")


if __name__ == "__main__":
    unittest.main()
