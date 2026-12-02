"""Verify provider wire formats with local fixtures; no credentials or external calls."""
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

from scripts import ai_providers as ai
from scripts import ai_quota


PROMPT = [{"role": "user", "content": "分析这条记录 @local"}]
URL = "https://example.org/paper"
OPENAI = {
    "status": "completed", "model": "reported-model", "usage": {"input_tokens": 12},
    "output": [
        {"type": "web_search_call", "status": "completed", "action": {
            "sources": [{"url": URL, "title": "paper"}, {"url": "javascript:alert(1)"}]}},
        {"type": "message", "content": [{"type": "output_text", "text": "answer",
            "annotations": [{"type": "url_citation", "url": URL, "title": "paper"}]}]},
    ],
}
GEMINI = {
    "modelVersion": "reported-model", "usageMetadata": {"promptTokenCount": 9},
    "candidates": [{"finishReason": "STOP", "content": {"parts": [
        {"thought": True, "text": "private reasoning"}, {"text": "answer"}]},
        "groundingMetadata": {"groundingChunks": [{"web": {"uri": URL, "title": "paper"}}]}}],
}
ANTHROPIC = {
    "model": "reported-model", "stop_reason": "end_turn", "usage": {"output_tokens": 3},
    "content": [{"type": "web_search_tool_result", "content": [
        {"type": "web_search_result", "url": URL, "title": "paper"}]},
        {"type": "text", "text": "answer", "citations": [
            {"type": "web_search_result_location", "url": URL, "title": "paper"}]}],
}


class ProviderTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        env = patch.dict(os.environ, {
            "RESEARCH_HUB_DATA_DIR": self.temp.name, "OPENAI_API_KEY": "fixture-secret",
            "GEMINI_API_KEY": "fixture-secret", "ANTHROPIC_API_KEY": "fixture-secret",
            "COMPATIBLE_API_KEY": "fixture-secret", "COMPATIBLE_MODEL": "local-model",
            "COMPATIBLE_BASE_URL": "http://127.0.0.1:8765/v1",
        })
        env.start()
        self.addCleanup(env.stop)

    def native(self, provider, data, **kwargs):
        reply = MagicMock()
        reply.status = 200
        reply.read.return_value = json.dumps(data).encode()
        reply.headers = {"X-RateLimit-Limit-Requests": "20", "x-ratelimit-remaining-requests": "17",
                         "Set-Cookie": "private-session", "Authorization": "secret"}
        with patch.object(ai, "build_opener") as opener:
            opener.return_value.open.return_value.__enter__.return_value = reply
            result = ai.generate(provider, PROMPT, **kwargs)
            request = opener.return_value.open.call_args.args[0]
        return result, request

    def test_native_api_contracts_and_sources(self):
        cases = [
            ("openai", OPENAI, "/v1/responses", "web_search"),
            ("gemini", GEMINI, ":generateContent", "google_search"),
            ("anthropic", ANTHROPIC, "/v1/messages", "web_search"),
        ]
        for pid, response, endpoint, tool in cases:
            with self.subTest(pid=pid):
                result, request = self.native(pid, response, search=True, system="system instruction")
                self.assertTrue(request.full_url.endswith(endpoint))
                payload = json.loads(request.data)
                self.assertIn(tool, json.dumps(payload["tools"]))
                self.assertIn("system instruction", json.dumps(payload))
                self.assertEqual(result["model"], "reported-model")
                self.assertEqual(result["text"], "answer")
                self.assertEqual([s["url"] for s in result["sources"]], [URL])
                self.assertTrue(result["usage"])
                self.assertNotIn("fixture-secret", request.full_url)
                self.assertNotIn("fixture-secret", json.dumps(ai.providers()))
                self.assertNotIn("private-session", json.dumps(result))
                self.assertEqual(set(result["quota"]["headers"]), {
                    "x-ratelimit-limit-requests", "x-ratelimit-remaining-requests"})

    def test_research_requires_evidence_on_native_channels(self):
        cases = [
            ("openai", {**OPENAI, "output": OPENAI["output"][1:]}),
            ("gemini", {"candidates": [{"finishReason": "STOP",
                "content": {"parts": [{"text": "found https://example.org/paper"}]}}]}),
            ("anthropic", {**ANTHROPIC, "content": [{"type": "text", "text": "found a paper"}]}),
        ]
        for pid, reply in cases:
            with self.subTest(pid=pid), self.assertRaises(ai.ProviderError):
                self.native(pid, reply, search=True)

    def test_compatible_transport_and_429_recorded_once(self):
        data = {"model": "reported-model", "choices": [
            {"message": {"content": "answer"}, "finish_reason": "stop"}], "usage": {"total_tokens": 4}}
        result, request = self.native("compatible", data, system="system instruction")
        self.assertEqual(request.full_url, os.environ["COMPATIBLE_BASE_URL"] + "/chat/completions")
        self.assertEqual(json.loads(request.data)["messages"][0]["role"], "system")
        self.assertEqual(result["text"], "answer")
        with patch.object(ai, "build_opener") as opener:
            opener.return_value.open.side_effect = HTTPError(URL, 429, "rate limited", {
                "X-RateLimit-Limit-Requests": "20", "X-RateLimit-Remaining-Requests": "0",
                "X-RateLimit-Reset-Requests": "6m", "Set-Cookie": "private-session",
            }, io.BytesIO(b"fixture-secret"))
            with self.assertRaises(ai.ProviderError) as ctx:
                ai.generate("compatible", PROMPT)
        self.assertEqual(ctx.exception.status, 429)
        self.assertNotIn("fixture-secret", str(ctx.exception))
        with ai_quota.connection() as db:
            saved = db.execute("SELECT windows FROM quotas WHERE provider='compatible'").fetchone()
        self.assertEqual(json.loads(saved["windows"])[0]["remaining"], 0)
        self.assertNotIn("private-session", saved["windows"])

    def test_all_cli_parsers_keep_backend_keys_out_of_child(self):
        events = [
            {"type": "item.completed", "item": {"type": "agent_message", "text": "answer"}},
            {"type": "turn.completed", "usage": {"output_tokens": 2}, "rate_limits": {
                "primary": {"used_percent": 35, "resets_at": 1893456000}}},
        ]
        samples = {
            "codex-cli": "\n".join(map(json.dumps, events)),
            "gemini-cli": json.dumps({"response": "answer", "stats": {"models": {}}}),
            "claude-cli": json.dumps({"result": "answer", "is_error": False,
                                     "usage": {"output_tokens": 2}, "modelUsage": {"claude-test": {}}}),
        }
        for pid, stdout in samples.items():
            with self.subTest(pid=pid), patch.object(ai.shutil, "which", return_value="/mock/cli"), \
                    patch.object(ai.subprocess, "Popen") as popen:
                child = popen.return_value.__enter__.return_value
                child.returncode = 0
                child.communicate.return_value = (stdout.encode(), b"")
                result = ai.generate(pid, PROMPT)
                args = popen.call_args.args[0]
                child_env = popen.call_args.kwargs["env"]
                self.assertNotIn("OPENAI_API_KEY", child_env)
                self.assertNotIn("RESEARCH_HUB_PASSWORD", child_env)
                self.assertFalse(Path(popen.call_args.kwargs["cwd"]).exists())
                self.assertNotIn(PROMPT[0]["content"], args)
                self.assertEqual(json.loads(child.communicate.call_args.args[0])["messages"], PROMPT)
                self.assertEqual(result["text"], "answer")
                if pid == "codex-cli":
                    self.assertIn("read-only", args)
                    self.assertEqual(result["quota"]["headers"]["x-hub-quota-primary-used-percent"], "35")
                elif pid == "claude-cli":
                    self.assertEqual(args[args.index("--tools") + 1], "")
                    self.assertEqual(result["model"], "claude-test")
                else:
                    self.assertIn("GEMINI_CLI_SYSTEM_SETTINGS_PATH", child_env)

    def test_scholarly_evidence_distinguishes_related_and_citing(self):
        crossref = {"message": {"items": [{"title": ["Similar title"], "URL": URL, "abstract": "context"}]}}
        citing = {"data": [{"citingPaper": {"title": "Later work", "url": URL + "/later"}}]}
        with patch.object(ai, "build_opener") as opener:
            opener.return_value.open.return_value.__enter__.return_value.read.side_effect = [
                json.dumps(crossref).encode(), json.dumps(citing).encode()]
            context, sources = ai._research_context({"id": "2610.01742", "title": "Motion"})
        self.assertEqual([s["url"] for s in sources], [URL, URL + "/later"])
        self.assertNotEqual(sources[0]["kind"], sources[1]["kind"])
        self.assertIn("Later work", context)

    def test_fallback_fails_without_indexed_sources(self):
        with patch.object(ai, "build_opener") as opener:
            opener.return_value.open.side_effect = OSError("offline")
            with self.assertRaises(ai.ProviderError):
                ai.generate("compatible", PROMPT, research={"id": "2610.01742", "title": "Motion"}, search=True)


if __name__ == "__main__":
    unittest.main()
