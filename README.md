<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/hero-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="docs/hero-light.svg" />
  <img src="docs/hero-dark.svg" alt="Research Hub · 个人全平台 AI 科研工作台" width="100%" />
</picture>

<br /><br />

<p>
  <a href="README.md"><img src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-%E5%BD%93%E5%89%8D-1d1d1f?style=for-the-badge" alt="简体中文" /></a>
  <a href="README_EN.md"><img src="https://img.shields.io/badge/English-Switch-e5e5ea?style=for-the-badge&logoColor=1d1d1f" alt="Switch to English" /></a>
</p>

<p>
  <img src="https://img.shields.io/badge/macOS-SwiftUI%20%2B%20AppKit-2c2c2e?style=flat-square&logo=apple&logoColor=white" alt="macOS" />
  <img src="https://img.shields.io/badge/iPhone%20%2F%20iPad-Standalone%20PWA-2c2c2e?style=flat-square&logo=safari&logoColor=white" alt="iPhone PWA" />
  <img src="https://img.shields.io/badge/Backend-Python%203.10%2B%20%7C%20SQLite-2c2c2e?style=flat-square&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/Frontend-Zero--Build%20HTML%2FCSS%2FJS-2c2c2e?style=flat-square" alt="Zero-Build" />
  <img src="https://img.shields.io/badge/Design-Apple%20Liquid%20Glass%20%C3%97%20Linear-2c2c2e?style=flat-square" alt="Design System" />
</p>

<p>
  <a href="#核心能力">核心能力</a> &nbsp;·&nbsp;
  <a href="#视觉预览">视觉预览</a> &nbsp;·&nbsp;
  <a href="#系统架构">系统架构</a> &nbsp;·&nbsp;
  <a href="#30-秒快速启动">快速启动</a> &nbsp;·&nbsp;
  <a href="#进阶部署指南">部署指南</a> &nbsp;·&nbsp;
  <a href="#文档索引">文档索引</a>
</p>

<br />

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/preview-dark.png" />
  <source media="(prefers-color-scheme: light)" srcset="docs/preview-light.png" />
  <img src="docs/preview-dark.png" alt="Research Hub 科研工作台总览" width="100%" />
</picture>

<sub><i>默认随 GitHub 外观自动切换深浅色预览 · 零蓝偏纯无色毛玻璃工作台</i></sub>

</div>

<br />

> [!NOTE]
> **Research Hub** 面向具身智能、世界模型、视频生成与深度学习研究者，将 **AI Agent 实时额度监控、GPU 与训练实验遥测、CCF A 会议截稿、顶会论文 14 节精读、科技快讯、Idea Bank 与分屏多模型科研助手** 收敛于一套零构建、本地优先的全平台工作台。

---

## 核心能力

<table>
  <tr>
    <td width="33.3%" valign="top">
      <h3>纯无色 Liquid Glass</h3>
      <p>深色 / 浅色 / 跟随系统三态持久化锁定，彻底摒弃蓝紫偏色。外层壳、所有模块面板与子卡片同步响应透明度滑块与毛玻璃模糊开关。</p>
      <p><sub>详见 <a href="DESIGN.md">DESIGN.md</a></sub></p>
    </td>
    <td width="33.3%" valign="top">
      <h3>多 AI Agent 实时额度 HUD</h3>
      <p>总览顶部同时监控本机全部已连接 AI Agent（Codex CLI、Claude Code CLI、Gemini CLI 及 API 账户）的多窗口进度与重置倒计时，一键并发检测并支持重置后自动 <code>hi</code>。</p>
      <p><sub>详见 <a href="docs/quota.md">docs/quota.md</a></sub></p>
    </td>
    <td width="33.3%" valign="top">
      <h3>全局认知 × 14 节论文精读</h3>
      <p>交叉核验 Embodied AI Radar 与 CCF A 主会官方节目单；每篇精读内置导师级「<b>0. 全局认知</b>」（核心问题 / 第一性原理思想 / 证据 / 科研启发）、粘性目录、KaTeX 公式与 Zotero 一键归档。</p>
      <p><sub>详见 <a href="papers/prompt.md">papers/prompt.md</a></sub></p>
    </td>
  </tr>
  <tr>
    <td width="33.3%" valign="top">
      <h3>可调宽分屏 AI 科研助手</h3>
      <p>桌面端以右侧不遮挡分屏展开，支持拖拽调宽；内置单模型精读对话与三角色多模型协作（分析员 + 独立评审并行 → 综合主笔裁决），同时支持官方 CLI 登录与中转站多账户切换。</p>
      <p><sub>详见 <a href="docs/providers.md">docs/providers.md</a></sub></p>
    </td>
    <td width="33.3%" valign="top">
      <h3>实验监控 &amp; 离线 Spool</h3>
      <p>一行包装训练命令或 Slurm 脚本即可实时追踪进度、日志与多机 NVIDIA GPU 算力/显存/温度；内置 SQLite 有序 Outbox 队列，断网暂存、重连按序补传不丢日志。</p>
      <p><sub>详见 <a href="experiments/README.md">experiments/README.md</a></sub></p>
    </td>
    <td width="33.3%" valign="top">
      <h3>截稿、快讯、灵感与 ⌘K</h3>
      <p>CCF A 截稿提供折叠式领域筛选（默认 AI）；快讯支持分页与原文首段完整抓取；自动沉淀第 13 节灵感到 Idea Bank；任意页面按 <code>⌘K</code> 唤起 Spotlight 风格全局命令面板。</p>
      <p><sub>详见 <a href="feeds/README.md">feeds/README.md</a></sub></p>
    </td>
  </tr>
</table>

---

## 视觉预览

### 深浅双色无色毛玻璃

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/preview-dark.png" alt="深色无色烟熏毛玻璃" />
      <br /><sub><b>深色模式</b> · 纯中性黑灰烟熏玻璃 × 3×2 严格对齐总览</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/preview-light.png" alt="浅色无色晶透毛玻璃" />
      <br /><sub><b>浅色模式</b> · 纯白晶透玻璃 × 语义色克制表达</sub>
    </td>
  </tr>
</table>

### AI Agent 额度监控与分屏侧边栏

<table>
  <tr>
    <td width="62%" align="center">
      <img src="docs/preview-sidebar.png" alt="分屏 AI 侧边栏与全部 Agent 额度一览" />
    </td>
    <td width="38%" valign="middle">
      <h4>不遮挡工作台的分屏协作</h4>
      <ul>
        <li><b>横向拖拽调宽</b>：左侧边缘常驻微妙拖拽把手，双击恢复默认宽度。</li>
        <li><b>Apple 单行分段标签</b>：<code>对话 | 协作 | 模型 | 额度</code> 零折行切换。</li>
        <li><b>全部 Agent 额度一览</b>：点击总览任意 Agent 卡片直达对应渠道详情与重置计划。</li>
        <li><b>统一语义色进度条</b>：正常绿、≥75% 琥珀预警、≥95% 红色耗尽告警。</li>
      </ul>
    </td>
  </tr>
</table>

### Spotlight `⌘K` 命令面板 & iPhone Standalone PWA

<table>
  <tr>
    <td width="66%" align="center">
      <img src="docs/preview-cmdk.png" alt="Spotlight 风格 ⌘K 命令面板" />
      <br /><sub><b>⌘K 全局命令面板</b> · 秒搜论文 / 截稿 / 快讯 / 灵感，一键切主题与刷新额度</sub>
    </td>
    <td width="34%" align="center">
      <img src="docs/preview-mobile.png" alt="iPhone Standalone PWA" width="228" />
      <br /><sub><b>iPhone PWA</b> · 独立全屏、灵动岛安全区与底部原生导航栏</sub>
    </td>
  </tr>
</table>

---

## 系统架构

```mermaid
flowchart LR
    subgraph Clients["多端统一体验"]
        direction TB
        MAC["macOS 原生客户端\nSwiftUI + AppKit + 刘海 HUD"]
        IOS["iPhone / iPad\nStandalone PWA"]
        WEB["桌面浏览器\nZero-Build Liquid Glass"]
    end

    subgraph Core["Research Hub 后端 (Python 3.10+)"]
        direction TB
        API["server.py\nHTTP / ETag / 鉴权"]
        DB[("SQLite + 原子 JSON\n实验 / 额度 / 对话 / 灵感")]
        TEAM["多模型协作引擎\nAnalyst + Reviewer → Editor"]
        API --- DB
        API --- TEAM
    end

    subgraph Integrations["科研基础设施接入"]
        direction TB
        GPU["GPU 训练服务器\nexperiments.agent + 离线 Spool"]
        CLI["本机 CLI & API 中转\nCodex / Claude / Gemini / DeepSeek"]
        FEEDS["外部数据源\nCCFDDL / 机器之心 / Embodied Radar"]
        ZOT["Zotero 文库\nAPI 直写 / WebDAV 同步"]
    end

    MAC & IOS & WEB -->|HTTPS / Tailscale| API
    GPU -->|Bearer Token| API
    TEAM <--> CLI
    API <--> FEEDS
    API --> ZOT
```

---

## 30 秒快速启动

需要 **Python 3.10+**（macOS / Linux 均可直接运行）。前端样式、中文精读快照与 KaTeX 离线字体均随仓库提供，**无需 Node 打包、无需数据库服务、无需先配置 API Key**。

```bash
git clone https://github.com/orbit-nomad/research-hub.git
cd research-hub
python3 server.py
```

打开 **http://127.0.0.1:3000** 即可进入工作台。

> [!TIP]
> 默认启动后立即同步一次，随后每 30 分钟更新快讯与截稿、每天北京时间 `08:00` 更新论文雷达。如果只想离线快速预览已有快照，执行 `python3 server.py --no-updates`。

### 常用快捷键

| 快捷键 | 功能 |
| --- | --- |
| `⌘K` / `Ctrl+K` | 打开 / 关闭 Spotlight 风格全局命令与搜索面板 |
| `↑` / `↓` + `Enter` | 在命令面板中快速选择并执行 |
| `Esc` | 关闭命令面板、论文精读弹窗或右侧 AI 侧边栏 |
| 拖拽侧边栏左边缘 / 双击 | 无级调节 AI 侧边栏宽度 / 恢复默认宽度 |

---

## 进阶部署指南

<details>
<summary><b>1. 远程 HTTPS / Tailscale 部署（供 iPhone 与多设备共享）</b></summary>

<br />

将服务部署在常开主机，设置阅读密码（默认用户名 `hub`）与采集令牌，再用 Caddy / Nginx 或 Tailscale Serve 反代至 `127.0.0.1:3000`：

```bash
read -rsp '阅读密码: ' RESEARCH_HUB_PASSWORD && echo
read -rsp '采集令牌: ' RESEARCH_HUB_AGENT_TOKEN && echo
export RESEARCH_HUB_PASSWORD RESEARCH_HUB_AGENT_TOKEN
export RESEARCH_HUB_PUBLIC_URL="https://hub.example.com" # 可选：用于设置页一键复制 iPhone 入口
python3 server.py
```

Caddy 反向代理示例：

```caddyfile
hub.example.com {
    reverse_proxy 127.0.0.1:3000
}
```

</details>

<details>
<summary><b>2. 在 iPhone 上安装为独立全屏 App（Standalone PWA）</b></summary>

<br />

1. 在 iPhone Safari 打开你的 HTTPS 地址并登录（用户名 `hub` + 阅读密码）。
2. 点击底部 **分享 → 添加到主屏幕**（确保开启「作为网页 App 打开」）。
3. 从主屏幕图标启动，即可获得无浏览器地址栏、适配灵动岛安全区与底部原生毛玻璃 Tab Bar 的独立应用体验。

</details>

<details>
<summary><b>3. 接入 GPU 训练服务器（支持 Slurm 与断网续传）</b></summary>

<br />

在 GPU 服务器检出仓库并设置 `RESEARCH_HUB_URL` 与相同的 `RESEARCH_HUB_AGENT_TOKEN`：

```bash
# 包装任意训练脚本（自动捕获进度、stdout/stderr 并保留原退出码）
python3 -m experiments.agent run --name baseline -- python3 -u train.py

# 后台持续上报本机 NVIDIA GPU 利用率、显存占用与温度
python3 -m experiments.agent monitor
```

更多配置见 [experiments/README.md](experiments/README.md)。

</details>

<details>
<summary><b>4. macOS 原生客户端（刘海悬浮 HUD + 窗口置顶）</b></summary>

<br />

保留纯原生 **SwiftUI + AppKit + WKWebView** 架构，支持刘海悬浮横条、悬停展开、窗口置顶、跨 Space 显示、开机自启与免费 Ad-hoc 本地签名（无需付费苹果开发者账号）。完整构建步骤见 [Apple/README.md](Apple/README.md)。

</details>

<details>
<summary><b>5. 手动刷新数据源 &amp; Linux systemd 后台托管</b></summary>

<br />

手动同步快讯、截稿与每日论文（生成新精读需安装 Poppler `pdftotext` 并配置至少一个 AI 渠道）：

```bash
python3 -m feeds.sync
python3 papers/refresh.py --discover-only
python3 papers/refresh.py
```

Linux 用户级 `systemd` 常驻托管（运行数据默认持久化在 `data/`，可用 `RESEARCH_HUB_DATA_DIR` 指定路径）：

```bash
install -d -m 700 ~/.config/research-hub
touch ~/.config/research-hub/server.env && chmod 600 ~/.config/research-hub/server.env
# 在 server.env 中写入 RESEARCH_HUB_PASSWORD / RESEARCH_HUB_AGENT_TOKEN 及 CLI 所在 PATH
install -Dm644 deploy/research-hub.service ~/.config/systemd/user/research-hub.service
systemctl --user daemon-reload
systemctl --user enable --now research-hub.service
```

</details>

---

## 文档索引

| 类别 | 文档链接 |
| --- | --- |
| **设计与客户端** | [DESIGN.md（统一设计系统规范）](DESIGN.md) · [Apple/README.md（macOS 原生构建与接入）](Apple/README.md) |
| **AI 与额度** | [docs/providers.md（多渠道 / 中转站 / CLI 账户）](docs/providers.md) · [docs/quota.md（额度监控与自动重置）](docs/quota.md) |
| **科研数据流** | [experiments/README.md（实验与 GPU 接入）](experiments/README.md) · [feeds/README.md（快讯与截稿来源）](feeds/README.md) |
| **论文与文献** | [papers/README.md（顶会筛选机制）](papers/README.md) · [papers/prompt.md（14 节精读提示词）](papers/prompt.md) · [docs/zotero-webdav.md（Zotero 同步）](docs/zotero-webdav.md) |

---

<div align="center">
  <sub>Crafted for deep research focus · Built by <a href="https://github.com/orbit-nomad">orbit-nomad</a> · Inspired by Apple HIG, Linear, <a href="https://github.com/jazzenchen/agent-hud-open">Agent HUD</a> &amp; <a href="https://github.com/stablyai/orca">Orca</a></sub>
</div>
