(() => {
  let records = new Map();
  let editor;
  const escape = (value) => String(value ?? '').replace(/[&<>"']/g, (c) =>
    ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const bulb = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><path d="M8 15c-1.4-1.2-2.3-2.8-2.3-5a6.3 6.3 0 0 1 12.6 0c0 2.2-.9 3.8-2.3 5-.9.8-1.3 1.5-1.4 2.5H9.4c-.1-1-.5-1.7-1.4-2.5Z"/><path d="M10 20h4"/></svg>';
  function observe(items) {
    records = new Map(items.map((item) => [String(item.id), item]));
  }
  function paperButton(id, items) {
    observe(items);
    return records.has(String(id))
      ? '<button class="idea-paper-button" data-idea-id="' + escape(id) + '">编辑已收录想法</button>'
      : '';
  }
  const plainExcerpt = (value) =>
    String(value ?? '')
      .replace(/\*\*(.+?)\*\*/g, '$1')
      .replace(/__(.+?)__/g, '$1')
      .replace(/`([^`]+)`/g, '$1')
      .replace(/^#+\s+/gm, '')
      .trim();
  function panel(items, full) {
    observe(items);
    const rows = (full ? items : items.slice(0, 2)).map((item) =>
      '<button type="button" class="idea-row" data-idea-id="' + escape(item.id) + '"><span class="idea-row-meta">' +
      escape(item.venue || '论文精读') + ' · ' + (item.version > 1 ? '已编辑' : '源自第 13 节') +
      '</span><strong>' + escape(item.title) + '</strong><span class="idea-row-excerpt">' + escape(plainExcerpt(item.body)) + '</span></button>'
    ).join('');
    return '<section class="panel idea-panel" data-type="ideas"><div class="panel-inner"><div class="panel-heading">' +
      '<div class="panel-title"><span class="title-icon">' + bulb + '</span><h2>Idea Bank</h2></div><span class="meta">' +
      items.length + ' 条想法</span></div>' + (rows || '<p class="idea-empty">精读完成后，第 13 节的研究想法会自动收录到这里。</p>') +
      (!full && items.length ? '<div class="panel-footer"><span class="source-note">来自论文精读</span><a class="button-link" href="#ideas">查看全部想法</a></div>' : '') + '</div></section>';
  }
  function safeLink(raw) {
    try {
      const url = new URL(raw);
      return ['https:', 'http:'].includes(url.protocol) ? url.href : '';
    } catch {
      return '';
    }
  }
  function edit(item) {
    if (editor?.open) return;
    let version = item.version;
    const modal = document.createElement('dialog');
    editor = modal;
    modal.className = 'idea-editor';
    modal.setAttribute('aria-labelledby', 'idea-heading');
    const source = safeLink(item.source_url);
    modal.innerHTML = '<div class="dialog-header"><div><p class="dialog-context">Idea Bank · ' + escape(item.venue) +
      '</p><h2 id="idea-heading">编辑研究想法</h2></div><button type="button" class="icon-button" aria-label="关闭想法编辑器" data-idea-close>×</button></div>' +
      '<form class="dialog-content idea-form"><label>想法标题<input required maxlength="1000" name="title" /></label>' +
      '<label>研究想法<textarea required maxlength="100000" rows="9" name="body"></textarea></label>' +
      '<details class="idea-source"><summary>论文与第 13 节原文</summary><p>' +
      (source ? '<a href="' + escape(source) + '" target="_blank" rel="noopener noreferrer">' + escape(item.paper_title) + ' ↗</a>' : escape(item.paper_title)) +
      '</p><p class="idea-original"></p></details><div class="idea-conflict" hidden></div>' +
      '<p class="idea-status" role="status"></p><div class="idea-controls"><button type="button" data-idea-close>关闭</button><button type="submit">保存修改</button></div></form>';
    const form = modal.querySelector('form');
    const title = form.elements.title;
    const body = form.elements.body;
    const status = form.querySelector('.idea-status');
    const conflict = form.querySelector('.idea-conflict');
    const save = form.querySelector('[type=submit]');
    title.value = item.title;
    body.value = item.body;
    modal.querySelector('.idea-original').textContent = item.source_body;
    function close() {
      if (save.disabled && status.textContent === '正在保存…') return;
      if ((title.value !== item.title || body.value !== item.body) && !window.confirm('放弃尚未保存的修改？')) return;
      modal.close();
    }
    modal.querySelectorAll('[data-idea-close]').forEach((b) => b.addEventListener('click', close));
    modal.addEventListener('cancel', (event) => { event.preventDefault(); close(); });
    modal.addEventListener('close', () => { modal.remove(); editor = null; }, { once: true });
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      if (save.disabled) return;
      save.disabled = true;
      title.readOnly = body.readOnly = true;
      status.textContent = '正在保存…';
      try {
        const response = await fetch('/api/ideas/save', {
          method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Research-Hub': 'ideas' },
          body: JSON.stringify({ id: item.id, version, title: title.value, body: body.value }), signal: AbortSignal.timeout(15000)
        });
        const result = await response.json();
        if (response.status === 409 && result.item) {
          const latest = result.item;
          conflict.hidden = false;
          conflict.innerHTML = '<strong>另一台设备保存的版本</strong><p></p><pre></pre><button type="button">已对照，继续编辑我的草稿</button>';
          conflict.querySelector('p').textContent = latest.title;
          conflict.querySelector('pre').textContent = latest.body;
          conflict.querySelector('button').addEventListener('click', () => {
            version = latest.version;
            conflict.hidden = true;
            save.disabled = false;
            status.textContent = '可合并内容后保存当前草稿。';
          }, { once: true });
          status.textContent = result.error;
          return;
        }
        if (!response.ok || !result.item) throw new Error(result.error || '服务返回 ' + response.status);
        item = result.item;
        version = item.version;
        title.value = item.title;
        body.value = item.body;
        records.set(String(item.id), item);
        status.textContent = '已保存到工作台。';
        window.dispatchEvent(new Event('ideas-updated'));
      } catch (error) {
        status.textContent = '保存未确认，草稿已保留。' + (error.message || '请重试。');
      } finally {
        title.readOnly = body.readOnly = false;
        save.disabled = !conflict.hidden;
      }
    });
    document.body.appendChild(modal);
    modal.showModal();
    modal.querySelector('[data-idea-close]').focus();
  }
  document.addEventListener('click', (event) => {
    const button = event.target.closest('[data-idea-id]');
    if (button && records.has(button.dataset.ideaId)) edit(records.get(button.dataset.ideaId));
  });
  window.IdeaBank = { panel, paperButton };
})();
