/* Research Hub — Non-Occluding Split-Screen AI Research Assistant (对话 | 协作 | 模型 | 额度) */
import { api, streamSSE, formatRelativeTime } from './api.js';
import { attachSplitResize, showToast } from './motion.js';
import { renderMarkdownSafe, renderMathIn } from './reader.js';
import { createGlassPicker, makeIconBadge } from './views.js';

const PANELS = ['chat', 'collab', 'models', 'quota'];
const QUICK_PROMPTS = [
  '提炼核心第一性原理并给一个 3 步直觉示例',
  '指出本文最脆弱的 2 个假设及可证伪反例',
  '设计一周最小可复现实验计划（数据/指标/算力）',
];

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

export function initAssistant({ onRefreshAgents }) {
  const store = window.RHStore;
  const pane = document.getElementById('assistant-pane');
  const handle = document.getElementById('assistant-drag-handle');
  const segWrap = document.getElementById('assistant-segments');
  const segThumb = document.getElementById('assistant-seg-thumb');
  const contextSlot = document.getElementById('assistant-context-slot');
  const bodyEl = document.getElementById('assistant-body');
  const composerEl = document.getElementById('assistant-composer');
  const btnToggle = document.getElementById('btn-assistant-toggle');
  const btnClose = document.getElementById('btn-assistant-close');
  const btnNew = document.getElementById('btn-assistant-new');
  const mobileTabBtn = document.getElementById('mobile-tab-assistant');

  let currentSession = null;
  let currentMessages = [];
  let selectedChannelId = '';
  let activeStreamStop = null;
  let collabRuns = [];
  let activeCollabRun = null;
  let collabPresets = [];

  // 1:1 Pointer Drag Resize + Double-Click 420px Reset
  attachSplitResize({
    handle,
    pane,
    defaultWidth: 420,
    minWidth: 320,
    onCommit(width) {
      store.set('assistantWidth', width);
    },
  });

  function setOpen(flag) {
    store.set('assistantOpen', flag);
    pane.classList.toggle('collapsed', !flag);
    if (mobileTabBtn) mobileTabBtn.classList.toggle('active', flag);
    if (flag) renderPanel();
  }

  function setPanel(panel) {
    const idx = Math.max(0, PANELS.indexOf(panel));
    const target = PANELS[idx];
    store.set('assistantPanel', target);
    if (segThumb) {
      segThumb.style.transform = `translateX(${idx * 100}%)`;
    }
    segWrap.querySelectorAll('.seg-btn').forEach((btn, i) => {
      const active = i === idx;
      btn.classList.toggle('active', active);
      btn.setAttribute('aria-selected', String(active));
    });
    renderPanel();
  }

  function renderContextPill() {
    contextSlot.textContent = '';
    const ctx = store.get('activePaperContext');
    if (!ctx) return;
    const pill = el('div', 'context-pill');
    const tag = el('span', 'badge badge-strong', ctx.venue_badge || '论文上下文');
    const title = el('span', 'context-pill-title', ctx.title || ctx.paper_id);
    const rm = el('button', 'btn btn-icon btn-sm btn-ghost', '✕');
    rm.type = 'button';
    rm.title = '移除论文上下文';
    rm.addEventListener('click', async () => {
      store.set('activePaperContext', null);
      if (currentSession) {
        await api.patch(`/api/assistant/sessions/${currentSession.id}`, { paper_id: null }).catch(() => {});
      }
      renderContextPill();
    });
    pill.append(tag, title, rm);
    contextSlot.appendChild(pill);
  }

  async function ensureChannels() {
    try {
      const res = await api.get('/api/channels');
      const items = (res && res.items) || [];
      store.set('channels', items);
      if (!selectedChannelId && items.length) {
        const def = items.find((c) => c.is_default && c.enabled) || items.find((c) => c.enabled) || items[0];
        selectedChannelId = def ? def.id : '';
      }
      return items;
    } catch (_) {
      return store.get('channels') || [];
    }
  }

  async function openWithPaper(paper) {
    setOpen(true);
    setPanel('chat');
    try {
      const ctx = await api.get(`/api/papers/${encodeURIComponent(paper.id)}/context`);
      store.set('activePaperContext', ctx);
    } catch (_) {
      store.set('activePaperContext', {
        paper_id: paper.id,
        title: paper.title,
        url: paper.arxiv_url,
        venue_badge: `${paper.venue || ''} ${paper.venue_year || ''}`.trim(),
      });
    }
    renderContextPill();
    try {
      const created = await api.post('/api/assistant/sessions', {
        title: paper.title.slice(0, 60),
        paper_id: paper.id,
        channel_id: selectedChannelId || undefined,
      });
      currentSession = created.session;
      currentMessages = created.messages || [];
      store.set('activeSessionId', currentSession.id);
      renderChatPanel();
    } catch (err) {
      showToast(`创建论文会话失败：${err.message}`, 'warn');
    }
  }

  async function createNewSession() {
    const ctx = store.get('activePaperContext');
    try {
      const res = await api.post('/api/assistant/sessions', {
        title: ctx ? ctx.title.slice(0, 60) : '新科研对话',
        paper_id: ctx ? ctx.paper_id : undefined,
        channel_id: selectedChannelId || undefined,
      });
      currentSession = res.session;
      currentMessages = res.messages || [];
      store.set('activeSessionId', currentSession.id);
      renderChatPanel();
    } catch (err) {
      showToast(`新建会话失败：${err.message}`, 'warn');
    }
  }

  async function renderChatPanel() {
    renderContextPill();
    const channels = await ensureChannels();
    if (!currentSession) {
      try {
        const list = await api.get('/api/assistant/sessions?limit=5');
        if (list.items && list.items.length) {
          const detail = await api.get(`/api/assistant/sessions/${list.items[0].id}`);
          currentSession = detail.session;
          currentMessages = detail.messages || [];
        }
      } catch (_) {}
    }

    bodyEl.textContent = '';
    if (!currentMessages.length) {
      const empty = el('div', 'card glass-card glass-tint-ice');
      const title = el('div', 'card-title');
      title.append(makeIconBadge('spark', 'sky', true), document.createTextNode('快捷提问'));
      empty.append(title);
      const qWrap = el('div', 'list-stack');
      const promptIcons = [
        ['bulb', 'amber'],
        ['shield', 'rose'],
        ['pulse', 'emerald'],
      ];
      QUICK_PROMPTS.forEach((p, idx) => {
        const b = el('button', 'list-item clickable');
        b.type = 'button';
        b.style.flexDirection = 'row';
        b.style.alignItems = 'center';
        b.style.gap = '9px';
        b.style.textAlign = 'left';
        b.style.fontSize = '12.5px';
        const [ico, tone] = promptIcons[idx] || ['spark', 'sky'];
        b.append(makeIconBadge(ico, tone, true), el('span', '', p));
        b.addEventListener('click', () => sendChatMessage(p));
        qWrap.appendChild(b);
      });
      empty.appendChild(qWrap);
      bodyEl.appendChild(empty);
    } else {
      currentMessages.forEach((m) => {
        const bubble = el('div', `chat-bubble ${m.role === 'user' ? 'user' : 'assistant'}`);
        if (m.role !== 'user') {
          const meta = el('div', 'chat-meta');
          meta.append(
            el('span', '', `${m.agent_id || m.channel_id || 'Assistant'}${m.model ? ' · ' + m.model : ''}`),
            el('span', 'mono', m.status || ''),
          );
          bubble.appendChild(meta);
          const md = renderMarkdownSafe(m.content || (m.status === 'streaming' ? '思考中…' : ''));
          bubble.appendChild(md);
          renderMathIn(md);
          if (m.error) {
            bubble.appendChild(el('div', 'badge badge-crit', m.error));
          }
        } else {
          bubble.textContent = m.content;
        }
        bodyEl.appendChild(bubble);
      });
      bodyEl.scrollTop = bodyEl.scrollHeight;
    }

    // Composer (macOS / iOS Liquid Glass Popover Picker opening upward)
    composerEl.textContent = '';
    const bar = el('div', 'assistant-top-row');
    const pickerOpts = !channels.length
      ? [{ value: '', label: '未配置模型通道（前往「模型」添加）' }]
      : channels.map((ch) => ({
          value: ch.id,
          label: ch.label,
          desc: ch.kind,
        }));
    const chPicker = createGlassPicker({
      options: pickerOpts,
      value: selectedChannelId || (pickerOpts[0] && pickerOpts[0].value) || '',
      full: true,
      openUp: true,
      onChange(val) {
        selectedChannelId = val;
      },
    });
    bar.appendChild(chPicker.el);

    const ta = document.createElement('textarea');
    ta.className = 'textarea';
    ta.style.minHeight = '64px';
    ta.placeholder = '输入问题…';
    const sendBtn = el('button', 'btn btn-primary btn-sm', '发送');
    sendBtn.type = 'button';

    const submit = () => {
      const txt = ta.value.trim();
      if (!txt) return;
      ta.value = '';
      sendChatMessage(txt);
    };
    sendBtn.addEventListener('click', submit);
    ta.addEventListener('keydown', (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') {
        e.preventDefault();
        submit();
      }
    });

    const row = el('div', 'assistant-top-row');
    row.append(el('span', 'card-meta mono', '⌘↵'), sendBtn);
    composerEl.append(bar, ta, row);
  }

  async function sendChatMessage(content) {
    if (activeStreamStop) {
      activeStreamStop();
      activeStreamStop = null;
    }
    if (!currentSession) {
      await createNewSession();
      if (!currentSession) return;
    }
    try {
      const res = await api.post(`/api/assistant/sessions/${currentSession.id}/messages`, {
        content,
        channel_id: selectedChannelId || undefined,
        include_paper_context: Boolean(store.get('activePaperContext')),
      });
      currentMessages.push(res.user_message, res.assistant_message);
      renderChatPanel();

      const targetMsg = res.assistant_message;
      activeStreamStop = streamSSE(res.stream_url, {
        pollUrl: res.poll_url,
        onEvent(type, payload) {
          if (type === 'delta' && payload && payload.text) {
            targetMsg.content = (targetMsg.content || '') + payload.text;
            targetMsg.status = 'streaming';
            renderChatPanel();
          } else if (type === 'reset') {
            if (payload && payload.message) Object.assign(targetMsg, payload.message);
            if (!targetMsg.status || ['done', 'error', 'cancelled'].includes(targetMsg.status)) {
              activeStreamStop = null;
            }
            renderChatPanel();
          } else if (type === 'done') {
            if (payload && payload.message) Object.assign(targetMsg, payload.message);
            else targetMsg.status = 'done';
            activeStreamStop = null;
            renderChatPanel();
          } else if (type === 'error') {
            const detail = payload && payload.message;
            targetMsg.status = 'error';
            targetMsg.error = (typeof detail === 'string' ? detail : detail && detail.error) || '生成中断';
            activeStreamStop = null;
            renderChatPanel();
          }
        },
        onError(err) {
          targetMsg.status = 'error';
          targetMsg.error = err.message;
          renderChatPanel();
        },
      });
    } catch (err) {
      if (err.code === 'agent_quota_exhausted') {
        showToast(`Agent 额度已耗尽（${err.details.agent_id || ''}），已按规则暂停`, 'crit', 4200);
      } else {
        showToast(`发送失败：${err.message}`, 'warn', 3400);
      }
    }
  }

  // Panel 2: Orca-inspired Multi-Agent Collaboration Board
  async function renderCollabPanel() {
    renderContextPill();
    composerEl.textContent = '';
    const channels = await ensureChannels();
    try {
      const [runsRes, presetsRes] = await Promise.all([
        api.get('/api/collab/runs?limit=10'),
        api.get('/api/collab/presets'),
      ]);
      collabRuns = runsRes.items || [];
      collabPresets = presetsRes.items || [];
    } catch (_) {}

    bodyEl.textContent = '';

    // Create new multi-agent collaboration card
    const formCard = el('div', 'card glass-card');
    formCard.append(el('div', 'card-title', '多 Agent 协作'));

    const presetRow = el('div', 'chip-row');
    collabPresets.forEach((p) => {
      const c = el('button', 'chip', p.label);
      c.type = 'button';
      c.addEventListener('click', () => {
        goalInput.value = p.goal || `使用「${p.label}」模式分析当前研究课题`;
        modeSel.value = p.mode || 'staged';
      });
      presetRow.appendChild(c);
    });
    if (collabPresets.length) formCard.appendChild(presetRow);

    const goalInput = document.createElement('textarea');
    goalInput.className = 'textarea';
    goalInput.style.minHeight = '66px';
    goalInput.placeholder = '输入协作目标…';

    const modeSel = document.createElement('select');
    modeSel.className = 'select';
    modeSel.innerHTML = '';
    [
      ['staged', '分阶段接力'],
      ['parallel', '并行分析 + 综合'],
    ].forEach(([val, lbl]) => {
      const o = document.createElement('option');
      o.value = val;
      o.textContent = lbl;
      modeSel.appendChild(o);
    });

    const runBtn = el('button', 'btn btn-primary btn-sm', '启动协作');
    runBtn.type = 'button';
    runBtn.addEventListener('click', async () => {
      const goal = goalInput.value.trim();
      if (!goal) {
        showToast('请输入协作目标', 'warn');
        return;
      }
      const enabled = channels.filter((c) => c.enabled);
      if (!enabled.length) {
        showToast('请先在「模型」面板启用至少一个通道', 'warn');
        return;
      }
      const roles = ['planner', 'critic', 'verifier', 'researcher'];
      const participants = enabled.slice(0, 4).map((ch, idx) => ({
        agent_id: ch.agent_id,
        channel_id: ch.id,
        role: roles[idx % roles.length],
        stage: modeSel.value === 'parallel' ? 0 : idx > 1 ? 1 : idx,
      }));
      const ctx = store.get('activePaperContext');
      try {
        const res = await api.post('/api/collab/runs', {
          goal,
          mode: modeSel.value,
          paper_id: ctx ? ctx.paper_id : undefined,
          participants,
          synthesizer_channel_id: enabled[0].id,
        });
        activeCollabRun = res.run;
        showToast('多 Agent 协作已启动', 'ok');
        streamCollabRun(res.run.id, res.stream_url);
        renderCollabPanel();
      } catch (err) {
        showToast(`启动失败：${err.message}`, 'crit', 3800);
      }
    });

    const formRow = el('div', 'assistant-top-row');
    formRow.append(modeSel, runBtn);
    formCard.append(goalInput, formRow);
    bodyEl.appendChild(formCard);

    // Active run detail
    if (activeCollabRun) {
      const runCard = el('div', 'card glass-card');
      const head = el('div', 'card-head');
      head.append(
        el('div', 'card-title', activeCollabRun.goal.slice(0, 48)),
        el(
          'span',
          `badge ${activeCollabRun.status === 'paused' ? 'badge-crit' : activeCollabRun.status === 'succeeded' ? 'badge-ok' : ''}`,
          activeCollabRun.status,
        ),
      );
      runCard.appendChild(head);

      if (activeCollabRun.status === 'paused') {
        const banner = el('div', 'banner banner-crit');
        banner.append(el('span', '', `已因额度耗尽暂停：${activeCollabRun.pause_reason || ''}`));
        const resumeBtn = el('button', 'btn btn-sm', '恢复协作');
        resumeBtn.type = 'button';
        resumeBtn.addEventListener('click', async () => {
          try {
            activeCollabRun = await api.post(`/api/collab/runs/${activeCollabRun.id}/resume`, {});
            renderCollabPanel();
          } catch (e) {
            showToast(e.message, 'crit');
          }
        });
        banner.appendChild(resumeBtn);
        runCard.appendChild(banner);
      }

      const turns = activeCollabRun.turns || [];
      turns.forEach((t) => {
        const tItem = el('div', 'list-item');
        const tHead = el('div', 'card-head');
        tHead.append(
          el('span', 'badge badge-strong', `Stage ${t.stage} · ${t.role} · ${t.agent_id}`),
          el('span', 'badge mono', t.status),
        );
        tItem.appendChild(tHead);
        if (t.output) {
          const md = renderMarkdownSafe(t.output);
          tItem.appendChild(md);
          renderMathIn(md);
        }
        if (t.error) tItem.appendChild(el('div', 'badge badge-crit', t.error));
        runCard.appendChild(tItem);
      });

      if (activeCollabRun.synthesis) {
        const syn = el('div', 'list-item selected');
        syn.appendChild(el('div', 'card-title', '综合结论 (Synthesis)'));
        const md = renderMarkdownSafe(activeCollabRun.synthesis);
        syn.appendChild(md);
        renderMathIn(md);
        runCard.appendChild(syn);
      }
      bodyEl.appendChild(runCard);
    }

    // Recent runs history
    if (collabRuns.length) {
      bodyEl.appendChild(el('div', 'nav-section-label', '最近协作记录'));
      const list = el('div', 'list-stack');
      collabRuns.forEach((r) => {
        const item = el('div', 'list-item clickable');
        const top = el('div', 'card-head');
        top.append(
          el('span', '', r.goal.slice(0, 56)),
          el('span', 'badge mono', r.status),
        );
        item.append(top, el('div', 'card-meta', `${r.mode} · ${formatRelativeTime(r.created_at)}`));
        item.addEventListener('click', async () => {
          try {
            activeCollabRun = await api.get(`/api/collab/runs/${r.id}`);
            renderCollabPanel();
          } catch (e) {
            showToast(e.message, 'warn');
          }
        });
        list.appendChild(item);
      });
      bodyEl.appendChild(list);
    }
  }

  function streamCollabRun(runId, streamUrl) {
    streamSSE(streamUrl, {
      pollUrl: `/api/collab/runs/${runId}`,
      async onEvent(type) {
        if (type === 'turn' || type === 'done' || type === 'status' || type === 'error' || type === 'reset') {
          try {
            activeCollabRun = await api.get(`/api/collab/runs/${runId}`);
            if (store.get('assistantPanel') === 'collab') renderCollabPanel();
          } catch (_) {}
        }
      },
    });
  }

  // Panel 3: Channels & Relay / Official API / CLI Accounts
  async function renderModelsPanel() {
    renderContextPill();
    composerEl.textContent = '';
    const channels = await ensureChannels();
    bodyEl.textContent = '';

    const list = el('div', 'list-stack');
    channels.forEach((ch) => {
      const item = el('div', 'list-item');
      const head = el('div', 'card-head');
      head.append(
        el('div', 'card-title', ch.label),
        el('span', `badge ${ch.is_default ? 'badge-strong' : ''}`, `${ch.kind} · ${ch.protocol}`),
      );
      const sub = el(
        'div',
        'card-meta mono',
        `agent=${ch.agent_id} · model=${ch.model || 'default'}${ch.has_api_key ? ' · key=' + ch.api_key_masked : ''}`,
      );
      const actions = el('div', 'header-actions');

      const btnTest = el('button', 'btn btn-sm', '测试连通');
      btnTest.type = 'button';
      btnTest.addEventListener('click', async () => {
        btnTest.disabled = true;
        try {
          const r = await api.post(`/api/channels/${encodeURIComponent(ch.id)}/test`, {});
          showToast(r.ok ? `连通正常 (${r.latency_ms}ms)` : `测试失败：${r.error}`, r.ok ? 'ok' : 'crit');
        } catch (e) {
          showToast(`测试失败：${e.message}`, 'crit');
        } finally {
          btnTest.disabled = false;
        }
      });

      const btnDef = el('button', 'btn btn-sm', ch.is_default ? '默认通道' : '设为默认');
      btnDef.type = 'button';
      btnDef.disabled = Boolean(ch.is_default);
      btnDef.addEventListener('click', async () => {
        await api.patch(`/api/channels/${encodeURIComponent(ch.id)}`, { is_default: true });
        showToast(`已将 ${ch.label} 设为默认`, 'ok');
        renderModelsPanel();
      });

      actions.append(btnTest, btnDef);
      if (!ch.env_locked) {
        const btnDel = el('button', 'btn btn-sm btn-ghost', '删除');
        btnDel.type = 'button';
        btnDel.addEventListener('click', async () => {
          await api.del(`/api/channels/${encodeURIComponent(ch.id)}`);
          showToast('已删除通道', 'ok');
          renderModelsPanel();
        });
        actions.appendChild(btnDel);
      }

      item.append(head, sub, actions);
      list.appendChild(item);
    });
    bodyEl.appendChild(list);

    // Add Official API / Third-Party Relay form
    const addCard = el('div', 'card glass-card');
    addCard.appendChild(el('div', 'card-title', '添加通道'));
    const fLabel = Object.assign(document.createElement('input'), { className: 'input', placeholder: '通道名称' });
    const fAgent = document.createElement('select');
    fAgent.className = 'select';
    [
      ['claude_code', 'Claude Code'],
      ['codex', 'Codex'],
      ['gemini', 'Gemini'],
      ['antigravity', 'Antigravity'],
      ['deepseek_harness', 'DeepSeek Harness'],
      ['copilot', 'GitHub Copilot'],
      ['cursor', 'Cursor'],
      ['openrouter', 'OpenRouter'],
      ['kimi', 'Kimi / Moonshot'],
      ['custom', 'Custom Relay'],
    ].forEach(([v, l]) => fAgent.appendChild(Object.assign(document.createElement('option'), { value: v, textContent: l })));

    const fKind = document.createElement('select');
    fKind.className = 'select';
    [
      ['relay', '第三方中转站 (Relay)'],
      ['official_api', '官方 API (Official API)'],
    ].forEach(([v, l]) => fKind.appendChild(Object.assign(document.createElement('option'), { value: v, textContent: l })));

    const fProto = document.createElement('select');
    fProto.className = 'select';
    ['openai', 'anthropic', 'deepseek', 'gemini'].forEach((p) =>
      fProto.appendChild(Object.assign(document.createElement('option'), { value: p, textContent: p })),
    );

    const fBase = Object.assign(document.createElement('input'), { className: 'input', placeholder: 'Base URL (https://.../v1)' });
    const fModel = Object.assign(document.createElement('input'), { className: 'input', placeholder: '模型 ID' });
    const fKey = Object.assign(document.createElement('input'), { className: 'input', type: 'password', placeholder: 'API Key' });
    const fBal = document.createElement('select');
    fBal.className = 'select';
    [
      ['none', '余额检测：无'],
      ['newapi_user', '中转余额：NewAPI / OneAPI'],
      ['openai_billing', '中转余额：OpenAI Billing'],
      ['deepseek', '官方余额：DeepSeek'],
    ].forEach(([v, l]) => fBal.appendChild(Object.assign(document.createElement('option'), { value: v, textContent: l })));

    const saveBtn = el('button', 'btn btn-primary btn-sm', '保存通道');
    saveBtn.type = 'button';
    saveBtn.addEventListener('click', async () => {
      if (!fLabel.value.trim()) return showToast('请填写通道名称', 'warn');
      try {
        await api.post('/api/channels', {
          label: fLabel.value.trim(),
          agent_id: fAgent.value,
          kind: fKind.value,
          protocol: fProto.value,
          base_url: fBase.value.trim() || undefined,
          model: fModel.value.trim() || undefined,
          api_key: fKey.value.trim() || undefined,
          balance_style: fBal.value,
          enabled: true,
        });
        showToast('通道已添加', 'ok');
        renderModelsPanel();
      } catch (e) {
        showToast(`添加失败：${e.message}`, 'crit');
      }
    });

    addCard.append(fLabel, fAgent, fKind, fProto, fBase, fModel, fKey, fBal, saveBtn);
    bodyEl.appendChild(addCard);
  }

  // Panel 4: Real-Time Agent Quota Panel
  async function renderQuotaPanel() {
    renderContextPill();
    composerEl.textContent = '';
    bodyEl.textContent = '';

    let data = store.get('agents');
    if (!data) {
      try {
        data = await api.get('/api/agents');
        store.set('agents', data);
      } catch (_) {}
    }

    const headRow = el('div', 'card-head');
    const mode = store.get('quotaDisplayMode') || (data && data.display_mode) || 'used';
    const modeBtn = el('button', 'btn btn-sm', mode === 'remaining' ? '口径：剩余 %' : '口径：已用 %');
    modeBtn.type = 'button';
    modeBtn.addEventListener('click', async () => {
      const next = mode === 'used' ? 'remaining' : 'used';
      store.set('quotaDisplayMode', next);
      await api.put('/api/settings', { quota: { display_mode: next } }).catch(() => {});
      await onRefreshAgents(false);
      renderQuotaPanel();
    });
    const refBtn = el('button', 'btn btn-sm btn-primary', '刷新全部额度');
    refBtn.type = 'button';
    refBtn.addEventListener('click', async () => {
      refBtn.disabled = true;
      await onRefreshAgents(true);
      renderQuotaPanel();
    });
    headRow.append(modeBtn, refBtn);
    bodyEl.appendChild(headRow);

    if (data && data.paused) {
      bodyEl.appendChild(el('div', 'banner banner-crit', `全局自动暂停已触发：${data.pause_reason || '有 Agent 额度用尽'}`));
    }

    const suffix = mode === 'remaining' ? '剩余' : '已用';
    const items = (data && data.items) || [];
    items.forEach((ag) => {
      const card = el('div', 'list-item');
      const top = el('div', 'card-head');
      const stCls =
        ag.status === 'ok'
          ? 'badge-ok'
          : ag.status === 'warning'
          ? 'badge-warn'
          : ag.status === 'critical' || ag.status === 'exhausted'
          ? 'badge-crit'
          : '';
      top.append(
        el('div', 'card-title', `${ag.name}${ag.plan_type ? ' · ' + ag.plan_type : ''}`),
        el('span', `badge ${stCls}`, `${ag.status} · ${ag.auth_route || 'none'}`),
      );
      card.appendChild(top);

      if (ag.account_label) {
        card.appendChild(el('div', 'card-meta', ag.account_label));
      }

      if (Array.isArray(ag.windows) && ag.windows.length) {
        ag.windows.forEach((w) => {
          const used = Math.max(0, Math.min(100, Math.round(w.used_pct || 0)));
          const val = mode === 'remaining' ? Math.max(0, 100 - used) : used;
          const lvl = used >= 90 ? 'crit' : used >= 70 ? 'warn' : 'ok';
          const row = el('div', 'meter-row');
          const mh = el('div', 'meter-head');
          mh.append(
            el('span', 'card-meta', `${w.label || w.kind}${w.reset_label ? ' · 重置 ' + w.reset_label : ''}`),
            el('span', 'mono', `${val}% ${suffix}`),
          );
          const track = el('div', 'meter-track');
          const fill = el('div', `meter-fill ${lvl}`);
          fill.style.width = `${val}%`;
          track.appendChild(fill);
          if (typeof w.pace_pct === 'number') {
            const pace = mode === 'remaining' ? Math.max(0, Math.min(100, 100 - w.pace_pct)) : Math.max(0, Math.min(100, w.pace_pct));
            const tick = el('div', 'meter-pace-tick');
            tick.style.left = `${pace}%`;
            track.appendChild(tick);
          }
          row.append(mh, track);
          card.appendChild(row);
        });
      }
      if (Array.isArray(ag.model_quotas) && ag.model_quotas.length) {
        const chips = el('div', 'model-quota-chips');
        ag.model_quotas.slice(0, 6).forEach((mq) => {
          const chip = el('span', 'model-quota-chip');
          const v = mode === 'remaining'
            ? Math.round(typeof mq.remaining_pct === 'number' ? mq.remaining_pct : Math.max(0, 100 - (mq.used_pct || 0)))
            : Math.round(mq.used_pct || 0);
          chip.append(document.createTextNode(`${mq.model_id} `), el('strong', '', `${v}%`));
          chips.appendChild(chip);
        });
        card.appendChild(chips);
      }
      const bal = ag.balance || ag.credits;
      if (bal && bal.amount !== undefined && bal.amount !== null) {
        card.appendChild(el('div', 'mono', `余额: ${bal.currency || 'USD'} ${Number(bal.amount).toFixed(2)}`));
      } else if (!ag.windows || !ag.windows.length) {
        card.appendChild(el('div', 'card-meta', ag.error || (ag.detected ? '本地就绪' : '未安装')));
      }

      if (ag.install && ag.install.cli_path) {
        card.appendChild(el('div', 'card-meta mono', `${ag.install.cli_path}`));
      }
      bodyEl.appendChild(card);
    });
  }

  function renderPanel() {
    const p = store.get('assistantPanel') || 'chat';
    if (p === 'chat') renderChatPanel();
    else if (p === 'collab') renderCollabPanel();
    else if (p === 'models') renderModelsPanel();
    else if (p === 'quota') renderQuotaPanel();
  }

  segWrap.querySelectorAll('.seg-btn').forEach((btn) => {
    btn.addEventListener('click', () => setPanel(btn.dataset.panel));
  });

  if (btnToggle) btnToggle.addEventListener('click', () => setOpen(!store.get('assistantOpen')));
  if (btnClose) btnClose.addEventListener('click', () => setOpen(false));
  if (btnNew) btnNew.addEventListener('click', () => {
    setPanel('chat');
    createNewSession();
  });
  if (mobileTabBtn) mobileTabBtn.addEventListener('click', () => setOpen(!store.get('assistantOpen')));

  return {
    open(panel = 'chat') {
      setOpen(true);
      setPanel(panel);
    },
    close() {
      setOpen(false);
    },
    openWithPaper,
    refreshIfOpen() {
      if (store.get('assistantOpen') && store.get('assistantPanel') === 'quota') {
        renderQuotaPanel();
      }
    },
  };
}
