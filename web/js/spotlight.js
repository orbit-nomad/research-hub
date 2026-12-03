/* Research Hub — Spotlight Global Command Palette (⌘K / Ctrl+K) */
import { api } from './api.js';
import { showToast } from './motion.js';

const LOCAL_ACTIONS = [
  { id: 'toggle_theme', title: '切换外观 (跟随系统 / 浅色 / 深色)', subtitle: 'Liquid Glass 三态外观', route: 'action:toggle_theme' },
  { id: 'detect_quotas', title: '立即检测本地 AI Agent 额度', subtitle: 'Claude Code · Codex · Antigravity · DeepSeek Harness', route: 'action:detect_quotas' },
  { id: 'refresh_radar', title: '刷新每日顶会论文雷达', subtitle: 'Embodied AI Radar + CCF 7th 顶会筛选', route: 'action:refresh_radar' },
  { id: 'open_assistant', title: '打开分屏 AI 科研助手', subtitle: '对话 · 多 Agent 协作 · 模型 · 额度', route: 'action:open_assistant' },
  { id: 'open_widget_setup', title: '打开 iPhone Scriptable 小组件配置', subtitle: '4 尺寸实时预览与脚本一键复制', route: '#/settings/widget' },
  { id: 'sync_zotero', title: '查看 Zotero 双模式归档状态', subtitle: 'Official Web API · WebDAV 收件箱', route: '#/settings' },
];

const GROUP_LABELS = {
  actions: '快捷命令',
  papers: '顶会论文',
  deadlines: 'CCF A 截稿',
  ideas: 'Idea Bank',
  news: '科技快讯',
};

export function initSpotlight({ onAction }) {
  const backdrop = document.getElementById('spotlight-backdrop');
  const input = document.getElementById('spotlight-input');
  const resultsEl = document.getElementById('spotlight-results');
  if (!backdrop || !input || !resultsEl) return { open() {}, close() {} };

  let flatItems = [];
  let activeIndex = 0;
  let debounceTimer = null;
  let openState = false;

  function renderGroups(groups) {
    resultsEl.textContent = '';
    flatItems = [];
    let idx = 0;

    for (const g of groups) {
      if (!g.items || !g.items.length) continue;
      const head = document.createElement('div');
      head.className = 'spotlight-group-title';
      head.textContent = GROUP_LABELS[g.type] || g.type;
      resultsEl.appendChild(head);

      for (const item of g.items) {
        const myIdx = idx++;
        flatItems.push(item);
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'spotlight-item' + (myIdx === activeIndex ? ' active' : '');
        btn.dataset.index = String(myIdx);

        const left = document.createElement('div');
        left.style.minWidth = '0';
        const title = document.createElement('div');
        title.style.fontWeight = '500';
        title.style.overflow = 'hidden';
        title.style.textOverflow = 'ellipsis';
        title.style.whiteSpace = 'nowrap';
        title.textContent = item.title;
        const sub = document.createElement('div');
        sub.style.fontSize = '11.5px';
        sub.style.color = 'var(--ink-secondary)';
        sub.style.overflow = 'hidden';
        sub.style.textOverflow = 'ellipsis';
        sub.style.whiteSpace = 'nowrap';
        sub.textContent = item.subtitle || '';
        left.append(title, sub);

        const hint = document.createElement('span');
        hint.className = 'badge';
        hint.textContent = GROUP_LABELS[g.type] || g.type;

        btn.append(left, hint);
        btn.addEventListener('click', () => executeItem(item));
        resultsEl.appendChild(btn);
      }
    }

    if (!flatItems.length) {
      const empty = document.createElement('div');
      empty.style.padding = '28px 16px';
      empty.style.textAlign = 'center';
      empty.style.color = 'var(--ink-secondary)';
      empty.textContent = '未找到匹配结果';
      resultsEl.appendChild(empty);
    }
  }

  function updateHighlight() {
    const nodes = resultsEl.querySelectorAll('.spotlight-item');
    nodes.forEach((n, i) => {
      n.classList.toggle('active', i === activeIndex);
      if (i === activeIndex) n.scrollIntoView({ block: 'nearest' });
    });
  }

  function executeItem(item) {
    close();
    if (!item || !item.route) return;
    if (item.route.startsWith('action:')) {
      const action = item.route.slice(7);
      onAction && onAction(action);
    } else if (item.route.startsWith('#/')) {
      window.location.hash = item.route;
    } else if (item.route.startsWith('http')) {
      window.open(item.route, '_blank', 'noopener,noreferrer');
    }
  }

  async function query(text) {
    const q = (text || '').trim();
    if (!q) {
      activeIndex = 0;
      renderGroups([{ type: 'actions', items: LOCAL_ACTIONS }]);
      return;
    }
    try {
      const res = await api.get(`/api/search?q=${encodeURIComponent(q)}&limit=6`);
      activeIndex = 0;
      const groups = Array.isArray(res && res.groups) ? res.groups : [];
      renderGroups(groups);
    } catch (err) {
      const lower = q.toLowerCase();
      const matched = LOCAL_ACTIONS.filter(
        (a) => a.title.toLowerCase().includes(lower) || a.subtitle.toLowerCase().includes(lower),
      );
      activeIndex = 0;
      renderGroups([{ type: 'actions', items: matched }]);
      showToast('离线模式：仅显示本地命令', 'warn', 1800);
    }
  }

  function open() {
    openState = true;
    backdrop.classList.add('open');
    input.value = '';
    query('');
    requestAnimationFrame(() => input.focus());
  }

  function close() {
    openState = false;
    backdrop.classList.remove('open');
  }

  input.addEventListener('input', () => {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(() => query(input.value), 80);
  });

  input.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      if (flatItems.length) {
        activeIndex = (activeIndex + 1) % flatItems.length;
        updateHighlight();
      }
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      if (flatItems.length) {
        activeIndex = (activeIndex - 1 + flatItems.length) % flatItems.length;
        updateHighlight();
      }
    } else if (e.key === 'Enter') {
      e.preventDefault();
      if (flatItems[activeIndex]) executeItem(flatItems[activeIndex]);
    } else if (e.key === 'Escape') {
      e.preventDefault();
      close();
    } else if (e.key === 'Tab') {
      e.preventDefault();
      if (flatItems.length) {
        activeIndex = (activeIndex + 3) % flatItems.length;
        updateHighlight();
      }
    }
  });

  backdrop.addEventListener('click', (e) => {
    if (e.target === backdrop) close();
  });

  window.addEventListener('keydown', (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      openState ? close() : open();
    } else if (e.key === 'Escape' && openState) {
      close();
    }
  });

  const btn = document.getElementById('btn-spotlight');
  if (btn) btn.addEventListener('click', open);

  return { open, close };
}
