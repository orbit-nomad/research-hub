<div align="center">

<img src="web/assets/orbit.svg" width="56" height="56" alt="Research Hub Logo" />

# Research Hub

**Personal Multi-Platform AI Research Command Center**  
**Apple Liquid Glass × Linear × Agent HUD**

<p>
  <a href="README.md">简体中文</a> · <strong>English</strong>
</p>

<p>
  <img src="https://img.shields.io/badge/macOS-SwiftUI%20%2B%20AppKit-1d1d1f?style=flat-square&logo=apple&logoColor=white" alt="macOS" />
  <img src="https://img.shields.io/badge/iPhone%20%2F%20iPad-Standalone%20PWA-1d1d1f?style=flat-square&logo=safari&logoColor=white" alt="iPhone PWA" />
  <img src="https://img.shields.io/badge/Backend-Python%203.10%2B%20%7C%20SQLite-1d1d1f?style=flat-square&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/Frontend-Zero--Build%20Web-1d1d1f?style=flat-square" alt="Zero-Build" />
</p>

<p>
  <a href="#key-features">Key Features</a> ·
  <a href="#interface-gallery">Gallery</a> ·
  <a href="#quick-start">Quick Start</a> ·
  <a href="#remote-access--gpu-integration">Remote &amp; GPU Setup</a> ·
  <a href="#documentation">Documentation</a>
</p>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/preview-dark.png" />
  <source media="(prefers-color-scheme: light)" srcset="docs/preview-light.png" />
  <img src="docs/preview-dark.png" alt="Research Hub Overview" width="100%" />
</picture>

</div>

---

## Overview

**Research Hub** unifies **live multi-Agent AI quota monitoring, GPU & training experiment telemetry, CCF-A conference deadlines, verified top-venue paper digests, tech news, Idea Bank, and a split-view AI research assistant** inside a cohesive, pure colorless Liquid Glass workbench.

- **One Backend, Every Device**: Native macOS app (SwiftUI + AppKit + WKWebView), iPhone / iPad Standalone PWA, and desktop Web all share a single lightweight Python + SQLite server.
- **Zero-Build, Local-First**: No npm bundling, no external database server, and no paid Apple Developer signing required—clone and run `python3 server.py` immediately.

---

## Key Features

| Module | Highlights |
| --- | --- |
| **Colorless Liquid Glass System** | Persistent Dark / Light / System themes with zero blue cast; unified opacity slider and blur toggle propagate smoothly across the window shell, every module panel, and every sub-card. See [DESIGN.md](DESIGN.md). |
| **Live Multi-Agent Quota HUD** | Monitor all locally connected AI Agents (Codex CLI, Claude Code CLI, Gemini CLI, and API accounts) side-by-side at the top of Overview with multi-window usage bars, reset countdowns, one-click concurrent quota probing, and optional auto-`hi` reset pings. |
| **Paper Radar & Global Cognition** | Cross-verifies Embodied AI Radar with official CCF-A programs (NeurIPS, ICML, CVPR, ICCV, ICLR, AAAI, ACL). Includes a 14-section structured digest featuring **Section 0: Global Cognition** (Problem, First-Principles Insight, Evidence, Research Inspiration), sticky TOC, KaTeX math rendering, and one-click Zotero export. |
| **Resizable Split-View AI Assistant** | Opens as a non-blocking docked right sidebar with a draggable width handle; supports paper-grounded Q&A, parallel 3-role multi-model collaboration (Analyst + Independent Reviewer → Synthesis Editor, inspired by [Orca](https://github.com/stablyai/orca)), official CLI logins, and multi-account custom API relays. |
| **Experiment & GPU Telemetry** | Wrap any training script to auto-register runs, stream logs, and track progress with a crash-safe SQLite offline spool queue that replays events in order after network outages; continuous NVIDIA GPU utilization, VRAM, and temperature monitoring. |
| **CCF-A Deadlines & Tech News** | Collapsible domain filter menu (defaults to `AI`) with 3-tier urgency countdowns in your local timezone; paginated tech news feed with source filtering and full first-paragraph lead capture. |
| **Idea Bank & `⌘K` Command Palette** | Automatically archives research ideas from Section 13 of each paper digest with cross-device editing; press **`⌘K` / `Ctrl+K`** anywhere to open a Spotlight-style colorless glass palette to search papers, deadlines, news, ideas, toggle themes, or probe Agent quotas. |

---

## Interface Gallery

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/preview-dark.png" alt="Dark Mode Overview" />
      <br /><sub><strong>Dark Mode</strong> · Colorless smoked glass &amp; aligned 3×2 Bento Grid</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/preview-light.png" alt="Light Mode Overview" />
      <br /><sub><strong>Light Mode</strong> · Pure crystal frosted glass &amp; Agent HUD</sub>
    </td>
  </tr>
  <tr>
    <td width="64%" align="center">
      <img src="docs/preview-cmdk.png" alt="⌘K Command Palette" />
      <br /><sub><strong>Spotlight-Style ⌘K Palette</strong> · Instant search &amp; quick commands</sub>
    </td>
    <td width="36%" align="center">
      <img src="docs/preview-mobile.png" alt="iPhone Standalone PWA" width="230" />
      <br /><sub><strong>iPhone Standalone PWA</strong> · Edge-to-edge layout &amp; pinned tab bar</sub>
    </td>
  </tr>
</table>

---

## Quick Start

### 1. Run Locally

Requires **Python 3.10+** on macOS or Linux. Frontend assets, verified paper snapshots, and offline KaTeX fonts are bundled—no API keys are required just to browse the workbench.

```bash
git clone https://github.com/orbit-nomad/research-hub.git
cd research-hub
python3 server.py
```

Open **http://127.0.0.1:3000**.

- By default, news & deadlines sync every 30 minutes and the paper radar refreshes daily at 08:00 CST (UTC+8);
- To browse existing snapshots offline without triggering network updates: `python3 server.py --no-updates`.

### 2. Native macOS App (Notch HUD + Full Workbench)

Built with native SwiftUI + AppKit + WKWebView, supporting a hover-expandable Notch HUD, always-on-top pinning, cross-Space visibility, launch at login, and free local Ad-hoc signing. See [Apple/README.md](Apple/README.md).

---

## Remote Access & GPU Integration

### Serve Over HTTPS / Tailscale

Run the backend on an always-on host, set a read password and an agent ingest token, and reverse-proxy HTTPS traffic to `127.0.0.1:3000`:

```bash
read -rsp 'Read password: ' RESEARCH_HUB_PASSWORD && echo
read -rsp 'Agent token: ' RESEARCH_HUB_AGENT_TOKEN && echo
export RESEARCH_HUB_PASSWORD RESEARCH_HUB_AGENT_TOKEN
export RESEARCH_HUB_PUBLIC_URL="https://hub.example.com" # Optional: canonical iPhone PWA URL
python3 server.py
```

Example Caddyfile:

```caddyfile
hub.example.com {
    reverse_proxy 127.0.0.1:3000
}
```

### Install as an iPhone PWA

1. Open your HTTPS URL in iPhone Safari and sign in (username `hub` + your password).
2. Tap **Share → Add to Home Screen** (ensure **Open as Web App** is enabled).
3. Launch from the Home Screen icon for a standalone full-screen experience with Dynamic Island safe areas and a native frosted bottom tab bar.

### Connect GPU Training Servers

On each GPU machine, check out the repository and set `RESEARCH_HUB_URL` and the matching `RESEARCH_HUB_AGENT_TOKEN`:

```bash
# Wrap any training command (works inside Slurm jobs)
python3 -m experiments.agent run --name baseline -- python3 -u train.py

# Continuously monitor idle/busy NVIDIA GPUs
python3 -m experiments.agent monitor
```

See [experiments/README.md](experiments/README.md) for full options.

---

## Data Sources & Manual Refresh

| Section | Source | Details |
| --- | --- | --- |
| **Deadlines** | [CCFDDL](https://ccfddl.com/) CCF-A series | Collapsible domain filter, local timezone countdowns, abstract deadlines |
| **Tech News** | JiQiZhiXin (Wechat-Scholar RSS) & `@zaihuapd` | Source filter, pagination, complete first-paragraph lead capture |
| **Paper Radar** | Embodied AI Radar × Official CCF-A Programs | 14-section digest (with Section 0 Global Cognition), KaTeX math, Zotero sync |

Run refreshes manually (generating new digests requires Poppler `pdftotext` and a configured AI provider):

```bash
python3 -m feeds.sync
python3 papers/refresh.py --discover-only
python3 papers/refresh.py
```

---

## Persistence & Systemd Hosting

Runtime state lives under the gitignored `data/` directory (overridable via `RESEARCH_HUB_DATA_DIR`). Experiments, chats, quotas, and ideas use SQLite; content feeds publish via atomic JSON replacement.

On Linux, use the bundled systemd user unit:

```bash
install -d -m 700 ~/.config/research-hub
touch ~/.config/research-hub/server.env && chmod 600 ~/.config/research-hub/server.env
# Add RESEARCH_HUB_PASSWORD, RESEARCH_HUB_AGENT_TOKEN, and PATH containing local AI CLIs
install -Dm644 deploy/research-hub.service ~/.config/systemd/user/research-hub.service
systemctl --user daemon-reload
systemctl --user enable --now research-hub.service
```

---

## Documentation

- 🎨 [Unified Design System Specification (`DESIGN.md`)](DESIGN.md)
- 🍎 [macOS Native App Build & Setup](Apple/README.md)
- 🤖 [AI Providers, Relays & CLI Accounts](docs/providers.md)
- 📊 [AI Agent Quota Monitoring & Auto-Reset](docs/quota.md)
- 📚 [Zotero API & WebDAV Inbox Sync](docs/zotero-webdav.md)
- 🖥️ [Experiment & GPU Telemetry Setup](experiments/README.md)
- 📰 [News & Deadlines Feed Sources](feeds/README.md)
- 📑 [Paper Selection Pipeline](papers/README.md) · [14-Section Digest Prompt](papers/prompt.md)
