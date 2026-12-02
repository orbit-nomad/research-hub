(() => {
  const split = document.getElementById('workbench-split');
  let dialog = document.getElementById('ai-sidebar');
  if (!dialog) {
    dialog = document.createElement('aside');
    dialog.id = 'ai-sidebar';
    dialog.className = 'ai-drawer';
    dialog.setAttribute('aria-labelledby', 'ai-title');
    dialog.hidden = true;
    (split || document.body).appendChild(dialog);
  }
  const triggerBtn = document.getElementById('open-assistant');
  dialog.innerHTML = `
    <div class="ai-resizer" id="ai-resizer" role="separator" aria-orientation="vertical" aria-label="拖动调节 AI 助手侧边栏宽度" tabindex="0" title="拖动调节宽度，双击恢复默认"></div>
    <div class="ai-shell">
    <header class="ai-header"><div class="ai-heading"><span aria-hidden="true" class="ai-mark">✦</span><h2 id="ai-title">科研助手</h2></div>
      <button type="button" class="ai-close" aria-label="关闭科研助手">×</button></header>
    <nav class="ai-tabs" aria-label="助手功能"><button data-tab="chat" title="科研对话">对话</button><button data-tab="team" title="多模型协作">协作</button><button data-tab="connect" title="模型连接与每日精读">模型</button><button data-tab="quota" title="AI Agent 额度监控">额度</button></nav>
    <section class="ai-pane" data-pane="chat"><div class="ai-context-form"><label>对话模型<select id="ai-model"></select></label>
      <label>对话上下文<select id="ai-paper"><option value="">通用对话</option></select></label></div>
      <div id="ai-history" class="ai-history" role="log" aria-label="对话历史" aria-live="off"></div>
      <form id="ai-compose" class="ai-compose"><label for="ai-question" class="ai-label">你的问题</label>
        <textarea id="ai-question" maxlength="12000" rows="3" placeholder="输入研究问题…" required></textarea>
        <div class="ai-compose-foot"><span id="ai-connection"></span><button class="ai-main" type="submit">发送</button></div></form></section>
    <section class="ai-pane ai-settings" data-pane="team" hidden>
      <form class="ai-section" id="ai-team-form"><h3>协作研究</h3><label>研究资料<select id="ai-team-paper"></select></label>
        <div class="ai-team-grid"><label>分析员<select id="ai-analyst"></select></label><label>评审员<select id="ai-reviewer"></select></label>
        <label>主笔<select id="ai-editor"></select></label></div>
        <label>研究问题<textarea id="ai-team-question" maxlength="12000" rows="3" required></textarea></label>
        <p>分析员先作答，评审员审查证据和漏洞，主笔再综合两者。每轮会向所选服务分别发起请求。</p>
        <button class="ai-main">开始协作</button></form>
      <div class="ai-section"><h3>协作记录</h3><label>当前资料下的任务<select id="ai-team-list"></select></label>
        <div id="ai-team-report" aria-live="off"></div></div></section>
    <section class="ai-pane ai-settings" data-pane="connect" hidden>
      <div class="ai-section"><h3>模型连接</h3><label>服务<select id="ai-service"></select></label><div id="ai-setup"></div></div>
      <form class="ai-section" id="ai-paper-settings"><h3>每日论文精读</h3><label>具备检索能力的模型<select id="ai-daily"></select></label>
        <p>后台将在下一次生成精读时使用这个模型。</p><button class="ai-main">保存精读模型</button></form></section>
    <section class="ai-pane ai-settings" data-pane="quota" hidden>
      <div class="ai-section"><div class="ai-quota-head"><h3>全部 Agent 额度一览</h3><button type="button" class="ai-secondary" id="ai-quota-refresh">立即检测</button></div>
      <div id="ai-quota-all" class="ai-quota-all"></div></div>
      <div class="ai-section">
      <h3>单渠道详情</h3><label>服务<select id="ai-quota-provider"></select></label><div id="ai-quota-state"></div></div>
      <form class="ai-section" id="ai-schedule"><h3>额度重置</h3><label class="ai-check"><input type="checkbox" id="ai-ping"> 重置后发送一条 hi</label>
        <label>重置日程<select id="ai-frequency"><option value="observed">使用服务报告的重置时间</option><option value="once">指定一次重置</option><option value="repeat">按固定间隔重复</option></select></label>
        <label id="ai-date-label" hidden>首次重置（设备当地时间）<input type="datetime-local" id="ai-reset" step="1"></label>
        <label id="ai-interval-label" hidden>重复间隔（小时）<input type="number" id="ai-interval" step="any" min="0.000278" inputmode="decimal"></label>
        <button class="ai-main">保存重置设置</button></form></section>
    <div class="ai-notice" role="status" aria-live="polite"><span></span><button type="button" id="ai-retry" hidden>重试加载</button></div>
    </div>`;
  const isOpen = () => !dialog.hidden;
  const widthStorageKey = 'research-hub.ai.sidebarWidth';
  const defaultWidth = 420;
  function clampSidebarWidth(px) {
    const maxW = Math.max(360, Math.min(680, Math.floor((split?.clientWidth || window.innerWidth) * 0.56)));
    return Math.round(Math.min(maxW, Math.max(320, px)));
  }
  function applySidebarWidth(px, persist = false) {
    if (!split) return;
    const clamped = clampSidebarWidth(px);
    split.style.setProperty('--ai-sidebar-width', clamped + 'px');
    const resizer = dialog.querySelector('#ai-resizer');
    if (resizer) resizer.setAttribute('aria-valuenow', String(clamped));
    if (persist) {
      try { localStorage.setItem(widthStorageKey, String(clamped)); } catch {}
    }
  }
  try {
    const savedW = Number(localStorage.getItem(widthStorageKey));
    if (Number.isFinite(savedW) && savedW >= 320) applySidebarWidth(savedW, false);
  } catch {}
  function openSidebar() {
    dialog.hidden = false;
    dialog.dataset.open = 'true';
    split?.classList.add('has-ai-sidebar');
    triggerBtn?.setAttribute('aria-pressed', 'true');
  }
  function closeSidebar() {
    if (!isOpen()) return;
    dialog.hidden = true;
    delete dialog.dataset.open;
    split?.classList.remove('has-ai-sidebar');
    triggerBtn?.setAttribute('aria-pressed', 'false');
    openEpoch++; historyEpoch++; quotaEpoch++; teamEpoch++;
    const key = $('#ai-setup input[type=password]');
    if (key) key.value = '';
  }
  const resizer = dialog.querySelector('#ai-resizer');
  if (resizer && split) {
    let dragging = null;
    resizer.addEventListener('pointerdown', (ev) => {
      if (window.matchMedia('(max-width: 768px)').matches) return;
      ev.preventDefault();
      resizer.setPointerCapture(ev.pointerId);
      dragging = { id: ev.pointerId, startX: ev.clientX, startW: dialog.getBoundingClientRect().width };
      resizer.classList.add('is-dragging');
      document.documentElement.classList.add('is-resizing-ai');
    });
    resizer.addEventListener('pointermove', (ev) => {
      if (!dragging || ev.pointerId !== dragging.id) return;
      const next = dragging.startW + (dragging.startX - ev.clientX);
      applySidebarWidth(next, false);
    });
    const finishDrag = (ev) => {
      if (!dragging || ev.pointerId !== dragging.id) return;
      applySidebarWidth(dialog.getBoundingClientRect().width, true);
      dragging = null;
      resizer.classList.remove('is-dragging');
      document.documentElement.classList.remove('is-resizing-ai');
    };
    resizer.addEventListener('pointerup', finishDrag);
    resizer.addEventListener('pointercancel', finishDrag);
    resizer.addEventListener('dblclick', () => applySidebarWidth(defaultWidth, true));
    resizer.addEventListener('keydown', (ev) => {
      const currentW = dialog.getBoundingClientRect().width || defaultWidth;
      if (ev.key === 'ArrowLeft') { ev.preventDefault(); applySidebarWidth(currentW + 24, true); }
      else if (ev.key === 'ArrowRight') { ev.preventDefault(); applySidebarWidth(currentW - 24, true); }
      else if (ev.key === 'Home') { ev.preventDefault(); applySidebarWidth(defaultWidth, true); }
    });
    window.addEventListener('resize', () => {
      if (isOpen()) applySidebarWidth(dialog.getBoundingClientRect().width || defaultWidth, false);
    });
  }
  dialog.addEventListener('keydown', (ev) => {
    if (ev.key === 'Escape' && isOpen()) {
      ev.stopPropagation();
      closeSidebar();
      triggerBtn?.focus({ preventScroll: true });
    }
  });
  const $ = (sel) => dialog.querySelector(sel);
  const byId = (id) => $('#' + id);
  const panes = [...dialog.querySelectorAll('[data-pane]')];
  const tabs = [...dialog.querySelectorAll('[data-tab]')];
  const opt = (value, label) => new Option(label, value);
  const fields = ['ai-model', 'ai-service', 'ai-quota-provider'];
  const draftMap = new Map(), waiting = new Set();
  const histories = new Map();
  let providers = [], papers = [], quota = [], paper = '', provider = '', active = 'chat';
  let teamRequest = null;
  let teamEpoch = 0, jobId = '', jobs = [], teamPosting = false;
  let settingsLoaded = false, selectedDaily = '', historyEpoch = 0, openEpoch = 0, quotaEpoch = 0;
  const choose = (items, id) => items.find((entry) => entry.id === id);
  const accountId = () => choose(providers, provider)?.account_id || '';
  const pair = () => JSON.stringify(accountId() ? [provider, paper, accountId()] : [provider, paper]);
  const desc = (p) => p.label + (p.account_label ? ' · ' + p.account_label : '') + (p.model && p.model !== 'default' ? ' · ' + p.model : '');
  const dateText = (x) => x ? new Date(x).toLocaleString('zh-CN', { hour12: false }) : '未报告';
  const clientStorage = {
    get(key) { try { return sessionStorage.getItem(key); } catch { return null; } },
    set(key, val) { try { if (val) sessionStorage.setItem(key, val); else sessionStorage.removeItem(key); } catch {} }
  };
  function setDraft(key, value) {
    draftMap.set(key, value);
    clientStorage.set('hub-ai-draft:' + key, value);
  }
  function draft(key) { return draftMap.get(key) ?? clientStorage.get('hub-ai-draft:' + key) ?? ''; }
  function note(text, retry = false) {
    $('.ai-notice span').textContent = text || '';
    byId('ai-retry').hidden = !retry;
  }
  async function request(endpoint, body) {
    const options = { cache: 'no-store' };
    if (body) Object.assign(options, { method: 'POST', headers: {'Content-Type':'application/json','X-Research-Hub':'assistant'}, body:JSON.stringify(body) });
    const response = await fetch(endpoint, options);
    const result = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(result.error || '请求失败（HTTP ' + response.status + '）');
    return result;
  }
  function showTab(name) {
    active = name;
    tabs.forEach((t) => t.setAttribute('aria-pressed', String(t.dataset.tab === active)));
    panes.forEach((p) => { p.hidden = p.dataset.pane !== active; });
    note('');
    if (!settingsLoaded) return;
    if (name === 'quota') loadQuota(true);
    if (name === 'chat') loadHistory();
    if (name === 'team') loadJobs();
  }
  function modelSelectors() {
    fields.forEach((id) => {
      const sel = byId(id);
      const previous = sel.value;
      sel.replaceChildren(...providers.map((p) => opt(p.id, desc(p))));
      sel.value = choose(providers, previous)?.id || provider;
    });
    byId('ai-model').value = provider;
    byId('ai-daily').replaceChildren(...providers.filter((p) => p.search).map((p) => opt(p.id, desc(p))));
    byId('ai-daily').value = selectedDaily;
    byId('ai-paper').replaceChildren(opt('', '通用对话'), ...papers.map((p) => opt(p.id, p.title)));
    if (paper && !choose(papers, paper)) byId('ai-paper').add(opt(paper, '论文 ' + paper));
    byId('ai-paper').value = paper;
    byId('ai-team-paper').replaceChildren(...Array.from(byId('ai-paper').options, (o) => opt(o.value, o.textContent)));
    byId('ai-team-paper').value = paper;
    ['analyst','reviewer','editor'].forEach((role) => {
      const node = byId('ai-' + role);
      const prior = node.value || clientStorage.get('hub-ai-team-' + role);
      node.replaceChildren(...providers.map((entry) => {
        const option = opt(entry.id, desc(entry) + (entry.configured ? '' : '（待连接）'));
        option.disabled = !entry.configured;
        return option;
      }));
      node.value = providers.find((entry) => entry.id === prior && entry.configured)?.id ||
        providers.find((entry) => entry.configured)?.id || '';
    });
    restoreTeamDraft();
  }
  function renderRichText(node, text) {
    node.classList.add('is-plain');
    node.textContent = text;
    if (!text) return;
    if (typeof window.renderResearchPaper === 'function') {
      node.classList.remove('is-plain');
      window.renderResearchPaper(text, node);
      return;
    }
    if (typeof window.HubReaderLibrary === 'function') {
      window.HubReaderLibrary().then(() => {
        if (node.isConnected && typeof window.renderResearchPaper === 'function') {
          node.classList.remove('is-plain');
          window.renderResearchPaper(text, node);
        }
      }).catch(() => {});
    }
  }
  function writeHistory(turns, forceEnd = false) {
    const root = byId('ai-history');
    const scrollEnd = forceEnd || root.scrollHeight - root.clientHeight - root.scrollTop < 55;
    root.replaceChildren();
    if (!turns.length) {
      const p = document.createElement('p');
      p.className = 'ai-empty';
      p.textContent = paper ? '可以就这篇论文的方法、实验或研究想法提问。' : '在这里讨论研究问题，或选择一篇论文开始精读对话。';
      root.appendChild(p);
    }
    turns.forEach((t) => {
      [[t.question, '我', 'user'], [t.answer, t.model || '科研助手', 'assistant']].forEach(([text, label, who]) => {
        const item = document.createElement('article');
        item.className = 'ai-bubble ' + who;
        const title = document.createElement('small'), message = document.createElement('div');
        title.textContent = label;
        message.className = 'ai-bubble-body';
        if (who === 'assistant') renderRichText(message, text);
        else {
          message.classList.add('is-plain');
          message.textContent = text;
        }
        item.append(title, message);
        root.appendChild(item);
      });
    });
    if (scrollEnd) root.scrollTop = root.scrollHeight;
  }
  function chatState() {
    const selected = choose(providers, provider);
    const busy = waiting.has(pair());
    byId('ai-compose').querySelector('button').disabled = !selected?.configured || busy;
    byId('ai-connection').textContent = busy ? '正在生成回复…' : selected?.configured
      ? (paper ? '将附上论文标题、链接和现有精读。' : '通用对话') : '请先在「连接与精读」配置此服务。';
  }
  function changeThread(force) {
    historyEpoch++;
    chatState();
    byId('ai-question').value = draft(pair());
    writeHistory(histories.get(pair()) || [], force);
    if (settingsLoaded && active === 'chat') loadHistory();
  }
  async function loadHistory() {
    if (!provider || waiting.has(pair())) return;
    const key = pair(), ticket = ++historyEpoch;
    try {
      const query = new URLSearchParams({ provider, paper, account:accountId() });
      const result = await request('/api/ai/history?' + query);
      if (ticket !== historyEpoch || key !== pair() || !isOpen()) return;
      const turns = result.turns || [];
      if (JSON.stringify(histories.get(key)) !== JSON.stringify(turns)) writeHistory(turns);
      histories.set(key, turns);
    } catch (error) {
      if (ticket === historyEpoch && active === 'chat') note(error.message, true);
    }
  }
  const login = {
    'codex-cli': ['codex login', '用 ChatGPT 账号完成 Codex 登录。'],
    'claude-cli': ['claude auth login', '使用 Claude 账号完成 Claude Code 登录。'],
    'gemini-cli': ['gemini', '在 Gemini CLI 中选择使用 Google 账号登录。']
  };
  function connectionSetup() {
    const entry = choose(providers, byId('ai-service').value);
    const root = byId('ai-setup');
    root.replaceChildren();
    if (!entry) return;
    const msg = document.createElement('p');
    root.append(msg);
    if (login[entry.id]) {
      msg.textContent = (entry.configured ? '服务端已检测到 CLI。' : '请先安装官方 CLI。') + '在运行工作台的服务器上，用同一系统用户执行：';
      const code = document.createElement('code');
      code.className = 'ai-code';
      code.textContent = login[entry.id][0];
      const extra = document.createElement('p');
      extra.textContent = login[entry.id][1] + '完成后重新检查连接。';
      const refresh = document.createElement('button');
      refresh.type = 'button'; refresh.className = 'ai-secondary'; refresh.textContent = '重新检查连接';
      refresh.addEventListener('click', () => initialize());
      root.append(code, extra, refresh);
    } else if (entry.account_id) {
      const route = entry.base_url ? ' · 中转 ' + entry.base_url : ' · 官方直连';
      msg.textContent = '当前账户 · ' + entry.account_label + route + '。';
      const settings = document.createElement('a');
      settings.href = '#settings';
      settings.className = 'ai-link';
      settings.textContent = '前往「设置 → AI 提供商账户」管理中转与账户';
      root.append(settings);
    } else {
      msg.textContent = entry.configured
        ? '此服务已配置（' + (entry.base_url ? '中转 ' + entry.base_url : '官方直连') + '）。可直接更新密钥，或前往设置添加多组中转/官方账户。'
        : '输入此服务的官方 API 密钥，或前往设置配置中转站（自定义 Base URL 与模型）。';
      const settings = document.createElement('a');
      settings.href = '#settings';
      settings.className = 'ai-link';
      settings.textContent = '配置中转站或多账户（设置 → AI 提供商账户）';
      const form = document.createElement('form');
      form.innerHTML = '<label>API 密钥<input name="key" type="password" autocomplete="off" autocapitalize="off" spellcheck="false" maxlength="4096" required></label><button class="ai-main">保存密钥</button>';
      form.addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const button = form.querySelector('button');
        if (button.disabled) return;
        button.disabled = true;
        try {
          await request('/api/ai/key', {provider: entry.id, key: form.elements.key.value});
          form.elements.key.value = '';
          await initialize();
          note('密钥已保存在工作台服务器。');
        } catch (error) { note(error.message); }
        finally { button.disabled = false; }
      });
      root.append(form, settings);
    }
  }
  function localDate(value) {
    if (!value) return '';
    const d = new Date(value);
    return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0,19);
  }
  function frequencyFields() {
    const mode = byId('ai-frequency').value;
    byId('ai-date-label').hidden = mode === 'observed';
    byId('ai-interval-label').hidden = mode !== 'repeat';
    byId('ai-reset').disabled = mode === 'observed';
    byId('ai-reset').required = mode !== 'observed';
    byId('ai-interval').disabled = mode !== 'repeat';
    byId('ai-interval').required = mode === 'repeat';
  }
  function makeMeter(usedPct, showRemaining, ariaLabel) {
    const used = Math.min(100, Math.max(0, Number(usedPct)));
    const val = showRemaining ? 100 - used : used;
    const cls = used >= 95 ? ' is-critical' : used >= 75 ? ' is-high' : '';
    const meter = document.createElement('div');
    meter.className = 'meter' + cls;
    meter.setAttribute('role', 'progressbar');
    meter.setAttribute('aria-label', ariaLabel);
    meter.setAttribute('aria-valuenow', String(Math.round(val)));
    meter.setAttribute('aria-valuemin', '0');
    meter.setAttribute('aria-valuemax', '100');
    const fill = document.createElement('i');
    fill.style.width = val.toFixed(1) + '%';
    meter.append(fill);
    return meter;
  }
  function renderAllQuotas() {
    const box = byId('ai-quota-all');
    if (!box) return;
    box.replaceChildren();
    const showRemaining = window.HubPreferences.get().quota_display === 'remaining';
    const configured = quota.filter((entry) => entry.configured);
    const items = configured.length ? configured : quota;
    items.forEach((entry) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'ai-quota-row' + (byId('ai-quota-provider').value === entry.id ? ' is-selected' : '');
      const top = document.createElement('div');
      top.className = 'ai-quota-row-top';
      const name = document.createElement('strong');
      name.textContent = entry.label.replace('（账号登录）', '');
      const badge = document.createElement('span');
      const win = (entry.windows || []).find((w) => Number.isFinite(w.used_percent));
      if (win) {
        const pct = Math.round(showRemaining ? 100 - win.used_percent : win.used_percent);
        badge.textContent = (showRemaining ? '剩 ' : '已用 ') + pct + '%';
      } else {
        badge.textContent = entry.configured ? '待观测' : '未配置';
      }
      top.append(name, badge);
      btn.append(top);
      if (win) {
        btn.append(makeMeter(win.used_percent, showRemaining, entry.label + ' 额度'));
      }
      btn.addEventListener('click', () => {
        byId('ai-quota-provider').value = entry.id;
        quotaDisplay(true);
      });
      box.append(btn);
    });
  }
  function quotaDisplay(resetForm) {
    renderAllQuotas();
    const entry = choose(quota, byId('ai-quota-provider').value);
    if (!entry) return;
    const root = byId('ai-quota-state');
    const names = {primary:'主要窗口',secondary:'次要窗口',five_hour:'5 小时窗口',seven_day:'每周窗口',seven_day_opus:'Opus 每周窗口',seven_day_sonnet:'Sonnet 每周窗口',requests:'请求数',tokens:'Token 数','input-tokens':'输入 Token','output-tokens':'输出 Token','project-tokens':'项目 Token'};
    const labels = {unconfigured:'待连接',unknown:'尚未收到额度数据',observed:'已观测',stale:'上次观测已过期'};
    root.replaceChildren();
    const p = document.createElement('p');
    p.textContent = [entry.scope, labels[entry.status]].filter(Boolean).join(' · ');
    root.append(p);
    const showRemaining = window.HubPreferences.get().quota_display === 'remaining';
    (entry.windows || []).forEach((w) => {
      const hasPct = Number.isFinite(w.used_percent);
      const percent = hasPct ? (showRemaining ? 100 - w.used_percent : w.used_percent) : null;
      const row = document.createElement('div'); row.className = 'ai-window';
      const heading = document.createElement('strong'); heading.textContent = names[w.name] || w.name;
      row.append(heading);
      if (hasPct) {
        row.append(makeMeter(w.used_percent, showRemaining, showRemaining ? '剩余百分比' : '已使用百分比'));
      }
      const data = document.createElement('small');
      data.textContent = [
        percent !== null ? (showRemaining ? '剩余 ' : '已用 ') + Number(percent.toFixed(1)) + '%' : '',
        w.remaining != null ? '剩余 ' + w.remaining + (w.limit != null ? ' / ' + w.limit : '') : '',
        '重置 ' + dateText(w.reset_at), '观测 ' + dateText(w.observed_at)
      ].filter(Boolean).join(' · ');
      row.append(data); root.append(row);
    });
    const detail = document.createElement('p');
    const last = entry.last_ping;
    const states = {sent:'已发送',reserved:'已登记发送',failed:'发送失败'};
    detail.textContent = (entry.next_ping_at ? '下次 hi：' + dateText(entry.next_ping_at) : '尚无待发送的 hi') +
      (last ? ' · 最近一次：' + (states[last.status] || last.status) + '，' + dateText(last.at) : '');
    root.append(detail);
    if (resetForm) {
      const s = entry.schedule || {};
      byId('ai-ping').checked = Boolean(s.auto_hi);
      byId('ai-frequency').value = s.next_reset_at ? (s.interval_hours ? 'repeat' : 'once') : 'observed';
      byId('ai-reset').value = localDate(s.next_reset_at);
      byId('ai-interval').value = s.interval_hours || '';
      frequencyFields();
    }
  }
  async function loadQuota(resetForm) {
    const ticket = ++quotaEpoch;
    try {
      const result = await request('/api/ai/quota');
      if (ticket !== quotaEpoch || !isOpen()) return;
      quota = result.providers || [];
      quotaDisplay(resetForm);
    } catch (e) { if (active === 'quota' && ticket === quotaEpoch) note(e.message, true); }
  }
  async function initialize() {
    const epoch = ++openEpoch;
    try {
      const [s, d] = await Promise.all([request('/api/ai/settings'), request('/api/dashboard')]);
      if (!isOpen() || epoch !== openEpoch) return;
      providers = s.providers;
      selectedDaily = s.paper_provider;
      provider = choose(providers, provider || clientStorage.get('hub-ai-provider'))?.id
        || providers.find((p) => p.configured)?.id || providers[0]?.id || '';
      papers = d.papers || [];
      settingsLoaded = true;
      modelSelectors(); connectionSetup(); changeThread(true); note('');
      if (active === 'team') await loadJobs();
      if (active === 'quota') await loadQuota(true);
    } catch (error) { if (epoch === openEpoch && isOpen()) note(error.message, true); }
  }
  const jobStatus = {waiting:'等待中',queued:'已排队',running:'进行中',completed:'已完成',failed:'失败',skipped:'已跳过'};
  const roles = {analyst:'分析', reviewer:'评审与质疑', editor:'综合'};
  function teamKey() { return 'team:' + paper; }
  function restoreTeamDraft() {
    byId('ai-team-question').value = draft(teamKey());
    $('#ai-team-form button').disabled = teamPosting || !providers.some((p) => p.configured);
  }
  function renderReport(job) {
    const root = byId('ai-team-report');
    const expanded = new Set(Array.from(root.querySelectorAll('details[open]'),(node)=>node.dataset.role));
    const same = root.dataset.job === job?.id;
    root.dataset.job = job?.id || '';
    root.replaceChildren();
    const msg = document.createElement('p');
    msg.textContent = job ? '任务状态 · ' + (jobStatus[job.status] || job.status) : '当前资料尚无协作记录。';
    root.append(msg);
    if (!job) return;
    const requestTitle = document.createElement('h4');
    requestTitle.textContent = job.message;
    root.append(requestTitle);
    (job.steps || []).forEach((s) => {
      const row = document.createElement('details'); row.className = 'ai-step'; row.dataset.role = s.role;
      row.open = same ? expanded.has(s.role) : s.status === 'failed';
      const heading = document.createElement('summary');
      heading.textContent = (roles[s.role] || s.role) + ' · ' + (jobStatus[s.status] || s.status);
      const model = document.createElement('small');
      model.textContent = '　' + (choose(providers,s.provider)?.label || s.provider || '');
      heading.append(model);
      const output = document.createElement('div');
      output.className = 'ai-team-output';
      if (s.text) renderRichText(output, s.text);
      else {
        output.classList.add('is-plain');
        output.textContent = s.error || (s.status === 'running' ? '正在生成…' : '等待角色输出');
      }
      row.append(heading, output);
      root.append(row);
    });
    if (job.answer || job.error) {
      const heading = document.createElement('h4'); heading.textContent = job.answer ? '综合结论' : '任务中断';
      const answer = document.createElement('div'); answer.className = 'ai-team-output ai-team-result';
      if (job.answer) renderRichText(answer, job.answer);
      else {
        answer.classList.add('is-plain');
        answer.textContent = job.error;
      }
      root.append(heading, answer);
    }
  }
  function displayJobs() {
    const menu = byId('ai-team-list');
    menu.replaceChildren(...jobs.map((j) => opt(j.id, (jobStatus[j.status] || j.status) + ' · ' + j.message)));
    if (!jobs.length) menu.add(opt('','暂无任务'));
    menu.disabled = !jobs.length;
    if (!choose(jobs,jobId)) jobId = jobs[0]?.id || '';
    menu.value = jobId;
    renderReport(choose(jobs, jobId));
  }
  async function loadJobs() {
    const ticket = ++teamEpoch, scope = paper;
    try {
      const result = await request('/api/ai/team?' + new URLSearchParams({paper:scope}));
      if (!isOpen() || ticket !== teamEpoch || scope !== paper || active !== 'team') return;
      jobs = result.jobs || []; displayJobs();
    } catch (error) { if (ticket === teamEpoch && active === 'team') note(error.message, true); }
  }
  async function pollJob() {
    if (!isOpen() || !settingsLoaded || active !== 'team' || document.hidden) return;
    const job = choose(jobs, jobId);
    if (!job || !['running','waiting','queued'].includes(job.status)) return;
    const id = job.id, scope = paper, ticket = teamEpoch;
    try {
      const {job:updated} = await request('/api/ai/team?' + new URLSearchParams({id}));
      if (ticket !== teamEpoch || id !== jobId || scope !== paper || !isOpen() || active !== 'team') return;
      if (updated && JSON.stringify(job) !== JSON.stringify(updated)) {
        jobs = jobs.map((j) => j.id === id ? updated : j); displayJobs();
      }
    } catch (error) { if (ticket === teamEpoch && active === 'team') note(error.message,true); }
  }
  byId('ai-team-list').addEventListener('change', (e) => { teamEpoch++; jobId = e.target.value; renderReport(choose(jobs,jobId)); });
  byId('ai-team-paper').addEventListener('change', (e) => {
    paper=e.target.value; jobId=''; jobs=[]; displayJobs(); restoreTeamDraft();
    byId('ai-paper').value=paper; changeThread(true); note(''); loadJobs();
  });
  byId('ai-team-question').addEventListener('input', (e) => setDraft(teamKey(),e.target.value));
  Object.keys(roles).forEach((role) => byId('ai-'+role).addEventListener('change', (e) => clientStorage.set('hub-ai-team-'+role,e.target.value)));
  byId('ai-team-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const message = byId('ai-team-question').value, scope = paper, key = teamKey();
    if (!message.trim() || teamPosting) return;
    const payload = {message,paper:scope,provider:byId('ai-editor').value,
      roles:{analyst:byId('ai-analyst').value,reviewer:byId('ai-reviewer').value}};
    const fingerprint = JSON.stringify(payload);
    if (teamRequest?.fingerprint !== fingerprint) teamRequest = {fingerprint, id:Array.from(crypto.getRandomValues(new Uint8Array(16)), (n) => n.toString(16).padStart(2, '0')).join('')};
    teamPosting = true; $('#ai-team-form button').disabled = true; note('正在创建协作任务…');
    try {
      const {job} = await request('/api/ai/team', {...payload,request_id:teamRequest.id});
      if (!job?.id) throw new Error('任务编号缺失，请查看协作记录。');
      teamRequest = null;
      if (draft(key) === message) setDraft(key,'');
      if (scope === paper && active === 'team' && isOpen()) {
        teamEpoch++; jobId=job.id; jobs=[job,...jobs.filter((j)=>j.id!==job.id)];
        byId('ai-team-question').value = draft(key);
        displayJobs(); note('任务已创建，可关闭助手，稍后从协作记录查看。');
      }
    } catch (error) { if (scope === paper) note(error.message); }
    finally { teamPosting=false; $('#ai-team-form button').disabled=!providers.some((p)=>p.configured); }
  });
  setInterval(pollJob,3500);

  tabs.forEach((t) => t.addEventListener('click', () => showTab(t.dataset.tab)));
  byId('ai-retry').addEventListener('click', () => { note(''); initialize(); });
  $('.ai-close').addEventListener('click', () => closeSidebar());
  byId('ai-question').addEventListener('input', (e) => setDraft(pair(), e.target.value));
  byId('ai-model').addEventListener('change', (e) => {
    provider = e.target.value;
    clientStorage.set('hub-ai-provider', provider);
    note(''); changeThread(true);
  });
  byId('ai-paper').addEventListener('change', (e) => { paper=e.target.value; jobId=''; teamEpoch++; byId('ai-team-paper').value=paper; restoreTeamDraft(); note(''); changeThread(true); });
  byId('ai-service').addEventListener('change', () => { note(''); connectionSetup(); });
  byId('ai-quota-provider').addEventListener('change', () => { note(''); quotaDisplay(true); });
  byId('ai-quota-refresh')?.addEventListener('click', async () => {
    const btn = byId('ai-quota-refresh');
    btn.disabled = true;
    note('正在检测本机 AI Agent 额度…');
    try {
      const result = await request('/api/ai/quota/refresh', {});
      quota = result.providers || [];
      quotaDisplay(false);
      note('额度检测已更新。');
    } catch (err) {
      note(err.message);
    } finally {
      btn.disabled = false;
    }
  });
  byId('ai-frequency').addEventListener('change', frequencyFields);
  byId('ai-compose').addEventListener('submit', async (e) => {
    e.preventDefault();
    const key = pair(), question = byId('ai-question').value;
    if (!question.trim() || waiting.has(key) || !choose(providers, provider)?.configured) return;
    waiting.add(key); historyEpoch++; chatState(); note('');
    try {
      const result = await request('/api/ai/chat', {provider, paper, account:accountId(), message:question});
      histories.set(key, result.turns);
      if (draft(key) === question) setDraft(key, '');
      if (key === pair() && isOpen()) { byId('ai-question').value = draft(key); writeHistory(result.turns, true); }
    } catch (error) { if (key === pair()) note(error.message); }
    finally { waiting.delete(key); chatState(); }
  });
  byId('ai-paper-settings').addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn = e.target.querySelector('button'); btn.disabled = true;
    try {
      const s = await request('/api/ai/paper-provider', {provider:byId('ai-daily').value});
      selectedDaily = s.paper_provider; note('每日精读模型已保存。');
    } catch (error) { note(error.message); }
    finally { btn.disabled = false; }
  });
  byId('ai-schedule').addEventListener('submit', async (e) => {
    e.preventDefault();
    const mode = byId('ai-frequency').value;
    const btn = e.target.querySelector('button'); btn.disabled = true;
    try {
      const time = mode === 'observed' ? null : new Date(byId('ai-reset').value).toISOString();
      const pid = byId('ai-quota-provider').value;
      const account = choose(quota, pid)?.account_id || '';
      await request('/api/ai/quota', {provider:pid, account, auto_hi:byId('ai-ping').checked,
        next_reset_at:time, interval_hours:mode === 'repeat' ? Number(byId('ai-interval').value) : null});
      await loadQuota(true); note('额度重置设置已保存。');
    } catch (error) { note(error.message); }
    finally { btn.disabled = false; }
  });
  window.addEventListener('researchhub:assistant', (e) => {
    const incomingPaper = e.detail?.paperId ? String(e.detail.paperId) : null;
    const incomingPrompt = typeof e.detail?.prompt === 'string' ? e.detail.prompt : '';
    const incomingTab = typeof e.detail?.tab === 'string' ? e.detail.tab : 'chat';
    const incomingQuotaProvider = typeof e.detail?.quotaProvider === 'string' ? e.detail.quotaProvider : '';
    if (isOpen() && !incomingPaper && !incomingPrompt && !e.detail?.tab) {
      closeSidebar();
      return;
    }
    paper = incomingPaper ?? paper;
    jobId = '';
    openSidebar();
    settingsLoaded = false;
    showTab(incomingTab); note('正在连接工作台…');
    byId('ai-compose').querySelector('button').disabled = true;
    initialize().then(() => {
      if (incomingQuotaProvider && isOpen()) {
        byId('ai-quota-provider').value = incomingQuotaProvider;
        quotaDisplay(true);
      }
      if (incomingPrompt && isOpen()) {
        setDraft(pair(), incomingPrompt);
        byId('ai-question').value = incomingPrompt;
        byId('ai-question').focus();
      }
    });
  });
  setInterval(() => {
    if (!isOpen() || !settingsLoaded || document.hidden) return;
    if (active === 'chat') loadHistory();
    if (active === 'quota' && !$('#ai-schedule button').disabled) loadQuota(false);
  }, 12000);
})();
