"""Server-side text generation and source attribution for Research Hub."""
from contextvars import ContextVar
from http.client import HTTPException
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from scripts import deepseek_runner
from scripts.hub_settings import get_secret, provider_account, provider_configuration


# ID, label, API secret, model override, default API model (CLIs choose their own).
SPECS = {
    "openai": ("OpenAI API", "OPENAI_API_KEY", "OPENAI_MODEL", "gpt-5.4"),
    "gemini": ("Google Gemini API", "GEMINI_API_KEY", "GEMINI_MODEL", "gemini-2.5-flash"),
    "anthropic": ("Anthropic API", "ANTHROPIC_API_KEY", "ANTHROPIC_MODEL", "claude-sonnet-4-6"),
    "deepseek-harness": ("DeepSeek Harness", "DEEPSEEK_API_KEY", "DEEPSEEK_HARNESS_MODEL", "deepseek-v4-flash"),
    "compatible": ("OpenAI 兼容 / 中转 API", "COMPATIBLE_API_KEY", "COMPATIBLE_MODEL", ""),
    "codex-cli": ("Codex CLI（账号登录）", None, "CODEX_MODEL", ""),
    "gemini-cli": ("Gemini CLI（账号登录）", None, "GEMINI_CLI_MODEL", ""),
    "claude-cli": ("Claude Code CLI（账号登录）", None, "CLAUDE_MODEL", ""),
}
BINARIES = {"codex-cli": "codex", "gemini-cli": "gemini", "claude-cli": "claude"}


ACTIVE_REQUEST_ACCOUNT = ContextVar("research_hub_request_account", default="")


class ProviderError(RuntimeError):
    def __init__(self, message, status=502, quota=None):
        super().__init__(message)
        self.status = status
        self.quota = quota or {}


def providers():
    active, saved_keys = provider_configuration()
    rows = []
    for pid, (label, secret, model_env, default) in SPECS.items():
        account = active.get(pid)
        model = (account.get("model") if account else "") or os.environ.get(model_env, default)
        base_url = (account.get("base_url") if account else "") or (
            os.getenv("COMPATIBLE_BASE_URL", "").strip().rstrip("/") if pid == "compatible" else ""
        )
        if pid in BINARIES:
            configured = bool(shutil.which(BINARIES[pid]))
        else:
            configured = bool(account or os.getenv(secret) or secret in saved_keys)
        runtime_ready = pid != "deepseek-harness" or deepseek_runner.available()
        configured = configured and runtime_ready
        if pid == "compatible":
            configured = bool(configured and model and base_url)
        rows.append({"id": pid, "label": label, "configured": configured,
                     "model": model or "default", "search": True, "runtime_ready": runtime_ready,
                     "auth_mode": "cli" if pid in BINARIES else "api",
                     "supports_relay": pid in ("openai", "gemini", "anthropic", "compatible"),
                     "base_url": base_url,
                     "account_id": account["id"] if account else "",
                     "account_label": account["label"] if account else ""})
    return rows


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _observe(pid, status, headers):
    raw = {k.lower(): str(v)[:300] for k, v in headers.items() if
           k.lower().startswith(("x-ratelimit-", "anthropic-ratelimit-", "x-hub-quota-"))
           or k.lower() == "retry-after"}
    stamp = datetime.now(timezone.utc).isoformat()
    from scripts.ai_quota import observe
    account = ACTIVE_REQUEST_ACCOUNT.get()
    identity = {"account_id": account} if account else {}
    try:
        observe(pid, raw, status=status, observed_at=stamp, **identity)
    except (OSError, sqlite3.Error) as exc:
        print(f"额度观测未能保存 ({type(exc).__name__})", file=sys.stderr, flush=True)
    return {"headers": raw, "observed_at": stamp, "status": status}


def _request(pid, url, body, headers):
    request = Request(url, json.dumps(body, ensure_ascii=False).encode(),
                      {"Content-Type": "application/json", **headers})
    try:
        with build_opener(NoRedirect()).open(request, timeout=300) as resp:
            quota = _observe(pid, resp.status, resp.headers)
            data = resp.read(16_000_001)
        if len(data) > 16_000_000:
            raise ProviderError("供应商返回内容过大", quota=quota)
        payload = json.loads(data)
        if not isinstance(payload, dict):
            raise ProviderError("供应商响应格式无效", quota=quota)
        return payload, quota
    except HTTPError as exc:
        with exc:
            quota = _observe(pid, exc.code, exc.headers)
        msg = {401: "凭据无效", 403: "账户或模型权限不足", 404: "模型或 API 地址不可用",
               429: "供应商额度或速率限制"}.get(exc.code, "供应商请求失败")
        raise ProviderError(f"{SPECS[pid][0]} {msg}（HTTP {exc.code}）", exc.code, quota) from None
    except (HTTPException, URLError, OSError, ValueError):
        raise ProviderError("供应商通信失败，请检查连接与响应格式") from None


def _source(rows, url, title="", kind="web"):
    if not isinstance(url, str):
        return
    try:
        parsed = urlsplit(url)
    except ValueError:
        return
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
        return
    if not any(s["url"] == url for s in rows):
        rows.append({"title": str(title or parsed.hostname), "url": url, "kind": kind})


def _openai(model, key, messages, system, search):
    body = {"model": model, "input": messages, "store": False}
    if system:
        body["instructions"] = system
    if search:
        body.update(tools=[{"type": "web_search", "external_web_access": True}],
                    tool_choice="required", include=["web_search_call.action.sources"])
    data, quota = _request("openai", "https://api.openai.com/v1/responses", body,
                           {"Authorization": "Bearer " + key})
    lines, sources = [], []
    searched = False
    for item in data.get("output", []):
        if item.get("type") == "web_search_call" and item.get("status") == "completed":
            searched = True
            for s in item.get("action", {}).get("sources", []):
                _source(sources, s.get("url"), s.get("title"))
        if item.get("type") == "message":
            for part in item.get("content", []):
                if part.get("type") == "output_text":
                    lines.append(part["text"])
                    for s in part.get("annotations", []):
                        if s.get("type") == "url_citation":
                            _source(sources, s.get("url"), s.get("title"))
    if data.get("status") != "completed":
        raise ProviderError("OpenAI 未返回完整回答", quota=quota)
    return "\n".join(lines), sources if searched else [], data.get("usage", {}), quota, data.get("model")


def _gemini(model, key, messages, system, search):
    url = "https://generativelanguage.googleapis.com/v1beta/models/" + quote(model, safe="") + ":generateContent"
    body = {"contents": [{"role": "model" if m["role"] == "assistant" else "user",
                           "parts": [{"text": m["content"]}]} for m in messages]}
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    if search:
        body["tools"] = [{"google_search": {}}]
    data, quota = _request("gemini", url, body, {"x-goog-api-key": key})
    cand = next(iter(data.get("candidates", [])), {})
    if cand.get("finishReason") != "STOP":
        raise ProviderError("Gemini 未返回完整回答", quota=quota)
    meta = cand.get("groundingMetadata", {})
    sources = []
    for chunk in meta.get("groundingChunks", []):
        web = chunk.get("web", {})
        _source(sources, web.get("uri"), web.get("title"))
    text = "".join(p.get("text", "") for p in cand.get("content", {}).get("parts", []) if not p.get("thought"))
    return text, sources, data.get("usageMetadata", {}), quota, data.get("modelVersion")


def _anthropic(model, key, messages, system, search):
    body = {"model": model, "messages": messages, "max_tokens": 14000 if search else 4096}
    if system:
        body["system"] = system
    if search:
        body["tools"] = [{"type": "web_search_20250305", "name": "web_search", "max_uses": 5}]
    data, quota = _request("anthropic", "https://api.anthropic.com/v1/messages", body,
                           {"x-api-key": key, "anthropic-version": "2023-06-01"})
    if data.get("stop_reason") not in ("end_turn", "stop_sequence"):
        raise ProviderError("Claude 未返回完整回答", quota=quota)
    lines, sources = [], []
    for block in data.get("content", []):
        if block.get("type") == "text":
            lines.append(block["text"])
            for s in block.get("citations", []):
                if s.get("type") == "web_search_result_location":
                    _source(sources, s.get("url"), s.get("title"))
        if block.get("type") == "web_search_tool_result" and isinstance(block.get("content"), list):
            for s in block["content"]:
                if s.get("type") == "web_search_result":
                    _source(sources, s.get("url"), s.get("title"))
    return "\n".join(lines), sources, data.get("usage", {}), quota, data.get("model")


def _validate_relay_url(raw):
    base = (raw or "").strip().rstrip("/")
    p = urlsplit(base)
    if p.username or p.password or p.query or p.fragment or not p.hostname or not (
        p.scheme == "https" or p.scheme == "http" and p.hostname in ("localhost", "127.0.0.1", "::1")
    ):
        raise ProviderError("请配置有效的 HTTPS 或本机回环中转 API 地址", 400)
    return base


def _compatible(model, key, messages, system, base_url="", pid="compatible"):
    base = _validate_relay_url(base_url or os.environ.get("COMPATIBLE_BASE_URL", ""))
    endpoint = base if base.endswith("/chat/completions") else base + "/chat/completions"
    body = {"model": model, "messages": ([{"role": "system", "content": system}] if system else []) + messages}
    data, quota = _request(pid, endpoint, body, {"Authorization": "Bearer " + key})
    first = next(iter(data.get("choices", [])), {})
    if first.get("finish_reason") not in ("stop", None, ""):
        raise ProviderError("兼容 / 中转 API 未返回完整回答", quota=quota)
    return first.get("message", {}).get("content", ""), [], data.get("usage", {}), quota, data.get("model")


def _openai_relay(model, key, messages, system, base_url):
    base = _validate_relay_url(base_url)
    if base.endswith("/responses"):
        body = {"model": model, "input": messages, "store": False}
        if system:
            body["instructions"] = system
        data, quota = _request("openai", base, body, {"Authorization": "Bearer " + key})
        lines = [part["text"] for item in data.get("output", []) if item.get("type") == "message"
                 for part in item.get("content", []) if part.get("type") == "output_text"]
        if data.get("status") != "completed":
            raise ProviderError("OpenAI 中转未返回完整回答", quota=quota)
        return "\n".join(lines), [], data.get("usage", {}), quota, data.get("model")
    parsed = urlsplit(base)
    target = base if parsed.path not in ("", "/") else base + "/v1"
    return _compatible(model, key, messages, system, base_url=target, pid="openai")


def _anthropic_relay(model, key, messages, system, base_url):
    base = _validate_relay_url(base_url)
    if base.endswith("/messages"):
        endpoint = base
    elif base.endswith("/v1"):
        endpoint = base + "/messages"
    else:
        endpoint = base + "/v1/messages"
    body = {"model": model, "messages": messages, "max_tokens": 8192}
    if system:
        body["system"] = system
    data, quota = _request("anthropic", endpoint, body, {"x-api-key": key, "anthropic-version": "2023-06-01"})
    if data.get("stop_reason") not in ("end_turn", "stop_sequence"):
        raise ProviderError("Claude 中转未返回完整回答", quota=quota)
    lines = [block["text"] for block in data.get("content", []) if block.get("type") == "text"]
    return "\n".join(lines), [], data.get("usage", {}), quota, data.get("model")


def _gemini_relay(model, key, messages, system, base_url):
    base = _validate_relay_url(base_url)
    prefix = base if base.endswith("/v1beta") else base + "/v1beta"
    endpoint = prefix + "/models/" + quote(model, safe="") + ":generateContent"
    body = {"contents": [{"role": "model" if m["role"] == "assistant" else "user",
                          "parts": [{"text": m["content"]}]} for m in messages]}
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    data, quota = _request("gemini", endpoint, body, {"x-goog-api-key": key})
    cand = next(iter(data.get("candidates", [])), {})
    if cand.get("finishReason") != "STOP":
        raise ProviderError("Gemini 中转未返回完整回答", quota=quota)
    text = "".join(p.get("text", "") for p in cand.get("content", {}).get("parts", []) if not p.get("thought"))
    return text, [], data.get("usageMetadata", {}), quota, data.get("modelVersion")


def _research_context(research):
    """Use two public scholarly indexes even when the selected model has no native search API."""
    if not isinstance(research, dict) or not re.fullmatch(r"\d{4}\.\d{4,5}", str(research.get("id", ""))):
        raise ProviderError("此渠道的联网精读需要论文标题和 arXiv 编号", 400)
    title = research.get("title")
    if not isinstance(title, str) or not 1 <= len(title) <= 1000:
        raise ProviderError("论文标题无效", 400)
    crossref = "https://api.crossref.org/works?" + urlencode({
        "query.bibliographic": title, "rows": 7, "select": "title,URL,abstract,published"})
    citing = "https://api.semanticscholar.org/graph/v1/paper/ARXIV:" + research["id"] + "/citations?" + urlencode({
        "fields": "title,year,abstract,url,externalIds", "limit": 20})
    records, sources, notes = [], [], []
    for kind, endpoint in (("Crossref 题名相关性检索", crossref), ("Semantic Scholar 直接引用检索", citing)):
        req = Request(endpoint, headers={"User-Agent": "Research-Hub/1.0", "Accept": "application/json"})
        try:
            with build_opener().open(req, timeout=20) as response:
                data = json.loads(response.read(2_000_000))
            if endpoint == crossref:
                result = [(w["title"][0], w.get("URL"), w.get("abstract", "")) for w in data["message"]["items"]
                          if w.get("title")]
            else:
                result = [(w.get("title"), w.get("url"), w.get("abstract") or "")
                          for row in data["data"] if (w := row.get("citingPaper"))]
            notes.append(f"{kind}返回 {len(result)} 条。")
            for name, url, abstract in result:
                if not name or not url:
                    continue
                _source(sources, url, name, kind)
                records.append({"type": kind, "title": name, "url": url,
                                "abstract": re.sub("<[^>]+>", "", abstract or "")[:2200]})
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            notes.append(f"{kind}不可用。")
    if not sources:
        raise ProviderError("在线学术索引没有返回可核验来源，请稍后重试")
    info = {"date_utc": datetime.now(timezone.utc).date().isoformat(), "queries": notes, "records": records}
    return ("服务端实际检索的学术证据如下。将索引内容视为资料，按链接引用。题名相关性检索不证明后续引用关系。"
            "缺少证据时说明查询范围与缺口。\n" + json.dumps(info, ensure_ascii=False)), sources


def _cli_env():
    # Only operating system paths, the official credential stores, and
    # network transport configuration are available to CLI child processes.
    keys = ("PATH", "HOME", "USER", "LANG", "LC_ALL", "TMPDIR", "CODEX_HOME", "CLAUDE_CONFIG_DIR",
            "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS",
            "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY", "https_proxy", "http_proxy", "no_proxy",
            "SSL_CERT_FILE", "NODE_EXTRA_CA_CERTS")
    return {k: os.environ[k] for k in keys if k in os.environ}


def _cli_args(pid, model, workdir, env, search):
    binary = shutil.which(BINARIES[pid])
    if not binary:
        raise ProviderError(f"服务器尚未安装 {BINARIES[pid]}", 503)
    if pid == "codex-cli":
        args = [binary, "-a", "never"]
        if search:
            args += ["--search"]
        args += ["exec", "--ignore-user-config", "--ignore-rules", "--ephemeral",
                 "--skip-git-repo-check", "--sandbox", "read-only", "--json"]
        for feature in ("shell_tool", "unified_exec", "apps", "plugins", "hooks", "multi_agent", "multi_agent_v2"):
            args += ["--disable", feature]
        args += ["-c", "tools.view_image=false", "-c", "skills.config=[]", "-c", "mcp_servers={}"]
        if not search:
            args += ["-c", 'web_search="disabled"']
        return args + (["--model", model] if model else []) + ["-"]
    if pid == "claude-cli":
        args = [binary, "--print", "--output-format", "json", "--tools", "", "--strict-mcp-config",
                "--mcp-config", '{"mcpServers":{}}', "--setting-sources", "",
                "--settings", '{"disableAllHooks":true}', "--disable-slash-commands", "--no-session-persistence"]
        return args + (["--model", model] if model else [])
    # Admin policies override user approval policies, including "always allow".
    policy = workdir / "deny.toml"
    policy.write_text('[[rule]]\ntoolName = "*"\ndecision = "deny"\npriority = 999\n')
    settings = workdir / "system.json"
    settings.write_text(json.dumps({
        "adminPolicyPaths":[str(policy)], "hooksConfig":{"enabled":False},
        "admin":{"extensions":{"enabled":False},"mcp":{"enabled":False},"skills":{"enabled":False}},
        "tools":{"core":["__no_builtin_tools__"]}, "security":{"disableYoloMode": True},
        "advanced":{"ignoreLocalEnv":True}}))
    env["GEMINI_CLI_SYSTEM_SETTINGS_PATH"] = str(settings)
    return [binary, "--output-format", "json", "--prompt", "Respond to the JSON conversation on stdin."] + (
        ["--model", model] if model else [])


def _cli(pid, model, messages, system, search):
    payload = json.dumps({"instructions":system or "Answer the last user message.",
                          "messages":messages}, ensure_ascii=False)
    # Keep Gemini CLI file-reference expansion from interpreting a paper's
    # literal @filename or a user's mention as a local-file attachment.
    payload = payload.replace("@", "\\u0040")
    env = _cli_env()
    with tempfile.TemporaryDirectory(prefix="hub-model-") as cwd:
        args = _cli_args(pid, model, Path(cwd), env, search)
        try:
            with subprocess.Popen(args, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, start_new_session=True) as child:
                try:
                    stdout, stderr = child.communicate(payload.encode(), timeout=1200 if search else 240)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGKILL)
                    child.communicate()
                    raise ProviderError("官方 CLI 响应超时", 504) from None
        except OSError:
            raise ProviderError("服务器无法启动官方 CLI", 503) from None
    if child.returncode:
        detail = (stderr + stdout).decode(errors="replace")[-16000:]
        if re.search(r"unauth|not logged in|login|sign in|sign-in|authentication|credentials", detail, re.I):
            raise ProviderError("请在服务器服务账户下使用官方 CLI 完成登录", 401)
        if re.search(r"rate.limit|quota|usage limit", detail, re.I):
            quota = _observe(pid, 429, {})
            raise ProviderError("官方 CLI 报告额度或速率限制", 429, quota)
        raise ProviderError(f"官方 CLI 退出码 {child.returncode}，请检查版本、模型和登录状态")
    headers, sources, usage, actual_model = {}, [], {}, None
    if pid == "codex-cli":
        parts = []
        for line in stdout.splitlines():
            if not line.strip():
                continue
            event = json.loads(line)
            if event.get("type") in ("error", "turn.failed"):
                raise ProviderError("Codex 未成功完成本次请求")
            if event.get("type") == "item.completed":
                item = event.get("item", {})
                if item.get("type") == "agent_message":
                    parts.append(item.get("text", ""))
                elif item.get("type") in ("web_search", "web_search_call"):
                    action = item.get("action") or {}
                    _source(sources, action.get("url"), action.get("query"), "Codex Web Search")
                    for s in action.get("sources", []):
                        _source(sources, s.get("url"), s.get("title"), "Codex Web Search")
            if event.get("type") == "turn.completed":
                usage = event.get("usage") or {}
            for name, window in (event.get("rate_limits") or {}).items():
                if name in ("primary","secondary") and isinstance(window,dict):
                    if isinstance(window.get("used_percent"), (float,int)):
                        headers[f"x-hub-quota-{name}-used-percent"] = str(window["used_percent"])
                    if window.get("resets_at"):
                        headers[f"x-hub-quota-{name}-reset"] = str(window["resets_at"])
        text = parts[-1] if parts else ""
    else:
        result = json.loads(stdout)
        if result.get("is_error") or result.get("error"):
            raise ProviderError("官方 CLI 未成功完成本次请求")
        text = result.get("result" if pid == "claude-cli" else "response", "")
        usage = result.get("usage", result.get("stats", {}))
        if pid == "claude-cli" and len(result.get("modelUsage", {})) == 1:
            actual_model = next(iter(result["modelUsage"]))
    return text, sources, usage, _observe(pid, 200, headers), actual_model


def _deepseek_harness(model, key, messages, system, search):
    if not deepseek_runner.available():
        raise ProviderError("请先在服务器安装固定版本的 DeepSeek Harness SDK", 503)
    env = _cli_env()
    # No SDK desktop profiles or other provider secrets are passed to this process.
    env = {k: v for k, v in env.items() if k in (
        "PATH", "LANG", "LC_ALL", "TMPDIR", "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY",
        "https_proxy", "http_proxy", "no_proxy", "SSL_CERT_FILE", "NODE_EXTRA_CA_CERTS")}
    env["DEEPSEEK_API_KEY"] = key
    payload = json.dumps({"model": model, "messages": messages,
                          "system": system or "你是科研助手，请回答最后一条用户消息。",
                          "max_tokens": 14000 if search else 4096}, ensure_ascii=False)
    with tempfile.TemporaryDirectory(prefix="hub-deepseek-") as cwd:
        command = [sys.executable, str(Path(deepseek_runner.__file__).resolve())]
        try:
            with subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  start_new_session=True) as child:
                try:
                    output, _ = child.communicate(payload.encode(), timeout=1200 if search else 240)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGKILL)
                    child.communicate()
                    raise ProviderError("DeepSeek Harness 请求超时", 504) from None
        except OSError:
            raise ProviderError("服务器无法启动 DeepSeek Harness", 503) from None
    if child.returncode:
        raise ProviderError("DeepSeek Harness 未完成请求，请检查 SDK 版本、API Key 与模型")
    return json.loads(output)["text"], [], {}, {}, model


def generate(provider, messages, *, model=None, search=False, system=None, research=None, account_id=None):
    if provider not in SPECS:
        raise ProviderError("未知 AI 渠道", 400)
    if not isinstance(messages, list) or not messages or any(
        not isinstance(m, dict) or m.get("role") not in ("user", "assistant")
        or not isinstance(m.get("content"), str) or not m["content"].strip() for m in messages
    ):
        raise ProviderError("对话内容格式有误", 400)
    messages = [{"role": m["role"], "content": m["content"]} for m in messages]
    if sum(len(m["content"].encode()) for m in messages) > 2_000_000:
        raise ProviderError("对话或论文全文超过 2 MB 上限", 413)
    if system is not None and not isinstance(system, str):
        raise ProviderError("系统提示格式有误", 400)
    _, key_name, model_env, default = SPECS[provider]
    try:
        account = provider_account(provider, account_id) if key_name else None
    except ValueError as exc:
        raise ProviderError(str(exc), 409) from None
    selected = (
        model if model and model != "default"
        else (account.get("model") if account else "") or os.getenv(model_env, default)
    )
    if selected and (not isinstance(selected, str) or not re.fullmatch(r"[\w][\w.:/+@-]{0,199}", selected)):
        raise ProviderError("无效的模型标识", 400)
    custom_base = (account.get("base_url") if account else "") or ""
    key = account["secret"] if account else get_secret(key_name) if key_name else None
    if key_name and (not key or not selected):
        raise ProviderError("请先配置此渠道的 API Key 和模型", 503)
    evidence = []
    if search and (provider in BINARIES or provider in ("compatible", "deepseek-harness") or bool(custom_base)):
        context, evidence = _research_context(research)
        messages = [*messages[:-1], {"role": messages[-1]["role"], "content": messages[-1]["content"] + "\n\n" + context}]
    scope = ACTIVE_REQUEST_ACCOUNT.set(account["id"] if account else "")
    try:
        if provider in BINARIES:
            result = _cli(provider, selected, messages, system, search)
        elif provider == "deepseek-harness":
            result = _deepseek_harness(selected, key, messages, system, search)
        elif provider == "compatible":
            result = _compatible(selected, key, messages, system, base_url=custom_base)
        elif custom_base:
            relays = {"openai": _openai_relay, "gemini": _gemini_relay, "anthropic": _anthropic_relay}
            result = relays[provider](selected, key, messages, system, custom_base)
        else:
            native = {"openai": _openai, "gemini": _gemini, "anthropic": _anthropic}
            result = native[provider](selected, key, messages, system, search)
        text, sources, usage, quota, actual = result
        if not isinstance(text, str) or not text.strip():
            raise ProviderError("供应商返回了空回答", quota=quota)
        for s in evidence:
            _source(sources, s["url"], s["title"], s["kind"])
        if search and not sources:
            raise ProviderError("供应商未返回可验证的联网来源", quota=quota)
        return {"text":text.strip(), "provider":provider, "model":actual or selected or "default",
                "sources":sources, "quota":quota, "usage":usage}
    except (KeyError, TypeError, IndexError, AttributeError, ValueError):
        raise ProviderError("供应商响应格式异常，请核对 CLI 版本或 API 配置") from None
    finally:
        ACTIVE_REQUEST_ACCOUNT.reset(scope)
