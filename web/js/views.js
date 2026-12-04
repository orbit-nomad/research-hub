/* Research Hub — All Workbench Views (Overview Bento, Papers, Ideas, Telemetry, Deadlines, News, Settings & Widget Studio) */
import { api, formatRelativeTime, formatCountdown } from './api.js';
import { showToast } from './motion.js';
import { renderMarkdownSafe, renderMathIn } from './reader.js';

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

function sourceBadge(src) {
  if (!src) return el('span', 'badge', 'seed');
  const mode = src.source_mode || 'seed';
  const cls = mode === 'live' ? 'badge badge-ok' : mode === 'cached' ? 'badge badge-warn' : 'badge';
  const b = el('span', cls + (src.stale ? ' badge-stale' : ''), mode.toUpperCase());
  const tip = [
    src.updated_at ? `更新: ${formatRelativeTime(src.updated_at)}` : '',
    src.last_error ? `错误: ${src.last_error}` : '',
  ]
    .filter(Boolean)
    .join(' · ');
  if (tip) b.title = tip;
  return b;
}

function urgencyBadge(u, secs) {
  const cls =
    u === 'critical' ? 'badge badge-crit mono' : u === 'warning' ? 'badge badge-warn mono' : 'badge mono';
  return el('span', cls, formatCountdown(secs));
}

function formatLocalTime(iso) {
  if (!iso) return 'TBD';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  try {
    return new Intl.DateTimeFormat('zh-CN', {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
    }).format(d);
  } catch (_) {
    return iso;
  }
}

function buildSparklineSVG(points) {
  const svgNS = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(svgNS, 'svg');
  svg.setAttribute('viewBox', '0 0 240 54');
  svg.setAttribute('class', 'sparkline');
  if (!points || points.length < 2) {
    const line = document.createElementNS(svgNS, 'line');
    line.setAttribute('x1', '0');
    line.setAttribute('y1', '27');
    line.setAttribute('x2', '240');
    line.setAttribute('y2', '27');
    line.setAttribute('stroke', 'currentColor');
    line.setAttribute('stroke-opacity', '0.2');
    svg.appendChild(line);
    return svg;
  }
  const vals = points.map((p) => Number(p[1]));
  const min = Math.min(...vals);
  const max = Math.max(...vals);
  const span = max - min || 1;
  const coords = vals.map((v, idx) => {
    const x = (idx / (vals.length - 1)) * 236 + 2;
    const y = 48 - ((v - min) / span) * 40;
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });
  const poly = document.createElementNS(svgNS, 'polyline');
  poly.setAttribute('fill', 'none');
  poly.setAttribute('stroke', 'currentColor');
  poly.setAttribute('stroke-width', '1.8');
  poly.setAttribute('stroke-linecap', 'round');
  poly.setAttribute('stroke-linejoin', 'round');
  poly.setAttribute('points', coords.join(' '));
  svg.appendChild(poly);
  return svg;
}

function makeSvgIcon(pathD, size = 14) {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('width', String(size));
  svg.setAttribute('height', String(size));
  svg.setAttribute('fill', 'none');
  svg.setAttribute('stroke', 'currentColor');
  svg.setAttribute('stroke-width', '2');
  svg.setAttribute('stroke-linecap', 'round');
  svg.setAttribute('stroke-linejoin', 'round');
  const p = document.createElementNS(ns, 'path');
  p.setAttribute('d', pathD);
  svg.appendChild(p);
  return svg;
}

const ICON_PATHS = {
  spark: 'M12 3c.9 4.5 4.5 8.1 9 9-4.5.9-8.1 4.5-9 9-.9-4.5-4.5-8.1-9-9 4.5-.9 8.1-4.5 9-9Z',
  cpu: 'M9 3v2M15 3v2M9 19v2M15 19v2M3 9h2M3 15h2M19 9h2M19 15h2M7 7h10v10H7z',
  pulse: 'M3 12h4l3-7 4 14 3-7h4',
  calendar: 'M8 3v3M16 3v3M4 9h16M5 5h14a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1Z',
  book: 'M5 4h10l4 4v12a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1ZM14 4v5h5M8 13h8M8 17h5',
  bulb: 'M9 18h6M10 21h4M12 3a6 6 0 0 0-3.8 10.6c.7.6 1.3 1.4 1.5 2.4h4.6c.2-1 .8-1.8 1.5-2.4A6 6 0 0 0 12 3Z',
  news: 'M4 6h16M4 12h10M4 18h14',
  sliders: 'M4 7h10M18 7h2M14 5v4M4 17h6M14 17h6M10 15v4',
  archive: 'M3 7h18v3H3zM5 10v9a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-9M10 14h4',
  shield: 'M12 3l7 3v5c0 4.5-3 8.2-7 10-4-1.8-7-5.5-7-10V6l7-3Z',
  phone: 'M7 3h10a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2ZM10 18h4',
};

export function makeIconBadge(name, tone = 'sky', small = false) {
  const wrap = el('span', `ico-badge${small ? ' sm' : ''} ico-${tone}`);
  wrap.appendChild(makeSvgIcon(ICON_PATHS[name] || ICON_PATHS.spark, small ? 12 : 14));
  return wrap;
}

function makeTitleWithIcon(tag, iconName, tone, text) {
  const h = el(tag, 'card-title');
  h.append(makeIconBadge(iconName, tone, true), document.createTextNode(text));
  return h;
}

/**
 * macOS / iOS Liquid Glass Popover Picker (replaces raw browser <select>)
 */
export function createGlassPicker({ options, value, onChange, full = false, openUp = false }) {
  let current = value;
  const wrap = el('div', 'glass-picker' + (full ? ' full' : '') + (openUp ? ' open-up' : ''));
  const trigger = el('button', 'picker-trigger');
  trigger.type = 'button';
  trigger.setAttribute('aria-haspopup', 'listbox');
  trigger.setAttribute('aria-expanded', 'false');

  const labelSpan = el('span', 'truncate-1');
  const chevron = makeSvgIcon('m6 9 6 6 6-6', 14);
  trigger.append(labelSpan, chevron);

  const menu = el('div', 'picker-menu');
  menu.setAttribute('role', 'listbox');

  const close = () => {
    wrap.classList.remove('open');
    trigger.setAttribute('aria-expanded', 'false');
  };

  function syncUI() {
    const activeOpt = options.find((o) => o.value === current) || options[0];
    labelSpan.textContent = activeOpt ? activeOpt.label : '';
    menu.querySelectorAll('.picker-option').forEach((btn) => {
      const sel = btn.dataset.val === current;
      btn.classList.toggle('selected', sel);
      btn.setAttribute('aria-selected', String(sel));
    });
  }

  options.forEach((opt) => {
    const item = el('button', 'picker-option');
    item.type = 'button';
    item.dataset.val = opt.value;
    item.setAttribute('role', 'option');
    const copy = el('span', 'picker-option-copy');
    copy.appendChild(el('span', '', opt.label));
    if (opt.desc) copy.appendChild(el('span', 'picker-option-sub', opt.desc));
    const check = makeSvgIcon('M5 13l4 4L19 7', 14);
    check.classList.add('picker-check');
    item.append(copy, check);
    item.addEventListener('click', (e) => {
      e.stopPropagation();
      current = opt.value;
      syncUI();
      close();
      onChange && onChange(current);
    });
    menu.appendChild(item);
  });

  trigger.addEventListener('click', (e) => {
    e.stopPropagation();
    const opening = !wrap.classList.contains('open');
    document.querySelectorAll('.glass-picker.open').forEach((other) => {
      if (other !== wrap) other.classList.remove('open');
    });
    wrap.classList.toggle('open', opening);
    trigger.setAttribute('aria-expanded', String(opening));
  });

  document.addEventListener('click', (e) => {
    if (wrap.classList.contains('open') && !wrap.contains(e.target)) close();
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && wrap.classList.contains('open')) close();
  });

  syncUI();
  wrap.append(trigger, menu);
  return {
    el: wrap,
    getValue: () => current,
    setValue(v) {
      current = v;
      syncUI();
    },
  };
}

function makeAgentEmblem(agentId) {
  const toneMap = {
    claude_code: 'tone-claude',
    codex: 'tone-codex',
    gemini: 'tone-gemini',
    antigravity: 'tone-antigravity',
    deepseek_harness: 'tone-deepseek',
    copilot: 'tone-copilot',
    cursor: 'tone-cursor',
    openrouter: 'tone-openrouter',
    kimi: 'tone-kimi',
  };
  const tone = toneMap[agentId] || 'tone-deepseek';
  const wrap = el('span', `agent-emblem ${tone}`);
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('fill', 'none');
  svg.setAttribute('stroke', 'currentColor');
  svg.setAttribute('stroke-width', '1.8');
  svg.setAttribute('stroke-linecap', 'round');
  svg.setAttribute('stroke-linejoin', 'round');
  const p = document.createElementNS(ns, 'path');
  if (agentId === 'claude_code') {
    p.setAttribute('d', 'M12 3v18M4.2 7.5l15.6 9M19.8 7.5l-15.6 9');
  } else if (agentId === 'codex') {
    p.setAttribute('d', 'M12 3 19.5 7.3v9.4L12 21l-7.5-4.3V7.3L12 3Zm0 5.2v7.6M8.5 10l7 4');
  } else if (agentId === 'gemini') {
    p.setAttribute('d', 'M12 2.8c.9 5 4.2 8.3 9.2 9.2-5 .9-8.3 4.2-9.2 9.2-.9-5-4.2-8.3-9.2-9.2 5-.9 8.3-4.2 9.2-9.2Z');
  } else if (agentId === 'antigravity') {
    p.setAttribute('d', 'M12 4 19 19H5L12 4Zm0 6.5 2.8 5.5H9.2L12 10.5Z');
  } else if (agentId === 'copilot') {
    p.setAttribute('d', 'M8 9 4 12l4 3M16 9l4 3-4 3M13.5 6l-3 12');
  } else if (agentId === 'cursor') {
    p.setAttribute('d', 'M5 4l14 6-6.5 2.2L10 19 5 4Z');
  } else if (agentId === 'openrouter') {
    p.setAttribute('d', 'M6 12h12M14 7l5 5-5 5M6 7v10');
  } else if (agentId === 'kimi') {
    p.setAttribute('d', 'M19 14.5A7.5 7.5 0 1 1 9.5 5a6 6 0 0 0 9.5 9.5Z');
  } else {
    p.setAttribute('d', 'M4 14.5c2.2-5 5.2-7.5 8-7.5 3.2 0 5.5 2.4 8 5.2-2.2 3.4-5 5.3-8.4 5.3-2.9 0-5.4-1-7.6-3Z');
  }
  svg.appendChild(p);
  wrap.appendChild(svg);
  return wrap;
}

function agentStatusLabel(ag) {
  if (ag.status === 'ok') return '在线';
  if (ag.status === 'warning') return '偏高';
  if (ag.status === 'critical') return '告急';
  if (ag.status === 'exhausted') return '已耗尽';
  if (ag.auth_route === 'relay') return '中转接入';
  if (ag.auth_route === 'api') return 'API 接入';
  if (ag.auth_route === 'account') return '账号已连';
  return ag.detected ? '本地就绪' : '未安装';
}

/* ============================================================================
 * 1. OVERVIEW BENTO COCKPIT
 * ==========================================================================*/
export async function renderOverview(root, { onRefreshAgents, onOpenAssistant }) {
  root.textContent = '';
  let data;
  try {
    data = await api.get('/api/overview');
    window.RHStore.set('overview', data);
  } catch (err) {
    root.appendChild(el('div', 'card glass-card', `加载总览失败：${err.message}`));
    return;
  }

  // Update left rail badges
  const pc = document.getElementById('nav-count-papers');
  const ic = document.getElementById('nav-count-ideas');
  if (pc && data.papers) pc.textContent = String(data.papers.length);
  if (ic && data.ideas) ic.textContent = String(data.ideas.length);

  const grid = el('div', 'bento-grid');

  // Card 1 (span-12): Multi-AI CodexBar Real-Time Quota HUD Bento (Soft Sky-Blue Hero Glass)
  const agCard = el('section', 'card glass-card glass-tint-blue span-12');
  const agHead = el('div', 'card-head');
  const agHeadLeft = el('div', 'chip-row');
  agHeadLeft.append(
    makeTitleWithIcon('h2', 'spark', 'sky', '多 AI 实时额度 (CodexBar HUD)'),
    sourceBadge(data.sources && data.sources.agents),
  );
  const agHeadRight = el('div', 'header-actions');
  const currentMode = window.RHStore.get('quotaDisplayMode') || 'used';
  const btnMode = el('button', 'btn btn-sm', currentMode === 'remaining' ? '显示：剩余 %' : '显示：已用 %');
  btnMode.type = 'button';
  btnMode.addEventListener('click', async () => {
    const next = (window.RHStore.get('quotaDisplayMode') || 'used') === 'used' ? 'remaining' : 'used';
    window.RHStore.set('quotaDisplayMode', next);
    await api.put('/api/settings', { quota: { display_mode: next } }).catch(() => {});
    await onRefreshAgents(false);
    renderOverview(root, { onRefreshAgents, onOpenAssistant });
  });
  const btnDetect = el('button', 'btn btn-sm', '检测额度');
  btnDetect.type = 'button';
  btnDetect.addEventListener('click', async () => {
    await onRefreshAgents(true);
    renderOverview(root, { onRefreshAgents, onOpenAssistant });
  });
  const btnCollab = el('button', 'btn btn-sm btn-primary', '多 Agent 协作');
  btnCollab.type = 'button';
  btnCollab.addEventListener('click', () => onOpenAssistant('collab'));
  agHeadRight.append(btnMode, btnDetect, btnCollab);
  agHead.append(agHeadLeft, agHeadRight);
  agCard.appendChild(agHead);

  const agGrid = el('div', 'quota-bento-grid');
  (data.agents || []).filter((ag) => ag.enabled !== false).forEach((ag) => {
    const box = el('div', 'list-item clickable');
    box.addEventListener('click', () => onOpenAssistant('quota'));
    const top = el('div', 'card-head');
    top.style.gap = '6px';
    const idWrap = el('div');
    idWrap.style.display = 'flex';
    idWrap.style.alignItems = 'center';
    idWrap.style.gap = '8px';
    idWrap.style.minWidth = '0';
    idWrap.append(makeAgentEmblem(ag.agent_id), el('span', 'agent-card-name', ag.name));
    const stCls =
      ag.status === 'ok'
        ? 'badge-ok'
        : ag.status === 'warning'
        ? 'badge-warn'
        : ag.status === 'critical' || ag.status === 'exhausted'
        ? 'badge-crit'
        : ag.detected
        ? 'badge-strong'
        : '';
    top.append(idWrap, el('span', `badge ${stCls}`, agentStatusLabel(ag)));
    box.appendChild(top);

    const firstWin = Array.isArray(ag.windows) && ag.windows.length ? ag.windows[0] : null;
    const rawPct = typeof ag.primary_used_pct === 'number' ? Math.round(ag.primary_used_pct) : null;
    const bal = ag.balance || ag.credits;
    if (rawPct !== null) {
      const displayPct = currentMode === 'remaining' ? Math.max(0, 100 - rawPct) : rawPct;
      const suffix = currentMode === 'remaining' ? '剩余' : '已用';
      const lvl = rawPct >= 90 ? 'crit' : rawPct >= 70 ? 'warn' : 'ok';
      const mh = el('div', 'meter-head');
      mh.append(
        el('span', 'card-meta truncate-1', (firstWin && (firstWin.label || firstWin.kind)) || ag.account_label || ag.auth_route || 'local'),
        el('span', 'mono', `${displayPct}% ${suffix}`),
      );
      const track = el('div', 'meter-track');
      const fill = el('div', `meter-fill ${lvl}`);
      fill.style.width = `${Math.max(0, Math.min(100, displayPct))}%`;
      track.appendChild(fill);
      if (firstWin && typeof firstWin.pace_pct === 'number') {
        const pace = currentMode === 'remaining' ? Math.max(0, Math.min(100, 100 - firstWin.pace_pct)) : Math.max(0, Math.min(100, firstWin.pace_pct));
        const tick = el('div', 'meter-pace-tick');
        tick.style.left = `${pace}%`;
        track.appendChild(tick);
      }
      box.append(mh, track);
    } else if (bal && bal.amount !== undefined && bal.amount !== null) {
      const cur = bal.currency === 'CNY' ? '¥' : bal.currency === 'EUR' ? '€' : '$';
      box.appendChild(el('div', 'mono', `${cur}${Number(bal.amount).toFixed(2)}`));
    } else {
      const routeHint =
        ag.account_label ||
        (ag.auth_route === 'relay'
          ? 'Relay'
          : ag.auth_route === 'api'
          ? 'Official API'
          : ag.detected
          ? 'Local CLI'
          : '未安装');
      const mh = el('div', 'meter-head');
      mh.append(el('span', 'card-meta truncate-1', routeHint), el('span', 'mono card-meta', ag.auth_route || '—'));
      const track = el('div', 'meter-track');
      const fill = el('div', 'meter-fill');
      fill.style.width = ag.detected ? '16%' : '0%';
      fill.style.opacity = '0.32';
      track.appendChild(fill);
      box.append(mh, track);
    }
    agGrid.appendChild(box);
  });
  agCard.appendChild(agGrid);
  grid.appendChild(agCard);

  // Card 2 (span-7): GPU & Active Training Runs
  const gpuCard = el('section', 'card glass-card span-7');
  const gpuHead = el('div', 'card-head');
  const gLeft = el('div', 'chip-row');
  gLeft.append(
    makeTitleWithIcon('h2', 'pulse', 'emerald', '实验 & GPU'),
    sourceBadge(data.sources && data.sources.gpu),
  );
  if (data.gpu && data.gpu.is_demo) gLeft.append(el('span', 'badge', 'Demo'));
  gpuHead.append(gLeft, Object.assign(el('a', 'btn btn-sm btn-ghost', '全部 →'), { href: '#/telemetry' }));
  gpuCard.appendChild(gpuHead);

  const g = data.gpu || {};
  const kpiRow = el('div', 'chip-row');
  kpiRow.append(
    el('span', 'badge mono', `在线节点 ${g.nodes_online || 0}`),
    el('span', 'badge mono', `GPU ${g.gpus_busy || 0}/${g.gpus_total || 0} 繁忙`),
    el('span', 'badge mono', `平均算力 ${Math.round(g.avg_util_pct || 0)}%`),
    el('span', `badge mono ${(g.hottest_c || 0) >= 85 ? 'badge-crit' : (g.hottest_c || 0) >= 78 ? 'badge-warn' : ''}`, `最高温 ${Math.round(g.hottest_c || 0)}°C`),
  );
  gpuCard.appendChild(kpiRow);

  const runList = el('div', 'list-stack');
  (data.runs || []).slice(0, 3).forEach((run) => {
    const item = el('div', 'list-item clickable');
    const rTop = el('div', 'card-head');
    rTop.append(
      el('span', 'card-title', run.name || run.run_key),
      el('span', `badge ${run.status === 'running' ? 'badge-ok' : ''}`, run.status),
    );
    const sum = run.summary || {};
    const firstKey = Object.keys(sum)[0];
    const metricText = firstKey
      ? `${firstKey}: ${Number(sum[firstKey].value).toFixed(4)} @ step ${sum[firstKey].step}`
      : '等待指标上报';
    item.append(rTop, el('div', 'card-meta mono', `${run.node_id || 'local'} · ${metricText}`));
    item.addEventListener('click', () => {
      window.location.hash = '#/telemetry';
    });
    runList.appendChild(item);
  });
  if (!runList.childNodes.length) {
    runList.appendChild(el('div', 'card-meta', '暂无进行中的训练实验'));
  }
  gpuCard.appendChild(runList);

  // Balanced Cluster Health & Live Loss Sparkline Strip (Soft Ice-Blue Accent)
  const miniGrid = el('div', 'gpu-mini-grid');
  const utilCell = el('div', 'gpu-mini-cell list-item tint-blue');
  const utilPct = Math.max(0, Math.min(100, Math.round(g.avg_util_pct || 0)));
  const uHead = el('div', 'meter-head');
  uHead.append(el('span', 'card-meta', '平均算力'), el('span', 'mono', `${utilPct}%`));
  const uTrack = el('div', 'meter-track');
  const uFill = el('div', `meter-fill ${utilPct >= 92 ? 'warn' : 'ok'}`);
  uFill.style.width = `${utilPct}%`;
  uTrack.appendChild(uFill);
  const tHead = el('div', 'meter-head');
  const tempC = Math.round(g.hottest_c || 0);
  tHead.append(el('span', 'card-meta', '最高温度'), el('span', 'mono', `${tempC}°C`));
  const tTrack = el('div', 'meter-track');
  const tFill = el('div', `meter-fill ${tempC >= 85 ? 'crit' : tempC >= 78 ? 'warn' : 'ok'}`);
  tFill.style.width = `${Math.min(100, tempC)}%`;
  tTrack.appendChild(tFill);
  utilCell.append(uHead, uTrack, tHead, tTrack);

  const sparkCell = el('div', 'gpu-mini-cell');
  const firstRun = (data.runs || [])[0];
  sparkCell.appendChild(
    el('div', 'card-meta mono', firstRun ? `${firstRun.name || firstRun.run_key} · Loss 曲线` : '实验趋势'),
  );
  const sparkMount = el('div');
  sparkCell.appendChild(sparkMount);
  if (firstRun && firstRun.id) {
    api
      .get(`/api/telemetry/runs/${encodeURIComponent(firstRun.id)}/metrics?max_points=60`)
      .then((mRes) => {
        const s0 = mRes && mRes.series && mRes.series[0];
        if (s0 && s0.points && s0.points.length) {
          sparkMount.appendChild(buildSparklineSVG(s0.points));
        }
      })
      .catch(() => {});
  }
  miniGrid.append(utilCell, sparkCell);
  gpuCard.appendChild(miniGrid);
  grid.appendChild(gpuCard);

  // Card 3 (span-5): Upcoming CCF A Deadlines
  const ddlCard = el('section', 'card glass-card span-5');
  const ddlHead = el('div', 'card-head');
  const dLeft = el('div', 'chip-row');
  dLeft.append(makeTitleWithIcon('h2', 'calendar', 'rose', 'CCF A 截稿'), sourceBadge(data.sources && data.sources.deadlines));
  ddlHead.append(dLeft, Object.assign(el('a', 'btn btn-sm btn-ghost', '全部 →'), { href: '#/deadlines' }));
  ddlCard.appendChild(ddlHead);

  const ddlList = el('div', 'list-stack');
  (data.deadlines || []).slice(0, 4).forEach((d) => {
    const item = el('div', 'list-item clickable');
    const top = el('div', 'card-head');
    top.append(
      el('span', 'card-title truncate-1', `${d.conf_title} ${d.year}`),
      urgencyBadge(d.urgency, d.seconds_left),
    );
    const subParts = [`${formatLocalTime(d.deadline_utc)} (${d.original_timezone})`];
    if (d.round_label) subParts.push(d.round_label);
    const sub = el('div', 'card-meta mono truncate-1', subParts.join(' · '));
    item.append(top, sub);
    item.addEventListener('click', () => {
      window.location.hash = '#/deadlines';
    });
    ddlList.appendChild(item);
  });
  ddlCard.appendChild(ddlList);
  grid.appendChild(ddlCard);

  // Card 4 (span-7): Today's Top Venue Paper Radar
  const papCard = el('section', 'card glass-card span-7');
  const papHead = el('div', 'card-head');
  const pLeft = el('div', 'chip-row');
  pLeft.append(makeTitleWithIcon('h2', 'book', 'indigo', '论文雷达'), sourceBadge(data.sources && data.sources.radar));
  papHead.append(pLeft, Object.assign(el('a', 'btn btn-sm btn-ghost', '全部 →'), { href: '#/papers' }));
  papCard.appendChild(papHead);

  const papList = el('div', 'list-stack');
  (data.papers || []).slice(0, 5).forEach((p) => {
    const item = el('div', 'list-item clickable');
    const top = el('div', 'card-head');
    top.append(el('span', 'badge badge-strong', `${p.venue} ${p.venue_year} · ${(p.distinction || '').toUpperCase()}`));
    if (p.reading_status === 'ready') {
      top.append(el('span', 'badge badge-ok', '精读就绪'));
    }
    const title = el('div', '', p.title);
    title.style.fontWeight = '500';
    item.append(top, title, el('div', 'card-meta mono', `arXiv:${p.id} · ${(p.topics || []).join(', ')}`));
    item.addEventListener('click', () => {
      window.location.hash = `#/papers/${encodeURIComponent(p.id)}`;
    });
    papList.appendChild(item);
  });
  papCard.appendChild(papList);
  grid.appendChild(papCard);

  // Card 5 (span-5): Latest Idea Bank + Tech News
  const rightStack = el('div', 'span-5 list-stack');

  const ideaCard = el('section', 'card glass-card');
  const iHead = el('div', 'card-head');
  iHead.append(makeTitleWithIcon('h2', 'bulb', 'amber', 'Idea Bank'), Object.assign(el('a', 'btn btn-sm btn-ghost', '全部 →'), { href: '#/ideas' }));
  ideaCard.appendChild(iHead);
  (data.ideas || []).slice(0, 3).forEach((idea) => {
    const item = el('div', 'list-item clickable');
    const top = el('div', 'card-head');
    top.append(el('span', '', idea.title), el('span', 'badge', idea.status));
    item.append(top, el('div', 'card-meta', `${idea.venue ? idea.venue + ' · ' : ''}rev ${idea.revision} · ${formatRelativeTime(idea.updated_at)}`));
    item.addEventListener('click', () => {
      window.location.hash = `#/ideas/${idea.id}`;
    });
    ideaCard.appendChild(item);
  });

  const newsCard = el('section', 'card glass-card');
  const nHead = el('div', 'card-head');
  const nLeft = el('div', 'chip-row');
  nLeft.append(makeTitleWithIcon('h2', 'news', 'violet', '科技快讯'), sourceBadge(data.sources && data.sources.news));
  nHead.append(nLeft, Object.assign(el('a', 'btn btn-sm btn-ghost', '全部 →'), { href: '#/news' }));
  newsCard.appendChild(nHead);
  (data.news || []).slice(0, 4).forEach((nw) => {
    const a = el('a', 'list-item clickable');
    a.href = nw.url;
    a.target = '_blank';
    a.rel = 'noopener noreferrer';
    a.append(
      el('div', '', nw.title),
      el('div', 'card-meta', `${nw.source_label || nw.source} · ${formatRelativeTime(nw.published_at)}`),
    );
    newsCard.appendChild(a);
  });

  rightStack.append(ideaCard, newsCard);
  grid.appendChild(rightStack);
  root.appendChild(grid);
}

/* ============================================================================
 * 2. PAPER RADAR LIST
 * ==========================================================================*/
export async function renderPapers(root) {
  let activeVenue = '';
  let activeDist = '';
  let searchText = '';

  const filterCard = el('div', 'card glass-card glass-tint-blue');
  const topBar = el('div', 'view-toolbar');
  const venueRow = el('div', 'chip-row');
  const venues = ['', 'CVPR', 'ICCV', 'ICLR', 'ICML', 'NeurIPS', 'AAAI', 'ACL', 'ACM MM'];
  venues.forEach((v) => {
    const c = el('button', 'chip' + (v === '' ? ' active' : ''), v || '全部顶会');
    c.type = 'button';
    c.addEventListener('click', () => {
      activeVenue = v;
      venueRow.querySelectorAll('.chip').forEach((x) => x.classList.remove('active'));
      c.classList.add('active');
      load();
    });
    venueRow.appendChild(c);
  });

  const hRight = el('div', 'header-actions');
  const badgeSlot = el('span');
  const refreshBtn = el('button', 'btn btn-sm btn-primary', '抓取雷达');
  refreshBtn.type = 'button';
  refreshBtn.addEventListener('click', async () => {
    refreshBtn.disabled = true;
    try {
      await api.post('/api/papers/refresh', {});
      showToast('已启动后台论文雷达刷新', 'ok', 2800);
      setTimeout(load, 1500);
    } catch (e) {
      showToast(e.message, 'warn');
    } finally {
      refreshBtn.disabled = false;
    }
  });
  hRight.append(badgeSlot, refreshBtn);
  topBar.append(venueRow, hRight);

  const subBar = el('div', 'view-toolbar');
  const distRow = el('div', 'chip-row');
  [
    ['', '全部级别'],
    ['oral', 'Oral'],
    ['spotlight', 'Spotlight'],
    ['highlight', 'Highlight'],
    ['award', 'Award'],
  ].forEach(([val, lbl]) => {
    const c = el('button', 'chip' + (val === '' ? ' active' : ''), lbl);
    c.type = 'button';
    c.addEventListener('click', () => {
      activeDist = val;
      distRow.querySelectorAll('.chip').forEach((x) => x.classList.remove('active'));
      c.classList.add('active');
      load();
    });
    distRow.appendChild(c);
  });

  const searchInput = Object.assign(document.createElement('input'), {
    className: 'input',
    type: 'search',
    style: 'max-width:300px;height:31px;padding:4px 11px;',
    placeholder: '筛选标题、作者或 arXiv…',
  });
  let tmr = null;
  searchInput.addEventListener('input', () => {
    clearTimeout(tmr);
    tmr = setTimeout(() => {
      searchText = searchInput.value.trim();
      load();
    }, 140);
  });
  subBar.append(distRow, searchInput);
  filterCard.append(topBar, subBar);

  const listWrap = el('div', 'editorial-grid');

  root.textContent = '';
  root.append(filterCard, listWrap);

  async function load() {
    const qs = new URLSearchParams({ limit: '60' });
    if (activeVenue) qs.set('venue', activeVenue);
    if (activeDist) qs.set('distinction', activeDist);
    if (searchText) qs.set('q', searchText);
    try {
      const res = await api.get(`/api/papers?${qs.toString()}`);
      badgeSlot.textContent = '';
      badgeSlot.appendChild(sourceBadge(res));
      listWrap.textContent = '';
      const items = res.items || [];
      if (!items.length) {
        listWrap.appendChild(el('div', 'card glass-card', '暂无符合条件的论文'));
        return;
      }
      items.forEach((p) => {
        const isFeatured = p.reading_status === 'ready' || Boolean(p.distinction_detail);
        const card = el('article', 'card glass-card clickable' + (isFeatured ? ' glass-tint-ice' : ''));
        card.style.cursor = 'pointer';
        const top = el('div', 'card-head');
        const leftTags = el('div', 'chip-row');
        leftTags.append(
          el('span', 'badge badge-strong', `${p.venue} ${p.venue_year} · ${(p.distinction || '').toUpperCase()}`),
          el('span', 'badge mono', `arXiv:${p.id}`),
        );
        if (p.distinction_detail) leftTags.append(el('span', 'badge badge-ok', p.distinction_detail));
        top.append(leftTags);
        if (p.reading_status === 'ready') {
          top.append(el('span', 'badge badge-ok', '精读就绪'));
        }
        const title = el('h3', 'card-title', p.title);
        title.style.fontSize = '15px';
        title.style.lineHeight = '1.38';
        const meta = el('div', 'card-meta', `${(p.authors || []).slice(0, 5).join(', ')}${(p.authors || []).length > 5 ? ' et al.' : ''}`);
        const foot = el('div', 'card-head card-foot');
        const topics = el('div', 'chip-row');
        (p.topics || []).forEach((t) => topics.appendChild(el('span', 'badge', t)));
        const btnZ = el('button', 'btn btn-sm', '存入 Zotero');
        btnZ.type = 'button';
        btnZ.addEventListener('click', async (e) => {
          e.stopPropagation();
          try {
            const r = await api.post('/api/zotero/save', { paper_id: p.id, mode: 'auto' });
            showToast(r.status === 'duplicate' ? 'Zotero 已存在' : '已存入 Zotero', 'ok');
          } catch (err) {
            showToast(`Zotero: ${err.message}`, 'warn');
          }
        });
        foot.append(topics, btnZ);
        card.append(top, title, meta, foot);
        card.addEventListener('click', () => {
          window.location.hash = `#/papers/${encodeURIComponent(p.id)}`;
        });
        listWrap.appendChild(card);
      });
    } catch (err) {
      listWrap.textContent = '';
      listWrap.appendChild(el('div', 'card glass-card', `加载论文失败：${err.message}`));
    }
  }
  load();
}

/* ============================================================================
 * 3. IDEA BANK (ideas.sqlite3 — Immutable §13 Excerpt + Versioning + 409 Sync)
 * ==========================================================================*/
export async function renderIdeas(root, selectedId = null) {
  let ideas = [];
  let activeIdea = null;
  let versions = [];
  let conflictServerIdea = null;

  root.textContent = '';

  const toolbar = el('div', 'view-toolbar end');
  const btnSync = el('button', 'btn btn-sm', '同步 §13');
  btnSync.type = 'button';
  btnSync.addEventListener('click', async () => {
    try {
      const r = await api.post('/api/ideas/sync-from-papers', { paper_id: null });
      showToast(`新增 ${r.created} 条灵感`, 'ok');
      await loadList();
    } catch (e) {
      showToast(e.message, 'warn');
    }
  });
  const btnNew = el('button', 'btn btn-sm btn-primary', '+ 新建灵感');
  btnNew.type = 'button';
  btnNew.addEventListener('click', async () => {
    try {
      const created = await api.post('/api/ideas', {
        title: '新的研究设想',
        body: '## 核心假设\n\n## 决定性实验\n\n## 否决条件',
        tags: ['manual'],
        status: 'seed',
        origin_type: 'manual',
        device_id: window.RHStore.get('deviceId'),
      });
      showToast('已创建新灵感', 'ok');
      window.location.hash = `#/ideas/${created.id}`;
    } catch (e) {
      showToast(e.message, 'crit');
    }
  });
  toolbar.append(btnSync, btnNew);
  root.appendChild(toolbar);

  const split = el('div', 'ideas-split');
  const listCol = el('div', 'card glass-card');
  const editorCol = el('div', 'card glass-card');
  split.append(listCol, editorCol);
  root.appendChild(split);

  async function loadList() {
    const res = await api.get('/api/ideas?limit=100');
    ideas = res.items || [];
    const navIdeas = document.getElementById('nav-count-ideas');
    if (navIdeas) navIdeas.textContent = String(ideas.length);
    listCol.textContent = '';
    listCol.appendChild(makeTitleWithIcon('div', 'bulb', 'amber', `灵感 (${ideas.length})`));
    const stack = el('div', 'list-stack');
    ideas.forEach((it) => {
      const row = el('div', 'list-item clickable' + (activeIdea && activeIdea.id === it.id ? ' selected' : ''));
      row.dataset.ideaId = String(it.id);
      const top = el('div', 'card-head');
      top.append(el('span', 'badge', it.status), el('span', 'card-meta mono', `rev ${it.revision}`));
      const t = el('div', '', it.title);
      t.style.fontWeight = '500';
      row.append(top, t, el('div', 'card-meta', `${it.venue ? it.venue + ' ' + (it.venue_year || '') + ' · ' : ''}${formatRelativeTime(it.updated_at)}`));
      row.addEventListener('click', () => selectIdea(it.id));
      stack.appendChild(row);
    });
    if (!ideas.length) stack.appendChild(el('div', 'card-meta', '暂无灵感'));
    listCol.appendChild(stack);

    const targetId = selectedId ? Number(selectedId) : activeIdea ? activeIdea.id : ideas[0] ? ideas[0].id : null;
    if (targetId) await selectIdea(targetId);
    else {
      editorCol.textContent = '';
      editorCol.appendChild(el('div', 'card-meta', '选择左侧灵感'));
    }
  }

  async function selectIdea(id) {
    conflictServerIdea = null;
    try {
      const [detail, verRes] = await Promise.all([
        api.get(`/api/ideas/${id}`),
        api.get(`/api/ideas/${id}/versions?limit=20`),
      ]);
      activeIdea = detail;
      versions = (verRes && verRes.items) || [];
      listCol.querySelectorAll('[data-idea-id]').forEach((node) => {
        node.classList.toggle('selected', Number(node.dataset.ideaId) === Number(activeIdea.id));
      });
      renderEditor();
    } catch (e) {
      showToast(`加载灵感失败：${e.message}`, 'warn');
    }
  }

  function renderEditor() {
    editorCol.textContent = '';
    if (!activeIdea) return;

    const head = el('div', 'card-head');
    const metaBadges = el('div', 'chip-row');
    metaBadges.append(
      el('span', 'badge badge-strong', `rev ${activeIdea.revision}`),
      el('span', 'badge', activeIdea.origin_type),
    );
    if (activeIdea.paper_id) {
      const pLink = el('a', 'badge', `${activeIdea.venue || 'Paper'} · arXiv:${activeIdea.paper_id} →`);
      pLink.href = `#/papers/${encodeURIComponent(activeIdea.paper_id)}`;
      metaBadges.appendChild(pLink);
    }
    const delBtn = el('button', 'btn btn-sm btn-ghost', '删除');
    delBtn.type = 'button';
    delBtn.addEventListener('click', async () => {
      try {
        await api.del(`/api/ideas/${activeIdea.id}?base_revision=${activeIdea.revision}`);
        showToast('已软删除该灵感（保留在版本日志中）', 'ok');
        activeIdea = null;
        selectedId = null;
        await loadList();
      } catch (e) {
        showToast(e.message, 'crit');
      }
    });
    head.append(metaBadges, delBtn);
    editorCol.appendChild(head);

    // 409 Conflict Banner
    if (conflictServerIdea) {
      const cBanner = el('div', 'banner banner-crit');
      cBanner.append(el('span', '', `检测到跨设备编辑冲突：服务端已更新至 rev ${conflictServerIdea.revision}`));
      const useSrv = el('button', 'btn btn-sm', '采用服务端版本');
      useSrv.type = 'button';
      useSrv.addEventListener('click', () => {
        activeIdea = conflictServerIdea;
        conflictServerIdea = null;
        renderEditor();
      });
      cBanner.appendChild(useSrv);
      editorCol.appendChild(cBanner);
    }

    // Immutable Original §13 Excerpt
    if (activeIdea.original_excerpt) {
      const box = el('div', 'excerpt-box');
      const boxHead = el('div', 'card-head');
      boxHead.append(
        el('span', 'badge badge-strong', '原始 §13 摘录'),
        el('span', 'card-meta truncate-1', activeIdea.paper_title || ''),
      );
      const md = renderMarkdownSafe(activeIdea.original_excerpt);
      renderMathIn(md);
      box.append(boxHead, md);
      editorCol.appendChild(box);
    }

    // Editable fields
    const titleInput = Object.assign(document.createElement('input'), {
      className: 'input',
      value: activeIdea.title || '',
      placeholder: '灵感标题',
    });

    const row2 = el('div', 'header-actions');
    const statusPicker = createGlassPicker({
      value: activeIdea.status || 'seed',
      options: [
        { value: 'seed', label: 'Seed · 初始构想' },
        { value: 'validating', label: 'Validating · 验证中' },
        { value: 'experimenting', label: 'Experimenting · 实验中' },
        { value: 'archived', label: 'Archived · 已归档' },
      ],
    });
    statusPicker.el.style.width = '196px';
    const tagsInput = Object.assign(document.createElement('input'), {
      className: 'input',
      style: 'flex:1',
      value: (activeIdea.tags || []).join(', '),
      placeholder: '标签（逗号分隔）',
    });
    row2.append(statusPicker.el, tagsInput);

    const bodyArea = Object.assign(document.createElement('textarea'), {
      className: 'textarea',
      style: 'min-height:200px;font-family:var(--font-mono);font-size:13px;',
      value: activeIdea.body || '',
    });

    const saveRow = el('div', 'card-head');
    saveRow.appendChild(
      el('span', 'card-meta', `${activeIdea.updated_by_device || 'server'} · ${formatRelativeTime(activeIdea.updated_at)}`),
    );
    const saveBtn = el('button', 'btn btn-primary btn-sm', '保存新版本');
    saveBtn.type = 'button';
    saveBtn.addEventListener('click', async () => {
      try {
        const updated = await api.patch(`/api/ideas/${activeIdea.id}`, {
          base_revision: activeIdea.revision,
          title: titleInput.value.trim(),
          body: bodyArea.value,
          status: statusPicker.getValue(),
          tags: tagsInput.value
            .split(',')
            .map((s) => s.trim())
            .filter(Boolean),
          device_id: window.RHStore.get('deviceId'),
        });
        activeIdea = updated;
        showToast(`已保存为 rev ${updated.revision}`, 'ok');
        await selectIdea(updated.id);
        await loadList();
      } catch (err) {
        if (err.status === 409 && err.details && err.details.current) {
          conflictServerIdea = err.details.current;
          renderEditor();
        } else {
          showToast(`保存失败：${err.message}`, 'crit');
        }
      }
    });
    saveRow.appendChild(saveBtn);

    editorCol.append(titleInput, row2, bodyArea, saveRow);

    // Version History Drawer
    const verDetails = document.createElement('details');
    verDetails.open = versions.length > 1;
    const sum = document.createElement('summary');
    sum.style.cursor = 'pointer';
    sum.style.fontWeight = '600';
    sum.textContent = `版本历史 (${versions.length} 个不可变快照)`;
    verDetails.appendChild(sum);

    const vList = el('div', 'list-stack');
    vList.style.marginTop = '10px';
    versions.forEach((v) => {
      const vi = el('div', 'list-item');
      const vh = el('div', 'card-head');
      vh.append(
        el('span', 'mono', `rev ${v.revision} · ${v.change_kind}${v.restored_from ? ' ← rev ' + v.restored_from : ''}`),
        el('span', 'card-meta', `${v.device_id || 'server'} · ${formatRelativeTime(v.created_at)}`),
      );
      vi.append(vh, el('div', 'card-meta', v.title));
      if (v.revision !== activeIdea.revision) {
        const rBtn = el('button', 'btn btn-sm', `恢复到 rev ${v.revision}`);
        rBtn.type = 'button';
        rBtn.addEventListener('click', async () => {
          try {
            const restored = await api.post(`/api/ideas/${activeIdea.id}/restore`, {
              revision: v.revision,
              base_revision: activeIdea.revision,
              device_id: window.RHStore.get('deviceId'),
            });
            showToast(`已恢复到 rev ${v.revision}（生成 rev ${restored.revision}）`, 'ok');
            await selectIdea(restored.id);
          } catch (e) {
            showToast(e.message, 'crit');
          }
        });
        vi.appendChild(rBtn);
      }
      vList.appendChild(vi);
    });
    verDetails.appendChild(vList);
    editorCol.appendChild(verDetails);
  }

  await loadList();
}

/* ============================================================================
 * 4. TELEMETRY & MULTI-NODE NVIDIA GPU MONITOR
 * ==========================================================================*/
export async function renderTelemetry(root) {
  root.textContent = '';
  let nodesRes;
  let runsRes;
  try {
    [nodesRes, runsRes] = await Promise.all([
      api.get('/api/telemetry/nodes'),
      api.get('/api/telemetry/runs?limit=20'),
    ]);
  } catch (err) {
    root.appendChild(el('div', 'card glass-card', `加载遥测失败：${err.message}`));
    return;
  }

  const toolbar = el('div', 'view-toolbar end');
  toolbar.append(sourceBadge(nodesRes));
  if (nodesRes.is_demo) toolbar.append(el('span', 'badge badge-warn', 'Demo'));
  const copyAgentBtn = el('button', 'btn btn-sm', '复制 GPU 上报命令');
  copyAgentBtn.type = 'button';
  copyAgentBtn.addEventListener('click', async () => {
    const cmd = `curl -fsSL ${window.location.origin}/api/telemetry/agent-script -o gpu_push_agent.py && python3 gpu_push_agent.py --server ${window.location.origin} --node gpu-node-1 --interval 10`;
    await navigator.clipboard.writeText(cmd).catch(() => {});
    showToast('已复制 gpu_push_agent.py 命令', 'ok');
  });
  toolbar.appendChild(copyAgentBtn);
  root.appendChild(toolbar);

  // GPU Nodes Grid
  const grid = el('div', 'bento-grid');
  (nodesRes.items || []).forEach((node, idx) => {
    const card = el('section', 'card glass-card span-6' + (idx === 0 ? ' glass-tint-blue' : ''));
    const head = el('div', 'card-head');
    head.append(
      makeTitleWithIcon('h2', 'cpu', idx === 0 ? 'sky' : 'emerald', `${node.name} (${node.kind})`),
      el('span', `badge ${node.online ? 'badge-ok' : 'badge-crit'}`, node.online ? '在线' : '离线'),
    );
    card.appendChild(head);

    if (!node.gpus || !node.gpus.length) {
      card.appendChild(el('div', 'card-meta', node.last_error || '未检测到 NVIDIA GPU'));
    } else {
      node.gpus.forEach((gpu) => {
        const gBox = el('div', 'list-item');
        const memPct = gpu.mem_total_mb ? Math.round((gpu.mem_used_mb / gpu.mem_total_mb) * 100) : 0;
        const utilPct = Math.round(gpu.util_pct || 0);
        const top = el('div', 'card-head');
        top.append(
          el('span', 'mono', `GPU ${gpu.index} · ${gpu.name}`),
          el('span', `badge ${gpu.health === 'critical' ? 'badge-crit' : gpu.health === 'warning' ? 'badge-warn' : 'badge-ok'} mono`, `${Math.round(gpu.temp_c || 0)}°C · ${Math.round(gpu.power_w || 0)}W`),
        );
        gBox.appendChild(top);

        // Util bar
        const uRow = el('div', 'meter-row');
        const uh = el('div', 'meter-head');
        uh.append(el('span', 'card-meta', 'Compute Util'), el('span', 'mono', `${utilPct}%`));
        const ut = el('div', 'meter-track');
        const uf = el('div', `meter-fill ${utilPct >= 95 ? 'warn' : 'ok'}`);
        uf.style.width = `${utilPct}%`;
        ut.appendChild(uf);
        uRow.append(uh, ut);

        // VRAM bar
        const mRow = el('div', 'meter-row');
        const mh = el('div', 'meter-head');
        mh.append(
          el('span', 'card-meta', 'VRAM'),
          el('span', 'mono', `${Math.round((gpu.mem_used_mb || 0) / 1024)} / ${Math.round((gpu.mem_total_mb || 0) / 1024)} GB (${memPct}%)`),
        );
        const mt = el('div', 'meter-track');
        const mf = el('div', `meter-fill ${memPct >= 95 ? 'crit' : memPct >= 85 ? 'warn' : 'ok'}`);
        mf.style.width = `${memPct}%`;
        mt.appendChild(mf);
        mRow.append(mh, mt);

        gBox.append(uRow, mRow);
        if (gpu.processes && gpu.processes.length) {
          gBox.appendChild(
            el('div', 'card-meta mono', '进程: ' + gpu.processes.map((p) => `${p.name}(${p.pid}:${Math.round(p.mem_mb)}MB)`).join(', ')),
          );
        }
        card.appendChild(gBox);
      });
    }
    grid.appendChild(card);
  });
  root.appendChild(grid);

  // Training Experiment Runs with Sparklines
  const runsCard = el('section', 'card glass-card');
  runsCard.appendChild(makeTitleWithIcon('h2', 'pulse', 'indigo', '训练实验'));
  const runsGrid = el('div', 'bento-grid');
  const runs = runsRes.items || [];
  for (const run of runs) {
    const rCard = el('div', 'list-item span-6');
    const rHead = el('div', 'card-head');
    rHead.append(
      el('span', 'card-title', run.name || run.run_key),
      el('span', `badge ${run.status === 'running' ? 'badge-ok' : ''}`, run.status),
    );
    rCard.appendChild(rHead);
    const sum = run.summary || {};
    const keys = Object.keys(sum);
    if (keys.length) {
      const kRow = el('div', 'chip-row');
      keys.slice(0, 4).forEach((k) => {
        kRow.appendChild(el('span', 'badge mono', `${k}=${Number(sum[k].value).toFixed(4)}`));
      });
      rCard.appendChild(kRow);
    }
    const sparkSlot = el('div');
    rCard.appendChild(sparkSlot);
    runsGrid.appendChild(rCard);

    api
      .get(`/api/telemetry/runs/${encodeURIComponent(run.id)}/metrics?max_points=80`)
      .then((mRes) => {
        const s0 = mRes && mRes.series && mRes.series[0];
        if (s0 && s0.points && s0.points.length) {
          sparkSlot.appendChild(el('div', 'card-meta mono', s0.key));
          sparkSlot.appendChild(buildSparklineSVG(s0.points));
        }
      })
      .catch(() => {});
  }
  if (!runs.length) runsGrid.appendChild(el('div', 'card-meta span-12', '暂无训练记录'));
  runsCard.appendChild(runsGrid);
  root.appendChild(runsCard);
}

/* ============================================================================
 * 5. CCF A DEADLINES
 * ==========================================================================*/
export async function renderDeadlines(root) {
  root.textContent = '';
  let res;
  try {
    res = await api.get('/api/deadlines?limit=100');
  } catch (e) {
    root.appendChild(el('div', 'card glass-card', `加载截稿失败：${e.message}`));
    return;
  }

  const toolbar = el('div', 'view-toolbar end');
  toolbar.append(sourceBadge(res));
  const refBtn = el('button', 'btn btn-sm', '同步 CCFDDL');
  refBtn.type = 'button';
  refBtn.addEventListener('click', async () => {
    try {
      await api.post('/api/deadlines/refresh', {});
      showToast('已启动 CCFDDL 同步', 'ok');
      setTimeout(() => renderDeadlines(root), 1500);
    } catch (e) {
      showToast(e.message, 'warn');
    }
  });
  toolbar.appendChild(refBtn);
  root.appendChild(toolbar);

  const list = el('div', 'editorial-grid');
  (res.items || []).forEach((d) => {
    const card = el('article', 'card glass-card');
    const top = el('div', 'card-head');
    top.append(
      el('h2', 'card-title', `${d.conf_title} ${d.year}`),
      urgencyBadge(d.urgency, d.seconds_left),
    );
    card.appendChild(top);
    const subParts = [d.conf_full_name, d.round_label].filter(Boolean);
    if (subParts.length) card.appendChild(el('div', 'card-meta truncate-1', subParts.join(' · ')));

    const meta = el('div', 'list-stack');
    if (d.abstract_deadline_utc) {
      meta.appendChild(
        el('div', 'card-meta mono', `摘要 ${formatLocalTime(d.abstract_deadline_utc)} (${d.original_timezone})`),
      );
    }
    meta.appendChild(
      el('div', 'mono', `截稿 ${formatLocalTime(d.deadline_utc)} (${d.original_timezone})`),
    );
    if (d.conf_dates || d.place) {
      meta.appendChild(el('div', 'card-meta', `${d.conf_dates || ''} ${d.place ? '· ' + d.place : ''}`));
    }
    card.appendChild(meta);

    const foot = el('div', 'card-head card-foot');
    foot.appendChild(el('span', 'badge badge-strong', `CCF ${d.ccf_rank || 'A'}`));
    if (d.link) {
      const a = el('a', 'btn btn-sm', '官网 ↗');
      a.href = d.link;
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
      foot.appendChild(a);
    }
    card.appendChild(foot);
    list.appendChild(card);
  });
  root.appendChild(list);
}

/* ============================================================================
 * 6. TECH NEWS (机器之心 RSS + 在花科技圈 Telegram)
 * ==========================================================================*/
export async function renderNews(root) {
  let activeSource = '';
  root.textContent = '';

  const toolbar = el('div', 'view-toolbar');
  const filterRow = el('div', 'chip-row');
  [
    ['', '全部来源'],
    ['jiqizhixin', '机器之心'],
    ['zaihua', '在花科技圈'],
  ].forEach(([val, lbl]) => {
    const c = el('button', 'chip' + (val === '' ? ' active' : ''), lbl);
    c.type = 'button';
    c.addEventListener('click', () => {
      activeSource = val;
      filterRow.querySelectorAll('.chip').forEach((x) => x.classList.remove('active'));
      c.classList.add('active');
      load();
    });
    filterRow.appendChild(c);
  });

  const hRight = el('div', 'header-actions');
  const badgeSlot = el('span');
  const refBtn = el('button', 'btn btn-sm', '刷新快讯');
  refBtn.type = 'button';
  refBtn.addEventListener('click', async () => {
    try {
      await api.post('/api/news/refresh', {});
      showToast('正在后台刷新快讯…', 'ok');
      setTimeout(load, 1500);
    } catch (e) {
      showToast(e.message, 'warn');
    }
  });
  hRight.append(badgeSlot, refBtn);
  toolbar.append(filterRow, hRight);

  const list = el('div', 'editorial-grid');
  root.append(toolbar, list);

  async function load() {
    const qs = activeSource ? `?source=${activeSource}&limit=60` : '?limit=60';
    try {
      const res = await api.get(`/api/news${qs}`);
      badgeSlot.textContent = '';
      badgeSlot.appendChild(sourceBadge(res));
      list.textContent = '';
      (res.items || []).forEach((item) => {
        const card = el('article', 'card glass-card');
        const top = el('div', 'card-head');
        top.append(
          el('span', 'badge badge-strong', item.source_label || item.source),
          el('span', 'card-meta', formatRelativeTime(item.published_at)),
        );
        const title = el('a', 'card-title', item.title);
        title.href = item.url;
        title.target = '_blank';
        title.rel = 'noopener noreferrer';
        const sum = el('p', 'card-meta', item.summary || '');
        sum.style.margin = '0';
        sum.style.lineHeight = '1.62';

        const foot = el('div', 'header-actions card-foot');
        const ext = el('a', 'btn btn-sm', '原文 ↗');
        ext.href = item.url;
        ext.target = '_blank';
        ext.rel = 'noopener noreferrer';
        const saveIdea = el('button', 'btn btn-sm', '存为灵感');
        saveIdea.type = 'button';
        saveIdea.addEventListener('click', async () => {
          try {
            await api.post('/api/ideas', {
              title: item.title.slice(0, 120),
              body: item.summary || item.title,
              origin_type: 'news',
              original_excerpt: item.summary || item.title,
              source_url: item.url,
              tags: ['news', item.source],
              device_id: window.RHStore.get('deviceId'),
            });
            showToast('已摘录至 Idea Bank', 'ok');
          } catch (e) {
            showToast(e.message, 'warn');
          }
        });
        foot.append(ext, saveIdea);
        card.append(top, title, sum, foot);
        list.appendChild(card);
      });
    } catch (e) {
      list.textContent = '';
      list.appendChild(el('div', 'card glass-card', `加载快讯失败：${e.message}`));
    }
  }
  load();
}

/* ============================================================================
 * 7. iPHONE SCRIPTABLE WIDGET STUDIO + SETTINGS & ZOTERO DUAL-MODE
 * ==========================================================================*/
function renderIosWidgetPreview(payload, size, dark) {
  const box = el('div', `ios-widget w-${size} ${dark ? 'w-dark' : 'w-light'}`);
  const muted = dark ? 'rgba(255,255,255,0.58)' : 'rgba(0,0,0,0.54)';

  const head = el('div', 'card-head');
  const title = el('span', '', size === 'lock' ? 'RH' : 'Research Hub');
  title.style.fontWeight = '700';
  title.style.fontSize = size === 'lock' ? '11px' : '12px';
  const mode = el('span', 'mono', (payload.m || 'seed').toUpperCase());
  mode.style.fontSize = '10px';
  mode.style.color = muted;
  head.append(title, mode);
  box.appendChild(head);

  // Agents row
  const agRow = el('div');
  agRow.style.display = 'grid';
  agRow.style.gridTemplateColumns = 'repeat(4, 1fr)';
  agRow.style.gap = '6px';
  (payload.ag || []).slice(0, 4).forEach((a) => {
    const cell = el('div');
    const lbl = el('div', 'mono', `${String(a.k || '').toUpperCase()} ${a.p >= 0 ? a.p + '%' : a.b || '—'}`);
    lbl.style.fontSize = '9.5px';
    const track = el('div', 'meter-track');
    track.style.height = '4px';
    const fill = el('div', `meter-fill ${a.s === 'crit' || a.s === 'exh' ? 'crit' : a.s === 'warn' ? 'warn' : 'ok'}`);
    fill.style.width = `${a.p >= 0 ? Math.min(100, a.p) : 18}%`;
    track.appendChild(fill);
    cell.append(lbl, track);
    agRow.appendChild(cell);
  });
  box.appendChild(agRow);

  if (size === 'lock') {
    const d0 = payload.ddl && payload.ddl[0];
    const line = el('div', 'mono', d0 ? `${d0.c} ${d0.y} · ${formatCountdown(d0.d)}` : '无临近截稿');
    line.style.fontSize = '11px';
    line.style.color = muted;
    box.appendChild(line);
    return box;
  }

  // GPU & Deadline
  const g = payload.gpu || {};
  const gLine = el('div', 'mono', `GPU ${g.b || 0}/${g.g || 0} · ${g.u || 0}% · ${g.h || 0}°C`);
  gLine.style.fontSize = '11px';
  gLine.style.color = muted;
  box.appendChild(gLine);

  const ddls = (payload.ddl || []).slice(0, size === 'small' ? 1 : 2);
  ddls.forEach((d) => {
    const row = el('div', 'card-head');
    row.style.fontSize = '11px';
    row.append(el('span', '', `${d.c} ${d.y}`), el('span', 'mono', formatCountdown(d.d)));
    box.appendChild(row);
  });

  if (size === 'large' || size === 'medium') {
    const paps = (payload.pap || []).slice(0, size === 'large' ? 3 : 1);
    paps.forEach((p) => {
      const r = el('div');
      r.style.fontSize = '11px';
      r.textContent = `[${p.v} ${p.x}] ${p.t}`;
      box.appendChild(r);
    });
  }
  if (size === 'large') {
    const nw = (payload.nw || [])[0];
    const id = (payload.idea || [])[0];
    if (nw) {
      const n = el('div');
      n.style.fontSize = '10.5px';
      n.style.color = muted;
      n.textContent = `快讯 · ${nw.t}`;
      box.appendChild(n);
    }
    if (id) {
      const i = el('div');
      i.style.fontSize = '10.5px';
      i.style.color = muted;
      i.textContent = `灵感 · ${id.t}`;
      box.appendChild(i);
    }
  }
  return box;
}

export async function renderWidgetStudio(root) {
  root.textContent = '';
  let payload;
  try {
    payload = await api.get('/api/widget?size=large');
  } catch (e) {
    root.appendChild(el('div', 'card glass-card', `加载小组件聚合数据失败：${e.message}`));
    return;
  }

  const byteSize = new TextEncoder().encode(JSON.stringify(payload)).length;
  let previewDark = window.RHStore.get('resolvedTheme') !== 'light';

  const cfgCard = el('div', 'card glass-card');
  const cfgRow = el('div', 'view-toolbar');
  const urlInput = Object.assign(document.createElement('input'), {
    className: 'input mono',
    style: 'flex:1;min-width:220px;',
    value: window.location.origin,
    placeholder: '服务地址，如 https://hub.local',
  });
  const actions = el('div', 'header-actions');
  actions.append(el('span', `badge ${byteSize <= 2048 ? 'badge-ok' : 'badge-warn'} mono`, `${(byteSize / 1024).toFixed(2)} KB`));

  const toggleMode = el('button', 'btn btn-sm', previewDark ? '浅色预览' : '深色预览');
  toggleMode.type = 'button';
  const copyScriptBtn = el('button', 'btn btn-sm btn-primary', '复制脚本');
  copyScriptBtn.type = 'button';
  copyScriptBtn.addEventListener('click', async () => {
    try {
      const serverUrl = urlInput.value.trim() || window.location.origin;
      const scriptText = await api.getText(`/api/widget/script?server=${encodeURIComponent(serverUrl)}`);
      await navigator.clipboard.writeText(scriptText);
      showToast('已复制 Scriptable 脚本', 'ok', 2800);
    } catch (e) {
      showToast(`复制失败：${e.message}`, 'crit');
    }
  });
  actions.append(toggleMode, copyScriptBtn);
  cfgRow.append(urlInput, actions);
  cfgCard.append(cfgRow);
  root.appendChild(cfgCard);

  const previewWrap = el('div', 'widget-grid');
  function drawPreviews() {
    previewWrap.textContent = '';
    [
      ['large', 'Large'],
      ['medium', 'Medium'],
      ['small', 'Small'],
      ['lock', 'Lock Screen'],
    ].forEach(([sz, label]) => {
      const col = el('div', 'card glass-card');
      col.append(el('div', 'card-title', label), renderIosWidgetPreview(payload, sz, previewDark));
      previewWrap.appendChild(col);
    });
  }
  toggleMode.addEventListener('click', () => {
    previewDark = !previewDark;
    toggleMode.textContent = previewDark ? '浅色预览' : '深色预览';
    drawPreviews();
  });
  drawPreviews();
  root.appendChild(previewWrap);
}

export async function renderSettings(root, { onThemeChange }) {
  root.textContent = '';
  let settingsRes;
  let zotRes;
  try {
    [settingsRes, zotRes] = await Promise.all([api.get('/api/settings'), api.get('/api/zotero/status')]);
  } catch (e) {
    root.appendChild(el('div', 'card glass-card', `加载设置失败：${e.message}`));
    return;
  }

  const s = settingsRes.settings || {};

  if (settingsRes.warnings && settingsRes.warnings.length) {
    root.appendChild(el('div', 'banner banner-warn', `安全提示: ${settingsRes.warnings.join(', ')}`));
  }

  // 1. Appearance 3-State Liquid Glass Segmented Control + iOS Native Switches
  const themeCard = el('section', 'card glass-card');
  themeCard.appendChild(makeTitleWithIcon('h2', 'sliders', 'sky', '外观与自动化'));
  const modes = [
    ['system', '跟随系统'],
    ['light', '浅色'],
    ['dark', '深色'],
  ];
  const currentTheme = window.RHStore.get('theme') || 'system';
  const seg = el('div', 'segmented seg-3');
  seg.setAttribute('role', 'tablist');
  const thumb = el('div', 'seg-thumb');
  const initialIdx = Math.max(0, modes.findIndex(([m]) => m === currentTheme));
  thumb.style.transform = `translateX(${initialIdx * 100}%)`;
  seg.appendChild(thumb);
  modes.forEach(([mode, lbl], idx) => {
    const btn = el('button', 'seg-btn' + (mode === currentTheme ? ' active' : ''), lbl);
    btn.type = 'button';
    btn.setAttribute('role', 'tab');
    btn.setAttribute('aria-selected', String(mode === currentTheme));
    btn.addEventListener('click', () => {
      onThemeChange(mode);
      thumb.style.transform = `translateX(${idx * 100}%)`;
      seg.querySelectorAll('.seg-btn').forEach((x, i) => {
        x.classList.toggle('active', i === idx);
        x.setAttribute('aria-selected', String(i === idx));
      });
    });
    seg.appendChild(btn);
  });
  themeCard.appendChild(seg);

  function makeSwitchRow(title, desc, checked, onToggle, iconName = 'spark', tone = 'sky') {
    const row = el('div', 'switch-row');
    const left = el('div');
    left.style.display = 'flex';
    left.style.alignItems = 'center';
    left.style.gap = '10px';
    left.style.minWidth = '0';
    const copy = el('div', 'switch-copy');
    copy.append(el('span', 'switch-title', title));
    if (desc) copy.append(el('span', 'switch-desc', desc));
    left.append(makeIconBadge(iconName, tone, true), copy);
    const sw = el('button', 'ios-switch');
    sw.type = 'button';
    sw.setAttribute('role', 'switch');
    sw.setAttribute('aria-checked', String(Boolean(checked)));
    sw.setAttribute('aria-label', title);
    sw.addEventListener('click', async () => {
      const next = sw.getAttribute('aria-checked') !== 'true';
      sw.setAttribute('aria-checked', String(next));
      try {
        await onToggle(next);
      } catch (e) {
        sw.setAttribute('aria-checked', String(!next));
        showToast(`更新失败：${e.message}`, 'crit');
      }
    });
    row.append(left, sw);
    return row;
  }

  const pauseChecked = !s.quota || s.quota.pause_all_on_exhaustion !== false;
  const autoReadChecked = !s.papers || (s.papers.auto_read_count === undefined ? true : Number(s.papers.auto_read_count) > 0);
  const swList = el('div', 'list-stack');
  swList.append(
    makeSwitchRow(
      '额度耗尽自动暂停',
      '',
      pauseChecked,
      async (val) => {
        await api.put('/api/settings', { quota: { pause_all_on_exhaustion: val } });
        showToast(val ? '已开启自动暂停' : '已关闭自动暂停', 'ok', 2000);
      },
      'shield',
      'rose',
    ),
    makeSwitchRow(
      '每日自动精读与 §13 归档',
      '',
      autoReadChecked,
      async (val) => {
        await api.put('/api/settings', { papers: { auto_read_count: val ? 3 : 0 } });
        showToast(val ? '已开启自动精读' : '已关闭自动精读', 'ok', 2000);
      },
      'book',
      'indigo',
    ),
  );
  themeCard.appendChild(swList);
  root.appendChild(themeCard);

  // 2. Zotero Dual-Mode Archiving (Soft Sky-Blue Glass + Liquid Glass Popover Picker)
  const zCard = el('section', 'card glass-card glass-tint-blue');
  const zHead = el('div', 'card-head');
  zHead.append(
    makeTitleWithIcon('h2', 'archive', 'cyan', 'Zotero 文献归档'),
    el('span', 'badge badge-strong', zotRes.effective_mode && zotRes.effective_mode !== 'none' ? zotRes.effective_mode.toUpperCase() : '未配置'),
  );
  zCard.appendChild(zHead);

  const z = s.zotero || {};
  let activeZMode = z.mode || 'auto';

  const zModeRow = el('div', 'switch-row');
  const zModeCopy = el('div', 'switch-copy');
  zModeCopy.append(el('span', 'switch-title', '归档方式'));

  const zPicker = createGlassPicker({
    value: activeZMode,
    options: [
      { value: 'auto', label: '自动选择', desc: '优先 Web API，否则 WebDAV' },
      { value: 'api', label: '官方 Web API', desc: '服务端直连入库' },
      { value: 'webdav', label: 'WebDAV 收件箱', desc: '免 API Key · Mac 自动同步' },
    ],
    onChange(nextMode) {
      activeZMode = nextMode;
      syncZoteroFields();
    },
  });
  zPicker.el.style.minWidth = '210px';
  zModeRow.append(zModeCopy, zPicker.el);

  const zLibId = Object.assign(document.createElement('input'), { className: 'input', value: z.library_id || '', placeholder: 'Library ID' });
  const zApiKey = Object.assign(document.createElement('input'), {
    className: 'input',
    type: 'password',
    placeholder: z.api_key && z.api_key.has_value ? `API Key (${z.api_key.masked})` : 'Zotero API Key',
  });
  const zDavUrl = Object.assign(document.createElement('input'), { className: 'input span-full', value: z.webdav_url || '', placeholder: 'WebDAV URL' });
  const zDavUser = Object.assign(document.createElement('input'), { className: 'input', value: z.webdav_user || '', placeholder: 'WebDAV 用户名' });
  const zDavPass = Object.assign(document.createElement('input'), {
    className: 'input',
    type: 'password',
    placeholder: z.webdav_password && z.webdav_password.has_value ? `密码 (${z.webdav_password.masked})` : 'WebDAV 应用密码',
  });
  const zDavInbox = Object.assign(document.createElement('input'), { className: 'input span-full', value: z.webdav_inbox || 'ResearchHubInbox', placeholder: '收件箱目录' });

  const apiGroup = el('div', 'field-grid');
  apiGroup.append(zLibId, zApiKey);

  const davGroup = el('div', 'field-grid');
  davGroup.append(zDavUrl, zDavUser, zDavPass, zDavInbox);

  const zCopyCmd = el('button', 'btn btn-sm', '复制同步命令');
  zCopyCmd.type = 'button';
  zCopyCmd.addEventListener('click', async () => {
    await navigator.clipboard.writeText(zotRes.sync_command || 'python3 scripts/zotero_webdav_sync.py --watch').catch(() => {});
    showToast('已复制 WebDAV 同步命令', 'ok');
  });

  function syncZoteroFields() {
    apiGroup.style.display = activeZMode === 'webdav' ? 'none' : 'grid';
    davGroup.style.display = activeZMode === 'api' ? 'none' : 'grid';
    zCopyCmd.style.display = activeZMode === 'api' ? 'none' : 'inline-flex';
  }
  syncZoteroFields();

  const zActions = el('div', 'header-actions');
  const zSaveBtn = el('button', 'btn btn-primary btn-sm', '保存配置');
  zSaveBtn.type = 'button';
  zSaveBtn.addEventListener('click', async () => {
    const patch = {
      zotero: {
        mode: activeZMode,
        library_id: zLibId.value.trim(),
        webdav_url: zDavUrl.value.trim(),
        webdav_user: zDavUser.value.trim(),
        webdav_inbox: zDavInbox.value.trim() || 'ResearchHubInbox',
      },
    };
    if (zApiKey.value.trim()) patch.zotero.api_key = zApiKey.value.trim();
    if (zDavPass.value.trim()) patch.zotero.webdav_password = zDavPass.value.trim();
    try {
      await api.put('/api/settings', patch);
      showToast('Zotero 配置已保存', 'ok');
      renderSettings(root, { onThemeChange });
    } catch (e) {
      showToast(`保存失败：${e.message}`, 'crit');
    }
  });

  const zTestBtn = el('button', 'btn btn-sm', '测试连通');
  zTestBtn.type = 'button';
  zTestBtn.addEventListener('click', async () => {
    try {
      const m = activeZMode === 'auto' ? zotRes.effective_mode || 'webdav' : activeZMode;
      const r = await api.post('/api/zotero/test', { mode: m });
      showToast(r.ok ? `Zotero (${m}) 连通正常` : `测试失败：${r.detail}`, r.ok ? 'ok' : 'crit');
    } catch (e) {
      showToast(e.message, 'warn');
    }
  });

  zActions.append(zSaveBtn, zTestBtn, zCopyCmd);
  zCard.append(zModeRow, apiGroup, davGroup, zActions);
  root.appendChild(zCard);

  // 3. CodexBar Multi-AI Providers & Quota Display Mode
  const qCard = el('section', 'card glass-card');
  qCard.appendChild(makeTitleWithIcon('h2', 'spark', 'violet', '多 AI 额度提供商 (CodexBar 模式)'));
  const modeRow = el('div', 'switch-row');
  const modeCopy = el('div', 'switch-copy');
  modeCopy.append(
    el('span', 'switch-title', '百分比展示口径'),
    el('span', 'switch-desc', '切换已用百分比或剩余百分比（含节奏刻度）'),
  );
  const currentQMode = (s.quota && s.quota.display_mode) || window.RHStore.get('quotaDisplayMode') || 'used';
  const modePicker = createGlassPicker({
    value: currentQMode,
    options: [
      { value: 'used', label: '已用 % (Used)', desc: '直观展示窗口消耗比例' },
      { value: 'remaining', label: '剩余 % (Remaining)', desc: 'CodexBar 默认余量视角' },
    ],
    async onChange(val) {
      window.RHStore.set('quotaDisplayMode', val);
      await api.put('/api/settings', { quota: { display_mode: val } }).catch(() => {});
      showToast(`额度展示已切换为：${val === 'remaining' ? '剩余 %' : '已用 %'}`, 'ok', 2000);
    },
  });
  modePicker.el.style.minWidth = '200px';
  modeRow.append(modeCopy, modePicker.el);
  qCard.appendChild(modeRow);

  const agentsSnap = window.RHStore.get('agents') || (await api.get('/api/agents').catch(() => null));
  const provList = el('div', 'list-stack');
  ((agentsSnap && agentsSnap.items) || []).forEach((ag) => {
    const enabled = ag.enabled !== false;
    provList.appendChild(
      makeSwitchRow(
        ag.name,
        `${ag.agent_id} · ${ag.source || 'local'}`,
        enabled,
        async (val) => {
          await api.put('/api/settings', { agents: { [ag.agent_id]: { enabled: val } } });
          showToast(`${val ? '已启用' : '已隐藏'} ${ag.name}`, 'ok', 1800);
        },
        'spark',
        ag.agent_id === 'gemini' ? 'sky' : ag.agent_id === 'codex' ? 'emerald' : 'indigo',
      ),
    );
  });
  if (provList.childNodes.length) qCard.appendChild(provList);
  root.appendChild(qCard);
}
