<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/hero-dark.png" />
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/hero-light.png" />
  <img alt="Research Hub — macOS 26 & iOS 26 Apple Liquid Glass Research Cockpit" src="docs/assets/hero-dark.png" width="100%" />
</picture>

<br />

<p>
  <strong>English</strong> &nbsp;·&nbsp; <a href="README.zh-CN.md">简体中文</a> &nbsp;·&nbsp; <a href="#showcase">Showcase</a> &nbsp;·&nbsp; <a href="#features">Features</a> &nbsp;·&nbsp; <a href="#architecture">Architecture</a> &nbsp;·&nbsp; <a href="#quick-start">Quick Start</a> &nbsp;·&nbsp; <a href="DESIGN.md">DESIGN.md</a>
</p>

<p>
  A calm, <strong>local-first personal research cockpit</strong> for <strong>Embodied AI, World Models, Video Generation &amp; Deep Learning</strong>.<br />
  Pure Python stdlib backend + native <strong>macOS 26 &amp; iOS 26 Apple Liquid Glass</strong> SwiftUI client (<code>glassEffect()</code> &amp; <code>GlassEffectContainer</code>) + zero-build Web/PWA, featuring a <strong>CodexBar-inspired Multi-AI Quota Engine</strong> (including <strong>Gemini</strong>).
</p>

</div>

---

## Showcase

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/showcase-desktop-dark.png" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/showcase-desktop-light.png" />
    <img alt="Research Hub macOS 26 Native Liquid Glass Bento Cockpit" src="docs/assets/showcase-desktop-dark.png" width="96%" />
  </picture>
  <br />
  <sub>macOS 26 native <code>NavigationSplitView</code> floating Liquid Glass sidebar, <code>GlassEffectContainer</code> toolbar pills, multi-AI quota strip, cluster GPU telemetry &amp; loss curve, CCF A deadlines, and paper radar.</sub>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/showcase-codexbar-quota-dark.png" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/showcase-codexbar-quota-light.png" />
    <img alt="CodexBar-Inspired Multi-AI Quota Center and MenuBarExtra" src="docs/assets/showcase-codexbar-quota-dark.png" width="96%" />
  </picture>
  <br />
  <sub><strong>CodexBar-style Multi-AI Quota Center &amp; macOS <code>MenuBarExtra</code></strong> — 9 providers including <strong>Gemini</strong> (Pro / Flash / Flash Lite 24h tiers &amp; model chips), Claude Code, Codex, Antigravity, DeepSeek, GitHub Copilot, Cursor, OpenRouter, and Kimi with pace ticks &amp; Used/Remaining switch.</sub>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/showcase-reader-dark.png" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/showcase-reader-light.png" />
    <img alt="14-Section Deep Reader with Floating Outline Bar, Offline KaTeX, and Split AI Assistant" src="docs/assets/showcase-reader-dark.png" width="96%" />
  </picture>
  <br />
  <sub>14-section (§0–§13) deep reader with floating <code>GlassEffectContainer</code> outline bar &amp; offline KaTeX · Non-occluding native macOS <code>.inspector</code> split AI assistant with paper context and Gemini / Claude / Codex channel picker.</sub>
</p>

<table>
  <tr>
    <td width="64%" align="center" valign="top">
      <img alt="Spotlight Command Palette" src="docs/assets/spotlight-dark.png" width="100%" /><br />
      <sub><strong>Spotlight (<code>⌘K</code>)</strong> — Instant search across papers, deadlines, news, ideas, AI quotas &amp; actions.</sub>
    </td>
    <td width="36%" rowspan="3" align="center" valign="middle">
      <img alt="iOS 26 Native Liquid Glass iPhone App" src="docs/assets/showcase-iphone-dark.png" width="100%" /><br />
      <sub><strong>iOS 26 Native &amp; iPhone PWA</strong> — Dynamic Island safe areas, Multi-AI quota cards &amp; floating Liquid Glass <code>TabView</code> dock.</sub>
    </td>
  </tr>
  <tr>
    <td align="center" valign="top">
      <img alt="Liquid Glass Switches & Settings" src="docs/assets/settings-switches-dark.png" width="100%" /><br />
      <sub><strong>Apple HIG Controls</strong> — 3-state Liquid Glass theme lock, per-provider switches, Used/Remaining quota mode &amp; dual-mode Zotero.</sub>
    </td>
  </tr>
  <tr>
    <td align="center" valign="top">
      <img alt="Scriptable iOS Widget Studio" src="docs/assets/widget-studio-dark.png" width="100%" /><br />
      <sub><strong>iPhone Widgets (Scriptable)</strong> — Live 4-size preview (~1.1 KB ETag, including Gemini &amp; Copilot rows) &amp; one-click script copy.</sub>
    </td>
  </tr>
</table>

<sub>Visual showcases are reproducibly generated via Python (<a href="docs/assets/generate_native_showcases.py">generate_native_showcases.py</a>).</sub>

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/divider-light.svg" />
    <img alt="" src="docs/assets/divider-dark.svg" width="100%" />
  </picture>
</div>

## Features

- **Native macOS 26 & iOS 26 Apple Liquid Glass UI (`clients/apple/`)** — Built with official SwiftUI **`glassEffect(_:in:)`**, **`GlassEffectContainer`**, **`glassEffectID(_:in:)`**, `.buttonStyle(.glass)` / `.glassProminent`, and CodexBar-calibrated frosted glass material:
  - **macOS 26**: `NavigationSplitView` floating sidebar, unified toolbar glass clusters, non-occluding `.inspector(isPresented:)` AI Assistant, CodexBar-style **`MenuBarExtra`** live multi-AI quota dropdown, `⌘K` Spotlight sheet, and native `Settings` scene.
  - **iOS 26**: Native `TabView` with `.tabBarMinimizeBehavior(.onScrollDown)` floating Liquid Glass tab bar, `NavigationStack`, `.presentationDetents([.medium, .large])` assistant sheet, and pull-to-refresh.
- **CodexBar-Inspired Multi-AI Quota Engine (9 Providers + Gemini)** — Completely modeled after [steipete/CodexBar](https://github.com/steipete/CodexBar) in pure Python stdlib:
  - **Gemini**: Reads `~/.gemini/oauth_creds.json` & `~/.gemini/settings.json`, calls Google Cloud Code Private API (`loadCodeAssist` + `retrieveUserQuota`), and parses **Pro (24h)**, **Flash (24h)**, and **Flash Lite (24h)** windows plus per-model quota chips.
  - **Claude Code & Codex**: Native OAuth usage probes (`api.anthropic.com/api/oauth/usage` & `chatgpt.com/backend-api/wham/usage` + Codex credits), Orca account rate limits, and local Codex session JSONL fallback.
  - **Antigravity, DeepSeek, GitHub Copilot, Cursor, OpenRouter & Kimi**: Native local/API/balance probes (Copilot `copilot_internal/user`, DeepSeek paid/granted breakdown, OpenRouter key limits, Moonshot balance) plus automatic optional **`codexbar` CLI bridge**.
  - **Pace Analytics & Controls**: Window elapsed pace markers (`pace_pct`, `pace_delta_pct`, `pace_status`), `Used %` vs `Remaining %` display toggle (`quota.display_mode`), per-provider enable/disable switches, and auto-pause exhaustion gate.
- **Top-Venue Paper Radar & 14-Section Reader** — Scrapes [Embodied AI Radar](https://embodied-ai-radar.com/index.html) filtered by CCF 7th Edition & recent 3 editions (`AAAI / ACL / CVPR / ICCV / ICLR / ICML / NeurIPS` Oral/Spotlight/Highlight/Awards + `ACM MM` Best/Outstanding), with floating outline navigation and offline KaTeX (`§0–§13`).
- **Dual-Mode Zotero & Idea Bank** — Official Web API v3 direct push or API-key-free WebDAV inbox (`scripts/zotero_webdav_sync.py --watch`). Auto-extracts `§13 Follow-up Ideas` into `ideas.sqlite3` with immutable original excerpts, version history & cross-device sync.
- **Split-Screen AI Assistant & Multi-Agent Collab** — Non-occluding pane (`Chat | Collab | Models | Quotas`) supporting **Claude Code, Codex, Gemini, Antigravity, DeepSeek Harness, Copilot, Cursor, OpenRouter, Kimi**, official APIs, and relays with parallel/staged Orca-style collaboration.
- **GPU Telemetry, Tech News & CCF A Deadlines** — Monitors local `nvidia-smi`, SSH clusters, and remote push agents (`scripts/gpu_push_agent.py`) alongside live training loss curves, **机器之心**, **在花科技圈**, and **CCFDDL** deadlines.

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
  <sub>Typeset in LaTeX / TikZ (<a href="docs/assets/architecture.tex">architecture.tex</a>) — Native Apple macOS 26 / iOS 26 &amp; Web Clients · Local API &amp; SSE Hub · Multi-AI CodexBar Quota &amp; Domain Engines · SQLite Storage.</sub>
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
<summary><strong>macOS 26 &amp; iOS 26 Native Apple Liquid Glass Client (Swift 6 / SwiftUI)</strong></summary>

```bash
# Build & launch native macOS 26 SwiftUI app (with glassEffect(), GlassEffectContainer & MenuBarExtra)
bash clients/macos/build_and_run.sh --start-server

# CI / build only
bash clients/macos/build_and_run.sh --build-only

# Universal macOS 26 + iOS 26 Xcode project (via SwiftPM or XcodeGen)
open clients/apple/Package.swift
# or: cd clients/apple && xcodegen generate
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
