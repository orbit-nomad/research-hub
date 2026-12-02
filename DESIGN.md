# Research Hub Design System (`DESIGN.md`)

> **Design Language:** Apple Liquid Glass × Linear × Agent HUD × Scholarly Research Workbench
> **Platforms:** macOS Native (SwiftUI + AppKit + WKWebView) · iPhone / iPad PWA · Windows / Desktop Web
> **Modes:** Adaptive Dark & Light (System-synced, WCAG AA+ contrast guaranteed in both modes)

---

## 1. Design Philosophy & Principles

Research Hub is a long-running personal AI research command center used for monitoring GPU clusters, reading 13-section deep paper breakdowns, tracking CCF-A conference deadlines, and collaborating with AI models.

1. **Precision Over Decoration (Operate & Read Modes)**
   - Dashboards (`Operate`) prioritize scannability, stable tabular numerals, and zero layout shift during live polling.
   - Paper Reader & AI Chat (`Read`) prioritize typographic comfort, crisp contrast (≥ 7:1 for body text), and restrained chrome.
2. **Real Spatial Glass Hierarchy**
   - Glass is used strictly for chrome and elevated containers (shell window, topbar, floating HUD, bottom mobile tab bar, modals), never stacked recursively inside cards.
   - Depth is communicated through a 4-tier surface hierarchy (`Canvas` → `Shell` → `Surface` → `Elevated/Modal`) with subtle specular top highlights and hairline borders—never heavy drop shadows or glowing neon halos.
3. **Anti-Slop Restraint**
   - No gratuitous gradients, purple/blue neon glows, emoji icons, nested card-in-card stacks, or tracked-out ALL-CAPS eyebrows above every heading.
   - Every icon is a crisp monochrome SVG (Web) or SF Symbol (macOS) with consistent stroke weight (`1.65px` on 24×24 viewBox).
   - Data honesty: distinguish real `0%` / `0` from `未知` (unreported) and `离线` (offline). Never fabricate metrics or quotas.
4. **Fluid, Interruptible Motion (Apple HIG × Emil Design Engineering)**
   - Frequent actions (tab switching, keyboard navigation) are crisp and immediate (≤ 140ms, no sluggish fade-ins).
   - State transitions (HUD expand/collapse, modal/drawer open, press feedback) use exponential ease-out (`cubic-bezier(0.22, 1, 0.36, 1)`) or critically damped springs on macOS.
   - Full compliance with `prefers-reduced-motion` and `prefers-reduced-transparency`.

---

## 2. Color System & Design Tokens

All UI components consume semantic CSS custom properties defined in `web/tokens.css` (and mirrored via native system materials/colors in SwiftUI). Raw hex values are prohibited in component rules.

### 2.1 Dark Mode (Deep Slate-Ocean Glass — Default for Low-Light Lab Work)

| Token | Value | Role |
| :--- | :--- | :--- |
| `--bg-canvas` | `#0b1219` | Underlying backdrop behind wallpaper/shell |
| `--bg-shell` | `rgba(14, 24, 34, var(--shell-alpha))` | Main desktop glass shell (`blur(28px) saturate(160%)`) |
| `--bg-topbar` | `rgba(12, 20, 29, 0.72)` | Sticky navigation header & mobile tab bar |
| `--bg-surface` | `rgba(22, 34, 47, 0.68)` | Primary module panel surface |
| `--bg-surface-subtle` | `rgba(255, 255, 255, 0.04)` | Recessed row / stat strip / terminal well |
| `--bg-surface-hover` | `rgba(255, 255, 255, 0.075)` | Interactive row / control hover state |
| `--bg-elevated` | `#131f2b` | Dialogs, popovers, AI drawer, Idea editor |
| `--bg-code` | `#0d1721` | Terminal logs, code blocks, setup snippets |
| `--ink-primary` | `#f1f5f9` | Primary headings, titles, active values (contrast > 13:1) |
| `--ink-secondary` | `#9fb2c3` | Metadata, timestamps, secondary labels (contrast > 6.5:1) |
| `--ink-tertiary` | `#748b9f` | Subtle hints, dividers, inactive placeholders |
| `--border-hair` | `rgba(226, 240, 255, 0.10)` | Default hairline divider and panel border |
| `--border-strong` | `rgba(226, 240, 255, 0.18)` | Focused controls, specular top edges |

### 2.2 Light Mode (Crisp Frosted Porcelain — High-Clarity Daylight Work)

| Token | Value | Role |
| :--- | :--- | :--- |
| `--bg-canvas` | `#e4edf4` | Underlying backdrop |
| `--bg-shell` | `rgba(246, 250, 253, var(--shell-alpha))` | Main desktop frosted shell |
| `--bg-topbar` | `rgba(255, 255, 255, 0.78)` | Sticky navigation header & mobile tab bar |
| `--bg-surface` | `rgba(255, 255, 255, 0.82)` | Primary module panel surface |
| `--bg-surface-subtle` | `rgba(15, 35, 52, 0.04)` | Recessed stat strip / subtle well |
| `--bg-surface-hover` | `rgba(15, 35, 52, 0.07)` | Interactive row hover state |
| `--bg-elevated` | `#ffffff` | Dialogs, popovers, AI drawer, Idea editor |
| `--bg-code` | `#f1f5f9` | Code blocks & log viewer |
| `--ink-primary` | `#0f1f2e` | Primary headings & body text (contrast > 14:1) |
| `--ink-secondary` | `#475e72` | Metadata & secondary labels (contrast > 5.8:1) |
| `--ink-tertiary` | `#647b8e` | Subtle captions & inactive states |
| `--border-hair` | `rgba(15, 35, 52, 0.10)` | Hairline borders & list dividers |
| `--border-strong` | `rgba(15, 35, 52, 0.18)` | Active borders & input edges |

### 2.3 Semantic & Accent Palette (Mode-Adapted)

| Semantic Role | Dark Mode | Light Mode | Usage |
| :--- | :--- | :--- | :--- |
| `--accent` (Brand / Primary) | `#38bdf8` (Sky) | `#0284c7` | Primary active states, focus rings, key links |
| `--accent-soft` | `rgba(56, 189, 248, 0.14)` | `rgba(2, 132, 199, 0.11)` | Selected nav pills, active filter chips |
| `--status-running` (Success/Live) | `#34d399` | `#059669` | Running experiments, online GPUs, synced dot |
| `--status-warn` (Attention) | `#fbbf24` | `#b45309` | Upcoming deadlines (< 14d), stale heartbeat, high GPU temp |
| `--status-danger` (Urgent/Error) | `#f87171` | `#dc2626` | Urgent deadlines (< 72h), failed runs, errors |
| `--status-paper` (Scholarly) | `#a78bfa` | `#6d28d9` | Paper venue/award tags (subtle tint only) |
| `--status-idle` (Neutral/Offline) | `#64748b` | `#64748b` | Offline nodes, idle GPUs, unreported states |

---

## 3. Typography System

- **UI Sans:** `-apple-system, BlinkMacSystemFont, "SF Pro Text", "Inter", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", system-ui, sans-serif`
- **Display / Headings:** `-apple-system, BlinkMacSystemFont, "SF Pro Display", "Inter", "PingFang SC", sans-serif`
- **Monospace (Logs, GPU Metrics, Code):** `"SF Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace`
- **Numeric Precision:** `font-variant-numeric: tabular-nums` enforced on all GPU utilization %, VRAM GiB, temperatures, experiment progress %, countdowns, timestamps, and stat counters.
- **Scale & Hierarchy:**
  - Page Title (`h1`): `1.5rem` (desktop) / `1.35rem` (mobile), weight `650`, tracking `-0.025em`, line-height `1.25`
  - Panel Heading (`h2`): `0.95rem`, weight `620`, tracking `-0.01em`
  - Item Title: `0.9rem`, weight `560`, line-height `1.45`
  - Body / Reader: `0.975rem`, line-height `1.8`, measure `65–72ch`
  - Meta / Caption: `0.78rem`, line-height `1.45`
  - Monospace Logs: `0.78rem`, line-height `1.6`

---

## 4. Layout, Spacing, Radii & Density

- **Spacing Scale:** `4px`, `8px`, `12px`, `16px`, `20px`, `24px`
- **Border Radii (Restrained & Consistent):**
  - Shell window: `20px` (desktop), `0px` (embedded macOS WKWebView & mobile standalone)
  - Module panel: `14px`
  - Sub-containers (GPU host, experiment item, terminal): `10px`
  - Controls (buttons, inputs, filter chips): `8px`
  - Status badges / tags: `6px`
  - Floating HUD pill: `999px` (compact) → `20px` (expanded)
- **Density Modes (`data-density`):**
  - `comfortable` (default): panel padding `16px`, row padding `11px`, grid gap `14px`
  - `compact`: panel padding `12px`, row padding `7px`, grid gap `10px`
- **Responsive Breakpoints:**
  - Wide Desktop (`≥ 1200px`): 3-column overview bento (`1.05fr / 1fr / 1fr`), full single-row topbar with 7 tabs
  - Tablet / Compact Window (`701px – 1199px`): 2-column overview grid, condensed topbar
  - Mobile / iPhone PWA (`≤ 700px`): Single-column prioritized feed, native frosted **bottom tab bar** (5 primary tabs + safe-area inset), secondary routes (`灵感`, `设置`) in topbar actions, minimum `44×44px` touch targets, zero horizontal overflow.

---

## 5. Motion & Interaction Tokens

| Token | Value | Use Case |
| :--- | :--- | :--- |
| `--ease-out` | `cubic-bezier(0.22, 1, 0.36, 1)` | Modals, drawers, HUD expand, popover reveals |
| `--ease-in-out` | `cubic-bezier(0.65, 0, 0.35, 1)` | Active indicator glides, progress bar updates |
| `--dur-fast` | `120ms` | Hover states, button press (`scale(0.97)` on `:active`), focus rings |
| `--dur-base` | `200ms` | Panel transitions, HUD width/opacity, toast enter |
| `--dur-slow` | `280ms` | AI drawer slide, detail dialog entrance |
| SwiftUI HUD Spring | `.spring(response: 0.32, dampingFraction: 0.86)` | macOS notch HUD expand/collapse |

- **Keyboard-driven navigation** (ArrowLeft / ArrowRight page switch) executes immediately with zero blocking transition.
- **`prefers-reduced-motion: reduce`** and `html[data-hub-less-motion]` disable non-essential transitions and animations.

---

## 6. Platform-Specific Guidelines

### 6.1 macOS Native (`Apple/`)
- **Notch Floating HUD (`ResearchHUD.swift`):**
  - Compact pill (`height: 30pt`, `width: ~196pt`) aligned cleanly below the menu bar / notch safe area on the chosen display (`NSScreen.visibleFrame` + `safeAreaInsets.top`).
  - Displays crisp app glyph, live status dot, running experiment count, and active GPU summary.
  - Hover enter delay `120ms`, hover exit delay `320ms` with pointer-in-rect + hysteresis check to eliminate accidental flicker or focus stealing (`nonactivatingPanel`).
  - Expanded overview (`680×360pt`) presents a balanced 2-row bento grid: Experiments & GPU Telemetry on top; Deadlines, Papers, News, and AI Quota below.
  - Uses native `.glassEffect(.regular, in: shape)` on macOS 26+ and `.ultraThinMaterial` + hairline specular border on macOS 14–15, with solid `.windowBackgroundColor` fallback for Reduce Transparency.
- **Full Workbench (`WorkspaceController.swift`):**
  - Transparent titlebar with refined native toolbar strip (window title, connection dot, pin toggle pill, reload button, settings shortcut), preserving window frame autosave, `.floating` pin, `.canJoinAllSpaces`, and free ad-hoc signing.

### 6.2 iPhone & iPad PWA (`web/`)
- Standalone full-screen layout respecting `env(safe-area-inset-top)` and `env(safe-area-inset-bottom)` (Dynamic Island & Home Indicator safe).
- Fixed frosted bottom tab bar on mobile (`≤ 700px`) for 1-thumb switching across `总览`, `实验`, `论文`, `截稿`, `快讯`; `AI 助手`, `灵感`, and `设置` accessible from the compact top header.
- Service Worker caches static UI shell & vendor assets (CSS/JS/KaTeX/icons/offline page) using Stale-While-Revalidate / Network-First, while strictly bypassing cache for all `/api/*` requests.
