<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/hero-dark.png" />
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/hero-light.png" />
  <img alt="Research Hub — macOS 26 & iOS 26 Apple Liquid Glass 个人科研工作台" src="docs/assets/hero-dark.png" width="100%" />
</picture>

<br />

<p>
  <a href="README.md">English</a> &nbsp;·&nbsp; <strong>简体中文</strong> &nbsp;·&nbsp; <a href="#界面预览">界面预览</a> &nbsp;·&nbsp; <a href="#核心能力">核心能力</a> &nbsp;·&nbsp; <a href="#系统架构">系统架构</a> &nbsp;·&nbsp; <a href="#快速启动">快速启动</a> &nbsp;·&nbsp; <a href="DESIGN.md">DESIGN.md</a>
</p>

<p>
  专为 <strong>具身智能、世界模型、视频生成与深度学习研究者</strong> 打造的 <strong>本地优先个人科研工作台</strong>。<br />
  纯 Python 标准库后端 + 原生 <strong>macOS 26 &amp; iOS 26 Apple Liquid Glass</strong> SwiftUI 客户端（<code>glassEffect()</code> 与 <code>GlassEffectContainer</code>）+ 零构建 Web/PWA，内置完整参考 <strong>CodexBar</strong> 的 <strong>多 AI 实时额度引擎（含 Gemini）</strong>。
</p>

</div>

---

## 界面预览

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/showcase-desktop-dark.png" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/showcase-desktop-light.png" />
    <img alt="Research Hub macOS 26 原生 Liquid Glass 桌面总览" src="docs/assets/showcase-desktop-dark.png" width="96%" />
  </picture>
  <br />
  <sub>macOS 26 原生 <code>NavigationSplitView</code> 悬浮玻璃侧栏、<code>GlassEffectContainer</code> 顶栏胶囊、多 AI 实时额度条、集群 GPU 与 Loss 曲线、CCF A 截稿与顶会论文雷达。</sub>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/showcase-codexbar-quota-dark.png" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/showcase-codexbar-quota-light.png" />
    <img alt="CodexBar 风格多 AI 额度中心与 macOS 菜单栏弹窗" src="docs/assets/showcase-codexbar-quota-dark.png" width="96%" />
  </picture>
  <br />
  <sub><strong>CodexBar 风格多 AI 额度中心 &amp; macOS <code>MenuBarExtra</code></strong> — 覆盖 9 大提供商，含 <strong>Gemini</strong>（Pro / Flash / Flash Lite 24h 分层与模型细分）、Claude Code、Codex、Antigravity、DeepSeek、GitHub Copilot、Cursor、OpenRouter 与 Kimi，内置节奏刻度与已用/剩余口径切换。</sub>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/showcase-reader-dark.png" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/showcase-reader-light.png" />
    <img alt="14 节顶会论文深度精读与分屏 AI 助手" src="docs/assets/showcase-reader-dark.png" width="96%" />
  </picture>
  <br />
  <sub>14 节（§0–§13）深度精读（悬浮 <code>GlassEffectContainer</code> 目录 + 离线 KaTeX）· 右侧不遮挡原生 macOS <code>.inspector</code> 分屏 AI 助手，支持论文上下文与 Gemini / Claude / Codex 模型切换。</sub>
</p>

<table>
  <tr>
    <td width="64%" align="center" valign="top">
      <img alt="Spotlight 全局命令面板" src="docs/assets/spotlight-dark.png" width="100%" /><br />
      <sub><strong>Spotlight（<code>⌘K</code>）</strong> — 全键盘秒搜论文、截稿、快讯、Idea Bank、AI 额度与一键快捷命令。</sub>
    </td>
    <td width="36%" rowspan="3" align="center" valign="middle">
      <img alt="iOS 26 原生 Liquid Glass iPhone 界面" src="docs/assets/showcase-iphone-dark.png" width="100%" /><br />
      <sub><strong>iOS 26 原生客户端 &amp; iPhone PWA</strong> — 灵动岛安全区适配、多 AI 额度卡片与悬浮 Liquid Glass <code>TabView</code> 底部栏。</sub>
    </td>
  </tr>
  <tr>
    <td align="center" valign="top">
      <img alt="Liquid Glass 原生切换开关与设置" src="docs/assets/settings-switches-dark.png" width="100%" /><br />
      <sub><strong>Apple HIG 原生控件</strong> — 三态玻璃外观锁、分提供商开关、已用/剩余额度模式与 Zotero 双模式归档。</sub>
    </td>
  </tr>
  <tr>
    <td align="center" valign="top">
      <img alt="Scriptable iOS 小组件实时预览" src="docs/assets/widget-studio-dark.png" width="100%" /><br />
      <sub><strong>iPhone 小组件（Scriptable）</strong> — 4 尺寸实时预览（~1.1 KB ETag，支持 Gemini / Copilot 行）与一键复制脚本。</sub>
    </td>
  </tr>
</table>

<sub>界面示意图由 Python 脚本可复现生成（<a href="docs/assets/generate_native_showcases.py">generate_native_showcases.py</a>）。</sub>

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/divider-light.svg" />
    <img alt="" src="docs/assets/divider-dark.svg" width="100%" />
  </picture>
</div>

## 核心能力

- **macOS 26 & iOS 26 官方 Apple Liquid Glass 原生 UI（`clients/apple/`）** — 采用 Apple 官方 SwiftUI **`glassEffect(_:in:)`**、**`GlassEffectContainer`**、**`glassEffectID(_:in:)`**、`.buttonStyle(.glass)` / `.glassProminent`，并融合 CodexBar 的毛玻璃层次与 Apple HIG 跨端原生交互：
  - **macOS 26**：`NavigationSplitView` 悬浮毛玻璃侧栏、工具栏 `GlassEffectContainer` 胶囊群组、不遮挡主画布的 `.inspector(isPresented:)` 分屏 AI 助手、CodexBar 风格 **`MenuBarExtra`** 菜单栏实时多 AI 额度弹窗、`⌘K` Spotlight 与原生 `Settings` 场景。
  - **iOS 26**：原生 `TabView` 搭配 `.tabBarMinimizeBehavior(.onScrollDown)` 悬浮液态玻璃底栏、`NavigationStack`、`.presentationDetents([.medium, .large])` 助手抽屉与下拉刷新。
- **完全参考 CodexBar 的多 AI 额度引擎（9 大提供商，含 Gemini）** — 纯 Python 标准库实现 [steipete/CodexBar](https://github.com/steipete/CodexBar) 级多源探测与节奏分析：
  - **Gemini**：读取 `~/.gemini/oauth_creds.json` 与 `~/.gemini/settings.json`，直连 Google Cloud Code Private API（`loadCodeAssist` + `retrieveUserQuota`），自动聚合 **Pro (24h)**、**Flash (24h)**、**Flash Lite (24h)** 窗口并展示逐模型细分额度。
  - **Claude Code & Codex**：支持官方 OAuth 用量探测（`api.anthropic.com/api/oauth/usage`、`chatgpt.com/backend-api/wham/usage` + Credits）、Orca 账号速率限制与 Codex 本地会话 JSONL 兜底。
  - **Antigravity、DeepSeek、GitHub Copilot、Cursor、OpenRouter、Kimi**：原生探测（Copilot `copilot_internal/user`、DeepSeek 充值/赠金拆解、OpenRouter 密钥额度、Moonshot 余额），并自动桥接本机已安装的 **`codexbar` CLI**。
  - **节奏刻度与门控**：基于窗口剩余时间计算预期进度刻度（`pace_pct` / `pace_delta_pct` / `pace_status`），支持 `已用 % / 剩余 %` 切换、单提供商启用开关与耗尽自动暂停保护。
- **顶会论文雷达 & 14 节深度精读** — 抓取 [Embodied AI Radar](https://embodied-ai-radar.com/index.html) 并对照 CCF 第七版与近三届顶会筛选 `AAAI / ACL / CVPR / ICCV / ICLR / ICML / NeurIPS` Oral / Spotlight / Highlight / 论文奖及 `ACM MM` 最佳论文，内置顶部悬浮目录与离线 KaTeX（§0–§13）。
- **Zotero 双模式归档 & Idea Bank** — 支持官方 Web API v3 服务端直连或免 API Key 的 WebDAV 收件箱（`scripts/zotero_webdav_sync.py --watch` 60 秒轮询补同步）；精读完成自动提取 §13 Follow-up 设想至 `ideas.sqlite3`，保留不可变原始摘录、版本回滚与跨设备同步。
- **分屏 AI 助手 & 多 Agent 协作** — 右侧不遮挡分屏（`对话 | 协作 | 模型 | 额度`），支持 **Claude Code、Codex、Gemini、Antigravity、DeepSeek Harness、Copilot、Cursor、OpenRouter、Kimi** 本地账号、官方 API 与第三方中转站，内置参考 Orca 的并行/分阶段多模型协作。
- **训练实验遥测、科技快讯 & CCF A 截稿** — 汇聚本机 `nvidia-smi`、SSH 集群与远程上报脚本（`scripts/gpu_push_agent.py`），同步展示训练 Loss 曲线、**机器之心**、**在花科技圈**与 **CCFDDL** 10 大顶会截稿。

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/divider-light.svg" />
    <img alt="" src="docs/assets/divider-dark.svg" width="100%" />
  </picture>
</div>

## 系统架构

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/arch-dark.png" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/arch-light.png" />
    <img alt="Research Hub 系统架构图 (LaTeX TikZ)" src="docs/assets/arch-dark.png" width="100%" />
  </picture>
  <br />
  <sub>基于 LaTeX / TikZ 排版生成（<a href="docs/assets/architecture.tex">architecture.tex</a>）— macOS 26 / iOS 26 原生与 Web 多端 · 本地 API / SSE 核心 · 多 AI 额度与领域引擎 · SQLite 持久化。</sub>
</p>

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/divider-light.svg" />
    <img alt="" src="docs/assets/divider-dark.svg" width="100%" />
  </picture>
</div>

## 快速启动

零第三方 Python 依赖、零前端构建、无需独立数据库服务：

```bash
git clone https://github.com/orbit-nomad/research-hub.git
cd research-hub
python3 -m server.app
```

打开 **[http://127.0.0.1:8765](http://127.0.0.1:8765)**，按 `⌘K` / `Ctrl+K` 呼出 Spotlight。

<details>
<summary><strong>macOS 26 &amp; iOS 26 原生 Apple Liquid Glass 客户端（Swift 6 / SwiftUI）</strong></summary>

```bash
# 一键编译并启动原生 macOS 26 Liquid Glass 客户端（含 MenuBarExtra 菜单栏多 AI 额度）
bash clients/macos/build_and_run.sh --start-server

# 仅编译检查
bash clients/macos/build_and_run.sh --build-only

# 打开跨端 macOS 26 + iOS 26 SwiftUI 工程（SwiftPM / XcodeGen）
open clients/apple/Package.swift
# 或：cd clients/apple && xcodegen generate
```

</details>

<details>
<summary><strong>局域网 / iPhone Standalone PWA 与 Scriptable 小组件</strong></summary>

```bash
export RH_ACCESS_TOKEN="your-secret-token"
python3 -m server.app --host 0.0.0.0 --port 8765
```

- **iPhone PWA**：Safari 打开访问地址 → 分享 → **添加到主屏幕**。
- **iOS 小组件**：打开 `#/settings/widget` 实时预览四形态并一键复制脚本，粘贴到免费 App **Scriptable** 即可。

</details>

<details>
<summary><strong>Zotero WebDAV 守护同步 &amp; 远程 GPU 上报</strong></summary>

```bash
# Mac 端 Zotero Desktop 60 秒轮询补同步
export RH_WEBDAV_PASSWORD="your-webdav-password"
python3 scripts/zotero_webdav_sync.py --webdav-url "https://dav.example.com/dav/" --user "you" --watch

# 远程 NVIDIA GPU 节点上报
curl -fsSL http://<hub-host>:8765/api/telemetry/agent-script -o gpu_push_agent.py
python3 gpu_push_agent.py --server http://<hub-host>:8765 --node gpu-node-1 --interval 10
```

</details>

---

<p align="center">
  <a href="LICENSE">MIT License</a> &nbsp;·&nbsp; <a href="DESIGN.md">设计规范</a> &nbsp;·&nbsp; <a href="docs/PLAN.md">技术文档</a>
</p>
