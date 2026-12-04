"""Quota adapters, channel secrets, chat streaming and multi-agent collaboration."""

from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
import unittest
from unittest import mock
from urllib.parse import parse_qs

from tests.helpers import (
    ServerHarness, StorageSandbox, freeze_agents_hud_open, install_exhausted_agent,
    write_fake_cli,
)

from server import agents_hud, assistant, storage


def _write_json(home, name, obj):
    path = home / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj), encoding="utf-8")


def _jwt(claims):
    payload = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=")
    return "header." + payload + ".signature"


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


class MultiProviderAdapterTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.home = Path(directory.name)
        env = mock.patch.dict(os.environ, {}, clear=True)
        env.start()
        self.addCleanup(env.stop)
        online = mock.patch.object(agents_hud.net, "is_offline", return_value=False)
        self.offline = online.start()
        self.addCleanup(online.stop)

    def _gemini_credentials(self, *, expired=False, claims=None):
        _write_json(self.home, ".gemini/settings.json", {"security": {"auth": {"selectedType": "oauth-personal"}}})
        _write_json(self.home, ".gemini/google_accounts.json", {"active": "backup@example.com"})
        credentials = {"access_token": "local-gemini-access-token", "refresh_token": "local-gemini-refresh-token",
                       "expiry_date": 1 if expired else 4_102_444_800_000}
        if claims:
            credentials["id_token"] = _jwt(claims)
        _write_json(self.home, ".gemini/oauth_creds.json", credentials)
        return credentials

    def test_gemini_oauth_parses_three_tiers_and_model_quotas(self):
        credentials = self._gemini_credentials(claims={"email": "researcher@example.org", "hd": "example.org"})
        reset = "2099-01-02T00:00:00Z"
        buckets = [{"modelId": name, "remainingFraction": left, "resetTime": reset}
                   for name, left in (("gemini-2.5-pro", .75), ("gemini-3-pro", .22),
                                      ("gemini-2.5-flash", .51), ("gemini-2.5-flash-lite", .97))]
        with mock.patch.object(agents_hud.net, "fetch_json", side_effect=[
                {"currentTier": {"id": "standard-tier"}, "cloudaicompanionProject": {"id": "managed-project"}},
                {"buckets": buckets},
        ]) as fetch:
            result = agents_hud.GeminiAdapter().fetch(self.home)
        self.assertEqual(result["account_label"], "r***@example.org")
        self.assertEqual(result["hosted_domain"], "example.org")
        self.assertEqual(result["plan_type"], "standard-tier")
        self.assertEqual([(row["kind"], row["label"], row["used_pct"], row["remaining_pct"]) for row in result["windows"]],
                         [("pro_24h", "Pro (24h)", 78., 22.), ("flash_24h", "Flash (24h)", 49., 51.),
                          ("flash_lite_24h", "Flash Lite (24h)", 3., 97.)])
        self.assertEqual(len(result["model_quotas"]), 4)
        self.assertEqual(result["model_quotas"][3], {"model_id": "gemini-2.5-flash-lite", "tier": "flash_lite_24h",
                                                     "used_pct": 3., "remaining_pct": 97., "resets_at": reset})
        load, quota = fetch.call_args_list
        self.assertTrue(load.args[0].endswith(":loadCodeAssist"))
        self.assertEqual(json.loads(load.kwargs["data"]), {"metadata": {
            "ideType": "IDE_UNSPECIFIED", "platform": "PLATFORM_UNSPECIFIED", "pluginType": "GEMINI"}})
        self.assertTrue(quota.args[0].endswith(":retrieveUserQuota"))
        self.assertEqual(json.loads(quota.kwargs["data"]), {"project": "managed-project"})
        for request in (load, quota):
            self.assertEqual(request.kwargs["headers"]["Authorization"], "Bearer " + credentials["access_token"])
            self.assertLessEqual(request.kwargs["timeout"], 6)
            self.assertEqual(request.kwargs["pinned_origin"], request.args[0])
        for value in [*credentials.values(), "researcher@example.org"]:
            self.assertNotIn(str(value), json.dumps(result))

    def test_gemini_refresh_and_fallback_project(self):
        credentials = self._gemini_credentials(expired=True)
        os.environ.update(GEMINI_OAUTH_CLIENT_ID="gemini-client-id", GEMINI_OAUTH_CLIENT_SECRET="gemini-client-secret")
        with mock.patch.object(agents_hud, "detect_cli", return_value=(None, [])), mock.patch.object(
                agents_hud.net, "fetch_json", side_effect=[
                    {"access_token": "renewed-gemini-token"}, {"currentTier": {"id": "free-tier"}},
                    {"projects": [{"projectId": "unrelated"}, {"projectId": "gen-lang-client-123"}]},
                    {"buckets": [{"modelId": "gemini-pro", "remainingFraction": .4}]},
                ]) as fetch:
            result = agents_hud.GeminiAdapter().fetch(self.home)
        refresh, load, projects, quota = fetch.call_args_list
        self.assertEqual(refresh.args[0], "https://oauth2.googleapis.com/token")
        self.assertEqual(parse_qs(refresh.kwargs["data"].decode()), {
            "grant_type": ["refresh_token"], "refresh_token": [credentials["refresh_token"]],
            "client_id": ["gemini-client-id"], "client_secret": ["gemini-client-secret"]})
        self.assertEqual(load.kwargs["headers"]["Authorization"], "Bearer renewed-gemini-token")
        self.assertEqual(projects.kwargs["method"], "GET")
        self.assertEqual(json.loads(quota.kwargs["data"]), {"project": "gen-lang-client-123"})
        self.assertEqual(result["account_label"], "b***@example.com")
        self.assertEqual(result["windows"][0]["used_pct"], 60.)

    def test_gemini_extracts_oauth_client_from_installed_package(self):
        gemini = self.home / "node_modules/@google/gemini-cli/dist/index.js"
        core = self.home / "node_modules/@google/gemini-cli-core/dist/src/code_assist/oauth2.js"
        core.parent.mkdir(parents=True)
        core.write_text("const OAUTH_CLIENT_ID = 'installed-client-id';\n"
                        'const OAUTH_CLIENT_SECRET = "installed-client-secret";\n', encoding="utf-8")
        self.assertEqual(agents_hud.GeminiAdapter._client_credentials(gemini),
                         ("installed-client-id", "installed-client-secret"))

    def test_gemini_reuses_refreshed_access_token_in_memory(self):
        self._gemini_credentials(expired=True)
        os.environ.update(GEMINI_OAUTH_CLIENT_ID="second-client-id", GEMINI_OAUTH_CLIENT_SECRET="second-client-secret")
        adapter = agents_hud.GeminiAdapter()
        with mock.patch.object(agents_hud.net, "fetch_json", side_effect=[
                {"access_token": "cached-gemini-access-token", "expires_in": 3600},
                {"cloudaicompanionProject": "project"}, {"buckets": []},
                {"cloudaicompanionProject": "project"}, {"buckets": []},
        ]) as fetch:
            adapter.fetch(self.home)
            adapter.fetch(self.home)
        self.assertEqual(sum(call.args[0] == adapter.TOKEN_URL for call in fetch.call_args_list), 1)
        self.assertEqual(fetch.call_count, 5)
        saved = json.loads((self.home / ".gemini/oauth_creds.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["access_token"], "local-gemini-access-token")

    def test_gemini_consumer_deprecation_and_offline_detection(self):
        self._gemini_credentials()
        for payload in ({"ineligibleTiers": [{"reasonCode": "UNSUPPORTED_CLIENT"}]},
                        {"error": {"message": "IneligibleTierError: private upstream details"}}):
            with self.subTest(payload=payload), mock.patch.object(agents_hud.net, "fetch_json", return_value=payload) as fetch:
                result = agents_hud.GeminiAdapter().fetch(self.home)
                self.assertEqual(result["error"], agents_hud.GeminiAdapter.DEPRECATED)
                self.assertNotIn("windows", result)
                fetch.assert_called_once()
        self.offline.return_value = True
        with mock.patch.object(agents_hud.net, "fetch_json") as fetch:
            self.assertEqual(agents_hud.GeminiAdapter().fetch(self.home)["auth_route"], "account")
            for auth in ("api-key", "vertex-ai"):
                _write_json(self.home, ".gemini/settings.json", {"security": {"auth": {"selectedType": auth}}})
                self.assertEqual(agents_hud.GeminiAdapter().fetch(self.home)["auth_method"], auth)
            fetch.assert_not_called()

    def test_claude_oauth_usage_windows(self):
        _write_json(self.home, ".claude/.credentials.json", {
            "claudeAiOauth": {"accessToken": "local-claude-access-token", "subscriptionType": "max"}})
        usage = {key: {"utilization": value, "resets_at": "2099-01-01T00:00:00Z"}
                 for key, value in zip(("five_hour", "seven_day", "seven_day_opus", "seven_day_sonnet"), (13, 64, 97, 41))}
        with mock.patch.object(agents_hud.net, "fetch_json", return_value=usage) as fetch:
            result = agents_hud.ClaudeAdapter().fetch(self.home)
        self.assertEqual(fetch.call_args.args, ("https://api.anthropic.com/api/oauth/usage",))
        self.assertEqual(fetch.call_args.kwargs["headers"]["anthropic-beta"], "oauth-2025-04-20")
        self.assertEqual(result["plan_type"], "max")
        self.assertEqual([(w["kind"], w["used_pct"], w["window_minutes"]) for w in result["windows"]],
                         [("session_5h", 13, 300), ("weekly", 64, 10080), ("weekly_opus", 97, 10080),
                          ("weekly_sonnet", 41, 10080)])

    def test_codex_wham_usage_and_credits(self):
        _write_json(self.home, ".codex/auth.json", {
            "tokens": {"access_token": "local-codex-access-token", "account_id": "codex-account"}})
        with mock.patch.object(agents_hud.net, "fetch_json", return_value={"plan_type": "plus", "rate_limit": {
                "primary_window": {"used_percent": 18, "limit_window_seconds": 18000, "reset_at": 4070908800},
                "secondary_window": {"used_percent": 91, "limit_window_seconds": 604800, "reset_after_seconds": 600},
        }, "credits": {"balance": "12.75", "has_credits": True, "unlimited": False}}) as fetch:
            result = agents_hud.CodexAdapter().fetch(self.home)
        self.assertEqual(fetch.call_args.args, ("https://chatgpt.com/backend-api/wham/usage",))
        self.assertEqual(fetch.call_args.kwargs["headers"]["ChatGPT-Account-Id"], "codex-account")
        self.assertEqual(result["plan_type"], "plus")
        self.assertEqual([w["window_minutes"] for w in result["windows"]], [300, 10080])
        self.assertEqual([w["used_pct"] for w in result["windows"]], [18, 91])
        self.assertEqual(result["credits"]["balance"], 12.75)
        self.assertTrue(result["credits"]["has_credits"])
        self.assertFalse(result["credits"]["unlimited"])

    def test_copilot_reads_github_app_credentials_and_quotas(self):
        _write_json(self.home, ".config/github-copilot/apps.json", {
            "elsewhere.example:secret": {"oauth_token": "wrong-github-account-token"},
            "github.com:copilot": {"oauth_token": "local-copilot-app-token"}})
        with mock.patch.object(agents_hud.net, "fetch_json", return_value={
                "copilot_plan": "pro", "quota_reset_date": "2099-02-01",
                "quota_snapshots": {"premium_interactions": {"percent_remaining": 25, "entitlement": 300, "remaining": 75},
                                    "chat": {"entitlement": 50, "remaining": 35},
                                    "completions": {"percent_remaining": 63}},
        }) as fetch:
            result = agents_hud.CopilotAdapter().fetch(self.home)
        self.assertEqual(fetch.call_args.args, ("https://api.github.com/copilot_internal/user",))
        self.assertEqual(fetch.call_args.kwargs["headers"]["Authorization"], "Bearer local-copilot-app-token")
        self.assertEqual(result["plan_type"], "pro")
        self.assertEqual([(w["kind"], w["used_pct"]) for w in result["windows"]],
                         [("premium", 75.), ("chat", 30.), ("completions", 37.)])
        self.assertEqual(result["windows"][0]["remaining"], 75)
        self.assertEqual(result["windows"][0]["window_minutes"], 31 * 1440)

    def test_openrouter_and_kimi_fixed_wallet_endpoints(self):
        with mock.patch.object(agents_hud.net, "fetch_json", side_effect=[
                {"data": {"usage": 2, "limit": 10, "limit_remaining": 8, "is_free_tier": False}},
                {"data": {"available_balance": "8.5", "voucher_balance": "10", "cash_balance": "-1.5"}},
        ]) as fetch:
            router = agents_hud.OpenRouterAdapter().fetch("openrouter-test-token")
            kimi = agents_hud.KimiAdapter().fetch("moonshot-test-token")
        self.assertEqual([call.args[0] for call in fetch.call_args_list], [
            "https://openrouter.ai/api/v1/auth/key", "https://api.moonshot.cn/v1/users/me/balance"])
        self.assertEqual(router["used_pct"], 20)
        self.assertEqual(router["credits"]["limit"], 10)
        self.assertEqual(router["credits"]["usage"], 2)
        self.assertFalse(router["credits"]["is_free_tier"])
        self.assertEqual((kimi["credits"]["balance"], kimi["credits"]["granted"], kimi["credits"]["cash_balance"]),
                         (8.5, 10, -1.5))

    def test_cursor_reports_local_auth_presence_only(self):
        path = self.home / "Library/Application Support/Cursor/User/globalStorage/state.vscdb"
        path.parent.mkdir(parents=True)
        with sqlite3.connect(path) as db:
            db.execute("CREATE TABLE ItemTable(key TEXT, value TEXT)")
            db.execute("INSERT INTO ItemTable VALUES ('cursorAuth/accessToken', 'test-cursor-token')")
        with mock.patch.object(agents_hud.net, "fetch_json") as fetch, mock.patch.object(agents_hud, "run_command") as run:
            self.assertEqual(agents_hud.CursorAdapter().fetch(self.home), {"detected": True, "auth_route": "account"})
            fetch.assert_not_called()
            run.assert_not_called()

    def test_codexbar_bridge_bounded_provider_scope_and_sanitized_projection(self):
        data = [{"provider": "codex", "usage": {"primary": {"usedPercent": 17, "windowMinutes": 300},
                                                "secondary": {"usedPercent": 42}, "accountEmail": "person@example.net"},
                 "credits": {"remaining": 22.5}, "openaiDashboard": {"private_value": "ignored-private-text"}},
                {"provider": "gemini", "usage": {"tertiary": {"usedPercent": 10, "windowMinutes": 1440}}}]
        with mock.patch.object(agents_hud, "run_command", return_value=json.dumps(data)) as run:
            result = agents_hud.CodexBarCLIAdapter().fetch("codex", "/test/codexbar")
            agents_hud.CodexBarCLIAdapter().fetch("cursor", "/test/codexbar")
            self.offline.return_value = True
            agents_hud.CodexBarCLIAdapter().fetch("gemini", "/test/codexbar")
        run.assert_called_once()
        self.assertEqual(run.call_args.args, (["/test/codexbar", "usage", "--json", "--provider", "codex", "--source", "oauth"], 8))
        self.assertEqual(result["account_label"], "p***@example.net")
        self.assertEqual(result["credits"]["balance"], 22.5)
        self.assertNotIn("ignored-private-text", json.dumps(result))
        self.assertEqual(agents_hud.CodexBarCLIAdapter.parse(data)["gemini"]["windows"][0]["kind"], "flash_lite_24h")

    def test_pace_calculation_and_remaining(self):
        now = datetime(2099, 1, 1, tzinfo=timezone.utc)
        baseline = {"kind": "session_5h", "window_minutes": 300, "reset_label": None}
        for hours, used, expected, delta, status in (
                (2, 80, 60, 20, "projected_exhaust"), (5, 20, 0, 20, "ahead"),
                (1, 50, 80, -30, "behind"), (2, 60, 60, 0, "on_track"),
                (-1, 90, 100, -10, "on_track")):
            with self.subTest(status=status):
                window = dict(baseline, used_pct=used, resets_at=storage.iso_utc(now + timedelta(hours=hours)))
                paced = agents_hud._pace(window, now)
                self.assertEqual((paced["pace_pct"], paced["pace_delta_pct"], paced["pace_status"]), (expected, delta, status))
                self.assertEqual(paced["remaining_pct"], 100 - used)
        window = agents_hud._pace(dict(baseline, used_pct=114, resets_at=None), now)
        self.assertIsNone(window["pace_status"])
        self.assertEqual(window["remaining_pct"], 0.)


class ProviderApiTests(unittest.TestCase):
    def test_catalog_demo_and_display_mode_validation(self):
        with ServerHarness(demo=True, access_token="quota-access-token") as server:
            response = server.get("/api/agents/providers")
            self.assertEqual(response.status, 200, response.text)
            self.assertEqual(server.get("/api/agents/providers", auth=False).status, 401)
            catalog = response.json()
            ids = [row["agent_id"] for row in catalog["items"]]
            self.assertEqual(ids, ["claude_code", "codex", "antigravity", "deepseek_harness", "gemini", "copilot",
                                   "cursor", "openrouter", "kimi"])
            self.assertIsInstance(catalog["codexbar_cli_available"], bool)
            gemini = catalog["items"][4]
            self.assertEqual(gemini["short_mark"], "GM")
            self.assertTrue(gemini["enabled"] and gemini["detected"])
            self.assertEqual(server.get("/api/agents").json()["display_mode"], "used")
            self.assertEqual(server.put("/api/settings", {"quota": {"display_mode": "left"}}).status, 400)
            self.assertEqual(server.put("/api/settings", {"quota": {"display_mode": "remaining"},
                                                           "agents": {"cursor": {"enabled": False}}}).status, 200)
            snapshot = server.get("/api/agents").json()
            self.assertEqual(snapshot["display_mode"], "remaining")
            self.assertEqual(snapshot["summary"]["enabled_providers"], 8)
            self.assertEqual(snapshot["summary"]["total_providers"], 9)
            items = {row["agent_id"]: row for row in snapshot["items"]}
            self.assertIsNotNone(items["gemini"]["windows"][0]["pace_pct"])
            self.assertEqual(len(items["gemini"]["model_quotas"]), 3)
            self.assertEqual(items["copilot"]["windows"][0]["kind"], "premium")
            self.assertFalse(items["cursor"]["enabled"])

    def test_targeted_refresh_scopes_wallet_and_retains_other_providers(self):
        with mock.patch.dict(os.environ, {"MOONSHOT_API_KEY": ""}), ServerHarness(offline=False) as server:
            create = server.post("/api/channels", {"id": "moonshot", "agent_id": "kimi", "kind": "relay", "protocol": "openai",
                                                   "label": "Moonshot API", "base_url": "https://api.moonshot.cn/v1",
                                                   "api_key": "private-moonshot-channel-key"})
            self.assertEqual(create.status, 201, create.text)
            install_exhausted_agent()
            with mock.patch.object(agents_hud.shutil, "which", return_value=None), mock.patch.object(
                    agents_hud.net, "fetch_json", return_value={"data": {"available_balance": 8}}) as fetch:
                response = server.post("/api/agents/refresh", {"agent_id": "kimi"})
                self.assertEqual(response.status, 200, response.text)
                fetch.assert_called_once()
                self.assertEqual(fetch.call_args.args, ("https://api.moonshot.cn/v1/users/me/balance",))
                self.assertEqual(fetch.call_args.kwargs["headers"]["Authorization"], "Bearer private-moonshot-channel-key")
                self.assertEqual(server.post("/api/agents/refresh", {"agent_id": "missing"}).status, 400)
            rows = {row["agent_id"]: row for row in response.json()["items"]}
            self.assertEqual(rows["kimi"]["credits"]["balance"], 8)
            self.assertEqual(rows["kimi"]["status"], "ok")
            catalog = server.get("/api/agents/providers").json()["items"]
            self.assertTrue(next(row["detected"] for row in catalog if row["agent_id"] == "kimi"))
            self.assertEqual(rows["codex"]["status"], "exhausted")
            self.assertNotIn("private-moonshot-channel-key", response.text)

    def test_probe_errors_and_public_responses_omit_secrets(self):
        credentials = {"access_token": "error-gemini-access-token", "refresh_token": "error-gemini-refresh-token",
                       "id_token": _jwt({"email": "private-name@example.net"})}
        env = {key: "test-secret-" + key for key in ("OPENROUTER_API_KEY", "MOONSHOT_API_KEY", "GITHUB_TOKEN", "GH_TOKEN",
                                                     "GEMINI_OAUTH_CLIENT_ID", "GEMINI_OAUTH_CLIENT_SECRET", "GEMINI_API_KEY")}
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(Path, "home", return_value=Path(folder)), \
                mock.patch.dict(os.environ, {"GEMINI_API_KEY": ""}), mock.patch.object(agents_hud.shutil, "which", return_value=None):
            home = Path(folder)
            _write_json(home, ".gemini/settings.json", {"security": {"auth": {"selectedType": "oauth-personal"}}})
            _write_json(home, ".gemini/oauth_creds.json", credentials)
            with ServerHarness(offline=False) as server, mock.patch.dict(os.environ, env), mock.patch.object(
                    agents_hud.net, "fetch_json", side_effect=OSError(json.dumps(credentials))), mock.patch.object(
                        agents_hud.LOG, "warning") as log:
                response = server.post("/api/agents/refresh", {"agent_id": "gemini"})
                self.assertEqual(response.status, 200, response.text)
                log.assert_not_called()
                for result in (response, server.get("/api/agents/providers"), server.get("/api/agents/gemini"),
                               server.get("/api/settings"), server.get("/api/channels"),
                               server.post("/api/agents/refresh", {"agent_id": credentials["access_token"]})):
                    for secret in [*credentials.values(), *env.values(), "private-name@example.net"]:
                        self.assertNotIn(secret, result.text)
                gemini = next(row for row in response.json()["items"] if row["agent_id"] == "gemini")
                self.assertIsNotNone(gemini["error"] or response.json()["last_error"])
                self.assertEqual(assistant.OFFICIAL["gemini"][1], "gemini")

    def test_gemini_assistant_uses_sandbox_and_registers_official_channel(self):
        with tempfile.TemporaryDirectory() as folder:
            binary = Path(folder) / "gemini"
            binary.write_text("#!/bin/sh\nprintf '%s\\n' \"$@\"\n", encoding="utf-8")
            binary.chmod(0o755)
            with mock.patch.dict(os.environ, {"RH_GEMINI_BIN": str(binary), "GEMINI_API_KEY": "test-official-gemini-key"}), \
                    ServerHarness(offline=False) as server:
                freeze_agents_hud_open()
                channels = server.get("/api/channels").json()["items"]
                registered = {row["id"]: row for row in channels}
                self.assertEqual(registered["gemini-official"]["agent_id"], "gemini")
                self.assertEqual(registered["gemini-cli"]["agent_id"], "gemini")
                reply = assistant.complete("gemini-cli", [{"role": "user", "content": "test prompt"}])
                self.assertEqual(reply["text"].splitlines(), ["--approval-mode", "plan", "--sandbox", "--prompt=USER:", "test prompt"])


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
