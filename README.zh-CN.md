<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/hero-dark.png" />
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/hero-light.png" />
  <img alt="Research Hub — 本地优先个人科研工作台" src="docs/assets/hero-dark.png" width="100%" />
</picture>

<br />

<p>
  <a href="README.md">English</a> &nbsp;·&nbsp; <strong>简体中文</strong> &nbsp;·&nbsp; <a href="#界面预览">界面预览</a> &nbsp;·&nbsp; <a href="#核心能力">核心能力</a> &nbsp;·&nbsp; <a href="#系统架构">系统架构</a> &nbsp;·&nbsp; <a href="#快速启动">快速启动</a> &nbsp;·&nbsp; <a href="DESIGN.md">DESIGN.md</a>
</p>

<p>
  专为 <strong>具身智能、世界模型、视频生成与深度学习研究者</strong> 打造的 <strong>本地优先个人科研工作台</strong>。<br />
  纯 Python 标准库 + 零构建原生 Web，以高通透 <strong>Liquid Glass</strong> 视觉体系贯通浏览器、macOS 原生客户端、iPhone PWA 与 iOS 小组件。
</p>

</div>

---

## 界面预览

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/showcase-desktop-dark.png" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/showcase-desktop-light.png" />
    <img alt="Research Hub 纯无色 Liquid Glass 桌面总览" src="docs/assets/showcase-desktop-dark.png" width="96%" />
  </picture>
  <br />
  <sub>悬浮毛玻璃胶囊顶栏、四 Agent 实时额度监控、多机 GPU 负载与 Loss 曲线、CCF A 截稿与每日顶会论文雷达。</sub>
</p>

<p align="center">
  <img alt="14 节顶会论文深度精读与分屏 AI 助手" src="docs/assets/showcase-reader-dark.png" width="96%" />
  <br />
  <sub>14 节（§0–§13）深度精读（悬浮目录 + 离线 KaTeX）· 右侧可拖拽分屏 AI 助手。</sub>
</p>

<table>
  <tr>
    <td width="64%" align="center" valign="top">
      <img alt="Spotlight 全局命令面板" src="docs/assets/spotlight-dark.png" width="100%" /><br />
      <sub><strong>Spotlight（<code>⌘K</code>）</strong> — 全键盘秒搜论文、截稿、快讯、Idea Bank 与一键快捷命令。</sub>
    </td>
    <td width="36%" rowspan="3" align="center" valign="middle">
      <img alt="iPhone Standalone PWA" src="docs/assets/showcase-iphone-dark.png" width="100%" /><br />
      <sub><strong>iPhone Standalone PWA</strong> — 灵动岛安全区适配与悬浮毛玻璃底部栏。</sub>
    </td>
  </tr>
  <tr>
    <td align="center" valign="top">
      <img alt="Liquid Glass 原生切换开关与设置" src="docs/assets/settings-switches-dark.png" width="100%" /><br />
      <sub><strong>原生触感控件</strong> — 三态玻璃外观锁、弹性 iOS 切换开关与 Zotero 双模式归档。</sub>
    </td>
  </tr>
  <tr>
    <td align="center" valign="top">
      <img alt="Scriptable iOS 小组件实时预览" src="docs/assets/widget-studio-dark.png" width="100%" /><br />
      <sub><strong>iPhone 小组件（Scriptable）</strong> — 4 尺寸实时预览（~1.1 KB ETag）与一键复制脚本。</sub>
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

## 核心能力

- **顶会论文雷达 & 14 节深度精读** — 抓取 [Embodied AI Radar](https://embodied-ai-radar.com/index.html) 并对照 CCF 第七版与近三届顶会筛选 `AAAI / ACL / CVPR / ICCV / ICLR / ICML / NeurIPS` Oral / Spotlight / Highlight / 论文奖及 `ACM MM` 最佳论文，内置顶部悬浮目录与离线 KaTeX（§0–§13）。
- **Zotero 双模式归档 & Idea Bank** — 支持官方 Web API v3 服务端直连或免 API Key 的 WebDAV 收件箱（`scripts/zotero_webdav_sync.py --watch` 60 秒轮询补同步）；精读完成自动提取 §13 Follow-up 设想至 `ideas.sqlite3`，保留不可变原始摘录、版本回滚与跨设备同步。
- **分屏 AI 助手 & 多 Agent 协作** — 右侧不遮挡拖拽分屏（`对话 | 协作 | 模型 | 额度`），支持 **Claude Code、Antigravity、Codex、DeepSeek Harness** 本地账号、官方 API 与第三方中转站，内置参考 Orca 的并行/分阶段多模型协作。
- **多 Agent 实时额度监控 (HUD)** — 自动检测本机 4 类 Agent 安装与账号/中转状态，实时监控额度窗口并在额度耗尽时自动门控暂停。
- **训练实验遥测 & 多机 GPU 监控** — 汇聚本机 `nvidia-smi`、SSH 集群与远程上报脚本（`scripts/gpu_push_agent.py`），同步展示训练实验指标曲线。
- **科技快讯、CCF A 截稿 & `⌘K` Spotlight** — 聚合 **机器之心**（Wechat-Scholar RSS / 自定义中继）、**在花科技圈**（Telegram 公开频道免登录）与 **CCFDDL** 10 大顶会截稿及本地时区换算。
- **多端统一体验** — 桌面浏览器 · 原生 macOS Swift 客户端（`NSVisualEffectView` + `WKWebView`）· iPhone Standalone PWA · 免开发者账号 Scriptable 桌面与锁屏小组件。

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
  <sub>基于 LaTeX / TikZ 排版生成（<a href="docs/assets/architecture.tex">architecture.tex</a>）— 多端界面 · 本地 API / SSE 核心 · 领域引擎 · 持久化与外部连接器。</sub>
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
<summary><strong>macOS 原生客户端（Swift / AppKit）</strong></summary>

```bash
bash clients/macos/build_and_run.sh --start-server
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
