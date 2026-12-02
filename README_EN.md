<div align="center">

<img src="Apple/Assets.xcassets/AppIcon.appiconset/Orbit-128.png" width="68" height="68" alt="">

<h1>Research Hub</h1>

<p>Follow training runs and read today’s papers on your Mac. Pick up the same experiments and research ideas on your iPhone.</p>
<p><a href="#quick-start">Quick start</a> &nbsp;·&nbsp; <a href="#workspace">Workspace</a> &nbsp;·&nbsp; <a href="#connect-devices">Connect devices</a></p>
<p><sub><a href="README.md" lang="zh-CN">简体中文</a> · <b>English</b></sub></p>

</div>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/preview-dark.png">
  <img src="docs/preview-light.png" alt="Dashboard with experiment progress, GPU telemetry and AI quota windows" width="100%">
</picture>

## Quick start

Run these commands on a Mac or Linux host with **Python 3.10+**. The repository includes the web interface and a snapshot of paper digests.

```bash
git clone https://github.com/orbit-nomad/research-hub.git
cd research-hub
python3 -m scripts.server
```

Open the [local workspace](http://127.0.0.1:3000). To explore the bundled data offline, start with `python3 -m scripts.server --no-updates`. In normal operation, news and deadlines refresh every 30 minutes and paper selection runs daily at 08:00 Beijing time (UTC+8).

## Workspace

| Research task | What you can do |
| --- | --- |
| Follow a training run | Wrap your training command to see logs, progress and GPU memory on desktop or phone. The training host queues events during a disconnect. [Connect a GPU host](scripts/experiments/README.md) |
| Read a paper and keep the idea | The daily selection matches Embodied AI Radar papers against official conference programs. The default daily limit is 5 papers, adjustable from 1 to 20. Each 14-section digest includes a minimal replication experiment and saves its follow-up idea to Idea Bank, and you can send papers to Zotero. [Selection rules](scripts/papers/README.md) · [Reading prompt](scripts/papers/prompt.md) · [WebDAV import](docs/zotero-webdav.md) |
| Get a second opinion | Open the assistant beside a paper. An analyst and a reviewer work in parallel, then a third model synthesizes their answers. Choose a model for each role and inspect quota windows reported by the provider. [Provider setup](docs/providers.md) · [Quota tracking](docs/quota.md) |
| Plan submissions and follow news | Check CCF A deadlines in their original time zones and open the latest posts from 机器之心 and the 在花科技圈 Telegram channel. [Feed sources](scripts/feeds/README.md) |

<details>
<summary><b>Split-view assistant and iPhone workspace</b></summary>

<p align="center">
  <img src="docs/preview-sidebar.png" width="69%" alt="AI assistant beside the workspace">
  <img src="docs/preview-mobile.png" width="20%" alt="iPhone Home Screen app">
</p>

</details>

<details>
<summary><b>Command palette and keyboard shortcuts</b></summary>

| Shortcut | Action |
| --- | --- |
| `⌘K` / `Ctrl+K` | Toggle Spotlight-style global command & search palette |
| `↑` / `↓` + `Enter` | Navigate and execute palette results |
| `Esc` | Dismiss command palette, paper reader modal, or AI sidebar |
| Drag sidebar edge / Double-click | Resize AI sidebar smoothly / reset to default width |

![⌘K](docs/preview-cmdk.png)

</details>

## Connect devices

Run the service on an always-on host and point both devices to the same HTTPS address. On Mac, hover over the compact HUD or pin the workspace. On iPhone, add the site to your Home Screen from Safari.

<details>
<summary><b>Serve Over HTTPS / Tailscale (Multi-Device Sync)</b></summary>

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
<summary><b>Install as an iPhone Standalone PWA</b></summary>

1. Open your HTTPS URL in iPhone Safari and sign in (username `hub` + password).
2. Tap **Share → Add to Home Screen** (ensure **Open as Web App** is enabled).
3. Launch from the Home Screen icon for full-screen navigation with Dynamic Island safe areas and a pinned frosted bottom tab bar.

</details>

<details>
<summary><b>Connect GPU Training Servers (Slurm &amp; Offline Spool Ready)</b></summary>

Check out the repository on each GPU machine and export `RESEARCH_HUB_URL` plus the matching `RESEARCH_HUB_AGENT_TOKEN`:

```bash
# Wrap any training script (tracks logs, progress, and preserves exit code)
python3 -m scripts.experiments.agent run --name baseline -- python3 -u train.py

# Continuously monitor NVIDIA GPU utilization, VRAM, and temperature
python3 -m scripts.experiments.agent monitor
```

See [GPU host setup](scripts/experiments/README.md) for details.

</details>

<details>
<summary><b>Native macOS App Build (Notch HUD + Free Local Ad-hoc Signing)</b></summary>

Pure native **SwiftUI + AppKit + WKWebView** with a hover-expandable Notch HUD, window pinning, cross-Space persistence, launch-at-login, and free local Ad-hoc signing. See [Apple/README.md](Apple/README.md).

</details>

<details>
<summary><b>Manual Feed Sync &amp; Linux systemd Service</b></summary>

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

<details>
<summary><b>Architecture and design</b></summary>

The browser, Mac client and iPhone PWA share one Python service. SQLite stores runs, conversations and ideas. JSON snapshots hold news, deadlines and papers. Appearance settings include light, dark and system themes and adjustable transparency. [Design notes](DESIGN.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/architecture-dark.jpg">
  <img src="docs/architecture-light.jpg" alt="Architecture and design" width="100%">
</picture>

</details>

---

Maintained by [orbit-nomad](https://github.com/orbit-nomad). Interaction design draws on Apple HIG, Linear, [Agent HUD](https://github.com/jazzenchen/agent-hud-open) and [Orca](https://github.com/stablyai/orca).
