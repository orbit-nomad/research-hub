# AI 助手与论文模型

桌面和 iPhone 连接同一个 Research Hub 服务时，共享服务端的渠道设置、对话和论文精读。助手里选择的渠道用于当前对话；精读渠道单独设置，默认使用 Codex CLI。切换精读渠道后，新论文与失败的任务使用新配置；已有精读从缓存读取。

## 使用 API 密钥

在已认证的工作台打开 AI 助手，选择 API 渠道并保存密钥。也可以把下表的变量写入运行服务的环境。使用仓库中的 systemd 用户服务时，环境文件为 `~/.config/research-hub/server.env`，修改后运行 `systemctl --user restart research-hub`。

| 渠道 ID | 密钥变量 | 服务端模型变量 | 默认模型 |
| --- | --- | --- | --- |
| `openai` | `OPENAI_API_KEY` | `OPENAI_MODEL` | `gpt-5.4` |
| `gemini` | `GEMINI_API_KEY` | `GEMINI_MODEL` | `gemini-2.5-flash` |
| `anthropic` | `ANTHROPIC_API_KEY` | `ANTHROPIC_MODEL` | `claude-sonnet-4-6` |
| `compatible` | `COMPATIBLE_API_KEY` | `COMPATIBLE_MODEL` | 按端点填写 |

兼容渠道还需要 `COMPATIBLE_BASE_URL`，例如 `https://gateway.example.com/v1`。服务端会在这个地址后添加 `/chat/completions`。兼容端点需支持 Chat Completions 文本请求与 Bearer 鉴权；本机服务可使用 HTTP 回环地址。模型名称须与该账户当前可调用的模型相符。

环境变量优先。网页录入的密钥保存在服务端数据目录中的 `assistant.sqlite3`，新建文件权限为 `0600`；密钥以明文存入 SQLite。对外部署请使用 HTTPS、工作台身份验证和权限受限的数据备份。设置查询向客户端返回渠道名称、模型和配置状态。

## 使用已登录的官方客户端

在运行 Research Hub 的同一个系统账户下安装并登录。使服务进程的 `PATH` 包含相应的可执行文件；使用 systemd 时，交互式 shell 配置的 PATH 可能与服务不同。首次认证使用供应商提供的登录流程，之后工作台在临时目录中通过标准输入向官方 CLI 传递对话或论文全文。

| 渠道 ID | 首次登录 | 可选的模型变量 |
| --- | --- | --- |
| `codex-cli` | 运行 `codex login`，使用官方 ChatGPT 登录流程 | `CODEX_MODEL` |
| `gemini-cli` | 运行 `gemini`，选择 Google 账号登录并完成授权 | `GEMINI_CLI_MODEL` |
| `claude-cli` | 运行 `claude auth login`，按该账户适用的 Claude 登录流程授权 | `CLAUDE_MODEL` |

三个 CLI 渠道省略模型变量时使用客户端默认模型。渠道可用性会检查服务能否找到可执行文件；登录是否有效由实际请求确认。服务端使用无交互模式。Codex 使用只读沙箱并关闭 shell、插件和外部工具；Gemini 启用工具拒绝策略；Claude Code 启用空工具列表。CLI 版本需支持仓库使用的非交互和权限参数。若出现登录或版本错误，请以相同的服务账户检查登录状态、模型权限与客户端版本。[Codex](https://developers.openai.com/codex/noninteractive/) · [Gemini CLI](https://geminicli.com/docs/cli/headless/) · [Claude Code](https://code.claude.com/docs/en/cli-reference)

## 数据、检索和额度

普通对话把近期消息发送到所选服务；从某篇论文打开助手时，还会发送该论文的题目、链接和现有精读。生成新精读时，服务端用 Poppler 提取 arXiv PDF 全文，然后提交元数据、全文和十三节提示词；稿件需要能够提取足够的文字，消息正文合计上限为 2 MB。模型自身的上下文长度和账户额度仍由供应商决定。[论文筛选与生成](../scripts/papers/README.md)

- OpenAI、Gemini 和 Anthropic API 精读会请求供应商自带的网页搜索。代码从已执行的搜索、引用或 grounding 字段提取网页来源；没有可核验来源的精读会进入失败重试流程。[OpenAI Web Search](https://developers.openai.com/api/docs/guides/tools-web-search) · [Google Search Grounding](https://ai.google.dev/gemini-api/docs/google-search) · [Anthropic Web Search](https://platform.claude.com/docs/en/agents-and-tools/tool-use/web-search-tool)
- CLI 和兼容端点精读由服务端按题名查询 Crossref，并按 arXiv 编号查询 Semantic Scholar 的直接引用论文。生成器会收到查询日期、各检索的状态、题名、可用摘要和原始链接。Codex CLI 精读另启用其自身的网页搜索。Crossref 的相关结果用于寻找邻近工作；直接引用关系要由引用记录或原文确认。[Crossref REST API](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) · [Semantic Scholar Academic Graph API](https://api.semanticscholar.org/api-docs/graph)
- 回答里的用量计数、服务商返回的限流窗口以及账户订阅额度含义不同。额度面板记录可验证的供应商观测。服务商没有返回相应字段时，面板会显示未知；有凭据的生成和重置问候都可能产生费用或消耗订阅额度。[额度与自动问候](quota.md)

## DeepSeek Harness

在运行工作台服务的同一个 Python 环境安装官方 SDK，再重启工作台。当前适配器固定版本，以匹配 SDK 的文本专用配置。

```bash
python3 -m pip install 'deepseek-harness-sdk==0.2.2rc2'
```

在「设置 → AI 提供商账户 → DeepSeek Harness」添加并启用 DeepSeek API Key，或在部署环境设 `DEEPSEEK_API_KEY`。默认模型为 `deepseek-v4-flash`，可用 `DEEPSEEK_HARNESS_MODEL` 覆盖。助理对话、协作角色和论文精读都可选择该渠道。精读所需的外部引用由工作台检索学术索引并交给 Harness。调用使用独立临时会话的官方 SDK minimal profile，关闭命令、文件工具和会话日志上传。[DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) · [官方 Python SDK](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/user/guide/python-sdk.md)
