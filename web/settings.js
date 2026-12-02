'use strict';

(() => {
  const defaults = {opacity:70, blur:true, reduce_motion:false, quota_display:'used', paper_count:5,
    theme:'system', start_view:'hud', refresh_seconds:3, density:'comfortable'};
  let current = {...defaults};
  let draftOpacity = null;
  let configured = false;
  let draftTheme = null;
  const system = matchMedia('(prefers-color-scheme: light)');

  function apply(values) {
    if (values) current = {...current, ...values};
    const root = document.documentElement;
    root.style.setProperty('--hub-opacity', (draftOpacity ?? current.opacity) / 100);
    root.toggleAttribute('data-hub-no-blur', !current.blur);
    root.toggleAttribute('data-hub-less-motion', current.reduce_motion);
    root.dataset.density = current.density;
    if (values) window.dispatchEvent(new CustomEvent('researchhub:preferences', {detail:current}));
    const theme = draftTheme ?? current.theme;
    root.dataset.theme = theme === 'system' ? (system.matches ? 'light' : 'dark') : theme;
    document.querySelector('meta[name=theme-color]').content = root.dataset.theme === 'light' ? '#f1f5f9' : '#0a1118';
  }

  system.addEventListener('change', () => apply());
  apply();

  async function request(path, data) {
    const response = await fetch(path, data ? {
      method:'POST', headers:{'Content-Type':'application/json','X-Research-Hub':'settings'},
      body:JSON.stringify(data), signal:AbortSignal.timeout(45000)
    } : {cache:'no-store', signal:AbortSignal.timeout(12000)});
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || '请求未完成，请重试');
    return result;
  }

  function mount(root) {
    root.innerHTML = `
      <div class="hub-settings">
        <form class="panel settings-card" id="hub-preferences">
          <h2>通用</h2>
          <label>网页启动视图<select id="hub-start-view"><option value="hud">紧凑横条</option>
            <option value="overview">直接打开工作台</option></select></label>
          <label>网页数据刷新频率<select id="hub-refresh-seconds"><option value="3">每 3 秒</option>
            <option value="10">每 10 秒</option><option value="30">每 30 秒</option><option value="60">每分钟</option></select></label>
          <label>每日精读篇数<input type="number" id="hub-paper-count" min="1" max="20" step="1" required></label>
          <p class="muted">下一次论文刷新采用新篇数。</p>
          <h2 class="settings-subheading">显示</h2>
          <label>卡片密度<select id="hub-density"><option value="comfortable">舒适</option>
            <option value="compact">紧凑</option></select></label>
          <label>颜色主题<select id="hub-theme"><option value="system">跟随系统</option>
            <option value="light">浅色</option><option value="dark">深色</option></select></label>
          <label for="hub-opacity">界面不透明度 <output id="hub-opacity-value">70%</output></label>
          <input type="range" id="hub-opacity" min="30" max="100" step="1" value="70">
          <label class="settings-check"><input type="checkbox" id="hub-blur"> 背景模糊</label>
          <label class="settings-check"><input type="checkbox" id="hub-motion"> 减少动画</label>
          <label>AI 额度进度条<select id="hub-quota-display">
            <option value="used">显示已用比例</option><option value="remaining">显示剩余比例</option>
          </select></label>
          <div class="settings-actions"><button class="chip" type="submit" disabled>保存设置</button>
            <button class="chip" type="button" id="hub-defaults">恢复默认</button></div>
          <p class="settings-feedback" role="status" id="hub-settings-status"></p>
        </form>
        <form class="panel settings-card" id="hub-zotero">
          <h2>Zotero</h2>
          <p id="hub-zotero-state" class="muted"></p>
          <label>导入方式<select id="hub-zotero-mode"><option value="official">Zotero 官方 API</option>
            <option value="webdav">WebDAV 收件箱</option></select></label>
          <p id="hub-webdav-info" hidden></p>
          <div id="hub-zotero-official">
          <p>使用具备个人文库读写权限的 API Key，保存后即可从论文详情直接导入。
            <a href="https://www.zotero.org/settings/keys" target="_blank" rel="noopener noreferrer">打开 Zotero 密钥设置</a></p>
          <label>API Key<input type="password" id="hub-zotero-key" autocomplete="off" autocapitalize="none" spellcheck="false"></label>
          <label>收藏夹键（可选）<input type="text" id="hub-zotero-collection" maxlength="8" autocomplete="off" autocapitalize="characters" spellcheck="false"></label>
          </div><div class="settings-actions"><button class="chip" id="hub-zotero-save" type="submit" disabled>连接 Zotero</button>
            <button class="chip" id="hub-zotero-disconnect" type="button" hidden>断开连接</button></div>
          <p class="settings-feedback" role="status" id="hub-zotero-status"></p>
        </form>
        <section class="panel settings-card connection-settings">
          <h2>远程连接</h2>
          <p id="hub-connection-status" class="muted" role="status"></p>
          <label>iPhone 工作台链接<input id="hub-mobile-url" readonly type="url"></label>
          <div class="settings-actions">
            <button class="chip" id="hub-connection-check" type="button">检查连接</button>
            <button class="chip" id="hub-mobile-copy" type="button" disabled>复制链接</button>
          </div>
          <p class="muted">在 iPhone Safari 打开链接，登录后添加到主屏幕。iPhone 端继续使用已有的工作台身份验证。</p>
        </section>
        <section class="panel settings-card account-settings" id="hub-accounts">
          <h2>AI 提供商账户（支持中转站与官方账号登录）</h2>
          <label>提供商<select id="hub-ai-provider"></select></label>
          <div class="account-status muted" id="hub-ai-current"></div>
          <p class="muted">API 渠道支持官方直连与第三方中转站（填写中转 Base URL 与模型名即可）；CLI 渠道直接使用服务器上的官方账号登录，无需 API Key。</p>
          <div id="hub-ai-cli" hidden></div>
          <form id="hub-ai-profiles">
            <label>可用账户<select id="hub-ai-account"></select></label>
            <div class="settings-actions"><button class="chip is-primary" type="submit">设为当前账户</button>
              <button class="chip" id="hub-ai-remove" type="button">移除所选账户</button></div>
          </form>
          <form id="hub-ai-add">
            <div class="account-add-grid">
              <label>账户名称<input id="hub-ai-label" maxlength="60" required placeholder="如 官方账号 / OneAPI 中转"></label>
              <label>API Key<input id="hub-ai-key" type="password" maxlength="4096" autocomplete="off" autocapitalize="none" spellcheck="false" required></label>
              <label id="hub-ai-base-wrap">中转 / 自定义 Base URL<input id="hub-ai-base-url" type="url" maxlength="512" autocomplete="off" autocapitalize="none" spellcheck="false" placeholder="留空走官方直连，如 https://relay.example.com/v1"></label>
              <label id="hub-ai-model-wrap">模型名称<input id="hub-ai-model" maxlength="200" autocomplete="off" autocapitalize="none" spellcheck="false" placeholder="留空使用默认模型，如 gpt-4o / claude-sonnet-4-6"></label>
            </div>
            <label class="settings-check"><input type="checkbox" id="hub-ai-activate-now" checked> 添加后立即设为当前账户</label>
            <button class="chip is-primary" type="submit">添加账户</button>
          </form>
          <p class="settings-feedback" id="hub-ai-status" role="status"></p>
        </section>
      </div>`;
    const get = (id) => root.querySelector('#' + id);
    const opacity = get('hub-opacity'), count = get('hub-paper-count');
    const settingsForm = get('hub-preferences'), zoteroForm = get('hub-zotero');
    const settingsButton = settingsForm.querySelector('[type=submit]');
    const feedback = get('hub-settings-status'), zoteroFeedback = get('hub-zotero-status');
    const zoteroButton = get('hub-zotero-save'), disconnect = get('hub-zotero-disconnect');
    const key = get('hub-zotero-key'), collection = get('hub-zotero-collection');
    const mode = get('hub-zotero-mode'), themeMenu = get('hub-theme');
    let editing = false;
    let zoteroState = null;
    let providerRows = [];
    const provider = get('hub-ai-provider'), account = get('hub-ai-account');
    const accountForm = get('hub-ai-profiles'), addForm = get('hub-ai-add');
    const remove = get('hub-ai-remove'), accountStatus = get('hub-ai-status');
    const commands = {'codex-cli':'codex login','claude-cli':'claude auth login','gemini-cli':'gemini'};
    function hostOf(raw) {
      if (!raw) return '';
      try { return new URL(raw).host; } catch { return raw; }
    }
    function accountOptionText(a) {
      const parts = [a.label];
      if (a.base_url) parts.push('中转 ' + hostOf(a.base_url));
      else parts.push('官方直连');
      if (a.model) parts.push(a.model);
      return parts.join(' · ');
    }
    function displayAccounts(rows, keepSelection = false) {
      const prior = provider.value;
      providerRows = rows;
      provider.replaceChildren(...rows.map(p => new Option(p.label, p.id)));
      if (rows.some(p => p.id === prior)) provider.value = prior;
      const selected = rows.find(p => p.id === provider.value);
      if (!selected) return;
      const currentId = selected.account_id || '';
      const priorAccount = keepSelection ? account.value : currentId;
      account.replaceChildren(new Option('服务器默认账户', ''), ...selected.accounts.map(a => new Option(accountOptionText(a), a.id)));
      account.value = Array.from(account.options).some(option => option.value === priorAccount) ? priorAccount : currentId;
      accountForm.hidden = addForm.hidden = !selected.managed;
      remove.disabled = !account.value;
      const baseWrap = get('hub-ai-base-wrap');
      const baseInput = get('hub-ai-base-url');
      const modelInput = get('hub-ai-model');
      const isRelaySupported = Boolean(selected.supports_relay);
      const isCompatible = selected.id === 'compatible';
      baseWrap.hidden = !isRelaySupported;
      baseInput.required = isCompatible;
      modelInput.required = isCompatible;
      baseInput.placeholder = isCompatible
        ? '必填，如 https://relay.example.com/v1'
        : '选填：留空走官方直连，填中转地址则走中转站';
      modelInput.placeholder = isCompatible
        ? '必填，如 gpt-4o / claude-sonnet-4-6 / deepseek-chat'
        : '选填：留空默认 ' + (selected.model || 'default');
      const routeInfo = selected.base_url ? ' · 中转 ' + hostOf(selected.base_url) : (selected.managed ? ' · 官方直连' : '');
      const modelInfo = selected.model && selected.model !== 'default' ? ' · ' + selected.model : '';
      get('hub-ai-current').textContent = selected.managed
        ? '当前账户 · ' + (selected.account_label || '服务器默认账户') + routeInfo + modelInfo + (selected.configured ? '' : (selected.runtime_ready === false ? '（待安装 Harness SDK）' : '（待配置）'))
        : '官方账号登录（CLI）· ' + (selected.configured ? '已检测到官方 CLI，可直接使用已登录账号' : '尚未检测到官方 CLI');
      const help = get('hub-ai-cli');
      help.hidden = selected.managed;
      help.replaceChildren();
      if (!selected.managed) {
        help.append(document.createTextNode('在运行工作台服务的同一系统账户下执行官方账号登录（使用订阅账号额度，无需 API Key）：'));
        const code = document.createElement('code');
        code.textContent = commands[selected.id] || '';
        help.append(code);
      }
    }
    provider.addEventListener('change', () => displayAccounts(providerRows));
    account.addEventListener('change', () => { remove.disabled = !account.value; });
    async function accountAction(action) {
      const fields = {provider:provider.value, action, id:account.value};
      const activateNow = action === 'add' && get('hub-ai-activate-now')?.checked;
      if (action === 'add') {
        fields.label = get('hub-ai-label').value;
        fields.key = get('hub-ai-key').value;
        fields.base_url = get('hub-ai-base-url').value;
        fields.model = get('hub-ai-model').value;
      }
      const buttons = Array.from(get('hub-accounts').querySelectorAll('button'));
      buttons.forEach(b => { b.disabled = true; });
      try {
        let result = await request('/api/settings/accounts', fields);
        if (activateNow && result.account_id) {
          result = await request('/api/settings/accounts', {provider: provider.value, action: 'activate', id: result.account_id});
        }
        get('hub-ai-key').value = '';
        if (action === 'add') {
          get('hub-ai-label').value = '';
          get('hub-ai-base-url').value = '';
          get('hub-ai-model').value = '';
        }
        displayAccounts(result.providers);
        accountStatus.textContent = {
          add: activateNow ? '账户已添加并设为当前账户。' : '账户已添加，可在列表中切换。',
          activate: '已切换当前账户。',
          remove: '已移除账户。'
        }[action];
      } catch (err) { accountStatus.textContent = err.message; }
      finally { buttons.forEach(b => { b.disabled = false; }); remove.disabled = !account.value; }
    }
    accountForm.addEventListener('submit', (event) => { event.preventDefault(); accountAction('activate'); });
    addForm.addEventListener('submit', (event) => { event.preventDefault(); accountAction('add'); });
    remove.addEventListener('click', () => {
      if (account.value && window.confirm('移除所选 AI 提供商账户？')) accountAction('remove');
    });

    const remote = get('hub-connection-status'), mobileUrl = get('hub-mobile-url');
    const check = get('hub-connection-check'), copy = get('hub-mobile-copy');
    async function checkConnection() {
      check.disabled = true;
      remote.textContent = '正在检查…';
      const start = performance.now();
      try {
        const result = await request('/api/connection');
        const address = new URL('/#overview', result.public_url || location.origin);
        const local = ['127.0.0.1', 'localhost', '::1', '[::1]'].includes(address.hostname);
        const auth = {password:'工作台密码',proxy:'已配置身份代理',local:'本机访问'}[result.authentication];
        remote.textContent = '已连接 · ' + Math.round(performance.now() - start) + ' ms · ' + auth +
          (local ? ' · 本机地址，仅当前设备可用。' : address.protocol !== 'https:' ? ' · 安装 PWA 需要 HTTPS。' : ' · HTTPS');
        mobileUrl.value = address.href;
        copy.disabled = false;
      } catch (err) { remote.textContent = err.message; }
      finally { check.disabled = false; }
    }
    check.addEventListener('click', checkConnection);
    copy.addEventListener('click', async () => {
      try { await navigator.clipboard.writeText(mobileUrl.value); copy.textContent = '已复制'; }
      catch { mobileUrl.select(); }
    });
    checkConnection();

    function fill(values) {
      get('hub-density').value = values.density;
      get('hub-start-view').value = values.start_view;
      get('hub-refresh-seconds').value = values.refresh_seconds;
      themeMenu.value = values.theme;
      opacity.value = values.opacity;
      count.value = values.paper_count;
      get('hub-opacity-value').value = opacity.value + '%';
      get('hub-blur').checked = values.blur;
      get('hub-motion').checked = values.reduce_motion;
      get('hub-quota-display').value = values.quota_display;
    }
    function displayZoteroMode() {
      const webdav = mode.value === 'webdav';
      get('hub-zotero-official').hidden = webdav;
      const help = get('hub-webdav-info');
      help.hidden = !webdav;
      help.textContent = zoteroState?.webdav_configured
        ? '点击论文详情的「存入 Zotero」会将条目加入 WebDAV 收件箱，再由 Mac 同步程序导入。'
        : '请先在服务器配置独立的 WebDAV 收件目录，再在 Mac 运行同步程序。见仓库 README。';
      zoteroButton.textContent = webdav ? '验证并启用 WebDAV' : (zoteroState?.configured ? '保存官方 API 配置' : '连接 Zotero');
      zoteroButton.disabled = !zoteroState || (webdav && !zoteroState.webdav_configured);
      disconnect.hidden = webdav || !zoteroState?.configured;
    }
    function showConnection(result) {
      zoteroState = result;
      configured = result.mode === 'webdav' ? result.webdav_configured : result.configured;
      mode.value = result.mode || 'official';
      get('hub-zotero-state').textContent = result.mode === 'webdav' ? '当前导入方式 · WebDAV 收件箱' :
        result.configured ? '已连接个人文库' + (result.collection ? ' · 收藏夹 ' + result.collection : '') : '尚未连接';
      collection.value = result.collection;
      key.placeholder = result.configured ? '留空保留当前密钥' : '';
      displayZoteroMode();
    }
    mode.addEventListener('change', displayZoteroMode);
    themeMenu.addEventListener('change', () => { draftTheme = themeMenu.value; apply(); });
    settingsForm.addEventListener('input', () => { editing = true; });
    opacity.addEventListener('input', () => {
      draftOpacity = opacity.valueAsNumber;
      get('hub-opacity-value').value = opacity.value + '%';
      apply();
    });
    get('hub-defaults').addEventListener('click', () => {
      editing = true;
      fill(defaults);
      draftTheme = themeMenu.value;
      draftOpacity = opacity.valueAsNumber;
      apply();
      feedback.textContent = '已恢复默认值，保存后生效。';
    });
    settingsForm.addEventListener('submit', async (event) => {
      event.preventDefault();
      settingsButton.disabled = true;
      const values = {
        density:get('hub-density').value, start_view:get('hub-start-view').value,
        refresh_seconds:Number(get('hub-refresh-seconds').value), theme:themeMenu.value, opacity:opacity.valueAsNumber, paper_count:count.valueAsNumber, blur:get('hub-blur').checked,
        reduce_motion:get('hub-motion').checked, quota_display:get('hub-quota-display').value
      };
      try {
        const result = await request('/api/settings', values);
        draftOpacity = draftTheme = null;
        apply(result.preferences);
        feedback.textContent = '已保存。';
      } catch (err) { feedback.textContent = err.message; }
      finally { settingsButton.disabled = false; }
    });
    async function updateConnection(disconnecting) {
      zoteroButton.disabled = disconnect.disabled = true;
      zoteroFeedback.textContent = '正在连接 Zotero…';
      try {
        const result = await request('/api/settings/zotero', disconnecting ?
          {disconnect:true} : {mode:mode.value, key:key.value, collection:collection.value});
        key.value = '';
        showConnection(result.zotero);
        zoteroFeedback.textContent = disconnecting ? '已断开。' : mode.value === 'webdav' ?
          '已启用 WebDAV 收件箱。' : '已保存，可以从论文详情直接导入。';
      } catch (err) { zoteroFeedback.textContent = err.message; }
      finally { zoteroButton.disabled = disconnect.disabled = false; }
    }
    zoteroForm.addEventListener('submit', (event) => { event.preventDefault(); updateConnection(false); });
    disconnect.addEventListener('click', () => updateConnection(true));
    fill(current);
    request('/api/settings').then((result) => {
      if (!settingsForm.isConnected) return;
      apply(result.preferences);
      if (!editing) fill(result.preferences);
      showConnection(result.zotero);
      displayAccounts(result.providers || []);
      settingsButton.disabled = false;
    }).catch((err) => { feedback.textContent = err.message; });
  }

  async function savePaper(button) {
    const feedback = button.closest('.paper-toolbar')?.nextElementSibling || button.parentElement.nextElementSibling;
    button.disabled = true;
    feedback.textContent = '正在存入 Zotero…';
    try {
      const result = await request('/api/papers/zotero', {paper_id:button.dataset.id});
      if (result.queued) {
        feedback.textContent = result.already ? 'WebDAV 收件箱已有此条目。' : '已加入 WebDAV 收件箱，等待 Mac 导入。';
        return;
      }
      feedback.textContent = result.already ? 'Zotero 文库中已有此论文。 ' : '已存入 Zotero。 ';
      const link = document.createElement('a');
      link.href = result.url;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      link.textContent = '查看条目';
      feedback.append(link);
    } catch (err) {
      feedback.textContent = err.message + ' ';
      if (!configured) {
        const link = document.createElement('a');
        link.href = '#settings';
        link.textContent = '打开设置';
        feedback.append(link);
      }
    } finally { button.disabled = false; }
  }

  window.HubPreferences = {
    apply, mount, savePaper, get:() => current,
    clearPreview:() => { draftOpacity = draftTheme = null; apply(); }
  };
})();
