(() => {
  const dialog = document.createElement('dialog');
  dialog.className = 'ai-drawer';
  dialog.setAttribute('aria-labelledby', 'ai-title');
  dialog.innerHTML = `
    <header class="ai-header"><div class="ai-heading"><span aria-hidden="true" class="ai-mark">✦</span><h2 id="ai-title">科研助手</h2></div>
      <button type="button" class="ai-close" aria-label="关闭科研助手">×</button></header>
    <nav class="ai-tabs" aria-label="助手功能"><button data-tab="chat">对话</button><button data-tab="connect">连接与精读</button><button data-tab="quota">额度</button></nav>
    <section class="ai-pane" data-pane="chat"><div class="ai-context-form"><label>对话模型<select id="ai-model"></select></label>
      <label>对话上下文<select id="ai-paper"><option value="">通用对话</option></select></label></div>
      <div id="ai-history" class="ai-history" role="log" aria-label="对话历史" aria-live="off"></div>
      <form id="ai-compose" class="ai-compose"><label for="ai-question" class="ai-label">你的问题</label>
        <textarea id="ai-question" maxlength="12000" rows="3" placeholder="输入研究问题…" required></textarea>
        <div class="ai-compose-foot"><span id="ai-connection"></span><button class="ai-main" type="submit">发送</button></div></form></section>
    <section class="ai-pane ai-settings" data-pane="connect" hidden>
      <div class="ai-section"><h3>模型连接</h3><label>服务<select id="ai-service"></select></label><div id="ai-setup"></div></div>
      <form class="ai-section" id="ai-paper-settings"><h3>每日论文精读</h3><label>具备检索能力的模型<select id="ai-daily"></select></label>
        <p>后台将在下一次生成精读时使用这个模型。</p><button class="ai-main">保存精读模型</button></form></section>
    <section class="ai-pane ai-settings" data-pane="quota" hidden><div class="ai-section">
      <h3>模型额度</h3><label>服务<select id="ai-quota-provider"></select></label><div id="ai-quota-state"></div></div>
      <form class="ai-section" id="ai-schedule"><h3>额度重置</h3><label class="ai-check"><input type="checkbox" id="ai-ping"> 重置后发送一条 hi</label>
        <label>重置日程<select id="ai-frequency"><option value="observed">使用服务报告的重置时间</option><option value="once">指定一次重置</option><option value="repeat">按固定间隔重复</option></select></label>
        <label id="ai-date-label" hidden>首次重置（设备当地时间）<input type="datetime-local" id="ai-reset" step="1"></label>
        <label id="ai-interval-label" hidden>重复间隔（小时）<input type="number" id="ai-interval" step="any" min="0.000278" inputmode="decimal"></label>
        <button class="ai-main">保存重置设置</button></form></section>
    <div class="ai-notice" role="status" aria-live="polite"><span></span><button type="button" id="ai-retry" hidden>重试加载</button></div>`;
  document.body.appendChild(dialog);
  const $ = (sel) => dialog.querySelector(sel);
  const byId = (id) => $('#' + id);
  const panes = [...dialog.querySelectorAll('[data-pane]')];
  const tabs = [...dialog.querySelectorAll('[data-tab]')];
  const opt = (value, label) => new Option(label, value);
  const fields = ['ai-model', 'ai-service', 'ai-quota-provider'];
  const draftMap = new Map(), waiting = new Set();
  const histories = new Map();
  let providers = [], papers = [], quota = [], paper = '', provider = '', active = 'chat';
  let settingsLoaded = false, selectedDaily = '', historyEpoch = 0, openEpoch = 0, quotaEpoch = 0;
  const choose = (items, id) => items.find((entry) => entry.id === id);
  const pair = () => JSON.stringify([provider, paper]);
  const desc = (p) => p.label + (p.model && p.model !== 'default' ? ' · ' + p.model : '');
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
        message.textContent = text;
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
      const query = new URLSearchParams({ provider, paper });
      const result = await request('/api/ai/history?' + query);
      if (ticket !== historyEpoch || key !== pair() || !dialog.open) return;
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
    } else {
      msg.textContent = entry.configured ? '此服务已配置。可以在这里更新服务器保存的密钥。' : '输入此服务的 API 密钥，将它保存在工作台服务器。';
      if (entry.id === 'compatible') msg.textContent += '服务器还需设置 COMPATIBLE_BASE_URL 和 COMPATIBLE_MODEL。';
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
      root.append(form);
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
  function quotaDisplay(resetForm) {
    const entry = choose(quota, byId('ai-quota-provider').value);
    if (!entry) return;
    const root = byId('ai-quota-state');
    const names = {primary:'主要窗口',secondary:'次要窗口',requests:'请求数',tokens:'Token 数','input-tokens':'输入 Token','output-tokens':'输出 Token','project-tokens':'项目 Token'};
    const labels = {unconfigured:'待连接',unknown:'尚未收到额度数据',observed:'已观测',stale:'上次观测已过期'};
    root.replaceChildren();
    const p = document.createElement('p');
    p.textContent = [entry.scope, labels[entry.status]].filter(Boolean).join(' · ');
    root.append(p);
    (entry.windows || []).forEach((w) => {
      const row = document.createElement('div'); row.className = 'ai-window';
      const heading = document.createElement('strong'); heading.textContent = names[w.name] || w.name;
      row.append(heading);
      if (Number.isFinite(w.used_percent)) {
        const bar = document.createElement('progress');
        bar.max = 100; bar.value = w.used_percent;
        bar.setAttribute('aria-label','已使用百分比'); row.append(bar);
      }
      const data = document.createElement('small');
      data.textContent = [
        Number.isFinite(w.used_percent) ? '已用 ' + Number(w.used_percent.toFixed(1)) + '%' : '',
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
      if (ticket !== quotaEpoch || !dialog.open) return;
      quota = result.providers || [];
      quotaDisplay(resetForm);
    } catch (e) { if (active === 'quota' && ticket === quotaEpoch) note(e.message, true); }
  }
  async function initialize() {
    const epoch = ++openEpoch;
    try {
      const [s, d] = await Promise.all([request('/api/ai/settings'), request('/api/dashboard')]);
      if (!dialog.open || epoch !== openEpoch) return;
      providers = s.providers;
      selectedDaily = s.paper_provider;
      provider = choose(providers, provider || clientStorage.get('hub-ai-provider'))?.id
        || providers.find((p) => p.configured)?.id || providers[0]?.id || '';
      papers = d.papers || [];
      settingsLoaded = true;
      modelSelectors(); connectionSetup(); changeThread(true);
      if (active === 'quota') await loadQuota(true);
    } catch (error) { if (epoch === openEpoch && dialog.open) note(error.message, true); }
  }
  tabs.forEach((t) => t.addEventListener('click', () => showTab(t.dataset.tab)));
  byId('ai-retry').addEventListener('click', () => { note(''); initialize(); });
  $('.ai-close').addEventListener('click', () => dialog.close());
  byId('ai-question').addEventListener('input', (e) => setDraft(pair(), e.target.value));
  byId('ai-model').addEventListener('change', (e) => {
    provider = e.target.value;
    clientStorage.set('hub-ai-provider', provider);
    note(''); changeThread(true);
  });
  byId('ai-paper').addEventListener('change', (e) => { paper=e.target.value; note(''); changeThread(true); });
  byId('ai-service').addEventListener('change', () => { note(''); connectionSetup(); });
  byId('ai-quota-provider').addEventListener('change', () => { note(''); quotaDisplay(true); });
  byId('ai-frequency').addEventListener('change', frequencyFields);
  byId('ai-compose').addEventListener('submit', async (e) => {
    e.preventDefault();
    const key = pair(), question = byId('ai-question').value;
    if (!question.trim() || waiting.has(key) || !choose(providers, provider)?.configured) return;
    waiting.add(key); historyEpoch++; chatState(); note('');
    try {
      const result = await request('/api/ai/chat', {provider, paper, message:question});
      histories.set(key, result.turns);
      if (draft(key) === question) setDraft(key, '');
      if (key === pair() && dialog.open) { byId('ai-question').value = draft(key); writeHistory(result.turns, true); }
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
      await request('/api/ai/quota', {provider:byId('ai-quota-provider').value, auto_hi:byId('ai-ping').checked,
        next_reset_at:time, interval_hours:mode === 'repeat' ? Number(byId('ai-interval').value) : null});
      await loadQuota(true); note('额度重置设置已保存。');
    } catch (error) { note(error.message); }
    finally { btn.disabled = false; }
  });
  dialog.addEventListener('close', () => {
    openEpoch++; historyEpoch++; quotaEpoch++;
    const key = $('#ai-setup input[type=password]');
    if (key) key.value = '';
  });
  window.addEventListener('researchhub:assistant', (e) => {
    paper = String(e.detail?.paperId || '');
    if (!dialog.open) dialog.showModal();
    settingsLoaded = false;
    showTab('chat'); note('正在连接工作台…');
    byId('ai-compose').querySelector('button').disabled = true;
    initialize();
  });
  setInterval(() => {
    if (!dialog.open || !settingsLoaded || document.hidden) return;
    if (active === 'chat') loadHistory();
    if (active === 'quota' && !$('#ai-schedule button').disabled) loadQuota(false);
  }, 12000);
})();
