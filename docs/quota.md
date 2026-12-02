# AI 用量窗口和重置问候

工作台对每个供应商的当前配置分别记录最后一次额度观测。桌面与 iPhone 读取同一份服务端状态。每条观测包含窗口名、观测时间，以及供应商给出的剩余量、上限或已用比例。已过重置时间的观测会标记过期。服务端没有取得用量信号时，显示“未知”。

| 接入方式 | 可核对的指标和范围 |
| --- | --- |
| OpenAI API | 读取该 API 请求返回的请求数、Token 和项目 Token 限流响应头，具体额度取决于组织、项目和模型。[官方速率限制](https://developers.openai.com/api/docs/guides/rate-limits) |
| Codex CLI | 每五分钟通过本机 `codex app-server` 的只读方法 `account/rateLimits/read` 查询当前登录账号。显示服务端返回的 primary 和 secondary 限额窗口、已用百分比和重置时间。需要支持该方法的 CLI 版本及可用的账号登录。[协议](https://developers.openai.com/codex/app-server) |
| Anthropic API | 从响应读取请求、输入 Token、输出 Token 等限流指标和 RFC 3339 重置时间。组织和工作区的限制可能不同。[官方速率限制](https://platform.claude.com/docs/en/api/rate-limits) |
| Claude Code CLI | 每五分钟查询本机 Claude Code 客户端的用量接口，显示账户的 5 小时及每周窗口，以及客户端报告的模型专属窗口。仅有模型专属窗口耗尽时仍显示余量，单独的问候由通用窗口触发。登录账户也可在终端通过 `/usage` 核对订阅用量。[官方说明](https://code.claude.com/docs/en/costs) |
| Gemini API 与 CLI | 分别记录对应路径可取得的额度字段。API 配额按项目、模型和用量层级变化。CLI 的认证方式会影响适用的额度。没有剩余额度或重置事件时，可在面板填写已知重置时间。[Gemini API 限额](https://ai.google.dev/gemini-api/docs/rate-limits) · [Gemini CLI 限额](https://geminicli.com/docs/resources/quota-and-pricing/) |
| OpenAI 兼容端点 | 读取该端点实际返回的兼容限流响应头。窗口含义由服务商定义。 |

## 发送规则

默认开启自动问候。供应商同时报告额度耗尽和有效重置时间时，工作台在重置到期后向该供应商发送一次 `hi`。若同时受多个已耗尽的窗口限制，使用最晚的重置时间。成功请求携带的普通滑动窗口、单独的 HTTP 429、`Retry-After` 和模型生成的 Token 数都不足以触发问候。问候请求本身可计入服务商的 API 费用或订阅用量。

你也可以为某个供应商指定下次重置时间和可选的重复间隔。这是手工计划，显示在面板的计划区域。手工计划优先；删除计划后恢复按照供应商观测触发。间隔按实际经过的小时计算，例如 24 小时。依赖当地午夜的计划在夏令时切换后需要校正。关闭某个供应商的自动问候后，仍可查看额度。

每次发送前先将“供应商、重置时间”写入 `RESEARCH_HUB_DATA_DIR/quota.sqlite3`。同一个时间点最多提交一次，重启或并发轮询不会重复发送。服务器离线跨过多个手工周期时，只处理最近一次。状态 `sent` 表示收到了正常响应，`failed` 表示请求未正常返回，`reserved` 表示已登记、尚未确认结果。超时或进程异常时保留登记，以免重复消费。

状态、窗口和重置时间一起显示的交互参考了 [Agent HUD](https://github.com/jazzenchen/agent-hud-open)。
