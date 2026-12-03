<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/hero-dark.png" />
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/hero-light.png" />
  <img alt="Research Hub — Local-First Personal Research Cockpit" src="docs/assets/hero-dark.png" width="100%" />
</picture>

<br />

<p>
  <strong>English</strong> &nbsp;·&nbsp; <a href="README.zh-CN.md">简体中文</a> &nbsp;·&nbsp; <a href="#showcase">Showcase</a> &nbsp;·&nbsp; <a href="#features">Features</a> &nbsp;·&nbsp; <a href="#architecture">Architecture</a> &nbsp;·&nbsp; <a href="#quick-start">Quick Start</a> &nbsp;·&nbsp; <a href="DESIGN.md">DESIGN.md</a>
</p>

<p>
  A calm, <strong>local-first personal research cockpit</strong> for <strong>Embodied AI, World Models, Video Generation &amp; Deep Learning</strong>.<br />
  Pure Python stdlib + zero-build Web in a translucent <strong>Liquid Glass</strong> interface across Browser, macOS, iPhone PWA &amp; iOS Widgets.
</p>

</div>

---

## Showcase

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/showcase-desktop-dark.png" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/showcase-desktop-light.png" />
    <img alt="Research Hub Bento Cockpit — Adaptive Dark & Light Liquid Glass" src="docs/assets/showcase-desktop-dark.png" width="96%" />
  </picture>
  <br />
  <sub>Floating Liquid Glass capsules, 4-Agent live quota HUD, cluster GPU telemetry &amp; loss sparklines, CCF A deadlines, and daily paper radar.</sub>
</p>

<p align="center">
  <img alt="14-Section Deep Reader with Floating Outline Bar, Offline KaTeX, and Split AI Assistant" src="docs/assets/showcase-reader-dark.png" width="96%" />
  <br />
  <sub>14-section (§0–§13) deep reader with floating outline bar &amp; offline KaTeX · Resizable split AI assistant with paper context.</sub>
</p>

<table>
  <tr>
    <td width="64%" align="center" valign="top">
      <img alt="Spotlight Command Palette" src="docs/assets/spotlight-dark.png" width="100%" /><br />
      <sub><strong>Spotlight (<code>⌘K</code>)</strong> — Instant search across papers, deadlines, news, ideas &amp; actions.</sub>
    </td>
    <td width="36%" rowspan="3" align="center" valign="middle">
      <img alt="iPhone Standalone PWA" src="docs/assets/showcase-iphone-dark.png" width="100%" /><br />
      <sub><strong>iPhone Standalone PWA</strong> — Dynamic Island safe areas &amp; floating Liquid Glass dock.</sub>
    </td>
  </tr>
  <tr>
    <td align="center" valign="top">
      <img alt="Liquid Glass Switches & Settings" src="docs/assets/settings-switches-dark.png" width="100%" /><br />
      <sub><strong>Native Controls</strong> — 3-state Liquid Glass theme lock, iOS switches &amp; dual-mode Zotero.</sub>
    </td>
  </tr>
  <tr>
    <td align="center" valign="top">
      <img alt="Scriptable iOS Widget Studio" src="docs/assets/widget-studio-dark.png" width="100%" /><br />
      <sub><strong>iPhone Widgets (Scriptable)</strong> — Live 4-size preview (~1.1 KB ETag) &amp; one-click script copy.</sub>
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

## Features

- **Top-Venue Paper Radar & 14-Section Reader** — Scrapes [Embodied AI Radar](https://embodied-ai-radar.com/index.html) filtered by CCF 7th Edition & recent 3 editions (`AAAI / ACL / CVPR / ICCV / ICLR / ICML / NeurIPS` Oral/Spotlight/Highlight/Awards + `ACM MM` Best/Outstanding), with floating outline navigation and offline KaTeX (`§0–§13`).
- **Dual-Mode Zotero & Idea Bank** — Official Web API v3 direct push or API-key-free WebDAV inbox (`scripts/zotero_webdav_sync.py --watch`). Auto-extracts `§13 Follow-up Ideas` into `ideas.sqlite3` with immutable original excerpts, version history & cross-device sync.
- **Split-Screen AI Assistant & Multi-Agent Collab** — Non-occluding resizable pane (`Chat | Collab | Models | Quotas`) supporting **Claude Code, Antigravity, Codex, DeepSeek Harness** local accounts, official APIs, and relays, with parallel/staged Orca-style collaboration.
- **Real-Time Agent Quota HUD** — Auto-detects local agent CLIs, monitors live session/weekly quotas & relay balances, and pauses collaboration when an agent hits its limit.
- **GPU & Training Telemetry** — Monitors local `nvidia-smi`, SSH clusters, and remote push agents (`scripts/gpu_push_agent.py`) alongside live training metric curves.
- **Tech News, CCF A Deadlines & `⌘K` Spotlight** — Syncs **机器之心** (Wechat-Scholar RSS / custom relay), **在花科技圈** (public Telegram), and **CCFDDL** across 10 core CCF A conferences with timezone conversion.
- **Cross-Device Native Surfaces** — Desktop Browser · Native macOS Swift App (`NSVisualEffectView` + `WKWebView`) · iPhone Standalone PWA · Scriptable iOS Home & Lock Screen Widgets.

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/divider-light.svg" />
    <img alt="" src="docs/assets/divider-dark.svg" width="100%" />
  </picture>
</div>

## Architecture

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/arch-dark.png" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/arch-light.png" />
    <img alt="Research Hub System Architecture (LaTeX TikZ)" src="docs/assets/arch-dark.png" width="100%" />
  </picture>
  <br />
  <sub>Typeset in LaTeX / TikZ (<a href="docs/assets/architecture.tex">architecture.tex</a>) — Clients · Local API &amp; SSE Hub · Domain Engines · Storage &amp; External Connectors.</sub>
</p>

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/divider-light.svg" />
    <img alt="" src="docs/assets/divider-dark.svg" width="100%" />
  </picture>
</div>

## Quick Start

Zero external Python dependencies, zero frontend build step, zero database daemon.

```bash
git clone https://github.com/orbit-nomad/research-hub.git
cd research-hub
python3 -m server.app
```

Open **[http://127.0.0.1:8765](http://127.0.0.1:8765)** and press `⌘K` / `Ctrl+K`.

<details>
<summary><strong>macOS Native Client (Swift / AppKit)</strong></summary>

```bash
bash clients/macos/build_and_run.sh --start-server
```

</details>

<details>
<summary><strong>LAN / iPhone Standalone PWA &amp; Scriptable Widgets</strong></summary>

```bash
export RH_ACCESS_TOKEN="your-secret-token"
python3 -m server.app --host 0.0.0.0 --port 8765
```

- **iPhone PWA**: Open your URL in Safari → Share → **Add to Home Screen**.
- **iOS Widgets**: Open `#/settings/widget`, preview all 4 sizes, copy the auto-injected Scriptable script, and add it via the free **Scriptable** app.

</details>

<details>
<summary><strong>Zotero WebDAV Sync &amp; Remote GPU Telemetry</strong></summary>

```bash
# Mac Zotero Desktop 60s WebDAV inbox watcher
export RH_WEBDAV_PASSWORD="your-webdav-password"
python3 scripts/zotero_webdav_sync.py --webdav-url "https://dav.example.com/dav/" --user "you" --watch

# Remote NVIDIA GPU push reporter
curl -fsSL http://<hub-host>:8765/api/telemetry/agent-script -o gpu_push_agent.py
python3 gpu_push_agent.py --server http://<hub-host>:8765 --node gpu-node-1 --interval 10
```

</details>

---

<p align="center">
  <a href="LICENSE">MIT License</a> &nbsp;·&nbsp; <a href="DESIGN.md">Design System</a> &nbsp;·&nbsp; <a href="docs/PLAN.md">Technical Spec</a>
</p>
