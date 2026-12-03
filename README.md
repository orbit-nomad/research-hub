<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/hero-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/hero-light.svg" />
  <img alt="Research Hub — Local-First Personal Research Cockpit" src="docs/assets/hero-dark.svg" width="100%" />
</picture>

<br />

<p>
  <strong>English</strong> · <a href="README.zh-CN.md">简体中文</a> · <a href="#quick-start">Quick Start</a> · <a href="#visual-tour">Visual Tour</a> · <a href="#architecture">Architecture</a> · <a href="DESIGN.md">DESIGN.md</a> · <a href="docs/PLAN.md">Architecture Plan</a>
</p>

<p>
  <img alt="Python 3.9–3.13 Stdlib Only" src="https://img.shields.io/badge/Python-3.9%E2%80%933.13%20Stdlib%20Only-18181b?style=flat-square&labelColor=09090b" />
  <img alt="Frontend Zero Build" src="https://img.shields.io/badge/Frontend-Zero%20Build%20Native%20Web-18181b?style=flat-square&labelColor=09090b" />
  <img alt="Database Dual SQLite WAL" src="https://img.shields.io/badge/Storage-Dual%20SQLite%20WAL-18181b?style=flat-square&labelColor=09090b" />
  <img alt="Tests 55 Passing" src="https://img.shields.io/badge/Tests-55%20Passing-248a3d?style=flat-square&labelColor=09090b" />
  <img alt="License MIT" src="https://img.shields.io/badge/License-MIT-18181b?style=flat-square&labelColor=09090b" />
</p>

<p>
  <strong>One calm, local-first research cockpit</strong> for <strong>Embodied AI, World Models, Video Generation, and Deep Learning</strong> researchers.<br />
  Pure Python standard library + zero-build native Web in an achromatic <strong>Liquid Glass</strong> interface across Browser, native macOS, iPhone Standalone PWA, and Scriptable iOS Widgets.
</p>

</div>

---

## Visual Tour

### Desktop Bento Cockpit — Automatic Dark & Light Liquid Glass

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/overview-dark.png" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/overview-light.png" />
    <img alt="Research Hub Bento Overview in Pure Achromatic Liquid Glass" src="docs/assets/overview-dark.png" width="100%" />
  </picture>
  <br />
  <sub>Pure achromatic Liquid Glass adapts automatically to GitHub's theme (and supports 3-state System / Light / Dark lock inside the app). Color is reserved strictly for live semantic telemetry.</sub>
</p>

### 14-Section Paper Deep Reader + Non-Occluding Split AI Assistant

<p align="center">
  <img alt="14-Section Paper Deep Reader with Sticky TOC, Offline KaTeX, and Resizable Split AI Research Assistant" src="docs/assets/reader-assistant-dark.png" width="100%" />
  <br />
  <sub>Sticky 0–13 TOC with scroll-spy · 100% offline KaTeX 0.16.11 math · Resizable non-occluding split assistant with permanent drag handle (double-click resets to 420 px), single-row segmented control (Chat | Collab | Models | Quotas), and auto-injected paper context pill.</sub>
</p>

### Spotlight (`⌘K`) · iPhone Scriptable Widget Studio · Standalone iOS PWA

<table>
  <tr>
    <td width="66%" align="center">
      <img alt="Spotlight Command Palette" src="docs/assets/spotlight-dark.png" width="100%" /><br />
      <sub><strong>Instant Spotlight (<code>⌘K</code> / <code>Ctrl+K</code>)</strong> — Zero-delay keyboard navigation across papers, deadlines, news, ideas, and quick actions.</sub>
    </td>
    <td width="34%" rowspan="2" align="center" valign="middle">
      <img alt="iPhone Standalone PWA with Floating Liquid Glass Tab Bar" src="docs/assets/mobile-pwa-dark.png" width="100%" /><br />
      <sub><strong>iPhone Standalone PWA</strong> — Dynamic Island safe areas &amp; floating Liquid Glass Tab Bar.</sub>
    </td>
  </tr>
  <tr>
    <td align="center">
      <img alt="Scriptable iOS Widget Studio Live Preview" src="docs/assets/widget-studio-dark.png" width="100%" /><br />
      <sub><strong>Scriptable iOS Widget Studio</strong> — Live preview of Large Bento, Medium, Small &amp; Lock Screen widgets from <code>/api/widget</code> (~1.1 KB) with one-click script copy.</sub>
    </td>
  </tr>
</table>

---

## Core Capabilities

| Module | What It Does |
| :--- | :--- |
| **1. Daily Top-Venue Paper Radar & 14-Section Deep Read** | Scrapes [Embodied AI Radar](https://embodied-ai-radar.com/index.html) and verifies against **CCF 7th Edition** + latest 3 editions: **AAAI / ACL / CVPR / ICCV / ICLR / ICML / NeurIPS** main-track Oral / Spotlight / Highlight / Paper Awards, plus **ACM MM** Best & Outstanding Papers. Renders 14 structured mentor-perspective sections (`§0–§13`) with sticky TOC and **100% offline KaTeX**. |
| **2. Dual-Mode Zotero Archiving & Idea Bank** | **Official Web API v3** (direct server push, no Mac needed) **or** **WebDAV Inbox** (API-key-free RIS drop + `scripts/zotero_webdav_sync.py --watch` 60s daemon with Zotero Desktop local dedup & offline catch-up). Every completed deep read automatically extracts **§13 Follow-up Ideas** into an isolated `data/ideas.sqlite3` with DB-trigger-enforced **immutable original excerpts**, append-only version snapshots, optimistic `base_revision` cross-device sync, and one-click restore. |
| **3. Split-Screen AI Assistant & Orca-Style Multi-Agent Collab** | Non-occluding resizable split pane (`320px–760px`, double-click resets to `420px`) with single-row `[ Chat | Collab | Models | Quotas ]` segmented control. Supports **Claude Code, Antigravity, Codex, DeepSeek Harness** local CLI accounts, official APIs, and OpenAI/Anthropic-compatible third-party relays, plus parallel & staged multi-agent collaboration with automatic pause-on-quota-exhaustion. |
| **4. Real-Time Multi-Agent Quota HUD** | Auto-detects local `claude`, `codex`, `agy`, and `dsh` (`deepseek-harness`) installations, reads real session/weekly quota windows via Orca / local files / relay balance APIs, calculates burn rates, and enforces a global quota gate before dispatching new turns. |
| **5. Training Telemetry & Multi-Node NVIDIA GPU Monitor** | Aggregates local `nvidia-smi`, validated SSH nodes, and lightweight HTTP push agents (`scripts/gpu_push_agent.py`), paired with an idempotent experiment metrics API (`POST /api/telemetry/runs`, `POST /api/telemetry/metrics`) and live SVG loss sparklines. |
| **6. Tech News, CCF A Deadlines & Spotlight (`⌘K`)** | Syncs **Jiqizhixin (机器之心)** via Wechat-Scholar RSS (with `RH_RSS_RELAY` fallback), **Zaihua Tech (在花科技圈)** via public Telegram preview (no login), and **CCFDDL** across 10 core CCF A venues (`CVPR / ICCV / NeurIPS / ICML / ICLR / AAAI / IJCAI / ACL / SIGGRAPH / ACM MM`) with local + original timezone conversion and official verification links. |
| **7. Cross-Device Native Experience** | Desktop Browser · **Native macOS Swift/AppKit Liquid Glass App** (`NSVisualEffectView` + transparent `WKWebView`) · **iPhone/iPad Standalone PWA** · **Scriptable iOS Desktop & Lock Screen Widgets** (`/api/widget` <= 2 KB with `ETag/304` + offline cache). |

### The 14-Section Deep Reading Framework (`§0–§13`)

| # | Section | Core Focus |
| :---: | :--- | :--- |
| **0** | **Global Cognition (全局认知)** | Mentor-view 3–5 min mental model: Problem · First-Principles Insight · Evidence · Inspiration · One-Sentence Essence |
| **1** | **Problem & Value** | Inputs, outputs, task assumptions, and beneficiary scenarios |
| **2** | **Prior Art & Gaps** | Closest prior methods and concrete failure modes |
| **3** | **Reconstructing the Path** | Deriving the discovery solely from pre-paper clues (zero hindsight bias) |
| **4** | **Core Intuition** | First-principles mechanism paired with an independently verifiable example |
| **5** | **Method & Full Walkthrough** | Real paper instance traced step-by-step from input to output |
| **6** | **Mathematical Derivation** | Notation, intuition, step-by-step derivations (offline KaTeX), approximations & validity bounds |
| **7** | **Experiments vs. Claims** | Structured `Question → Experiment Design → Answer` verification table |
| **8** | **Takeaways** | Transferable insights and generalization boundaries |
| **9** | **Most Fragile Assumptions** | Core assumptions that could flip conclusions + observable failure signals |
| **10** | **One-Week Minimal Repro** | Data, code/alternatives, baselines, compute budget, metrics, and day-by-day schedule |
| **11** | **Falsifiable Counterexamples** | Concrete inputs or control experiments designed to refute key claims |
| **12** | **Subsequent Work** | Live-retrieved separation of true follow-ups, concurrent work, and author-released artifacts |
| **13** | **Follow-up Research Ideas** | Limitation-driven hypotheses, nearest-neighbor comparison, decisive experiments & kill criteria → **auto-archived to `ideas.sqlite3`** |

---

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

### Clean, Cohesive Repository Layout

```text
research-hub/
├── server/                 # Pure Python stdlib backend (zero external dependencies)
│   ├── app.py              # Entry point, CLI, ThreadingHTTPServer, static safe_join, Scheduler, JobRunner
│   ├── config.py           # Layered CLI/env/DB settings + secret masking & redaction
│   ├── net.py              # Hardened stdlib HTTP/SSE client + HTML parser
│   ├── storage.py          # Dual SQLite WAL migrations & immutable Idea Bank DB triggers
│   ├── papers.py           # Embodied AI Radar scraper, CCF 7th venue classifier, 14-section reader
│   ├── ideas.py            # Idea Bank CRUD, optimistic revision locking, version restore
│   ├── agents_hud.py       # Claude Code / Codex / Antigravity / DeepSeek Harness detection & quota gate
│   ├── assistant.py        # Multi-channel LLM drivers, Bearer SSE chat, Orca-style multi-agent engine
│   ├── telemetry.py        # Local/SSH/HTTP GPU monitoring + training run metrics
│   ├── feeds.py            # Jiqizhixin RSS, Zaihua Telegram preview, CCFDDL mini-YAML + tz converter
│   ├── zotero.py           # Official Web API v3 + WebDAV inbox RIS writer
│   ├── widget.py           # Ultra-compact /api/widget (~1.1–1.7 KB) + Scriptable script injector
│   └── seeds/              # Curated offline fallback datasets (14 papers, 3 full readings, 10 CCF A venues)
├── web/                    # Zero-build native Web frontend (Pure Achromatic Liquid Glass)
│   ├── index.html          # CSP-strict shell (zero inline scripts)
│   ├── manifest.webmanifest · sw.js
│   ├── styles/             # tokens.css · glass.css · layout.css · components.css
│   ├── js/                 # store.js · api.js · motion.js · spotlight.js · reader.js · assistant.js · views.js · app.js
│   ├── vendor/katex/       # Bundled offline KaTeX 0.16.11 + 20 woff2 math fonts + local fallback
│   └── icons/              # Monochrome radar SVG & PNG PWA icons
├── clients/
│   ├── macos/              # Native Swift/AppKit NSVisualEffectView + WKWebView app & build script
│   └── ios/                # Scriptable iOS widget template (Large / Medium / Small / Lock Screen)
├── scripts/
│   ├── zotero_webdav_sync.py  # Standalone Mac WebDAV -> Zotero Desktop 60s sync daemon
│   └── gpu_push_agent.py      # Standalone remote NVIDIA GPU HTTP push reporter
├── tests/                  # 55 offline stdlib unittest cases (storage, parsers, HUD, collab, security, static)
├── DESIGN.md               # Pure Achromatic Liquid Glass design system specification
└── docs/PLAN.md            # Complete technical architecture & REST/SSE API contract
```

---

## Quick Start

No `npm install`. No `pip install`. No Docker required.

```bash
git clone https://github.com/orbit-nomad/research-hub.git
cd research-hub
python3 -m server.app
```

Open **[http://127.0.0.1:8765](http://127.0.0.1:8765)** in your browser — press `⌘K` / `Ctrl+K` to open Spotlight.

### Run the Offline Verification Suite

```bash
RH_OFFLINE=1 python3 -m unittest discover -s tests -v
```

---

## Deployment & Cross-Device Recipes

<details>
<summary><strong>1. Native macOS Liquid Glass Desktop App (Swift / AppKit, no Xcode project needed)</strong></summary>

```bash
# Build ResearchHub.app with system swiftc
bash clients/macos/build_and_run.sh --build-only

# Build and launch (optionally auto-starting the Python server)
bash clients/macos/build_and_run.sh --start-server
```

Uses `NSVisualEffectView` (`.underWindowBackground` + `.sidebar`) behind a transparent `WKWebView` loaded with `/?native=macos`, full-size translucent titlebar, and native `⌘K` / `⌘R` shortcuts.

</details>

<details>
<summary><strong>2. LAN / iPhone Standalone PWA &amp; Token-Protected Access</strong></summary>

```bash
export RH_ACCESS_TOKEN="your-strong-random-token"
export RH_PUBLIC_URL="https://hub.your-tailnet.ts.net"
python3 -m server.app --host 0.0.0.0 --port 8765 --data-dir ~/research-hub-data
```

On iPhone Safari, open your server URL → Share → **Add to Home Screen** for full-screen standalone mode with Dynamic Island safe-area padding and floating Liquid Glass Tab Bar.

</details>

<details>
<summary><strong>3. iPhone Desktop &amp; Lock Screen Widgets (Scriptable · Zero Developer Account)</strong></summary>

1. Install the free **Scriptable** app from the iOS App Store.
2. In Research Hub, open **iOS 小组件 (`#/settings/widget`)** to preview all 4 sizes (`Large Bento`, `Medium`, `Small`, `Lock Screen Rectangular`) with live data.
3. Click **Copy Scriptable Script** (your server URL is injected automatically), paste it into a new Scriptable script, and add the widget to your iPhone Home Screen or Lock Screen.

</details>

<details>
<summary><strong>4. Zotero Dual-Mode Archiving (Web API v3 or WebDAV Inbox Daemon)</strong></summary>

- **Official Web API mode**: Set `RH_ZOTERO_API_KEY` and `RH_ZOTERO_LIBRARY_ID` (or configure in **Settings**). Server pushes directly to Zotero with idempotent write tokens.
- **WebDAV Inbox mode (No API Key)**: Configure `RH_WEBDAV_URL`, `RH_WEBDAV_USER`, `RH_WEBDAV_PASSWORD`, then run the watcher on your Mac:

```bash
export RH_WEBDAV_PASSWORD="your-webdav-app-password"
python3 scripts/zotero_webdav_sync.py \
  --webdav-url "https://dav.example.com/dav/" \
  --user "your-username" \
  --inbox ResearchHubInbox \
  --watch
```

Items saved while your Mac is offline remain safely in the WebDAV inbox and auto-import with 3-layer deduplication when Zotero Desktop comes back online.

</details>

<details>
<summary><strong>5. Remote Multi-Node NVIDIA GPU &amp; Training Metrics Telemetry</strong></summary>

```bash
# On any remote GPU server (pure Python stdlib, zero dependencies):
curl -fsSL http://<hub-host>:8765/api/telemetry/agent-script -o gpu_push_agent.py
python3 gpu_push_agent.py --server http://<hub-host>:8765 --node h100-cluster-1 --token "$RH_TELEMETRY_TOKEN" --interval 10
```

Push training metrics directly from your PyTorch/JAX loop:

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

<details>
<summary><strong>6. Custom RSS Relays &amp; AI Channels Environment Variables</strong></summary>

| Variable | Purpose |
| :--- | :--- |
| `RH_JIQIZHIXIN_RSS_URL` / `RH_RSS_RELAY` | Primary Wechat-Scholar RSS feed and comma-separated fallback RSS relays for 机器之心 |
| `RH_ZAIHUA_TG_CHANNEL` / `RH_TG_BASE` | Public Telegram channel slug (`zaihuapd`) and optional mirror base URL |
| `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `DEEPSEEK_API_KEY`, `GEMINI_API_KEY` | Auto-registers official API channels on boot |
| `RH_RELAY_BASE_URL`, `RH_RELAY_API_KEY`, `RH_RELAY_PROTOCOL` | Auto-registers a third-party OpenAI/Anthropic relay channel |
| `RH_CLAUDE_BIN`, `RH_CODEX_BIN`, `RH_AGY_BIN`, `RH_DEEPSEEK_HARNESS_BIN` | Override detected local CLI executables (`claude`, `codex`, `agy`, `dsh`) |

</details>

---

## Multi-Agent Engineering Credits

Research Hub was architected, implemented, reviewed, and verified collaboratively by a 4-agent team orchestrated through Orca with strict model pinning and quota-exhaustion pause discipline:

| Agent | Model | Responsibility |
| :--- | :--- | :--- |
| **Antigravity** | Gemini 4 Neon (High) | Frontend design system (`DESIGN.md`), Pure Achromatic Liquid Glass `web/` workbench, plan co-review, final E2E runtime & browser verification, bilingual README |
| **Claude Code** | Claude Opus 5.5 (Medium) | Deep technical architecture & API/SQLite contract (`docs/PLAN.md`) |
| **Codex** | GPT-6.2 Sol (High) | Architecture plan review & complete pure-stdlib Python backend (`server/`) |
| **DeepSeek Harness** | DeepSeek-V4.1-Flash (High) | Standalone sync/GPU scripts (`scripts/`), native macOS Swift & iOS Scriptable clients (`clients/`), 55-test offline suite (`tests/`), and security/contract code review |

---

## License

Released under the [MIT License](LICENSE).
