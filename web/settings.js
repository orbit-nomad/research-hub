'use strict';

(() => {
  const THEME_KEY = 'research-hub.theme.v1';
  const validThemes = new Set(['system', 'light', 'dark']);
  let savedLocalTheme = null;
  try {
    const raw = localStorage.getItem(THEME_KEY);
    if (validThemes.has(raw)) savedLocalTheme = raw;
  } catch {}

  const defaults = {
    opacity: 72,
    blur: true,
    reduce_motion: false,
    quota_display: 'used',
    paper_count: 5,
    theme: savedLocalTheme || 'system',
    start_view: 'hud',
    refresh_seconds: 3,
    density: 'comfortable'
  };
  let current = { ...defaults };
  let draftOpacity = null;
  let configured = false;
  let pendingSaveCount = 0;
  let themeLockedLocally = Boolean(savedLocalTheme);
  const system = matchMedia('(prefers-color-scheme: light)');

  function persistLocalTheme(theme) {
    if (!validThemes.has(theme)) return;
    try {
      localStorage.setItem(THEME_KEY, theme);
    } catch {}
  }

  function apply(values, fromServer = false) {
    if (values) {
      // Never let a background poll overwrite an in-flight save or a freshly locked user theme.
      if (fromServer && pendingSaveCount > 0) {
        const { theme: _ignoreTheme, ...rest } = values;
        current = { ...current, ...rest };
      } else if (fromServer && themeLockedLocally && savedLocalTheme && values.theme !== savedLocalTheme) {
        current = { ...current, ...values, theme: savedLocalTheme };
      } else {
        current = { ...current, ...values };
        if (validThemes.has(current.theme)) {
          savedLocalTheme = current.theme;
          persistLocalTheme(current.theme);
        }
      }
    }
    const root = document.documentElement;
    root.style.setProperty('--hub-opacity', (draftOpacity ?? current.opacity) / 100);
    root.toggleAttribute('data-hub-no-blur', !current.blur);
    root.toggleAttribute('data-hub-less-motion', current.reduce_motion);
    root.dataset.density = current.density;
    if (values) window.dispatchEvent(new CustomEvent('researchhub:preferences', { detail: current }));
    const theme = validThemes.has(current.theme) ? current.theme : 'system';
    const resolved = theme === 'system' ? (system.matches ? 'light' : 'dark') : theme;
    root.dataset.theme = resolved;
    root.dataset.themePref = theme;
    const metaTheme = document.querySelector('meta[name=theme-color]');
    if (metaTheme) metaTheme.content = resolved === 'light' ? '#e9e9ec' : '#0f0f10';
  }

  system.addEventListener('change', () => {
    if (current.theme === 'system') apply();
  });
  apply();

  async function request(path, data) {
    const response = await fetch(
      path,
      data
        ? {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'X-Research-Hub': 'settings' },
            body: JSON.stringify(data),
            signal: AbortSignal.timeout(45000)
          }
        : { cache: 'no-store', signal: AbortSignal.timeout(12000) }
    );
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || '请求未完成，请重试');
    return result;
  }

  async function savePreferencesNow(nextValues, feedbackNode) {
    const merged = { ...current, ...nextValues };
    current = merged;
    if (validThemes.has(merged.theme)) {
      savedLocalTheme = merged.theme;
      themeLockedLocally = true;
      persistLocalTheme(merged.theme);
    }
    apply();
    pendingSaveCount++;
    try {
      const result = await request('/api/settings', {
        density: merged.density,
        start_view: merged.start_view,
        refresh_seconds: Number(merged.refresh_seconds),
        theme: merged.theme,
        opacity: Number(merged.opacity),
        paper_count: Number(merged.paper_count),
        blur: Boolean(merged.blur),
        reduce_motion: Boolean(merged.reduce_motion),
        quota_display: merged.quota_display
      });
      themeLockedLocally = false;
      savedLocalTheme = result.preferences.theme;
      persistLocalTheme(savedLocalTheme);
      current = { ...current, ...result.preferences };
      apply();
      if (feedbackNode) feedbackNode.textContent = '已自动保存。';
    } catch (err) {
      if (feedbackNode) feedbackNode.textContent = err.message;
    } finally {
      pendingSaveCount = Math.max(0, pendingSaveCount - 1);
    }
  }

  function segmentedMarkup(name, options) {
    return (
      '<div class="apple-segmented" role="radiogroup" data-segment="' +
      name +
      '">' +
      options
        .map(
          ([val, label]) =>
            '<button type="button" role="radio" aria-checked="false" data-value="' +
            val +
            '">' +
            label +
            '</button>'
        )
        .join('') +
      '</div>'
    );
  }

  function mount(root) {
    root.innerHTML = `
      <div class="hub-settings">
        <form class="panel settings-card" id="hub-preferences">
          <div class="settings-section-head">
            <h2>外观与显示</h2>
            <span class="muted">切换后立即生效并同步至所有设备</span>
          </div>
          <div class="settings-group">
            <div class="settings-row">
              <div class="settings-row-label"><strong>颜色主题</strong><span class="muted">选择后锁定，不会随页面切换变动</span></div>
              ${segmentedMarkup('theme', [
                ['light', '浅色'],
                ['dark', '深色'],
                ['system', '跟随系统']
              ])}
              <input type="hidden" id="hub-theme" value="system">
            </div>
            <div class="settings-row">
              <div class="settings-row-label"><strong>信息密度</strong><span class="muted">调整列表与卡片间距</span></div>
              ${segmentedMarkup('density', [
                ['comfortable', '舒适'],
                ['compact', '紧凑']
              ])}
              <input type="hidden" id="hub-density" value="comfortable">
            </div>
            <div class="settings-row">
              <div class="settings-row-label"><strong>界面不透明度</strong><output id="hub-opacity-value" class="muted">72%</output></div>
              <input type="range" id="hub-opacity" class="apple-range" min="30" max="100" step="1" value="72">
            </div>
            <label class="settings-row settings-toggle-row">
              <span class="settings-row-label"><strong>毛玻璃背景模糊</strong><span class="muted">Liquid Glass 半透明质感</span></span>
              <span class="apple-switch"><input type="checkbox" id="hub-blur"><i></i></span>
            </label>
            <label class="settings-row settings-toggle-row">
              <span class="settings-row-label"><strong>减少动态效果</strong><span class="muted">降低界面过渡与动画</span></span>
              <span class="apple-switch"><input type="checkbox" id="hub-motion"><i></i></span>
            </label>
          </div>

          <div class="settings-section-head settings-subheading">
            <h2>通用与数据</h2>
          </div>
          <div class="settings-group">
            <div class="settings-row">
              <div class="settings-row-label"><strong>网页启动视图</strong></div>
              ${segmentedMarkup('start_view', [
                ['hud', '紧凑横条'],
                ['overview', '完整工作台']
              ])}
              <input type="hidden" id="hub-start-view" value="hud">
            </div>
            <label class="settings-row">
              <span class="settings-row-label"><strong>数据刷新频率</strong></span>
              <select id="hub-refresh-seconds" class="apple-select">
                <option value="3">每 3 秒</option>
                <option value="10">每 10 秒</option>
                <option value="30">每 30 秒</option>
                <option value="60">每分钟</option>
              </select>
            </label>
            <label class="settings-row">
              <span class="settings-row-label"><strong>每日精读篇数</strong><span class="muted">1–20 篇，下次刷新生效</span></span>
              <input type="number" id="hub-paper-count" class="apple-number" min="1" max="20" step="1" required>
            </label>
            <label class="settings-row">
              <span class="settings-row-label"><strong>AI 额度进度条</strong></span>
              <select id="hub-quota-display" class="apple-select">
                <option value="used">显示已用比例</option>
                <option value="remaining">显示剩余比例</option>
              </select>
            </label>
          </div>
          <div class="settings-actions">
            <button class="chip is-primary" type="submit" disabled>保存全部设置</button>
            <button class="chip" type="button" id="hub-defaults">恢复默认</button>
          </div>
          <p class="settings-feedback" role="status" id="hub-settings-status"></p>
        </form>

        <div class="settings-side-stack">
          <form class="panel settings-card" id="hub-zotero">
            <div class="settings-section-head">
              <h2>Zotero 文库同步</h2>
              <p id="hub-zotero-state" class="muted"></p>
            </div>
            <label class="settings-field">导入方式
              <select id="hub-zotero-mode" class="apple-select">
                <option value="official">Zotero 官方 API</option>
                <option value="webdav">WebDAV 收件箱</option>
              </select>
            </label>
            <p id="hub-webdav-info" class="muted" hidden></p>
            <div id="hub-zotero-official">
              <p class="muted">使用具备个人文库读写权限的 API Key，保存后即可在论文精读中一键存入。
                <a href="https://www.zotero.org/settings/keys" target="_blank" rel="noopener noreferrer">获取 Zotero 密钥 ↗</a>
              </p>
              <label class="settings-field">API Key<input type="password" id="hub-zotero-key" autocomplete="off" autocapitalize="none" spellcheck="false"></label>
              <label class="settings-field">收藏夹键（可选）<input type="text" id="hub-zotero-collection" maxlength="8" autocomplete="off" autocapitalize="characters" spellcheck="false"></label>
            </div>
            <div class="settings-actions">
              <button class="chip is-primary" id="hub-zotero-save" type="submit" disabled>连接 Zotero</button>
              <button class="chip" id="hub-zotero-disconnect" type="button" hidden>断开连接</button>
            </div>
            <p class="settings-feedback" role="status" id="hub-zotero-status"></p>
          </form>

          <section class="panel settings-card connection-settings">
            <div class="settings-section-head">
              <h2>远程连接与 iPhone PWA</h2>
              <p id="hub-connection-status" class="muted" role="status"></p>
            </div>
            <label class="settings-field">iPhone 工作台链接<input id="hub-mobile-url" readonly type="url"></label>
            <div class="widget-entry-card">
              <div class="widget-entry-copy">
                <strong>iPhone 桌面小组件 · Scriptable</strong>
                <span class="muted">大号科研总览 Bento、中号双栏、小号与锁屏小组件，自动匹配深浅色</span>
              </div>
              <button class="chip" type="button" data-action="widget-guide">预览与安装</button>
            </div>
            <div class="settings-actions">
              <button class="chip" id="hub-connection-check" type="button">检查连接</button>
              <button class="chip is-primary" id="hub-mobile-copy" type="button" disabled>复制链接</button>
            </div>
            <p class="muted">Safari 打开链接点「添加到主屏幕」即可以独立全屏 App 运行。</p>
          </section>
        </div>

        <section class="panel settings-card account-settings" id="hub-accounts">
          <div class="settings-section-head">
            <h2>AI 提供商账户</h2>
            <span class="muted">同时支持中转站（自定义 Base URL / 模型）与官方 CLI 账号登录</span>
          </div>
          <label class="settings-field">选择提供商<select id="hub-ai-provider" class="apple-select"></select></label>
          <div class="account-status muted" id="hub-ai-current"></div>
          <div id="hub-ai-cli" hidden></div>
          <form id="hub-ai-profiles">
            <label class="settings-field">可用账户<select id="hub-ai-account" class="apple-select"></select></label>
            <div class="settings-actions">
              <button class="chip is-primary" type="submit">设为当前账户</button>
              <button class="chip" id="hub-ai-remove" type="button">移除所选账户</button>
            </div>
          </form>
          <form id="hub-ai-add">
            <div class="account-add-grid">
              <label class="settings-field">账户名称<input id="hub-ai-label" maxlength="60" required placeholder="如 官方账号 / OneAPI 中转"></label>
              <label class="settings-field">API Key<input id="hub-ai-key" type="password" maxlength="4096" autocomplete="off" autocapitalize="none" spellcheck="false" required></label>
              <label class="settings-field" id="hub-ai-base-wrap">中转 / 自定义 Base URL<input id="hub-ai-base-url" type="url" maxlength="512" autocomplete="off" autocapitalize="none" spellcheck="false" placeholder="留空走官方直连，如 https://relay.example.com/v1"></label>
              <label class="settings-field" id="hub-ai-model-wrap">模型名称<input id="hub-ai-model" maxlength="200" autocomplete="off" autocapitalize="none" spellcheck="false" placeholder="留空使用默认模型，如 gpt-4o / claude-sonnet-4-6"></label>
            </div>
            <label class="settings-check-inline">
              <span class="apple-switch"><input type="checkbox" id="hub-ai-activate-now" checked><i></i></span>
              <span>添加后立即设为当前账户</span>
            </label>
            <button class="chip is-primary" type="submit">添加账户</button>
          </form>
          <p class="settings-feedback" id="hub-ai-status" role="status"></p>
        </section>
      </div>`;

    const get = (id) => root.querySelector('#' + id);
    const opacity = get('hub-opacity'),
      count = get('hub-paper-count');
    const settingsForm = get('hub-preferences'),
      zoteroForm = get('hub-zotero');
    const settingsButton = settingsForm.querySelector('[type=submit]');
    const feedback = get('hub-settings-status'),
      zoteroFeedback = get('hub-zotero-status');
    const zoteroButton = get('hub-zotero-save'),
      disconnect = get('hub-zotero-disconnect');
    const key = get('hub-zotero-key'),
      collection = get('hub-zotero-collection');
    const mode = get('hub-zotero-mode'),
      themeInput = get('hub-theme');
    let editing = false;
    let zoteroState = null;
    let providerRows = [];

    function syncSegment(name, value) {
      const group = root.querySelector('[data-segment="' + name + '"]');
      if (!group) return;
      group.querySelectorAll('[data-value]').forEach((btn) => {
        btn.setAttribute('aria-checked', String(btn.dataset.value === value));
      });
    }

    root.querySelectorAll('[data-segment]').forEach((group) => {
      const segName = group.dataset.segment;
      group.addEventListener('click', (ev) => {
        const btn = ev.target.closest('[data-value]');
        if (!btn) return;
        const val = btn.dataset.value;
        syncSegment(segName, val);
        const hiddenId = { theme: 'hub-theme', density: 'hub-density', start_view: 'hub-start-view' }[segName];
        if (hiddenId && get(hiddenId)) get(hiddenId).value = val;
        editing = true;
        savePreferencesNow({ [segName]: val }, feedback);
      });
    });

    const provider = get('hub-ai-provider'),
      account = get('hub-ai-account');
    const accountForm = get('hub-ai-profiles'),
      addForm = get('hub-ai-add');
    const remove = get('hub-ai-remove'),
      accountStatus = get('hub-ai-status');
    const commands = { 'codex-cli': 'codex login', 'claude-cli': 'claude auth login', 'gemini-cli': 'gemini' };
    function hostOf(raw) {
      if (!raw) return '';
      try {
        return new URL(raw).host;
      } catch {
        return raw;
      }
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
      provider.replaceChildren(...rows.map((p) => new Option(p.label, p.id)));
      if (rows.some((p) => p.id === prior)) provider.value = prior;
      const selected = rows.find((p) => p.id === provider.value);
      if (!selected) return;
      const currentId = selected.account_id || '';
      const priorAccount = keepSelection ? account.value : currentId;
      account.replaceChildren(
        new Option('服务器默认账户', ''),
        ...selected.accounts.map((a) => new Option(accountOptionText(a), a.id))
      );
      account.value = Array.from(account.options).some((option) => option.value === priorAccount)
        ? priorAccount
        : currentId;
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
      const routeInfo = selected.base_url
        ? ' · 中转 ' + hostOf(selected.base_url)
        : selected.managed
          ? ' · 官方直连'
          : '';
      const modelInfo = selected.model && selected.model !== 'default' ? ' · ' + selected.model : '';
      get('hub-ai-current').textContent = selected.managed
        ? '当前账户 · ' +
          (selected.account_label || '服务器默认账户') +
          routeInfo +
          modelInfo +
          (selected.configured ? '' : selected.runtime_ready === false ? '（待安装 Harness SDK）' : '（待配置）')
        : '官方账号登录（CLI）· ' +
          (selected.configured ? '已检测到官方 CLI，可直接使用已登录账号' : '尚未检测到官方 CLI');
      const help = get('hub-ai-cli');
      help.hidden = selected.managed;
      help.replaceChildren();
      if (!selected.managed) {
        help.append(
          document.createTextNode('在运行工作台服务的同一系统账户下执行官方账号登录（使用订阅账号额度，无需 API Key）：')
        );
        const code = document.createElement('code');
        code.textContent = commands[selected.id] || '';
        help.append(code);
      }
    }
    provider.addEventListener('change', () => displayAccounts(providerRows));
    account.addEventListener('change', () => {
      remove.disabled = !account.value;
    });
    async function accountAction(action) {
      const fields = { provider: provider.value, action, id: account.value };
      const activateNow = action === 'add' && get('hub-ai-activate-now')?.checked;
      if (action === 'add') {
        fields.label = get('hub-ai-label').value;
        fields.key = get('hub-ai-key').value;
        fields.base_url = get('hub-ai-base-url').value;
        fields.model = get('hub-ai-model').value;
      }
      const buttons = Array.from(get('hub-accounts').querySelectorAll('button'));
      buttons.forEach((b) => {
        b.disabled = true;
      });
      try {
        let result = await request('/api/settings/accounts', fields);
        if (activateNow && result.account_id) {
          result = await request('/api/settings/accounts', {
            provider: provider.value,
            action: 'activate',
            id: result.account_id
          });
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
      } catch (err) {
        accountStatus.textContent = err.message;
      } finally {
        buttons.forEach((b) => {
          b.disabled = false;
        });
        remove.disabled = !account.value;
      }
    }
    accountForm.addEventListener('submit', (event) => {
      event.preventDefault();
      accountAction('activate');
    });
    addForm.addEventListener('submit', (event) => {
      event.preventDefault();
      accountAction('add');
    });
    remove.addEventListener('click', () => {
      if (account.value && window.confirm('移除所选 AI 提供商账户？')) accountAction('remove');
    });

    const remote = get('hub-connection-status'),
      mobileUrl = get('hub-mobile-url');
    const check = get('hub-connection-check'),
      copy = get('hub-mobile-copy');
    async function checkConnection() {
      check.disabled = true;
      remote.textContent = '正在检查…';
      const start = performance.now();
      try {
        const result = await request('/api/connection');
        const address = new URL('/#overview', result.public_url || location.origin);
        const local = ['127.0.0.1', 'localhost', '::1', '[::1]'].includes(address.hostname);
        const auth = { password: '工作台密码', proxy: '已配置身份代理', local: '本机访问' }[result.authentication];
        remote.textContent =
          '已连接 · ' +
          Math.round(performance.now() - start) +
          ' ms · ' +
          auth +
          (local ? ' · 本机地址' : address.protocol !== 'https:' ? ' · 安装 PWA 需要 HTTPS' : ' · HTTPS');
        mobileUrl.value = address.href;
        copy.disabled = false;
      } catch (err) {
        remote.textContent = err.message;
      } finally {
        check.disabled = false;
      }
    }
    check.addEventListener('click', checkConnection);
    copy.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(mobileUrl.value);
        copy.textContent = '已复制';
        setTimeout(() => {
          if (copy.isConnected) copy.textContent = '复制链接';
        }, 1800);
      } catch {
        mobileUrl.select();
      }
    });
    checkConnection();

    function fill(values) {
      get('hub-density').value = values.density;
      syncSegment('density', values.density);
      get('hub-start-view').value = values.start_view;
      syncSegment('start_view', values.start_view);
      get('hub-refresh-seconds').value = values.refresh_seconds;
      themeInput.value = values.theme;
      syncSegment('theme', values.theme);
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
      zoteroButton.textContent = webdav
        ? '验证并启用 WebDAV'
        : zoteroState?.configured
          ? '保存官方 API 配置'
          : '连接 Zotero';
      zoteroButton.disabled = !zoteroState || (webdav && !zoteroState.webdav_configured);
      disconnect.hidden = webdav || !zoteroState?.configured;
    }

    function showConnection(result) {
      zoteroState = result;
      configured = result.mode === 'webdav' ? result.webdav_configured : result.configured;
      mode.value = result.mode || 'official';
      get('hub-zotero-state').textContent =
        result.mode === 'webdav'
          ? '当前导入方式 · WebDAV 收件箱'
          : result.configured
            ? '已连接个人文库' + (result.collection ? ' · 收藏夹 ' + result.collection : '')
            : '尚未连接';
      collection.value = result.collection;
      key.placeholder = result.configured ? '留空保留当前密钥' : '';
      displayZoteroMode();
    }

    mode.addEventListener('change', displayZoteroMode);
    settingsForm.addEventListener('input', () => {
      editing = true;
    });
    opacity.addEventListener('input', () => {
      draftOpacity = opacity.valueAsNumber;
      get('hub-opacity-value').value = opacity.value + '%';
      apply();
    });
    opacity.addEventListener('change', () => {
      draftOpacity = null;
      savePreferencesNow({ opacity: opacity.valueAsNumber }, feedback);
    });
    get('hub-blur').addEventListener('change', () => {
      savePreferencesNow({ blur: get('hub-blur').checked }, feedback);
    });
    get('hub-motion').addEventListener('change', () => {
      savePreferencesNow({ reduce_motion: get('hub-motion').checked }, feedback);
    });
    get('hub-refresh-seconds').addEventListener('change', () => {
      savePreferencesNow({ refresh_seconds: Number(get('hub-refresh-seconds').value) }, feedback);
    });
    get('hub-quota-display').addEventListener('change', () => {
      savePreferencesNow({ quota_display: get('hub-quota-display').value }, feedback);
    });
    count.addEventListener('change', () => {
      const val = Math.min(20, Math.max(1, Math.round(count.valueAsNumber || 5)));
      count.value = String(val);
      savePreferencesNow({ paper_count: val }, feedback);
    });

    get('hub-defaults').addEventListener('click', () => {
      editing = true;
      draftOpacity = null;
      const resetValues = { ...defaults, theme: 'system' };
      fill(resetValues);
      savePreferencesNow(resetValues, feedback);
    });

    settingsForm.addEventListener('submit', async (event) => {
      event.preventDefault();
      settingsButton.disabled = true;
      draftOpacity = null;
      const values = {
        density: get('hub-density').value,
        start_view: get('hub-start-view').value,
        refresh_seconds: Number(get('hub-refresh-seconds').value),
        theme: themeInput.value,
        opacity: opacity.valueAsNumber,
        paper_count: count.valueAsNumber,
        blur: get('hub-blur').checked,
        reduce_motion: get('hub-motion').checked,
        quota_display: get('hub-quota-display').value
      };
      try {
        await savePreferencesNow(values, feedback);
        feedback.textContent = '设置已保存。';
      } finally {
        settingsButton.disabled = false;
      }
    });

    async function updateConnection(disconnecting) {
      zoteroButton.disabled = disconnect.disabled = true;
      zoteroFeedback.textContent = '正在连接 Zotero…';
      try {
        const result = await request(
          '/api/settings/zotero',
          disconnecting ? { disconnect: true } : { mode: mode.value, key: key.value, collection: collection.value }
        );
        key.value = '';
        showConnection(result.zotero);
        zoteroFeedback.textContent = disconnecting
          ? '已断开。'
          : mode.value === 'webdav'
            ? '已启用 WebDAV 收件箱。'
            : '已保存，可以从论文详情直接导入。';
      } catch (err) {
        zoteroFeedback.textContent = err.message;
      } finally {
        zoteroButton.disabled = disconnect.disabled = false;
      }
    }
    zoteroForm.addEventListener('submit', (event) => {
      event.preventDefault();
      updateConnection(false);
    });
    disconnect.addEventListener('click', () => updateConnection(true));
    fill(current);
    request('/api/settings')
      .then((result) => {
        if (!settingsForm.isConnected) return;
        apply(result.preferences, true);
        if (!editing) fill(current);
        showConnection(result.zotero);
        displayAccounts(result.providers || []);
        settingsButton.disabled = false;
      })
      .catch((err) => {
        feedback.textContent = err.message;
      });
  }

  async function savePaper(button) {
    const feedback = button.closest('.paper-toolbar')?.nextElementSibling || button.parentElement.nextElementSibling;
    button.disabled = true;
    feedback.textContent = '正在存入 Zotero…';
    try {
      const result = await request('/api/papers/zotero', { paper_id: button.dataset.id });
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
    } finally {
      button.disabled = false;
    }
  }

  window.HubPreferences = {
    apply: (values) => apply(values, true),
    mount,
    savePaper,
    setTheme: (theme) => {
      if (validThemes.has(theme)) return savePreferencesNow({ theme });
    },
    get: () => current,
    clearPreview: () => {
      draftOpacity = null;
      apply();
    }
  };
})();
