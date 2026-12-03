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

function makeAgentEmblem(agentId) {
  const wrap = el('span', 'agent-emblem');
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
  } else if (agentId === 'antigravity') {
    p.setAttribute('d', 'M12 4 19 19H5L12 4Zm0 6.5 2.8 5.5H9.2L12 10.5Z');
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

  // Header
  const header = el('div', 'view-header');
  const hLeft = el('div');
  hLeft.append(
    el('h1', 'view-title', '科研工作台总览'),
    el('p', 'view-sub', '具身智能 · 世界模型 · 视频生成 · 深度学习本地操作中心'),
  );
  const hRight = el('div', 'header-actions');
  const btnDetect = el('button', 'btn btn-sm', '检测额度');
  btnDetect.type = 'button';
  btnDetect.addEventListener('click', async () => {
    await onRefreshAgents(true);
    renderOverview(root, { onRefreshAgents, onOpenAssistant });
  });
  const btnCollab = el('button', 'btn btn-sm btn-primary', '多 Agent 协作');
  btnCollab.type = 'button';
  btnCollab.addEventListener('click', () => onOpenAssistant('collab'));
  hRight.append(btnDetect, btnCollab);
  header.append(hLeft, hRight);
  root.appendChild(header);

  const grid = el('div', 'bento-grid');

  // Card 1 (span-12): 4-Agent Real-Time Quota HUD Bento
  const agCard = el('section', 'card glass-card span-12');
  const agHead = el('div', 'card-head');
  const agHeadLeft = el('div', 'chip-row');
  agHeadLeft.append(
    el('h2', 'card-title', 'AI Agent 实时额度监控'),
    sourceBadge(data.sources && data.sources.agents),
  );
  const agOpen = el('button', 'btn btn-sm btn-ghost', '额度详情 →');
  agOpen.type = 'button';
  agOpen.addEventListener('click', () => onOpenAssistant('quota'));
  agHead.append(agHeadLeft, agOpen);
  agCard.appendChild(agHead);

  const agGrid = el('div', 'bento-grid');
  (data.agents || []).forEach((ag) => {
    const box = el('div', 'list-item clickable span-4');
    box.style.gridColumn = 'span 3';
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

    const pct = typeof ag.primary_used_pct === 'number' ? Math.round(ag.primary_used_pct) : null;
    if (pct !== null) {
      const lvl = pct >= 90 ? 'crit' : pct >= 70 ? 'warn' : 'ok';
      const mh = el('div', 'meter-head');
      mh.append(
        el('span', 'card-meta', ag.account_label || ag.auth_route || 'local'),
        el('span', 'mono', `${pct}%`),
      );
      const track = el('div', 'meter-track');
      const fill = el('div', `meter-fill ${lvl}`);
      fill.style.width = `${Math.max(0, Math.min(100, pct))}%`;
      track.appendChild(fill);
      box.append(mh, track);
    } else if (ag.balance && ag.balance.amount !== undefined) {
      box.appendChild(el('div', 'mono', `${ag.balance.currency || 'USD'} ${ag.balance.amount}`));
    } else {
      const routeHint =
        ag.account_label ||
        (ag.auth_route === 'relay'
          ? '第三方中转通道已检测'
          : ag.auth_route === 'api'
          ? '官方 API 通道已检测'
          : ag.detected
          ? '本机 CLI 已就绪'
          : '未检测到本地安装');
      const mh = el('div', 'meter-head');
      mh.append(el('span', 'card-meta', routeHint), el('span', 'mono card-meta', ag.auth_route || 'cli'));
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
    el('h2', 'card-title', '训练实验 & NVIDIA GPU 集群'),
    sourceBadge(data.sources && data.sources.gpu),
  );
  if (data.gpu && data.gpu.is_demo) gLeft.append(el('span', 'badge', 'Demo'));
  gpuHead.append(gLeft, Object.assign(el('a', 'btn btn-sm btn-ghost', '全部遥测 →'), { href: '#/telemetry' }));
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

  // Balanced Cluster Health & Live Loss Sparkline Strip (eliminates dead vertical space)
  const miniGrid = el('div', 'gpu-mini-grid');
  const utilCell = el('div', 'gpu-mini-cell');
  const utilPct = Math.max(0, Math.min(100, Math.round(g.avg_util_pct || 0)));
  const uHead = el('div', 'meter-head');
  uHead.append(el('span', 'card-meta', '集群平均算力负载'), el('span', 'mono', `${utilPct}%`));
  const uTrack = el('div', 'meter-track');
  const uFill = el('div', `meter-fill ${utilPct >= 92 ? 'warn' : 'ok'}`);
  uFill.style.width = `${utilPct}%`;
  uTrack.appendChild(uFill);
  const tHead = el('div', 'meter-head');
  const tempC = Math.round(g.hottest_c || 0);
  tHead.append(el('span', 'card-meta', '最高核心温度'), el('span', 'mono', `${tempC}°C`));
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
  dLeft.append(el('h2', 'card-title', 'CCF A 顶会截稿'), sourceBadge(data.sources && data.sources.deadlines));
  ddlHead.append(dLeft, Object.assign(el('a', 'btn btn-sm btn-ghost', '完整列表 →'), { href: '#/deadlines' }));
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
  pLeft.append(el('h2', 'card-title', '每日顶会论文雷达'), sourceBadge(data.sources && data.sources.radar));
  papHead.append(pLeft, Object.assign(el('a', 'btn btn-sm btn-ghost', '全部论文 →'), { href: '#/papers' }));
  papCard.appendChild(papHead);

  const papList = el('div', 'list-stack');
  (data.papers || []).slice(0, 5).forEach((p) => {
    const item = el('div', 'list-item clickable');
    const top = el('div', 'card-head');
    top.append(
      el('span', 'badge badge-strong', `${p.venue} ${p.venue_year} · ${(p.distinction || '').toUpperCase()}`),
      el('span', `badge ${p.reading_status === 'ready' ? 'badge-ok' : ''}`, p.reading_status === 'ready' ? '精读就绪' : '待精读'),
    );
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
  iHead.append(el('h2', 'card-title', 'Idea Bank · §13 灵感'), Object.assign(el('a', 'btn btn-sm btn-ghost', '灵感库 →'), { href: '#/ideas' }));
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
  nLeft.append(el('h2', 'card-title', '科技快讯'), sourceBadge(data.sources && data.sources.news));
  nHead.append(nLeft, Object.assign(el('a', 'btn btn-sm btn-ghost', '全部快讯 →'), { href: '#/news' }));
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

  const header = el('div', 'view-header');
  const hLeft = el('div');
  hLeft.append(
    el('h1', 'view-title', '每日顶会论文雷达'),
    el('p', 'view-sub', 'Embodied AI Radar 索引 · CCF 第七版 A 类近三届主会 Oral / Spotlight / Highlight / 论文奖 & ACM MM 最佳/杰出论文'),
  );
  const hRight = el('div', 'header-actions');
  const badgeSlot = el('span');
  const refreshBtn = el('button', 'btn btn-sm btn-primary', '立即抓取雷达');
  refreshBtn.type = 'button';
  refreshBtn.addEventListener('click', async () => {
    refreshBtn.disabled = true;
    try {
      await api.post('/api/papers/refresh', {});
      showToast('已启动后台论文雷达抓取与自动精读任务', 'ok', 3200);
      setTimeout(load, 1500);
    } catch (e) {
      showToast(e.message, 'warn');
    } finally {
      refreshBtn.disabled = false;
    }
  });
  hRight.append(badgeSlot, refreshBtn);
  header.append(hLeft, hRight);

  const filterCard = el('div', 'card glass-card');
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
    placeholder: '筛选论文标题、作者或 arXiv 编号…',
  });
  let tmr = null;
  searchInput.addEventListener('input', () => {
    clearTimeout(tmr);
    tmr = setTimeout(() => {
      searchText = searchInput.value.trim();
      load();
    }, 140);
  });
  filterCard.append(venueRow, distRow, searchInput);

  const listWrap = el('div', 'editorial-grid');

  root.textContent = '';
  root.append(header, filterCard, listWrap);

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
        listWrap.appendChild(el('div', 'card glass-card', '当前筛选条件下暂无符合标准的顶会论文'));
        return;
      }
      items.forEach((p) => {
        const card = el('article', 'card glass-card clickable');
        card.style.cursor = 'pointer';
        const top = el('div', 'card-head');
        const leftTags = el('div', 'chip-row');
        leftTags.append(
          el('span', 'badge badge-strong', `${p.venue} ${p.venue_year} · ${(p.distinction || '').toUpperCase()}`),
          el('span', 'badge mono', `arXiv:${p.id}`),
        );
        if (p.distinction_detail) leftTags.append(el('span', 'badge badge-ok', p.distinction_detail));
        top.append(
          leftTags,
          el('span', `badge ${p.reading_status === 'ready' ? 'badge-ok' : ''}`, p.reading_status === 'ready' ? '14 节精读就绪' : '点击阅读'),
        );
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

  const header = el('div', 'view-header');
  const hLeft = el('div');
  hLeft.append(
    el('h1', 'view-title', 'Idea Bank 科研灵感库'),
    el('p', 'view-sub', '独立 ideas.sqlite3 存储 · 自动提取每日精读 §13 Follow-up 设想 · 保留不可变原始摘录与完整版本历史'),
  );
  const hRight = el('div', 'header-actions');
  const btnSync = el('button', 'btn btn-sm', '同步论文 §13');
  btnSync.type = 'button';
  btnSync.addEventListener('click', async () => {
    try {
      const r = await api.post('/api/ideas/sync-from-papers', { paper_id: null });
      showToast(`同步完成：新增 ${r.created} 条灵感，跳过 ${r.skipped_existing} 条已有`, 'ok');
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
  hRight.append(btnSync, btnNew);
  header.append(hLeft, hRight);
  root.appendChild(header);

  const split = el('div', 'ideas-split');
  const listCol = el('div', 'card glass-card');
  const editorCol = el('div', 'card glass-card');
  split.append(listCol, editorCol);
  root.appendChild(split);

  async function loadList() {
    const res = await api.get('/api/ideas?limit=100');
    ideas = res.items || [];
    listCol.textContent = '';
    listCol.appendChild(el('div', 'card-title', `全部灵感 (${ideas.length})`));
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
    if (!ideas.length) stack.appendChild(el('div', 'card-meta', '暂无灵感，点击「同步论文 §13」或「+ 新建灵感」'));
    listCol.appendChild(stack);

    const targetId = selectedId ? Number(selectedId) : activeIdea ? activeIdea.id : ideas[0] ? ideas[0].id : null;
    if (targetId) await selectIdea(targetId);
    else {
      editorCol.textContent = '';
      editorCol.appendChild(el('div', 'card-meta', '选择左侧灵感开始编辑或查看版本历史'));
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
    const delBtn = el('button', 'btn btn-sm btn-ghost', '归档删除');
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
        el('span', 'badge badge-strong', '不可变原始 §13 摘录 (只读)'),
        el('span', 'card-meta', activeIdea.paper_title || ''),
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
    const statusSel = document.createElement('select');
    statusSel.className = 'select';
    statusSel.style.width = '180px';
    [
      ['seed', 'Seed · 初始构想'],
      ['validating', 'Validating · 验证中'],
      ['experimenting', 'Experimenting · 实验中'],
      ['archived', 'Archived · 已归档'],
    ].forEach(([v, l]) => {
      const o = Object.assign(document.createElement('option'), { value: v, textContent: l });
      if (v === activeIdea.status) o.selected = true;
      statusSel.appendChild(o);
    });
    const tagsInput = Object.assign(document.createElement('input'), {
      className: 'input',
      style: 'flex:1',
      value: (activeIdea.tags || []).join(', '),
      placeholder: '标签（逗号分隔）',
    });
    row2.append(statusSel, tagsInput);

    const bodyArea = Object.assign(document.createElement('textarea'), {
      className: 'textarea',
      style: 'min-height:200px;font-family:var(--font-mono);font-size:13px;',
      value: activeIdea.body || '',
    });

    const saveRow = el('div', 'card-head');
    saveRow.appendChild(
      el('span', 'card-meta', `最近设备: ${activeIdea.updated_by_device || 'server'} · ${formatRelativeTime(activeIdea.updated_at)}`),
    );
    const saveBtn = el('button', 'btn btn-primary btn-sm', '保存新版本');
    saveBtn.type = 'button';
    saveBtn.addEventListener('click', async () => {
      try {
        const updated = await api.patch(`/api/ideas/${activeIdea.id}`, {
          base_revision: activeIdea.revision,
          title: titleInput.value.trim(),
          body: bodyArea.value,
          status: statusSel.value,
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

  const header = el('div', 'view-header');
  const hLeft = el('div');
  hLeft.append(
    el('h1', 'view-title', '训练实验遥测 & 多机 NVIDIA GPU 监控'),
    el('p', 'view-sub', '支持本机 nvidia-smi、远程 SSH 节点与轻量 HTTP Push Agent 实时汇聚'),
  );
  const hRight = el('div', 'header-actions');
  hRight.append(sourceBadge(nodesRes));
  if (nodesRes.is_demo) hRight.append(el('span', 'badge badge-warn', 'Demo 演示数据（接入真实 GPU 后自动切换）'));
  const copyAgentBtn = el('button', 'btn btn-sm', '复制远程 GPU 上报命令');
  copyAgentBtn.type = 'button';
  copyAgentBtn.addEventListener('click', async () => {
    const cmd = `curl -fsSL ${window.location.origin}/api/telemetry/agent-script -o gpu_push_agent.py && python3 gpu_push_agent.py --server ${window.location.origin} --node gpu-node-1 --interval 10`;
    await navigator.clipboard.writeText(cmd).catch(() => {});
    showToast('已复制 gpu_push_agent.py 启动命令', 'ok');
  });
  hRight.append(copyAgentBtn);
  header.append(hLeft, hRight);
  root.appendChild(header);

  // GPU Nodes Grid
  const grid = el('div', 'bento-grid');
  (nodesRes.items || []).forEach((node) => {
    const card = el('section', 'card glass-card span-6');
    const head = el('div', 'card-head');
    head.append(
      el('h2', 'card-title', `${node.name} (${node.kind})`),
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
  runsCard.appendChild(el('h2', 'card-title', '训练实验指标曲线 (POST /api/telemetry/metrics)'));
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

  const header = el('div', 'view-header');
  const hLeft = el('div');
  hLeft.append(
    el('h1', 'view-title', 'CCF A 顶会截稿日历'),
    el('p', 'view-sub', '同步 CCFDDL 数据集 · 聚焦 CVPR / ICCV / NeurIPS / ICML / ICLR / AAAI / IJCAI / ACL / SIGGRAPH / ACM MM'),
  );
  const hRight = el('div', 'header-actions');
  hRight.append(sourceBadge(res));
  const refBtn = el('button', 'btn btn-sm', '同步 CCFDDL');
  refBtn.type = 'button';
  refBtn.addEventListener('click', async () => {
    try {
      await api.post('/api/deadlines/refresh', {});
      showToast('已启动 CCFDDL 同步任务', 'ok');
      setTimeout(() => renderDeadlines(root), 1500);
    } catch (e) {
      showToast(e.message, 'warn');
    }
  });
  hRight.append(refBtn);
  header.append(hLeft, hRight);
  root.appendChild(header);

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
        el('div', 'card-meta mono', `摘要截止: ${formatLocalTime(d.abstract_deadline_utc)} (原时区: ${d.original_abstract_text || ''} ${d.original_timezone})`),
      );
    }
    meta.appendChild(
      el('div', 'mono', `全文截止: ${formatLocalTime(d.deadline_utc)} (原时区: ${d.original_deadline_text || 'TBD'} ${d.original_timezone})`),
    );
    if (d.conf_dates || d.place) {
      meta.appendChild(el('div', 'card-meta', `${d.conf_dates || ''} ${d.place ? '· ' + d.place : ''}`));
    }
    card.appendChild(meta);

    const foot = el('div', 'card-head card-foot');
    foot.appendChild(el('span', 'badge badge-strong', `CCF ${d.ccf_rank || 'A'}`));
    if (d.link) {
      const a = el('a', 'btn btn-sm', '官网核对 ↗');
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

  const header = el('div', 'view-header');
  const hLeft = el('div');
  hLeft.append(
    el('h1', 'view-title', '科技快讯'),
    el('p', 'view-sub', '机器之心 (Wechat-Scholar RSS / 自定义中继) + 在花科技圈 (Telegram 公开频道，免登录)'),
  );
  const hRight = el('div', 'header-actions');
  const badgeSlot = el('span');
  const refBtn = el('button', 'btn btn-sm', '刷新快讯');
  refBtn.type = 'button';
  refBtn.addEventListener('click', async () => {
    try {
      await api.post('/api/news/refresh', {});
      showToast('正在后台刷新科技快讯…', 'ok');
      setTimeout(load, 1500);
    } catch (e) {
      showToast(e.message, 'warn');
    }
  });
  hRight.append(badgeSlot, refBtn);
  header.append(hLeft, hRight);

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

  const list = el('div', 'editorial-grid');
  root.append(header, filterRow, list);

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
        const ext = el('a', 'btn btn-sm', '查看原文 ↗');
        ext.href = item.url;
        ext.target = '_blank';
        ext.rel = 'noopener noreferrer';
        const saveIdea = el('button', 'btn btn-sm', '摘录到 Idea Bank');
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

  const header = el('div', 'view-header');
  const hLeft = el('div');
  hLeft.append(
    el('h1', 'view-title', 'iPhone 桌面 & 锁屏小组件 (Scriptable)'),
    el('p', 'view-sub', '免 Apple 开发者账号 · /api/widget 轻量聚合与离线缓存 · 自动跟随 iOS 深浅色'),
  );
  const hRight = el('div', 'header-actions');
  hRight.append(el('span', `badge ${byteSize <= 2048 ? 'badge-ok' : 'badge-warn'} mono`, `Payload ${byteSize} bytes (~${(byteSize / 1024).toFixed(2)} KB)`));

  const toggleMode = el('button', 'btn btn-sm', previewDark ? '切换浅色预览' : '切换深色预览');
  toggleMode.type = 'button';
  const copyScriptBtn = el('button', 'btn btn-sm btn-primary', '一键复制已注入地址的 Scriptable 脚本');
  copyScriptBtn.type = 'button';
  copyScriptBtn.addEventListener('click', async () => {
    try {
      const serverUrl = urlInput.value.trim() || window.location.origin;
      const scriptText = await api.getText(`/api/widget/script?server=${encodeURIComponent(serverUrl)}`);
      await navigator.clipboard.writeText(scriptText);
      showToast('已复制 Scriptable 脚本（服务器地址已自动注入）', 'ok', 3400);
    } catch (e) {
      showToast(`复制失败：${e.message}`, 'crit');
    }
  });
  hRight.append(toggleMode, copyScriptBtn);
  header.append(hLeft, hRight);
  root.appendChild(header);

  const cfgCard = el('div', 'card glass-card');
  const urlInput = Object.assign(document.createElement('input'), {
    className: 'input mono',
    value: window.location.origin,
    placeholder: '你的 Research Hub 访问地址，如 https://hub.local 或 http://192.168.1.10:8765',
  });
  cfgCard.append(
    el('div', 'card-title', '自动注入服务器地址'),
    urlInput,
    el('div', 'card-meta', '在 iPhone 安装免费 App「Scriptable」→ 新建脚本并粘贴 → 在主屏幕或锁屏添加 Scriptable 小组件并选中该脚本即可。'),
  );
  root.appendChild(cfgCard);

  const previewWrap = el('div', 'widget-grid');
  function drawPreviews() {
    previewWrap.textContent = '';
    [
      ['large', '大号 Large · 完整 Bento 总览'],
      ['medium', '中号 Medium · 额度 + GPU + 截稿'],
      ['small', '小号 Small · 核心指标'],
      ['lock', '锁屏矩形 · Lock Screen'],
    ].forEach(([sz, label]) => {
      const col = el('div', 'card glass-card');
      col.append(el('div', 'card-title', label), renderIosWidgetPreview(payload, sz, previewDark));
      previewWrap.appendChild(col);
    });
  }
  toggleMode.addEventListener('click', () => {
    previewDark = !previewDark;
    toggleMode.textContent = previewDark ? '切换浅色预览' : '切换深色预览';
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
  const header = el('div', 'view-header');
  header.append(
    Object.assign(el('div'), {
      innerHTML: '',
    }),
  );
  header.firstChild.append(
    el('h1', 'view-title', '系统设置 · Zotero 双模式 · 跨端同步'),
    el('p', 'view-sub', '纯无色 Liquid Glass 外观锁定、Zotero API / WebDAV 归档与安全访问配置'),
  );
  root.appendChild(header);

  if (settingsRes.warnings && settingsRes.warnings.length) {
    root.appendChild(el('div', 'banner banner-warn', `安全提示: ${settingsRes.warnings.join(', ')}`));
  }

  // 1. Appearance 3-State Liquid Glass Segmented Control + iOS Native Switches
  const themeCard = el('section', 'card glass-card');
  themeCard.appendChild(el('h2', 'card-title', '外观与交互行为 (Liquid Glass)'));
  const modes = [
    ['system', '跟随系统'],
    ['light', '浅色玻璃'],
    ['dark', '深色玻璃'],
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

  function makeSwitchRow(title, desc, checked, onToggle) {
    const row = el('div', 'switch-row');
    const copy = el('div', 'switch-copy');
    copy.append(el('span', 'switch-title', title), el('span', 'switch-desc', desc));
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
    row.append(copy, sw);
    return row;
  }

  const pauseChecked = !s.quota || s.quota.pause_all_on_exhaustion !== false;
  const autoReadChecked = !s.papers || (s.papers.auto_read_count === undefined ? true : Number(s.papers.auto_read_count) > 0);
  const swList = el('div', 'list-stack');
  swList.append(
    makeSwitchRow(
      '任一 Agent 额度耗尽时自动暂停全局任务',
      '触发阈值（默认 98%）后自动暂停多 Agent 协作与后台生成，等待额度重置',
      pauseChecked,
      async (val) => {
        await api.put('/api/settings', { quota: { pause_all_on_exhaustion: val } });
        showToast(val ? '已开启额度耗尽全局自动暂停' : '已关闭全局自动暂停（仅阻断耗尽 Agent）', 'ok', 2200);
      },
    ),
    makeSwitchRow(
      '每日雷达刷新后后台自动生成 14 节精读并归档 §13',
      '关闭浏览器也可在后台完成精读，并自动将 Follow-up 设想写入 ideas.sqlite3',
      autoReadChecked,
      async (val) => {
        await api.put('/api/settings', { papers: { auto_read_count: val ? 3 : 0 } });
        showToast(val ? '已开启后台自动精读（每日 Top 3）' : '已关闭后台自动精读', 'ok', 2200);
      },
    ),
  );
  themeCard.appendChild(swList);
  root.appendChild(themeCard);

  // 2. Zotero Dual-Mode Archiving
  const zCard = el('section', 'card glass-card');
  const zHead = el('div', 'card-head');
  zHead.append(
    el('h2', 'card-title', 'Zotero 双模式文献归档'),
    el('span', 'badge badge-strong', `当前模式: ${zotRes.effective_mode || 'none'}`),
  );
  zCard.appendChild(zHead);

  const z = s.zotero || {};
  const zMode = document.createElement('select');
  zMode.className = 'select';
  [
    ['auto', '自动选择（优先 Official Web API，否则 WebDAV）'],
    ['api', '官方 Web API 模式（服务端直连，免电脑在线）'],
    ['webdav', 'WebDAV 收件箱模式（免 API Key + Mac 自动补同步）'],
  ].forEach(([v, l]) => {
    const o = Object.assign(document.createElement('option'), { value: v, textContent: l });
    if (v === z.mode) o.selected = true;
    zMode.appendChild(o);
  });

  const zLibId = Object.assign(document.createElement('input'), { className: 'input', value: z.library_id || '', placeholder: 'Zotero Library ID (数字)' });
  const zApiKey = Object.assign(document.createElement('input'), {
    className: 'input',
    type: 'password',
    placeholder: z.api_key && z.api_key.has_value ? `已配置 (${z.api_key.masked}) — 留空保持不变` : 'Zotero Web API Key',
  });
  const zDavUrl = Object.assign(document.createElement('input'), { className: 'input', value: z.webdav_url || '', placeholder: 'WebDAV URL (例如 https://dav.jianguoyun.com/dav/)' });
  const zDavUser = Object.assign(document.createElement('input'), { className: 'input', value: z.webdav_user || '', placeholder: 'WebDAV 用户名' });
  const zDavPass = Object.assign(document.createElement('input'), {
    className: 'input',
    type: 'password',
    placeholder: z.webdav_password && z.webdav_password.has_value ? `已配置 (${z.webdav_password.masked}) — 留空保持不变` : 'WebDAV 应用密码',
  });
  const zDavInbox = Object.assign(document.createElement('input'), { className: 'input', value: z.webdav_inbox || 'ResearchHubInbox', placeholder: '收件箱目录名 (默认 ResearchHubInbox)' });

  const zActions = el('div', 'header-actions');
  const zSaveBtn = el('button', 'btn btn-primary btn-sm', '保存 Zotero 配置');
  zSaveBtn.type = 'button';
  zSaveBtn.addEventListener('click', async () => {
    const patch = {
      zotero: {
        mode: zMode.value,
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

  const zTestBtn = el('button', 'btn btn-sm', '测试当前模式连通');
  zTestBtn.type = 'button';
  zTestBtn.addEventListener('click', async () => {
    try {
      const m = zMode.value === 'auto' ? zotRes.effective_mode || 'webdav' : zMode.value;
      const r = await api.post('/api/zotero/test', { mode: m });
      showToast(r.ok ? `Zotero (${m}) 连通正常` : `测试失败：${r.detail}`, r.ok ? 'ok' : 'crit');
    } catch (e) {
      showToast(e.message, 'warn');
    }
  });

  const zCopyCmd = el('button', 'btn btn-sm', '复制 Mac 守护同步命令');
  zCopyCmd.type = 'button';
  zCopyCmd.addEventListener('click', async () => {
    await navigator.clipboard.writeText(zotRes.sync_command || 'python3 scripts/zotero_webdav_sync.py --watch').catch(() => {});
    showToast('已复制 WebDAV 同步命令', 'ok');
  });

  zActions.append(zSaveBtn, zTestBtn, zCopyCmd);
  const cmdPre = el('div', 'excerpt-box mono', zotRes.sync_command || 'python3 scripts/zotero_webdav_sync.py --watch');
  cmdPre.style.fontSize = '12px';

  zCard.append(zMode, zLibId, zApiKey, zDavUrl, zDavUser, zDavPass, zDavInbox, zActions, cmdPre);
  root.appendChild(zCard);

  // 3. Shortcut to Widget Studio
  const wCard = el('section', 'card glass-card');
  const wHead = el('div', 'card-head');
  wHead.append(
    el('h2', 'card-title', 'iPhone 桌面与锁屏小组件'),
    Object.assign(el('a', 'btn btn-sm btn-primary', '打开小组件实时预览 →'), { href: '#/settings/widget' }),
  );
  wCard.append(wHead, el('div', 'card-meta', '使用真实 /api/widget 数据实时预览 Large / Medium / Small / 锁屏矩形组件，并一键复制 Scriptable 脚本。'));
  root.appendChild(wCard);
}
