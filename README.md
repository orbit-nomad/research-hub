<div align="center">

<img src="web/assets/orbit.svg" width="56" height="56" alt="Research Hub Logo" />

# Research Hub · 科研工作台

**面向 AI 科研人员的个人全平台科研操作中心**  
**Apple Liquid Glass × Linear × Agent HUD**

<p>
  <strong>简体中文</strong> · <a href="README_EN.md">English</a>
</p>

<p>
  <img src="https://img.shields.io/badge/macOS-SwiftUI%20%2B%20AppKit-1d1d1f?style=flat-square&logo=apple&logoColor=white" alt="macOS" />
  <img src="https://img.shields.io/badge/iPhone%20%2F%20iPad-Standalone%20PWA-1d1d1f?style=flat-square&logo=safari&logoColor=white" alt="iPhone PWA" />
  <img src="https://img.shields.io/badge/Backend-Python%203.10%2B%20%7C%20SQLite-1d1d1f?style=flat-square&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/Frontend-Zero--Build%20Web-1d1d1f?style=flat-square" alt="Zero-Build" />
</p>

<p>
  <a href="#核心能力">核心能力</a> ·
  <a href="#界面预览">界面预览</a> ·
  <a href="#快速开始">快速开始</a> ·
  <a href="#多端访问与-gpu-接入">多端与 GPU 接入</a> ·
  <a href="#文档索引">文档索引</a>
</p>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/preview-dark.png" />
  <source media="(prefers-color-scheme: light)" srcset="docs/preview-light.png" />
  <img src="docs/preview-dark.png" alt="Research Hub 科研工作台总览" width="100%" />
</picture>

</div>

---

## 简介

**Research Hub** 将 **AI Agent 实时额度监控、GPU 与训练实验遥测、CCF A 会议截稿、具身智能顶会论文精读、科技快讯、Idea Bank 与多模型科研助手** 收敛到一个统一的无色毛玻璃工作台。

- **多端统一后端**：macOS 原生客户端（SwiftUI + AppKit + WKWebView）、iPhone / iPad Standalone PWA 与桌面浏览器共用同一套轻量 Python + SQLite 服务。
- **零构建即开即用**：无需 Node 打包、无需外部数据库、无需付费苹果开发者签名，克隆后一行 `python3 server.py` 即可运行。

---

## 核心能力

| 模块 | 核心特性 |
| --- | --- |
| **无色 Liquid Glass 设计系统** | 深色 / 浅色 / 跟随系统三态持久化锁定；外层窗口、模块面板与子卡片统一响应透明度滑块与毛玻璃模糊开关，零蓝偏纯中性材质。详见 [DESIGN.md](DESIGN.md)。 |
| **AI Agent 实时额度 HUD** | 总览顶部同时并排监控本机所有已连接 AI Agent（Codex CLI、Claude Code CLI、Gemini CLI 及 API 渠道）的多窗口用量与重置倒计时；支持一键并发「检测额度」及重置后自动发送 `hi` 触发刷新。 |
| **论文雷达 & 全局认知精读** | 每日交叉核验 Embodied AI Radar 与 CCF A 主会（NeurIPS / ICML / CVPR / ICCV / ICLR / AAAI / ACL）官方节目单；提供含「**0. 全局认知**（核心问题 / 核心思想 / 有效性 / 科研启发）」在内的 14 节中文精读、粘性目录与 KaTeX 公式渲染；支持一键存入 Zotero。 |
| **可调宽分屏 AI 科研助手** | 桌面端以右侧不遮挡分屏侧边栏展开，支持拖拽调节宽度；支持单模型上下文精读问答、多模型三角色协作（分析员 + 独立评审并行 → 综合主笔裁决，参考 [Orca](https://github.com/stablyai/orca)），并同时兼容官方 CLI 账号登录与自定义 API 中转站多账户切换。 |
| **实验监控与 GPU 遥测** | 在训练服务器上轻量包装原有训练命令即可自动注册、追踪进度与实时日志；内置 SQLite 离线 Outbox 队列，断网暂存、重连按序补传；持续监控多机 GPU 算力、显存与温度。 |
| **CCF A 会议截稿 & 科技快讯** | 截稿模块提供折叠式领域筛选菜单（默认 `AI 人工智能`）与本地时区三级紧迫度倒计时；快讯模块支持按来源筛选、翻页浏览并精准抓取原文首自然段。 |
| **Idea Bank & `⌘K` 命令面板** | 自动归档论文第 13 节研究灵感并支持多端同步编辑；任意页面按 **`⌘K` / `Ctrl+K`** 唤起 Spotlight 风格命令面板，秒搜论文/截稿/快讯/灵感或一键切换主题与刷新额度。 |

---

## 界面预览

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/preview-dark.png" alt="深色无色毛玻璃总览" />
      <br /><sub><strong>深色模式</strong> · 纯黑灰无色烟熏毛玻璃与 3×2 对齐总览</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/preview-light.png" alt="浅色无色晶透玻璃总览" />
      <br /><sub><strong>浅色模式</strong> · 纯白晶透玻璃与多 Agent 实时额度条</sub>
    </td>
  </tr>
  <tr>
    <td width="64%" align="center">
      <img src="docs/preview-cmdk.png" alt="⌘K 全局命令面板" />
      <br /><sub><strong>Spotlight 风格 ⌘K 命令面板</strong> · 秒搜科研资料与快捷命令</sub>
    </td>
    <td width="36%" align="center">
      <img src="docs/preview-mobile.png" alt="iPhone PWA 原生体验" width="230" />
      <br /><sub><strong>iPhone Standalone PWA</strong> · 独立全屏与底部原生导航栏</sub>
    </td>
  </tr>
</table>

---

## 快速开始

### 1. 本机运行

需要 **Python 3.10+**（macOS / Linux 均可直接运行）。前端资源、中文论文快照与 KaTeX 离线字体均随仓库提供，首次启动无需配置任何 API Key。

```bash
git clone https://github.com/orbit-nomad/research-hub.git
cd research-hub
python3 server.py
```

启动后访问 **http://127.0.0.1:3000**。

- 默认启动后自动同步一次，之后每 30 分钟更新快讯与截稿，每天北京时间 08:00 更新论文雷达；
- 如只需离线浏览已有快照，运行：`python3 server.py --no-updates`。

### 2. macOS 原生应用（刘海悬浮 HUD + 完整工作台）

macOS 端采用原生 SwiftUI + AppKit + WKWebView，支持刘海悬浮横条、窗口置顶、跨 Space 显示、登录自启与免费 Ad-hoc 本地签名（无需付费开发者账号）。构建说明见 [Apple/README.md](Apple/README.md)。

---

## 多端访问与 GPU 接入

### 通过 HTTPS / Tailscale 远程访问

将服务部署在常开主机上，设置阅读密码与采集令牌，并用 Caddy / Nginx 或 Tailscale Serve 反代至 `127.0.0.1:3000`：

```bash
read -rsp '阅读密码: ' RESEARCH_HUB_PASSWORD && echo
read -rsp '采集令牌: ' RESEARCH_HUB_AGENT_TOKEN && echo
export RESEARCH_HUB_PASSWORD RESEARCH_HUB_AGENT_TOKEN
export RESEARCH_HUB_PUBLIC_URL="https://hub.example.com" # 可选：用于一键复制 iPhone 入口
python3 server.py
```

Caddy 反向代理示例：

```caddyfile
hub.example.com {
    reverse_proxy 127.0.0.1:3000
}
```

### 在 iPhone 上安装为独立 App（PWA）

1. 在 Safari 打开工作台 HTTPS 地址（用户名 `hub` + 你设置的阅读密码）。
2. 点击底部「分享」→「添加到主屏幕」（确认开启「作为网页 App 打开」）。
3. 从主屏幕图标启动即可获得独立全屏、适配灵动岛与底部原生 Tab Bar 的移动端体验。

### 接入 GPU 训练服务器

在 GPU 服务器检出本仓库，配置 `RESEARCH_HUB_URL` 与相同的 `RESEARCH_HUB_AGENT_TOKEN`：

```bash
# 包装任意训练命令（支持 Slurm 作业脚本）
python3 -m experiments.agent run --name baseline -- python3 -u train.py

# 持续上报空闲/忙碌 GPU 节点指标
python3 -m experiments.agent monitor
```

更多参数见 [experiments/README.md](experiments/README.md)。

---

## 数据来源与手动同步

| 模块 | 数据依据 | 特性 |
| --- | --- | --- |
| **会议截稿** | [CCFDDL](https://ccfddl.com/) CCF A 分类及各轮投稿时间 | 折叠式领域筛选、本地时区倒计时、摘要截稿提示 |
| **科技快讯** | 机器之心（Wechat-Scholar RSS）、在花科技圈（`@zaihuapd`） | 来源分段筛选、分页浏览、首段完整抓取 |
| **论文雷达** | Embodied AI Radar × CCF A 主会官方节目单交叉核验 | 14 节中文精读（含「0. 全局认知」）、公式渲染、Zotero 同步 |

手动触发更新命令（生成新精读需安装 Poppler `pdftotext` 并配置至少一个 AI 提供商）：

```bash
python3 -m feeds.sync
python3 papers/refresh.py --discover-only
python3 papers/refresh.py
```

---

## 持久化与后台托管

运行期数据默认存放在忽略提交的 `data/` 目录（可通过 `RESEARCH_HUB_DATA_DIR` 指定）。实验、对话、额度与灵感使用 SQLite 存储，订阅快照采用原子替换写入。

Linux 可直接使用仓库自带的 `systemd` 用户服务模板：

```bash
install -d -m 700 ~/.config/research-hub
touch ~/.config/research-hub/server.env && chmod 600 ~/.config/research-hub/server.env
# 在 server.env 中写入 RESEARCH_HUB_PASSWORD / RESEARCH_HUB_AGENT_TOKEN 及 CLI 所在 PATH
install -Dm644 deploy/research-hub.service ~/.config/systemd/user/research-hub.service
systemctl --user daemon-reload
systemctl --user enable --now research-hub.service
```

---

## 文档索引

- 🎨 [设计系统规范（DESIGN.md）](DESIGN.md)
- 🍎 [macOS 原生客户端构建与配置](Apple/README.md)
- 🤖 [AI 模型渠道与中转 / CLI 账户配置](docs/providers.md)
- 📊 [AI Agent 额度监控与自动重置](docs/quota.md)
- 📚 [Zotero API 与 WebDAV 收件箱同步](docs/zotero-webdav.md)
- 🖥️ [实验监控与 GPU 服务器接入](experiments/README.md)
- 📰 [快讯与会议截稿数据源说明](feeds/README.md)
- 📑 [论文筛选规则](papers/README.md) · [14 节精读提示词（含全局认知）](papers/prompt.md)
