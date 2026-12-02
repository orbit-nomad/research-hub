"""Integration boundary between daily paper processing and shared model settings."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.ideas import list_ideas
from scripts.papers import refresh


class PaperProviderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.paper = json.loads((refresh.HERE / "seed.json").read_text())["items"][0]

    def test_provider_receives_full_text_and_live_search_request(self):
        content = ("paper content\n" * 100) + "\fAppendix evidence at end of PDF."

        def extract(*args, cwd, **kwargs):
            (cwd / "paper.txt").write_text(content)

        response = {
            "text": self.paper["summary"], "provider": "gemini-cli",
            "model": "configured-test-model", "sources": [{"url": self.paper["url"]}],
        }
        with patch.object(refresh, "get", return_value=b"%PDF mock"), \
             patch.object(refresh.subprocess, "run", side_effect=extract), \
             patch.object(refresh, "paper_provider", return_value="gemini-cli"), \
             patch.object(refresh.ai_providers, "generate", return_value=response) as call:
            record = refresh.generate(self.paper)
        args, kwargs = call.call_args
        self.assertEqual(args[0], "gemini-cli")
        self.assertTrue(args[1][0]["content"].endswith(content))
        self.assertTrue(kwargs["search"])
        self.assertEqual(kwargs["research"], {"title": self.paper["title"], "id": self.paper["id"]})
        self.assertIn("## 13.", kwargs["system"])
        self.assertEqual(record["summaryModel"], response["model"])
        self.assertEqual(record["summarySources"], response["sources"])

    def test_failure_retries_and_preserves_model_after_switch(self):
        output = {"summary": self.paper["summary"], "summaryProvider": "anthropic",
                  "summaryModel": "configured-test-model", "summarySources": []}

        def discover(today, cache, previous, limit):
            summary = previous.get("research-paper", {}).get("summary", "")
            return [dict(self.paper, id="research-paper", summary=summary,
                         summaryStatus="ready" if summary else "pending")], []

        with tempfile.TemporaryDirectory() as temp, patch.object(refresh, "discover", discover):
            data = Path(temp)
            result = data / "papers.json"
            with patch.object(refresh, "generate", side_effect=RuntimeError("检索未完成")):
                self.assertEqual(refresh.run(data, discover_only=False), 1)
            self.assertEqual(json.loads(result.read_text())["items"][0]["summaryStatus"], "error")
            with patch.object(refresh, "generate", return_value=output) as call:
                self.assertEqual(refresh.run(data, discover_only=False), 0)
                call.assert_called_once()
            with patch.object(refresh, "generate") as unused:
                self.assertEqual(refresh.run(data, discover_only=False), 0)
                unused.assert_not_called()
            record = json.loads(result.read_text())["items"][0]
            self.assertEqual(record["summaryProvider"], "anthropic")
            self.assertEqual([idea["id"] for idea in list_ideas(data)], ["research-paper"])
            self.assertEqual(record["summaryStatus"], "ready")
            self.assertNotIn("summaryError", record)


if __name__ == "__main__":
    unittest.main()
