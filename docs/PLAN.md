# Research Hub — Technical Architecture Plan (`docs/PLAN.md`)

> Status: **v1.0 contract** · Author: Claude Code (Architecture Planner) · Date: 2026-12-03
> Sources of truth: `proposal.md` (requirements) · `DESIGN.md` (visual/interaction system) · this file (architecture + contracts).
> Audience: **Codex** (backend `server/`), **Antigravity** (frontend `web/`, README, final run-test), **DeepSeek Harness** (scripts, clients, tests, review).
> Rule: if code and this document disagree, this document wins until it is amended by a PR that edits §5 (API) or §4 (schema) **first**.

---

## 0. TL;DR — Decisions That Everything Else Depends On

| # | Decision | Why |
|---|---|---|
| D1 | One process: `python3 -m server.app` → `ThreadingHTTPServer` serving `web/` statically + `/api/*` JSON, plus one in-process background `Scheduler` thread and a bounded `JobRunner` worker pool (4 threads). | Zero services, zero build, it works on a laptop or a home box. |
| D2 | **Stdlib only** in Python (no `requirements.txt` entries). Every module starts with `from __future__ import annotations`; no `match`, no runtime `X | Y` unions, no `zoneinfo` dependence (fixed-offset tz only) → runs on 3.9–3.13. | Hard constraint. |
| D3 | Two SQLite files, WAL mode: `data/research_hub.sqlite3` (everything operational) and `data/ideas.sqlite3` (Idea Bank only, append-only version history, DB-trigger-enforced immutable excerpt). | Ideas are the user's intellectual property; they're isolated for backup/sync and protected from operational churn. |
| D4 | **Server is the single sync hub** for Mac, browser, iPhone PWA, and widget. Cross-device editing uses an integer `revision` with optimistic concurrency (`base_revision` → `409 revision_conflict`). | No CRDT complexity; one user, few devices. |
| D5 | Every externally sourced dataset carries `source_mode: "live" \| "cached" \| "seed"` at list level **and** item level, and the frontend renders a badge for non-live data. | Graceful degradation is visible, never silent. |
| D6 | LLM access goes through one abstraction, the **Channel** (`local_cli` \| `official_api` \| `relay`), owned by `server/assistant.py`. Paper deep reading, chat, and multi-agent collaboration all call `assistant.complete()` / `assistant.stream()`. | One place for auth, timeouts, quota gating, secret handling. |
| D7 | Agent quota HUD prefers **Orca CLI** (`orca account list --json` → `result.rateLimits`) because it is verified on this machine to expose real 5h/weekly `usedPercent` + `resetsAt`; then local agent files, then official/relay balance endpoints. | Real numbers over guesses. |
| D8 | **Quota gate**: exhaustion or usage at or above `quota.auto_pause_threshold` (default 98%) blocks new turns. With global pause enabled, the active route of any enabled agent can pause all new live turns (§6.7). | Proposal: "一旦有一个 agent 的额度用完了就请暂停工作进程". |
| D9 | `/api/widget` is a purpose-built compact payload (short keys, truncation ladder) with a hard cap of **2048 bytes** in code, **≤ 2560 bytes** asserted in tests, target ≈ **1.7 KB**; strong `ETag` + `304`. | Scriptable widgets have tight memory/time budgets. |
| D10 | HTTP configuration secrets are write-only, with masked status fields. Default bind `127.0.0.1`. Non-loopback binds require `RH_ACCESS_TOKEN`. | The LAN API can reach local CLI accounts and private research data. |

---

## 1. Repository Layout (exact)

```text
research-hub/
├── server/                         # Python backend package (stdlib only) — owner: Codex
│   ├── __init__.py                 # __version__ = "1.0.0"
│   ├── app.py                      # entry point, CLI, HTTP server, router, static, headers, Scheduler, JobRunner
│   ├── config.py                   # env vars, defaults, Settings store (layered), secret masking
│   ├── net.py                      # shared HTTP client (timeouts, UA, size cap, retries, conditional GET), HTML/text helpers
│   ├── storage.py                  # SQLite connection mgmt, migrations, both schemas, repository helpers
│   ├── papers.py                   # Radar scraper, arXiv enrichment, venue classifier, 14-section deep reader, §13 hand-off
│   ├── ideas.py                    # Idea Bank CRUD, versions, restore, §13 auto-sync, revision conflicts
│   ├── zotero.py                   # Zotero Web API v3 push + WebDAV inbox RIS writer, dedup keys, retry queue
│   ├── agents_hud.py               # agent detection, quota adapters (Orca/local/official/relay), cache, gate
│   ├── assistant.py                # Channels registry + LLM clients, chat sessions, SSE, multi-agent collab engine
│   ├── telemetry.py                # GPU nodes (nvidia-smi local / SSH / HTTP push), runs & metrics ingestion
│   ├── feeds.py                    # 机器之心 RSS, 在花科技圈 Telegram preview, CCFDDL deadlines, mini-YAML parser
│   ├── widget.py                   # /api/widget compact aggregation, ETag, Scriptable template rendering
│   └── seeds/                      # curated offline fallback data (JSON, UTF-8, committed)
│       ├── venues.json             # venue aliases, CCF ranks, edition years, allowed distinctions
│       ├── venue_whitelist.json    # curated arXiv id → {venue, year, distinction, detail, evidence_url}
│       ├── papers.json             # ≥ 12 seed papers (real, top-venue, embodied/world-model/video-gen)
│       ├── readings.json           # full 14-section readings for ≥ 3 seed papers
│       ├── deadlines.json          # seed CCF-A deadlines (10 conferences)
│       ├── news.json               # ≥ 10 seed news items per source
│       └── telemetry_demo.json     # demo nodes/GPUs/runs for no-GPU machines
├── web/                            # native frontend, no build step — owner: Antigravity
│   ├── index.html
│   ├── manifest.webmanifest
│   ├── sw.js
│   ├── styles/  tokens.css · glass.css · layout.css · components.css
│   ├── js/      api.js · store.js · motion.js · spotlight.js · assistant.js · views.js · reader.js · app.js
│   ├── vendor/katex/   katex.min.js · katex.min.css · fonts/ · auto-render.min.js · fallback.js · LICENSE
│   └── icons/   icon-180.png · icon-192.png · icon-512.png · icon-maskable-512.png · brand.svg · brand-mono.svg
├── scripts/                        # owner: DeepSeek Harness
│   ├── zotero_webdav_sync.py       # --watch (60s), Zotero Desktop connector dedup import
│   └── gpu_push_agent.py           # single-file stdlib agent for remote GPU nodes (HTTP push mode)
├── clients/
│   ├── ios/research_hub_widget.js  # Scriptable template (Large/Medium/Small/Lock) — owner: Antigravity (visual) + DeepSeek (logic)
│   └── macos/                      # owner: DeepSeek Harness, visual review Antigravity
│       ├── ResearchHub.swift       # AppKit + NSVisualEffectView + WKWebView
│       ├── Info.plist
│       └── build_and_run.sh        # swiftc build → ResearchHub.app, optionally starts server
├── tests/                          # unittest — owner: DeepSeek Harness (Codex adds tests with each module)
│   ├── fixtures/                   # radar.html, arxiv_atom.xml, jiqizhixin_rss.xml, telegram_s.html, ccfddl_cvpr.yml, nvidia_smi.csv, orca_accounts.json, codex_session.jsonl
│   ├── helpers.py                  # temp data dir, in-thread server boot, fake HTTP/upstream stubs
│   ├── test_storage.py · test_api.py · test_parsers.py · test_papers.py · test_ideas.py
│   ├── test_zotero.py · test_agents_hud.py · test_assistant.py · test_telemetry.py
│   ├── test_widget.py · test_security.py · test_static.py
├── docs/
│   ├── PLAN.md                     # this file
│   └── assets/                     # architecture.svg, screenshots/, widget mockups for README
├── data/                           # runtime, git-ignored (created on boot, chmod 700)
├── README.md                       # bilingual 中文/English — owner: Antigravity
├── LICENSE
└── .gitignore                      # data/, __pycache__/, *.pyc, clients/macos/build/, .DS_Store
```

Additions beyond the coordinator's minimum layout, with justification:
`server/net.py` (one shared, hardened HTTP client instead of five copies), `server/seeds/` (offline fallback data grouped in one folder, not inlined in code), `scripts/gpu_push_agent.py` (HTTP-push GPU mode needs something to run on remote nodes; also served at `GET /api/telemetry/agent-script`), `tests/fixtures/` + `tests/helpers.py`.

Run commands:

```bash
python3 -m server.app                                 # http://127.0.0.1:8765
python3 -m server.app --host 0.0.0.0 --port 8765 --data-dir ~/rh-data   # LAN (set RH_ACCESS_TOKEN!)
python3 -m unittest discover -s tests -v
python3 scripts/zotero_webdav_sync.py --watch
bash clients/macos/build_and_run.sh
```

---

## 2. System Architecture

### 2.1 Component diagram

```mermaid
flowchart LR
  subgraph Clients
    B[Desktop Browser]:::c
    P[iPhone/iPad PWA]:::c
    M[macOS WKWebView app]:::c
    W[Scriptable Widgets]:::c
    Z[zotero_webdav_sync.py on Mac]:::c
    G[gpu_push_agent.py on remote nodes]:::c
  end
  subgraph Server["server/ (one Python process)"]
    APP[app.py\nThreadingHTTPServer\nRouter · Static · Headers · Auth]
    SCH[Scheduler thread]
    JR[JobRunner pool x4]
    CFG[config.py]
    NET[net.py]
    ST[storage.py]
    PA[papers.py]
    ID[ideas.py]
    ZO[zotero.py]
    AH[agents_hud.py]
    AS[assistant.py]
    TE[telemetry.py]
    FE[feeds.py]
    WI[widget.py]
  end
  DB1[(research_hub.sqlite3)]
  DB2[(ideas.sqlite3)]
  B & P & M -->|HTTP JSON / SSE / static| APP
  W -->|GET /api/widget ETag| APP
  G -->|POST /api/telemetry/nodes/:id/report| APP
  APP --> PA & ID & ZO & AH & AS & TE & FE & WI & CFG
  SCH --> JR
  JR --> PA & FE & AH & TE & ZO
  PA -->|complete()| AS
  PA -->|sync_from_reading()| ID
  AS -->|quota gate| AH
  WI --> AH & TE & FE & PA & ID
  PA & FE & ZO & AH & AS & TE --> NET
  ST --> DB1 & DB2
  ID --> ST
  NET -->|HTTPS| EXT[(Embodied AI Radar · arXiv · Semantic Scholar · OpenReview · Wechat-Scholar RSS · t.me/s · CCFDDL GitHub · Zotero API · WebDAV · Anthropic/OpenAI/DeepSeek/Gemini · Relays)]
  AH -->|subprocess, timeout| CLI[(orca · claude · codex · agy · dsh · nvidia-smi · ssh)]
  ZO -->|PUT .ris + .json| DAV[(WebDAV inbox)]
  Z -->|PROPFIND/GET/MOVE| DAV
  Z -->|127.0.0.1:23119 connector| ZD[(Zotero Desktop)]
```

### 2.2 Request & job flow (ASCII)

```text
HTTP request ─► app.Handler ─► security (auth token, CORS, size cap) ─► Router.match(method, path)
        │                                                     │
        │ static (GET non-/api)                                ├─► handler(ctx) ─► module fn ─► storage
        ▼                                                     │        │
   web/ file (safe_join) + ETag/Cache-Control                  │        └─► long work? ─► JobRunner.submit(kind, ref) ─► 202 {job}
                                                              ▼
                                         JSON response (+ security headers) | SSE stream | text

Scheduler (1 thread, ticks every 5 s) ─► due tasks ─► JobRunner (ThreadPoolExecutor(4), dedup by (kind, ref_id))
  radar_refresh        daily at settings.papers.refresh_time (default 07:30 local) + on boot if last success > 24 h
  reading_generate     after radar_refresh: top N new papers (settings.papers.auto_read_count, default 3)
  ideas_sync           chained after every successful reading_generate, with periodic recovery of pending markers
  news_refresh         every 30 min
  deadlines_refresh    every 12 h
  agents_refresh       every settings.quota.refresh_seconds (default 60 s)
  gpu_poll_local       every 10 s (only if nvidia-smi present)
  gpu_poll_ssh         every 30 s per enabled SSH node
  zotero_retry         every 5 min for due queued rows with attempts < 5 (exponential backoff)
  retention            daily 03:30: gpu_samples > 48 h, agent_quota_history > 30 d, terminal jobs > 14 d deleted
```

Job admission and deduplication are atomic per `(kind, ref_id)`, including a null ref. Bound pending submissions as well as active workers (`503 busy` if full). Reserve a worker for short refresh jobs so LLM work cannot stall quota polling. Jobs may submit follow-ups without waiting on the same pool. On startup, reconcile interrupted jobs and their queued/running domain rows before starting the scheduler (§6.4, §6.6, §6.10).

### 2.3 Module ownership & responsibility table

| Path | Owner (writes) | Reviewer | Public surface (functions other modules may call) | Must NOT |
|---|---|---|---|---|
| `server/app.py` | Codex | DeepSeek | `main(argv)`, `build_server(cfg)`, `Router`, `Scheduler`, `JobRunner.submit(kind, ref_id, fn)` | contain business logic |
| `server/config.py` | Codex | DeepSeek | `load_config(argv)`, `Settings.get(path)`, `Settings.patch(dict)`, `Settings.public_view()`, `mask_secret(s)` | log secrets |
| `server/net.py` | Codex | DeepSeek | `fetch(url, *, method, headers, data, timeout, max_bytes, etag, last_modified) -> Response`, `fetch_json`, `strip_html`, `HTMLCollector` | follow redirects to non-http(s) |
| `server/storage.py` | Codex | DeepSeek | `hub_db()`, `ideas_db()` (thread-local conns), `migrate(data_dir)`, `tx(db)` ctx-manager, `source_state_get/set` | import other server modules |
| `server/papers.py` | Codex | Claude + DeepSeek | `refresh_radar(job)`, `classify_venue(meta)`, `generate_reading(paper_id, channel_id, force, job)`, `list_papers(...)`, `paper_context(paper_id)` | write ideas DB directly (calls `ideas.sync_from_reading`) |
| `server/ideas.py` | Codex | DeepSeek | `sync_from_reading(paper, reading)`, CRUD, `restore(...)` | mutate `original_excerpt` |
| `server/zotero.py` | Codex | DeepSeek | `save(paper_id, mode)`, `status()`, `build_ris(paper)`, `dedup_key(paper)`, `retry_failed()` | send API key to WebDAV or vice versa |
| `server/agents_hud.py` | Codex | Claude | `snapshot(force=False)`, `agent(agent_id)`, `gate(agent_id) -> GateResult` | spawn processes without timeout |
| `server/assistant.py` | Codex | Claude | `complete(channel_id, messages, timeout)`, `stream(...)`, channel CRUD, sessions, collab engine | bypass `agents_hud.gate()` |
| `server/telemetry.py` | Codex | DeepSeek | `poll_local()`, `poll_ssh(node)`, `ingest_report(node, body)`, runs/metrics API | use `shell=True` |
| `server/feeds.py` | Codex | DeepSeek | `refresh_news()`, `refresh_deadlines()`, `parse_rss`, `parse_telegram`, `parse_ccfddl_yaml` | — |
| `server/widget.py` | Codex | Antigravity | `build_payload(size)`, `render_script(server_url)` | exceed 2048 bytes |
| `server/seeds/*.json` | Codex (data) | Claude (accuracy) | read by owning module only | contain fabricated award claims (each whitelist entry needs `evidence_url`) |
| `web/**` | Antigravity | DeepSeek | consumes §5 only | call any non-`/api` network origin (CSP) |
| `clients/ios/research_hub_widget.js` | Antigravity + DeepSeek | Claude | consumes `/api/widget` | — |
| `clients/macos/**` | DeepSeek | Antigravity | loads `http://127.0.0.1:<port>/?native=macos` | — |
| `scripts/*.py` | DeepSeek | Codex | CLI only | import `server` package (must be standalone) |
| `tests/**` | DeepSeek (+ Codex per module) | Claude | — | hit real network (always `RH_OFFLINE=1`) |
| `README.md`, `docs/assets/` | Antigravity | Claude | — | — |
| `docs/PLAN.md` | Claude | Codex, Antigravity | — | — |

Team operating rule (from proposal): models are fixed per agent (Codex = GPT-6.2 Sol High, Claude Code = Opus 5.5 medium, DeepSeek Harness = DeepSeek-V4.1-Flash High, Antigravity = Gemini 4 Neon High). If **any** agent's quota is exhausted, all agents pause; work resumes when it resets. Research Hub's own HUD (§7.4) is the instrument that shows this.

---

## 3. Configuration (`server/config.py`)

### 3.1 Precedence

`CLI flag` > `environment variable` > `settings table (UI-edited)` > `built-in default`.
Any setting overridden by env is reported in `GET /api/settings` with `"locked_by_env": ["zotero.api_key", ...]` and cannot be changed via `PUT` (→ `409 locked_by_env`).

### 3.2 CLI flags (`server/app.py`)

| Flag | Env | Default |
|---|---|---|
| `--host` | `RH_HOST` | `127.0.0.1` |
| `--port` | `RH_PORT` | `8765` |
| `--data-dir` | `RH_DATA_DIR` | `./data` (relative to CWD) |
| `--no-scheduler` | `RH_SCHEDULER=0` | scheduler on |
| `--offline` | `RH_OFFLINE=1` | off — when on, `net.fetch` raises `OfflineError` immediately; everything serves `cached`/`seed` |
| `--demo` | `RH_DEMO=1` | off — force demo telemetry & seed data even when live is possible (for screenshots) |
| `--log-level` | `RH_LOG_LEVEL` | `INFO` |

### 3.3 Environment variables (complete list)

| Env | Purpose |
|---|---|
| `RH_ACCESS_TOKEN` | Required for non-loopback binds. When set, use `Authorization: Bearer <t>` for APIs, with health and telemetry ingestion exceptions in §5. Static files are public. |
| `RH_PUBLIC_URL` | Public base URL for the Scriptable script and Zotero item links. Set it for reverse-proxy deployments. Default derives from the validated request authority. |
| `RH_CORS_ORIGINS` | Comma-separated allowed origins; default none (same-origin only). |
| `RH_HTTP_TIMEOUT` | Outbound timeout seconds, default `12`. |
| `RH_RADAR_URL` | default `https://embodied-ai-radar.com/index.html` |
| `RH_JIQIZHIXIN_RSS_URL` | Wechat-Scholar feed for 机器之心 (default set in `config.DEFAULT_JIQIZHIXIN_RSS`; Codex must verify the live URL during implementation and record it in README). |
| `RH_RSS_RELAY` | Comma-separated fallback RSS URLs for 机器之心 (e.g., self-hosted RSSHub/WeWe-RSS), tried in order after the primary. |
| `RH_ZAIHUA_TG_CHANNEL` | Telegram channel slug, default `zaihuapd` → `https://t.me/s/zaihuapd`. |
| `RH_TG_BASE` | default `https://t.me/s/` (allows a mirror). |
| `RH_CCFDDL_BASE` | default `https://raw.githubusercontent.com/ccfddl/ccf-deadlines/main/conference` |
| `RH_ZOTERO_API_KEY`, `RH_ZOTERO_LIBRARY_ID`, `RH_ZOTERO_LIBRARY_TYPE` (`user`\|`group`), `RH_ZOTERO_COLLECTION_KEY` | Zotero Web API mode. |
| `RH_WEBDAV_URL`, `RH_WEBDAV_USER`, `RH_WEBDAV_PASSWORD`, `RH_WEBDAV_INBOX` (default `ResearchHubInbox`) | WebDAV inbox mode. |
| `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `DEEPSEEK_API_KEY`, `GEMINI_API_KEY` | Auto-create `official_api` channels on first boot (stored as env-locked). |
| `RH_RELAY_BASE_URL`, `RH_RELAY_API_KEY`, `RH_RELAY_PROTOCOL` (`openai`\|`anthropic`) | Auto-create one `relay` channel. |
| `RH_ORCA_BIN` | Path to `orca` (default: `shutil.which("orca")`, then `/Applications/Orca.app/Contents/Resources/bin/orca`). |
| `RH_CLAUDE_BIN`, `RH_CODEX_BIN`, `RH_AGY_BIN`, `RH_DEEPSEEK_HARNESS_BIN` | Override CLI paths. Defaults: `claude`, `codex`, `agy`, then `dsh` for DeepSeek Harness (`deepseek-harness` fallback). |
| `RH_TELEMETRY_TOKEN` | Shared secret for push agents & metric ingestion (if unset, falls back to `RH_ACCESS_TOKEN`; if both unset, ingestion only from loopback). |
| `RH_SSH_NODES` | Seed SSH nodes: `name=user@host[:port],name2=host2` |

### 3.4 Settings document (persisted in `settings` table, key = dotted path)

```json
{
  "appearance": { "theme": "system" },                       // "system" | "light" | "dark"
  "papers": { "refresh_time": "07:30", "auto_read_count": 3, "reading_channel_id": null,
              "reading_language": "zh", "venues": ["AAAI","ACL","CVPR","ICCV","ICLR","ICML","NeurIPS","ACM MM"] },
  "zotero": { "mode": "auto",                                  // "api" | "webdav" | "auto" (api if configured else webdav)
              "api_key": "<secret>", "library_id": "", "library_type": "user", "collection_key": "",
              "webdav_url": "", "webdav_user": "", "webdav_password": "<secret>", "webdav_inbox": "ResearchHubInbox" },
  "quota": { "refresh_seconds": 60, "warn_pct": 70, "critical_pct": 90, "auto_pause_threshold": 98,
             "pause_all_on_exhaustion": true },
  "agents": {
    "claude_code":     { "enabled": true, "cli_argv": ["claude","-p","--output-format","text"], "prompt_via": "stdin", "timeout_s": 600 },
    "codex":           { "enabled": true, "cli_argv": ["codex","exec","--skip-git-repo-check","--color","never","-"], "prompt_via": "stdin", "timeout_s": 600 },
    "antigravity":     { "enabled": true, "cli_argv": ["agy","--print","--output-format","text"], "prompt_via": "arg", "timeout_s": 600 },
    "deepseek_harness":{ "enabled": true, "cli_argv": ["dsh","--profile","headless","-"], "prompt_via": "stdin", "timeout_s": 600 }
  },
  "telemetry": { "local_poll_seconds": 10, "ssh_poll_seconds": 30 },
  "news": { "refresh_minutes": 30 },
  "widget": { "public_url": "" }
}
```

Secrets in settings: `zotero.api_key`, `zotero.webdav_password`, `channels.*.api_key` (channels table). Masking: `mask_secret("sk-ant-abcdef1234") == "sk-a…1234"`; length < 10 → `"••••"`. Responses expose `"api_key_masked"` and `"has_api_key": true`, never the value.

CLI executables, arguments and prompt transport are local-operator configuration. Reject changes to those fields through HTTP. Apply `RH_DEEPSEEK_HARNESS_BIN` first, otherwise prefer `dsh --profile headless -`. Use `deepseek-harness` only when detected with a supported invocation or explicitly configured locally.

---

## 4. Storage (`server/storage.py`)

### 4.1 Connection & migration rules

- Files: `<data-dir>/research_hub.sqlite3`, `<data-dir>/ideas.sqlite3`. Data dir created with mode `0o700`; DB files `0o600`.
- Per-thread connection (`threading.local`), with thread checks enabled, `isolation_level=None`, and `row_factory=sqlite3.Row`. Close on request or worker teardown. `tx()` owns a short `BEGIN IMMEDIATE`/commit/rollback. Release transactions before network calls, subprocess waits or SSE writes.
- Set and verify `journal_mode=WAL` at boot. On each connection set `foreign_keys=ON`, `recursive_triggers=ON`, `busy_timeout=5000`, and `synchronous=NORMAL` (`FULL` for the Idea Bank). Use SQLite's backup API for live backups.
- Migrations use one transaction per database at boot. Put `BEGIN IMMEDIATE`, migration SQL, `PRAGMA user_version` and `COMMIT` in the same `executescript()` batch and roll back on error. The Python 3.9 `executescript()` commits a pre-existing transaction. Refuse newer schema versions and hold a per-data-dir process lock through startup recovery and serving.
- Time: `*_at` columns use ISO-8601 UTC `YYYY-MM-DDTHH:MM:SSZ` (`storage.now_iso()`). Normalize dialects before storage, including converting a terminal `Z` to `+00:00` before Python 3.9 `datetime.fromisoformat()`. Use revisions or explicit sequence keys where seconds can tie. JSON columns are TEXT ending in `_json`.
- Run the baseline suite with `/usr/bin/python3` (3.9.6 locally). Avoid 3.10+ APIs such as `sys.stdlib_module_names` and SQLite SQL features newer than 3.24, including `RETURNING` and generalized upsert syntax.
- Booleans are INTEGER 0/1.
- Change the default channel in one transaction (clear the old default, then set the new enabled default). Use a versioned schema migration for any future changes to shipped databases.

### 4.2 `data/research_hub.sqlite3` (user_version = 1)

```sql
-- settings ---------------------------------------------------------------
CREATE TABLE settings (
  key         TEXT PRIMARY KEY,               -- dotted path, e.g. 'zotero.mode'
  value_json  TEXT NOT NULL,
  is_secret   INTEGER NOT NULL DEFAULT 0,
  updated_at  TEXT NOT NULL
);

-- per-source fetch state (radar, arxiv, ccfddl, jiqizhixin, zaihua, s2) ----
CREATE TABLE source_state (
  source           TEXT PRIMARY KEY,          -- logical source, e.g. 'ccfddl:cvpr'
  snapshot_key     TEXT,                      -- fingerprint of URL and representation, no credentials
  source_mode      TEXT NOT NULL DEFAULT 'seed' CHECK (source_mode IN ('live','cached','seed')),
  last_attempt_at  TEXT,
  last_success_at  TEXT,
  last_error       TEXT,
  etag             TEXT,
  last_modified    TEXT,
  item_count       INTEGER NOT NULL DEFAULT 0,
  consecutive_failures INTEGER NOT NULL DEFAULT 0
);

-- jobs ---------------------------------------------------------------------
CREATE TABLE jobs (
  id           TEXT PRIMARY KEY,               -- uuid4 hex
  kind         TEXT NOT NULL,                  -- radar_refresh|reading_generate|news_refresh|deadlines_refresh|agents_refresh|zotero_save|ideas_sync|collab_run
  ref_id       TEXT,                           -- paper id, run id, ...
  status       TEXT NOT NULL CHECK (status IN ('queued','running','succeeded','failed','cancelled')),
  progress     REAL NOT NULL DEFAULT 0,        -- 0..1
  message      TEXT,
  result_json  TEXT,
  error        TEXT,
  attempts     INTEGER NOT NULL DEFAULT 0,
  created_at   TEXT NOT NULL,
  started_at   TEXT,
  finished_at  TEXT
);
CREATE INDEX idx_jobs_kind_ref ON jobs(kind, ref_id, status);

-- papers -------------------------------------------------------------------
CREATE TABLE papers (
  id                 TEXT PRIMARY KEY,         -- arXiv id without version, e.g. '2503.01234'
  title              TEXT NOT NULL,
  authors_json       TEXT NOT NULL DEFAULT '[]',  -- ["First Last", ...]
  abstract           TEXT NOT NULL DEFAULT '',
  venue              TEXT NOT NULL,            -- canonical: AAAI|ACL|CVPR|ICCV|ICLR|ICML|NeurIPS|ACM MM
  venue_year         INTEGER NOT NULL,
  distinction        TEXT NOT NULL CHECK (distinction IN ('oral','spotlight','highlight','award')),
  distinction_detail TEXT,                     -- 'Best Paper', 'Outstanding Paper', 'Best Paper Honorable Mention', ...
  ccf_rank           TEXT NOT NULL DEFAULT 'A',
  verified_by        TEXT NOT NULL,            -- 'whitelist'|'openreview'|'arxiv_comment'|'radar_label'|'seed'
  evidence           TEXT,                     -- matched string or URL proving the distinction
  topics_json        TEXT NOT NULL DEFAULT '[]', -- ['embodied','world_model','video_gen','deep_learning']
  arxiv_url          TEXT NOT NULL,
  pdf_url            TEXT NOT NULL,
  project_url        TEXT,
  code_url           TEXT,
  published_at       TEXT,                     -- arXiv v1 date
  first_seen_at      TEXT NOT NULL,            -- first time radar listed it
  bibtex             TEXT,                     -- captured from radar when available
  source_mode        TEXT NOT NULL CHECK (source_mode IN ('live','cached','seed')),
  created_at         TEXT NOT NULL,
  updated_at         TEXT NOT NULL
);
CREATE INDEX idx_papers_venue ON papers(venue, venue_year);
CREATE INDEX idx_papers_seen ON papers(first_seen_at DESC);

-- radar candidates that FAILED the venue filter (kept for audit/debug, not shown in UI)
CREATE TABLE radar_rejects (
  arxiv_id    TEXT PRIMARY KEY,
  title       TEXT,
  reason      TEXT NOT NULL,                   -- 'no_venue'|'venue_not_allowed'|'distinction_missing'|'too_old'|'workshop'
  raw_label   TEXT,
  seen_at     TEXT NOT NULL
);

-- daily radar ordering ("每日" list) ----------------------------------------
CREATE TABLE radar_days (
  day       TEXT NOT NULL,                     -- 'YYYY-MM-DD' local date of refresh
  paper_id  TEXT NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
  position  INTEGER NOT NULL,
  PRIMARY KEY (day, paper_id)
);

-- deep readings ------------------------------------------------------------
CREATE TABLE readings (
  paper_id      TEXT PRIMARY KEY REFERENCES papers(id) ON DELETE CASCADE,
  status        TEXT NOT NULL CHECK (status IN ('queued','running','ready','failed')),
  generator     TEXT NOT NULL CHECK (generator IN ('llm','offline','seed')),
  channel_id    TEXT,
  model         TEXT,
  language      TEXT NOT NULL DEFAULT 'zh',
  version       INTEGER NOT NULL DEFAULT 1,    -- increments on every regeneration
  sections_json TEXT NOT NULL DEFAULT '[]',    -- see §6.4 Section object
  partial       INTEGER NOT NULL DEFAULT 0,    -- 1 if some sections were filled by offline template
  followups_source_mode TEXT,                  -- §12 retrieval mode: live|cached|seed
  content_hash  TEXT,                          -- sha256 of sections_json
  job_id        TEXT,
  error         TEXT,
  started_at    TEXT,
  completed_at  TEXT
);
CREATE TABLE reading_idea_sync (
  paper_id TEXT PRIMARY KEY REFERENCES readings(paper_id) ON DELETE CASCADE,
  reading_version INTEGER NOT NULL
);

-- deadlines ----------------------------------------------------------------
CREATE TABLE deadlines (
  id                   TEXT PRIMARY KEY,       -- '{conf_key}-{year}-{round_idx}', e.g. 'cvpr-2027-0'
  conf_key             TEXT NOT NULL,          -- cvpr|iccv|neurips|icml|iclr|aaai|ijcai|acl|siggraph|acmmm
  conf_title           TEXT NOT NULL,          -- 'CVPR'
  conf_full_name       TEXT,
  year                 INTEGER NOT NULL,
  round_label          TEXT,                   -- 'Round 1', 'Main', comment from CCFDDL
  abstract_deadline_utc TEXT,                  -- ISO UTC or NULL
  deadline_utc         TEXT,                   -- ISO UTC or NULL ('TBD')
  original_abstract_text TEXT,                 -- verbatim '2026-11-07 23:59:59'
  original_deadline_text TEXT,
  original_timezone    TEXT NOT NULL,          -- 'AoE' | 'UTC-7' | 'UTC+8' ...
  conf_dates           TEXT,                   -- 'June 11-15, 2027'
  place                TEXT,
  link                 TEXT,                   -- official site
  dblp                 TEXT,
  ccf_rank             TEXT NOT NULL DEFAULT 'A',
  category             TEXT,                   -- CCFDDL 'sub' e.g. 'AI', 'CG', 'MX'
  source_mode          TEXT NOT NULL CHECK (source_mode IN ('live','cached','seed')),
  updated_at           TEXT NOT NULL
);
CREATE INDEX idx_deadlines_time ON deadlines(deadline_utc);

-- news ---------------------------------------------------------------------
CREATE TABLE news (
  id            TEXT PRIMARY KEY,              -- '{source}:{sha1(guid or url)[:16]}'
  source        TEXT NOT NULL CHECK (source IN ('jiqizhixin','zaihua')),
  title         TEXT NOT NULL,
  summary       TEXT NOT NULL DEFAULT '',      -- plain text, ≤ 600 chars
  url           TEXT NOT NULL,
  author        TEXT,
  image_url     TEXT,
  published_at  TEXT,
  fetched_at    TEXT NOT NULL,
  source_mode   TEXT NOT NULL CHECK (source_mode IN ('live','cached','seed'))
);
CREATE INDEX idx_news_pub ON news(published_at DESC);

-- telemetry ----------------------------------------------------------------
CREATE TABLE gpu_nodes (
  id            TEXT PRIMARY KEY,              -- slug ^[a-z0-9][a-z0-9_-]{0,31}$ ; 'local' reserved
  name          TEXT NOT NULL,
  kind          TEXT NOT NULL CHECK (kind IN ('local','ssh','http','demo')),
  ssh_target    TEXT,                          -- 'user@host' (validated, no spaces/leading '-')
  ssh_port      INTEGER,
  push_token_hash TEXT,                        -- sha256 of per-node token (http kind)
  enabled       INTEGER NOT NULL DEFAULT 1,
  last_seen_at  TEXT,
  last_error    TEXT,
  created_at    TEXT NOT NULL
);
CREATE TABLE gpu_samples (
  node_id       TEXT NOT NULL REFERENCES gpu_nodes(id) ON DELETE CASCADE,
  gpu_index     INTEGER NOT NULL,
  ts            TEXT NOT NULL,
  uuid          TEXT,
  name          TEXT,
  util_pct      REAL,
  mem_used_mb   REAL,
  mem_total_mb  REAL,
  temp_c        REAL,
  power_w       REAL,
  power_limit_w REAL,
  processes_json TEXT NOT NULL DEFAULT '[]',   -- [{"pid":123,"name":"python","mem_mb":20480}]
  PRIMARY KEY (node_id, gpu_index, ts)
);
CREATE TABLE runs (
  id            TEXT PRIMARY KEY,              -- uuid4 hex
  run_key       TEXT NOT NULL UNIQUE,          -- client-supplied stable key, e.g. 'wm-v3-seed1'
  name          TEXT NOT NULL,
  project       TEXT,
  node_id       TEXT,
  status        TEXT NOT NULL CHECK (status IN ('running','finished','failed','crashed','paused')),
  config_json   TEXT NOT NULL DEFAULT '{}',
  summary_json  TEXT NOT NULL DEFAULT '{}',    -- latest value per metric key, maintained on ingest
  tags_json     TEXT NOT NULL DEFAULT '[]',
  is_demo       INTEGER NOT NULL DEFAULT 0,
  started_at    TEXT NOT NULL,
  updated_at    TEXT NOT NULL,
  finished_at   TEXT
);
CREATE TABLE metrics (
  run_id   TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
  key      TEXT NOT NULL,                      -- 'train/loss', 'eval/fvd', ... ^[\w./-]{1,64}$
  step     INTEGER NOT NULL,
  value    REAL NOT NULL,
  ts       TEXT NOT NULL,
  PRIMARY KEY (run_id, key, step)              -- re-posting a step overwrites (idempotent)
);

-- agents & channels --------------------------------------------------------
CREATE TABLE channels (
  id            TEXT PRIMARY KEY,              -- slug, e.g. 'claude-cli', 'anthropic-official', 'relay-1'
  agent_id      TEXT NOT NULL CHECK (agent_id IN ('claude_code','codex','antigravity','deepseek_harness','custom')),
  kind          TEXT NOT NULL CHECK (kind IN ('local_cli','official_api','relay')),
  label         TEXT NOT NULL,
  protocol      TEXT NOT NULL CHECK (protocol IN ('cli','anthropic','openai','deepseek','gemini')),
  base_url      TEXT,                          -- required for relay; default per protocol for official_api
  model         TEXT,
  api_key       TEXT,                          -- SECRET, never returned
  balance_style TEXT NOT NULL DEFAULT 'none' CHECK (balance_style IN ('none','deepseek','openai_billing','newapi_user','custom_json')),
  balance_url   TEXT,                          -- custom_json only
  balance_path  TEXT,                          -- custom_json dotted path, e.g. 'data.balance'
  enabled       INTEGER NOT NULL DEFAULT 1,
  is_default    INTEGER NOT NULL DEFAULT 0 CHECK (is_default IN (0, 1)),
  env_locked    INTEGER NOT NULL DEFAULT 0,
  created_at    TEXT NOT NULL,
  updated_at    TEXT NOT NULL
);
CREATE UNIQUE INDEX uq_channels_default ON channels(is_default) WHERE is_default = 1;
CREATE TABLE agent_quota_history (
  id           INTEGER PRIMARY KEY,
  agent_id     TEXT NOT NULL,
  channel_id   TEXT,                           -- NULL for account-level (CLI/Orca) quota
  captured_at  TEXT NOT NULL,
  status       TEXT NOT NULL,
  primary_used_pct REAL,
  windows_json TEXT NOT NULL DEFAULT '[]',
  balance_json TEXT,
  source       TEXT NOT NULL
);
CREATE INDEX idx_quota_history ON agent_quota_history(agent_id, channel_id, captured_at, id);

-- assistant ----------------------------------------------------------------
CREATE TABLE assistant_sessions (
  id          TEXT PRIMARY KEY,                -- uuid4 hex
  title       TEXT NOT NULL,
  paper_id    TEXT REFERENCES papers(id) ON DELETE SET NULL,
  channel_id  TEXT,
  created_at  TEXT NOT NULL,
  updated_at  TEXT NOT NULL
);
CREATE TABLE assistant_messages (
  id          TEXT PRIMARY KEY,                -- uuid4 hex
  session_id  TEXT NOT NULL REFERENCES assistant_sessions(id) ON DELETE CASCADE,
  position    INTEGER NOT NULL,                -- increasing within each session
  role        TEXT NOT NULL CHECK (role IN ('system','user','assistant')),
  content     TEXT NOT NULL DEFAULT '',
  channel_id  TEXT,
  agent_id    TEXT,
  model       TEXT,
  status      TEXT NOT NULL CHECK (status IN ('pending','streaming','done','error','cancelled')),
  error       TEXT,
  tokens_in   INTEGER,
  tokens_out  INTEGER,
  created_at  TEXT NOT NULL,
  completed_at TEXT,
  UNIQUE (session_id, position)
);
CREATE UNIQUE INDEX uq_session_active_assistant ON assistant_messages(session_id)
  WHERE role = 'assistant' AND status IN ('pending','streaming');

CREATE TABLE collab_runs (
  id            TEXT PRIMARY KEY,
  goal          TEXT NOT NULL,
  mode          TEXT NOT NULL CHECK (mode IN ('parallel','staged')),
  paper_id      TEXT REFERENCES papers(id) ON DELETE SET NULL,
  status        TEXT NOT NULL CHECK (status IN ('queued','running','paused','succeeded','failed','cancelled')),
  pause_reason  TEXT,                          -- 'quota_exhausted:codex' ...
  plan_json     TEXT NOT NULL,                 -- normalized participants & stages (see §6.6)
  synthesizer_channel_id TEXT,
  synthesis     TEXT,
  created_at    TEXT NOT NULL,
  updated_at    TEXT NOT NULL,
  finished_at   TEXT
);
CREATE TABLE collab_turns (
  id          TEXT PRIMARY KEY,
  run_id      TEXT NOT NULL REFERENCES collab_runs(id) ON DELETE CASCADE,
  stage       INTEGER NOT NULL,                -- 0-based; parallel mode: all participants stage 0, synthesis stage = last
  role        TEXT NOT NULL CHECK (role IN ('planner','critic','coder','verifier','researcher','synthesizer')),
  agent_id    TEXT NOT NULL,
  channel_id  TEXT NOT NULL,
  status      TEXT NOT NULL CHECK (status IN ('pending','running','done','error','skipped','paused','cancelled')),
  prompt      TEXT NOT NULL,
  output      TEXT NOT NULL DEFAULT '',
  error       TEXT,
  started_at  TEXT,
  finished_at TEXT
);
CREATE INDEX idx_turns_run ON collab_turns(run_id, stage);

-- zotero queue -------------------------------------------------------------
CREATE TABLE zotero_queue (
  id             TEXT PRIMARY KEY,             -- uuid4 hex
  paper_id       TEXT NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
  mode           TEXT NOT NULL CHECK (mode IN ('api','webdav')),
  status         TEXT NOT NULL CHECK (status IN ('queued','sent','duplicate','failed')),
  dedup_key      TEXT NOT NULL,                -- 'arxiv:2503.01234'
  destination_id TEXT NOT NULL,                -- stable identity of library or WebDAV inbox, without credentials
  write_token    TEXT,                         -- random 32-hex Zotero write token, reused across retries
  zotero_item_key TEXT,                        -- api mode
  remote_path    TEXT,                         -- webdav mode: '/ResearchHubInbox/arxiv-2503.01234.ris'
  attempts       INTEGER NOT NULL DEFAULT 0,
  next_attempt_at TEXT,
  last_error     TEXT,
  created_at     TEXT NOT NULL,
  updated_at     TEXT NOT NULL,
  UNIQUE (mode, destination_id, dedup_key)
);
```

### 4.3 `data/ideas.sqlite3` (user_version = 1)

```sql
CREATE TABLE ideas (
  id                INTEGER PRIMARY KEY AUTOINCREMENT,
  uid               TEXT NOT NULL UNIQUE,          -- uuid4 hex, stable across devices/exports
  origin_type       TEXT NOT NULL CHECK (origin_type IN ('paper_followup','manual','news')),
  -- immutable provenance (set once at insert) --
  original_excerpt  TEXT NOT NULL DEFAULT '',      -- verbatim §13 sub-idea (or news snippet); '' for manual
  original_hash     TEXT NOT NULL DEFAULT '',      -- sha256(normalized excerpt)
  paper_id          TEXT,                          -- arXiv id (no FK: different DB)
  paper_title       TEXT,
  venue             TEXT,                          -- 'CVPR'
  venue_year        INTEGER,
  distinction       TEXT,
  paper_url         TEXT,
  source_url        TEXT,                          -- news url for origin_type='news'
  reading_version   INTEGER,                       -- readings.version the excerpt came from
  -- editable working state --
  title             TEXT NOT NULL,
  body              TEXT NOT NULL DEFAULT '',      -- markdown (KaTeX allowed)
  tags_json         TEXT NOT NULL DEFAULT '[]',
  status            TEXT NOT NULL DEFAULT 'seed' CHECK (status IN ('seed','validating','experimenting','archived')),
  pinned            INTEGER NOT NULL DEFAULT 0,
  revision          INTEGER NOT NULL DEFAULT 1,    -- == latest idea_versions.revision
  created_at        TEXT NOT NULL,
  updated_at        TEXT NOT NULL,
  updated_by_device TEXT,                          -- client device_id (localStorage uuid)
  deleted_at        TEXT,                          -- tombstone for cross-device sync
  CHECK (origin_type <> 'paper_followup' OR (paper_id IS NOT NULL AND original_hash <> ''))
);
CREATE UNIQUE INDEX uq_ideas_followup ON ideas(paper_id, original_hash) WHERE origin_type = 'paper_followup';
CREATE INDEX idx_ideas_updated ON ideas(updated_at DESC);

CREATE TABLE idea_versions (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  idea_id     INTEGER NOT NULL REFERENCES ideas(id) ON DELETE RESTRICT,
  revision    INTEGER NOT NULL,
  title       TEXT NOT NULL,
  body        TEXT NOT NULL,
  tags_json   TEXT NOT NULL,
  status      TEXT NOT NULL,
  pinned      INTEGER NOT NULL,
  deleted_at  TEXT,
  change_kind TEXT NOT NULL CHECK (change_kind IN ('create','edit','restore','auto_sync','delete','undelete')),
  restored_from INTEGER,                            -- revision number when change_kind='restore'
  device_id   TEXT,
  created_at  TEXT NOT NULL,
  UNIQUE (idea_id, revision)
);

-- immutability guarantees (enforced in DB, tested in test_ideas.py) --
CREATE TRIGGER trg_ideas_provenance_immutable
BEFORE UPDATE ON ideas
WHEN OLD.id IS NOT NEW.id OR OLD.original_excerpt IS NOT NEW.original_excerpt OR OLD.original_hash IS NOT NEW.original_hash
  OR OLD.origin_type IS NOT NEW.origin_type OR OLD.paper_id IS NOT NEW.paper_id
  OR OLD.paper_title IS NOT NEW.paper_title OR OLD.venue IS NOT NEW.venue
  OR OLD.venue_year IS NOT NEW.venue_year OR OLD.distinction IS NOT NEW.distinction
  OR OLD.paper_url IS NOT NEW.paper_url OR OLD.source_url IS NOT NEW.source_url
  OR OLD.reading_version IS NOT NEW.reading_version
  OR OLD.created_at IS NOT NEW.created_at OR OLD.uid IS NOT NEW.uid
BEGIN SELECT RAISE(ABORT, 'idea provenance is immutable'); END;

CREATE TRIGGER trg_ideas_no_delete BEFORE DELETE ON ideas
BEGIN SELECT RAISE(ABORT, 'ideas must be tombstoned'); END;

CREATE TRIGGER trg_idea_versions_no_update BEFORE UPDATE ON idea_versions
BEGIN SELECT RAISE(ABORT, 'idea_versions is append-only'); END;
CREATE TRIGGER trg_idea_versions_no_delete BEFORE DELETE ON idea_versions
BEGIN SELECT RAISE(ABORT, 'idea_versions is append-only'); END;
```

Rules: create the idea and its revision-1 snapshot in one transaction. For edits, restore and tombstone changes, read/compare `base_revision` inside the write transaction, increment the revision and append its snapshot atomically. Use explicit upserts in place of `REPLACE` on versioned tables. Delete and undelete operate on the tombstone alone, and restore copies editable note fields (including `pinned`) while preserving the current tombstone.

---

## 5. REST API Contract

### 5.1 Conventions (apply to every endpoint)

- Base: same origin, prefix `/api`. JSON UTF-8, `Content-Type: application/json; charset=utf-8`. Request bodies ≤ **1 MiB** (`413 payload_too_large`), except `POST /api/telemetry/metrics` and `POST /api/telemetry/nodes/{id}/report` ≤ 4 MiB.
- Auth uses `Authorization: Bearer <token>` exclusively when `RH_ACCESS_TOKEN` is set, including SSE and widget fetches. `GET /api/health` is open. Designated ingestion routes use §5.9 in place of the general bearer check. Handle CORS preflight before auth and send `WWW-Authenticate: Bearer` with 401.
- Time fields: ISO-8601 UTC with `Z`. IDs: papers = arXiv id (`^\d{4}\.\d{4,5}$`), ideas = integer, others = 32-hex or slug.
- Pagination on routes exposing both controls: `?limit=` (default 50, max 200), `?offset=` (default 0), with a stable ID tie-breaker. List responses: `{"items": [...], "total": int, "limit": int, "offset": int}` plus the source block where applicable. Other list routes use their documented envelope.
- **Source block** (on every list sourced from the outside world): `"source_mode": "live"|"cached"|"seed", "updated_at": iso|null, "stale": bool, "last_error": str|null`. Aggregate mode rule: list mode = worst of its sources (`seed` < `cached` < `live`, worst = lowest).
- Job-backed refreshes/readings return `202 Accepted` with `{"job": Job}`; poll `GET /api/jobs/{id}`. Chat, collaboration and Zotero use their endpoint-specific 202 envelopes.
- Errors (all non-2xx except 304): `{"error": {"code": "snake_case", "message": "human readable", "details": {}}}`.

| Status | `error.code` values |
|---|---|
| 400 | `bad_request`, `invalid_json`, `validation_failed` (details = `{"field": "reason"}`) |
| 401 | `unauthorized` |
| 403 | `forbidden` (e.g., telemetry push from non-loopback without token) |
| 404 | `not_found` |
| 405 | `method_not_allowed` |
| 409 | `revision_conflict` (details = `{"current": Idea}`), `locked_by_env`, `job_already_running` (details = `{"job": Job}`), `agent_quota_exhausted` (details = `{"agent_id", "status", "resets_at"}`), `not_configured`, `chat_busy`, `invalid_state`, `already_exists` |
| 413 | `payload_too_large` |
| 422 | `unprocessable` (e.g., paper has no abstract to read) |
| 502 | `upstream_error` (details = `{"upstream": "zotero", "status": 403}`) |
| 503 | `offline` (live-only action requested with `--offline`), `busy` (job or stream capacity reached, or DB busy after timeout) |
| 500 | `internal_error` (message generic; traceback only in server log) |

Shared object schemas (referenced below):

```jsonc
// Job
{ "id": "9f1c…", "kind": "reading_generate", "ref_id": "2503.01234",
  "status": "queued|running|succeeded|failed|cancelled", "progress": 0.4,
  "message": "Generating §6 数学推导", "result": {} , "error": null,
  "created_at": "…", "started_at": "…", "finished_at": null }

// SourceBlock
{ "source_mode": "live", "updated_at": "2026-12-03T07:30:12Z", "stale": false, "last_error": null }

// PaperSummary
{ "id": "2503.01234", "title": "…", "authors": ["A B", "C D"], "venue": "CVPR", "venue_year": 2025,
  "distinction": "highlight", "distinction_detail": null, "ccf_rank": "A", "verified_by": "arxiv_comment",
  "topics": ["embodied"], "arxiv_url": "https://arxiv.org/abs/2503.01234", "pdf_url": "https://arxiv.org/pdf/2503.01234",
  "project_url": null, "code_url": null, "published_at": "2025-03-03T00:00:00Z", "first_seen_at": "…",
  "reading_status": "none|queued|running|ready|failed", "source_mode": "live" }

// Paper = PaperSummary + { "abstract": "…", "evidence": "CVPR 2025 Highlight", "bibtex": "@inproceedings{…}", "zotero": ZoteroItemState[] , "idea_ids": [12, 13] }

// Section
{ "index": 0, "key": "overview", "title": "0. 全局认知", "markdown": "…", "generator": "llm|offline|seed" }

// Reading
{ "paper_id": "2503.01234", "status": "ready", "generator": "llm", "channel_id": "claude-cli", "model": "…",
  "version": 2, "language": "zh", "partial": false, "followups_source_mode": "live",
  "sections": [Section × 14], "job_id": "…", "error": null, "started_at": "…", "completed_at": "…" }

// Idea
{ "id": 12, "uid": "…", "origin_type": "paper_followup", "original_excerpt": "…", "paper_id": "2503.01234",
  "paper_title": "…", "venue": "CVPR", "venue_year": 2025, "distinction": "highlight", "paper_url": "…",
  "source_url": null, "reading_version": 2, "title": "…", "body": "…", "tags": ["world-model"],
  "status": "seed", "pinned": false, "revision": 3, "created_at": "…", "updated_at": "…",
  "updated_by_device": "dev-…", "deleted_at": null }

// IdeaVersion
{ "revision": 2, "title": "…", "body": "…", "tags": [], "status": "seed", "pinned": false, "deleted_at": null, "change_kind": "edit",
  "restored_from": null, "device_id": "dev-…", "created_at": "…" }

// AgentStatus
{ "agent_id": "codex", "name": "Codex", "detected": true,
  "install": { "cli_path": "/Users/x/.local/bin/codex", "version": "0.x", "config_dir_present": true },
  "auth_route": "account|api|relay|none", "account_label": "h***@gmail.com · Plus",
  "status": "ok|warning|critical|exhausted|unknown|unavailable",
  "exhausted": false, "rate_limited": false, "active": true,
  "primary_used_pct": 81, "windows": [ QuotaWindow ], "balance": null | { "amount": 12.34, "currency": "USD|CNY", "granted": 0, "topped_up": 12.34 },
  "burn_rate_pct_per_hour": 9.5, "resets_at": "…", "last_activity_at": "…",
  "channels": [ { "channel_id": "relay-1", "kind": "relay", "status": "ok", "balance": {…} } ],
  "source": "orca|local_files|official_api|relay|seed", "source_mode": "live", "checked_at": "…", "error": null }

// QuotaWindow
{ "kind": "session_5h|weekly|daily|monthly", "used_pct": 81, "window_minutes": 300,
  "resets_at": "2026-12-03T20:10:03Z", "reset_label": "4:10 AM" }

// Channel (GET form — secrets masked)
{ "id": "relay-1", "agent_id": "custom", "kind": "relay", "label": "My Relay", "protocol": "openai",
  "base_url": "https://relay.example.com/v1", "model": "gpt-…", "has_api_key": true, "api_key_masked": "sk-a…9f2c",
  "balance_style": "newapi_user", "balance_url": null, "balance_path": null,
  "enabled": true, "is_default": false, "env_locked": false, "created_at": "…", "updated_at": "…" }

// Message
{ "id": "…", "session_id": "…", "role": "assistant", "content": "…", "channel_id": "…", "agent_id": "claude_code",
  "model": "…", "status": "streaming", "error": null, "tokens_in": null, "tokens_out": null,
  "created_at": "…", "completed_at": null }

// CollabRun
{ "id": "…", "goal": "…", "mode": "parallel|staged", "paper_id": null, "status": "running", "pause_reason": null,
  "plan": CollabPlan, "synthesis": null, "turns": [CollabTurn], "created_at": "…", "updated_at": "…", "finished_at": null }
// CollabTurn
{ "id": "…", "stage": 0, "role": "critic", "agent_id": "codex", "channel_id": "codex-cli", "status": "done",
  "output": "…", "error": null, "started_at": "…", "finished_at": "…" }

// GpuNode
{ "id": "local", "name": "MacBook (no GPU)", "kind": "local|ssh|http|demo", "ssh_target": null, "enabled": true,
  "online": true, "last_seen_at": "…", "last_error": null, "is_demo": false,
  "gpus": [ { "index": 0, "uuid": "GPU-…", "name": "NVIDIA H100 80GB HBM3", "util_pct": 97, "mem_used_mb": 71234,
              "mem_total_mb": 81559, "temp_c": 67, "power_w": 612.3, "power_limit_w": 700,
              "health": "ok|warning|critical", "processes": [ { "pid": 4242, "name": "python", "mem_mb": 70000 } ] } ] }

// Run
{ "id": "…", "run_key": "wm-v3-seed1", "name": "World Model v3", "project": "wm", "node_id": "a100-1",
  "status": "running", "config": {}, "summary": { "train/loss": { "step": 12000, "value": 0.412 } },
  "tags": [], "is_demo": false, "started_at": "…", "updated_at": "…", "finished_at": null }

// Deadline
{ "id": "cvpr-2027-0", "conf_key": "cvpr", "conf_title": "CVPR", "conf_full_name": "…", "year": 2027,
  "round_label": null, "abstract_deadline_utc": "…", "deadline_utc": "…", "original_abstract_text": "…",
  "original_deadline_text": "2026-11-14 23:59:59", "original_timezone": "AoE", "conf_dates": "…", "place": "…",
  "link": "https://cvpr.thecvf.com/", "ccf_rank": "A", "category": "AI", "seconds_left": 1036800,
  "urgency": "ok|warning|critical|past", "source_mode": "live" }

// NewsItem
{ "id": "zaihua:3f2a…", "source": "jiqizhixin|zaihua", "source_label": "机器之心|在花科技圈", "title": "…",
  "summary": "…", "url": "…", "author": null, "image_url": null, "published_at": "…", "source_mode": "live" }

// ZoteroItemState
{ "id": "…", "mode": "api|webdav", "status": "queued|sent|duplicate|failed", "dedup_key": "arxiv:2503.01234",
  "zotero_item_key": "ABCD1234", "remote_path": null, "attempts": 1, "last_error": null, "updated_at": "…" }
```

### 5.2 System

| Method & Path | Query / Body | 2xx Response | Errors |
|---|---|---|---|
| `GET /api/health` | — | `200 {"ok": true, "version": "1.0.0", "time": iso, "offline": bool, "scheduler": bool, "auth_required": bool, "python": "3.12.1", "dbs": {"hub": "ok", "ideas": "ok"}}` | — |
| `GET /api/settings` | — | `200 {"settings": SettingsDoc (secrets replaced by {"has_value": bool, "masked": "sk-a…1234"}), "locked_by_env": [str], "warnings": [str]}` | 401 |
| `PUT /api/settings` | Partial `SettingsDoc` (deep-merge). Secret: omit = unchanged, `""` = clear, string = set. | `200` same as GET | 400 `validation_failed`, 409 `locked_by_env` |
| `GET /api/overview` | — | `200 {"agents": [AgentStatus], "gpu": {"nodes_online": int, "gpus_total": int, "gpus_busy": int, "avg_util_pct": float, "hottest_c": float, "is_demo": bool}, "runs": [Run ≤ 4 active], "deadlines": [Deadline ≤ 4 upcoming], "papers": [PaperSummary ≤ 6 from latest radar day], "ideas": [Idea ≤ 4 recent], "news": [NewsItem ≤ 6], "sources": {"radar": SourceBlock, "news": SourceBlock, "deadlines": SourceBlock, "agents": SourceBlock, "gpu": SourceBlock}}` | 401 |
| `GET /api/search` | `q` (required, 1–200 chars), `types` (csv of `papers,deadlines,news,ideas,actions`; default all), `limit` per type (default 6, max 20) | `200 {"q": str, "groups": [{"type": "papers", "items": [{"id": str, "title": str, "subtitle": str, "route": "#/papers/2503.01234", "score": float}]}]}` — `actions` are static: `toggle_theme`, `detect_quotas`, `refresh_radar`, `open_widget_setup`, `open_assistant`, `sync_zotero`, routes like `action:toggle_theme`. Matching: case-insensitive substring over title/authors/venue/summary/body (SQL `LIKE` with escaped `%_`), score = title hit 2 + other 1 + recency bonus. | 400 |
| `GET /api/jobs/{id}` | — | `200 Job` | 404 |
| `GET /api/jobs` | `kind`, `status`, `limit` | `200 {"items": [Job], "total", "limit", "offset"}` | — |

### 5.3 Papers & Readings (`server/papers.py`)

| Method & Path | Query / Body | 2xx Response | Errors |
|---|---|---|---|
| `GET /api/papers` | `venue` (canonical name, csv allowed), `distinction` (csv of oral/spotlight/highlight/award), `year`, `topic`, `q`, `has_reading` (`true`/`false`), `day` (`YYYY-MM-DD`, radar day; `latest` = most recent), `sort` (`seen` default \| `published` \| `venue`), `limit`, `offset` | `200 {"items": [PaperSummary], "total", "limit", "offset", ...SourceBlock, "radar_day": "2026-12-03", "venues": [{"venue": "CVPR", "count": 7}]}` | 400 |
| `GET /api/papers/{id}` | — | `200 Paper` | 404 |
| `POST /api/papers/refresh` | `{}` | `202 {"job": Job}` | 409 `job_already_running`, 503 `offline` |
| `GET /api/papers/{id}/reading` | — | `200 Reading` (if none: `200 {"paper_id", "status": "none", "sections": []}`) | 404 (paper) |
| `POST /api/papers/{id}/reading` | `{"force": false, "channel_id": null}` (`channel_id` null = `settings.papers.reading_channel_id` → default channel → offline template) | `202 {"job": Job, "reading": Reading(status queued)}`; if ready and `force=false` → `200 Reading` | 404, 409 `job_already_running`, 409 `agent_quota_exhausted`, 422 |
| `GET /api/papers/{id}/citation` | `format` = `bibtex` (default) \| `ris` | `200 {"format": "bibtex", "text": "…"}` | 404, 400 |
| `GET /api/papers/{id}/context` | — | `200 {"paper_id", "title", "url", "venue_badge": "CVPR 2025 · Highlight", "reading_excerpt": str (≤ 24 000 chars, all sections concatenated)}` (used by assistant pill preview) | 404 |

### 5.4 Ideas (`server/ideas.py`)

| Method & Path | Query / Body | 2xx Response | Errors |
|---|---|---|---|
| `GET /api/ideas` | `status` (csv), `q`, `paper_id`, `tag`, `origin_type`, `include_deleted` (default false), `limit`, `offset`; sync mode: `after_change` (opaque cursor; `0` for initial sync) and `limit` only | `200 {"items": [Idea], "total", "limit", "offset", "server_time": iso}`; sync mode: `200 {"items": [Idea], "next_change": str, "has_more": bool}` | 400 |
| `POST /api/ideas` | `{"title": str 1–200 (required), "body": str ≤ 100 000, "tags": [str ≤ 32 chars] ≤ 20, "status": "seed", "origin_type": "manual"\|"news", "original_excerpt": str (news only), "source_url": str (news only), "device_id": str}` | `201 Idea` (revision 1, version `create`) | 400 |
| `GET /api/ideas/{id}` | — | `200 Idea` | 404 |
| `PATCH /api/ideas/{id}` | `{"base_revision": int (required), "title"?, "body"?, "tags"?, "status"?, "pinned"?, "device_id"?}` — any provenance field → 400 | `200 Idea` (revision+1, version `edit`) | 400, 404, 409 `revision_conflict` (details.current = server Idea) |
| `DELETE /api/ideas/{id}` | `?base_revision=` (required) | `200 Idea` (tombstoned) | 404, 409 |
| `POST /api/ideas/{id}/undelete` | `{"base_revision": int}` | `200 Idea` | 404, 409 |
| `GET /api/ideas/{id}/versions` | `limit`, `offset` | `200 {"items": [IdeaVersion] (newest first), "total", "limit", "offset"}` | 404 |
| `GET /api/ideas/{id}/versions/{revision}` | — | `200 IdeaVersion` | 404 |
| `POST /api/ideas/{id}/restore` | `{"revision": int, "base_revision": int, "device_id"?}` | `200 Idea` (new revision with restored title/body/tags/status/pinned, version `restore`, `restored_from`) | 404, 409 |
| `POST /api/ideas/sync-from-papers` | `{"paper_id": null}` (null = all ready readings) | `200 {"created": int, "skipped_existing": int, "ideas": [Idea]}` | 404 |

### 5.5 Zotero (`server/zotero.py`)

| Method & Path | Query / Body | 2xx Response | Errors |
|---|---|---|---|
| `GET /api/zotero/status` | — | `200 {"mode": "api\|webdav\|auto", "effective_mode": "api\|webdav\|none", "api": {"configured": bool, "library_type": "user", "library_id": "123", "has_api_key": bool, "last_ok_at": iso\|null, "last_error": str\|null}, "webdav": {"configured": bool, "url": "https://dav.example.com/dav/", "inbox": "ResearchHubInbox", "pending_remote": int\|null, "last_ok_at", "last_error"}, "queue": {"queued": int, "failed": int, "sent": int, "duplicate": int}, "sync_command": "python3 scripts/zotero_webdav_sync.py --watch --webdav-url … --inbox ResearchHubInbox"}` | — |
| `POST /api/zotero/save` | `{"paper_id": "2503.01234", "mode": "auto"\|"api"\|"webdav"}` | `200 ZoteroItemState` (status `sent` or `duplicate`) on immediate success; `202 ZoteroItemState` (status `queued`) when already in flight or scheduled for retry | 404, 409 `not_configured`, 502 `upstream_error` (non-retryable, e.g. 403 bad key) |
| `GET /api/zotero/queue` | `status`, `limit`, `offset` | `200 {"items": [ZoteroItemState + {"paper_id", "paper_title"}], "total", "limit", "offset"}` | — |
| `POST /api/zotero/queue/{id}/retry` | `{}` | `200 ZoteroItemState` (sent/duplicate already complete or completed now), or `202 ZoteroItemState` (queued) | 404, 409 `not_configured` if the original destination is unavailable, 502 `upstream_error` |
| `POST /api/zotero/test` | `{"mode": "api"\|"webdav"}` | `200 {"ok": bool, "detail": str}` (api: `GET /keys/current`; webdav: `PROPFIND Depth:0` on inbox, `MKCOL` if 404) | 409 `not_configured` |

### 5.6 Agents HUD & Channels (`server/agents_hud.py`, `server/assistant.py`)

| Method & Path | Query / Body | 2xx Response | Errors |
|---|---|---|---|
| `GET /api/agents` | — | `200 {"items": [AgentStatus × 4 in order claude_code, codex, antigravity, deepseek_harness], "paused": bool, "pause_reason": str\|null, "thresholds": {"warn_pct": 70, "critical_pct": 90, "auto_pause_threshold": 98}, "refresh_seconds": 60, ...SourceBlock}` (served from cache, never blocks > 50 ms) | — |
| `POST /api/agents/refresh` | `{"agent_id": null}` | `200` same as GET after synchronous refresh (hard cap 10 s; agents not finished keep previous value with `stale: true`) | — |
| `GET /api/agents/{agent_id}` | — | `200 AgentStatus + {"history": [{"captured_at", "primary_used_pct", "status"}] (last 48 h)}` | 404 |
| `GET /api/channels` | `agent_id`, `kind` | `200 {"items": [Channel]}` | — |
| `POST /api/channels` | `{"id"?: slug, "agent_id", "kind", "label", "protocol", "base_url"?, "model"?, "api_key"?, "balance_style"?, "balance_url"?, "balance_path"?, "enabled"?: true, "is_default"?: false}` — `relay` requires `base_url` (https, or http only for loopback/LAN private IPs); `local_cli` requires `protocol: "cli"` and `agent_id != custom` | `201 Channel` | 400, 409 (id exists) |
| `PATCH /api/channels/{id}` | any subset of POST fields; `api_key` semantics as settings secrets | `200 Channel` | 400, 404, 409 `locked_by_env` |
| `DELETE /api/channels/{id}` | — | `204` | 404, 409 `locked_by_env` |
| `POST /api/channels/{id}/test` | `{}` | `200 {"ok": bool, "latency_ms": int, "model": str\|null, "reply_preview": str ≤ 200, "balance": {…}\|null, "error": str\|null}` (sends `"ping"` with `max_tokens` 16 / CLI `--version`) | 404, 409 `agent_quota_exhausted` |

### 5.7 Assistant chat (`server/assistant.py`)

| Method & Path | Query / Body | 2xx Response | Errors |
|---|---|---|---|
| `GET /api/assistant/sessions` | `paper_id`, `limit`, `offset` | `200 {"items": [{"id", "title", "paper_id", "channel_id", "message_count", "last_message_at", "created_at", "updated_at"}], ...}` | — |
| `POST /api/assistant/sessions` | `{"title"?: str, "paper_id"?: str, "channel_id"?: str}` | `201 {"session": Session, "messages": []}` | 400, 404 (paper/channel) |
| `GET /api/assistant/sessions/{id}` | — | `200 {"session": Session, "messages": [Message]}` | 404 |
| `PATCH /api/assistant/sessions/{id}` | `{"title"?, "paper_id"? (null detaches context), "channel_id"?}` | `200 {"session": Session}` | 400, 404 |
| `DELETE /api/assistant/sessions/{id}` | — | `204` | 404 |
| `POST /api/assistant/sessions/{id}/messages` | `{"content": str 1–32 000, "channel_id"?: str, "include_paper_context"?: true}` | `202 {"user_message": Message(done), "assistant_message": Message(pending), "stream_url": "/api/assistant/messages/{mid}/stream", "poll_url": "/api/assistant/messages/{mid}"}` | 400, 404, 409 `agent_quota_exhausted`, `not_configured`, `chat_busy` |
| `GET /api/assistant/messages/{id}/stream` | `after_seq` (int, default -1) | `200 text/event-stream` (see §6.6.3) | 404 |
| `GET /api/assistant/messages/{id}` | `after_seq` (int, default -1) | `200 {"message": Message, "chunks": [{"seq": int, "text": str}], "next_seq": int, "reset": bool}` (exclusive cursor; `next_seq` is the last consumed ID, forwarded as `after_seq`. When `reset` is true, replace rendered content with `message.content`.) | 404 |
| `POST /api/assistant/messages/{id}/cancel` | `{}` | `200 {"message": Message}` (cancel pending/streaming; return existing state for terminal messages) | 404 |

### 5.8 Multi-agent collaboration (`server/assistant.py`)

| Method & Path | Query / Body | 2xx Response | Errors |
|---|---|---|---|
| `GET /api/collab/runs` | `status`, `limit`, `offset` | `200 {"items": [CollabRun without turns' output (≤ 200 char preview)], ...}` | — |
| `POST /api/collab/runs` | `CollabCreate` (below) | `202 {"run": CollabRun, "stream_url": "/api/collab/runs/{id}/stream"}` | 400, 404, 409 `agent_quota_exhausted` (any participant exhausted at creation) |
| `GET /api/collab/runs/{id}` | — | `200 CollabRun` (full outputs) | 404 |
| `GET /api/collab/runs/{id}/stream` | `after_seq` | `200 text/event-stream` (events §6.6.3) | 404 |
| `POST /api/collab/runs/{id}/cancel` | `{}` | `200 CollabRun` | 404 |
| `POST /api/collab/runs/{id}/resume` | `{"skip_agents"?: ["codex"]}` (skip = mark remaining turns `skipped`) | `202 CollabRun` | 404, 409 (not paused / still exhausted) |
| `GET /api/collab/presets` | — | `200 {"items": [{"id": "review_paper", "label": "论文审稿圆桌", "mode": "staged", "participants": [...] }, {"id": "repro_plan", ...}, {"id": "idea_stress_test", ...}]}` | — |

```jsonc
// CollabCreate
{ "goal": "Stress-test the §13 idea and design the decisive experiment",   // 1–8000 chars
  "mode": "staged",                                                         // "parallel" | "staged"
  "paper_id": "2503.01234",                                                 // optional → context injected for all turns
  "participants": [                                                         // 1–6 entries
    { "agent_id": "claude_code", "channel_id": "claude-cli", "role": "planner",  "stage": 0 },
    { "agent_id": "codex",       "channel_id": "codex-cli",  "role": "critic",   "stage": 1 },
    { "agent_id": "deepseek_harness", "channel_id": "deepseek-official", "role": "verifier", "stage": 1 },
    { "agent_id": "antigravity", "channel_id": "agy-cli",    "role": "researcher","stage": 2 }
  ],                                                                         // stage ignored in parallel mode
  "synthesizer_channel_id": "claude-cli",                                    // optional; default = first participant's channel
  "max_turn_seconds": 600 }
```

### 5.9 Telemetry (`server/telemetry.py`)

| Method & Path | Query / Body | 2xx Response | Errors |
|---|---|---|---|
| `GET /api/telemetry/nodes` | — | `200 {"items": [GpuNode], "is_demo": bool, ...SourceBlock}` (`is_demo` true when no real node reported in last 5 min → demo nodes from `seeds/telemetry_demo.json` with `kind: "demo"`, `source_mode: "seed"`) | — |
| `POST /api/telemetry/nodes` | `{"id": slug, "name": str, "kind": "ssh"\|"http", "ssh_target"?: "user@host", "ssh_port"?: 22}` | `201 GpuNode + {"push_token": str}` (http kind only; **shown exactly once**) | 400, 409 |
| `PATCH /api/telemetry/nodes/{id}` | `{"name"?, "enabled"?, "ssh_target"?, "ssh_port"?, "rotate_token"?: true}` | `200 GpuNode (+ push_token if rotated)` | 400, 404 |
| `DELETE /api/telemetry/nodes/{id}` | — | `204` (`local` cannot be deleted → 400) | 400, 404 |
| `POST /api/telemetry/nodes/{id}/report` | Header `Authorization: Bearer <node push_token or RH_TELEMETRY_TOKEN>`. Body `{"gpus": [{"index", "uuid", "name", "util_pct", "mem_used_mb", "mem_total_mb", "temp_c", "power_w", "power_limit_w", "processes": [{"pid", "name", "mem_mb"}]}], "hostname": str, "ts": iso?}` | `204` | 400, 401, 404 |
| `GET /api/telemetry/nodes/{id}/history` | `minutes` (default 60, max 2880), `gpu_index` | `200 {"node_id", "series": [{"gpu_index": 0, "points": [[iso, util_pct, mem_used_mb, temp_c]]}]}` (downsampled ≤ 240 points/GPU) | 404 |
| `GET /api/telemetry/runs` | `status`, `project`, `q`, `limit`, `offset` | `200 {"items": [Run], ...}` (demo runs included only if `is_demo`) | — |
| `POST /api/telemetry/runs` | `{"run_key": str ^[\w.-]{1,96}$ (required), "name"?: str, "project"?: str, "node_id"?: str, "status"?: "running", "config"?: obj (≤ 64 KB), "tags"?: [str]}` — upsert by `run_key` | `201 Run` (created) / `200 Run` (updated) | 400, 401 |
| `GET /api/telemetry/runs/{id}` | — | `200 Run + {"metric_keys": ["train/loss", …]}` | 404 |
| `PATCH /api/telemetry/runs/{id}` | `{"status"?, "name"?, "tags"?}` (`finished_at` set when status leaves running) | `200 Run` | 400, 404 |
| `DELETE /api/telemetry/runs/{id}` | — | `204` | 404 |
| `POST /api/telemetry/metrics` | `{"run_id"?: str, "run_key"?: str (one required; run_key auto-creates run), "points": [{"key": str, "step": int ≥ 0, "value": number (finite), "ts"?: iso}] (1–5000)}` | `200 {"run_id": str, "accepted": int, "rejected": int, "errors": [{"index": int, "reason": str}] (≤ 20)}` | 400, 401, 404, 413 |
| `GET /api/telemetry/runs/{id}/metrics` | `keys` (csv; default all), `since_step`, `max_points` (default 500, max 5000; LTTB-lite stride downsample) | `200 {"run_id", "series": [{"key": "train/loss", "points": [[step, value]]}]}` | 404 |
| `GET /api/telemetry/agent-script` | — | `200 text/x-python` = `scripts/gpu_push_agent.py` | — |

Auth for ingestion (`POST runs`, `POST metrics`, `report`): accepted if (a) `RH_ACCESS_TOKEN` bearer, or (b) `RH_TELEMETRY_TOKEN` bearer, or (c) per-node push token (report only), or (d) no tokens configured **and** client is loopback. Otherwise `401`/`403`.

### 5.10 Feeds (`server/feeds.py`)

| Method & Path | Query / Body | 2xx Response | Errors |
|---|---|---|---|
| `GET /api/news` | `source` (`jiqizhixin`\|`zaihua`, csv), `q`, `since` (iso), `limit`, `offset` | `200 {"items": [NewsItem], "total", "limit", "offset", ...SourceBlock, "sources": {"jiqizhixin": SourceBlock, "zaihua": SourceBlock}}` | 400 |
| `POST /api/news/refresh` | `{}` | `202 {"job": Job}` | 409, 503 |
| `GET /api/deadlines` | `conf` (csv of conf_key), `include_past` (default false; past = deadline > 7 days ago), `limit` | `200 {"items": [Deadline] sorted by deadline_utc asc (TBD last), ...SourceBlock, "conferences": ["cvpr","iccv","neurips","icml","iclr","aaai","ijcai","acl","siggraph","acmmm"]}` | 400 |
| `POST /api/deadlines/refresh` | `{}` | `202 {"job": Job}` | 409, 503 |

`urgency`: use the full-paper deadline. TBD/unresolved → `seconds_left: null`, `urgency: "ok"`; expired (`≤ 0`) → `past`; positive and < 48 h → `critical`; < 7 d → `warning`; otherwise `ok`.

### 5.11 Widget (`server/widget.py`)

| Method & Path | Query / Body | 2xx Response | Errors |
|---|---|---|---|
| `GET /api/widget` | `size` (`large` default \| `medium` \| `small` \| `lock`); headers `Authorization` (if auth), `If-None-Match` | `200 WidgetPayload` with `ETag: "w/<sha1[:16]>"`, `Cache-Control: private, no-cache`, `Vary: Authorization`, `Content-Length` ≤ 2048; or `304` after auth | 401 |
| `GET /api/widget/script` | `server` (optional HTTP(S) base URL override), `size` default param | `200 text/javascript; charset=utf-8` — template from `clients/ios/research_hub_widget.js` with the URL serialized as a JavaScript string literal and an empty token slot; `Content-Disposition: inline; filename="research_hub_widget.js"` | 400 |

```jsonc
// WidgetPayload (size=large; smaller sizes drop keys: medium → no "nw","idea" ; small → "ag","ddl"[0],"gpu" ; lock → "ag","ddl"[0])
{
  "v": 1,                                       // schema version
  "t": "2026-12-03T08:00:00Z",                  // generated_at
  "m": "live",                                  // aggregate source mode: live|cached|seed
  "ag": [ { "k": "cc", "p": 42, "s": "ok", "r": 8040, "x": 0 },      // k: cc|cx|ag|ds ; p: primary used % (int, -1 unknown)
          { "k": "cx", "p": 81, "s": "warn", "r": 15600, "x": 0 },   // s: ok|warn|crit|exh|unk ; r: seconds to reset ; x: 1 exhausted
          { "k": "ag", "p": -1, "s": "unk", "r": 0, "x": 0 },
          { "k": "ds", "p": 12, "s": "ok", "r": 0, "x": 0, "b": "¥38.2" } ],   // b: balance string (≤ 10 chars) when balance-based
  "gpu": { "n": 2, "g": 16, "b": 13, "u": 78, "h": 71, "d": 0 },     // nodes, gpus, busy gpus, avg util %, hottest °C, demo flag
  "run": [ { "n": "wm-v3", "s": "run", "st": 12000, "l": 0.412, "tr": -1 } ],   // ≤ 2 ; name ≤ 16 chars ; tr: -1 down 0 flat 1 up
  "ddl": [ { "c": "CVPR", "y": 2027, "d": 1036800, "u": "warn" } ],  // ≤ 3 ; d: seconds left
  "pap": [ { "i": "2503.01234", "t": "Title truncated to 56 chars…", "v": "CVPR25", "x": "HL" } ],  // ≤ 3 ; x: OR|SP|HL|AW
  "nw":  [ { "s": "jq", "t": "Title truncated to 40 chars…" } ],    // ≤ 2 ; s: jq|zh
  "idea":[ { "i": 12, "t": "Title truncated to 40 chars…" } ]        // ≤ 2
}
```

Deep links are constructed client-side from the injected base URL: `#/overview`, `#/papers/{i}`, `#/ideas/{i}`, `#/telemetry`, `#/deadlines`, `#/news`, `#/assistant?panel=quota`. Truncation ladder in `build_payload`: if serialized (compact separators `(",", ":")`, `ensure_ascii=False`, UTF-8) > 2048 bytes → shorten titles to 40/32/24 → drop `idea` → drop `nw` → reduce `pap` to 2 → `run` to 1 (each step re-measured).

### 5.12 Static & PWA routes (`server/app.py`)

| Path | Behaviour |
|---|---|
| `GET /` | `web/index.html`, `Cache-Control: no-cache` |
| `GET /sw.js` | `web/sw.js`, `Cache-Control: no-cache`, `Service-Worker-Allowed: /` |
| `GET /manifest.webmanifest` | `application/manifest+json` |
| `GET /styles/*`, `/js/*`, `/icons/*`, `/vendor/*` | files under `web/`, `Cache-Control: public, max-age=3600` + `ETag` (mtime-size) ; `304` on match |
| `GET /<anything else non-/api>` | `404` HTML (SPA uses hash routing, so no catch-all rewrite needed) |
| `HEAD` on any GET route | headers only |
| `OPTIONS /api/*` | CORS preflight (`204`) only for allowed origins |

Serve PWA deployments on iPhone/iPad from an HTTPS origin (a TLS reverse proxy may forward to the local Python server). Browser loopback is the local development exception to the service worker secure-context requirement.

---

## 6. Module Specifications & Data-Source Strategies

### 6.1 `net.py` — the only outbound HTTP path

- `fetch(url, method="GET", headers=None, data=None, timeout=cfg.http_timeout, max_bytes=8_000_000, etag=None, last_modified=None, retries=1)` using `urllib.request` with an `OpenerDirector` whose redirect handler rejects non-`http(s)` schemes and caps redirects at 5.
- Default headers: `User-Agent: ResearchHub/1.0 (+https://github.com/orbit-nomad/research-hub)`, `Accept-Encoding: gzip`. Read and inflate incrementally with caps on wire and decoded bytes. Close responses on all paths. Treat urllib's `HTTPError` for 304 as a response.
- Automatically retry GET/HEAD once on transient network errors, 429 or 5xx, with 1.5 s backoff or a valid `Retry-After` (seconds or HTTP-date, up to 30 s). Mutating requests use module-specific retry and idempotency rules. Bound the total operation with a monotonic deadline, including reads and retries.
- `RH_OFFLINE` → raise `OfflineError` immediately (tests rely on this).
- Response: `Response(status, headers, body: bytes, url)`; helpers `.text()` (charset sniff, fallback utf-8 with `errors="replace"`), `.json()`.
- `HTMLCollector(html.parser.HTMLParser)`: generic element collector by tag + class/attr predicates, used by radar and Telegram parsers. `strip_html()` → plain text (collapse whitespace, unescape entities).

### 6.2 Universal degradation contract (`source_state` + `source_mode`)

For every source `S` with refresh fn `refresh_S()`:

1. Attempt live fetch with `RH_HTTP_TIMEOUT`. Scope validators to the exact URL and request variant, including RSS relays and individual CCFDDL files. Send validators only when the matching validated snapshot is available.
2. **Success** → commit validated rows and their validators together. A 304 revalidates the matching snapshot, restores its live mode and clears the error and failure count. Retry unconditionally once if the snapshot is absent. Radar candidate parsing can succeed with zero accepted papers after filtering.
3. **Failure** (network, non-2xx, parser returned 0 items, `OfflineError`) → record `last_error` (short, no secrets), `consecutive_failures += 1`.
   - If DB already has rows from a past live fetch → serve them; set list `source_mode='cached'`, `stale = (now - last_success_at) > 2 × refresh_interval`. Item rows are rewritten to `cached` on first failure after a live period.
   - If DB has no live rows → load `server/seeds/<S>.json` (idempotent upsert, `source_mode='seed'`); list `source_mode='seed'`.
4. Seeds never overwrite live/cached rows (`INSERT … ON CONFLICT DO NOTHING`).
5. Backoff: after 3 consecutive failures, double the scheduler interval up to at least its normal cadence (6 h cap on the added delay). A manual refresh bypasses backoff but still respects offline mode and active-job deduplication.
6. Parsers skip malformed items and count `parse_skipped`. Invalid documents and unsupported syntax fail the source refresh. Derive the list's aggregate mode from requested sources and returned item modes.
7. The UI shows a `cached`/`seed` badge (Antigravity) with tooltip `last_error` + `updated_at`.

### 6.3 `papers.py` — Radar → venue filter → enrichment

**Step 1 — Radar scrape** (`RH_RADAR_URL`):
1. Fetch `index.html`. First parse each `<article class="card" id="arxiv-…">` using its arXiv link, title, labels and `<details class="bib">`. Try the following fallbacks if there are zero candidates:
   a. Embedded JSON: `<script type="application/json">`, `<script id="__NEXT_DATA__">`, or `window.__DATA__ = {...};` / `const papers = [...]` (regex `=\s*(\[|\{)` then bracket-balanced extraction + `json.loads`).
   b. Linked data file: regex `fetch\(["']([^"']+\.json)["']\)` or `src="…data….js"` in the HTML → resolve with `urljoin` (same host only) → parse JSON.
   c. DOM scan with `HTMLCollector`: every `<a href>` matching `arxiv\.org/(?:abs|pdf|html)/(\d{4}\.\d{4,5})(?:v\d+)?` ; candidate title = anchor text if ≥ 12 chars else text of nearest preceding heading/`.title`/`<strong>` in the same card container; `raw_label` = text of the card (≤ 400 chars) to capture tags like "CVPR 2025 Highlight".
2. Normalize: `arxiv_id` without version; dedupe; keep radar order as `position`.
3. Codex must save the real page as `tests/fixtures/radar.html` on first implementation and add a parser test pinned to it.

**Step 2 — arXiv enrichment**: `https://export.arxiv.org/api/query?id_list=<≤50 ids csv>&max_results=50`; parse Atom with `xml.etree.ElementTree` (ns `http://www.w3.org/2005/Atom`, `http://arxiv.org/schemas/atom`): `title`, `summary`, `author/name`, `published`, `arxiv:comment`, `arxiv:journal_ref`, `link[@title='pdf']`. Share the ≥ 3 s spacing and single concurrent call across enrichment and §12 retrieval. Extract `project_url`/`code_url` from comment/abstract URLs (`github.com/…` → code_url, other https → project_url).

**Step 3 — Venue classifier** `classify_venue(meta) -> Optional[Classification]`, first decisive source wins:

| Priority | Source | Rule |
|---|---|---|
| 1 | `seeds/venue_whitelist.json` | exact arXiv id → `{venue, year, distinction, detail, evidence_url}` (`verified_by='whitelist'`) |
| 2 | OpenReview (ICLR/NeurIPS/ICML only) | `GET https://api2.openreview.net/notes/search?term=<title>&source=forum&limit=5`; accept note whose normalized title equals ours and whose `content.venue.value` matches `^(ICLR|NeurIPS|ICML) (\d{4}) (Oral|Spotlight|.*Award.*)$` (`verified_by='openreview'`); failures are non-fatal |
| 3 | arXiv `comment` + `journal_ref` | regex below (`verified_by='arxiv_comment'`) |
| 4 | Radar `raw_label` | same regex (`verified_by='radar_label'`) |

Regex set (case-insensitive, applied to `comment + " | " + journal_ref`):
- Venue aliases from `seeds/venues.json`: `AAAI`; `ACL` (not `NAACL`/`EACL`/`Findings`); `CVPR`; `ICCV`; `ICLR`; `ICML`; `NeurIPS|NIPS`; `ACM\s?MM|ACM Multimedia|ACMMM`. Year: `(20\d{2})` or `'(\d{2})` adjacent (≤ 12 chars) to the venue.
- Distinction: `oral` → oral; `spotlight` → spotlight; `highlight` → highlight; `best (student )?paper( award| honorable mention| runner-?up)?|outstanding paper|paper award|award candidate` → award (keep detail text). "award candidate" is **rejected** unless whitelist confirms.
- Reject words anywhere: `workshop|findings|tutorial|demo track|student abstract|under review|submitted to|in submission|extended abstract`.
- Allowed matrix: AAAI/ACL/CVPR/ICCV/ICLR/ICML/NeurIPS → {oral, spotlight, highlight, award}; ACM MM → {award} with detail matching `best paper|outstanding paper` only.
- **Recency ("近三届")**: `venues.json` lists edition years per venue; accept only the latest three editions not later than the current year (e.g., on 2026-12-03: CVPR {2024,2025,2026}, ICCV {2021,2023,2025} since biennial). Missing year → reject (`no_year`).
- CCF rank comes from `venues.json` (`"ccf_edition": 7`, all listed venues rank `A`); anything not in the table is rejected. Rejected candidates go to `radar_rejects` with a reason.

**Step 4 — Topics**: keyword tagging on title+abstract → `embodied` (robot, manipulation, embodied, navigation, VLA, policy), `world_model` (world model, dynamics model, simulator), `video_gen` (video generation, video diffusion, text-to-video), else `deep_learning`.

**Step 5 — Persist**: upsert `papers` and replace that day's `radar_days` rows atomically, including a valid empty result. Then enqueue `reading_generate` for the top `auto_read_count` papers without a ready reading.

Seed fallback: `seeds/papers.json` — ≥ 12 real papers, each with a whitelist entry and `evidence_url`; Codex populates, Claude verifies.

### 6.4 `papers.py` — 14-section deep reading generator

Section registry (fixed; `key` is the API identifier, titles are rendered verbatim in the TOC):

| index | key | title (zh) |
|---|---|---|
| 0 | `overview` | 0. 全局认知 (Problem · Insight · Evidence · Inspiration · 一句话本质) |
| 1 | `problem` | 1. 研究问题与价值 |
| 2 | `prior_gap` | 2. 既有解法与缺口 |
| 3 | `reconstruction` | 3. 从已有线索重建思路 |
| 4 | `intuition` | 4. 核心直觉 |
| 5 | `method_walkthrough` | 5. 方法与完整实例 |
| 6 | `math` | 6. 数学推导 |
| 7 | `experiments` | 7. 实验怎样检验主张 |
| 8 | `takeaways` | 8. Takeaways |
| 9 | `fragile_assumptions` | 9. 最脆弱的假设 |
| 10 | `one_week_repro` | 10. 一周最小复现 |
| 11 | `falsification` | 11. 可证伪的反例 |
| 12 | `followups` | 12. 后续研究 |
| 13 | `followup_ideas` | 13. Follow-up 研究设想 |

Pipeline (`generate_reading`, runs in JobRunner, progress updated per stage):
1. **Input assembly**: metadata + abstract; try full text from `https://arxiv.org/html/{id}` (strip_html, drop references, cap 60 000 chars); else abstract only (`partial` stays 0 but prompt states abstract-only).
2. **§12 retrieval (live)**: Semantic Scholar `GET https://api.semanticscholar.org/graph/v1/paper/arXiv:{id}/citations?fields=title,authors,year,externalIds,publicationDate,venue&limit=100` → classify: **作者自发材料** (author overlap ≥ 1 by normalized name), **真正后续工作** (cites, no overlap, published after); **同期相关工作**: arXiv query `search_query=ti:"<3 key title terms>"&sortBy=submittedDate` within ±120 days of `published_at` that do not cite. Result list passed into the prompt and recorded as `followups_source_mode`; when retrieval fails §12 states explicitly "实时检索不可用（cached/seed）" and uses only cached citations.
3. **LLM call** via `assistant.complete(channel_id, messages, timeout=600)` after `agents_hud.gate()`. Prompt contract (system prompt constant `READING_SYSTEM_PROMPT` in `papers.py`): mentor voice, Chinese, Markdown, LaTeX with `$…$` / `$$…$$`, **output exactly 14 sections headed `## §{n} {title}`**, §3 must not use information from the paper's own results ("不倒果为因"), §5 must walk through a real example from the paper, §6 must label approximations and validity conditions, §7 as "问题 → 实验设计 → 答案" table, §10 must give data / code / baseline / resources / metrics / day-by-day schedule, §11 concrete falsifying input or control experiment, **§13 must contain 2–4 sub-ideas each headed `### 设想 {k}: {title}`** with: motivation from limitations, nearest-neighbour comparison, decisive experiment, kill criterion (否决条件).
4. **Parse**: split on `^##\s*§?\s*(\d{1,2})\b`; map to index; missing sections are filled with the offline template for that section and `partial=1`, `generator` per section reflects origin.
5. **Offline fallback** (no channel configured, quota gate closed, or LLM failure after 1 retry): deterministic "rich structured" template built from metadata + abstract sentences (sentence-split; problem = sentences with "we address|problem|challenge", insight = "we propose|key idea|we introduce", evidence = sentences with numbers/%), §6 shows the general objective family inferred by keywords (diffusion/flow-matching/RL/contrastive) with KaTeX, §10 a generic but concrete 7-day plan, §13 two templated sub-ideas derived from §9 assumptions. Banner sentence at top of §0: "> 离线结构化精读 — 配置模型通道后可一键再生成". `generator='offline'`.
6. **Persist** `readings` and its pending `reading_idea_sync` marker in one hub transaction. Assign version 1 on the first successful generation and increment only on subsequent successful commits. Keep the last committed content during regeneration. If interrupted or failed, restore its ready state when prior content exists and report the attempt failure on the job. Sync ideas idempotently and acknowledge the marker by paper and version. Retry pending markers at boot and periodically. Drain the pending marker for a paper before replacing its reading version.
7. Seed: `seeds/readings.json` provides full readings for ≥ 3 seed papers (`generator='seed'`).

### 6.5 `ideas.py` — §13 sync & versioning

- `sync_from_reading`: take §13 markdown; split on `^###\s+` sub-headings (fallback: whole section = one idea). For each chunk: `excerpt` = verbatim chunk, `original_hash = sha256(normalize(excerpt))` (normalize = strip, collapse whitespace). `INSERT … ON CONFLICT(paper_id, original_hash) WHERE origin_type = 'paper_followup' DO NOTHING` matches the partial index. Append the first `auto_sync` version only for a newly inserted idea, in the same transaction. New ideas use the heading (≤ 120 chars), excerpt as editable body, paper topics + venue as tags and `status='seed'`.
- Edits: optimistic concurrency per §4.3. `device_id` from client `localStorage` (`dev-<uuid>`), surfaced as "edited on iPhone/Mac" via `updated_by_device` + UA hint stored client-side.
- Restore: copies the target version's editable fields into a new revision (`change_kind='restore'`), never rewrites history.
- Cross-device sync: poll `GET /api/ideas?after_change=<cursor>` every 30 s while visible and on `visibilitychange`. Join each idea to its current version and page by ascending `idea_versions.id`, including tombstones. Read each page in one snapshot and set `next_change` to the last returned version ID (echo the input if empty). Clients merge by ID/revision and advance the cursor after applying each page. Offline edits replay in order with their `base_revision`. A 409 opens the side-by-side resolution sheet.

### 6.6 `assistant.py` — Channels, chat, multi-agent engine

#### 6.6.1 Channel drivers

| kind / protocol | Transport | Streaming |
|---|---|---|
| `local_cli` / `cli` | `subprocess.Popen(argv, stdin=PIPE, stdout=PIPE, stderr=PIPE, cwd=<data-dir>/agent_workspace, env=scrubbed, start_new_session=True)`; argv from `settings.agents.<id>.cli_argv`; prompt via stdin or appended as final arg (`prompt_via`) | read stdout incrementally (`os.read` 4 KB) → chunks; timeout → `os.killpg(SIGTERM)` then `SIGKILL` after 5 s |
| `official_api` / `anthropic` | `POST https://api.anthropic.com/v1/messages`, headers `x-api-key`, `anthropic-version: 2023-06-01`, body `{model, max_tokens, system, messages, stream: true}` | parse SSE `content_block_delta.delta.text` |
| `official_api` / `openai` | `POST https://api.openai.com/v1/chat/completions` `{model, messages, stream: true}` | SSE `choices[0].delta.content`, `[DONE]` |
| `official_api` / `deepseek` | `POST https://api.deepseek.com/chat/completions` (OpenAI-compatible) | same as openai |
| `official_api` / `gemini` | `POST https://generativelanguage.googleapis.com/v1beta/models/{model}:streamGenerateContent?alt=sse` header `x-goog-api-key` | SSE `candidates[0].content.parts[*].text` |
| `relay` / `openai` or `anthropic` | same as above with `base_url` | same |

Default channels created at first boot (only if detected/configured): `claude-cli`, `codex-cli`, `agy-cli`, `deepseek-harness-cli` (if binary found), `anthropic-official`, `openai-official`, `deepseek-official`, `gemini-official` (if env keys), `relay-1` (if `RH_RELAY_*`). Default model strings are editable; the plan does not hard-code provider model IDs beyond the settings defaults.

Upstream provider streaming uses `net.stream_sse(url, headers, body, timeout)` with the same URL policy as `fetch`. Read bounded SSE frames incrementally, including multiline `data`, and close the response on cancel, deadline or disconnect from the upstream. Normalize provider completion/error events before publishing browser SSE.

Build the CLI environment from an allowlist of runtime and provider-specific authentication/configuration variables. Drain stdout and stderr concurrently while writing stdin, close stdin after the prompt, use an incremental UTF-8 decoder, cap retained output and always reap the process. The worker owns cancellation and its subprocess handle. Use a locally configured non-interactive restricted CLI profile. An empty cwd alone supplies no isolation.

#### 6.6.2 Paper-context injection

When a session has `paper_id` and `include_paper_context` is true (default), the system message is:
`你是科研助手。当前论文：{title}（{venue} {year} · {distinction}）{arxiv_url}\n\n已有精读（节选）：\n{reading_excerpt ≤ 24k chars, §0, §9, §13 prioritized}`.
Read committed history by session position (last 20 messages, at most 48k chars). Insert the user/assistant pair in one transaction, with at most one active assistant per session (§4.2). A concurrent send receives `409 chat_busy`. Cancel and completion use guarded transitions so late chunks cannot revive terminal messages. Session deletion cancels active work before returning.

#### 6.6.3 Streaming protocol (SSE)

Response headers: `Content-Type: text/event-stream; charset=utf-8`, `Cache-Control: no-store`, `X-Accel-Buffering: no`. Use close-delimited responses (or proper HTTP/1.1 chunk framing), flush each event, and send `: ping` every 15 s. Events end with a blank line and carry `id: <seq>`:

| Event | `data` JSON |
|---|---|
| `delta` | `{"seq": 7, "text": "…"}` (chat) / `{"seq": 7, "turn_id": "…", "text": "…"}` (collab) |
| `turn` | `{"seq": 8, "turn": CollabTurn}` (collab status transitions) |
| `status` | `{"seq": 9, "status": "running|paused|…", "pause_reason": "quota_exhausted:codex"}` |
| `done` | `{"seq": 10, "message": Message}` / `{"seq": 10, "run": CollabRun}` |
| `error` | `{"seq": 10, "code": "agent_quota_exhausted", "message": "…"}` |
| `reset` | `{"seq": 11, "message": Message}` / `{"seq": 11, "run": CollabRun}` (authoritative snapshot replacing local state) |

Use authenticated streaming `fetch` in the browser. Resume from the last applied event using exclusive `after_seq`. Keep a bounded ring buffer per operation (`ChunkBuffer`, `threading.Condition`) and retain finished buffers for 10 min. Reserve a fresh range of safe integer sequence IDs on each stream incarnation so restart/resume cannot reuse IDs. If the cursor falls outside the available range, send a `reset` snapshot with its cursor before resuming live events. Chat polling uses the same cursor/reset rules (§5.7). Collab polling reads the full run. Commit terminal state before publishing its event. Close on terminal state, cap concurrent subscribers and write time, and detach slow/disconnected clients independently of the producer.

#### 6.6.4 Multi-agent engine (Orca-inspired)

- Normalized `CollabPlan` = `{"stages": [[{"role", "agent_id", "channel_id"}...], ...], "synthesizer_channel_id"}`. `parallel` → one stage with all participants + final synthesis stage; `staged` → stages ordered by `stage` index, each stage receives prior stages' outputs ("handoff") in its prompt.
- Execution: one coordinator per run (`JobRunner` kind `collab_run`). Validate channel ownership/enabled status for all participants and the synthesizer. Turns use a separate bounded executor. Under the run lock, recheck cancellation, run state and the quota gate after obtaining an LLM slot and before starting each turn. If blocked, stop dispatch, let in-flight work settle and then set `paused` with `pause_reason='quota_exhausted:<agent>'`. Publish pause only after workers have settled.
- Role prompts (constants): planner (decompose, plan), critic (find weakest assumption, counterexamples), coder (code/pseudocode for minimal repro), verifier (check claims vs evidence, list checks), researcher (related work, positioning), synthesizer (merge, resolve disagreements, decisions + open questions, cite turn ids).
- Synthesis uses successful outputs after the last stage and stores its output in `collab_runs.synthesis`. Synthesis success finalizes the run as `succeeded` even if some participant turns failed. If all participants fail or are skipped, or synthesis fails, finalize as `failed`.
- Resume atomically claims a paused run, re-gates, applies skips and continues from the earliest incomplete stage, retaining completed outputs. If the synthesizer was skipped, use the first eligible remaining participant channel by plan order. Return `409 invalid_state` when a resume cannot proceed without a synthesizer.
- Cancel signals the workers, closes HTTP streams, kills CLI subprocesses, and uses guarded transitions so finished turns stay finished and late results cannot overwrite `cancelled`. On restart, fail interrupted chat attempts and pause incomplete runs with `pause_reason='interrupted'`. Reset interrupted turns to `pending` for explicit resume, preserving completed turns.
- Concurrency cap: global semaphore of 6 concurrent LLM turns across chat + collab + reading.

### 6.7 `agents_hud.py` — detection & quota

Agent registry: `claude_code` ("Claude Code", mark `cc`), `codex` ("Codex", `cx`), `antigravity` ("Antigravity", `ag`), `deepseek_harness` ("DeepSeek Harness", `ds`).

Adapters run in a shared bounded pool with per-call timeouts and a 10 s refresh deadline. Publish completed results and retain previous values for overdue adapters, marking them stale. A timed-out executor context would wait on shutdown, so the refresh handler must not own one. Keep account windows separate from channel balances through merge and history.

| Adapter | Applies to | Method |
|---|---|---|
| `OrcaAdapter` | claude_code, codex, antigravity | `subprocess.run([orca_bin, "account", "list", "--json"], timeout=8, capture_output=True)`; parse envelope `{"ok": true, "result": {...}}`. Map `result.rateLimits.claude` / `.codex`: `session` → window `session_5h` (`usedPercent`, `windowMinutes`, `resetsAt` ms epoch, `resetDescription`), `weekly` → `weekly`, `monthly` → `monthly`; `status` (`ok`/`unavailable`/…) and `error` copied; `planType` into `account_label`. Account presence from `result.claude/codex/antigravity` (`systemDefault.hasAuth`, `authKind`, `email`, `workspaceLabel`; antigravity: `agyInstalled`, `chatAgyVersion`, `chatAgySignedOut`, `currentAccount`; quotas from `rateLimits.antigravityAccounts` when non-empty). Emails are masked (`h***@gmail.com`). |
| `LocalFilesAdapter` | all | `shutil.which` for `claude`/`codex`/`agy`/`dsh` (fallback `deepseek-harness`, overrides in §3.3); `--version` timeout 5 s; config dirs `~/.claude`, `~/.codex`, `~/.gemini/antigravity*`, `~/.dsh` (fallback `~/.deepseek*`). Codex fallback quota: newest `~/.codex/sessions/YYYY/MM/DD/*.jsonl`, scan last 256 KB for `"rate_limits"` events → `primary/secondary.used_percent`; derive relative resets from event time. `auth.json` contributes only `auth_mode`. `active` = matching process in `ps -Ao pid,comm` (timeout 3 s) or recent session activity. |
| `OfficialBalanceAdapter` | channels with `balance_style` | `deepseek`: `GET https://api.deepseek.com/user/balance` → `is_available`, `balance_infos[0].{currency,total_balance,granted_balance,topped_up_balance}`; exhausted if `is_available=false` or total ≤ 0. `openai_billing` (relays): `GET {base}/dashboard/billing/subscription` (`hard_limit_usd`) + `GET {base}/dashboard/billing/usage?start_date=<-99d>&end_date=<+1d>` (`total_usage` cents) → used_pct. `newapi_user`: `GET {base_root}/api/user/self` (Bearer) → `data.quota`, `data.used_quota` (÷ 500000 = USD). `custom_json`: GET `balance_url`, value at `balance_path`. |
| `SeedAdapter` | all | only when `--demo`; `source_mode='seed'`. |

Evaluate numeric thresholds only for present, finite values. For the active auth route, exhaustion means any applicable window ≥ 100%, confirmed insufficient balance, or an upstream quota limit. Use the latest known reset among blocking windows (null if any blocking reset is unknown). Passed reset times invalidate the stale window and trigger refresh. Fit burn rate only within the same account/channel, window kind and reset cycle. Seed/demo samples never drive gates.

Cache: publish complete immutable snapshots under `threading.Lock`. Coalesce refreshes and do not enqueue a second probe while its predecessor is outstanding. Manual refresh waiters respect their own 10 s deadline. History is scoped by account/channel (dedup unchanged readings within 5 min).

`gate(agent_id, channel_id=None) -> GateResult(open: bool, reason, resets_at)`: evaluate the selected channel's own quota or the CLI account windows as applicable. Block on confirmed exhaustion or usage ≥ `auto_pause_threshold`. Refresh stale cache asynchronously. Unknown quota permits dispatch subject to the upstream result. In demo mode use real quota state for gating if available.

Global `paused` flag in `GET /api/agents` and the common live-task gate use the same rule: when `pause_all_on_exhaustion` is enabled, any enabled agent at its active route's gate threshold pauses new live turns globally. A different channel or `skip_agents` can bypass a route-level block only when the global rule is clear. Offline reading templates remain available.

### 6.8 `telemetry.py`

- **Local**: if `shutil.which("nvidia-smi")`: `nvidia-smi --query-gpu=index,uuid,name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw,power.limit --format=csv,noheader,nounits` and `nvidia-smi --query-compute-apps=gpu_uuid,pid,process_name,used_memory --format=csv,noheader,nounits` (timeout 5 s each). Parse with `csv` module; `[N/A]`/`[Not Supported]` → `None`.
- **SSH**: `["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "-o", "StrictHostKeyChecking=accept-new", "-p", str(port), "--", target, "nvidia-smi", ...same args]` timeout 12 s. Validate a full `host` or `user@host` and port 1–65535. The remote command is a fixed NVIDIA query chosen in code since SSH invokes a remote shell. Uses the user's own `~/.ssh` keys.
- **HTTP push**: `scripts/gpu_push_agent.py --server URL --node ID --token T [--interval 10]` runs the same `nvidia-smi` queries and POSTs to `/api/telemetry/nodes/{id}/report`.
- GPU health: `critical` if temp ≥ 85 °C or mem ≥ 98 % ; `warning` if temp ≥ 78 °C or mem ≥ 90 %; else `ok`. Node `online` = last sample < 3 × poll interval.
- Runs/metrics: ingestion validates finite numbers and bounded nonnegative integer steps. Exactly one of `run_id` or `run_key` is required. Persist accepted points and update `summary_json` for their keys in one transaction using the max-step value, including overwrites of that step. An older GPU report may fill history but must not rewind the node's current sample or receipt time.
- **Demo mode**: when no real node has reported within 5 min (or `--demo`), API returns demo nodes/runs from `seeds/telemetry_demo.json` with gently animated values (deterministic sine of time) — `is_demo: true`, `source_mode: "seed"`; demo data is never written to DB tables except `runs.is_demo=1` rows created at boot when the table is empty (deleted automatically once a real run is ingested).

### 6.9 `feeds.py`

**机器之心 (`jiqizhixin`)** — order: `RH_JIQIZHIXIN_RSS_URL` (Wechat-Scholar) → each `RH_RSS_RELAY` URL. Parse with ElementTree supporting RSS 2.0 (`channel/item/{title,link,guid,pubDate,description,author}`) and Atom (`feed/entry/{title,link@href,id,updated,summary,content}`). Dates: `email.utils.parsedate_to_datetime` (RSS) / ISO (Atom). `summary` = `strip_html(description)[:600]`; `image_url` = first `<img src>` in description. Wrap parse in try for `ParseError`; on failure attempt a lenient fix (strip invalid XML control chars `[\x00-\x08\x0B\x0C\x0E-\x1F]`) once.

**在花科技圈 (`zaihua`)** — `GET {RH_TG_BASE}{channel}` (public web preview; no login). `HTMLCollector` targets: `div.tgme_widget_message[data-post]` (→ guid `channel/12345`, url `https://t.me/<data-post>`), inner `div.tgme_widget_message_text` (→ text; title = first line ≤ 80 chars, summary = rest ≤ 600), `time[datetime]` (→ published_at), `a.tgme_widget_message_photo_wrap` style `background-image:url('…')` (→ image_url). Optional pagination `?before=<min id>` for one extra page on first sync.

**CCFDDL deadlines** — fetch `{RH_CCFDDL_BASE}/{sub}/{file}.yml` independently per conference using the verified `seeds/venues.json` → `ccfddl` map:
`cvpr: AI/cvpr`, `iccv: AI/iccv`, `neurips: AI/nips`, `icml: AI/icml`, `iclr: AI/iclr`, `aaai: AI/aaai`, `ijcai: AI/ijcai`, `acl: AI/acl`, `siggraph: CG/sig`, `acmmm: CG/mm`. Replace only the successfully parsed conference snapshot, so removed rounds disappear and a failed fetch leaves that conference's cache intact.
- **Mini-YAML parser** `parse_ccfddl_yaml(text) -> list[dict]`: supports exactly what CCFDDL uses — block mappings, block sequences (`- `), nested indentation, plain/single/double-quoted scalars, inline `[a, b]` lists, `#` comments, ints. Unsupported syntax raises `YamlSubsetError` (→ source failure → cached/seed). Fully unit-tested against fixtures.
- Schema used: top list item `{title, description, sub, rank: {ccf}, dblp, confs: [{year, id, link, timeline: [{abstract_deadline?, deadline, comment?}], timezone, date, place}]}`. Filter `rank.ccf == 'A'` (SIGGRAPH and ACM MM included as listed), years ≥ current_year − 1.
- Timezone conversion: `AoE` = UTC−12, `UTC`/`GMT` = +0, `UTC±H[:MM]` sign applies to hours and minutes. Use fixed offsets only for unambiguous supported labels, including explicit China Standard Time. Unknown/ambiguous zones and TBD retain original text and timezone, with null UTC and no countdown. The UI renders local and original values with `link` as "官网核对".

### 6.10 `zotero.py` + `scripts/zotero_webdav_sync.py`

- `dedup_key(paper) = "arxiv:" + id`. RIS built by `build_ris(paper)`: `TY  - CONF`, `TI`, `AU` × n, `PY`, `DA`, `T2` = `"{venue} {year}"`, `AB`, `UR`, `L1`, optional `DO`, `KW`, `N1` with the dedup key, `ER  - `. Normalize line breaks inside field values before adding CRLF record delimiters.
- Serialize save and retry work per `(mode, destination_id, dedup_key)`. Insert/claim the queue record before I/O, release the DB transaction for I/O, and count each claimed attempt. Transient failures remain `queued` with a due time, permanent/exhausted failures become `failed`. On a restart reconcile ambiguous writes before resending. A destination change starts a separate save; queued work uses only matching destination configuration.
- **API mode** (Zotero Web API v3, base `https://api.zotero.org`, headers `Zotero-API-Key`, `Zotero-API-Version: 3`):
  1. Dedup: search items with `q=<arxiv id>&qmode=everything`, then check exact normalized arXiv identity or the ResearchHub key in each item's `data`. Store the matching item key as `duplicate`.
  2. Create: `POST /{users|groups}/{id}/items` using the persisted random `Zotero-Write-Token`, with a single `conferencePaper` item, authors, metadata, tags and optional collection. Read the item-level result even when HTTP is 200. Treat `failed["0"]` as failure, and accept `successful["0"].key` as the saved key.
  3. Handle HTTP 412 by reconciling the remote item, since the write-token window is 12 h. Retry ambiguous transport failures only after the same reconciliation. 429/5xx → queued with backoff (`Backoff`/`Retry-After`). 403 → non-retryable 502. Apply item-level error codes to the same classification. See [Zotero Web API write requests](https://www.zotero.org/support/dev/web_api/v3/write_requests).
- **WebDAV mode** (Basic auth over HTTPS only, except loopback/private LAN):
  1. Ensure inbox collection exists (`PROPFIND Depth:0`, `MKCOL` on 404).
  2. PUT the `arxiv-{id}.json` metadata sidecar first, then PUT `arxiv-{id}.ris` as the readiness marker. Use `If-None-Match: *` on both. A 412 requires verifying the existing object's identity and finishing any missing half before reporting a duplicate. A sidecar alone is ignored by the watcher.
  3. `pending_remote` in status = count of `.ris` via `PROPFIND Depth:1`.
- **Mac sync script** (`scripts/zotero_webdav_sync.py`, stdlib, standalone):
  - Flags: `--webdav-url`, `--user`, `--password-env RH_WEBDAV_PASSWORD` (never as plain flag), `--inbox ResearchHubInbox`, `--watch`, `--interval 60`, `--once`, `--dry-run`, `--zotero-port 23119`, `--state ~/.research_hub/zotero_sync_state.json`.
  - Loop: `GET http://127.0.0.1:23119/connector/ping`. When available, `PROPFIND Depth:1` and import complete pairs. Hold a single-watcher lock and check the local ledger, then the local API when enabled (exact arXiv identity, or normalized title and matching metadata). POST the RIS body to `/connector/import?session=<unique-id>` and validate the 201 item response. Atomically persist the ledger before moving the RIS and then the sidecar to `processed/`. Persist an in-flight entry before import. If interrupted after sending, use the local API to reconcile before retrying or leave the pair pending with an explicit ambiguous status when verification is unavailable. See the [Zotero connector implementation](https://github.com/zotero/zotero/blob/main/chrome/content/zotero/xpcom/server/server_connector.js).
  - Exit codes: 0 ok, 2 config error, 3 WebDAV auth error.

### 6.11 `widget.py` + `clients/ios/research_hub_widget.js`

- `build_payload(size)` reads only caches/DB (no outbound calls; < 30 ms), sorts deadlines by urgency, papers from latest radar day, agents from HUD cache.
- ETag = `sha1(body)[:16]`; payload regenerated at most every 30 s (memoized).
- Scriptable script: `const BASE = "__RESEARCH_HUB_URL__"`; detects `config.widgetFamily` (`large`, `medium`, `small`, `accessoryRectangular`); fetches `/api/widget?size=…` with 6 s timeout; caches last good JSON in `FileManager.local()` (`research_hub_widget_cache.json`) and renders it with a "离线" badge when fetch fails; colors via `Color.dynamic(light, dark)` so it follows iOS appearance; per-region `url` taps (`widget.url` / `stack.url`) deep link to `BASE + "/#/…"`; `refreshAfterDate` = now + 15 min. Large Bento layout: agent quota bars (4) / runs+GPU / CCF deadlines / papers / news+ideas.
- Settings page "Widget Studio" (frontend) renders all four sizes from live `/api/widget` data in light and dark, and copies the script with its base URL injected. Any opt-in token embedding happens in the authenticated client using its existing token and JavaScript string serialization. Scriptable sends it in the bearer header.

---

## 7. Frontend Contract (`web/`) — what Antigravity builds against

### 7.1 Files & responsibilities

| File | Responsibility |
|---|---|
| `index.html` | shell + landmarks + PWA meta (DESIGN §3.2). No inline scripts (CSP). Zero-flash theme: `index.html` loads `js/app.js` as `type="module"` and `tokens.css` defaults to `prefers-color-scheme`, while an explicit `light`/`dark` lock is applied by a classic (non-module, render-blocking) `<script src="js/store.js">` whose first statement sets `document.documentElement.dataset.theme` from `localStorage['rh.theme']` and updates `<meta name="theme-color">`. `store.js` therefore is a classic script exposing `window.RHStore` and is also imported by modules via that global. |
| `manifest.webmanifest` | `name: "Research Hub"`, `display: "standalone"`, `start_url: "/#/overview"`, `scope: "/"`, achromatic `theme_color`/`background_color`, icons |
| `sw.js` | cache-first for shell assets (versioned cache `rh-shell-v1`). API offline caching is limited to successful responses from the overview/paper/idea/deadline/news/widget allowlist. Partition by deployment and authenticated client context, exclude bearer values from keys and clear private entries on sign-out or credential change. Never cache assistant, collab, SSE, errors or mutations. |
| `styles/tokens.css` | DESIGN §2 tokens (fonts, ink alphas, semantic colors, radii, spacing, motion curves), light/dark via `[data-theme]` + `prefers-color-scheme` |
| `styles/glass.css` | 3 material tiers, specular rim, `html.macos-native` transparency, reduced-transparency/contrast media queries |
| `styles/layout.css` | desktop grid (rail · main · resizable assistant column), mobile tab bar, safe areas, reader 2-column + sticky TOC |
| `styles/components.css` | segmented control, pills, quota meters, cards, tables, toasts, sheets, spotlight, badges (`live/cached/seed`) |
| `js/api.js` | `api.get/post/patch/put/del(path, body)` → parsed JSON or throws `ApiError{status, code, message, details}`; token injection; `sse(url, handlers)` with polling fallback; offline detection |
| `js/store.js` | tiny observable store (`get`, `set`, `subscribe`), persisted keys: `rh.theme`, `rh.assistantWidth`, `rh.deviceId`, `rh.ideaOutbox`, `rh.lastSync` |
| `js/motion.js` | spring/easing constants, `animate()` helpers honouring reduced motion, sheet drag physics (velocity projection `d=0.998`), press feedback |
| `js/spotlight.js` | `⌘K`/`Ctrl+K` palette: instant open, `↑/↓/Enter/Esc/Tab`, debounced (80 ms) `GET /api/search`, local actions |
| `js/assistant.js` | split pane + drag handle (Pointer Events, clamp 320–min(760, 58vw), dblclick → 420), `[对话|协作|模型|额度]` panels, chat streaming, collab board, channel forms, quota view |
| `js/views.js` | router (`#/overview`, `#/papers`, `#/papers/:id`, `#/ideas`, `#/ideas/:id`, `#/telemetry`, `#/deadlines`, `#/news`, `#/settings`, `#/settings/widget`), Overview Bento, Papers list, Ideas, Telemetry (SVG sparklines), Deadlines, News, Settings/Widget Studio |
| `js/reader.js` | 14-section reader, sticky TOC + `IntersectionObserver` scroll spy + progress rail, Markdown → DOM (small safe renderer: headings, lists, tables, code, links with `rel=noopener`, blockquote; **no raw HTML passthrough**), KaTeX render (`vendor/katex`, fallback `vendor/katex/fallback.js` renders TeX in `<code class="tex">`) |
| `js/app.js` | boot: theme apply, register SW, detect `?native=macos` → `html.macos-native`, mount views, global shortcuts, toasts, polling cadence (agents 30 s, overview 60 s, telemetry 10 s when visible; pause on `document.hidden`) |

### 7.2 UI ↔ API binding rules

- Every list view shows the `source_mode` badge and `updated_at` relative time; `stale: true` → dimmed badge.
- All numbers in quota/GPU/countdowns use `tabular-nums` (DESIGN §2.1).
- "Ask Assistant" from reader: `POST /api/assistant/sessions {paper_id}` then open pane; context pill removable (`PATCH session {paper_id: null}`).
- Zotero button calls `POST /api/zotero/save {paper_id, mode: "auto"}`; shows `sent`/`duplicate`/`queued` toast.
- Theme: `PUT /api/settings {"appearance": {"theme": …}}` + localStorage; on boot localStorage wins, then reconciles with server.
- Quota exhausted (`409 agent_quota_exhausted`) → inline card with `resets_at` countdown when known. Offer channel switching or Skip agent only for a route-level block (§6.7).

---

## 8. Security & Privacy Rules (mandatory; each has a test in `tests/test_security.py`)

1. **Secret handling.** Redact configured secrets in responses, logs, errors and stored diagnostics. The only raw secret response is the generated node push token on creation or rotation, with `Cache-Control: no-store`. Log the normalized path without query strings, and omit request auth headers and raw upstream bodies from diagnostics. Test secret handling on GETs, including error paths and widget script generation.
2. **Masked view only**: `has_api_key` + `api_key_masked` (first 4 + `…` + last 4).
3. **Static file safety**: `safe_join(web_root, url_path)` → `urllib.parse.unquote` once, reject `\x00`, reject segments `..`, resolve with `os.path.realpath` and require `commonpath([root, resolved]) == root`; deny dotfiles; only allow-listed extensions (`.html .js .css .json .webmanifest .svg .png .ico .woff2 .woff .ttf .txt`). Symlinks resolving outside root → 404.
4. **Subprocess hygiene**: use argv lists and fixed executables configured locally, with a deadline and process-group cleanup. Keep model prompts out of executable/option fields. Validate SSH destinations and keep remote commands fixed (§6.8). Treat fetched paper/feed text and agent outputs as untrusted prompt data. Run local drivers in the restricted workspace/profile from §6.6.1.
5. **Input validation**: validate bounded types, lengths, nesting (JSON depth ≤ 20), and finite numbers. Reject duplicate or invalid `Content-Length` and unsupported `Transfer-Encoding` before reading. Cap request body reads, enforce a read timeout, and close the connection on malformed framing or unread bodies.
6. **Auth & network exposure**: default bind loopback. Refuse non-loopback startup without `RH_ACCESS_TOKEN`. Compare tokens as bytes with `hmac.compare_digest`. Validate `Host` against configured authorities (bind/local names and `RH_PUBLIC_URL`), and reject untrusted browser origins on state-changing requests even on loopback. Use the socket peer for loopback checks. Apply telemetry auth per §5.9.
7. **HTTP headers on every response**: `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY` (WKWebView loads the page top-level, so this does not affect the macOS app), `Cross-Origin-Opener-Policy: same-origin`, `Permissions-Policy: camera=(), microphone=(), geolocation=()`, and for HTML: `Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; font-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'`.
8. **CORS**: echo exact configured origins with `Vary: Origin`. Preflight permits only the route's methods and required headers (including `Authorization`). Reject disallowed preflights.
9. **Outbound fetch safety**: accept HTTP(S) URLs without embedded credentials. Validate each public redirect and block hops to non-public addresses. Explicitly configured local/LAN providers can use their configured origin. Disable redirects on credentialed requests and pin official API credentials to the official origin. A custom balance URL on another origin receives no channel key. Apply the same checks to streaming and WebDAV `href`/`Destination` handling.
10. **Rendering safety (frontend)**: render server/LLM text through DOM text nodes or the safe Markdown renderer. Allow only HTTP(S) external links and images, and use `target=_blank rel="noopener noreferrer"` on external links. Keep KaTeX trust disabled.
11. **Privacy**: account emails masked in HUD. Expose only needed auth metadata. Keep DBs/sidecars under the private data directory and send no usage analytics. Use private/no-store for sensitive state or credentials, with explicit offline caching for the allowlisted data in §7.1.
12. **SQL**: parameterize values and allowlist dynamic `ORDER BY`. Escape the escape character before `%` and `_` in `LIKE`. SQLite's default `LIKE` case folding covers ASCII, so use Python `casefold()` for Unicode case-insensitive search.

---

## 9. Implementation Plan & Parallelization

Contract-first: §4 and §5 are frozen at the start of Phase 1; changes need a PLAN.md PR reviewed by Codex + Antigravity.

| Phase | Codex (backend) | Antigravity (frontend) | DeepSeek Harness (aux + review) | Exit criteria |
|---|---|---|---|---|
| P0 Contract review (½ day) | review §4–§6, flag infeasible items | review §5/§7 against DESIGN.md | review §8, prepare fixtures list | PLAN.md amended & approved |
| P1 Skeleton | `app.py` router/static/headers/auth, `config.py`, `storage.py` migrations, `net.py`, `/api/health`, `/api/settings`, stub handlers returning **seed** data for every §5 endpoint | shell, tokens/glass/layout, router, api.js against stubs, Overview Bento with seed data | `tests/helpers.py`, `test_storage`, `test_static`, `test_security` skeleton; capture real fixtures (radar, RSS, t.me, CCFDDL yml, nvidia-smi sample, orca json — sanitized) | all endpoints respond with schema-valid seed data; tests green |
| P2 Data sources | `feeds.py`, `papers.py` radar/classifier/arXiv, `telemetry.py`, `agents_hud.py` | Papers list, Deadlines, News, Telemetry, HUD strip & popovers | `test_parsers`, `test_papers` classifier matrix, `test_telemetry`, `test_agents_hud`; `scripts/gpu_push_agent.py` | live/cached/seed transitions verified offline & online |
| P3 Intelligence | `assistant.py` channels/chat/SSE/collab, reading generator + offline template, `ideas.py` | Reader (TOC, KaTeX), Assistant split pane (4 panels), Ideas editor + versions drawer, Spotlight | `test_assistant` (fake channel driver), `test_ideas` versioning/immutability; review prompts | reading → §13 → idea auto-sync works with browser closed |
| P4 Archiving & clients | `zotero.py`, `widget.py` | Widget Studio, Settings, mobile tab bar/sheet, SW offline | `zotero_webdav_sync.py`, `clients/macos`, `clients/ios` logic, `test_zotero`, `test_widget` | widget ≤ 2.5 KB; Zotero both modes against stub servers |
| P5 Polish & verify | perf, retention, logging | README (中/EN), screenshots, final run-test on browser + iPhone PWA + macOS app | full review pass, §10 checklist sign-off | all §10 items checked |

Quota rule applies across phases: if any of the four agents is exhausted, everyone pauses (D8).

---

## 10. Verification & Acceptance Checklist (1:1 with `proposal.md`)

Legend: **T** = automated unittest, **M** = manual/run-test by Antigravity, **R** = review by DeepSeek/Claude.

### Intro / platform
| # | Proposal requirement | Acceptance check | How |
|---|---|---|---|
| A1 | 本地优先个人科研工作台 | `python3 -m server.app` on a clean machine with no network starts, `/api/health` ok, every page renders with `seed` data | T (`RH_OFFLINE=1` boot test) + M |
| A2 | 纯 Python 3.10+ (also 3.9) | `python3.9 -m compileall server scripts tests` succeeds; grep finds no `match ` statements / no third-party imports (`tests/test_static.py::test_stdlib_only` parses imports via `ast` against `sys.stdlib_module_names` allow-list) | T |
| A3 | 零前端构建依赖 | no `package.json`, no bundler config; `web/` served as-is; all JS is ES modules loaded directly | T (file-absence test) + R |
| A4 | 无需额外数据库服务 | only `sqlite3`; two DB files created under `--data-dir` | T |
| A5 | 收敛 HUD / GPU / 截稿 / 精读 / 快讯 / Idea Bank / 分屏助手 / 跨端 | `/api/overview` returns all sections; Overview Bento shows each | T + M |

### 一、论文雷达 & 精读
| # | Requirement | Acceptance check | How |
|---|---|---|---|
| P1 | 从 Embodied AI Radar 抓取 arXiv 编号与标题 | parser on `fixtures/radar.html` returns ≥ N `(arxiv_id, title)` pairs; live refresh job succeeds when online | T + M |
| P2 | 对照 CCF 第七版 & 近三届顶会 | classifier matrix tests: venue outside list rejected; edition older than latest 3 rejected (incl. ICCV biennial); `ccf_rank='A'` from `venues.json` (`ccf_edition: 7`) | T |
| P3 | 仅 AAAI/ACL/CVPR/ICCV/ICLR/ICML/NeurIPS 主会 Oral/Spotlight/Highlight/论文奖 | positive cases for each venue × distinction; negatives: workshop, Findings, poster-only, "under review", award candidate without whitelist | T |
| P4 | ACM MM 最佳与杰出论文 | ACM MM Oral rejected; Best Paper / Outstanding Paper accepted | T |
| P5 | 粘性目录 | TOC `position: sticky`, scroll-spy highlights current section, progress rail | M |
| P6 | 离线 KaTeX | `web/vendor/katex/` present; reader renders `$…$`/`$$…$$` with network disabled; CSP blocks any CDN | T (files exist) + M |
| P7–P20 | §0–§13 each section (全局认知 with Problem/Insight/Evidence/Inspiration/一句话; 1 研究问题与价值; 2 既有解法与缺口; 3 重建思路不倒果为因; 4 核心直觉+例子; 5 真实案例走通; 6 数学推导+近似条件; 7 问题→设计→答案; 8 Takeaways; 9 最脆弱假设+失败征兆; 10 一周最小复现; 11 可证伪反例; 12 后续研究(实时检索, 三类区分); 13 Follow-up 设想+决定性实验+否决条件) | (a) reading always has exactly 14 sections with keys of §6.4 (LLM, offline, seed) — T; (b) `READING_SYSTEM_PROMPT` contains each section's required elements — T (string asserts); (c) offline template §0 contains the 5 sub-headings, §10 contains data/code/baseline/resources/metrics/schedule, §13 contains 决定性实验 + 否决条件 — T; (d) §12 categorizes citations into 真正后续 / 同期相关 / 作者自发 from S2 fixture — T; (e) one real LLM reading reviewed for quality — R |

### 二、Zotero & Idea Bank
| # | Requirement | Acceptance check | How |
|---|---|---|---|
| Z1 | 官方 Web API 模式，服务端直连，无需电脑在线 | stubbed Zotero server: dedup query then POST with `Zotero-API-Version: 3` + write token; duplicate path; 429 → queued + retry job | T |
| Z2 | WebDAV 收件箱（免 API Key）, Mac / iPhone 点击「存入 Zotero」写 RIS | stub WebDAV: MKCOL, PUT `.ris` + `.json` sidecar, `If-None-Match` duplicate; button works from PWA | T + M |
| Z3 | `zotero_webdav_sync.py --watch` 每 60 秒轮询 | `--interval` default 60; `--once` with stub WebDAV + stub connector imports & moves to `processed/` | T |
| Z4 | Zotero Desktop 本地接口查重导入 | ledger + local API + title-hash dedup prevents second import | T |
| Z5 | Mac 离线保留、恢复后补同步 | connector ping fails → files untouched; next cycle succeeds → imported | T |
| I1 | 精读完成后自动提取 §13 → `ideas.sqlite3`（关闭浏览器也行） | run `generate_reading` job with no HTTP client connected → ideas created; idempotent on rerun | T |
| I2 | 不可变原始摘录 + 关联论文标题/会议/链接 | trigger rejects UPDATE of `original_excerpt`; Idea has paper_title/venue/paper_url | T |
| I3 | 桌面与移动端自由编辑、版本留存、跨设备同步 | PATCH increments revision + version row; stale `base_revision` → 409; restore creates new revision; `after_change` pages through concurrent edits and tombstones; mobile editor usable | T + M |

### 三、分屏助手 & 多模型协作
| # | Requirement | Acceptance check | How |
|---|---|---|---|
| S1 | 右侧不遮挡分屏 | main content reflows (no overlay/scrim) at ≥ 960 px | M |
| S2 | 左缘拖拽把手无级调宽, 双击恢复默认 | drag clamps 320–min(760, 58vw); dblclick → 420; persisted | M |
| S3 | 单行分段控件 对话\|协作\|模型\|额度 | 4 segments, sliding thumb | M |
| S4 | 从论文页打开自动带入标题/链接/精读 | session created with paper_id; system prompt contains title, URL, reading excerpt (T on prompt builder) | T + M |
| S5 | 支持 claude code / antigravity / codex / DeepSeek Harness 账号、官方 API、第三方中转 | channel CRUD for all kinds/protocols; drivers tested with fake subprocess + stub HTTP SSE for anthropic/openai/deepseek/gemini; secrets masked | T |
| S6 | 单 agent 与多 agent 协作（参考 Orca） | single chat streams via SSE + polling fallback; collab parallel & staged with fake drivers: stage ordering, handoff content, synthesis, cancel, pause on exhausted agent & resume | T |

### 四、HUD
| # | Requirement | Acceptance check | How |
|---|---|---|---|
| H1 | 自动检测本机 claude code / antigravity / codex / DeepSeek Harness | detection with fake PATH + fixture `orca_accounts.json` + `codex_session.jsonl`; missing binary → `unavailable`, not crash | T |
| H2 | 可用中转也可用账号 | relay balance styles (`openai_billing`, `newapi_user`, `custom_json`) and DeepSeek balance parsed from stubs; account route from Orca | T |
| H3 | 额度实时监控 | refresh every `refresh_seconds`; UI updates without reload; `burn_rate` computed; exhausted → `paused` + gate closes (409) | T + M |

### 五、遥测 & GPU
| # | Requirement | Acceptance check | How |
|---|---|---|---|
| G1 | 训练实验遥测 | `POST /api/telemetry/runs` upsert, `POST /api/telemetry/metrics` batch (idempotent step overwrite, non-finite rejected), downsampled read; sparkline renders | T + M |
| G2 | 多机 NVIDIA GPU 监控 | `nvidia-smi` CSV parser (fixture incl. `[N/A]`); SSH argv built safely; push report authenticated; demo mode when no GPU | T |

### 六、快讯 / 截稿 / Spotlight
| # | Requirement | Acceptance check | How |
|---|---|---|---|
| N1 | 机器之心 Wechat-Scholar RSS + 环境变量自定义中继 | RSS & Atom fixtures parsed; primary failure falls through `RH_RSS_RELAY` list | T |
| N2 | 在花科技圈 Telegram 公开频道，无需登录 | `t.me/s` fixture parsed (id, text, time, url, image) | T |
| N3 | 同步 CCFDDL，筛选 10 个 CCF A 会议 | mini-YAML parser on fixtures; only the 10 conf keys; rank A | T |
| N4 | 会议轮次、摘要/全文截止、原始时区换算、官网链接 | AoE/UTC±/named tz conversions correct; Deadline exposes round_label, abstract & full deadlines, original text + tz, link; UI shows local + original | T + M |
| K1 | `⌘K`/`Ctrl+K` 全局面板, `↑/↓ Enter Esc` | instant open (no entrance animation > 80 ms), keyboard nav works | M |
| K2 | 秒搜论文、截稿、快讯、灵感 | `/api/search` returns grouped results across 4 types; p95 < 50 ms on 5k rows | T |
| K3 | 一键切换深浅外观、触发额度检测、打开小组件配置 | actions `toggle_theme`, `detect_quotas`, `open_widget_setup` present and wired | T + M |

### 七、跨端 & 部署
| # | Requirement | Acceptance check | How |
|---|---|---|---|
| X1 | Liquid Glass, 深/浅/跟随系统三态持久化 | theme persisted (localStorage + settings), no flash on reload, `theme-color` updates | M |
| X2 | 系统字体 (SF Pro/苹方) 正文 + 等宽数据 | tokens.css font stacks per DESIGN §2.1 | R |
| X3 | 桌面浏览器完整工作台 | all routes functional in Safari/Chrome | M |
| X4 | macOS 原生客户端 | `build_and_run.sh` compiles with `swiftc` (no Xcode project), window with NSVisualEffectView + WKWebView, `html.macos-native` transparency, traffic-light safe area | M |
| X5 | iPhone/iPad Standalone PWA (灵动岛安全区, 底部毛玻璃 Tab Bar) | manifest valid, SW installs, safe-area padding, floating tab bar with 5 destinations | M |
| X6 | `/api/widget` 约 1.7 KB 轻量聚合 + 离线缓存 + 跟随深浅色 | payload with fully populated seed data ≤ 2560 bytes (assert) and ≤ 2048 in code; ETag/304; Scriptable cache file & `Color.dynamic` | T + M |
| X7 | Large Bento (额度条 + 实验/GPU + 截稿 + 论文 + 快讯/灵感, 点击直达), Medium, Small, Lock Screen | script renders all 4 families; tap URLs per region | M |
| X8 | 设置页真实数据实时预览 + 一键复制已注入服务器地址脚本 | Widget Studio previews 4 sizes × 2 appearances from live payload; `/api/widget/script` has URL injected (T) | T + M |

### Project constraints
| # | Requirement | Acceptance check | How |
|---|---|---|---|
| C1 | 前端设计参考 agent-hud-open / iOS / macOS, DESIGN.md | DESIGN.md tokens & interactions implemented | R |
| C2 | Agent 分工 & 固定模型; 额度用完暂停 | §2.3 ownership respected (git authorship/PR review); HUD gate demonstrates pause | R |
| C3 | 文件命名与功能相关、相关文件归入同一文件夹 | tree matches §1 exactly (`tests/test_static.py::test_layout`) | T |
| C4 | README 中英双语、精美 | README has 中文 + English sections, banner, screenshots from `docs/assets/` | R |
| C5 | GitHub `orbit-nomad/research-hub`, 使用 git | pushed to repo; conventional commits | M |

### Global test gates
- `python3 -m unittest discover -s tests` passes with `RH_OFFLINE=1` and no network.
- No test takes > 5 s; full suite < 60 s.
- `test_security.py`: secret-leak sweep, path traversal (`/../server/config.py`, `%2e%2e/`, `..%2f`, absolute paths, NUL), oversized body, invalid JSON, CORS denial, auth required when token set, subprocess timeout kill.

---

## 11. Open Items (to be resolved by the implementer, not blockers)

1. Exact Wechat-Scholar feed URL for 机器之心 → Codex verifies live and sets `DEFAULT_JIQIZHIXIN_RSS`; README documents `RH_JIQIZHIXIN_RSS_URL` / `RH_RSS_RELAY`.
2. Capture fixtures for the verified Radar cards and CCFDDL paths in P1. Confirm the alternate DeepSeek executable's argv only on installations using that fallback.
3. Orca CLI JSON shape (`orca account list --json`) is verified on 2026-12-03 for claude/codex/antigravity keys. `OrcaAdapter` treats missing quota data as unknown.

## 12. Plan Review Sign-Off (Codex + Antigravity)

- **Codex backend review complete.** Resolved SQLite migration and history semantics, Idea Bank sync cursors, job/stream recovery, quota dispatch, per-feed validators and Zotero retries. The plan now uses the verified `dsh` invocation, Radar cards and CCFDDL paths.
- **Antigravity frontend review complete.** Confirmed:
  1. `web/js/api.js` uses `fetch()` + `ReadableStream` SSE parsing (instead of `EventSource`) so `Authorization: Bearer <token>` works uniformly across JSON, SSE streams, and Scriptable widgets without putting tokens in URLs.
  2. Idea Bank cross-device sync tracks `server_time` cursor (`updated_since`) with optimistic `base_revision` locking and side-by-side 409 conflict resolution.
  3. SSE stream reconnects handle `after_seq` and reset snapshots cleanly, with 700 ms polling fallback.
  4. Standalone PWA (`manifest.webmanifest`, `sw.js`, `viewport-fit=cover`, floating Liquid Glass Tab Bar) works seamlessly over localhost and LAN/HTTPS reverse proxy.
  5. Contract §4–§7 is now **frozen and approved** for parallel implementation across Codex (`server/`), DeepSeek Harness (`scripts/`, `clients/`, `tests/`), and Antigravity (`web/`, `README.md`, E2E testing).
