#!/usr/bin/env python3
"""Render the README showcases locally with Google Chrome on macOS.

Run python3 docs/assets/generate_native_showcases.py. The scenes use system
fonts, original CSS/HTML, and a deterministic procedural coastal wallpaper.
The fixtures are illustrative, with paper and conference details from seeds.
"""

from dataclasses import dataclass
from html import escape
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory


ASSETS = Path(__file__).resolve().parent
CHROME = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")

ICONS = {
    "overview": '<rect x="3" y="3" width="7" height="7" rx="1.4"/><rect x="14" y="3" width="7" height="7" rx="1.4"/><rect x="3" y="14" width="7" height="7" rx="1.4"/><rect x="14" y="14" width="7" height="7" rx="1.4"/>',
    "quota": '<path d="M4 17a9 9 0 1 1 16 0M12 14l3-5M5 13h1m12 0h1M12 6v1"/><circle cx="12" cy="14" r="1.4"/>',
    "book": '<path d="M12 6v15M3 4.5c3.7-.9 6.6-.2 9 1.5 2.4-1.7 5.3-2.4 9-1.5v14c-3.7-.9-6.6-.2-9 1.5-2.4-1.7-5.3-2.4-9-1.5z"/>',
    "idea": '<path d="M8.5 16c0-2-2.7-2.6-2.7-6.2a6.2 6.2 0 1 1 12.4 0c0 3.6-2.7 4.2-2.7 6.2zm1 3h5m-4 3h3"/>',
    "gpu": '<rect x="6" y="6" width="12" height="12" rx="2"/><rect x="9" y="9" width="6" height="6" rx=".8"/><path d="M9 3v3m6-3v3M9 18v3m6-3v3M3 9h3m-3 6h3m12-6h3m-3 6h3"/>',
    "calendar": '<rect x="3" y="5" width="18" height="16" rx="2.5"/><path d="M7 3v4m10-4v4M3 10h18m-13 4h3m3 0h2m-8 3h3"/>',
    "news": '<rect x="4" y="4" width="16" height="16" rx="2"/><path d="M8 8h8m-8 4h3m3 0h2m-8 4h8"/>',
    "settings": '<path d="m9 3-1 3-3 1 1 3-2 2 2 2-1 3 3 1 1 3h6l1-3 3-1-1-3 2-2-2-2 1-3-3-1-1-3z"/><circle cx="12" cy="12" r="3"/>',
    "sidebar": '<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M9 4v16m-4-11h2m-2 3h2"/>',
    "inspector": '<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M15 4v16m2-11h2m-2 3h2"/>',
    "search": '<circle cx="10.4" cy="10.4" r="5.7"/><path d="m15 15 4.4 4.4"/>',
    "refresh": '<path d="M20 10A8 8 0 1 0 19 17m1-12v5h-5"/>',
    "chevron": '<path d="m9 6 6 6-6 6"/>',
    "arrow": '<path d="M6 18 18 6M9 6h9v9"/>',
    "wifi": '<path d="M2 8a16 16 0 0 1 20 0M5.2 11.6a11 11 0 0 1 13.6 0m-10.4 3.7a6 6 0 0 1 7.2 0"/><circle cx="12" cy="19.3" r=".75" fill="currentColor"/>',
    "control": '<rect x="3.5" y="4.5" width="17" height="5.5" rx="2.75"/><rect x="3.5" y="14" width="17" height="5.5" rx="2.75"/><circle cx="7" cy="7.25" r=".9" fill="currentColor"/><circle cx="17" cy="16.75" r=".9" fill="currentColor"/>',
    "battery": '<rect x="2" y="6" width="18" height="12" rx="3" opacity=".55"/><rect x="4" y="8" width="14" height="8" rx="1.4" fill="currentColor" stroke="none"/><path d="M22 10v4" opacity=".6"/>',
    "signal": '<path d="M4 18v-3m5 3v-6m5 6V9m5 9V6" stroke-width="3"/>',
    "more": '<circle cx="5" cy="12" r="1.2" fill="currentColor"/><circle cx="12" cy="12" r="1.2" fill="currentColor"/><circle cx="19" cy="12" r="1.2" fill="currentColor"/>',
    "claude": '<path d="m12 3 .8 6 3.8-4.6-2.1 5.7 5.7-2.1-4.6 3.8 6 .8-6 .8 4.6 3.8-5.7-2.1 2.1 5.7-3.8-4.6-.8 6-.8-6-3.8 4.6 2.1-5.7-5.7 2.1 4.6-3.8-6-.8 6-.8-4.6-3.8 5.7 2.1-2.1-5.7L11.2 9z" fill="currentColor" stroke="none"/>',
    "codex": '<rect x="3" y="5" width="18" height="14" rx="4"/><path d="m7.5 9 3 3-3 3m5-1h4"/>',
    "gemini": '<path d="M12 2c1.5 6 4 8.5 10 10-6 1.5-8.5 4-10 10-1.5-6-4-8.5-10-10 6-1.5 8.5-4 10-10Z" fill="currentColor" stroke="none"/>',
    "antigravity": '<path d="m3 18 7.7-12c.6-1 2-1 2.6 0L21 18M7 14h10" stroke-width="2.4"/>',
    "deepseek": '<path d="M3.5 9.5a9 9 0 0 0 13 7.2c3-1.3 4.3-3.7 4-5.2-1.4 1.4-2.4 1.5-3.9 1.6-2-2.7-4.6-3.5-7.1-3.1C7 10.5 5.1 10.1 3.5 9.5Z" fill="currentColor" stroke="none"/><path d="M17 13c0-1.6.5-2.7 2-3.5"/>',
    "copilot": '<rect x="3" y="7" width="18" height="12" rx="4"/><path d="M9 11v3m6-3v3m-3-7V4M3 12H1m20 0h2"/>',
    "cursor": '<path d="M4 3l16 8.4-9 2.3L7 22z" fill="currentColor" stroke="none"/>',
    "openrouter": '<path d="M3 12h6l5-6h6m-4-3 4 3-4 3M9 12l5 6h6m-4-3 4 3-4 3"/>',
    "kimi": '<path d="M6 4v16M18 4l-9 8 9 8" stroke-width="3"/>',
}


@dataclass(frozen=True)
class Window:
    label: str
    used: int
    pace: int
    model: str = ""


@dataclass(frozen=True)
class Provider:
    key: str
    name: str
    initials: str
    color: str
    plan: str
    windows: tuple = ()
    balance: str = ""
    detail: str = ""
    compact: str = ""


PROVIDERS = (
    Provider("claude", "Claude Code", "CC", "#c77e61", "h***@lab.edu · Max",
             (Window("Session 5h", 42, 55), Window("Weekly 7d", 58, 66))),
    Provider("codex", "Codex", "CX", "#55aa8c", "Plus",
             (Window("Session 5h", 68, 51), Window("Weekly 7d", 44, 54)),
             detail="Credits $42.50"),
    Provider("gemini", "Gemini", "GM", "#5c91e8", "standard-tier",
             (Window("Pro (24h)", 38, 47, "gemini-3.1-pro"),
              Window("Flash (24h)", 17, 39, "gemini-3.8-flash"),
              Window("Flash Lite (24h)", 6, 41, "gemini-3.5-flash-lite"))),
    Provider("antigravity", "Antigravity", "AG", "#9483d5", "Account",
             (Window("Session 5h", 28, 46),)),
    Provider("deepseek", "DeepSeek", "DS", "#6288de", "API",
             balance="¥38.20", detail="充值 38.2 · 赠金 0.0", compact="¥38"),
    Provider("copilot", "GitHub Copilot", "CP", "#8299aa", "Pro",
             (Window("Premium", 24, 41),)),
    Provider("cursor", "Cursor", "CR", "#8299aa", "Pro",
             (Window("Monthly", 32, 46),)),
    Provider("openrouter", "OpenRouter", "OR", "#9c86d8", "API", balance="$18.40"),
    Provider("kimi", "Kimi", "KM", "#6489e4", "API", balance="¥26.50"),
)


def icon(name, size=16):
    return (f'<svg class="icon" width="{size}" height="{size}" viewBox="0 0 24 24" '
            'fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true">{ICONS[name]}</svg>')


def provider_style(provider):
    return f'style="--provider:{provider.color}"'


def compact_value(provider):
    return f"{provider.windows[0].used}%" if provider.windows else provider.compact


def badge(provider):
    return f'<span class="provider-icon" {provider_style(provider)}>{icon(provider.key, 16)}</span>'


def meter(window):
    return (f'<div class="meter" style="--used:{window.used}%;--pace:{window.pace}%">'
            '<i class="fill"></i><i class="warn"></i><i class="limit"></i><i class="pace"></i></div>')


def usage(window, models=False):
    model = f'<span class="model">{escape(window.model)}</span>' if models and window.model else ""
    return (f'<div class="usage"><div class="usage-label"><span>{escape(window.label)}'
            f'{model}</span><b class="number">{window.used}%</b></div>{meter(window)}</div>')


def provider_card(provider):
    details = "".join(usage(window, models=True) for window in provider.windows)
    if provider.balance:
        details = f'<div class="balance number">{provider.balance}</div>'
    note = f'<div class="provider-note">{escape(provider.detail)}</div>' if provider.detail else ""
    return (f'<article class="provider-card glass" {provider_style(provider)}>'
            f'<header>{badge(provider)}<strong>{provider.name}</strong>'
            f'<span class="plan">{escape(provider.plan)}</span></header>{details}{note}</article>')


def menu_bar(active):
    return f"""
    <div class="menubar">
      <div><span class="apple"></span><b>Research Hub</b><span>文件</span><span>编辑</span>
        <span>显示</span><span>窗口</span><span>帮助</span></div>
      <div><span class="menu-extra {'selected' if active else ''}">{icon('gemini', 13)}
        <b class="number">38%</b></span>{icon('wifi', 17)}{icon('control', 17)}
        <span>周六 09:41</span></div>
    </div>
    """


def sidebar(quota):
    items = (
        ("overview", "总览"), ("quota", "AI 额度"), ("book", "顶会论文"), ("idea", "Idea Bank"),
        ("gpu", "实验 & GPU"), ("calendar", "CCF A 截稿"), ("news", "科技快讯"),
        ("settings", "设置"),
    )
    current = "quota" if quota else "overview"
    links = "".join(
        f'<div class="nav-item {"current" if key == current else ""}">'
        f'{icon(key, 16)}<span>{escape(label)}</span></div>'
        for key, label in items
    )
    return f"""
    <aside class="sidebar glass">
      <div class="window-controls"><i></i><i></i><i></i><span>{icon('sidebar', 15)}</span></div>
      <div class="side-title">Research Hub</div>
      <nav>{links}</nav>
      <div class="connection"><i></i><span>本地工作区</span></div>
    </aside>
    """


def toolbar():
    pills = "".join(
        f'<span class="toolbar-quota" {provider_style(provider)}><i></i>{provider.initials}'
        f'<b class="number">{compact_value(provider)}</b></span>'
        for provider in PROVIDERS[:6]
    )
    return f"""
    <div class="toolbar">
      <div class="tool-pills glass">{pills}</div>
      <div class="toolbar-actions">
        <span class="tool glass" title="Spotlight">{icon('search', 15)} <span>⌘K</span></span>
        <span class="tool glass">{icon('refresh', 16)}{icon('inspector', 16)}</span>
      </div>
    </div>
    """


def overview_quota():
    cards = []
    for provider in PROVIDERS[:6]:
        if provider.windows:
            first = provider.windows[0]
            details = f'<b class="number">{first.used}%</b>{meter(first)}<small>{first.label}</small>'
        else:
            details = f'<b class="number">{provider.balance}</b><small class="wallet">可用余额</small>'
        name = "Copilot" if provider.key == "copilot" else provider.name
        cards.append(f'<div class="quota-tile" {provider_style(provider)}><header>{badge(provider)}'
                     f'<strong>{name}</strong></header>{details}</div>')
    return (f'<section class="overview-quota glass">{section_head("quota", "AI 额度", "查看全部")}'
            f'<div class="quota-strip">{"".join(cards)}</div></section>')


def section_head(symbol, title, link):
    return (f'<header class="section-head"><h2>{icon(symbol, 16)}{title}</h2>'
            f'<span>{link}{icon("chevron", 10)}</span></header>')


def loss_chart(chart_id):
    path = ("M2 9 12 17 20 16 30 23 38 20 50 31 61 30 72 40 82 35 94 46 108 45 "
            "120 51 130 48 143 56 154 54 165 58 178 55 188 61 201 60 214 66 229 63 "
            "241 69 255 66 269 74 281 73 297 77 310 74 322 79 335 78 348 82 364 80 378 84")
    return f"""
    <div class="loss-chart">
      <div class="axis-y number"><span>1.6</span><span>1.0</span><span>0.4</span></div>
      <svg viewBox="0 0 380 96" preserveAspectRatio="none" aria-label="Training loss decreasing">
        <defs><linearGradient id="{chart_id}" x1="0" y1="0" x2="0" y2="1" gradientUnits="objectBoundingBox">
          <stop stop-color="var(--link)" stop-opacity=".26"/><stop offset="100%" stop-color="var(--link)" stop-opacity=".015"/>
        </linearGradient></defs>
        <path d="M0 9h380M0 48h380M0 91h380" stroke="var(--line)" vector-effect="non-scaling-stroke" fill="none"/>
        <path d="{path}V96H2Z" fill="url(#{chart_id})"/>
        <path d="{path}" fill="none" stroke="var(--link)" stroke-width="1.45" stroke-linecap="round"
          stroke-linejoin="round" vector-effect="non-scaling-stroke"/>
      </svg>
      <div class="axis-x number"><span>0</span><span>2k</span><span>4k</span><span>6k steps</span></div>
    </div>
    """


def overview():
    return f"""
      <div class="page-title"><h1>总览</h1><span class="sync"><i></i>更新于 09:41</span></div>
      {overview_quota()}
      <div class="bento">
        <section class="training glass">
          {section_head('gpu', '实验 & GPU', '打开实验')}
          <div class="training-meta"><div><strong>Atlas · H100</strong><small> GPU 集群</small></div>
            <span class="running"><i></i>训练中</span></div>
          <div class="loss-label"><span>Training loss</span><b class="number">0.428</b>
            <span class="gpu-label">GPU 利用率 <b class="number">96%</b></span></div>
          {loss_chart('desktop-loss')}
        </section>
        <section class="deadlines glass">
          {section_head('calendar', 'CCF A 截稿', '日历')}
          <div class="event"><span class="date"><small>1月</small><b>05</b></span><div><strong>ACL 2027</strong><small>Kyoto, Japan</small></div><span class="countdown">31 天</span></div>
          <div class="event"><span class="date"><small>1月</small><b>23</b></span><div><strong>ICML 2027</strong><small>Rio de Janeiro, Brazil</small></div><span class="countdown">49 天</span></div>
          <div class="event"><span class="date"><small>1月</small><b>28</b></span><div><strong>SIGGRAPH 2027</strong><small>Anaheim, California</small></div><span class="countdown">54 天</span></div>
        </section>
        <section class="paper glass">
          {section_head('book', '顶会论文', '论文雷达')}
          <div class="paper-title"><strong>OmniManip</strong><span class="paper-badge">CVPR Highlight</span></div>
          <p>Towards General Robotic Manipulation via Object-Centric Interaction Primitives as Spatial Constraints</p>
          <p class="paper-meta">Pan, Zhang, Wu et al. · arXiv:2501.03841</p>
        </section>
        <section class="ideas glass">
          {section_head('idea', 'Idea Bank', '查看原文')}
          <div><span class="idea-tag">§13</span><strong>用主动变换视角消解局部轴歧义</strong></div>
          <p>对称物体和局部遮挡交叉分组，测试方向误差与额外观测次数。</p>
          <p class="idea-extra"><span class="idea-tag">§13</span>从规划反例回写几何约束</p>
        </section>
      </div>
    """


def quota_center():
    return f"""
      <div class="page-title"><h1>AI 额度</h1><span class="sync"><i></i>更新于 09:41</span></div>
      <div class="filters">
        <div class="segmented glass"><b>全部</b><span>订阅</span><span>API</span></div>
        <div class="segmented glass"><b>Used</b><span>Remaining</span></div>
      </div>
      <div class="provider-grid">{"".join(map(provider_card, PROVIDERS))}</div>
      <div class="legend"><span><i></i>当前时段进度</span><span><i></i>80% 提醒阈值</span></div>
    """


def popover(compact):
    rows = []
    for provider in PROVIDERS[:6]:
        show_windows = provider.windows[:2] if not compact else provider.windows[:1]
        details = "".join(usage(window) for window in show_windows)
        if provider.balance:
            details = f'<small class="pop-credit">可用余额 <b class="number">{provider.balance}</b></small>'
        if compact and provider.key == "gemini":
            details += '<small class="pop-credit">Flash <b class="number">17%</b></small>'
        rows.append(f'<div class="pop-row" {provider_style(provider)}>'
                    f'<div class="pop-provider">{badge(provider)}<strong>{provider.name}</strong></div>'
                    f'<div class="pop-usage">{details}</div></div>')
    return f"""
    <aside class="popover glass">
      <header class="pop-head"><div><strong>AI 额度</strong><small>Research Hub</small></div>
        <span>{icon('refresh', 15)}</span></header>
      <div class="pop-rows">{"".join(rows)}</div>
      <footer><span>打开 Research Hub</span>{icon('arrow', 12)}</footer>
    </aside>
    """


def phone():
    cards = []
    for provider in PROVIDERS[:3]:
        cards.append(f'<section class="phone-quota glass" {provider_style(provider)}>'
                     f'<header>{badge(provider)}<b>{provider.name}</b><small>{provider.plan}</small></header>'
                     f'{"".join(usage(window) for window in provider.windows[:2])}</section>')
    tabs = (("overview", "总览"), ("quota", "AI 额度"), ("book", "论文"),
            ("idea", "灵感"), ("more", "更多"))
    dock = "".join(f'<span>{icon(symbol, 21)}{label}</span>' for symbol, label in tabs)
    return f"""
    <div class="phone">
      <div class="phone-screen">
        <div class="phone-status"><b>9:41</b><span>{icon('signal', 16)}<b>5G</b>{icon('battery', 23)}</span></div>
        <div class="island"></div>
        <div class="phone-content">
          <header class="phone-title"><small>Research Hub</small><h1>总览</h1></header>
          <div class="phone-heading"><h2>AI 额度</h2><span>查看全部 {icon('chevron', 9)}</span></div>
          <div class="phone-cards">{"".join(cards)}</div>
          <div class="phone-heading"><h2>实验 &amp; GPU</h2></div>
          <section class="phone-training glass">
            <div><strong>Atlas · H100</strong><small>训练中</small></div>
            <div><span>GPU 利用率 <b class="number">96%</b></span><span>Loss <b class="number">0.428</b></span></div>
            {loss_chart('phone-loss')}
          </section>
        </div>
        <nav class="dock glass">{dock}</nav><div class="home-indicator"></div>
      </div>
    </div>
    """


CSS = """
:root {
  font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "PingFang SC", sans-serif;
  font-size: 13px;
  color-scheme: dark;
  --text: #f1f4f8;
  --muted: #abb6c4;
  --link: #9cbeff;
  --green: #81c8a3;
  --line: rgba(202, 218, 238, .15);
  --window: rgba(24, 33, 44, .87);
  --sidebar: rgba(177, 195, 218, .10);
  --card: rgba(158, 181, 207, .095);
  --chrome: rgba(180, 198, 224, .10);
  --edge: rgba(255, 255, 255, .22);
  --popover: rgba(36, 46, 59, .83);
  --track: rgba(200, 218, 244, .14);
  --active: rgba(163, 205, 255, .16);
  --shadow: rgba(5, 12, 23, .43);
}
.light {
  color-scheme: light;
  --text: #202a37;
  --muted: #526274;
  --link: #215cae;
  --green: #347355;
  --line: rgba(57, 76, 98, .15);
  --window: rgba(237, 242, 247, .88);
  --sidebar: rgba(254, 255, 255, .48);
  --card: rgba(255, 255, 255, .58);
  --chrome: rgba(255, 255, 255, .47);
  --edge: rgba(255, 255, 255, .92);
  --popover: rgba(243, 247, 251, .85);
  --track: rgba(65, 95, 127, .14);
  --active: rgba(63, 128, 211, .15);
  --shadow: rgba(41, 55, 70, .26);
}
* { box-sizing: border-box }
body { margin: 0; height: 100vh; overflow: hidden; color: var(--text); background: #293d50; isolation: isolate }
h1, h2, p { margin: 0 }
.icon { flex: none; vertical-align: middle }
.number { font-family: "SF Mono", ui-monospace, monospace; font-variant-numeric: tabular-nums }
.wallpaper { position: absolute; inset: 0; width: 100%; height: 100%; z-index: -1 }
.glass {
  border: 1px solid var(--line);
  box-shadow: inset 0 1px 0 var(--edge), inset 0 -1px 2px rgba(255,255,255,.04);
}
.menubar {
  position: absolute; left: 0; right: 0; top: 0; height: 31px; padding: 0 23px;
  display: flex; justify-content: space-between; background: rgba(0,0,0,.18);
  backdrop-filter: blur(36px) saturate(190%); color: #f7f9fb;
  box-shadow: 0 1px 0 rgba(255,255,255,.13);
}
.light .menubar { background: rgba(255,255,255,.30); color: #26323e }
.menubar > div, .menu-extra { display: flex; align-items: center; gap: 19px }
.menubar .apple { font-size: 17px; line-height: 1 }
.menu-extra { gap: 5px; border-radius: 6px; padding: 4px 7px; font-size: 11px }
.menu-extra.selected { background: rgba(255,255,255,.18) }
.light .menu-extra.selected { background: rgba(44,66,87,.10) }
.window {
  position: absolute; top: 64px; left: 52px; right: 52px; bottom: 54px;
  display: grid; grid-template-columns: 174px minmax(0,1fr); padding: 9px; gap: 8px;
  border-radius: 22px; border: 1px solid rgba(255,255,255,.22);
  background: var(--window); backdrop-filter: blur(36px) saturate(190%);
  box-shadow: inset 0 1px 0 var(--edge), 0 26px 76px -18px var(--shadow), 0 5px 13px var(--shadow);
}
.sidebar {
  display: flex; flex-direction: column; align-self: stretch; padding: 13px 9px 11px;
  background: var(--sidebar); border-radius: 17px;
}
.window-controls { display: flex; align-items: center; gap: 7px; padding: 0 3px; height: 20px }
.window-controls i {
  width: 12px; height: 12px; border-radius: 50%; background: #ff5f57;
  box-shadow: inset 0 0 0 1px rgba(0,0,0,.13), inset 0 1px 1px rgba(255,255,255,.24);
}
.window-controls i:nth-child(2) { background: #febc2e }
.window-controls i:nth-child(3) { background: #28c840 }
.window-controls span { margin-left: auto; margin-right: 3px; color: var(--muted) }
.side-title { font-weight: 720; padding: 25px 7px 12px; letter-spacing: -.25px }
.nav-item { height: 35px; display: flex; align-items: center; gap: 9px; padding: 0 9px; border-radius: 8px }
.nav-item .icon { color: var(--muted) }
.nav-item.current { background: var(--active); font-weight: 650 }
.nav-item.current .icon { color: var(--link) }
.connection { margin-top: auto; display: flex; gap: 7px; align-items: center; padding: 9px 7px 2px; color: var(--muted); font-size: 11px }
.connection i, .sync i, .running i { height: 6px; width: 6px; border-radius: 50%; background: var(--green) }
.main { min-width: 0; display: flex; flex-direction: column; padding: 5px 12px 10px }
.toolbar { display: flex; justify-content: flex-end; align-items: center; gap: 10px; height: 42px }
.tool-pills, .tool {
  min-height: 32px; border-radius: 99px; display: flex; align-items: center;
  background: var(--chrome); padding: 0 9px; white-space: nowrap;
}
.toolbar-quota { display: flex; align-items: center; gap: 5px; padding: 0 8px; color: var(--muted); font-size: 10px }
.toolbar-quota + .toolbar-quota { border-left: 1px solid var(--line) }
.toolbar-quota i { width: 5px; height: 5px; background: var(--provider); border-radius: 50% }
.toolbar-quota b { color: var(--text); font-size: 10px }
.toolbar-actions, .tool { display: flex; gap: 10px }
.tool { gap: 9px; padding: 0 11px; font-size: 11px }
.tool span { color: var(--muted) }
.page-title { display: flex; align-items: center; justify-content: space-between; margin: 14px 0 16px }
h1 { font-family: -apple-system, "SF Pro Display", "PingFang SC", sans-serif; font-weight: 725; font-size: 34px; letter-spacing: -.8px; line-height: 1.18 }
.sync, .running { display: inline-flex; gap: 6px; align-items: center; white-space: nowrap; font-size: 11px; color: var(--muted) }
section.glass, .provider-card { border-radius: 15px; background: var(--card) }
.overview-quota, .bento > section { padding: 13px 15px }
.section-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 10px }
.section-head h2 { font-size: 14px; font-weight: 690; display: flex; align-items: center; gap: 7px; white-space: nowrap }
.section-head h2 .icon { color: var(--muted) }
.section-head > span { color: var(--link); font-size: 10px; display: flex; align-items: center; gap: 4px; white-space: nowrap }
.quota-strip { display: grid; grid-template-columns: repeat(6, minmax(0,1fr)); gap: 7px }
.quota-tile { padding: 8px 9px; border: 1px solid var(--line); border-radius: 10px; background: var(--chrome) }
.quota-tile header, .provider-card header, .phone-quota header { display: flex; align-items: center; gap: 5px; white-space: nowrap }
.quota-tile header strong { font-size: 10px }
.provider-icon {
  color: var(--provider); background: color-mix(in srgb, var(--provider) 16%, transparent);
  width: 23px; height: 23px; display: grid; place-items: center; border-radius: 7px; flex: none;
}
.light .provider-icon { color: color-mix(in srgb, var(--provider), #1b2739 27%) }
.quota-tile .provider-icon { width: 18px; height: 18px; border-radius: 5px }
.quota-tile .provider-icon .icon { width: 13px; height: 13px }
.quota-tile > b { display: block; font-size: 18px; font-weight: 640; letter-spacing: -.7px; margin: 6px 0 }
.quota-tile small { font-size: 9px; color: var(--muted); display: block; margin-top: 5px }
.quota-tile .wallet { margin-top: 17px }
.meter { height: 5px; position: relative; border-radius: 8px; background: var(--track) }
.meter i { position: absolute; display: block }
.meter .fill { inset: 0 auto 0 0; width: var(--used); border-radius: inherit; background: var(--provider) }
.meter .pace { top: -1px; bottom: -1px; left: var(--pace); width: 1px; background: #eff6ff; box-shadow: 0 0 2px #395675; border-radius: 1px }
.light .meter .pace { background: #45617c; box-shadow: 0 0 1px #f7faff }
.meter .warn, .meter .limit { top: 0; bottom: 0; width: 1px; background: var(--provider); opacity: .48 }
.meter .warn { left: 80% }
.meter .limit { left: 95%; opacity: .26 }
.bento { display: grid; grid-template-columns: 1.48fr 1fr; gap: 11px; margin-top: 11px }
.training-meta, .loss-label { display: flex; align-items: center; justify-content: space-between }
.training-meta { padding: 3px 0 10px; border-bottom: 1px solid var(--line) }
.training-meta small, .loss-label > span { color: var(--muted); font-size: 11px }
.loss-label { justify-content: flex-start; gap: 8px; margin: 10px 0 7px }
.loss-label b { color: var(--text) }
.loss-label .gpu-label { margin-left: auto }
.loss-chart { display: grid; grid-template-columns: 28px minmax(0,1fr); grid-template-rows: 84px 14px; gap: 4px 3px }
.loss-chart svg { width: 100%; height: 100%; overflow: visible }
.axis-y, .axis-x { display: flex; justify-content: space-between; color: var(--muted); font-size: 9px }
.axis-y { flex-direction: column; padding: 2px 0 0 2px }
.axis-x { grid-column: 2 }
.event { display: flex; align-items: center; gap: 9px; min-height: 50px }
.event + .event { border-top: 1px solid var(--line) }
.event strong, .event small { display: block }
.event small { color: var(--muted); font-size: 10px; margin-top: 2px }
.date { width: 35px; height: 37px; border-radius: 8px; background: var(--chrome); display: grid; justify-items: center; align-content: center; line-height: 1.04 }
.date small { color: var(--link); margin: 0 0 2px }
.date b { font-size: 16px; font-variant-numeric: tabular-nums }
.countdown { margin-left: auto; color: var(--muted); white-space: nowrap; font-size: 11px }
.paper-title { display: flex; align-items: center; gap: 7px }
.paper-title strong, .ideas strong { font-size: 14px }
.paper-badge, .idea-tag { padding: 3px 6px; border-radius: 5px; background: var(--active); color: var(--link); font-size: 9px; white-space: nowrap }
.idea-tag { margin-right: 6px }
.paper p, .ideas p { margin-top: 5px; font-size: 11px; line-height: 1.45; color: var(--muted) }
.paper .paper-meta, .ideas .idea-extra { margin-top: 9px; border-top: 1px solid var(--line); padding-top: 7px }
.desktop .bento .paper, .desktop .bento .ideas { min-height: 127px }
.desktop .bento .training, .desktop .bento .deadlines { min-height: 212px }
.quota .window { left: 40px; right: 326px; grid-template-columns: 154px minmax(0,1fr) }
.quota .main { padding-inline: 5px }
.quota .toolbar { gap: 6px }
.quota .toolbar-quota { padding-inline: 6px }
.quota .page-title { margin-bottom: 12px }
.filters { display: flex; justify-content: space-between; margin-bottom: 11px }
.segmented { display: flex; gap: 2px; border-radius: 30px; padding: 2px; background: var(--chrome); align-items: center; color: var(--muted); font-size: 11px }
.segmented > * { padding: 5px 13px; line-height: 14px; white-space: nowrap }
.segmented b { background: var(--active); border-radius: 24px; color: var(--text); font-weight: 650; box-shadow: inset 0 1px 0 var(--edge) }
.provider-grid { display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); grid-template-rows: 163px 116px 110px; gap: 9px }
.provider-card { min-width: 0; padding: 9px }
.provider-card header { gap: 5px; margin-bottom: 9px }
.provider-card header strong { font-size: 12px; line-height: 1.1 }
.plan { margin-left: auto; color: var(--muted); font-size: 9px }
.usage + .usage { margin-top: 7px }
.usage-label { display: flex; justify-content: space-between; align-items: center; gap: 4px; color: var(--muted); font-size: 10px; margin-bottom: 4px; white-space: nowrap }
.usage-label b { color: var(--text); font-weight: 600 }
.model { display: inline-block; margin-left: 4px; border-radius: 4px; padding: 1px 3px; color: var(--link); background: var(--active); font-size: 8px }
.balance { font-size: 22px; letter-spacing: -.75px; font-weight: 680 }
.provider-note { color: var(--muted); font-size: 10px; margin-top: 8px }
.legend { display: flex; justify-content: flex-end; gap: 14px; margin-top: 12px; color: var(--muted); font-size: 10px }
.legend span { display: flex; align-items: center; gap: 5px }
.legend i { width: 1px; height: 9px; background: var(--text) }
.legend span + span i { background: #c38d5b }
.popover { position: absolute; top: 36px; right: 22px; width: 284px; border-radius: 17px; padding: 12px; background: var(--popover); backdrop-filter: blur(36px) saturate(190%); box-shadow: inset 0 1px 0 var(--edge), 0 13px 32px var(--shadow) }
.pop-head { display: flex; justify-content: space-between; align-items: center; padding: 0 1px 8px }
.pop-head strong, .pop-head small { display: block }
.pop-head strong { font-size: 15px }
.pop-head small { font-size: 10px; color: var(--muted); margin-top: 1px }
.pop-head > span { height: 26px; width: 26px; display: grid; place-items: center; border-radius: 50%; background: var(--chrome) }
.pop-row { padding: 8px 1px; border-top: 1px solid var(--line); display: grid; grid-template-columns: 107px minmax(0,1fr); gap: 8px; align-items: center }
.pop-provider { display: flex; gap: 6px; align-items: center; font-size: 10px; white-space: nowrap }
.pop-credit { display: flex; justify-content: space-between; gap: 5px; font-size: 10px; color: var(--muted) }
.pop-credit b { color: var(--text) }
.popover footer { display: flex; justify-content: space-between; align-items: center; padding: 8px 2px 0; border-top: 1px solid var(--line); color: var(--link); font-size: 11px }
.hero .window { top: 81px; bottom: 86px; left: 63px; right: 284px; grid-template-columns: 150px minmax(0,1fr) }
.hero .main { padding-inline: 6px }
.hero .page-title { margin-block: 7px 10px }
.hero h1 { font-size: 29px }
.hero .overview-quota, .hero .bento > section { padding: 10px 11px }
.hero .bento > .deadlines, .hero .bento > .ideas { padding-right: 28px }
.hero .quota-strip { gap: 5px }
.hero .quota-tile { padding-inline: 5px }
.hero .event { min-height: 42px }
.hero .training .loss-chart { grid-template-rows: 67px 14px }
.hero .paper-meta, .hero .idea-extra { display: none }
.hero .popover { width: 244px; right: 33px }
.hero .pop-row { padding-block: 4px; grid-template-columns: 100px minmax(0,1fr); gap: 6px }
.hero .pop-credit { margin-top: 3px }
.phone {
  position: absolute; width: 390px; height: 858px; padding: 6px; border-radius: 58px;
  background: linear-gradient(135deg, #777d84, #272b31 24%, #535b64 50%, #272b31 75%, #777b82);
  border: 1px solid #6b727a; box-shadow: inset 0 0 0 1px #1f242a, 0 27px 66px #03070fb8, 0 4px 14px #0008;
}
.phone::before, .phone::after { content: ''; position: absolute; width: 3px; background: #737a82; border-radius: 2px }
.phone::before { left: -3px; top: 159px; height: 33px; box-shadow: 0 44px #737a82 }
.phone::after { right: -3px; top: 207px; height: 61px }
.phone-screen {
  position: relative; height: 100%; border: 3px solid #0b0e12; overflow: hidden; border-radius: 51px;
  background: linear-gradient(180deg,rgba(21,35,51,.28),rgba(16,25,37,.88) 70%),var(--phone-wallpaper);
  background-color: #253a4e; background-position: center; background-size: cover;
}
.light .phone { background: linear-gradient(135deg,#e3e0d8,#878782 26%,#c6c6c1 50%,#6f7477 77%,#d8d7d2); border-color: #c1c2bd }
.light .phone-screen { background-image: linear-gradient(180deg,rgba(232,240,245,.13),rgba(232,238,245,.90) 74%),var(--phone-wallpaper); background-color: #c6d4e0 }
.phone-status { position: absolute; inset: 17px 23px auto 25px; display: flex; align-items: center; justify-content: space-between; height: 20px; font-size: 15px }
.phone-status span { display: flex; gap: 4px; align-items: center; font-size: 12px }
.island { position: absolute; top: 10px; left: 50%; width: 112px; height: 31px; transform: translateX(-50%); border-radius: 22px; background: #040507; box-shadow: 0 1px 1px #ffffff18 }
.island::after { content: ''; width: 8px; height: 8px; position: absolute; right: 11px; top: 11px; border-radius: 50%; background: radial-gradient(circle at 35% 35%,#273c58,#0b1220 53%,#101218 55%,#06080c 75%) }
.phone-content { padding: 70px 16px 0 }
.phone-title { margin-bottom: 20px }
.phone-title small { font-size: 13px; color: var(--muted); font-weight: 650 }
.phone-title h1, .hero .phone-title h1 { margin-top: 3px; font-size: 38px; line-height: 1.1 }
.phone-heading { display: flex; align-items: center; justify-content: space-between; margin: 0 2px 8px }
.phone-heading h2 { font-size: 18px; letter-spacing: -.2px }
.phone-heading span { color: var(--link); font-size: 11px }
.phone-cards { display: grid; gap: 8px; margin-bottom: 16px }
.phone-quota, .phone-training, .dock { backdrop-filter: blur(36px) saturate(190%) }
.phone-quota { padding: 10px 12px 11px }
.phone-quota header { gap: 7px; margin-bottom: 8px }
.phone-quota header small { margin-left: auto; color: var(--muted); font-size: 10px }
.phone-quota .usage-label { font-size: 11px }
.phone-training { padding: 11px 12px; display: grid; gap: 8px }
.phone-training > div { display: flex; align-items: center; justify-content: space-between }
.phone-training small { color: var(--green) }
.phone-training span { color: var(--muted); font-size: 11px }
.phone-training b { color: var(--text) }
.phone-training .loss-chart { display: grid; grid-template-rows: 47px 11px; align-items: stretch }
.phone-training .axis-y span, .phone-training .axis-x span { font-size: 9px }
.dock {
  position: absolute; bottom: 25px; left: 13px; right: 13px; border-radius: 36px; padding: 4px;
  display: grid; grid-template-columns: repeat(5,1fr); background: var(--popover);
  box-shadow: inset 0 1px 0 var(--edge), 0 6px 20px var(--shadow);
}
.dock span { min-height: 51px; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 4px; font-weight: 650; font-size: 10px }
.dock span:first-child { background: var(--active); color: var(--link); border-radius: 28px }
.home-indicator { position: absolute; bottom: 7px; height: 4px; width: 116px; left: calc(50% - 58px); border-radius: 10px; background: var(--text) }
.iphone { background: radial-gradient(ellipse at 51% 39%, #424951 0%, #252d36 54%, #111820 100%) }
.iphone .phone { left: 65px; top: 59px }
.hero .phone { left: 1039px; top: 336px; transform: scale(.47); transform-origin: top left }
"""


# Fractal noise breaks up the sky and water. Four silhouettes describe the
# coastal depth, with the most distant ridge almost dissolving into the mist.
WALLPAPER = """
const canvas = document.querySelector('.wallpaper') || document.createElement('canvas');
const light = document.body.classList.contains('light');
const { innerWidth, innerHeight } = window;
canvas.width = 1100;
canvas.height = Math.round(1100 * (canvas.isConnected ? innerHeight / innerWidth : .78));
const ctx = canvas.getContext('2d');
const width = canvas.width, height = canvas.height;
const pixels = ctx.createImageData(width, height);
const mix = (a, b, t) => a + (b - a) * t;
const clamp = x => Math.min(1, Math.max(0, x));
const smooth = x => { const t = clamp(x); return t * t * (3 - 2 * t); };

function hash(x, y) {
  let seed = Math.imul(x, 0x45d9f3b) ^ Math.imul(y, 0x119de1f3);
  seed = Math.imul(seed ^ (seed >>> 16), 0x45d9f3b);
  return ((seed ^ (seed >>> 15)) >>> 0) / 4294967296;
}
function noise(x, y) {
  const a = Math.floor(x), b = Math.floor(y);
  const u = smooth(x - a), v = smooth(y - b);
  return mix(mix(hash(a, b), hash(a + 1, b), u),
             mix(hash(a, b + 1), hash(a + 1, b + 1), u), v);
}
function cloud(x, y) {
  return .58 * noise(x, y) + .28 * noise(x * 2.17, y * 2.17)
         + .14 * noise(x * 4.03, y * 4.03);
}

const sky = light ? [153, 171, 189] : [32, 52, 74];
const horizon = light ? [230, 226, 220] : [118, 122, 136];
const water = light ? [120, 149, 155] : [26, 53, 68];
const terrain = light ? [[165, 179, 181], [126, 151, 158], [96, 126, 135], [68, 98, 110]]
                      : [[93, 106, 121], [67, 84, 102], [46, 65, 81], [25, 43, 54]];
const ridgeShapes = [
  x => .55 - .20 * Math.pow(Math.max(0, 1 - x), 2),
  x => .69 - .36 * Math.pow(x, 3),
  x => .81 - .44 * Math.pow(1 - x, 3.9),
  x => 1.21 - .55 * Math.pow(x, 5),
];
const ridges = Array.from({length: width}, (_, column) => {
  const x = column / (width - 1);
  return ridgeShapes.map((shape, layer) => {
    const offset = 13 + layer * 29;
    const roughness = cloud(15 * x + offset, offset)
      + .24 * noise(61 * x + offset, offset) + .10 * noise(174 * x + offset, offset);
    return shape(x) + (roughness - .68) * (.15 - layer * .012);
  });
});

for (let row = 0; row < height; row++) {
  const y = row / (height - 1);
  const skyFade = smooth(y / .57);
  const waterFade = smooth((y - .49) / .43);
  for (let column = 0; column < width; column++) {
    const x = column / (width - 1);
    const grain = (hash(column + 351, row + 51) - .5) * 3.4;
    const vapor = (cloud(12 + x * 4.3 + y * 1.5, 14 + y * 19) - .49) * 22;
    const glow = Math.exp(-(((x - .53) / .45) ** 2 + ((y - .38) / .36) ** 2));
    const ripple = (noise(15 + x * 7, 36 + y * 218) - .48) * (3 + 9 * waterFade);
    const rock = (cloud(34 + x * 32, 17 + y * 26 + x * 6) - .50) * 17;
    const alpha = ridges[column].map((ridge, layer) => smooth((y - ridge) / (.024 - layer * .006)));
    const index = (row * width + column) * 4;
    for (let channel = 0; channel < 3; channel++) {
      const skyTone = mix(sky[channel], horizon[channel], skyFade) + vapor + glow * 12;
      const seaTone = mix(horizon[channel] - 11, water[channel], waterFade) + ripple
                    + glow * 4 + (cloud(27 + x * 15, 18 + y * 64) - .5) * 9;
      let color = mix(skyTone, seaTone, smooth((y - .49) / .024));
      for (let layer = 0; layer < terrain.length; layer++) {
        const haze = Math.exp(-Math.max(0, y - ridges[column][layer]) * 18);
        const tone = terrain[layer][channel] + rock * (.39 + layer * .18) + haze * (6 - layer);
        color = mix(color, tone, alpha[layer]);
      }
      pixels.data[index + channel] = color + grain;
    }
    pixels.data[index + 3] = 255;
  }
}
ctx.putImageData(pixels, 0, 0);
if (document.querySelector('.phone')) {
  document.body.style.setProperty('--phone-wallpaper', 'url(' + canvas.toDataURL('image/jpeg', .92) + ')');
}
"""


@dataclass(frozen=True)
class Scene:
    kind: str
    theme: str
    width: int
    height: int

    @property
    def filename(self):
        stem = {
            "hero": "hero",
            "desktop": "showcase-desktop",
            "quota": "showcase-codexbar-quota",
            "iphone": "showcase-iphone",
        }[self.kind]
        return f"{stem}-{self.theme}.png"

    @property
    def dimensions(self):
        return self.width * 2, self.height * 2


SCENES = (
    Scene("hero", "dark", 1360, 760), Scene("hero", "light", 1360, 760),
    Scene("desktop", "dark", 1320, 840), Scene("desktop", "light", 1320, 840),
    Scene("quota", "dark", 1320, 840), Scene("quota", "light", 1320, 840),
    Scene("iphone", "dark", 520, 980),
)


def document(scene):
    if scene.kind == "iphone":
        markup = phone()
    else:
        is_quota = scene.kind == "quota"
        is_hero = scene.kind == "hero"
        content = quota_center() if is_quota else overview()
        markup = f"""
          <canvas class="wallpaper" aria-hidden="true"></canvas>
          {menu_bar(is_hero or is_quota)}
          <div class="window">{sidebar(is_quota)}<main class="main">{toolbar()}{content}</main></div>
          {phone() if is_hero else ''}
          {popover(is_hero) if is_hero or is_quota else ''}
        """
    return f"""<!doctype html>
    <html lang="zh-CN"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Research Hub</title><style>{CSS}</style></head>
    <body class="{scene.kind} {scene.theme}">{markup}<script>{WALLPAPER}</script></body></html>
    """


def png_dimensions(path):
    with path.open("rb") as image:
        header = image.read(24)
    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
        raise RuntimeError(f"Chrome did not produce a PNG at {path}")
    return struct.unpack(">II", header[16:24])


def render(scene, directory):
    html = directory / f"{scene.kind}-{scene.theme}.html"
    output = directory / scene.filename
    html.write_text(document(scene), encoding="utf-8")
    result = subprocess.run(
        [str(CHROME), "--headless=new", "--hide-scrollbars", "--force-device-scale-factor=2",
         "--virtual-time-budget=2000", "--force-color-profile=srgb", "--no-first-run",
         "--no-default-browser-check", "--disable-background-networking",
         f"--user-data-dir={directory / 'profile'}", f"--screenshot={output}",
         f"--window-size={scene.width},{scene.height}", html.as_uri()],
        capture_output=True, text=True, timeout=60,
    )
    if result.returncode or not output.exists():
        raise RuntimeError(f"Chrome failed while rendering {scene.filename}:\n{result.stderr}")
    dimensions = png_dimensions(output)
    if dimensions != scene.dimensions:
        raise RuntimeError(f"{scene.filename}: got {dimensions}, expected {scene.dimensions}")


def main():
    if not CHROME.is_file():
        raise SystemExit(f"Google Chrome was not found at {CHROME}")
    with TemporaryDirectory(prefix=".showcases-", dir=ASSETS) as temporary:
        directory = Path(temporary)
        for scene in SCENES:
            render(scene, directory)
        for scene in SCENES:
            (directory / scene.filename).replace(ASSETS / scene.filename)
            width, height = scene.dimensions
            print(f"docs/assets/{scene.filename}  {width} × {height}")


if __name__ == "__main__":
    main()
