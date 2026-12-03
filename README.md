<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/hero-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/hero-light.svg" />
  <img alt="Research Hub — Local-First Personal Research Cockpit" src="docs/assets/hero-dark.svg" width="100%" />
</picture>

<br />

<p>
  <strong>English</strong> &nbsp;·&nbsp; <a href="README.zh-CN.md">简体中文</a> &nbsp;·&nbsp; <a href="#visual-showcase">Visual Showcase</a> &nbsp;·&nbsp; <a href="#platform-matrix">Platforms</a> &nbsp;·&nbsp; <a href="#architecture">Architecture</a> &nbsp;·&nbsp; <a href="#quick-start">Quick Start</a> &nbsp;·&nbsp; <a href="DESIGN.md">DESIGN.md</a>
</p>

<p>
  <img alt="Python 3.9–3.13 Stdlib Only" src="https://img.shields.io/badge/Python-3.9%E2%80%933.13%20Stdlib%20Only-18181b?style=flat-square&labelColor=09090b" />
  <img alt="Frontend Zero Build" src="https://img.shields.io/badge/Frontend-Zero%20Build%20Native%20Web-18181b?style=flat-square&labelColor=09090b" />
  <img alt="Storage Dual SQLite WAL" src="https://img.shields.io/badge/Storage-Dual%20SQLite%20WAL-18181b?style=flat-square&labelColor=09090b" />
  <img alt="Tests 86 Passing" src="https://img.shields.io/badge/Offline%20Tests-86%20Passing-248a3d?style=flat-square&labelColor=09090b" />
  <img alt="Widget ~1.1 KB" src="https://img.shields.io/badge/iOS%20Widget-~1.1%20KB%20ETag-18181b?style=flat-square&labelColor=09090b" />
  <img alt="License MIT" src="https://img.shields.io/badge/License-MIT-18181b?style=flat-square&labelColor=09090b" />
</p>

<p>
  <strong>One calm, local-first research cockpit</strong> crafted for <strong>Embodied AI, World Models, Video Generation &amp; Deep Learning</strong> researchers.<br />
  Pure Python standard library + zero-build native Web in an achromatic <strong>macOS 26 / iOS 26 Liquid Glass</strong> shell — unified across Browser, native macOS Swift App, iPhone Standalone PWA, and Scriptable Widgets.
</p>

<br />

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/showcase-desktop-dark.png" />
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/showcase-desktop-light.png" />
  <img alt="Research Hub Bento Cockpit — Adaptive Dark & Light Liquid Glass" src="docs/assets/showcase-desktop-dark.png" width="96%" />
</picture>

<br />
<sub><strong>Adaptive Pure Achromatic Liquid Glass</strong> — floating 20px-radius glass panes, concentric squircle geometry, and semantic-only live telemetry. Automatically matches GitHub Dark &amp; Light themes.</sub>

</div>

<br />

| **Zero Dependencies** | **86 / 86 Tests** | **14-Section KaTeX** | **4 Local AI Agents** | **~1.1 KB iOS Widget** |
| :---: | :---: | :---: | :---: | :---: |
| Pure Python stdlib + native ES modules, no npm/bundler, no DB server | Verified offline (`RH_OFFLINE=1`) across storage, security, HUD & sync | Offline KaTeX 0.16.11 + 20 local `.woff2` fonts + sticky scroll-spy TOC | Auto-detects Claude Code, Codex, Antigravity & DeepSeek Harness | Single `/api/widget` ETag payload powers Large, Medium, Small & Lock Screen |

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/divider-light.svg" />
    <img alt="" src="docs/assets/divider-dark.svg" width="100%" />
  </picture>
</div>

## Visual Showcase

### 14-Section Paper Deep Reader + Floating Non-Occluding Split AI Assistant

<p align="center">
  <img alt="14-Section Deep Reader with Sticky TOC, Offline KaTeX, and Resizable Floating Split AI Assistant" src="docs/assets/showcase-reader-dark.png" width="96%" />
  <br />
  <sub>
    <strong>Mentor-perspective §0–§13 deep reading</strong> with sticky frosted TOC and offline KaTeX math ·
    <strong>Floating resizable split assistant</strong> (permanent left-edge drag handle, double-click resets to 420 px), single-row 4-panel segmented lens (<code>Chat | Collab | Models | Quotas</code>), and auto-injected paper context pill.
  </sub>
</p>

### Spotlight (`⌘K`) · Native Liquid Glass Controls · iOS Widgets · iPhone Standalone PWA

<table>
  <tr>
    <td width="64%" align="center" valign="top">
      <img alt="Spotlight Command Palette" src="docs/assets/spotlight-dark.png" width="100%" /><br />
      <sub><strong>Zero-Delay Spotlight (<code>⌘K</code> / <code>Ctrl+K</code>)</strong> — Instant keyboard search across papers, CCF A deadlines, tech news, Idea Bank &amp; one-click actions.</sub>
    </td>
    <td width="36%" rowspan="3" align="center" valign="middle">
      <img alt="iPhone 16 Pro Standalone PWA with Floating Liquid Glass Tab Bar" src="docs/assets/showcase-iphone-dark.png" width="100%" /><br />
      <sub><strong>iPhone Standalone PWA</strong> — Dynamic Island safe areas, native touch discipline &amp; floating iOS 26 Liquid Glass Tab Bar.</sub>
    </td>
  </tr>
  <tr>
    <td align="center" valign="top">
      <img alt="Settings with iOS Liquid Glass Switches and 3-State Segmented Theme Control" src="docs/assets/settings-switches-dark.png" width="100%" /><br />
      <sub><strong>Native Tactile Controls</strong> — 3-state Liquid Glass appearance switcher, spring-elastic iOS toggle switches, and dual-mode Zotero archiving.</sub>
    </td>
  </tr>
  <tr>
    <td align="center" valign="top">
      <img alt="Scriptable iOS Widget Studio Live Preview" src="docs/assets/widget-studio-dark.png" width="100%" /><br />
      <sub><strong>Scriptable iOS Widget Studio</strong> — Real-time preview of Large Bento, Medium, Small &amp; Lock Screen widgets with one-click URL-injected script copy.</sub>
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

## Platform Matrix

| Surface | Technology | Highlights |
| :--- | :--- | :--- |
| **Desktop Browser** | Native HTML5 / CSS3 / ES Modules | Floating macOS 26 Liquid Glass panes, non-occluding drag-resizable AI assistant, `⌘K` Spotlight, 3-state System/Light/Dark lock |
| **macOS Native App** | Swift / AppKit + `NSVisualEffectView` + `WKWebView` | True behind-window macOS vibrancy (`/?native=macos`), translucent full-size titlebar, `⌘K` / `⌘R` menu bar, single-command `swiftc` build |
| **iPhone / iPad PWA** | Standalone Web App + Service Worker (`sw.js`) | Dynamic Island & Home Indicator safe areas, floating Liquid Glass Tab Bar, touch-gated hover, offline read cache |
| **iPhone Widgets** | Scriptable (`clients/ios/research_hub_widget.js`) | Zero Apple Developer account, ~1.1 KB `/api/widget` ETag payload, Large Bento / Medium / Small / Lock Screen, automatic iOS Dark/Light & offline cache |

---

## Core Capabilities

| # | Module | Highlights |
| :---: | :--- | :--- |
| **1** | **Top-Venue Paper Radar & 14-Section Deep Read** | Scrapes [Embodied AI Radar](https://embodied-ai-radar.com/index.html) and filters against **CCF 7th Edition** + latest 3 editions: **AAAI / ACL / CVPR / ICCV / ICLR / ICML / NeurIPS** main-track Oral / Spotlight / Highlight / Paper Awards & **ACM MM** Best / Outstanding Papers. Generates §0–§13 structured readings with offline KaTeX & live Semantic Scholar/arXiv §12 citations. |
| **2** | **Dual-Mode Zotero & Immutable Idea Bank** | **Official Web API v3** (direct server push, no Mac needed) or **WebDAV Inbox** (API-key-free RIS drop + `scripts/zotero_webdav_sync.py --watch` 60s Mac daemon with 3-layer dedup & offline catch-up). Every deep read automatically extracts **§13 Follow-up Ideas** into `data/ideas.sqlite3` with SQLite-trigger-enforced immutable excerpts, append-only version history, optimistic `base_revision` cross-device sync, and one-click restore. |
| **3** | **Split-Screen AI Assistant & Multi-Agent Collab** | Single-agent Bearer-SSE streaming chat + Orca-inspired **parallel & staged multi-agent collaboration** across **Claude Code, Codex, Antigravity, DeepSeek Harness**, Official APIs, and OpenAI/Anthropic relays — with automatic global pause when any agent exhausts quota. |
| **4** | **Real-Time Multi-Agent Quota HUD** | Auto-detects local `claude`, `codex`, `agy`, and `dsh` (`deepseek-harness`) installations, reads live 5h/weekly quota windows & official/relay balances, computes burn rate, and enforces a pre-dispatch quota gate. |
| **5** | **Training Telemetry & Multi-Node GPU** | Local `nvidia-smi`, validated SSH nodes, and standalone `scripts/gpu_push_agent.py` HTTP push reporter + idempotent `POST /api/telemetry/runs` & `POST /api/telemetry/metrics` with downsampled SVG loss sparklines. |
| **6** | **Tech News, CCF A Deadlines & Spotlight** | **机器之心** (Wechat-Scholar RSS + `RH_RSS_RELAY` fallback) + **在花科技圈** (public Telegram web preview, zero login) + **CCFDDL** 10 core CCF A venues (`CVPR / ICCV / NeurIPS / ICML / ICLR / AAAI / IJCAI / ACL / SIGGRAPH / ACM MM`) with local & original timezone conversion. |

<details>
<summary><strong>Explore the 14-Section Deep Reading Framework (§0–§13)</strong></summary>

| § | Section | Core Deliverable |
| :-: | :--- | :--- |
| **0** | **Global Cognition (全局认知)** | 3–5 min mentor mental model: Problem · First-Principles Insight · Evidence · Inspiration · One-Sentence Essence |
| **1** | **Problem & Value** | Inputs, outputs, task assumptions, beneficiary scenarios |
| **2** | **Prior Art & Gaps** | Closest prior work and concrete failure modes |
| **3** | **Reconstructing the Path** | Deriving the discovery from pre-paper clues only (zero hindsight bias) |
| **4** | **Core Intuition** | First-principles mechanism + independently verifiable toy example |
| **5** | **Method & Full Walkthrough** | Real paper instance traced step-by-step from input to output |
| **6** | **Mathematical Derivation** | Notation, intuition, offline KaTeX derivations, approximations & validity conditions |
| **7** | **Experiments vs. Claims** | `Question → Experiment Design → Answer` verification matrix |
| **8** | **Takeaways** | Transferable insights and generalization boundaries |
| **9** | **Most Fragile Assumptions** | Core assumptions that could flip conclusions + observable failure signals |
| **10** | **One-Week Minimal Repro** | Data, code/alternatives, baselines, compute budget, metrics & day-by-day plan |
| **11** | **Falsifiable Counterexamples** | Concrete inputs or control experiments designed to refute key claims |
| **12** | **Subsequent Work** | Live-retrieved separation of true follow-ups, concurrent work & author artifacts |
| **13** | **Follow-up Research Ideas** | Limitation-driven hypotheses, nearest-neighbor comparison, decisive experiments & kill criteria → **auto-synced to `ideas.sqlite3`** |

</details>

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/divider-light.svg" />
    <img alt="" src="docs/assets/divider-dark.svg" width="100%" />
  </picture>
</div>

## Architecture

```mermaid
flowchart LR
  subgraph Clients
    B[Desktop Browser]
    M[macOS Swift Liquid Glass App]
    P[iPhone / iPad Standalone PWA]
    W[iOS Scriptable Widgets]
    Z[zotero_webdav_sync.py]
    G[gpu_push_agent.py]
  end

  subgraph Server["server/ · Pure Python Stdlib (Single Process)"]
    APP["app.py · ThreadingHTTPServer + Scheduler + JobRunner"]
    PA[papers.py · Radar + 14-Sec Reader]
    ID[ideas.py · Versioned Idea Bank]
    AH[agents_hud.py · 4-Agent Quota HUD]
    AS[assistant.py · Chat + Multi-Agent Collab]
    TE[telemetry.py · GPU & Training Metrics]
    FE[feeds.py · News + CCFDDL]
    ZO[zotero.py · API v3 + WebDAV]
    WI[widget.py · <=2KB ETag Aggregator]
  end

  DB1[(data/research_hub.sqlite3)]
  DB2[(data/ideas.sqlite3)]

  B & M & P -->|HTTP JSON / Bearer SSE| APP
  W -->|GET /api/widget ETag| APP
  G -->|POST /api/telemetry/nodes/:id/report| APP
  APP --> PA & ID & AH & AS & TE & FE & ZO & WI
  PA -->|auto §13 sync| ID
  AS -->|quota gate| AH
  PA & AH & AS & TE & FE & ZO & WI --> DB1
  ID --> DB2
  ZO -->|RIS + sidecar| DAV[(WebDAV Inbox)]
  Z -->|60s poll + local dedup| DAV
```

---

## Quick Start

No `npm install`. No `pip install`. No Docker required.

```bash
git clone https://github.com/orbit-nomad/research-hub.git
cd research-hub
python3 -m server.app
```

Open **[http://127.0.0.1:8765](http://127.0.0.1:8765)** and press `⌘K` / `Ctrl+K` for Spotlight.

```bash
# Run the complete 86-test offline verification suite
RH_OFFLINE=1 python3 -m unittest discover -s tests -v
```

### Deployment & Integration Recipes

<details>
<summary><strong>1. Native macOS Liquid Glass App (Swift / AppKit, zero Xcode project)</strong></summary>

```bash
bash clients/macos/build_and_run.sh --build-only     # Compile ResearchHub.app with swiftc
bash clients/macos/build_and_run.sh --start-server   # Build, auto-start server & launch
```

</details>

<details>
<summary><strong>2. LAN / Tailscale iPhone PWA with Bearer Access Token</strong></summary>

```bash
export RH_ACCESS_TOKEN="your-strong-random-token"
export RH_PUBLIC_URL="https://hub.your-tailnet.ts.net"
python3 -m server.app --host 0.0.0.0 --port 8765 --data-dir ~/research-hub-data
```

Open on iPhone Safari → Share → **Add to Home Screen** for full-screen standalone Liquid Glass PWA.

</details>

<details>
<summary><strong>3. iPhone Desktop &amp; Lock Screen Widgets (Scriptable · No Developer Account)</strong></summary>

1. Install free **Scriptable** from the iOS App Store.
2. Open **iOS 小组件 (`#/settings/widget`)** to preview all 4 sizes (`Large Bento`, `Medium`, `Small`, `Lock Screen`) with live data.
3. Click **Copy Scriptable Script** (server URL auto-injected), paste into Scriptable, and add the widget to your Home Screen or Lock Screen.

</details>

<details>
<summary><strong>4. Zotero Dual-Mode Archiving (Web API v3 or WebDAV 60s Mac Daemon)</strong></summary>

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
<summary><strong>5. Remote Multi-Node NVIDIA GPU &amp; Training Metrics Push</strong></summary>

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

## Multi-Agent Engineering Credits

Built collaboratively by 4 specialized AI agents orchestrated through Orca with pinned models and automatic quota-exhaustion pause discipline:

| Agent | Pinned Model | Ownership |
| :--- | :--- | :--- |
| **Antigravity** | Gemini 4 Neon (High) | `DESIGN.md` Liquid Glass system, zero-build `web/` frontend & interaction craft, plan co-review, E2E browser verification, framed visuals & bilingual README |
| **Claude Code** | Claude Opus 5.5 (Medium) | System architecture, dual SQLite schema & REST/SSE contract (`docs/PLAN.md`) |
| **Codex** | GPT-6.2 Sol (High) | Architecture review, complete pure-stdlib Python backend (`server/`), deep backend audit & 31 regression tests |
| **DeepSeek Harness** | DeepSeek-V4.1-Flash (High) | Standalone sync/GPU scripts (`scripts/`), native macOS Swift & iOS Scriptable clients (`clients/`), 55-test offline suite & security code review |

---

<p align="center">
  Released under the <a href="LICENSE">MIT License</a> · Built for researchers who value clarity, speed, and ownership of their tools.
</p>
