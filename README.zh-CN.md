<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/hero-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/hero-light.svg" />
  <img alt="Research Hub — 本地优先个人科研工作台" src="docs/assets/hero-dark.svg" width="100%" />
</picture>

<br />

<p>
  <a href="README.md">English</a> &nbsp;·&nbsp; <strong>简体中文</strong> &nbsp;·&nbsp; <a href="#界面预览">界面预览</a> &nbsp;·&nbsp; <a href="#跨端矩阵">跨端矩阵</a> &nbsp;·&nbsp; <a href="#系统架构">系统架构</a> &nbsp;·&nbsp; <a href="#快速启动">快速启动</a> &nbsp;·&nbsp; <a href="DESIGN.md">设计规范 DESIGN.md</a>
</p>

<p>
  <img alt="纯 Python 3.9–3.13 标准库" src="https://img.shields.io/badge/Python-3.9%E2%80%933.13%20%E7%BA%AF%E6%A0%87%E5%87%86%E5%BA%93-18181b?style=flat-square&labelColor=09090b" />
  <img alt="零前端构建依赖" src="https://img.shields.io/badge/%E5%89%8D%E7%AB%AF-%E9%9B%B6%E6%9E%84%E5%BB%BA%E5%8E%9F%E7%94%9F%20Web-18181b?style=flat-square&labelColor=09090b" />
  <img alt="双 SQLite WAL" src="https://img.shields.io/badge/%E5%AD%98%E5%82%A8-%E5%8F%8C%20SQLite%20WAL-18181b?style=flat-square&labelColor=09090b" />
  <img alt="86 项离线测试全部通过" src="https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-86%20%E9%A1%B9%E5%85%A8%E9%83%A8%E9%80%9A%E8%BF%87-248a3d?style=flat-square&labelColor=09090b" />
  <img alt="iOS 小组件约 1.1 KB" src="https://img.shields.io/badge/iOS%20%E5%B0%8F%E7%BB%84%E4%BB%B6-~1.1%20KB%20ETag-18181b?style=flat-square&labelColor=09090b" />
  <img alt="MIT 开源协议" src="https://img.shields.io/badge/License-MIT-18181b?style=flat-square&labelColor=09090b" />
</p>

<p>
  专为 <strong>具身智能、世界模型、视频生成与深度学习研究者</strong> 打造的 <strong>本地优先个人科研工作台</strong>。<br />
  纯 Python 标准库 + 零构建原生 Web，以克制通透的 <strong>macOS 26 / iOS 26 纯无色 Liquid Glass</strong> 设计语言，贯通桌面浏览器、macOS 原生客户端、iPhone Standalone PWA 与 Scriptable 锁屏/桌面小组件。
</p>

<br />

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/showcase-desktop-dark.png" />
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/showcase-desktop-light.png" />
  <img alt="Research Hub 纯无色 Liquid Glass 桌面总览面板" src="docs/assets/showcase-desktop-dark.png" width="96%" />
</picture>

<br />
<sub><strong>纯无色 Liquid Glass 桌面工作台</strong> — 20px 独立悬浮毛玻璃面板、严格同心圆角几何与仅用于实时遥测的克制语义色；随 GitHub 深浅主题自动切换。</sub>

</div>

<br />

| **零外部依赖** | **86 / 86 测试通过** | **14 节离线 KaTeX** | **4 大本机 Agent HUD** | **~1.1 KB 轻量小组件** |
| :---: | :---: | :---: | :---: | :---: |
| 纯 Python 标准库 + 原生 ES Modules，无需 npm/构建与独立数据库 | 全量离线自检（`RH_OFFLINE=1`）覆盖存储、安全、并发、HUD 与同步 | 内置 KaTeX 0.16.11 与 20 个 `.woff2` 字体 + 粘性滚动目录 | 自动检出 Claude Code、Codex、Antigravity 与 DeepSeek Harness | `/api/widget` ETag 聚合驱动大 / 中 / 小 / 锁屏矩形四形态 |

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/divider-light.svg" />
    <img alt="" src="docs/assets/divider-dark.svg" width="100%" />
  </picture>
</div>

## 界面预览

### 14 节顶会论文深度精读 + 右侧悬浮无遮挡分屏 AI 助手

<p align="center">
  <img alt="14 节论文精读、粘性目录、离线 KaTeX 与悬浮分屏 AI 助手" src="docs/assets/showcase-reader-dark.png" width="96%" />
  <br />
  <sub>
    <strong>导师视角 §0–§13 深度精读</strong>（粘性毛玻璃目录实时追踪 + 100% 离线 KaTeX 数学公式）·
    <strong>右侧独立悬浮无级调宽分屏助手</strong>（左缘常驻拖拽把手，双击恢复默认 420px）、单行四面板玻璃分段控件（<code>对话 | 协作 | 模型 | 额度</code>）与自动带入论文上下文胶囊。
  </sub>
</p>

### Spotlight (`⌘K`) · 原生毛玻璃开关 · Scriptable 小组件 · iPhone Standalone PWA

<table>
  <tr>
    <td width="64%" align="center" valign="top">
      <img alt="Spotlight 全局命令面板" src="docs/assets/spotlight-dark.png" width="100%" /><br />
      <sub><strong>零延迟 Spotlight（<code>⌘K</code> / <code>Ctrl+K</code>）</strong> — 全键盘导航秒搜论文、CCF A 截稿、科技快讯、Idea Bank 与快捷操作。</sub>
    </td>
    <td width="36%" rowspan="3" align="center" valign="middle">
      <img alt="iPhone 16 Pro Standalone PWA 悬浮毛玻璃底部栏" src="docs/assets/showcase-iphone-dark.png" width="100%" /><br />
      <sub><strong>iPhone Standalone PWA</strong> — 灵动岛安全区适配、原生触控调校与悬浮 iOS 26 毛玻璃底部 Tab Bar。</sub>
    </td>
  </tr>
  <tr>
    <td align="center" valign="top">
      <img alt="系统设置页的 iOS 毛玻璃切换开关与三态外观控件" src="docs/assets/settings-switches-dark.png" width="100%" /><br />
      <sub><strong>原生触感开关与外观锁</strong> — 三态滑动玻璃外观控制器、弹性按压 iOS 切换开关与 Zotero 双模式归档配置。</sub>
    </td>
  </tr>
  <tr>
    <td align="center" valign="top">
      <img alt="Scriptable iOS 小组件工作室实时预览" src="docs/assets/widget-studio-dark.png" width="100%" /><br />
      <sub><strong>Scriptable 小组件实时预览</strong> — 基于真实 <code>/api/widget</code> 数据实时渲染大/中/小/锁屏矩形并一键复制已注入地址的脚本。</sub>
    </td>
  </tr>
</table>

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/divider-light.svg" />
    <img alt="" src="docs/assets/divider-dark.svg" width="100%" />
  </picture>
</div>

## 跨端矩阵

| 终端形态 | 技术栈 | 核心体验 |
| :--- | :--- | :--- |
| **桌面浏览器** | 原生 HTML5 / CSS3 / ES Modules | 悬浮 macOS 26 毛玻璃面板、无遮挡拖拽分屏 AI 助手、`⌘K` 全局命令面板、深/浅/跟随系统三态持久化锁定 |
| **macOS 原生客户端** | Swift / AppKit + `NSVisualEffectView` + `WKWebView` | 真正的系统窗后透明毛玻璃（`/?native=macos`）、全尺寸隐藏标题栏、原生 `⌘K` / `⌘R` 菜单，单命令 `swiftc` 编译 |
| **iPhone / iPad PWA** | Standalone Web App + Service Worker (`sw.js`) | 灵动岛与底部安全区适配、悬浮毛玻璃 Tab Bar、触控隔离防悬停粘滞、离线阅读缓存 |
| **iPhone 桌面/锁屏小组件** | Scriptable（`clients/ios/research_hub_widget.js`） | 免 Apple 开发者账号、~1.1 KB `/api/widget` ETag 聚合、大/中/小/锁屏矩形四形态、自动跟随 iOS 深浅色与本地离线缓存 |

---

## 核心功能模块

| 序号 | 模块 | 能力亮点 |
| :---: | :--- | :--- |
| **一** | **每日顶会论文雷达 & 14 节精读** | 抓取 [Embodied AI Radar](https://embodied-ai-radar.com/index.html) 并对照 **CCF 第七版目录** 与近三届官网节目单严格筛选 **AAAI / ACL / CVPR / ICCV / ICLR / ICML / NeurIPS** 主会 Oral / Spotlight / Highlight / 论文奖及 **ACM MM** 最佳/杰出论文；生成 §0–§13 完整精读，配粘性目录、离线 KaTeX 与 §12 实时引用检索。 |
| **二** | **Zotero 双模式归档 & Idea Bank** | **官方 Web API v3**（服务端直连，免电脑在线）或 **WebDAV 收件箱**（免 API Key 写 RIS + `scripts/zotero_webdav_sync.py --watch` 60 秒轮询 Zotero Desktop 本地三重查重补同步）。精读完成后后台自动提取 **§13 Follow-up 设想** 存入 `data/ideas.sqlite3`，数据库触发器保障原始摘录**不可变**，支持版本快照、回滚与跨设备乐观锁同步。 |
| **三** | **分屏 AI 助手 & 多 Agent 协作** | 单模型 Bearer-SSE 流式对话 + 参考 Orca 的 **并行 / 分阶段多 Agent 协作编排**，全渠道接入 **Claude Code、Antigravity、Codex、DeepSeek Harness** 本地账号、官方 API 与第三方中转站，任一 Agent 额度用尽自动暂停。 |
| **四** | **多 AI Agent 实时额度监控 (HUD)** | 自动检测本机 `claude`、`codex`、`agy`、`dsh`（DeepSeek Harness），实时采集 5h / 周额度窗口与官方/中转余额、计算消耗速率并执行任务前额度门控。 |
| **五** | **训练实验遥测 & 多机 GPU 监控** | 汇聚本机 `nvidia-smi`、远程 SSH 节点与单文件 `scripts/gpu_push_agent.py` 上报脚本，配套幂等实验指标接口（`POST /api/telemetry/runs`、`POST /api/telemetry/metrics`）与 SVG Loss 曲线。 |
| **六** | **科技快讯、CCF A 截稿 & Spotlight** | 采集 **机器之心**（Wechat-Scholar RSS + `RH_RSS_RELAY` 自定义中继）与 **在花科技圈**（Telegram 公开频道免登录）；同步 **CCFDDL** 10 大 CCF A 顶会（`CVPR / ICCV / NeurIPS / ICML / ICLR / AAAI / IJCAI / ACL / SIGGRAPH / ACM MM`）并提供本地/原时区对照与官网核对链接。 |

<details>
<summary><strong>展开查看 14 节深度精读结构（§0–§13）</strong></summary>

| 节号 | 标题 | 精读要点 |
| :-: | :--- | :--- |
| **0** | **全局认知** | 导师视角 3–5 分钟建立本质理解：Problem · 第一性原理 Insight · Evidence · Inspiration · 一句话本质 |
| **1** | **研究问题与价值** | 界定输入、输出、任务假设与受益场景 |
| **2** | **既有解法与缺口** | 梳理前人最相关方法，用具体失败模式说明不足 |
| **3** | **从已有线索重建思路** | 仅基于论文之前的工作与观察还原发现路径，不倒果为因 |
| **4** | **核心直觉** | 从第一性原理解释方法本质，配以可独立推理的例子 |
| **5** | **方法与完整实例** | 选取论文真实案例，逐步走通输入、表示、处理、训练、推理与输出 |
| **6** | **数学推导** | 解释背景符号与直觉，离线 KaTeX 推导关键公式并标明近似与适用条件 |
| **7** | **实验怎样检验主张** | 按「问题 → 实验设计 → 答案」逐项拆解对照与结论 |
| **8** | **Takeaways** | 提炼可迁移理解与推广边界 |
| **9** | **最脆弱的假设** | 指出可能改变结论的核心假设及可观察失败征兆 |
| **10** | **一周最小复现** | 数据、代码/替代实现、基线、算力资源、指标与逐日安排 |
| **11** | **可证伪的反例** | 设计具体输入或对照实验以检验并推翻关键主张 |
| **12** | **后续研究** | 基于实时检索严格区分真正后续工作、同期相关工作与作者自发材料 |
| **13** | **Follow-up 研究设想** | 从限制推导新构想、近邻对比、决定性实验与否决条件 → **自动归档至 `ideas.sqlite3`** |

</details>

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/divider-light.svg" />
    <img alt="" src="docs/assets/divider-dark.svg" width="100%" />
  </picture>
</div>

## 系统架构

```mermaid
flowchart LR
  subgraph 客户端
    B[桌面浏览器]
    M[macOS Swift 原生客户端]
    P[iPhone / iPad PWA]
    W[iOS Scriptable 小组件]
    Z[zotero_webdav_sync.py]
    G[gpu_push_agent.py]
  end

  subgraph 服务端["server/ · 纯 Python 标准库单进程"]
    APP["app.py · ThreadingHTTPServer + 调度器 + 任务池"]
    PA[papers.py · 顶会雷达与 14 节精读]
    ID[ideas.py · 版本化灵感库]
    AH[agents_hud.py · 4 Agent 实时额度 HUD]
    AS[assistant.py · 分屏对话与多 Agent 协作]
    TE[telemetry.py · 多机 GPU 与训练遥测]
    FE[feeds.py · 科技快讯与 CCFDDL]
    ZO[zotero.py · Web API v3 / WebDAV]
    WI[widget.py · <=2KB ETag 聚合]
  end

  DB1[(data/research_hub.sqlite3)]
  DB2[(data/ideas.sqlite3)]

  B & M & P -->|HTTP JSON / Bearer SSE| APP
  W -->|GET /api/widget ETag| APP
  G -->|POST /api/telemetry/nodes/:id/report| APP
  APP --> PA & ID & AH & AS & TE & FE & ZO & WI
  PA -->|后台自动提取 §13| ID
  AS -->|额度门控| AH
  PA & AH & AS & TE & FE & ZO & WI --> DB1
  ID --> DB2
  ZO -->|写入 RIS + Sidecar| DAV[(WebDAV 收件箱)]
  Z -->|60s 轮询查重导入| DAV
```

---

## 快速启动

零 `npm install`、零 `pip install`、零 Docker 依赖，一条命令即刻启动：

```bash
git clone https://github.com/orbit-nomad/research-hub.git
cd research-hub
python3 -m server.app
```

浏览器打开 **[http://127.0.0.1:8765](http://127.0.0.1:8765)**，按 `⌘K` / `Ctrl+K` 随时呼出 Spotlight。

```bash
# 运行全部 86 项离线单元测试
RH_OFFLINE=1 python3 -m unittest discover -s tests -v
```

### 跨端部署与集成速查

<details>
<summary><strong>1. 编译并运行 macOS 原生 Liquid Glass 客户端（无需 Xcode 工程）</strong></summary>

```bash
bash clients/macos/build_and_run.sh --build-only     # 使用 swiftc 编译 ResearchHub.app
bash clients/macos/build_and_run.sh --start-server   # 编译并自动拉起本地服务与窗口
```

</details>

<details>
<summary><strong>2. 局域网 / Tailscale iPhone PWA 与令牌保护</strong></summary>

```bash
export RH_ACCESS_TOKEN="your-strong-random-token"
export RH_PUBLIC_URL="https://hub.your-tailnet.ts.net"
python3 -m server.app --host 0.0.0.0 --port 8765 --data-dir ~/research-hub-data
```

在 iPhone Safari 打开服务地址 → 分享 → **「添加到主屏幕」**，即可以独立全屏 Liquid Glass 应用运行。

</details>

<details>
<summary><strong>3. iPhone 桌面与锁屏小组件（Scriptable · 免开发者账号）</strong></summary>

1. 在 App Store 安装免费应用 **Scriptable**。
2. 打开工作台 **iOS 小组件（`#/settings/widget`）**，即可使用当前真实数据预览大/中/小/锁屏矩形四形态（支持深浅色切换）。
3. 点击 **「一键复制已注入地址的 Scriptable 脚本」**，粘贴到 Scriptable 新建脚本并添加到桌面或锁屏即可。

</details>

<details>
<summary><strong>4. Zotero 双模式归档（Web API v3 或 WebDAV 60 秒 Mac 守护同步）</strong></summary>

```bash
export RH_WEBDAV_PASSWORD="your-webdav-app-password"
python3 scripts/zotero_webdav_sync.py \
  --webdav-url "https://dav.example.com/dav/" \
  --user "your-username" \
  --inbox ResearchHubInbox \
  --watch
```

</details>

<details>
<summary><strong>5. 远程多机 NVIDIA GPU 与训练指标上报</strong></summary>

```bash
curl -fsSL http://<hub-host>:8765/api/telemetry/agent-script -o gpu_push_agent.py
python3 gpu_push_agent.py --server http://<hub-host>:8765 --node h100-cluster-1 --token "$RH_TELEMETRY_TOKEN" --interval 10
```

```python
import json, urllib.request
urllib.request.urlopen(urllib.request.Request(
    "http://127.0.0.1:8765/api/telemetry/metrics",
    data=json.dumps({"run_key": "world-model-v4", "points": [{"key": "train/loss", "step": 1000, "value": 0.342}]}).encode(),
    headers={"Content-Type": "application/json"},
))
```

</details>

---

## 多 Agent 协同工程分工

本项目由 4 个 AI Agent 在 Orca 编排下严格按照固定模型与额度耗尽自动暂停原则协同打造：

| Agent | 固定模型 | 职责分工 |
| :--- | :--- | :--- |
| **Antigravity** | Gemini 4 Neon (High) | `DESIGN.md` 纯无色 Liquid Glass 设计规范、零构建前端 `web/` 与交互细节打磨、方案联合审查、端到端实测、带设备相框实机截图与精美中英文 README |
| **Claude Code** | Claude Opus 5.5 (Medium) | 系统架构思考、双 SQLite Schema 与完整 REST/SSE 契约（`docs/PLAN.md`） |
| **Codex** | GPT-6.2 Sol (High) | 架构审查、纯标准库 Python 后端实现（`server/`）、全后端深度审计优化与 31 项回归测试 |
| **DeepSeek Harness** | DeepSeek-V4.1-Flash (High) | 独立同步/GPU 脚本（`scripts/`）、原生 macOS Swift 与 iOS Scriptable 客户端（`clients/`）、55 项离线单测与安全/契约代码审查 |

---

<p align="center">
  基于 <a href="LICENSE">MIT License</a> 开源 · 献给追求克制美学、极致响应与工具自主权的每一位研究者。
</p>
