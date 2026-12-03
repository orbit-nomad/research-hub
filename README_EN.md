<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/hero-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="docs/hero-light.svg" />
  <img src="docs/hero-dark.svg" alt="Research Hub · Personal AI Research Command Center" width="100%" />
</picture>

<br /><br />

<p>
  <a href="README.md"><img src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-%E5%88%87%E6%8D%A2-e5e5ea?style=for-the-badge&logoColor=1d1d1f" alt="Switch to Simplified Chinese" /></a>
  <a href="README_EN.md"><img src="https://img.shields.io/badge/English-Active-1d1d1f?style=for-the-badge" alt="English" /></a>
</p>

<p>
  <img src="https://img.shields.io/badge/macOS-SwiftUI%20%2B%20AppKit-2c2c2e?style=flat-square&logo=apple&logoColor=white" alt="macOS" />
  <img src="https://img.shields.io/badge/iPhone%20%2F%20iPad-Standalone%20PWA-2c2c2e?style=flat-square&logo=safari&logoColor=white" alt="iPhone PWA" />
  <img src="https://img.shields.io/badge/Backend-Python%203.10%2B%20%7C%20SQLite-2c2c2e?style=flat-square&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/Frontend-Zero--Build%20Web-2c2c2e?style=flat-square" alt="Zero-Build" />
  <img src="https://img.shields.io/badge/Design-Colorless%20Liquid%20Glass-2c2c2e?style=flat-square" alt="Design System" />
</p>

<p>
  <a href="#system-architecture">Architecture</a> &nbsp;·&nbsp;
  <a href="#key-features">Features</a> &nbsp;·&nbsp;
  <a href="#visual-tour">Visual Tour</a> &nbsp;·&nbsp;
  <a href="#platform-matrix">Platforms</a> &nbsp;·&nbsp;
  <a href="#30-second-quick-start">Quick Start</a> &nbsp;·&nbsp;
  <a href="#deployment-recipes">Deployment</a> &nbsp;·&nbsp;
  <a href="#documentation">Docs</a>
</p>

<br />

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/preview-dark.png" />
  <source media="(prefers-color-scheme: light)" srcset="docs/preview-light.png" />
  <img src="docs/preview-dark.png" alt="Research Hub Overview" width="100%" />
</picture>

<br />
<sub><i>Automatically adapts to your GitHub theme · Pure colorless Liquid Glass research workbench</i></sub>

<br /><br />

<table>
  <tr>
    <td align="center" width="25%"><strong>Zero Build Deps</strong><br /><sub>Pure Python + native Web, run instantly</sub></td>
    <td align="center" width="25%"><strong>14-Section Paper Reader</strong><br /><sub>Mentor Global Cognition + KaTeX math</sub></td>
    <td align="center" width="25%"><strong>Multi-Agent Quota HUD</strong><br /><sub>Live local CLIs &amp; API relays side by side</sub></td>
    <td align="center" width="25%"><strong>Unified Multi-Device</strong><br /><sub>Native macOS · iPhone PWA · Desktop</sub></td>
  </tr>
</table>

</div>

<br />

> [!NOTE]
> Built for researchers working on embodied AI, world models, video generation, and deep learning, **Research Hub** unifies **live multi-Agent AI quota monitoring, GPU & experiment telemetry, CCF-A deadlines, 14-section verified paper digests, tech news, Idea Bank, and a split-view multi-model assistant** in one local-first, zero-build command center.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/divider-light.svg" />
    <img src="docs/divider-dark.svg" alt="" width="100%" />
  </picture>
</p>

## System Architecture

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/architecture-dark.jpg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/architecture-light.jpg" />
    <img src="docs/architecture-dark.jpg" alt="Research Hub System Architecture" width="100%" />
  </picture>
  <br />
  <sub><i>Adaptive Dark/Light architecture illustration · Every client shares one lightweight Python backend</i></sub>
</div>

<br />

<table>
  <tr>
    <td width="33.3%" valign="top">
      <strong>① Multi-Platform Clients</strong>
      <p>Native macOS app (SwiftUI + AppKit + Notch HUD), iPhone / iPad Standalone PWA, and desktop Web browsers sync against the same backend over HTTPS or Tailscale.</p>
    </td>
    <td width="33.3%" valign="top">
      <strong>② Lightweight Python Core</strong>
      <p>Single-node <code>scripts/server.py</code> handles REST APIs, ETag conditional sync, and auth; SQLite + atomic JSON snapshots store runs, quotas, chats, and ideas; built-in parallel 3-role synthesis engine.</p>
    </td>
    <td width="33.3%" valign="top">
      <strong>③ Infrastructure &amp; Feeds</strong>
      <p>GPU servers stream telemetry through a crash-safe SQLite offline spool; concurrent probing reads Codex / Claude CLI &amp; API relay quotas; scheduled sync ingests CCFDDL, news, top-venue papers, and exports to Zotero.</p>
    </td>
  </tr>
</table>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/divider-light.svg" />
    <img src="docs/divider-dark.svg" alt="" width="100%" />
  </picture>
</p>

## Key Features

<table>
  <tr>
    <td width="33.3%" valign="top">
      <h4>Colorless Liquid Glass System</h4>
      <p>Persistent Dark / Light / System themes with zero blue cast. The window shell, module panels, and cards share opacity and blur controls. The glass treatment follows macOS menus and popovers. Text uses system fonts, including SF Pro and PingFang SC on Apple devices, while data uses monospace. In desktop settings, the Zotero and Remote Connection cards stack alongside the Appearance card with aligned top and bottom edges.</p>
      <sub>→ <a href="DESIGN.md">Design System Specification (DESIGN.md)</a></sub>
    </td>
    <td width="33.3%" valign="top">
      <h4>Live Multi-Agent Quota HUD</h4>
      <p>Compact top strip monitors every locally connected AI Agent (Codex CLI, Claude Code CLI, Gemini CLI, and API accounts) side-by-side with multi-window bars, reset countdowns, and one-click concurrent probing.</p>
      <sub>→ <a href="docs/quota.md">Quota Monitoring Guide</a></sub>
    </td>
    <td width="33.3%" valign="top">
      <h4>Global Cognition Paper Reader</h4>
      <p>Cross-verifies Embodied AI Radar with official CCF-A programs. Features mentor-grade <b>Section 0: Global Cognition</b> (Problem, First-Principles Insight, Evidence, Inspiration), sticky TOC, KaTeX math, and Zotero export.</p>
      <sub>→ <a href="scripts/papers/prompt.md">14-Section Digest Prompt</a></sub>
    </td>
  </tr>
  <tr>
    <td width="33.3%" valign="top">
      <h4>Resizable Split-View AI Sidebar</h4>
      <p>Docks cleanly beside the workbench with a draggable width handle; supports paper-grounded Q&amp;A, parallel 3-role collaboration (Analyst + Reviewer → Editor), official CLI logins, and multi-account API relays.</p>
      <sub>→ <a href="docs/providers.md">Providers &amp; Relays Guide</a></sub>
    </td>
    <td width="33.3%" valign="top">
      <h4>Experiment &amp; GPU Telemetry</h4>
      <p>Wrap any training command or Slurm script to stream logs, progress, and multi-host NVIDIA GPU utilization, VRAM, and temperature via a crash-safe SQLite offline spool queue.</p>
      <sub>→ <a href="scripts/experiments/README.md">Experiment &amp; GPU Setup</a></sub>
    </td>
    <td width="33.3%" valign="top">
      <h4>Deadlines, News, Ideas &amp; ⌘K</h4>
      <p>Focused CCF-A deadlines exclusively for Embodied AI, World Models, Video Generation &amp; Deep Learning (CVPR, ICCV, NeurIPS, ICML, ICLR, AAAI, IJCAI, ACL, SIGGRAPH, ACM MM); paginated news with first-paragraph leads; Idea Bank archiving; Spotlight <code>⌘K</code> palette.</p>
      <sub>→ <a href="scripts/feeds/README.md">Feed Sources &amp; Sync</a></sub>
    </td>
  </tr>
</table>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/divider-light.svg" />
    <img src="docs/divider-dark.svg" alt="" width="100%" />
  </picture>
</p>

## Visual Tour

### Dual-Theme Pure Colorless Glass

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/preview-dark.png" alt="Dark Mode Overview" />
      <br /><sub><b>Dark Mode</b> · Neutral smoked obsidian glass &amp; aligned 3×2 Bento Grid</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/preview-light.png" alt="Light Mode Overview" />
      <br /><sub><b>Light Mode</b> · Pure crystal frosted glass with restrained semantic accents</sub>
    </td>
  </tr>
</table>

### Live Agent Quota HUD & Split-View AI Sidebar

<table>
  <tr>
    <td width="63%" align="center">
      <img src="docs/preview-sidebar.png" alt="Split-View AI Sidebar and All-Agents Quota List" />
    </td>
    <td width="37%" valign="middle">
      <h4>Non-Blocking Side-by-Side Research Flow</h4>
      <ul>
        <li><b>Draggable Width Handle</b>: Subtle left-edge resize grip; double-click resets to default width.</li>
        <li><b>Single-Line Segmented Tabs</b>: Crisp Apple-style 4-tab switcher with zero wrapping.</li>
        <li><b>All-Agents Quota Glance</b>: Click any Agent card on Overview to jump straight to its reported quota windows.</li>
        <li><b>Unified Semantic Meters</b>: Green healthy · amber warning (≥75%) · red critical (≥95%).</li>
      </ul>
    </td>
  </tr>
</table>

### Spotlight `⌘K` Palette & iPhone Standalone PWA

<table>
  <tr>
    <td width="66%" align="center">
      <img src="docs/preview-cmdk.png" alt="Spotlight-Style ⌘K Command Palette" />
      <br /><sub><b>⌘K Command Palette</b> · Search papers, deadlines, news &amp; ideas, toggle themes, or probe quotas</sub>
    </td>
    <td width="34%" align="center">
      <img src="docs/preview-mobile.png" alt="iPhone Standalone PWA" width="228" />
      <br /><sub><b>iPhone PWA</b> · Edge-to-edge full screen, Dynamic Island safe areas &amp; pinned tab bar</sub>
    </td>
  </tr>
</table>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/divider-light.svg" />
    <img src="docs/divider-dark.svg" alt="" width="100%" />
  </picture>
</p>

## Platform Matrix

| Capability | Native macOS App | iPhone / iPad PWA | Desktop Browser |
| --- | :---: | :---: | :---: |
| Pure Colorless Liquid Glass (Dark / Light / System) | ✅ | ✅ | ✅ |
| Notch HUD / Home Screen Widgets | ✅ Native Notch HUD | ✅ Scriptable Large/Med/Small/Lock | Web Pill HUD |
| Live Multi-Agent Quota HUD & One-Click Probe | ✅ | ✅ | ✅ |
| Resizable Split-View AI Sidebar & 3-Role Team | ✅ | Full-Screen Glass Sheet | ✅ |
| 14-Section Paper Reader (Global Cognition + KaTeX + Zotero) | ✅ | ✅ | ✅ |
| Spotlight `⌘K` Command Palette | ✅ | Search Trigger | ✅ |
| Zero Paid Apple Developer Account (Free Local Ad-hoc) | ✅ | ✅ | ✅ |

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/divider-light.svg" />
    <img src="docs/divider-dark.svg" alt="" width="100%" />
  </picture>
</p>

## 30-Second Quick Start

Requires **Python 3.10+** on macOS or Linux. Frontend assets, verified paper snapshots, and offline KaTeX fonts ship inside the repository—**no npm build step, no database server, and no API keys needed to explore**.

```bash
git clone https://github.com/orbit-nomad/research-hub.git
cd research-hub
python3 -m scripts.server
```

Open **http://127.0.0.1:3000** in your browser.

> [!TIP]
> By default, news and deadlines sync every 30 minutes and the paper radar refreshes daily at `08:00` CST (UTC+8). To browse bundled snapshots offline without network refreshes, run `python3 -m scripts.server --no-updates`.

### Keyboard Shortcuts

| Shortcut | Action |
| --- | --- |
| `⌘K` / `Ctrl+K` | Toggle Spotlight-style global command & search palette |
| `↑` / `↓` + `Enter` | Navigate and execute palette results |
| `Esc` | Dismiss command palette, paper reader modal, or AI sidebar |
| Drag sidebar edge / Double-click | Resize AI sidebar smoothly / reset to default width |

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/divider-light.svg" />
    <img src="docs/divider-dark.svg" alt="" width="100%" />
  </picture>
</p>

## Deployment Recipes

<details>
<summary><b>1. Serve Over HTTPS / Tailscale (Multi-Device Sync)</b></summary>

<br />

Run the backend on an always-on host, configure a read password (username `hub`) and agent ingest token, then reverse-proxy HTTPS traffic to `127.0.0.1:3000`:

```bash
read -rsp 'Read password: ' RESEARCH_HUB_PASSWORD && echo
read -rsp 'Agent token: ' RESEARCH_HUB_AGENT_TOKEN && echo
export RESEARCH_HUB_PASSWORD RESEARCH_HUB_AGENT_TOKEN
export RESEARCH_HUB_PUBLIC_URL="https://hub.example.com" # Optional: one-click iPhone URL copy
python3 -m scripts.server
```

```caddyfile
hub.example.com {
    reverse_proxy 127.0.0.1:3000
}
```

</details>

<details>
<summary><b>2. Install as an iPhone Standalone PWA</b></summary>

<br />

1. Open your HTTPS URL in iPhone Safari and sign in (username `hub` + password).
2. Tap **Share → Add to Home Screen** (ensure **Open as Web App** is enabled).
3. Launch from the Home Screen icon for full-screen navigation with Dynamic Island safe areas and a pinned frosted bottom tab bar.

</details>

<details>
<summary><b>3. Connect GPU Training Servers (Slurm &amp; Offline Spool Ready)</b></summary>

<br />

Check out the repository on each GPU machine and export `RESEARCH_HUB_URL` plus the matching `RESEARCH_HUB_AGENT_TOKEN`:

```bash
# Wrap any training script (tracks logs, progress, and preserves exit code)
python3 -m scripts.experiments.agent run --name baseline -- python3 -u train.py

# Continuously monitor NVIDIA GPU utilization, VRAM, and temperature
python3 -m scripts.experiments.agent monitor
```

See [experiments/README.md](scripts/experiments/README.md) for details.

</details>

<details>
<summary><b>4. Native macOS App Build (Notch HUD + Free Local Ad-hoc Signing)</b></summary>

<br />

Pure native **SwiftUI + AppKit + WKWebView** with a hover-expandable Notch HUD, window pinning, cross-Space persistence, launch-at-login, and free local Ad-hoc signing. See [Apple/README.md](Apple/README.md).

</details>

<details>
<summary><b>5. Manual Feed Sync &amp; Linux systemd Service</b></summary>

<br />

Trigger manual refreshes (generating fresh digests requires Poppler `pdftotext` and a configured AI provider):

```bash
python3 -m scripts.feeds.sync
python3 -m scripts.papers.refresh --discover-only
python3 -m scripts.papers.refresh
```

Host persistently on Linux with the bundled systemd user unit (runtime state lives in `data/`, configurable via `RESEARCH_HUB_DATA_DIR`):

```bash
install -d -m 700 ~/.config/research-hub
touch ~/.config/research-hub/server.env && chmod 600 ~/.config/research-hub/server.env
# Populate RESEARCH_HUB_PASSWORD, RESEARCH_HUB_AGENT_TOKEN, and PATH containing local AI CLIs
install -Dm644 deploy/research-hub.service ~/.config/systemd/user/research-hub.service
systemctl --user daemon-reload
systemctl --user enable --now research-hub.service
```

</details>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/divider-light.svg" />
    <img src="docs/divider-dark.svg" alt="" width="100%" />
  </picture>
</p>

## Documentation

| Area | Links |
| --- | --- |
| **Design &amp; Native Clients** | [DESIGN.md (Design System Spec)](DESIGN.md) · [Apple/README.md (macOS App Build)](Apple/README.md) · [ios/README.md (iPhone Scriptable Widgets)](ios/README.md) |
| **AI &amp; Quotas** | [docs/providers.md (Relays &amp; CLI Accounts)](docs/providers.md) · [docs/quota.md (Quota Monitoring)](docs/quota.md) |
| **Research Pipelines** | [experiments/README.md (GPU &amp; Run Tracking)](scripts/experiments/README.md) · [feeds/README.md (News &amp; Deadlines)](scripts/feeds/README.md) |
| **Papers &amp; Zotero** | [papers/README.md (Selection Pipeline)](scripts/papers/README.md) · [papers/prompt.md (14-Section Digest Prompt)](scripts/papers/prompt.md) · [docs/zotero-webdav.md (Zotero Sync)](docs/zotero-webdav.md) |

<br />

<div align="center">
  <sub>Crafted for deep research focus · Built by <a href="https://github.com/orbit-nomad">orbit-nomad</a> · Inspired by Apple HIG, Linear, <a href="https://github.com/jazzenchen/agent-hud-open">Agent HUD</a> &amp; <a href="https://github.com/stablyai/orca">Orca</a></sub>
</div>

## MIT License

You may use, modify, and distribute Research Hub, including for commercial purposes. Copies or substantial portions of the software must retain the original copyright and permission notices. The software is provided as is. See the [full MIT License](LICENSE).
