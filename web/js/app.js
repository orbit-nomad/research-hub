/* Research Hub — App Boot, Router, Live Agent HUD Strip & Popovers */
import { api, formatRelativeTime } from './api.js';
import { showToast } from './motion.js';
import { initSpotlight } from './spotlight.js';
import { initAssistant } from './assistant.js';
import { renderPaperReader } from './reader.js';
import {
  renderOverview,
  renderPapers,
  renderIdeas,
  renderTelemetry,
  renderDeadlines,
  renderNews,
  renderSettings,
  renderWidgetStudio,
} from './views.js';

const store = window.RHStore;
const viewRoot = document.getElementById('view-root');
const hudStrip = document.getElementById('hud-strip');
const hudPopover = document.getElementById('hud-popover');
const themeBtn = document.getElementById('btn-theme');

const AGENT_MARKS = {
  claude_code: 'CC',
  codex: 'CX',
  antigravity: 'AG',
  deepseek_harness: 'DS',
  gemini: 'GM',
  copilot: 'CP',
  cursor: 'CR',
  openrouter: 'OR',
  kimi: 'KM',
};

function getQuotaDisplayMode() {
  const agents = store.get('agents');
  return store.get('quotaDisplayMode') || (agents && agents.display_mode) || 'used';
}

function windowPercentDisplay(win, mode) {
  const used = Math.max(0, Math.min(100, Number(win.used_pct || 0)));
  const rem = typeof win.remaining_pct === 'number' ? Math.max(0, Math.min(100, win.remaining_pct)) : Math.max(0, 100 - used);
  const val = mode === 'remaining' ? rem : used;
  const pace = typeof win.pace_pct === 'number'
    ? (mode === 'remaining' ? Math.max(0, Math.min(100, 100 - win.pace_pct)) : Math.max(0, Math.min(100, win.pace_pct)))
    : null;
  return { used, val: Math.round(val), pace };
}

function formatPaceLabel(win) {
  if (!win || !win.pace_status) return '';
  if (win.pace_status === 'projected_exhaust') return '预计提前耗尽';
  if (win.pace_status === 'ahead') {
    return typeof win.pace_delta_pct === 'number' ? `快于节奏 +${Math.round(Math.abs(win.pace_delta_pct))}%` : '快于节奏';
  }
  if (win.pace_status === 'behind') {
    return typeof win.pace_delta_pct === 'number' ? `富余 -${Math.round(Math.abs(win.pace_delta_pct))}%` : '节奏充裕';
  }
  return win.pace_status === 'on_track' ? '节奏平稳' : '';
}

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

function makeThemeSvg(mode) {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('fill', 'none');
  svg.setAttribute('stroke', 'currentColor');
  svg.setAttribute('stroke-width', '1.75');
  svg.setAttribute('stroke-linecap', 'round');
  svg.setAttribute('stroke-linejoin', 'round');
  if (mode === 'dark') {
    const p = document.createElementNS(ns, 'path');
    p.setAttribute('d', 'M20.2 14.4A8.5 8.5 0 1 1 9.6 3.8a7 7 0 0 0 10.6 10.6Z');
    svg.appendChild(p);
  } else if (mode === 'light') {
    const c = document.createElementNS(ns, 'circle');
    c.setAttribute('cx', '12');
    c.setAttribute('cy', '12');
    c.setAttribute('r', '4');
    const p = document.createElementNS(ns, 'path');
    p.setAttribute('d', 'M12 2.5v2M12 19.5v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2.5 12h2M19.5 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4');
    svg.append(c, p);
  } else {
    const c = document.createElementNS(ns, 'circle');
    c.setAttribute('cx', '12');
    c.setAttribute('cy', '12');
    c.setAttribute('r', '8.5');
    const half = document.createElementNS(ns, 'path');
    half.setAttribute('d', 'M12 3.5a8.5 8.5 0 0 1 0 17V3.5Z');
    half.setAttribute('fill', 'currentColor');
    half.setAttribute('stroke', 'none');
    svg.append(c, half);
  }
  return svg;
}

function updateThemeButton() {
  if (!themeBtn) return;
  const mode = store.get('theme') || 'system';
  themeBtn.textContent = '';
  themeBtn.appendChild(makeThemeSvg(mode));
  themeBtn.title = `外观：${mode === 'dark' ? '深色' : mode === 'light' ? '浅色' : '跟随系统'}（点击切换）`;
}

async function setTheme(mode) {
  store.set('theme', mode);
  updateThemeButton();
  try {
    await api.put('/api/settings', { appearance: { theme: mode } });
  } catch (_) {}
}

/* Live Agent HUD Strip + Origin-Anchored Popover (agent-hud-open style) */
let popoverAgentId = null;

function closePopover() {
  popoverAgentId = null;
  hudPopover.classList.remove('open');
}

function openPopoverFor(agent, anchorEl) {
  popoverAgentId = agent.agent_id;
  hudPopover.textContent = '';

  const rect = anchorEl.getBoundingClientRect();
  const popW = 300;
  const left = Math.max(12, Math.min(window.innerWidth - popW - 12, rect.left + rect.width / 2 - popW / 2));
  const top = rect.bottom + 8;
  hudPopover.style.left = `${left}px`;
  hudPopover.style.top = `${top}px`;
  hudPopover.style.transformOrigin = `${Math.max(24, Math.min(popW - 24, rect.left + rect.width / 2 - left))}px top`;

  const head = el('div', 'card-head');
  const stCls =
    agent.status === 'ok'
      ? 'badge-ok'
      : agent.status === 'warning'
      ? 'badge-warn'
      : agent.status === 'critical' || agent.status === 'exhausted'
      ? 'badge-crit'
      : '';
  head.append(el('div', 'card-title', agent.name), el('span', `badge ${stCls}`, agent.status));
  hudPopover.appendChild(head);

  if (agent.account_label) {
    hudPopover.appendChild(el('div', 'card-meta', agent.account_label));
  }

  const stack = el('div', 'list-stack');
  stack.style.marginTop = '10px';
  const mode = getQuotaDisplayMode();
  const suffix = mode === 'remaining' ? '剩余' : '已用';
  if (Array.isArray(agent.windows) && agent.windows.length) {
    agent.windows.forEach((w) => {
      const { used, val, pace } = windowPercentDisplay(w, mode);
      const lvl = used >= 90 ? 'crit' : used >= 70 ? 'warn' : 'ok';
      const row = el('div', 'meter-row');
      const mh = el('div', 'meter-head');
      const title = w.label || w.kind;
      mh.append(
        el('span', 'card-meta', `${title}${w.reset_label ? ' · ' + w.reset_label : ''}`),
        el('span', 'mono', `${val}% ${suffix}`),
      );
      const track = el('div', 'meter-track');
      const fill = el('div', `meter-fill ${lvl}`);
      fill.style.width = `${Math.max(0, Math.min(100, val))}%`;
      track.appendChild(fill);
      if (pace !== null) {
        const tick = el('div', 'meter-pace-tick');
        tick.style.left = `${pace}%`;
        tick.title = `当前窗口预期进度 ${Math.round(pace)}%`;
        track.appendChild(tick);
      }
      row.append(mh, track);
      const paceText = formatPaceLabel(w);
      if (paceText) {
        row.appendChild(el('span', `pace-pill ${w.pace_status || ''}`, paceText));
      }
      stack.appendChild(row);
    });
  }
  if (Array.isArray(agent.model_quotas) && agent.model_quotas.length) {
    const chips = el('div', 'model-quota-chips');
    agent.model_quotas.slice(0, 6).forEach((mq) => {
      const chip = el('span', 'model-quota-chip');
      const v = mode === 'remaining'
        ? Math.round(typeof mq.remaining_pct === 'number' ? mq.remaining_pct : Math.max(0, 100 - (mq.used_pct || 0)))
        : Math.round(mq.used_pct || 0);
      chip.append(document.createTextNode(`${mq.model_id} `), el('strong', '', `${v}%`));
      chips.appendChild(chip);
    });
    stack.appendChild(chips);
  }
  const bal = agent.balance || agent.credits;
  if (bal && bal.amount !== undefined && bal.amount !== null) {
    const cur = bal.currency === 'CNY' ? '¥' : bal.currency === 'EUR' ? '€' : '$';
    stack.appendChild(el('div', 'mono', `余额: ${cur}${Number(bal.amount).toFixed(2)}`));
  } else if (!agent.windows || !agent.windows.length) {
    stack.appendChild(el('div', 'card-meta', agent.error || (agent.detected ? '已检测本机 CLI' : '未检测到本地安装')));
  }
  hudPopover.appendChild(stack);

  const foot = el('div', 'card-head');
  foot.style.marginTop = '12px';
  foot.appendChild(el('span', 'card-meta', `路由: ${agent.auth_route || 'none'} · ${formatRelativeTime(agent.checked_at)}`));
  const refBtn = el('button', 'btn btn-sm', '刷新');
  refBtn.type = 'button';
  refBtn.addEventListener('click', async () => {
    await refreshAgents(true);
    closePopover();
  });
  foot.appendChild(refBtn);
  hudPopover.appendChild(foot);

  hudPopover.classList.add('open');
}

function renderHudStrip(data) {
  if (!hudStrip) return;
  hudStrip.textContent = '';
  const mode = getQuotaDisplayMode();
  const items = ((data && data.items) || []).filter((ag) => ag.enabled !== false);
  items.forEach((ag) => {
    const pill = el('button', 'hud-pill' + (ag.exhausted ? ' is-exhausted' : ''));
    pill.type = 'button';
    const dotCls =
      ag.status === 'ok'
        ? 'dot dot-ok'
        : ag.status === 'warning'
        ? 'dot dot-warn'
        : ag.status === 'critical' || ag.status === 'exhausted'
        ? 'dot dot-crit'
        : 'dot';
    const rawPct = typeof ag.primary_used_pct === 'number' ? Math.round(ag.primary_used_pct) : null;
    const displayPct = rawPct !== null ? (mode === 'remaining' ? Math.max(0, 100 - rawPct) : rawPct) : null;
    const fillColor =
      ag.status === 'critical' || ag.status === 'exhausted'
        ? 'var(--sem-crit)'
        : ag.status === 'warning'
        ? 'var(--sem-warn)'
        : ag.status === 'ok'
        ? 'var(--sem-ok)'
        : 'var(--ink-tertiary)';

    pill.append(
      el('span', dotCls),
      el('span', 'hud-mark', ag.short_mark || AGENT_MARKS[ag.agent_id] || ag.agent_id.slice(0, 2)),
    );
    const bar = el('span', 'hud-mini-bar');
    const fill = el('span', 'hud-mini-fill');
    fill.style.width = `${displayPct !== null ? Math.max(4, Math.min(100, displayPct)) : ag.detected ? 20 : 0}%`;
    fill.style.background = fillColor;
    bar.appendChild(fill);
    pill.appendChild(bar);
    const bal = ag.balance || ag.credits;
    const label =
      displayPct !== null
        ? `${displayPct}%`
        : bal && bal.amount !== undefined && bal.amount !== null
        ? `${bal.currency === 'CNY' ? '¥' : '$'}${Number(bal.amount).toFixed(1)}`
        : '—';
    pill.appendChild(el('span', 'hud-pct', label));
    pill.title = `${ag.name}${ag.plan_type ? ' (' + ag.plan_type + ')' : ''}`;

    pill.addEventListener('click', (e) => {
      e.stopPropagation();
      if (popoverAgentId === ag.agent_id) closePopover();
      else openPopoverFor(ag, pill);
    });
    hudStrip.appendChild(pill);
  });
}

async function refreshAgents(force = false) {
  try {
    const data = force ? await api.post('/api/agents/refresh', {}) : await api.get('/api/agents');
    store.set('agents', data);
    renderHudStrip(data);
    assistant.refreshIfOpen();
    if (force) showToast('AI Agent 额度检测已刷新', 'ok', 2000);
  } catch (err) {
    if (force) showToast(`额度刷新失败：${err.message}`, 'warn');
  }
}

/* Initialize Assistant & Spotlight */
const assistant = initAssistant({ onRefreshAgents: refreshAgents });

initSpotlight({
  onAction(action) {
    if (action === 'toggle_theme') {
      const next = store.cycleTheme();
      setTheme(next);
      showToast(`外观已切换为：${next}`, 'ok', 1800);
    } else if (action === 'detect_quotas') {
      refreshAgents(true);
    } else if (action === 'refresh_radar') {
      api
        .post('/api/papers/refresh', {})
        .then(() => showToast('已触发每日论文雷达刷新', 'ok'))
        .catch((e) => showToast(e.message, 'warn'));
    } else if (action === 'open_assistant') {
      assistant.open('chat');
    } else if (action === 'open_widget_setup') {
      window.location.hash = '#/settings/widget';
    } else if (action === 'sync_zotero') {
      window.location.hash = '#/settings';
    }
  },
});

/* Hash Router */
function highlightNav(key) {
  document.querySelectorAll('[data-nav]').forEach((node) => {
    node.classList.toggle('active', node.dataset.nav === key);
  });
}

async function route() {
  closePopover();
  const raw = (window.location.hash || '#/overview').replace(/^#/, '');
  const [pathPart, queryPart] = raw.split('?');
  const segments = pathPart.split('/').filter(Boolean);
  const head = segments[0] || 'overview';

  if (head === 'assistant') {
    const qs = new URLSearchParams(queryPart || '');
    assistant.open(qs.get('panel') || 'chat');
    window.location.hash = '#/overview';
    return;
  }

  if (head === 'papers' && segments[1]) {
    highlightNav('papers');
    await renderPaperReader(viewRoot, decodeURIComponent(segments[1]), {
      onAskPaper: (paper) => assistant.openWithPaper(paper),
    });
  } else if (head === 'papers') {
    highlightNav('papers');
    await renderPapers(viewRoot);
  } else if (head === 'ideas') {
    highlightNav('ideas');
    await renderIdeas(viewRoot, segments[1] || null);
  } else if (head === 'telemetry') {
    highlightNav('telemetry');
    await renderTelemetry(viewRoot);
  } else if (head === 'deadlines') {
    highlightNav('deadlines');
    await renderDeadlines(viewRoot);
  } else if (head === 'news') {
    highlightNav('news');
    await renderNews(viewRoot);
  } else if (head === 'settings' && segments[1] === 'widget') {
    highlightNav('widget');
    await renderWidgetStudio(viewRoot);
  } else if (head === 'settings') {
    highlightNav('settings');
    await renderSettings(viewRoot, { onThemeChange: setTheme });
  } else {
    highlightNav('overview');
    await renderOverview(viewRoot, {
      onRefreshAgents: refreshAgents,
      onOpenAssistant: (p) => assistant.open(p),
    });
  }
}

/* Global bindings */
document.addEventListener('click', (e) => {
  if (popoverAgentId && !hudPopover.contains(e.target)) closePopover();
});
document.getElementById('brand-home')?.addEventListener('click', () => {
  window.location.hash = '#/overview';
});
themeBtn?.addEventListener('click', () => {
  const next = store.cycleTheme();
  setTheme(next);
  showToast(`外观：${next === 'dark' ? '深色' : next === 'light' ? '浅色' : '跟随系统'}`, 'neutral', 1600);
});

window.addEventListener('hashchange', route);
window.addEventListener('online', () => {
  store.set('online', true);
  showToast('网络已恢复', 'ok', 1800);
});
window.addEventListener('offline', () => {
  store.set('online', false);
  showToast('已切换为离线缓存模式', 'warn', 2400);
});

// Service Worker registration for Standalone PWA
if ('serviceWorker' in navigator) {
  navigator.serviceWorker.register('/sw.js').catch(() => {});
}

// Visibility-aware periodic HUD polling (30s)
setInterval(() => {
  if (!document.hidden) refreshAgents(false);
}, 30000);

// Boot
updateThemeButton();
refreshAgents(false);
route();
