# Research Hub — Apple macOS 26 / iOS 26 Liquid Glass & CodexBar Multi-AI Design System (`DESIGN.md`)

> Synthesized from Apple macOS 26 / iOS 26 official **Liquid Glass** (`glassEffect(_:in:)`, `GlassEffectContainer`, `glassEffectID(_:in:)`, `.buttonStyle(.glass)`), Apple HIG & WWDC *Designing Fluid Interfaces*, [steipete/CodexBar](https://github.com/steipete/CodexBar) frosted glass material & multi-AI quota telemetry (`UsageProgressBar` with pace ticks + Gemini Pro/Flash/Lite tiers), and `mobile-native` iOS Standalone PWA best practices.

---

## 0. Native Apple macOS 26 & iOS 26 Architecture (`clients/apple/`)

Research Hub ships a shared Swift 6 / SwiftUI native codebase targeting **macOS 26.0** and **iOS 26.0**:

- **Official `AppleLiquidGlass` Primitives (`AppleLiquidGlass.swift`)**:
  - `.liquidGlassCard(cornerRadius:tint:interactive:)` → official `.glassEffect(.regular.tint(...).interactive(), in: .rect(cornerRadius:))`
  - `.liquidGlassCapsule(tint:interactive:)` → official `.glassEffect(.regular.interactive(), in: .capsule)`
  - `LiquidGlassGroup` → official `GlassEffectContainer(spacing:)` paired with `.glassEffectID(_:in:)` for optical merging and fluid morphing
  - `.liquidGlassButton(prominent:)` → `.buttonStyle(.glass)` / `.buttonStyle(.glassProminent)`
  - Fluid spring curves: critically-damped default (`response: 0.36, dampingFraction: 1.0`), momentum morph (`response: 0.34, dampingFraction: 0.84`).
- **Platform-Native Apple HIG Navigation (`NavigationShellView.swift`)**:
  - **macOS 26**: `NavigationSplitView` floating Liquid Glass sidebar (`.listStyle(.sidebar)`), unified `.toolbar` with `GlassEffectContainer` multi-AI quota pills, non-occluding `.inspector(isPresented:)` Split AI Assistant, CodexBar-style **`MenuBarExtra`** multi-AI popover, `⌘K` Spotlight command sheet, and native `Settings` scene.
  - **iOS 26**: Native `TabView` with `.tabBarMinimizeBehavior(.onScrollDown)` floating Liquid Glass pill tab bar, `NavigationStack`, `.sheet` with `.presentationDetents([.medium, .large])`, and `.refreshable`.
- **CodexBar Multi-AI Quota Visualization (`CodexBarUsageBar.swift`, `QuotaCenterView.swift`)**:
  - Single-`Canvas` Core Graphics progress bar avoiding macOS 26 Metal/RenderBox shader glitches, rendering pill track, semantic fill, **expected elapsed pace marker pin**, and **warning threshold ticks**.
  - Supports **Used %** vs **Remaining %** display mode across all 9 providers: **Claude Code**, **Codex**, **Gemini** (`Pro 24h` / `Flash 24h` / `Flash Lite 24h` + per-model breakdown chips), **Antigravity**, **DeepSeek**, **GitHub Copilot**, **Cursor**, **OpenRouter**, and **Kimi**.

---

## 1. Aesthetic Philosophy: Luminous Sky-Blue Liquid Glass

Research Hub is a daily-driver personal research cockpit for Embodied AI, World Models, Video Generation, and Deep Learning researchers. It is opened dozens of times per day across macOS Desktop, Browser, and iPhone Standalone PWA.

1. **Airy High-Transparency Glass + Selective Soft Sky-Blue Tints**
   - Structural panes, floating toolbars, cards, and popovers use **high-translucency frosted glass** (`backdrop-filter: blur(28px–42px) saturate(190%–210%)`) over a soft glacial-sky ambient light field so depth and refraction are genuinely visible in both Dark and Light modes.
   - Select hero & focal surfaces (`.glass-tint-blue`, `.glass-tint-ice` — e.g. AI Agent Quota panel, Paper Radar filter & ready papers, Zotero Archiving card, immutable §13 excerpt box) carry a **delicate sky-blue frosted glass wash** to create visual hierarchy without heavy borders.
   - **Multi-Color Jewel-Toned Mini Icons (`.ico-badge`)** provide instant module scannability across navigation, card titles, Agent emblems, switches, and quick prompts (`sky`, `indigo`, `amber`, `emerald`, `rose`, `violet`, `cyan`, `slate`).
   - **Live semantic telemetry** remains unmistakable:
     - Healthy / Active / Ok (`< 70%` quota, GPU idle/running healthy): `#30d158` (dark) / `#248a3d` (light)
     - Warning (`70%–89%` quota, approaching deadline `< 7d`, high GPU temp): `#ffd60a` / `#ff9f0a` (dark) / `#b25000` (light)
     - Critical (`>= 90%` quota, deadline `< 48h`, OOM/error): `#ff453a` (dark) / `#d70015` (light)
2. **See-Through Ink Tints (`agent-hud-open` Vibrancy Rule)**
   - Never use flat opaque hex greys (`#888`) over blurred translucent glass — they turn muddy when content scrolls behind them.
   - All secondary/tertiary labels, hairlines, meter tracks, and subtle fills are **alpha tints of the primary ink** (`rgba(255,255,255, α)` in Dark mode, `rgba(0,0,0, α)` in Light mode), ensuring consistent vibrancy and WCAG AA/AAA contrast on every translucent ground.
3. **Three-State Persistent Appearance**
   - `system` (follow `prefers-color-scheme`) | `light` | `dark`, persisted in `localStorage` + synced via `/api/settings`, applied synchronously in `<head>` before first paint to guarantee zero flash of wrong theme, and dynamically updating `<meta name="theme-color">`.

---

## 2. Design Token Architecture

### 2.1 Typography (Optical Hierarchy & Tabular Numbers)

```css
:root {
  --font-sans: -apple-system, BlinkMacSystemFont, "SF Pro Text", "SF Pro Display",
               "PingFang SC", "Hiragino Sans GB", "Noto Sans CJK SC", system-ui, sans-serif;
  --font-display: -apple-system, BlinkMacSystemFont, "SF Pro Display",
                  "PingFang SC", system-ui, sans-serif;
  --font-mono: "SF Mono", ui-monospace, Menlo, Monaco, "Cascadia Code", monospace;
}
```

- **Optical tracking** (WWDC *The Details of UI Typography*):
  - Display / Hero headings (`22px–28px`): `letter-spacing: -0.025em; line-height: 1.15; font-weight: 600;`
  - Section headers (`15px–17px`): `letter-spacing: -0.015em; line-height: 1.25; font-weight: 600;`
  - Body / Paper reader prose (`15px`): `letter-spacing: 0; line-height: 1.72; max-width: 72ch;`
  - Dense HUD / Telemetry labels (`11px–12px`): `letter-spacing: 0.01em; line-height: 1.35; font-weight: 500;`
- **Tabular numerals (`font-variant-numeric: tabular-nums`)** mandatory on ALL quota percentages, countdown timers, GPU utilization, VRAM usage, loss/step telemetry, and paper timestamps so live refreshes never jitter horizontally.

### 2.2 Liquid Glass Material Tiers (3 Layers Max)

Never stack two light translucent surfaces on top of each other. Use distinct material weights:

| Tier | Role | Dark Mode | Light Mode | Backdrop Filter |
| --- | --- | --- | --- | --- |
| **Canvas** | App wallpaper / desktop ground | `#0c0c0d` subtle monochrome ambient mesh | `#eef0f3` subtle luminous neutral mist | — |
| **Glass Heavy** | Sidebar, Top HUD Bar, Floating iOS Tab Bar, Split Assistant Shell | `rgba(22, 22, 24, 0.72)` | `rgba(248, 248, 250, 0.74)` | `blur(28px) saturate(180%)` |
| **Glass Card** | Bento cards, Paper items, Idea cards, GPU nodes | `rgba(255, 255, 255, 0.055)` | `rgba(255, 255, 255, 0.68)` | `blur(20px) saturate(160%)` |
| **Glass Elevated** | Spotlight (`⌘K`), Popovers, Menus, Modals, Sticky TOC pill | `rgba(32, 32, 36, 0.84)` | `rgba(255, 255, 255, 0.86)` | `blur(36px) saturate(190%)` |

- **Specular Glass Rim**: Every glass surface carries a razor-sharp 1px border plus an inset top specular reflection:
  - Dark: `border: 1px solid rgba(255,255,255,0.11); box-shadow: inset 0 1px 0 rgba(255,255,255,0.14), 0 12px 36px rgba(0,0,0,0.42);`
  - Light: `border: 1px solid rgba(0,0,0,0.08); box-shadow: inset 0 1px 0 rgba(255,255,255,0.9), 0 10px 30px rgba(0,0,0,0.07);`
- **macOS Native Vibrancy Mode** (`html.macos-native`): Canvas becomes `transparent` so `NSVisualEffectView` (`.underWindowBackground`, `.hudWindow` / `.sidebar`) shines natively from behind the macOS window.

### 2.3 Concentric Radii, Switches & Spacing Scale

- **Apple Concentric Squircle Radii (`R_outer = R_inner + inset`)**:
  - Floating macOS Glass Panes (Left Rail, Split Assistant): `--r-pane: 20px` with `10px` floating window gutter (`--pane-gap: 10px`).
  - Outer Bento Cards / Dialogs: `--r-lg: 22px` (`18px–20px` inner padding).
  - Inner Rows / Nested Sub-cards: `--r-md: 13px` (subtle tonal fill + `0.06` soft hairline, avoiding heavy double-bordered nesting).
  - Buttons / Inputs / Segmented Thumbs: `--r-sm: 10px`.
  - Pills / HUD Capsules / Toggle Switches / Floating iOS Tab Bar: `--r-pill: 9999px`.
- **iOS / macOS Liquid Glass Toggle Switches (`.ios-switch`)**: `46×26px` pill track with inset depth shadow, `20px` circular white specular thumb, spring-elastic horizontal stretch (`24px`) on `:active` press, semantic ok green track when checked, keyboard-accessible `role="switch"`.
- **Authored SVG Iconography**: Zero Unicode glyphs for controls — every navigation, theme (System/Light/Dark), close, and action icon uses uniform `1.7–1.8px` stroke SVGs.
- Spacing grid: 4px base (`4, 8, 12, 16, 20, 24, 32`).

---

## 3. Window Architecture & Adaptive Layout

### 3.1 Desktop Workbench Shell (`>= 960px`)

```text
+---------------------------------------------------------------------------------+
| [macOS Traffic-Light Safe Area]  Brand  |  Live Agent HUD Strip (4 Agents)  | ⌘K | ◐ | Assistant |
+--------------+----------------------------------------------------+-------------+
|              |                                                    | ▌ Split-Screen
|  Left Rail   |  Main Workspace Viewport                           | ▌ AI Research
|  (220px)     |  - Overview (Bento Cockpit)                        | ▌ Assistant
|  Collapsible |  - Paper Radar & 14-Section Deep Reader            | ▌ (Resizable
|              |  - Idea Bank (Linked to §13 Follow-ups)            | ▌  340px–720px,
|  • Overview  |  - Training Telemetry & Multi-Node GPU             | ▌  non-occluding,
|  • Papers    |  - CCF A Deadlines                                 | ▌  dblclick reset)
|  • Ideas     |  - Tech News (机器之心 / 在花科技圈)                  | ▌
|  • Telemetry |  - Widgets & Settings (Zotero / Scriptable / Sync) | ▌ [对话|协作|模型|额度]
|  • Deadlines |                                                    | ▌
|  • News      |                                                    | ▌
|  • Settings  |                                                    | ▌
+--------------+----------------------------------------------------+-------------+
```

1. **Non-Occluding Split-Screen AI Assistant (Proposal §3.1)**
   - Implemented via CSS Grid/Flex sibling column — opening the assistant **smoothly reflows** the main workspace rather than covering content with a backdrop scrim.
   - **Permanent Left-Edge Drag Handle**: 8px hit-target zone with subtle center pill indicator (`2px × 36px`, brightens on hover/drag).
   - **1:1 Pointer Tracking**: Uses Pointer Events (`setPointerCapture`) with grab-offset preservation, clamped between `320px` and `min(760px, 58vw)`, persisted in `localStorage`.
   - **Double-Click Reset**: Double-clicking the drag handle springs smoothly back to the default `420px` width.
   - **Single-Row Segmented Control**: `[ 对话 | 协作 | 模型 | 额度 ]` with sliding monochrome glass pill thumb (inspired by macOS native `NSSegmentedControl`).
   - **Paper Context Auto-Injection**: Clicking "Ask Assistant" from any Paper Deep Reader view opens the split pane and attaches a removable context pill carrying paper title, arXiv URL, venue badge, and all 14 deep-reading sections.

2. **Top Live Agent HUD Strip (Inspired by `agent-hud-open`)**
   - Displays compact interactive pills for **Claude Code**, **Codex**, **Antigravity**, and **DeepSeek Harness**.
   - Each pill shows: Agent monogram/mark, mini radial or linear quota meter colored strictly by semantic threshold (`<70%` ok, `70–89%` warning, `>=90%` critical, unavailable = muted dashed), live status dot (active/idle/rate-limited), and auth route badge (`Account` / `API` / `Relay`).
   - **Hover / Click Popover** (origin-anchored to the pill via `transform-origin`): expands detailed 5-hour session window, weekly window, reset countdown, account/relay endpoint, burn rate, and one-click refresh.

3. **Paper Deep Reader (14-Section Structured Layout + Sticky TOC + Offline KaTeX)**
   - Two-column reader inside the main viewport:
     - **Reading Column** (`max-width: 740px`, generous breathing room): Paper metadata hero (Venue Oral/Spotlight/Highlight/Award badge, arXiv link, authors, year, one-click **Save to Zotero**, **Open in AI Assistant**, **Re-generate Deep Read**, **Jump to §13 Idea**).
     - **Sticky Table of Contents** (`position: sticky; top: 76px; width: 230px`): Lists sections **0. 全局认知** through **13. Follow-up 研究设想** with live `IntersectionObserver` scroll-spy highlighting and reading progress rail.
   - **Offline KaTeX Rendering**: Bundled local `katex.min.js` + `katex.min.css` + fonts in `web/vendor/katex/` (with pure-JS graceful fallback if fonts are missing), rendering both inline `$...$` and display `$$...$$` formulas with zero external CDN requests.

### 3.2 iPhone / iPad Standalone PWA (`< 960px`)

- **Viewport & Meta**:
  ```html
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover, interactive-widget=resizes-content" />
  <meta name="apple-mobile-web-app-capable" content="yes" />
  <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent" />
  ```
- **Dynamic Island & Notch Safe Areas**: Header pads `env(safe-area-inset-top)`; content scroll container pads `calc(88px + env(safe-area-inset-bottom))`.
- **Floating iOS Liquid Glass Tab Bar**: Detaches from screen edge (`bottom: max(12px, env(safe-area-inset-bottom)); left: 16px; right: 16px; border-radius: 9999px;`), holding 5 primary destinations (**总览 · 论文 · 灵感 · 监控 · 助手**) with active pill backdrop and spring scale feedback on tap.
- **Mobile Assistant Sheet**: On `< 960px`, the split-screen assistant transforms into a full-height native-feel glass sheet with top drag handle and velocity-projected swipe-to-dismiss.
- **Native Touch Discipline (`mobile-native`)**:
  - `-webkit-tap-highlight-color: transparent`
  - `touch-action: manipulation` on all interactive controls
  - `16px` minimum font size on all `<input>`, `<textarea>`, `<select>` on coarse pointers (prevents iOS Safari auto-zoom)
  - All `:hover` rules wrapped inside `@media (hover: hover) and (pointer: fine)` (zero sticky hover on iOS)
  - `user-select: none` on buttons/tabs/handles ONLY — never on paper prose, BibTeX, or ideas.

---

## 4. Motion & Interaction Choreography

Guided by Emil Kowalski's animation decision framework & Apple WWDC Fluid Interfaces:

| Interaction | Frequency | Motion Rule | Easing & Timing |
| --- | --- | --- | --- |
| **Spotlight `⌘K` open/close** | 100+/day | **Instant** (0ms or <= 80ms opacity only — Raycast rule: never delay keyboard actions) | None / `opacity 60ms linear` |
| **Keyboard list navigation (`↑/↓`)** | 100+/day | **Instant** selection highlight | `0ms` |
| **Button / Card press (`:active`)** | High | Immediate tactile scale on pointer-down | `transform: scale(0.97); 120ms cubic-bezier(0.23, 1, 0.32, 1)` |
| **Segmented Control thumb slide** | Frequent | Smooth hardware-accelerated `translateX` | `transform 200ms cubic-bezier(0.23, 1, 0.32, 1)` |
| **HUD Popover / Context Menu** | Occasional | Origin-aware scale from `0.95` + opacity (never `scale(0)`) | `180ms cubic-bezier(0.23, 1, 0.32, 1)` enter / `140ms` exit |
| **Split Assistant Open / Close** | Occasional | Smooth non-blocking layout slide (disabled while actively dragging handle!) | `240ms cubic-bezier(0.32, 0.72, 0, 1)` |
| **Mobile Sheet / Drawer** | Occasional | 1:1 Pointer drag + rubber-banding past bounds + velocity projection (`d = 0.998`) | `300ms cubic-bezier(0.32, 0.72, 0, 1)` |
| **Toast Notifications** | Occasional | Enter/exit along same path, CSS transition (interruptible), pause timer when hidden | `280ms cubic-bezier(0.23, 1, 0.32, 1)` |

### Reduced Motion, Reduced Transparency & High Contrast

```css
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.01ms !important;
    transition-duration: 0.01ms !important;
    scroll-behavior: auto !important;
  }
}
@media (prefers-reduced-transparency: reduce) {
  .glass-heavy, .glass-card, .glass-elevated {
    backdrop-filter: none !important;
    -webkit-backdrop-filter: none !important;
    background: var(--surface-solid) !important;
  }
}
@media (prefers-contrast: more) {
  .glass-card, .glass-elevated {
    border-color: var(--ink-strong) !important;
  }
}
```

---

## 5. Module-by-Module UI Blueprint

1. **Overview Bento Cockpit**:
   - Row 1: 4-Agent Live Quota HUD Strip (interactive quota bars, burn/reset countdown, detect/refresh button)
   - Row 2: Active Training Runs & Multi-Node NVIDIA GPU Health (utilization bars, VRAM, temperature, live sparkline loss curves) + Next Urgent CCF A Deadlines (countdown pills)
   - Row 3: Today's Top Venue Paper Spotlight (with quick "精读" / "存入 Zotero" actions) + Latest Idea Bank §13 Excerpts + Tech News ticker (机器之心 / 在花科技圈)
2. **Paper Radar & 14-Section Reader**:
   - Filter bar: Venue chips (`All`, `CVPR`, `ICCV`, `ICLR`, `ICML`, `NeurIPS`, `AAAI`, `ACL`, `ACM MM`), Distinction (`Oral`, `Spotlight`, `Highlight`, `Award`), Search, Refresh Radar button.
   - Clicking any paper opens the full 14-section reader (`0`–`13`) with sticky TOC, KaTeX math, BibTeX copy, Zotero Dual-Mode save button, and "Open in Assistant".
3. **Idea Bank (`ideas.sqlite3`)**:
   - Split list + rich editor with side-by-side **Immutable Original §13 Excerpt** (read-only glass callout) vs **Editable Working Note** with **Version History drawer** (diff/restore snapshots), tags, linked paper badge, and status (`Seed` / `Validating` / `Experimenting` / `Archived`).
4. **Split AI Research Assistant (`对话 | 协作 | 模型 | 额度`)**:
   - **对话 (Chat)**: Single-agent streaming chat with paper context pill, model selector, markdown + KaTeX rendering, quick prompts ("质疑最脆弱假设", "生成一周复现脚本", "推导公式").
   - **协作 (Multi-Agent Collaboration — Orca-inspired)**: Create multi-agent research runs with role assignments (Planner / Critic / Coder / Verifier across Claude Code, Codex, Antigravity, DeepSeek Harness), parallel or sequential dispatch board, live turn status, shared synthesis report, and per-agent reply cards.
   - **模型 (Models & Channels)**: Configure all 4 agents + custom OpenAI/Anthropic-compatible third-party relays & official API keys, test connection, toggle active channel (`Local CLI Account` | `Official API` | `Third-Party Relay`).
   - **额度 (Quotas)**: Detailed real-time HUD view of all detected local agents, active accounts, relay balances, refresh interval, and quota-exhaustion auto-pause threshold.
5. **Telemetry & Multi-Node GPU**:
   - Node cards (local + remote SSH/HTTP agent nodes) with per-GPU VRAM/Util/Temp/Power bars, active process list, and training run cards with SVG loss/metric sparklines + push-API snippet (`POST /api/telemetry/metrics`).
6. **CCF A Deadlines & Tech News**:
   - CCF A table/cards showing round, abstract/full paper deadline in user's local timezone + original AoE/UTC timezone, countdown badge, CCF 7th edition rank, and official website verification link.
   - Tech News dual-source feed (`机器之心` RSS + `在花科技圈` Telegram public channel) with source filter, bookmark-to-idea, and instant search.
7. **Spotlight Command Palette (`⌘K` / `Ctrl+K`)**:
   - Instant centered elevated glass modal, zero entrance lag.
   - Searches across: Papers, Deadlines, News, Ideas, Actions (`Switch Theme`, `Detect Agent Quotas`, `Refresh Paper Radar`, `Open Scriptable Widget Setup`, `Open AI Assistant`, `Sync Zotero`).
   - Full keyboard navigation: `↑` / `↓`, `Enter`, `Esc`, `Tab` category jump.
8. **Settings & Scriptable iOS Widget Studio**:
   - Zotero Dual-Mode config (Official Web API vs WebDAV Inbox with live status + sync command copy).
   - Live interactive **iPhone Widget Preview** rendered with real `/api/widget` data across all 4 sizes (`Large Bento`, `Medium`, `Small`, `Lock Screen Rectangular`) in both Light & Dark iOS modes, plus **One-Click Copy Scriptable Script** with server URL auto-injected.
