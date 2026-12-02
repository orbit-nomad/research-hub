'use strict';

(() => {
  let current = {opacity:70, blur:true, reduce_motion:false, quota_display:'used', paper_count:5, theme:'system'};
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
    const theme = draftTheme ?? current.theme;
    root.dataset.theme = theme === 'system' ? (system.matches ? 'light' : 'dark') : theme;
    document.querySelector('meta[name=theme-color]').content = root.dataset.theme === 'light' ? '#dbeaf3' : '#112e40';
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
          <h2>外观与内容</h2>
          <label>颜色主题<select id="hub-theme"><option value="system">跟随系统</option>
            <option value="light">浅色</option><option value="dark">深色</option></select></label>
          <label for="hub-opacity">界面不透明度 <output id="hub-opacity-value">70%</output></label>
          <input type="range" id="hub-opacity" min="30" max="100" step="1" value="70">
          <label class="settings-check"><input type="checkbox" id="hub-blur"> 背景模糊</label>
          <label class="settings-check"><input type="checkbox" id="hub-motion"> 减少动画</label>
          <label>AI 额度进度条<select id="hub-quota-display">
            <option value="used">显示已用比例</option><option value="remaining">显示剩余比例</option>
          </select></label>
          <label>每日精读篇数<input type="number" id="hub-paper-count" min="1" max="20" step="1" required></label>
          <p class="muted">下一次论文刷新采用新篇数，最多收录符合条件的论文。</p>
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
        <section class="panel settings-card account-settings" id="hub-accounts">
          <h2>AI 提供商账户</h2>
          <label>提供商<select id="hub-ai-provider"></select></label>
          <div class="account-status muted" id="hub-ai-current"></div>
          <div id="hub-ai-cli" hidden></div>
          <form id="hub-ai-profiles">
            <label>可用账户<select id="hub-ai-account"></select></label>
            <div class="settings-actions"><button class="chip" type="submit">设为当前账户</button>
              <button class="chip" id="hub-ai-remove" type="button">移除所选账户</button></div>
          </form>
          <form id="hub-ai-add">
            <label>账户名称<input id="hub-ai-label" maxlength="60" required placeholder="如 个人或实验室"></label>
            <label>API Key<input id="hub-ai-key" type="password" maxlength="4096" autocomplete="off" autocapitalize="none" spellcheck="false" required></label>
            <button class="chip" type="submit">添加账户</button>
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
    function displayAccounts(rows, keepSelection = false) {
      const prior = provider.value;
      providerRows = rows;
      provider.replaceChildren(...rows.map(p => new Option(p.label, p.id)));
      if (rows.some(p => p.id === prior)) provider.value = prior;
      const selected = rows.find(p => p.id === provider.value);
      if (!selected) return;
      const currentId = selected.account_id || '';
      const priorAccount = keepSelection ? account.value : currentId;
      account.replaceChildren(new Option('服务器默认账户', ''), ...selected.accounts.map(a => new Option(a.label, a.id)));
      account.value = Array.from(account.options).some(option => option.value === priorAccount) ? priorAccount : currentId;
      accountForm.hidden = addForm.hidden = !selected.managed;
      remove.disabled = !account.value;
      get('hub-ai-current').textContent = selected.managed
        ? '当前账户 · ' + (selected.account_label || '服务器默认账户') + (selected.configured ? '' : '（待配置）')
        : (selected.configured ? '已检测到官方 CLI' : '尚未检测到官方 CLI');
      const help = get('hub-ai-cli');
      help.hidden = selected.managed;
      help.replaceChildren();
      if (!selected.managed) {
        help.append(document.createTextNode('在工作台服务器的同一系统账户下登录。'));
        const code = document.createElement('code');
        code.textContent = commands[selected.id] || '';
        help.append(code);
      }
    }
    provider.addEventListener('change', () => displayAccounts(providerRows));
    account.addEventListener('change', () => { remove.disabled = !account.value; });
    async function accountAction(action) {
      const fields = {provider:provider.value, action, id:account.value};
      if (action === 'add') {
        fields.label = get('hub-ai-label').value;
        fields.key = get('hub-ai-key').value;
      }
      const buttons = Array.from(get('hub-accounts').querySelectorAll('button'));
      buttons.forEach(b => { b.disabled = true; });
      try {
        const result = await request('/api/settings/accounts', fields);
        get('hub-ai-key').value = '';
        if (action === 'add') get('hub-ai-label').value = '';
        displayAccounts(result.providers);
        accountStatus.textContent = {add:'账户已添加。可在列表中切换。',activate:'已切换当前账户。',remove:'已移除账户。'}[action];
      } catch (err) { accountStatus.textContent = err.message; }
      finally { buttons.forEach(b => { b.disabled = false; }); remove.disabled = !account.value; }
    }
    accountForm.addEventListener('submit', (event) => { event.preventDefault(); accountAction('activate'); });
    addForm.addEventListener('submit', (event) => { event.preventDefault(); accountAction('add'); });
    remove.addEventListener('click', () => {
      if (account.value && window.confirm('移除所选 AI 提供商账户？')) accountAction('remove');
    });

    function fill(values) {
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
      fill({opacity:70, blur:true, reduce_motion:false, quota_display:'used', paper_count:5, theme:'system'});
      draftTheme = themeMenu.value;
      draftOpacity = opacity.valueAsNumber;
      apply();
      feedback.textContent = '已恢复默认值，保存后生效。';
    });
    settingsForm.addEventListener('submit', async (event) => {
      event.preventDefault();
      settingsButton.disabled = true;
      const values = {
        theme:themeMenu.value, opacity:opacity.valueAsNumber, paper_count:count.valueAsNumber, blur:get('hub-blur').checked,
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
    const feedback = button.parentElement.nextElementSibling;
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
