'use strict';

(() => {
  let current = {opacity:70, blur:true, reduce_motion:false, quota_display:'used', paper_count:5};
  let draftOpacity = null;
  let configured = false;

  function apply(values) {
    if (values) current = {...current, ...values};
    const root = document.documentElement;
    root.style.setProperty('--hub-opacity', (draftOpacity ?? current.opacity) / 100);
    root.toggleAttribute('data-hub-no-blur', !current.blur);
    root.toggleAttribute('data-hub-less-motion', current.reduce_motion);
  }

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
          <p>使用具备个人文库读写权限的 API Key，保存后即可从论文详情直接导入。
            <a href="https://www.zotero.org/settings/keys" target="_blank" rel="noopener noreferrer">打开 Zotero 密钥设置</a></p>
          <label>API Key<input type="password" id="hub-zotero-key" autocomplete="off" autocapitalize="none" spellcheck="false"></label>
          <label>收藏夹键（可选）<input type="text" id="hub-zotero-collection" maxlength="8" autocomplete="off" autocapitalize="characters" spellcheck="false"></label>
          <div class="settings-actions"><button class="chip" id="hub-zotero-save" type="submit" disabled>连接 Zotero</button>
            <button class="chip" id="hub-zotero-disconnect" type="button" hidden>断开连接</button></div>
          <p class="settings-feedback" role="status" id="hub-zotero-status"></p>
        </form>
      </div>`;
    const get = (id) => root.querySelector('#' + id);
    const opacity = get('hub-opacity'), count = get('hub-paper-count');
    const settingsForm = get('hub-preferences'), zoteroForm = get('hub-zotero');
    const settingsButton = settingsForm.querySelector('[type=submit]');
    const feedback = get('hub-settings-status'), zoteroFeedback = get('hub-zotero-status');
    const zoteroButton = get('hub-zotero-save'), disconnect = get('hub-zotero-disconnect');
    const key = get('hub-zotero-key'), collection = get('hub-zotero-collection');
    let editing = false;

    function fill(values) {
      opacity.value = values.opacity;
      count.value = values.paper_count;
      get('hub-opacity-value').value = opacity.value + '%';
      get('hub-blur').checked = values.blur;
      get('hub-motion').checked = values.reduce_motion;
      get('hub-quota-display').value = values.quota_display;
    }
    function showConnection(result) {
      configured = result.configured;
      get('hub-zotero-state').textContent = configured ?
        '已连接个人文库' + (result.collection ? ' · 收藏夹 ' + result.collection : '') : '尚未连接';
      collection.value = result.collection;
      key.placeholder = configured ? '留空保留当前密钥' : '';
      zoteroButton.textContent = configured ? '更新连接' : '连接 Zotero';
      disconnect.hidden = !configured;
    }
    settingsForm.addEventListener('input', () => { editing = true; });
    opacity.addEventListener('input', () => {
      draftOpacity = opacity.valueAsNumber;
      get('hub-opacity-value').value = opacity.value + '%';
      apply();
    });
    get('hub-defaults').addEventListener('click', () => {
      editing = true;
      fill({opacity:70, blur:true, reduce_motion:false, quota_display:'used', paper_count:5});
      draftOpacity = opacity.valueAsNumber;
      apply();
      feedback.textContent = '已恢复默认值，保存后生效。';
    });
    settingsForm.addEventListener('submit', async (event) => {
      event.preventDefault();
      settingsButton.disabled = true;
      const values = {
        opacity:opacity.valueAsNumber, paper_count:count.valueAsNumber, blur:get('hub-blur').checked,
        reduce_motion:get('hub-motion').checked, quota_display:get('hub-quota-display').value
      };
      try {
        const result = await request('/api/settings', values);
        draftOpacity = null;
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
          {disconnect:true} : {key:key.value, collection:collection.value});
        key.value = '';
        showConnection(result.zotero);
        zoteroFeedback.textContent = disconnecting ? '已断开。' : '已保存，可以从论文详情直接导入。';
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
      settingsButton.disabled = zoteroButton.disabled = false;
    }).catch((err) => { feedback.textContent = err.message; });
  }

  async function savePaper(button) {
    const feedback = button.parentElement.nextElementSibling;
    button.disabled = true;
    feedback.textContent = '正在存入 Zotero…';
    try {
      const result = await request('/api/papers/zotero', {paper_id:button.dataset.id});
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
    clearPreview:() => { draftOpacity = null; apply(); }
  };
})();
