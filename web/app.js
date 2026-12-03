'use strict';

const icons = {
  settings: '<circle cx="12" cy="12" r="3"/><path d="M12 3v3m0 12v3M3 12h3m12 0h3M5.6 5.6l2.1 2.1m8.6 8.6 2.1 2.1m0-12.8-2.1 2.1m-8.6 8.6-2.1 2.1"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.8-3.8"/>',
  widget: '<rect x="3" y="3" width="8" height="8" rx="2.2"/><rect x="13" y="3" width="8" height="5" rx="1.8"/><rect x="13" y="10" width="8" height="11" rx="2.2"/><rect x="3" y="13" width="8" height="8" rx="2.2"/>',
  pin: '<path d="m9 3 10 3-2 2-.8 5.5 1.6 2.5-4.7-1.4-3 6.8 1-7.4L6 12.5l2.6-1.4 2.3-5L9 3Z"/>',
  minimize: '<path d="M5 12h14"/>',
  ideas:
    '<path d="M8 15a6 6 0 1 1 8 0c-1 .9-1.4 1.5-1.5 3h-5c-.1-1.5-.6-2.2-1.5-3Z"/><path d="M10 21h4m-2-5v-5m-2 1 2-1 2 1"/>',
  spark: '<path d="m12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5L12 3Z"/>',
  overview:
    '<rect x="3" y="3" width="7" height="7" rx="1.6"/><rect x="14" y="3" width="7" height="7" rx="1.6"/><rect x="3" y="14" width="7" height="7" rx="1.6"/><rect x="14" y="14" width="7" height="7" rx="1.6"/>',
  experiments: '<rect x="2.5" y="4" width="19" height="16" rx="3"/><path d="m6 9 3 3-3 3m6 0h5"/>',
  gpus: '<rect x="6" y="6" width="12" height="12" rx="2"/><rect x="9" y="9" width="6" height="6" rx="1"/><path d="M9 3v3m6-3v3m-6 12v3m6-3v3M3 9h3m-3 6h3m12-6h3m-3 6h3"/>',
  deadlines: '<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v5m10-5v5M3 11h18m-13 4h3"/>',
  papers:
    '<circle cx="12" cy="12" r="9"/><path d="M12 12 19 5m-3 8a4 4 0 1 1-5-5"/><circle cx="12" cy="12" r="1" fill="currentColor"/>',
  news: '<rect x="3" y="7" width="5" height="13" rx="1"/><path d="M8 7V4h13v14a2 2 0 0 1-2 2H6m5-12h7m-7 4h7m-7 4h4"/>',
  refresh:
    '<path d="M20 7v5h-5M4 17v-5h5"/><path d="M19 10a7.5 7.5 0 0 0-12-5L4 8m1 6a7.5 7.5 0 0 0 12 5l3-3"/>',
  close: '<path d="m6 6 12 12M18 6 6 18"/>',
  external: '<path d="M13 4h7v7m0-7-10 10m-1-9H6a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2h11a2 2 0 0 0 2-2v-3"/>',
  server:
    '<rect x="3" y="4" width="18" height="7" rx="2"/><rect x="3" y="14" width="18" height="7" rx="2"/><path d="M7 7.5h.1M7 17.5h.1m4-10h6m-6 10h6"/>',
  layers: '<path d="m12 3 9 5-9 5-9-5 9-5Zm-8 9 8 5 8-5m-16 5 8 5 8-5"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 6v6l4 2"/>',
  tune: '<path d="M4 7h7m4 0h5M4 17h3m4 0h9"/><circle cx="13" cy="7" r="2"/><circle cx="9" cy="17" r="2"/>',
  copy: '<rect x="8" y="8" width="12" height="13" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3"/>',
  link: '<path d="m10 14 4-4m-5 6-1 1a4 4 0 0 1-6-6l4-4a4 4 0 0 1 6 0m0 10a4 4 0 0 0 6 0l4-4a4 4 0 0 0-6-6l-1 1"/>'
};
const icon = (name) =>
  '<svg aria-hidden="true" viewBox="0 0 24 24" class="icon">' + (icons[name] || '') + '</svg>';
const el = (id) => document.getElementById(id);
const esc = (value) =>
  String(value ?? '').replace(
    /[&<>"']/g,
    (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]
  );
function safeUrl(raw) {
  try {
    const url = new URL(raw);
    return ['https:', 'http:'].includes(url.protocol) ? esc(url.href) : '';
  } catch {
    return '';
  }
}
function link(raw, label) {
  const url = safeUrl(raw);
  return url ? '<a href="' + url + '" target="_blank" rel="noopener noreferrer">' + esc(label) + '</a>' : '';
}
function formatDate(value, options) {
  if (!value || Number.isNaN(new Date(value).valueOf())) return '时间未知';
  return new Intl.DateTimeFormat('zh-CN', options).format(new Date(value));
}
const shortDate = (value) => formatDate(value, { month: 'short', day: 'numeric' });
const fullTime = (value) =>
  formatDate(value, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
    timeZoneName: 'short'
  });
const localClock = (value) =>
  formatDate(value, { hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23' });
const pages = {
  overview: ['总览', '科研工作台'],
  experiments: ['实验', '实验监控'],
  deadlines: ['截稿', '会议截稿'],
  papers: ['论文', '论文雷达'],
  news: ['快讯', '科技快讯'],
  ideas: ['灵感', 'Idea Bank'],
  settings: ['设置', '工作台设置']
};
const titles = {
  experiments: '实验监控',
  gpus: 'GPU 节点',
  deadlines: '会议截稿',
  papers: '论文雷达',
  news: '科技快讯'
};
const stateLabels = {
  running: '运行中',
  stale: '心跳中断',
  succeeded: '已完成',
  failed: '运行失败',
  interrupted: '已中断'
};
const readPage = () => (Object.hasOwn(pages, location.hash.slice(1)) ? location.hash.slice(1) : 'overview');
const runCommand = 'python3 -m experiments.agent run --name baseline -- python3 -u train.py';
const gpuCommand = 'python3 -m experiments.agent monitor';
let state = null;
let page = readPage();
let runFilter = 'all';
let newsFilter = '全部';
let newsPage = 1;
const NEWS_PAGE_SIZE = 8;
let quotaShowAll = false;
let refreshingQuota = false;
const relevantConferences = new Set([
  'CVPR',
  'ICCV',
  'NeurIPS',
  'ICML',
  'ICLR',
  'AAAI',
  'IJCAI',
  'ACL',
  'ACM SIGGRAPH',
  'SIGGRAPH',
  'SIGGRAPH Asia',
  'ACM MM'
]);
const isRelevantDeadline = (d) => relevantConferences.has(String(d?.conference || '').trim());
function firstParagraph(text) {
  const bylinePrefix = /^(?:机器之心(?:编辑部|报道|整理|编译)|(?:编辑|作者|撰文|编译|整理|来源|选自)\s*[｜|：:]\s*(?:[A-Za-z][A-Za-z._-]{0,18}|[\u4e00-\u9fff·]{2,8}))\s*/;
  const lines = String(text || '')
    .split(/\n+/)
    .map((s) => s.replace(/\s+/g, ' ').trim())
    .map((s) => {
      let cur = s;
      while (bylinePrefix.test(cur)) cur = cur.replace(bylinePrefix, '').trim();
      return cur;
    })
    .filter((s) => s && !s.includes('茶馆'));
  return lines[0] || '';
}
let lastSignature = '';
let fetching = false;
let dashboardTag = null;
let activeLog = null;
let fetchingLogs = false;
let toastTimer;
const dialog = el('detail');
document.querySelectorAll('[data-icon]').forEach((node) => {
  node.innerHTML = icon(node.dataset.icon);
});

const mobileTabs = ['overview', 'experiments', 'papers', 'deadlines', 'news'];
let lastHeaderPage = '';
let lastHeaderDate = '';

function renderHeader() {
  const dateStr = formatDate(new Date(), {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
    weekday: 'long'
  });
  if (dateStr !== lastHeaderDate) {
    lastHeaderDate = dateStr;
    el('local-date').textContent = dateStr;
  }
  if (page === lastHeaderPage) return;
  lastHeaderPage = page;
  el('navigation').innerHTML = Object.entries(pages)
    .map(
      ([key, [label]]) =>
        '<a class="nav-link" href="#' +
        key +
        '" ' +
        (page === key ? 'aria-current="page"' : '') +
        '>' +
        icon(key) +
        label +
        '</a>'
    )
    .join('');
  const tabbar = el('mobile-tabbar');
  if (tabbar) {
    tabbar.innerHTML = mobileTabs
      .map(
        (key) =>
          '<a href="#' +
          key +
          '" ' +
          (page === key ? 'aria-current="page"' : '') +
          '>' +
          icon(key) +
          '<span>' +
          pages[key][0] +
          '</span></a>'
      )
      .join('');
  }
  const mIdeas = el('mobile-ideas');
  const mSettings = el('mobile-settings');
  if (mIdeas) mIdeas.setAttribute('aria-pressed', String(page === 'ideas'));
  if (mSettings) mSettings.setAttribute('aria-pressed', String(page === 'settings'));
  el('crumb').textContent = pages[page][0];
  el('page-title').textContent = pages[page][1];
  document.title = pages[page][1] + ' · Research Hub';
}
function connection(ok, text) {
  // This compact view stays useful while the full workbench is closed.
  const running = state?.experiments.filter((r) => r.status === 'running').length;
  el('hud-dot').className = 'dot ' + (ok ? 'good' : 'warn');
  el('hud-status').textContent = ok && running != null ? running + ' 个实验运行中' : text;
  if (state) {
    el('hud-running').textContent = running;
    el('hud-gpus').textContent = state.gpus
      .filter((h) => h.online)
      .reduce((sum, host) => sum + (host.gpus?.length || 0), 0);
    el('hud-papers').textContent = state.papers.length;
    const next = state.deadlines
      .filter((item) => isRelevantDeadline(item) && Date.parse(item.deadline) > Date.now())
      .sort((a, b) => Date.parse(a.deadline) - Date.parse(b.deadline))[0];
    el('hud-next-due').textContent = next
      ? [next.title, shortDate(next.deadline), dueLabel(Date.parse(next.deadline) - Date.now())].join(' · ')
      : '暂无待截稿会议';
  }
  el('connection').innerHTML =
    '<i class="dot ' + (ok ? 'good' : 'warn') + '"></i><span>' + esc(text) + '</span>';
}
function footer(note, label, action, id = '') {
  return (
    '<div class="panel-footer"><span class="source-note">' +
    esc(note) +
    '</span><button class="button-link" type="button" data-action="' +
    action +
    '" data-id="' +
    esc(id) +
    '">' +
    esc(label) +
    '</button></div>'
  );
}
function panel(key, meta, contents) {
  return (
    '<section data-type="' +
    key +
    '" class="panel"><div class="panel-inner"><div class="panel-heading"><div class="panel-title"><span class="title-icon">' +
    icon(key) +
    '</span><h2>' +
    titles[key] +
    '</h2></div><span class="meta">' +
    esc(meta) +
    '</span></div>' +
    contents +
    '</div></section>'
  );
}
function emptyRow(symbol, title, description) {
  return (
    '<div class="empty-row">' +
    icon(symbol) +
    '<div><strong>' +
    esc(title) +
    '</strong><p>' +
    esc(description) +
    '</p></div></div>'
  );
}
function runCategory(r) {
  if (r.status === 'running') return 'running';
  if (r.status === 'succeeded') return 'succeeded';
  return 'other';
}
function percent(value) {
  return value != null && Number.isFinite(Number(value)) ? Math.min(100, Math.max(0, Number(value))) : null;
}
function progressBar(value, label, extraClass = '') {
  const val = percent(value);
  if (val === null) return '';
  const level = val >= 95 ? ' is-critical' : val >= 85 ? ' is-high' : '';
  return (
    '<div class="meter' +
    (extraClass ? ' ' + extraClass : '') +
    level +
    '" role="progressbar" aria-label="' +
    esc(label) +
    '" aria-valuenow="' +
    val +
    '" aria-valuemin="0" aria-valuemax="100"><i style="width:' +
    val +
    '%"></i></div>'
  );
}
function formatElapsed(startedAt, finishedAt) {
  const start = Date.parse(startedAt);
  if (Number.isNaN(start)) return '';
  const end = finishedAt ? Date.parse(finishedAt) : Date.now();
  const sec = Math.max(0, Math.floor((end - start) / 1000));
  if (sec < 60) return sec + 's';
  const min = Math.floor(sec / 60);
  if (min < 60) return min + 'm';
  const hr = Math.floor(min / 60);
  return hr + 'h ' + (min % 60) + 'm';
}
function experimentPanel(full = false) {
  const all = state.experiments;
  const counts = { running: 0, succeeded: 0, other: 0 };
  all.forEach((run) => counts[runCategory(run)]++);
  const stats = Object.entries({ running: '运行中', succeeded: '已完成', other: '异常' })
    .map(
      ([key, label]) =>
        '<button type="button" data-action="run-filter" data-id="' +
        key +
        '" aria-pressed="' +
        (runFilter === key) +
        '"><strong class="stat-number">' +
        counts[key] +
        '</strong><span class="stat-label">' +
        label +
        '</span></button>'
    )
    .join('');
  let content = '<div class="statline">' + stats + '</div>';
  const list = all.filter((r) => runFilter === 'all' || runCategory(r) === runFilter);
  if (all.length === 0) {
    content +=
      '<div class="console"><div class="console-bar"><span class="mac-dots" aria-hidden="true"><i></i><i></i><i></i></span><span class="console-title">experiment.log</span><button type="button" class="console-copy" data-action="copy" data-id="run">' +
      icon('copy') +
      '复制</button></div><div class="console-body"><div class="code-comment"># 等待首个实验注册</div><div class="code-line"><span class="prompt">$ </span>' +
      esc(runCommand) +
      '</div></div></div>';
  } else if (!list.length) {
    content += emptyRow('experiments', '暂无此状态的实验', '再次点选当前状态可以查看全部实验。');
  } else {
    content += list
      .slice(0, full ? undefined : 3)
      .map((r) => {
        const value = percent(r.progress);
        const logs = Array.isArray(r.logs) ? r.logs.slice(-2).join('\n') : '';
        const elapsed = formatElapsed(r.started_at, r.finished_at);
        const pillClass =
          r.status === 'running'
            ? 'is-running'
            : r.status === 'succeeded'
              ? 'is-succeeded'
              : r.status === 'failed'
                ? 'is-failed'
                : 'is-stale';
        return (
          '<button class="experiment" data-action="run" data-id="' +
          esc(r.id) +
          '"><span class="device-row"><strong>' +
          esc(r.name) +
          '</strong><span class="status-pill ' +
          pillClass +
          '">' +
          esc(stateLabels[r.status] || r.status) +
          '</span></span><span class="item-meta">' +
          [r.host, elapsed ? '耗时 ' + elapsed : '', value !== null ? value.toFixed(1) + '%' : '']
            .filter(Boolean)
            .map(esc)
            .join(' · ') +
          '</span>' +
          progressBar(value, '实验进度') +
          (logs ? '<pre class="log-excerpt">' + esc(logs) + '</pre>' : '') +
          '</button>'
        );
      })
      .join('');
  }
  content +=
    !full && all.length > 3
      ? footer(all.length + ' 个实验', '查看全部', 'page', 'experiments')
      : footer('实验启动时自动注册', '接入实验', 'setup');
  return panel('experiments', all.length + ' 个实验', content);
}
function gpuPanel() {
  const hosts = state.gpus;
  const online = hosts.filter((h) => h.online).length;
  let content = hosts
    .map(
      (h) =>
        '<div class="device"><div class="device-row"><strong>' +
        esc(h.name || h.id) +
        '</strong><span class="status-pill ' +
        (h.online ? 'is-online' : '') +
        '"><i class="dot ' +
        (h.online ? 'good' : '') +
        '"></i>' +
        (h.online ? '在线' : '离线') +
        '</span></div>' +
        (h.gpus || [])
          .map((g) => {
            const utilVal = percent(g.utilization);
            const vramPct =
              g.memory_total_mb > 0 && g.memory_used_mb != null
                ? percent((g.memory_used_mb / g.memory_total_mb) * 100)
                : null;
            const mem =
              g.memory_total_mb > 0
                ? (g.memory_used_mb != null ? (g.memory_used_mb / 1024).toFixed(1) : '?') +
                  ' / ' +
                  (g.memory_total_mb / 1024).toFixed(1) +
                  ' GiB'
                : '未报告';
            const busyState = !h.online
              ? '离线'
              : utilVal === null
                ? '未知'
                : utilVal <= 5 && (vramPct === null || vramPct <= 10)
                  ? '空闲'
                  : '繁忙';
            const extras = [
              g.temperature_c != null ? g.temperature_c + '°C' : '',
              g.power_w != null ? Math.round(g.power_w) + 'W' : ''
            ]
              .filter(Boolean)
              .join(' · ');
            return (
              '<div class="gpu-line"><div class="gpu-header"><span>GPU ' +
              esc(g.index) +
              ' · ' +
              esc(g.name) +
              '</span><span class="status-pill ' +
              (busyState === '空闲' ? 'is-running' : busyState === '繁忙' ? 'is-busy' : '') +
              '">' +
              esc(busyState) +
              (extras ? ' · ' + esc(extras) : '') +
              '</span></div><div class="gpu-metrics-grid"><div class="gpu-metric-item"><div class="gpu-metric-label"><span>算力利用率</span><b>' +
              (utilVal !== null ? utilVal.toFixed(0) + '%' : '未知') +
              '</b></div>' +
              progressBar(utilVal, 'GPU 利用率') +
              '</div><div class="gpu-metric-item"><div class="gpu-metric-label"><span>显存占用</span><b>' +
              esc(mem) +
              '</b></div>' +
              progressBar(vramPct, '显存占用', 'is-vram') +
              '</div></div></div>'
            );
          })
          .join('') +
        (h.note ? '<p class="empty-message">' + esc(h.note) + '</p>' : '') +
        '<span class="item-meta">心跳 ' +
        esc(fullTime(h.updated_at)) +
        '</span></div>'
    )
    .join('');
  if (!hosts.length)
    content = emptyRow('server', '等待 GPU 节点', '连接实验服务器后可查看显存、温度和利用率。');
  return panel(
    'gpus',
    online + ' / ' + hosts.length + ' 在线',
    content + footer('NVIDIA GPU 遥测', '节点接入', 'setup')
  );
}
function dueLabel(ms) {
  const hours = Math.ceil(ms / 3600000);
  if (hours <= 0) return '已截止';
  if (hours < 24) return hours + ' 小时内';
  return '剩 ' + Math.ceil(hours / 24) + ' 天';
}
function deadlinePanel(full = false) {
  const feed = state.sources.deadlines || {};
  const entries = state.deadlines
    .filter((d) => isRelevantDeadline(d) && Date.parse(d.deadline) > Date.now())
    .sort((a, b) => Date.parse(a.deadline) - Date.parse(b.deadline));
  let content = '';
  if (entries.length) {
    content +=
      '<div class="list">' +
      entries
        .slice(0, full ? undefined : 4)
        .map((d) => {
          const left = Date.parse(d.deadline) - Date.now();
          const tier = left < 3 * 86400000 ? 'urgent' : left < 14 * 86400000 ? 'soon' : '';
          const absFuture = d.abstract_deadline && Date.parse(d.abstract_deadline) > Date.now();
          return (
            '<button class="list-item" type="button" data-action="deadline" data-id="' +
            esc(d.id) +
            '"><span class="date-tile' +
            (tier ? ' is-' + tier : '') +
            '"><small>' +
            esc(formatDate(d.deadline, { month: 'short' })) +
            '</small><b>' +
            esc(new Date(d.deadline).getDate()) +
            '</b></span><span class="item-content"><span class="item-title">' +
            esc(d.title) +
            '</span><span class="item-meta">' +
            [
              d.round || 'CCF A',
              formatDate(d.deadline, { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }),
              absFuture ? '摘要 ' + shortDate(d.abstract_deadline) : ''
            ]
              .filter(Boolean)
              .map(esc)
              .join(' · ') +
            '</span></span><span class="deadline-count ' +
            tier +
            '">' +
            esc(dueLabel(left)) +
            '</span></button>'
          );
        })
        .join('') +
      '</div>';
  } else {
    content += emptyRow('deadlines', '暂无待截稿会议', feed.message || '等待来源同步最新的 AI / 视觉 / 图形学 CCF A 会议信息。');
  }
  const metaText = 'AI · 视觉 · 图形学 · ' + entries.length + ' 项';
  content += footer(
    sourceTime(feed),
    full ? '查看来源' : '全部 ' + entries.length + ' 项',
    full ? 'source' : 'page',
    'deadlines'
  );
  return panel('deadlines', metaText, content);
}
function sourceTime(feed = {}) {
  if (feed.status && !['ok', 'ready'].includes(feed.status))
    return (
      { error: '同步失败', partial: '部分同步', pending: '等待同步', stale: '使用缓存' }[feed.status] ||
      '检查来源'
    );
  const time = feed.updated_at || feed.updatedAt;
  return time ? '更新于 ' + shortDate(time) : '等待同步';
}
function paperPanel(full = false) {
  const feed = state.sources.papers || {};
  let content = full
    ? '<div class="radar-strip"><span class="radar-dot" aria-hidden="true"></span><strong>具身智能每日精选</strong><span class="radar-criteria">CCF A · Spotlight / Oral</span></div>'
    : '';
  if (state.papers.length) {
    content +=
      '<div class="list">' +
      state.papers
        .slice(0, full ? undefined : 3)
        .map(
          (p) =>
            '<button type="button" class="paper-entry" data-action="paper" data-id="' +
            esc(p.id) +
            '"><span class="paper-tags"><span class="tag is-venue">' +
            esc(p.venue) +
            '</span><span class="tag">' +
            esc(p.award) +
            '</span></span><strong>' +
            esc(p.title) +
            '</strong><span class="item-meta">' +
            esc(p.date || '') +
            ' · ' +
            (p.summaryStatus === 'ready'
              ? '中文精读'
              : p.summaryStatus === 'error'
                ? '解读生成失败'
                : '等待生成解读') +
            '</span></button>'
        )
        .join('') +
      '</div>';
  } else {
    content += emptyRow(
      'layers',
      feed.status === 'error' ? '论文来源同步失败' : '暂无已核验的入选论文',
      feed.message || '每日核对会议展示等级，按设置的篇数收录。'
    );
  }
  content +=
    !full && state.papers.length > 3
      ? footer(sourceTime(feed), '全部 ' + state.papers.length + ' 篇', 'page', 'papers')
      : footer(sourceTime(feed), '筛选与来源', 'source', 'papers');
  return panel('papers', full ? state.papers.length + ' 篇入选' : state.papers.length + ' 篇 · CCF A 精选', content);
}
function newsPanel(full = false) {
  const sources = state.sources.news || [];
  const filters = [...new Set(['全部', '机器之心', '在花科技圈', ...sources.map((s) => s.name)])];
  const filtered = state.news.filter((n) => newsFilter === '全部' || newsFilter === n.source);
  const totalPages = Math.max(1, Math.ceil(filtered.length / NEWS_PAGE_SIZE));
  if (newsPage > totalPages) newsPage = totalPages;
  if (newsPage < 1) newsPage = 1;
  const pageItems = full
    ? filtered.slice((newsPage - 1) * NEWS_PAGE_SIZE, newsPage * NEWS_PAGE_SIZE)
    : filtered.slice(0, 2);
  let content =
    '<div class="pills news-segment" role="group" aria-label="筛选新闻来源">' +
    filters
      .map(
        (source) =>
          '<button class="chip" type="button" data-action="news-filter" data-id="' +
          esc(source) +
          '" aria-pressed="' +
          (newsFilter === source) +
          '">' +
          esc(source) +
          '</button>'
      )
      .join('') +
    '</div>';
  content +=
    '<div class="list">' +
    pageItems
      .map((n) => {
        const para = firstParagraph(n.excerpt);
        return (
          '<button class="list-item news-item-row" type="button" data-action="news-item" data-id="' +
          esc(n.id) +
          '"><span class="item-content"><span class="item-title">' +
          esc(n.title) +
          '</span>' +
          (para
            ? '<span class="item-excerpt' + (full ? ' is-full' : '') + '">' + esc(para) + '</span>'
            : '') +
          '<span class="item-meta">' +
          esc(n.source) +
          ' · ' +
          esc(shortDate(n.published_at)) +
          '</span></span></button>'
        );
      })
      .join('') +
    '</div>';
  if (!filtered.length) content += emptyRow('news', '暂无文章', '此来源尚未同步到文章，详情可查看来源状态。');
  if (full && totalPages > 1) {
    content +=
      '<nav class="news-pagination" aria-label="快讯分页">' +
      '<button type="button" class="chip" data-action="news-page" data-id="' +
      (newsPage - 1) +
      '" ' +
      (newsPage <= 1 ? 'disabled' : '') +
      '>‹ 上一页</button>' +
      '<span class="news-page-indicator">第 ' +
      newsPage +
      ' / ' +
      totalPages +
      ' 页 · 共 ' +
      filtered.length +
      ' 条</span>' +
      '<button type="button" class="chip" data-action="news-page" data-id="' +
      (newsPage + 1) +
      '" ' +
      (newsPage >= totalPages ? 'disabled' : '') +
      '>下一页 ›</button></nav>';
  }
  const issues = sources.filter((s) => s.status !== 'ok').length;
  content +=
    !full && filtered.length > 3
      ? footer(issues ? issues + ' 个来源待检查' : sources.length + ' 个来源', '全部 ' + filtered.length + ' 条', 'page', 'news')
      : footer(issues ? issues + ' 个来源待检查' : sources.length + ' 个来源', '来源状态', 'source', 'news');
  return panel('news', filtered.length + ' 条', content);
}
const quotaWindowNames = {
  primary: '主窗口',
  secondary: '次窗口',
  five_hour: '5h 窗口',
  seven_day: '周窗口',
  seven_day_opus: 'Opus 周',
  seven_day_sonnet: 'Sonnet 周',
  requests: '请求数',
  tokens: 'Tokens',
  'input-tokens': '输入 Token',
  'output-tokens': '输出 Token',
  'project-tokens': '项目 Token'
};
const quotaStatusText = {
  observed: '实时观测',
  stale: '已过期',
  unknown: '待观测',
  unconfigured: '未配置'
};
function resetCountdown(raw) {
  if (!raw) return '';
  const ms = Date.parse(raw) - Date.now();
  if (Number.isNaN(ms)) return '';
  if (ms <= 0) return '已重置';
  const mins = Math.ceil(ms / 60000);
  if (mins < 60) return mins + 'm 后重置';
  const hrs = Math.floor(mins / 60);
  if (hrs < 48) return hrs + 'h' + (mins % 60 ? ' ' + (mins % 60) + 'm' : '') + ' 后重置';
  return Math.ceil(hrs / 24) + ' 天后重置';
}
function agentQuotaPanel() {
  const all = Array.isArray(state.quota) ? state.quota : [];
  const configured = all.filter((q) => q.configured);
  const visible = quotaShowAll || !configured.length ? all : configured;
  const observedCount = configured.filter((q) => q.status === 'observed').length;
  const showRemaining = window.HubPreferences?.get?.().quota_display === 'remaining';
  const cards = visible
    .map((q) => {
      const windows = Array.isArray(q.windows) ? q.windows : [];
      const maxUsed = windows.reduce(
        (acc, w) => (Number.isFinite(w.used_percent) ? Math.max(acc, w.used_percent) : acc),
        -1
      );
      const pillClass = !q.configured
        ? ''
        : maxUsed >= 95
          ? 'is-failed'
          : maxUsed >= 75 || q.status === 'stale'
            ? 'is-stale'
            : q.status === 'observed'
              ? 'is-running'
              : '';
      const pillLabel = !q.configured
        ? '未配置'
        : maxUsed >= 95
          ? '已耗尽'
          : maxUsed >= 75
            ? '偏高'
            : quotaStatusText[q.status] || q.status;
      const sub =
        q.auth_mode === 'cli'
          ? '账号登录'
          : [q.account_label || '默认', q.base_url ? '中转' : '直连'].join(' · ');
      const winHtml = windows.length
        ? windows
            .slice(0, 3)
            .map((w) => {
              const used = Number.isFinite(w.used_percent) ? Math.min(100, Math.max(0, w.used_percent)) : null;
              const displayPct = used === null ? null : showRemaining ? 100 - used : used;
              const barCls = used !== null && used >= 95 ? 'is-critical' : used !== null && used >= 75 ? 'is-high' : '';
              const reset = resetCountdown(w.reset_at);
              const valText =
                displayPct !== null
                  ? (showRemaining ? '剩 ' : '') + Math.round(displayPct) + '%'
                  : w.remaining != null
                    ? '剩 ' + w.remaining + (w.limit != null ? '/' + w.limit : '')
                    : '未知';
              return (
                '<div class="agent-win-row"><div class="agent-win-meta"><span>' +
                esc(quotaWindowNames[w.name] || w.name) +
                (reset ? ' · ' + esc(reset) : '') +
                '</span><b>' +
                esc(valText) +
                '</b></div>' +
                (used !== null
                  ? '<div class="meter ' +
                    barCls +
                    '"><i style="width:' +
                    (showRemaining ? 100 - used : used).toFixed(1) +
                    '%"></i></div>'
                  : '') +
                '</div>'
              );
            })
            .join('')
        : '<p class="agent-win-empty">' +
          esc(q.configured ? '已就绪 · 点击「检测额度」或对话后自动读取' : q.auth_mode === 'cli' ? '未检测到本机 CLI 登录' : '前往设置配置 API Key / 中转站') +
          '</p>';
      return (
        '<button type="button" class="agent-quota-card' +
        (q.configured ? '' : ' is-unconfigured') +
        '" data-action="open-quota-provider" data-id="' +
        esc(q.id) +
        '"><div class="agent-card-head"><div class="agent-card-title"><strong class="agent-card-name">' +
        esc(q.label.replace('（账号登录）', '')) +
        '</strong><span class="agent-card-sub">' +
        esc(sub) +
        '</span></div><span class="status-pill ' +
        pillClass +
        '">' +
        esc(pillLabel) +
        '</span></div><div class="agent-win-list' +
        (windows.length > 1 ? ' is-multi' : '') +
        '">' +
        winHtml +
        '</div></button>'
      );
    })
    .join('');
  return (
    '<section class="panel agent-hud-panel" data-type="quota"><div class="panel-inner">' +
    '<div class="panel-heading agent-hud-heading"><div class="panel-title"><span class="title-icon">' +
    icon('spark') +
    '</span><h2>AI Agent 实时额度</h2><span class="meta">' +
    configured.length +
    ' 个已连接' +
    (observedCount ? ' · ' + observedCount + ' 个有读数' : '') +
    '</span></div><div class="agent-hud-controls">' +
    '<button type="button" class="chip" data-action="quota-toggle-all" aria-pressed="' +
    quotaShowAll +
    '">' +
    (quotaShowAll ? '仅看已连接' : '全部 ' + all.length + ' 个渠道') +
    '</button>' +
    '<button type="button" class="chip" data-action="refresh-quota" ' +
    (refreshingQuota ? 'disabled' : '') +
    '>' +
    icon('refresh') +
    '<span>' +
    (refreshingQuota ? '检测中…' : '检测额度') +
    '</span></button></div></div>' +
    '<div class="agent-quota-grid">' +
    (cards || '<p class="muted">暂无 AI Agent 记录。</p>') +
    '</div></div></section>'
  );
}
function paint(force = false) {
  const panelsNode = el('panels');
  if (page === 'settings') {
    if (panelsNode.dataset.settings !== 'open') {
      panelsNode.dataset.settings = 'open';
      panelsNode.className = 'focused';
      window.HubPreferences.mount(panelsNode);
    }
    return;
  }
  if (panelsNode.dataset.settings) {
    delete panelsNode.dataset.settings;
    window.HubPreferences.clearPreview();
    panelsNode.replaceChildren();
    force = true;
  }
  if (!state) return;
  const signature = JSON.stringify([
    state.experiments,
    state.gpus,
    state.news,
    state.papers,
    state.deadlines,
    state.sources,
    state.ideas,
    state.quota,
    page,
    runFilter,
    newsFilter,
    newsPage,
    quotaShowAll,
    refreshingQuota
  ]);
  if (!force && signature === lastSignature) return;
  lastSignature = signature;
  const node = el('panels');
  const focused = node.contains(document.activeElement)
    ? [document.activeElement.dataset.action, document.activeElement.dataset.id]
    : null;
  node.className = page === 'overview' ? 'overview' : 'focused';
  if (page === 'overview') {
    node.innerHTML =
      agentQuotaPanel() +
      experimentPanel() +
      deadlinePanel() +
      paperPanel() +
      gpuPanel() +
      newsPanel() +
      window.IdeaBank.panel(state.ideas || [], false);
  } else {
    const panels = {
      experiments: () => experimentPanel(true) + gpuPanel(),
      deadlines: () => deadlinePanel(true),
      papers: () => paperPanel(true),
      news: () => newsPanel(true),
      ideas: () => window.IdeaBank.panel(state.ideas || [], true)
    };
    node.innerHTML = panels[page]();
  }
  if (focused)
    Array.from(node.querySelectorAll('[data-action]'))
      .find((b) => b.dataset.action === focused[0] && b.dataset.id === focused[1])
      ?.focus({ preventScroll: true });
}
async function sync() {
  if (fetching) return;
  fetching = true;
  const ctl = new AbortController();
  const timeout = setTimeout(() => ctl.abort(), 12000);
  el('refresh').disabled = true;
  try {
    const headers = dashboardTag ? { 'If-None-Match': dashboardTag } : {};
    const res = await fetch('/api/dashboard', { cache: 'no-store', headers, signal: ctl.signal });
    if (res.status === 304 && state) {
      connection(true, '同步于 ' + localClock(new Date()));
      el('notice').hidden = true;
      paint();
      return;
    }
    if (!res.ok) throw new Error('HTTP ' + res.status);
    const data = await res.json();
    if (!['experiments', 'gpus', 'deadlines', 'news', 'papers'].every((k) => Array.isArray(data[k])))
      throw new Error('数据格式异常');
    dashboardTag = res.headers.get('ETag');
    state = data;
    window.HubPreferences.apply(data.preferences);
    state.sources = state.sources || {};
    connection(true, '同步于 ' + localClock(data.updated_at || new Date()));
    el('notice').hidden = true;
    paint();
    schedulePoll();
  } catch (err) {
    connection(false, '连接中断');
    el('notice').textContent =
      '无法连接工作台服务（' +
      String(err.message) +
      '）。' +
      (state ? '当前显示上次收到的数据。' : '请检查网络及服务地址。');
    el('notice').hidden = false;
    if (!state && page !== 'settings') el('panels').innerHTML = '';
  } finally {
    clearTimeout(timeout);
    fetching = false;
    el('refresh').disabled = false;
  }
}
function openDetail(context, title, body, isPaper = false) {
  activeLog = null;
  dialog.classList.toggle('is-paper', isPaper);
  el('detail-context').textContent = context;
  el('detail-title').textContent = title;
  el('detail-body').innerHTML = body;
  el('detail-body').scrollTop = 0;
  if (!dialog.open) dialog.showModal();
  document.body.classList.add('dialog-open');
}
function metrics(rows) {
  return (
    '<dl class="metrics">' +
    rows
      .filter(([, v]) => v != null && v !== '')
      .map(([l, v]) => '<dt>' + esc(l) + '</dt><dd>' + esc(v) + '</dd>')
      .join('') +
    '</dl>'
  );
}
function showSetup() {
  const command = (code, label) =>
    '<pre class="setup-code">' +
    esc(code) +
    '</pre><button class="chip" type="button" data-action="copy" data-id="' +
    label +
    '">' +
    icon('copy') +
    '复制命令</button>';
  openDetail(
    '实验与 GPU',
    '接入实验服务器',
    '<p>在 GPU 服务器上进入项目目录。先设置 <code>RESEARCH_HUB_URL</code> 为工作台的 HTTPS 地址，并设置与后台一致的 <code>RESEARCH_HUB_AGENT_TOKEN</code>。</p>' +
      '<h3>启动并跟踪一次实验</h3><p>将示例中的实验名与训练命令替换为自己的任务。代理会注册实验并持续上报标准输出与错误日志。</p>' +
      command(runCommand, 'run') +
      '<h3>持续监控节点</h3><p>在需要监控的服务器上保持以下进程运行。GPU 指标由 NVIDIA 驱动提供。</p>' +
      command(gpuCommand, 'gpu')
  );
}

let cachedWidgetPayload = null;
let currentWidgetSize = 'large';

function renderIosWidgetMock(data, size) {
  const agents = (data?.agents || []).slice(0, 2);
  const ddls = (data?.deadlines || []).slice(0, 3);
  const papers = (data?.papers || []).slice(0, 2);
  const topNews = (data?.news || [])[0];
  const runCount = data?.experiments?.running || 0;
  const doneCount = data?.experiments?.succeeded || 0;
  const gpuTotal = data?.gpus?.total_gpus || 0;
  const clock = localClock(data?.updated_at || new Date()).slice(0, 5);

  const barHtml = (pct) => {
    const v = pct != null && Number.isFinite(Number(pct)) ? Math.max(0, Math.min(100, Number(pct))) : 0;
    const cls = v >= 95 ? 'is-critical' : v >= 75 ? 'is-high' : '';
    return '<div class="iosw-bar ' + cls + '"><i style="width:' + v.toFixed(1) + '%"></i></div>';
  };

  const head =
    '<div class="iosw-head"><span class="iosw-brand">✦ Research Hub</span><span class="iosw-sync"><i></i>' +
    esc(clock) +
    '</span></div>';

  if (size === 'small') {
    const ag = agents[0];
    const next = ddls[0];
    return (
      '<div class="ios-widget is-small">' +
      head +
      '<div class="iosw-card"><div class="iosw-row"><strong>' +
      esc(ag ? ag.name : 'AI Agent') +
      '</strong><span>' +
      esc(ag && ag.used_percent != null ? Math.round(ag.used_percent) + '%' : '待观测') +
      '</span></div>' +
      barHtml(ag?.used_percent ?? 0) +
      '</div>' +
      '<div class="iosw-mini-line"><span class="iosw-dot-green">●</span>' +
      esc(runCount + ' 运行 · ' + gpuTotal + ' GPU') +
      '</div>' +
      '<div class="iosw-mini-line"><span class="iosw-dot-amber">●</span>' +
      esc(next ? next.title + ' · ' + next.days_left + '天' : '暂无近期截稿') +
      '</div></div>'
    );
  }

  if (size === 'medium') {
    const next = ddls[0];
    const p0 = papers[0];
    return (
      '<div class="ios-widget is-medium">' +
      head +
      '<div class="iosw-cols">' +
      '<div class="iosw-card"><div class="iosw-card-title"><span>✦ Agent 额度</span><small>' +
      agents.length +
      '</small></div>' +
      (agents.length
        ? agents
            .map(
              (ag) =>
                '<div class="iosw-ag-item"><div class="iosw-row"><b>' +
                esc(ag.name) +
                '</b><span>' +
                esc(ag.used_percent != null ? Math.round(ag.used_percent) + '%' : '待测') +
                '</span></div>' +
                barHtml(ag.used_percent ?? 0) +
                '</div>'
            )
            .join('')
        : '<div class="iosw-muted">暂无已连接 Agent</div>') +
      '</div>' +
      '<div class="iosw-card"><div class="iosw-card-title"><span>⌘ 科研动态</span><small>' +
      runCount +
      ' 运行</small></div>' +
      '<div class="iosw-mini-line"><span class="iosw-dot-amber">●</span>' +
      esc(next ? next.title + ' · 剩 ' + next.days_left + ' 天' : '暂无近期截稿') +
      '</div>' +
      '<div class="iosw-paper-clamp">' +
      esc(p0 ? p0.venue + ' · ' + p0.title : '等待论文同步') +
      '</div></div></div></div>'
    );
  }

  return (
    '<div class="ios-widget is-large">' +
    head +
    '<div class="iosw-card">' +
    '<div class="iosw-card-title"><span>✦ AI Agent 实时额度</span><small>' +
    agents.length +
    ' 已连接</small></div>' +
    '<div class="iosw-ag-grid">' +
    (agents.length
      ? agents
          .map((ag) => {
            const rst = resetCountdown(ag.reset_at);
            return (
              '<div class="iosw-ag-col"><div class="iosw-row"><b>' +
              esc(ag.name) +
              '</b><span class="' +
              (ag.used_percent >= 75 ? 'is-warn' : '') +
              '">' +
              esc(ag.used_percent != null ? Math.round(ag.used_percent) + '%' : '待观测') +
              '</span></div>' +
              barHtml(ag.used_percent ?? 0) +
              '<small class="iosw-sub">' +
              esc(ag.used_percent != null ? (ag.window_label || '主窗口') + (rst ? ' · ' + rst : '') : '已就绪 · 对话或检测后读取') +
              '</small></div>'
            );
          })
          .join('')
      : '<div class="iosw-muted">前往工作台配置 CLI 登录或 API 账户</div>') +
    '</div></div>' +
    '<div class="iosw-cols">' +
    '<div class="iosw-card"><div class="iosw-card-title"><span class="iosw-title-inline">' +
    icon('experiments') +
    '实验 &amp; GPU</span><small>' +
    runCount +
    ' 运行</small></div>' +
    '<div class="iosw-kpi">' +
    esc(runCount + ' 运行 · ' + doneCount + ' 完成 · ' + gpuTotal + ' 卡') +
    '</div>' +
    '<div class="iosw-muted">' +
    esc(
      data?.experiments?.top?.[0]?.name ||
        (data?.gpus?.online_hosts > 0 ? 'GPU 节点空闲待命' : '等待实验与 GPU 接入')
    ) +
    '</div></div>' +
    '<div class="iosw-card"><div class="iosw-card-title"><span class="iosw-title-inline">' +
    icon('deadlines') +
    '会议截稿</span><small>CCF A</small></div>' +
    (ddls.length
      ? ddls
          .map(
            (d) =>
              '<div class="iosw-row iosw-ddl-row"><b>' +
              esc(d.title) +
              '</b><span class="' +
              (d.days_left <= 14 ? 'is-warn' : '') +
              '">' +
              esc(d.days_left + '天') +
              '</span></div>'
          )
          .join('')
      : '<div class="iosw-muted">暂无待截稿会议</div>') +
    '</div></div>' +
    '<div class="iosw-card"><div class="iosw-card-title"><span class="iosw-title-inline">' +
    icon('papers') +
    '论文雷达</span><small>' +
    (data?.papers_total || papers.length) +
    ' 篇 · CCF A</small></div>' +
    (papers.length
      ? papers
          .map(
            (p) =>
              '<div class="iosw-paper-row"><span class="iosw-pill">' +
              esc(p.venue || 'CCF A') +
              '</span><b>' +
              esc(p.title) +
              '</b></div>'
          )
          .join('')
      : '<div class="iosw-muted">等待每日顶会精选论文同步</div>') +
    '</div>' +
    '<div class="iosw-card iosw-foot"><span class="iosw-news-line">' +
    icon('news') +
    esc(topNews ? topNews.title : '科技快讯已就绪') +
    '</span><span class="iosw-pill iosw-idea-pill">' +
    icon('ideas') +
    (data?.ideas_count || 0) +
    '</span></div></div>'
  );
}

function renderWidgetStudioBody(data, size) {
  return (
    '<div class="widget-studio">' +
    '<div class="widget-stage-col">' +
    '<div class="apple-segmented widget-size-tabs" role="tablist" aria-label="切换小组件预览尺寸">' +
    [
      ['large', '大号 · 科研总览'],
      ['medium', '中号 · 双栏'],
      ['small', '小号 · 速览']
    ]
      .map(
        ([k, label]) =>
          '<button type="button" role="tab" aria-checked="' +
          (size === k) +
          '" data-action="widget-size" data-id="' +
          k +
          '">' +
          label +
          '</button>'
      )
      .join('') +
    '</div>' +
    '<div class="iphone-wallpaper-stage" id="widget-preview-stage">' +
    renderIosWidgetMock(data, size) +
    '</div>' +
    '<p class="widget-stage-caption">实时读取当前工作台数据渲染 · 支持随 iPhone 深色 / 浅色外观自动切换及离线缓存</p>' +
    '</div>' +
    '<div class="widget-guide-col">' +
    '<div class="widget-actions-bar">' +
    '<button type="button" class="chip is-primary" data-action="copy-widget-script">' +
    icon('copy') +
    '<span>复制 Scriptable 脚本</span></button>' +
    '<a class="chip" href="/widget/ResearchHub.js" download="ResearchHub.js">下载 .js 文件</a>' +
    '<a class="chip" href="https://apps.apple.com/app/scriptable/id1405459188" target="_blank" rel="noopener noreferrer">App Store 获取 Scriptable ↗</a>' +
    '</div>' +
    '<ol class="widget-steps">' +
    '<li><strong>复制脚本</strong>：点击上方「复制 Scriptable 脚本」（已自动写入当前工作台地址）。</li>' +
    '<li><strong>导入 Scriptable</strong>：在 iPhone 打开免费的 <b>Scriptable</b> App → 点右上角 <code>+</code> 粘贴代码 → 点顶部标题重命名为 <code>Research Hub</code> 并保存。</li>' +
    '<li><strong>添加到主屏幕</strong>：长按 iPhone 桌面空白处 → 点左上角 <code>+</code> → 搜索 <b>Scriptable</b> → 推荐选择 <b>大号（Large）</b> 添加完整科研总览。</li>' +
    '<li><strong>绑定配置</strong>：长按桌面小组件 →「编辑小组件」→ <b>Script</b> 选 <code>Research Hub</code>，<b>When Interacting</b> 选 <code>Open URL</code>（点击小组件内任意模块即可直达对应页面）。</li>' +
    '</ol>' +
    '<div class="widget-param-tip"><strong>阅读密码提示：</strong>若服务端设置了 <code>RESEARCH_HUB_PASSWORD</code>，在「编辑小组件 → Parameter」填入 <code>https://你的域名|阅读密码</code> 即可免改代码自动鉴权。</div>' +
    '</div></div>'
  );
}

async function showWidgetGuide(size = 'large') {
  currentWidgetSize = size;
  openDetail('iPhone WebApp 扩展', 'iPhone 桌面与锁屏小组件 · Scriptable', '<p class="muted">正在加载实时小组件预览…</p>', true);
  try {
    const res = await fetch('/api/widget', { cache: 'no-store' });
    if (res.ok) cachedWidgetPayload = await res.json();
  } catch {}
  el('detail-body').innerHTML = renderWidgetStudioBody(cachedWidgetPayload, currentWidgetSize);
}
function showSource(id) {
  if (id === 'news') {
    const sources = state.sources.news || [];
    openDetail(
      '科技快讯',
      '来源状态',
      sources.length
        ? sources
            .map(
              (s) =>
                '<h3>' +
                esc(s.name) +
                '</h3>' +
                metrics([
                  ['状态', s.status === 'ok' ? '已同步' : s.message || s.status],
                  ['上次更新', s.updated_at ? fullTime(s.updated_at) : '等待同步']
                ]) +
                link(s.url, '查看订阅来源')
            )
            .join('')
        : '<p>等待首次订阅同步。</p>'
    );
  } else if (id === 'deadlines') {
    const f = state.sources.deadlines || {};
    openDetail(
      '会议截稿',
      '截稿来源与时区',
      '<p>工作台按设备所在时区展示未来的 CCF A 类会议截稿。点开会议可查看原始时区和官方会议链接。</p>' +
        metrics([
          ['更新状态', sourceTime(f)],
          ['上次检查', f.checked_at ? fullTime(f.checked_at) : '等待同步'],
          ['来源消息', f.message]
        ]) +
        link(f.source, '查看截止日期数据源')
    );
  } else {
    const f = state.sources.papers || {};
    openDetail(
      '论文雷达',
      '每日筛选与来源',
      '<p>按 arXiv 首发日期，从 Embodied AI Radar 收录、且会议官网已核验展示等级的研究中按设置的每日篇数入选。当前覆盖近三个年份的七个 CCF A 类人工智能会议及 ACM MM 2025、2026 官方奖项，要求 Spotlight、Highlight、Oral 或论文奖。</p>' +
        metrics([
          ['筛选日期', f.date],
          ['上次检查', f.updatedAt ? fullTime(f.updatedAt) : '等待同步'],
          ['来源状态', sourceTime(f)],
          ['筛选结果', f.message]
        ]) +
        link('https://embodied-ai-radar.com/', '打开 Embodied AI Radar')
    );
  }
}
async function updateLogs() {
  const current = activeLog;
  if (!current || fetchingLogs || !dialog.open) return;
  fetchingLogs = true;
  const ctl = new AbortController();
  const timeout = setTimeout(() => ctl.abort(), 10000);
  let more = false;
  try {
    const res = await fetch(
      '/api/experiments/' + encodeURIComponent(current.id) + '/logs?after=' + current.next,
      { cache: 'no-store', signal: ctl.signal }
    );
    if (!res.ok) throw new Error('HTTP ' + res.status);
    const data = await res.json();
    if (activeLog !== current || !dialog.open) return;
    const pre = el('run-logs');
    const nearBottom = pre.scrollHeight - pre.scrollTop - pre.clientHeight < 48;
    const lines = Array.isArray(data.lines) ? data.lines : [];
    if (lines.length) {
      const next = Number(data.next ?? lines[lines.length - 1].seq);
      if (next > current.next) {
        current.next = next;
        current.lines = current.lines.concat(lines.map((line) => String(line.text))).slice(-2000);
        more = lines.length === 500;
      }
    }
    if (current.lines.length) {
      const frag = document.createDocumentFragment();
      current.lines.forEach((line, idx) => {
        if (idx > 0) frag.append('\n');
        const cls =
          /\b(error|exception|traceback|fatal|oom|cuda error)\b/i.test(line)
            ? 'log-err'
            : /\b(warn|warning)\b/i.test(line)
              ? 'log-warn'
              : /\b(loss|acc|epoch|step|lr|eval)[=:\s]/i.test(line)
                ? 'log-metric'
                : '';
        if (cls) {
          const span = document.createElement('span');
          span.className = cls;
          span.textContent = line;
          frag.append(span);
        } else {
          frag.append(line);
        }
      });
      pre.replaceChildren(frag);
    } else {
      pre.textContent = '等待第一行日志…';
    }
    if (nearBottom) pre.scrollTop = pre.scrollHeight;
    const run = state.experiments.find((r) => r.id === current.id);
    el('log-status').textContent =
      (run ? stateLabels[run.status] || run.status : '') + ' · 已显示 ' + current.lines.length + ' 行';
  } catch (err) {
    if (activeLog === current && dialog.open)
      el('log-status').textContent = '日志连接失败，稍后重试（' + err.message + '）';
  } finally {
    clearTimeout(timeout);
    fetchingLogs = false;
    if (more) setTimeout(updateLogs, 50);
  }
}
function showRun(id) {
  const r = state.experiments.find((item) => item.id === id);
  if (!r) return;
  openDetail(
    '实验监控 · 运行日志',
    r.name,
    metrics([
      ['服务器', r.host],
      ['开始时间', fullTime(r.started_at)],
      ['结束时间', r.finished_at && fullTime(r.finished_at)],
      ['退出码', r.exit_code]
    ]) +
      '<h3>实时日志</h3><p class="muted" id="log-status">正在连接日志…</p><pre class="log-view" id="run-logs">正在读取…</pre>'
  );
  activeLog = { id: r.id, next: 0, lines: [] };
  updateLogs();
}
function showDeadline(id) {
  const d = state.deadlines.find((item) => String(item.id) === id);
  if (!d) return;
  openDetail(
    'CCF A 类会议 · ' + (d.category || '截稿'),
    d.title,
    (d.description ? '<p>' + esc(d.description) + '</p>' : '') +
      metrics([
        ['轮次', d.round],
        ['截稿时间', fullTime(d.deadline)],
        ['来源时区', [d.deadline_local, d.timezone].filter(Boolean).join(' ')],
        ['摘要截稿', d.abstract_deadline && fullTime(d.abstract_deadline)],
        ['距截稿', dueLabel(Date.parse(d.deadline) - Date.now())]
      ]) +
      '<p>' +
      link(d.url, '查看会议官网') +
      '</p>'
  );
}
async function showNews(id) {
  const article = state.news.find((n) => String(n.id) === id);
  if (!article) return;
  const initial = firstParagraph(article.excerpt);
  const looksTruncated = !initial || !/[。！？!?.…”’）)"]$/.test(initial);
  openDetail(
    article.source + ' · ' + fullTime(article.published_at),
    article.title,
    '<div class="news-lead-card"><div class="news-lead-header"><span>第一自然段</span><span class="muted" id="news-lead-status">' +
      (looksTruncated ? '正在获取完整首段…' : '首段摘录') +
      '</span></div><p class="news-lead-text" id="news-lead-text">' +
      esc(initial || '暂无首段摘录，正在尝试从原文读取…') +
      '</p></div><div class="news-detail-actions">' +
      (safeUrl(article.url)
        ? '<a class="chip is-primary news-origin-btn" href="' +
          safeUrl(article.url) +
          '" target="_blank" rel="noopener noreferrer">阅读原文 ↗</a>'
        : '') +
      '</div>'
  );
  if (!looksTruncated) return;
  const textNode = el('news-lead-text');
  const statusNode = el('news-lead-status');
  try {
    const res = await fetch('/api/news/' + encodeURIComponent(article.id) + '/lead', {
      cache: 'no-store',
      signal: AbortSignal.timeout(10000)
    });
    if (!res.ok) throw new Error('HTTP ' + res.status);
    const data = await res.json();
    if (!textNode?.isConnected) return;
    const para = firstParagraph(data.paragraph);
    if (para) {
      textNode.textContent = para;
      article.excerpt = para;
      if (statusNode) statusNode.textContent = data.fetched ? '已加载原文首段' : '首段摘录';
    } else if (statusNode) {
      statusNode.textContent = initial ? '首段摘录' : '请点击下方阅读原文';
    }
  } catch {
    if (statusNode?.isConnected) {
      statusNode.textContent = initial ? '首段摘录' : '请点击下方阅读原文';
    }
  }
}
function loadScript(url) {
  return new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = url;
    script.onload = resolve;
    script.onerror = () => {
      script.remove();
      reject(new Error('阅读组件加载失败'));
    };
    document.head.appendChild(script);
  });
}
let readerPromise;
function readerLibrary() {
  if (!readerPromise)
    readerPromise = Promise.all([
      loadScript('/vendor/marked.js'),
      loadScript('/vendor/purify.js'),
      loadScript('/vendor/katex/katex.min.js')
    ])
      .then(() => loadScript('/reader.js'))
      .catch((err) => {
        readerPromise = null;
        throw err;
      });
  return readerPromise;
}
window.HubReaderLibrary = readerLibrary;
const GLOBAL_COGNITION_PROMPT = `请你扮演一位具有深厚学术背景和科研洞察力的导师，帮助我快速建立对这篇论文的全局认知。

不要进行流水账式的全文概括，而是穿透技术细节，抓住论文的核心逻辑与思想本质，回答以下问题：

1. 核心问题（Problem）：这篇论文究竟想解决什么问题？为什么这个问题重要？现有方法的根本瓶颈是什么？
2. 核心思想（Insight）：作者发现了什么关键现象或规律？提出了什么解决思路？其核心创新的本质是什么？尽可能从第一性原理出发解释。
3. 有效性（Evidence）：为什么这个方法能够解决上述问题？最关键的理论依据或实验证据是什么？这些证据是否足以支撑作者的结论？
4. 科研启发（Inspiration）：抛开论文的具体任务与应用场景，有哪些值得迁移、借鉴或进一步研究的思想？对我自己的研究可能有什么启发？

要求：精辟、凝练、直击本质；每个问题用 3～5 句话讲清楚；区分论文明确证实的结论与合理推测；最后用一句高度概括的话总结整篇论文的思想本质。`;

function enhanceGlobalCognition(article) {
  const firstHeading = article.querySelector('h2, h1');
  if (!firstHeading) return false;
  const titleText = firstHeading.textContent.trim();
  if (!/^(?:0[.、．)）\s]+)?全局认知/.test(titleText)) return false;
  const wrapper = document.createElement('section');
  wrapper.className = 'paper-global-cognition';
  const badge = document.createElement('div');
  badge.className = 'paper-global-cognition-badge';
  badge.textContent = '全局认知 · 3 分钟导师导读';
  wrapper.append(badge);
  let cursor = firstHeading;
  const nodes = [];
  while (cursor) {
    const next = cursor.nextSibling;
    if (cursor !== firstHeading && cursor.nodeType === 1 && /^H[12]$/.test(cursor.tagName)) break;
    nodes.push(cursor);
    cursor = next;
  }
  article.insertBefore(wrapper, firstHeading);
  nodes.forEach((n) => wrapper.append(n));
  return true;
}

function buildPaperTOC(article) {
  const headings = [...article.querySelectorAll('h1, h2, h3')];
  if (headings.length < 3) return;
  const layout = el('paper-layout');
  const desktopToc = el('paper-toc');
  const mobileToc = el('paper-toc-mobile');
  if (!layout || !desktopToc || !mobileToc) return;
  const items = headings.map((heading, idx) => {
    const id = 'paper-sec-' + idx;
    heading.id = id;
    return { id, text: heading.textContent.trim() };
  });
  const makeList = () => {
    const ul = document.createElement('ul');
    ul.className = 'paper-toc-list';
    items.forEach(({ id, text }, idx) => {
      const li = document.createElement('li');
      const a = document.createElement('a');
      a.href = '#' + id;
      a.textContent = text;
      if (idx === 0) a.setAttribute('aria-current', 'location');
      a.addEventListener('click', (ev) => {
        ev.preventDefault();
        desktopToc.querySelectorAll('a[aria-current]').forEach((n) => n.removeAttribute('aria-current'));
        mobileToc.querySelectorAll('a[aria-current]').forEach((n) => n.removeAttribute('aria-current'));
        desktopToc.querySelector('a[href="#' + id + '"]')?.setAttribute('aria-current', 'location');
        mobileToc.querySelector('a[href="#' + id + '"]')?.setAttribute('aria-current', 'location');
        el(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
        if (mobileToc.open) mobileToc.open = false;
      });
      li.append(a);
      ul.append(li);
    });
    return ul;
  };
  desktopToc.replaceChildren();
  const title = document.createElement('p');
  title.className = 'paper-toc-title';
  title.textContent = '章节目录';
  desktopToc.append(title, makeList());
  mobileToc.replaceChildren();
  const summary = document.createElement('summary');
  summary.textContent = '章节目录（' + items.length + ' 节）';
  mobileToc.append(summary, makeList());
  mobileToc.hidden = false;
  layout.classList.add('has-toc');
}
async function showPaper(id) {
  const p = state.papers.find((item) => String(item.id) === id);
  if (!p) return;
  const model = [p.summaryProvider, p.summaryModel].filter(Boolean).join(' · ');
  const researchLinks = (p.summarySources || [])
    .filter((source) => safeUrl(source.url))
    .map((source) => '<li>' + link(source.url, source.title || source.url) + '</li>');
  const provenance =
    (model ? '<p class="muted">精读模型 · ' + esc(model) + '</p>' : '') +
    (researchLinks.length
      ? '<details><summary>检索来源（' +
        researchLinks.length +
        '）</summary><ul>' +
        researchLinks.join('') +
        '</ul></details>'
      : '');
  openDetail(
    [p.venue, p.award, p.date].filter(Boolean).join(' · '),
    p.title,
    (p.authors
      ? '<p class="muted">' + esc(Array.isArray(p.authors) ? p.authors.join('、') : p.authors) + '</p>'
      : '') +
      '<div class="paper-toolbar"><div class="paper-links">' +
      [
        link(p.url, 'arXiv'),
        link(p.pdfUrl, 'PDF'),
        link(p.evidenceUrl, '会议证据'),
        link(p.ccfUrl, 'CCF 分级'),
        link(p.radarUrl, 'Radar')
      ]
        .filter(Boolean)
        .join('') +
      '</div><div class="paper-actions">' +
      window.IdeaBank.paperButton(p.id, state.ideas || []) +
      '<button type="button" class="chip" data-action="save-zotero" data-id="' +
      esc(p.id) +
      '">存入 Zotero</button>' +
      '<button type="button" class="chip" data-action="ask-cognition" data-id="' +
      esc(p.id) +
      '">全局认知问答</button>' +
      '<button type="button" class="chip is-primary" data-action="ask-paper" data-id="' +
      esc(p.id) +
      '">' +
      icon('spark') +
      '问 AI 助手</button></div></div><p class="settings-feedback" role="status"></p>' +
      provenance +
      '<details class="paper-toc-mobile" id="paper-toc-mobile" hidden></details>' +
      '<div class="paper-layout" id="paper-layout"><aside class="paper-toc" id="paper-toc" aria-label="论文目录"></aside><article class="reader" id="paper-reader"></article></div>',
    true
  );
  const target = el('paper-reader');
  if (!p.summary) {
    target.textContent =
      p.summaryStatus === 'error'
        ? '解读生成失败。' + (p.summaryError || '')
        : '已核验入选资格，等待所选模型生成中文解读。';
    return;
  }
  target.textContent = '正在加载论文解读…';
  try {
    await readerLibrary();
    if (target.isConnected) {
      window.renderResearchPaper(p.summary, target);
      enhanceGlobalCognition(target);
      buildPaperTOC(target);
    }
  } catch {
    target.textContent = p.summary;
    target.style.whiteSpace = 'pre-wrap';
  }
}
function toast(message) {
  clearTimeout(toastTimer);
  el('toast').textContent = message;
  el('toast').hidden = false;
  toastTimer = setTimeout(() => {
    el('toast').hidden = true;
  }, 2500);
}
document.addEventListener('click', async (ev) => {
  const target = ev.target.closest('[data-action]');
  if (!target) return;
  const { action, id } = target.dataset;
  switch (action) {
    case 'page':
      location.hash = id;
      break;
    case 'save-zotero':
      await window.HubPreferences.savePaper(target);
      break;
    case 'ask-paper':
      if (dialog.open) dialog.close();
      window.dispatchEvent(
        new CustomEvent('researchhub:assistant', {
          detail: { paperId: id, paperTitle: state.papers.find((p) => String(p.id) === id)?.title }
        })
      );
      break;
    case 'ask-cognition':
      if (dialog.open) dialog.close();
      window.dispatchEvent(
        new CustomEvent('researchhub:assistant', {
          detail: {
            paperId: id,
            paperTitle: state.papers.find((p) => String(p.id) === id)?.title,
            prompt: GLOBAL_COGNITION_PROMPT
          }
        })
      );
      break;
    case 'setup':
      showSetup();
      break;
    case 'widget-guide':
      await showWidgetGuide('large');
      break;
    case 'widget-size':
      currentWidgetSize = id || 'large';
      if (dialog.open) {
        el('detail-body').innerHTML = renderWidgetStudioBody(cachedWidgetPayload, currentWidgetSize);
      }
      break;
    case 'copy-widget-script':
      try {
        const res = await fetch('/widget/ResearchHub.js', { cache: 'no-store' });
        if (!res.ok) throw new Error('HTTP ' + res.status);
        const scriptText = await res.text();
        await navigator.clipboard.writeText(scriptText);
        toast('已复制 Scriptable 脚本（已填入当前服务地址）');
      } catch {
        toast('复制失败，请点击「下载 .js 文件」保存');
      }
      break;
    case 'source':
      showSource(id);
      break;
    case 'run':
      showRun(id);
      break;
    case 'paper':
      showPaper(id);
      break;
    case 'deadline':
      showDeadline(id);
      break;
    case 'news-item':
      showNews(id);
      break;
    case 'run-filter':
      runFilter = runFilter === id ? 'all' : id;
      paint(true);
      break;
    case 'news-filter':
      newsFilter = id;
      newsPage = 1;
      paint(true);
      break;
    case 'news-page':
      newsPage = Math.max(1, Number(id) || 1);
      paint(true);
      el('page-surface').scrollTo({ top: 0, behavior: 'smooth' });
      break;
    case 'quota-toggle-all':
      quotaShowAll = !quotaShowAll;
      paint(true);
      break;
    case 'open-quota-provider':
      window.dispatchEvent(
        new CustomEvent('researchhub:assistant', {
          detail: { tab: 'quota', quotaProvider: id }
        })
      );
      break;
    case 'refresh-quota':
      await triggerQuotaRefresh();
      break;
    case 'copy':
      try {
        await navigator.clipboard.writeText(id === 'gpu' ? gpuCommand : runCommand);
        toast('已复制命令');
      } catch {
        toast('请长按或选中命令复制');
      }
      break;
  }
});
el('close').addEventListener('click', () => dialog.close());
dialog.addEventListener('close', () => {
  activeLog = null;
  document.body.classList.remove('dialog-open');
});
dialog.addEventListener('click', (ev) => {
  if (ev.target !== dialog) return;
  const box = dialog.getBoundingClientRect();
  if (ev.clientX < box.left || ev.clientX > box.right || ev.clientY < box.top || ev.clientY > box.bottom)
    dialog.close();
});
el('open-assistant').addEventListener('click', () => {
  window.dispatchEvent(new CustomEvent('researchhub:assistant'));
});

/* Spotlight / Linear ⌘K Global Command Palette */
const cmdDialog = el('cmd-palette');
const cmdInput = el('cmd-input');
const cmdResults = el('cmd-results');
let cmdItems = [];
let cmdActive = 0;
let cmdClosedAt = 0;
cmdDialog?.addEventListener('close', () => {
  cmdClosedAt = Date.now();
});

function buildCommandItems(query) {
  const q = query.trim().toLowerCase();
  const match = (...parts) => !q || parts.filter(Boolean).join(' ').toLowerCase().includes(q);
  const items = [];

  const actions = [
    {
      group: '快捷命令',
      icon: 'widget',
      title: 'iPhone 桌面小组件（Scriptable 预览与安装）',
      meta: '大号科研工作台总览 / 中号 / 小号 / 锁屏小组件',
      keywords: 'iphone ios widget scriptable 小组件 桌面 手机 预览',
      run: () => showWidgetGuide('large')
    },
    {
      group: '快捷命令',
      icon: 'refresh',
      title: '检测全部 AI Agent 额度',
      meta: '并发拉取本机 Codex / Claude CLI 实时额度',
      keywords: 'quota codex claude agent refresh 额度 检测 刷新',
      run: () => document.querySelector('[data-action="refresh-quota"]')?.click() || triggerQuotaRefresh()
    },
    {
      group: '快捷命令',
      icon: 'spark',
      title: '打开 AI 科研助手',
      meta: '右侧分屏对话 / 协作 / 额度面板',
      keywords: 'ai chat assistant 助手 对话 侧边栏',
      run: () => window.dispatchEvent(new CustomEvent('researchhub:assistant', { detail: { tab: 'chat' } }))
    },
    {
      group: '快捷命令',
      icon: 'spark',
      title: '查看 AI Agent 额度详情',
      meta: '打开侧边栏「额度」标签',
      keywords: 'quota usage 额度 用量',
      run: () => window.dispatchEvent(new CustomEvent('researchhub:assistant', { detail: { tab: 'quota' } }))
    },
    {
      group: '快捷命令',
      icon: 'settings',
      title: '切换浅色外观（无色晶透玻璃）',
      meta: '外观主题 · Light Mode',
      keywords: 'theme light 主题 浅色 白天 亮色',
      run: () => {
        window.HubPreferences.setTheme('light');
        toast('已切换为浅色模式');
      }
    },
    {
      group: '快捷命令',
      icon: 'settings',
      title: '切换深色外观（无色烟熏玻璃）',
      meta: '外观主题 · Dark Mode',
      keywords: 'theme dark 主题 深色 夜间 暗黑',
      run: () => {
        window.HubPreferences.setTheme('dark');
        toast('已切换为深色模式');
      }
    },
    {
      group: '快捷命令',
      icon: 'settings',
      title: '外观跟随系统',
      meta: '外观主题 · System',
      keywords: 'theme system auto 主题 跟随系统 自动',
      run: () => {
        window.HubPreferences.setTheme('system');
        toast('外观已设为跟随系统');
      }
    },
    {
      group: '快捷命令',
      icon: 'refresh',
      title: '刷新工作台数据',
      meta: '立即同步实验、GPU、截稿与论文',
      keywords: 'sync reload refresh 刷新 同步',
      run: () => sync()
    }
  ];
  actions.forEach((a) => {
    if (match(a.title, a.meta, a.keywords)) items.push(a);
  });

  Object.entries(pages).forEach(([id, [shortName, fullTitle]]) => {
    if (match(shortName, fullTitle, id)) {
      items.push({
        group: '页面导航',
        icon: id,
        title: fullTitle,
        meta: '#' + id,
        run: () => {
          location.hash = id;
        }
      });
    }
  });

  if (state) {
    (state.papers || []).forEach((p) => {
      if (match(p.title, p.venue, p.award, p.date)) {
        items.push({
          group: '精读论文',
          icon: 'papers',
          title: p.title,
          meta: [p.venue, p.award, p.date].filter(Boolean).join(' · '),
          run: () => showPaper(p.id)
        });
      }
    });
    (state.deadlines || [])
      .filter((d) => isRelevantDeadline(d) && Date.parse(d.deadline) > Date.now())
      .slice(0, 30)
      .forEach((d) => {
        if (match(d.title, d.area, d.year, d.sub)) {
          const leftMs = Date.parse(d.deadline) - Date.now();
          items.push({
            group: '会议截稿',
            icon: 'deadlines',
            title: d.title + (d.year ? ' ' + d.year : ''),
            meta: [d.area, dueLabel(leftMs)].filter(Boolean).join(' · '),
            run: () => showDeadline(d.id)
          });
        }
      });
    (state.news || []).slice(0, 24).forEach((n) => {
      if (match(n.title, n.source, n.excerpt)) {
        items.push({
          group: '科技快讯',
          icon: 'news',
          title: n.title,
          meta: n.source || '快讯',
          run: () => showNews(n.id)
        });
      }
    });
    (state.ideas || []).slice(0, 20).forEach((idea) => {
      if (match(idea.title, idea.summary, (idea.tags || []).join(' '))) {
        items.push({
          group: 'Idea Bank',
          icon: 'ideas',
          title: idea.title,
          meta: idea.status || '灵感',
          run: () => {
            location.hash = 'ideas';
          }
        });
      }
    });
  }
  return items.slice(0, q ? 24 : 14);
}

async function triggerQuotaRefresh() {
  if (refreshingQuota) return;
  refreshingQuota = true;
  paint(true);
  try {
    const res = await fetch('/api/ai/quota/refresh', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Research-Hub': 'assistant' },
      body: '{}',
      signal: AbortSignal.timeout(25000)
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || 'HTTP ' + res.status);
    if (state && Array.isArray(data.providers)) state.quota = data.providers;
    toast('已刷新本机 AI Agent 额度');
  } catch (err) {
    toast('额度检测失败：' + String(err.message));
  } finally {
    refreshingQuota = false;
    paint(true);
  }
}

function renderCommandPalette() {
  if (!cmdResults || !cmdInput) return;
  cmdItems = buildCommandItems(cmdInput.value);
  if (cmdActive >= cmdItems.length) cmdActive = 0;
  if (!cmdItems.length) {
    cmdResults.innerHTML = '<div class="cmd-empty">没有找到匹配的论文、会议或命令。</div>';
    return;
  }
  let html = '';
  let lastGroup = '';
  cmdItems.forEach((item, idx) => {
    if (item.group !== lastGroup) {
      lastGroup = item.group;
      html += '<div class="cmd-group">' + esc(item.group) + '</div>';
    }
    html +=
      '<button type="button" class="cmd-item' +
      (idx === cmdActive ? ' is-active' : '') +
      '" role="option" aria-selected="' +
      (idx === cmdActive) +
      '" data-cmd-idx="' +
      idx +
      '"><span class="cmd-item-icon">' +
      icon(item.icon) +
      '</span><span class="cmd-item-body"><strong>' +
      esc(item.title) +
      '</strong><small>' +
      esc(item.meta) +
      '</small></span></button>';
  });
  cmdResults.innerHTML = html;
}

function openCommandPalette() {
  if (!cmdDialog) return;
  if (cmdDialog.open) {
    cmdDialog.close();
    return;
  }
  if (Date.now() - cmdClosedAt < 180) return;
  cmdInput.value = '';
  cmdActive = 0;
  renderCommandPalette();
  cmdDialog.showModal();
  cmdInput.focus();
}

function executeCommand(index) {
  if (!cmdItems.length && cmdInput) {
    cmdItems = buildCommandItems(cmdInput.value);
  }
  const item = cmdItems[index] || cmdItems[0];
  if (!item) return;
  el('workspace')?.focus({ preventScroll: true });
  cmdDialog.close();
  requestAnimationFrame(() => item.run());
}

el('open-command')?.addEventListener('click', openCommandPalette);
cmdInput?.addEventListener('input', () => {
  cmdActive = 0;
  renderCommandPalette();
});
cmdInput?.addEventListener('keydown', (ev) => {
  if (ev.isComposing) return;
  if (ev.key === 'ArrowDown') {
    ev.preventDefault();
    if (cmdItems.length) {
      cmdActive = (cmdActive + 1) % cmdItems.length;
      renderCommandPalette();
      cmdResults.querySelector('.cmd-item.is-active')?.scrollIntoView({ block: 'nearest' });
    }
  } else if (ev.key === 'ArrowUp') {
    ev.preventDefault();
    if (cmdItems.length) {
      cmdActive = (cmdActive - 1 + cmdItems.length) % cmdItems.length;
      renderCommandPalette();
      cmdResults.querySelector('.cmd-item.is-active')?.scrollIntoView({ block: 'nearest' });
    }
  } else if (ev.key === 'Enter') {
    ev.preventDefault();
    cmdItems = buildCommandItems(cmdInput.value);
    executeCommand(Math.min(cmdActive, Math.max(0, cmdItems.length - 1)));
  }
});
cmdResults?.addEventListener('click', (ev) => {
  const btn = ev.target.closest('[data-cmd-idx]');
  if (btn) executeCommand(Number(btn.dataset.cmdIdx));
});
cmdDialog?.addEventListener('click', (ev) => {
  if (ev.target !== cmdDialog) return;
  const box = cmdDialog.getBoundingClientRect();
  if (ev.clientX < box.left || ev.clientX > box.right || ev.clientY < box.top || ev.clientY > box.bottom) {
    cmdDialog.close();
  }
});
document.addEventListener('keydown', (ev) => {
  if ((ev.metaKey || ev.ctrlKey) && ev.key.toLowerCase() === 'k') {
    ev.preventDefault();
    openCommandPalette();
  }
});
el('refresh').addEventListener('click', sync);
window.addEventListener('ideas-updated', sync);
window.addEventListener('hashchange', () => {
  if (dialog.open) dialog.close();
  page = readPage();
  renderHeader();
  paint(true);
  el('page-surface').scrollTop = 0;
  window.dispatchEvent(new CustomEvent('researchhub:page', { detail: { page } }));
  window.scrollTo(0, 0);
});
const tick = () => {
  if (!document.hidden) {
    renderHeader();
    sync();
    updateLogs();
  }
};
document.addEventListener('visibilitychange', () => {
  if (!document.hidden) tick();
});
window.addEventListener('online', tick);
renderHeader();
paint();
sync();
let pollTimer;
let pollSeconds;
function schedulePoll() {
  const base = window.HubPreferences.get().refresh_seconds;
  const hasRunning = Boolean(state?.experiments?.some((r) => r.status === 'running'));
  // Fast live telemetry when experiments are running; relaxed battery-friendly cadence when idle.
  const effective = hasRunning ? base : Math.max(base, 15);
  if (effective === pollSeconds) return;
  pollSeconds = effective;
  clearInterval(pollTimer);
  pollTimer = setInterval(() => {
    if (!document.hidden) {
      sync();
      updateLogs();
    }
  }, effective * 1000);
}
window.addEventListener('researchhub:preferences', schedulePoll);
schedulePoll();
setInterval(() => {
  el('local-date').textContent = formatDate(new Date(), {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
    weekday: 'long'
  });
}, 60000);
