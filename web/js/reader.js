/* Research Hub — Safe Markdown + Offline KaTeX + 14-Section Paper Deep Reader */
import { api, formatRelativeTime } from './api.js';
import { showToast } from './motion.js';

/**
 * Render Markdown safely to DOM nodes (no innerHTML passthrough of untrusted HTML).
 * Preserves inline $...$ and display $$...$$ math for offline KaTeX rendering.
 */
export function renderMarkdownSafe(markdown) {
  const container = document.createElement('div');
  container.className = 'prose';
  const text = String(markdown || '').replace(/\r\n/g, '\n');
  if (!text.trim()) return container;

  const lines = text.split('\n');
  let i = 0;

  function appendInline(parent, str) {
    // Protect math segments ($...$ or $$...$$) from markdown emphasis parsing
    const tokenRe = /(\$\$[\s\S]+?\$\$|\$[^$\n]+?\$|`[^`]+`|\*\*[^*]+\*\*|\*[^*\n]+\*|\[[^\]]+\]\((https?:\/\/[^\s)]+)\))/g;
    let last = 0;
    let m;
    while ((m = tokenRe.exec(str)) !== null) {
      if (m.index > last) {
        parent.appendChild(document.createTextNode(str.slice(last, m.index)));
      }
      const tok = m[0];
      if (tok.startsWith('$$') || tok.startsWith('$')) {
        parent.appendChild(document.createTextNode(tok));
      } else if (tok.startsWith('`')) {
        const code = document.createElement('code');
        code.textContent = tok.slice(1, -1);
        parent.appendChild(code);
      } else if (tok.startsWith('**')) {
        const strong = document.createElement('strong');
        strong.textContent = tok.slice(2, -2);
        parent.appendChild(strong);
      } else if (tok.startsWith('*')) {
        const em = document.createElement('em');
        em.textContent = tok.slice(1, -1);
        parent.appendChild(em);
      } else if (tok.startsWith('[')) {
        const labelEnd = tok.indexOf('](');
        const label = tok.slice(1, labelEnd);
        const href = tok.slice(labelEnd + 2, -1);
        const a = document.createElement('a');
        a.href = href;
        a.target = '_blank';
        a.rel = 'noopener noreferrer';
        a.textContent = label;
        parent.appendChild(a);
      }
      last = tokenRe.lastIndex;
    }
    if (last < str.length) {
      parent.appendChild(document.createTextNode(str.slice(last)));
    }
  }

  while (i < lines.length) {
    const line = lines[i];

    // Blank line
    if (!line.trim()) {
      i += 1;
      continue;
    }

    // Fenced code block
    if (line.trim().startsWith('```')) {
      const codeLines = [];
      i += 1;
      while (i < lines.length && !lines[i].trim().startsWith('```')) {
        codeLines.push(lines[i]);
        i += 1;
      }
      i += 1;
      const pre = document.createElement('pre');
      const code = document.createElement('code');
      code.textContent = codeLines.join('\n');
      pre.appendChild(code);
      container.appendChild(pre);
      continue;
    }

    // Display math block $$ ... $$
    if (line.trim().startsWith('$$')) {
      const mathLines = [line];
      if (!line.trim().endsWith('$$') || line.trim() === '$$') {
        i += 1;
        while (i < lines.length) {
          mathLines.push(lines[i]);
          if (lines[i].trim().endsWith('$$')) break;
          i += 1;
        }
      }
      i += 1;
      const p = document.createElement('p');
      p.textContent = mathLines.join('\n');
      container.appendChild(p);
      continue;
    }

    // Headings
    const hMatch = line.match(/^(#{1,4})\s+(.+)$/);
    if (hMatch) {
      const level = Math.min(4, Math.max(3, hMatch[1].length));
      const h = document.createElement(`h${level}`);
      appendInline(h, hMatch[2].trim());
      container.appendChild(h);
      i += 1;
      continue;
    }

    // Blockquote
    if (line.trim().startsWith('>')) {
      const qLines = [];
      while (i < lines.length && lines[i].trim().startsWith('>')) {
        qLines.push(lines[i].trim().replace(/^>\s?/, ''));
        i += 1;
      }
      const bq = document.createElement('blockquote');
      appendInline(bq, qLines.join(' '));
      container.appendChild(bq);
      continue;
    }

    // Markdown table
    if (line.includes('|') && i + 1 < lines.length && /^\s*\|?[\s:-]+\|[\s|:-]*$/.test(lines[i + 1])) {
      const parseRow = (r) =>
        r
          .trim()
          .replace(/^\|/, '')
          .replace(/\|$/, '')
          .split('|')
          .map((c) => c.trim());
      const headers = parseRow(line);
      i += 2;
      const table = document.createElement('table');
      const thead = document.createElement('thead');
      const hr = document.createElement('tr');
      headers.forEach((h) => {
        const th = document.createElement('th');
        appendInline(th, h);
        hr.appendChild(th);
      });
      thead.appendChild(hr);
      table.appendChild(thead);

      const tbody = document.createElement('tbody');
      while (i < lines.length && lines[i].includes('|') && lines[i].trim()) {
        const tr = document.createElement('tr');
        parseRow(lines[i]).forEach((cell) => {
          const td = document.createElement('td');
          appendInline(td, cell);
          tr.appendChild(td);
        });
        tbody.appendChild(tr);
        i += 1;
      }
      table.appendChild(tbody);
      container.appendChild(table);
      continue;
    }

    // Unordered or ordered list
    if (/^\s*([-*+]|\d+\.)\s+/.test(line)) {
      const ordered = /^\s*\d+\.\s+/.test(line);
      const list = document.createElement(ordered ? 'ol' : 'ul');
      while (i < lines.length && /^\s*([-*+]|\d+\.)\s+/.test(lines[i])) {
        const li = document.createElement('li');
        appendInline(li, lines[i].replace(/^\s*([-*+]|\d+\.)\s+/, ''));
        list.appendChild(li);
        i += 1;
      }
      container.appendChild(list);
      continue;
    }

    // Paragraph
    const paraLines = [];
    while (
      i < lines.length &&
      lines[i].trim() &&
      !lines[i].trim().startsWith('```') &&
      !lines[i].trim().startsWith('$$') &&
      !lines[i].trim().startsWith('>') &&
      !/^#{1,4}\s+/.test(lines[i]) &&
      !/^\s*([-*+]|\d+\.)\s+/.test(lines[i])
    ) {
      paraLines.push(lines[i]);
      i += 1;
    }
    const p = document.createElement('p');
    appendInline(p, paraLines.join(' '));
    container.appendChild(p);
  }

  return container;
}

/** Render math offline using bundled KaTeX or local fallback */
export function renderMathIn(root) {
  if (!root) return;
  try {
    if (typeof window.renderMathInElement === 'function' && window.katex) {
      window.renderMathInElement(root, {
        delimiters: [
          { left: '$$', right: '$$', display: true },
          { left: '$', right: '$', display: false },
          { left: '\\(', right: '\\)', display: false },
          { left: '\\[', right: '\\]', display: true },
        ],
        throwOnError: false,
      });
      return;
    }
  } catch (err) {
    console.warn('KaTeX render fallback:', err);
  }
  if (window.RHMathFallback) {
    window.RHMathFallback.renderElement(root);
  }
}

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

/**
 * Mount the full 14-section Paper Deep Reader with Sticky TOC, scroll-spy,
 * offline KaTeX, Zotero save, BibTeX copy, and AI Assistant context handoff.
 */
export async function renderPaperReader(root, paperId, { onAskPaper }) {
  root.textContent = '';
  const loading = el('div', 'card glass-card', '正在加载论文与 14 节深度精读…');
  root.appendChild(loading);

  let paper;
  let reading;
  try {
    [paper, reading] = await Promise.all([
      api.get(`/api/papers/${encodeURIComponent(paperId)}`),
      api.get(`/api/papers/${encodeURIComponent(paperId)}/reading`),
    ]);
  } catch (err) {
    root.textContent = '';
    const errCard = el('div', 'card glass-card');
    errCard.append(
      el('div', 'card-title', '无法加载论文'),
      el('div', 'card-meta', err.message || 'Not found'),
      Object.assign(el('a', 'btn btn-sm', '← 返回论文雷达'), { href: '#/papers' }),
    );
    root.appendChild(errCard);
    return;
  }

  root.textContent = '';

  // Top breadcrumb row
  const crumb = el('div', 'view-header');
  const backBtn = el('a', 'btn btn-sm', '← 论文雷达');
  backBtn.href = '#/papers';
  const topRight = el('div', 'header-actions');

  const btnAssistant = el('button', 'btn btn-sm btn-primary', '分屏助手精读');
  btnAssistant.type = 'button';
  btnAssistant.addEventListener('click', () => onAskPaper && onAskPaper(paper));

  const btnZotero = el('button', 'btn btn-sm', '存入 Zotero');
  btnZotero.type = 'button';
  btnZotero.addEventListener('click', async () => {
    btnZotero.disabled = true;
    try {
      const res = await api.post('/api/zotero/save', { paper_id: paper.id, mode: 'auto' });
      const st = res && res.status ? res.status : 'sent';
      const label = st === 'duplicate' ? 'Zotero 中已存在该文献' : st === 'queued' ? '已加入 Zotero 同步队列' : '已存入 Zotero';
      showToast(label, 'ok');
    } catch (err) {
      showToast(`Zotero 归档提示：${err.message}`, 'warn', 3600);
    } finally {
      btnZotero.disabled = false;
    }
  });

  const btnBib = el('button', 'btn btn-sm', '复制 BibTeX');
  btnBib.type = 'button';
  btnBib.addEventListener('click', async () => {
    try {
      const cit = await api.get(`/api/papers/${encodeURIComponent(paper.id)}/citation?format=bibtex`);
      await navigator.clipboard.writeText(cit.text || paper.bibtex || '');
      showToast('BibTeX 已复制', 'ok');
    } catch (_) {
      showToast('复制失败，请检查剪贴板权限', 'warn');
    }
  });

  const btnRegen = el('button', 'btn btn-sm', reading && reading.status === 'ready' ? '重新生成精读' : '生成 14 节精读');
  btnRegen.type = 'button';
  btnRegen.addEventListener('click', async () => {
    btnRegen.disabled = true;
    try {
      await api.post(`/api/papers/${encodeURIComponent(paper.id)}/reading`, { force: true });
      showToast('已提交后台精读生成任务，完成后自动同步 §13 至 Idea Bank', 'ok', 3400);
      setTimeout(() => renderPaperReader(root, paperId, { onAskPaper }), 1600);
    } catch (err) {
      showToast(`生成失败：${err.message}`, 'crit', 3600);
      btnRegen.disabled = false;
    }
  });

  topRight.append(btnZotero, btnBib, btnRegen, btnAssistant);
  crumb.append(backBtn, topRight);
  root.appendChild(crumb);

  const layout = el('div', 'reader-layout');
  const mainCol = el('div', 'reader-main');

  // Paper Hero Card (Whisper-Subtle Ice-Blue Glass Accent)
  const hero = el('section', 'reader-hero glass-card glass-tint-ice');
  const badgeRow = el('div', 'chip-row');
  badgeRow.append(
    el('span', 'badge badge-strong', `${paper.venue} ${paper.venue_year} · ${(paper.distinction || '').toUpperCase()}`),
    el('span', 'badge', `CCF ${paper.ccf_rank || 'A'}`),
    el('span', 'badge mono', `arXiv:${paper.id}`),
  );
  if (paper.distinction_detail) {
    badgeRow.append(el('span', 'badge badge-ok', paper.distinction_detail));
  }
  if (reading && reading.generator) {
    badgeRow.append(el('span', 'badge', `精读来源: ${reading.generator}`));
  }

  const titleEl = el('h1', 'reader-title', paper.title);
  const authorsEl = el('div', 'card-meta', (paper.authors || []).join(', ') || 'Authors unavailable');

  const linkRow = el('div', 'chip-row');
  const addExtLink = (label, href) => {
    if (!href) return;
    const a = el('a', 'btn btn-sm', label);
    a.href = href;
    a.target = '_blank';
    a.rel = 'noopener noreferrer';
    linkRow.appendChild(a);
  };
  addExtLink('arXiv 摘要 ↗', paper.arxiv_url);
  addExtLink('PDF 原文 ↗', paper.pdf_url);
  addExtLink('项目主页 ↗', paper.project_url);
  addExtLink('开源代码 ↗', paper.code_url);
  if (Array.isArray(paper.idea_ids) && paper.idea_ids.length) {
    const ideaLink = el('a', 'btn btn-sm', `§13 关联灵感 (${paper.idea_ids.length}) →`);
    ideaLink.href = `#/ideas/${paper.idea_ids[0]}`;
    linkRow.appendChild(ideaLink);
  }

  hero.append(badgeRow, titleEl, authorsEl, linkRow);
  if (paper.abstract) {
    const absDetails = document.createElement('details');
    const sum = document.createElement('summary');
    sum.style.cursor = 'pointer';
    sum.style.fontSize = '12.5px';
    sum.style.color = 'var(--ink-secondary)';
    sum.textContent = '展开英文 Abstract';
    const absP = el('p', 'card-meta', paper.abstract);
    absP.style.marginTop = '8px';
    absP.style.lineHeight = '1.65';
    absDetails.append(sum, absP);
    hero.appendChild(absDetails);
  }
  mainCol.appendChild(hero);

  // Sections 0..13 + Sticky Top Liquid Glass 目录 Bar (Expandable Outline Popover + §0..§13 Quick Jump)
  const sections = (reading && Array.isArray(reading.sections) ? reading.sections : []);
  const tocLinks = [];
  const tocPills = [];
  const sectionNodes = [];
  let progressFill = null;

  if (!sections.length) {
    const emptySec = el('section', 'reader-section glass-card');
    emptySec.append(
      el('h2', '', '尚未生成深度精读'),
      el('p', 'card-meta', '点击上方「生成 14 节精读」开始解析。'),
    );
    mainCol.appendChild(emptySec);
  } else {
    const tocBar = el('nav', 'reader-toc-bar');
    tocBar.setAttribute('aria-label', '目录');

    const trigWrap = el('div', 'reader-toc-trigger-wrap');
    const trigBtn = el('button', 'reader-toc-trigger');
    trigBtn.type = 'button';
    trigBtn.setAttribute('aria-expanded', 'false');

    const ns = 'http://www.w3.org/2000/svg';
    const listIcon = document.createElementNS(ns, 'svg');
    listIcon.setAttribute('viewBox', '0 0 24 24');
    listIcon.setAttribute('width', '13');
    listIcon.setAttribute('height', '13');
    listIcon.setAttribute('fill', 'none');
    listIcon.setAttribute('stroke', 'var(--accent-blue)');
    listIcon.setAttribute('stroke-width', '2');
    listIcon.setAttribute('stroke-linecap', 'round');
    const lp = document.createElementNS(ns, 'path');
    lp.setAttribute('d', 'M4 6h16M4 12h12M4 18h14');
    listIcon.appendChild(lp);

    const chev = document.createElementNS(ns, 'svg');
    chev.setAttribute('viewBox', '0 0 24 24');
    chev.setAttribute('class', 'chev');
    chev.setAttribute('fill', 'none');
    chev.setAttribute('stroke', 'currentColor');
    chev.setAttribute('stroke-width', '2');
    chev.setAttribute('stroke-linecap', 'round');
    chev.setAttribute('stroke-linejoin', 'round');
    const cp = document.createElementNS(ns, 'path');
    cp.setAttribute('d', 'm6 9 6 6 6-6');
    chev.appendChild(cp);

    trigBtn.append(listIcon, el('span', '', '目录'), chev);

    const oldPortal = document.getElementById('rh-reader-toc-menu');
    if (oldPortal) oldPortal.remove();
    const tocMenu = el('div', 'reader-toc-menu');
    tocMenu.id = 'rh-reader-toc-menu';
    document.body.appendChild(tocMenu);
    const pillsRow = el('div', 'reader-toc-pills');

    const closeMenu = () => {
      trigWrap.classList.remove('open');
      tocMenu.classList.remove('open');
      trigBtn.setAttribute('aria-expanded', 'false');
    };
    const positionMenu = () => {
      const r = trigBtn.getBoundingClientRect();
      const left = Math.max(12, Math.min(r.left, window.innerWidth - 356));
      tocMenu.style.left = `${left}px`;
      tocMenu.style.top = `${r.bottom + 8}px`;
    };
    trigBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      const opening = !tocMenu.classList.contains('open');
      if (opening) positionMenu();
      trigWrap.classList.toggle('open', opening);
      tocMenu.classList.toggle('open', opening);
      trigBtn.setAttribute('aria-expanded', String(opening));
    });
    const onDocClick = (e) => {
      if (!document.body.contains(trigWrap)) {
        tocMenu.remove();
        document.removeEventListener('click', onDocClick);
        document.removeEventListener('keydown', onDocKey);
        return;
      }
      if (tocMenu.classList.contains('open') && !trigWrap.contains(e.target) && !tocMenu.contains(e.target)) {
        closeMenu();
      }
    };
    const onDocKey = (e) => {
      if (e.key === 'Escape' && tocMenu.classList.contains('open')) closeMenu();
    };
    document.addEventListener('click', onDocClick);
    document.addEventListener('keydown', onDocKey);

    const progressTrack = el('div', 'toc-progress-track');
    progressFill = el('div', 'toc-progress-fill');
    progressTrack.appendChild(progressFill);

    trigWrap.append(trigBtn);
    tocBar.append(trigWrap, pillsRow, progressTrack);
    mainCol.appendChild(tocBar);

    sections.forEach((sec, idx) => {
      const secNum = sec.index !== undefined ? sec.index : idx;
      const secId = `sec-${secNum}`;
      const card = el('section', 'reader-section glass-card');
      card.id = secId;
      const h2 = el('h2', '', sec.title || `§${secNum}`);
      card.appendChild(h2);
      const mdDom = renderMarkdownSafe(sec.markdown || '');
      card.appendChild(mdDom);
      renderMathIn(mdDom);
      mainCol.appendChild(card);
      sectionNodes.push(card);

      const jump = (e) => {
        e.preventDefault();
        closeMenu();
        card.scrollIntoView({ behavior: 'smooth', block: 'start' });
      };

      const link = el('a', 'toc-link', sec.title || `§${secNum}`);
      link.href = `#/papers/${encodeURIComponent(paper.id)}`;
      link.addEventListener('click', jump);
      tocMenu.appendChild(link);
      tocLinks.push(link);

      const pill = el('button', 'toc-pill', `§${secNum}`);
      pill.type = 'button';
      pill.title = sec.title || `§${secNum}`;
      pill.addEventListener('click', jump);
      pillsRow.appendChild(pill);
      tocPills.push(pill);
    });

    if (reading && reading.completed_at) {
      tocMenu.appendChild(
        Object.assign(el('div', 'card-meta', `更新于 ${formatRelativeTime(reading.completed_at)}`), {
          style: 'margin-top:8px;padding:6px 10px 2px;font-size:11px;border-top:1px solid var(--hairline-soft);',
        }),
      );
    }
  }

  layout.append(mainCol);
  root.appendChild(layout);

  // Live Scroll-Spy via IntersectionObserver + Reading Progress Bar
  const viewport = document.getElementById('main-viewport');
  if (sectionNodes.length && viewport && progressFill) {
    let activeIdx = 0;
    const setActive = (idx) => {
      activeIdx = idx;
      tocLinks.forEach((l, i) => l.classList.toggle('active', i === idx));
      tocPills.forEach((p, i) => p.classList.toggle('active', i === idx));
      const activePill = tocPills[idx];
      if (activePill && activePill.scrollIntoView) {
        activePill.scrollIntoView({ block: 'nearest', inline: 'nearest' });
      }
      const pct = sectionNodes.length > 1 ? Math.round((idx / (sectionNodes.length - 1)) * 100) : 100;
      progressFill.style.width = `${Math.max(8, pct)}%`;
    };
    setActive(0);

    const obs = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((en) => en.isIntersecting)
          .sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
        if (visible.length) {
          const i = sectionNodes.indexOf(visible[0].target);
          if (i !== -1 && i !== activeIdx) setActive(i);
        }
      },
      { root: viewport, rootMargin: '-14% 0px -62% 0px', threshold: 0.05 },
    );
    sectionNodes.forEach((n) => obs.observe(n));
  }
}
