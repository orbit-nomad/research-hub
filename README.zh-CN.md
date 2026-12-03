<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/hero-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/hero-light.svg" />
  <img alt="Research Hub — 本地优先个人科研工作台" src="docs/assets/hero-dark.svg" width="100%" />
</picture>

<br />

<p>
  <a href="README.md">English</a> · <strong>简体中文</strong> · <a href="#快速启动">快速启动</a> · <a href="#界面预览">界面预览</a> · <a href="#系统架构">系统架构</a> · <a href="DESIGN.md">设计规范 DESIGN.md</a> · <a href="docs/PLAN.md">技术架构文档</a>
</p>

<p>
  <img alt="纯 Python 3.9–3.13 标准库" src="https://img.shields.io/badge/Python-3.9%E2%80%933.13%20%E7%BA%AF%E6%A0%87%E5%87%86%E5%BA%93-18181b?style=flat-square&labelColor=09090b" />
  <img alt="零前端构建依赖" src="https://img.shields.io/badge/%E5%89%8D%E7%AB%AF-%E9%9B%B6%E6%9E%84%E5%BB%BA%E5%8E%9F%E7%94%9F%20Web-18181b?style=flat-square&labelColor=09090b" />
  <img alt="双 SQLite WAL" src="https://img.shields.io/badge/%E5%AD%98%E5%82%A8-%E5%8F%8C%20SQLite%20WAL-18181b?style=flat-square&labelColor=09090b" />
  <img alt="55 项离线测试全部通过" src="https://img.shields.io/badge/%E6%B5%8B%E8%AF%95-55%20%E9%A1%B9%E5%85%A8%E9%83%A8%E9%80%9A%E8%BF%87-248a3d?style=flat-square&labelColor=09090b" />
  <img alt="MIT 开源协议" src="https://img.shields.io/badge/License-MIT-18181b?style=flat-square&labelColor=09090b" />
</p>

<p>
  专为 <strong>具身智能、世界模型、视频生成与深度学习研究者</strong> 打造的 <strong>本地优先个人科研工作台</strong>。<br />
  纯 Python 标准库 + 零构建原生 Web，无需额外数据库服务，以纯无色 <strong>Liquid Glass</strong> 视觉体系贯通桌面浏览器、macOS 原生客户端、iPhone Standalone PWA 与 Scriptable 锁屏/桌面小组件。
</p>

</div>

---

## 界面预览

### 桌面端 Bento 科研操作中心（自动适配深浅色 Liquid Glass）

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/overview-dark.png" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/overview-light.png" />
    <img alt="Research Hub 纯无色 Liquid Glass 总览面板" src="docs/assets/overview-dark.png" width="100%" />
  </picture>
  <br />
  <sub>纯无色毛玻璃界面随 GitHub 深浅色自动切换（应用内支持深色 / 浅色 / 跟随系统三态持久化锁定），色彩仅克制用于实时状态遥测。</sub>
</p>

### 14 节顶会论文深度精读 + 右侧无遮挡分屏 AI 科研助手

<p align="center">
  <img alt="14 节论文精读、粘性目录、离线 KaTeX 与分屏 AI 助手" src="docs/assets/reader-assistant-dark.png" width="100%" />
  <br />
  <sub>0–13 节粘性目录实时滚动追踪 · 100% 离线 KaTeX 0.16.11 公式渲染 · 右侧不遮挡无级拖拽调宽分屏助手（双击恢复默认 420px）、单行四面板分段控件（对话 | 协作 | 模型 | 额度）与自动带入论文上下文胶囊。</sub>
</p>

### Spotlight 全局面板 (`⌘K`) · iPhone 小组件预览 · Standalone PWA

<table>
  <tr>
    <td width="66%" align="center">
      <img alt="Spotlight 全局命令面板" src="docs/assets/spotlight-dark.png" width="100%" /><br />
      <sub><strong>Spotlight 全局面板（<code>⌘K</code> / <code>Ctrl+K</code>）</strong> — 零延迟键盘导航，秒搜全站论文、截稿、快讯、灵感与一键快捷操作。</sub>
    </td>
    <td width="34%" rowspan="2" align="center" valign="middle">
      <img alt="iPhone Standalone PWA 浮动毛玻璃底部栏" src="docs/assets/mobile-pwa-dark.png" width="100%" /><br />
      <sub><strong>iPhone Standalone PWA</strong> — 适配灵动岛安全区与底部悬浮毛玻璃 Tab Bar。</sub>
    </td>
  </tr>
  <tr>
    <td align="center">
      <img alt="Scriptable iOS 小组件工作室" src="docs/assets/widget-studio-dark.png" width="100%" /><br />
      <sub><strong>Scriptable 小组件实时预览</strong> — 基于真实 <code>/api/widget</code>（约 1.1 KB）实时渲染大 / 中 / 小 / 锁屏矩形四形态并一键复制注入地址的脚本。</sub>
    </td>
  </tr>
</table>

---

## 核心功能模块

| 模块 | 能力说明 |
| :--- | :--- |
| **一、每日顶会论文雷达 & 深度精读** | 从 [Embodied AI Radar](https://embodied-ai-radar.com/index.html) 抓取 arXiv 编号与标题，对照 **CCF 第七版目录** 与近三届官网节目单严格筛选 **AAAI / ACL / CVPR / ICCV / ICLR / ICML / NeurIPS** 主会 Oral / Spotlight / Highlight / 论文奖及 **ACM MM** 最佳/杰出论文；生成覆盖 **§0–§13** 的完整导师视角深度精读，配备粘性目录与 **100% 离线 KaTeX**。 |
| **二、Zotero 双模式归档 & Idea Bank** | 支持 **官方 Web API v3**（服务端直连，免电脑在线）与 **WebDAV 收件箱**（免 API Key 写 RIS + Mac 端 `scripts/zotero_webdav_sync.py --watch` 每 60 秒轮询 Zotero Desktop 本地查重导入，离线留存自动补同步）。每次精读完成后后端自动提取 **§13 Follow-up 设想** 存入独立 `data/ideas.sqlite3`，数据库触发器保证原始摘录**不可变**，支持版本快照、回滚与跨设备乐观锁同步。 |
| **三、分屏 AI 科研助手 & 多模型协作** | 右侧无遮挡拖拽调宽分屏（`320px–760px`，双击恢复 `420px`），顶部单行分段控件切换 **对话 \| 协作 \| 模型 \| 额度**；支持 **Claude Code、Antigravity、Codex、DeepSeek Harness** 本地账号、官方 API 与第三方中转站，内置参考 Orca 的并行/分阶段多 Agent 协作编排引擎，触发额度耗尽自动暂停。 |
| **四、多 AI Agent 实时额度监控 (HUD)** | 自动检测本机 `claude`、`codex`、`agy`、`dsh`（DeepSeek Harness）并读取实时 5h / 周额度窗口与官方/中转余额，计算消耗速率并在额度达阈值时自动门控暂停任务。 |
| **五、训练实验遥测 & 多机 NVIDIA GPU** | 汇聚本机 `nvidia-smi`、远程 SSH 节点及轻量 HTTP Push 上报脚本（`scripts/gpu_push_agent.py`），配合幂等指标写入接口（`POST /api/telemetry/runs`、`POST /api/telemetry/metrics`）与 SVG Loss 曲线。 |
| **六、科技快讯、CCF A 截稿 & `⌘K` Spotlight** | 采集 **机器之心**（Wechat-Scholar RSS + `RH_RSS_RELAY` 多中继回退）与 **在花科技圈**（Telegram 公开频道，免登录）；同步 **CCFDDL** 聚焦 10 大 CCF A 顶会（`CVPR / ICCV / NeurIPS / ICML / ICLR / AAAI / IJCAI / ACL / SIGGRAPH / ACM MM`），支持本地与原始时区换算及官网核对。 |
| **七、跨端形态与部署架构** | 桌面浏览器 · **原生 macOS Swift/AppKit 客户端**（`NSVisualEffectView` + 透明 `WKWebView`）· **iPhone/iPad Standalone PWA** · **Scriptable 桌面与锁屏小组件**（免 Apple 开发者账号）。 |

### 14 节深度精读结构（§0–§13）

| 节号 | 标题 | 精读要点 |
| :---: | :--- | :--- |
| **0** | **全局认知** | 导师视角 3–5 分钟建立本质理解：Problem · 第一性原理 Insight · Evidence · Inspiration · 一句话本质总结 |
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
| **13** | **Follow-up 研究设想** | 从限制推导新构想、近邻对比、决定性实验与否决条件 → **后台自动归档至 `ideas.sqlite3`** |

---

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

零 `npm install`、零 `pip install`、零 Docker 依赖，一条命令直接运行：

```bash
git clone https://github.com/orbit-nomad/research-hub.git
cd research-hub
python3 -m server.app
```

浏览器打开 **[http://127.0.0.1:8765](http://127.0.0.1:8765)** 即可使用，按 `⌘K` / `Ctrl+K` 随时呼出 Spotlight 全局命令面板。

### 运行离线单元测试套件（55 项测试）

```bash
RH_OFFLINE=1 python3 -m unittest discover -s tests -v
```

---

## 跨端部署与进阶配置

<details>
<summary><strong>1. 编译并运行 macOS 原生 Liquid Glass 客户端（无需 Xcode 工程）</strong></summary>

```bash
# 仅编译（使用系统 swiftc 生成 ResearchHub.app）
bash clients/macos/build_and_run.sh --build-only

# 编译并启动（自动拉起本地服务）
bash clients/macos/build_and_run.sh --start-server
```

基于原生 `AppKit` + `NSVisualEffectView`（`.underWindowBackground` / `.sidebar`）与透明 `WKWebView`（`/?native=macos`），呈现真正的 macOS 窗后毛玻璃质感。

</details>

<details>
<summary><strong>2. 局域网 / iPhone Standalone PWA 与令牌保护</strong></summary>

```bash
export RH_ACCESS_TOKEN="your-strong-random-token"
export RH_PUBLIC_URL="https://hub.your-tailnet.ts.net"
python3 -m server.app --host 0.0.0.0 --port 8765 --data-dir ~/research-hub-data
```

在 iPhone Safari 打开服务地址 → 分享 → **「添加到主屏幕」**，即可以独立全屏应用运行，原生适配灵动岛安全区与悬浮毛玻璃 Tab Bar。

</details>

<details>
<summary><strong>3. iPhone 桌面与锁屏小组件（Scriptable · 免开发者账号）</strong></summary>

1. 在 App Store 安装免费应用 **Scriptable**。
2. 打开工作台 **iOS 小组件（`#/settings/widget`）**，即可使用当前真实数据预览大号 Bento / 中号 / 小号 / 锁屏矩形四形态（支持深浅色切换预览）。
3. 点击 **「一键复制已注入地址的 Scriptable 脚本」**，粘贴到 Scriptable 新建脚本并添加到桌面或锁屏即可。

</details>

<details>
<summary><strong>4. Zotero 双模式归档（官方 Web API / WebDAV 守护同步）</strong></summary>

- **官方 Web API 模式**：在设置页或环境变量中配置 `RH_ZOTERO_API_KEY`、`RH_ZOTERO_LIBRARY_ID`，服务端直接入库，无需电脑开机。
- **WebDAV 收件箱模式（免 API Key）**：配置 `RH_WEBDAV_URL`、`RH_WEBDAV_USER`、`RH_WEBDAV_PASSWORD`，并在 Mac 上启动守护脚本：

```bash
export RH_WEBDAV_PASSWORD="your-webdav-app-password"
python3 scripts/zotero_webdav_sync.py \
  --webdav-url "https://dav.example.com/dav/" \
  --user "your-username" \
  --inbox ResearchHubInbox \
  --watch
```

Mac 离线期间 RIS 书目安全保留在 WebDAV 收件箱，恢复在线并打开 Zotero Desktop 后自动三重查重补同步。

</details>

<details>
<summary><strong>5. 远程多机 NVIDIA GPU 与训练实验指标上报</strong></summary>

```bash
# 在任意远程 GPU 机器上运行（纯标准库单文件，零依赖）：
curl -fsSL http://<hub-host>:8765/api/telemetry/agent-script -o gpu_push_agent.py
python3 gpu_push_agent.py --server http://<hub-host>:8765 --node h100-cluster-1 --token "$RH_TELEMETRY_TOKEN" --interval 10
```

在训练脚本中直接推送 Loss / 评测指标：

```python
import json, urllib.request
urllib.request.urlopen(urllib.request.Request(
    "http://127.0.0.1:8765/api/telemetry/metrics",
    data=json.dumps({
        "run_key": "world-model-v4",
        "points": [{"key": "train/loss", "step": 1000, "value": 0.342}]
    }).encode(),
    headers={"Content-Type": "application/json"},
))
```

</details>

---

## 多 Agent 协同工程分工

本项目由 4 个 AI Agent 在 Orca 编排下严格按照固定模型与额度耗尽自动暂停原则协同完成：

| Agent | 固定模型 | 职责分工 |
| :--- | :--- | :--- |
| **Antigravity** | Gemini 4 Neon (High) | 前端美学设计系统（`DESIGN.md`）、纯无色 Liquid Glass 零构建前端（`web/`）、方案联合审查、最终全链路运行与浏览器实测、精美中英文 README |
| **Claude Code** | Claude Opus 5.5 (Medium) | 系统架构思考、双 SQLite Schema 与全套 REST/SSE 契约规划（`docs/PLAN.md`） |
| **Codex** | GPT-6.2 Sol (High) | 架构方案后端审查与完整纯标准库 Python 后端实现（`server/`） |
| **DeepSeek Harness** | DeepSeek-V4.1-Flash (High) | 独立同步/GPU 脚本（`scripts/`）、原生 macOS Swift 与 iOS Scriptable 客户端（`clients/`）、55 项离线单测（`tests/`）及全仓库代码/安全审查 |

---

## 开源协议

基于 [MIT License](LICENSE) 开源。
