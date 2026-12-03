# AI 用量窗口

工作台对每个供应商的当前配置分别记录最后一次额度观测。桌面与 iPhone 读取同一份服务端状态。每条观测包含窗口名、观测时间，以及供应商给出的剩余量、上限或已用比例。已过重置时间的观测会标记过期。服务端没有取得用量信号时，显示“未知”。

| 接入方式 | 可核对的指标和范围 |
| --- | --- |
| OpenAI API | 读取该 API 请求返回的请求数、Token 和项目 Token 限流响应头，具体额度取决于组织、项目和模型。[官方速率限制](https://developers.openai.com/api/docs/guides/rate-limits) |
| Codex CLI | 每五分钟通过本机 `codex app-server` 的只读方法 `account/rateLimits/read` 查询当前登录账号。显示服务端返回的 primary 和 secondary 限额窗口、已用百分比和重置时间。需要支持该方法的 CLI 版本及可用的账号登录。[协议](https://developers.openai.com/codex/app-server) |
| Anthropic API | 从响应读取请求、输入 Token、输出 Token 等限流指标和 RFC 3339 重置时间。组织和工作区的限制可能不同。[官方速率限制](https://platform.claude.com/docs/en/api/rate-limits) |
| Claude Code CLI | 每五分钟查询本机 Claude Code 客户端的用量接口，显示账户的 5 小时及每周窗口，以及客户端报告的模型专属窗口。各窗口分别显示使用比例和供应商报告的重置时间。登录账户也可在终端通过 `/usage` 核对订阅用量。[官方说明](https://code.claude.com/docs/en/costs) |
| Gemini API 与 CLI | 分别记录对应路径可取得的额度字段。API 配额按项目、模型和用量层级变化。CLI 的认证方式会影响适用的额度。缺少相应字段时显示未知。[Gemini API 限额](https://ai.google.dev/gemini-api/docs/rate-limits) · [Gemini CLI 限额](https://geminicli.com/docs/resources/quota-and-pricing/) |
| OpenAI 兼容端点 | 读取该端点实际返回的兼容限流响应头。窗口含义由服务商定义。 |
