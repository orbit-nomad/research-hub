'use strict';

(() => {
  const frame = document.getElementById('workspace-frame');
  const surface = document.getElementById('page-surface');
  const pager = document.getElementById('page-dots');
  const settings = document.getElementById('layout-settings');
  const links = [...document.querySelectorAll('#navigation a')];
  const pageIds = links.map((link) => link.hash.slice(1));
  const root = document.documentElement;
  const hud = document.getElementById('research-hud');
  const trigger = document.getElementById('hud-trigger');
  const preview = document.getElementById('hud-preview');
  const pin = document.getElementById('pin-workspace');
  const embedded = new URLSearchParams(location.search).get('embedded') === '1';
  const standalone = matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
  const pinnedKey = 'research-hub.hud.pinned';
  let pinned = false;
  let hoverTimer;
  let restoringFocus = false;
  try {
    pinned = localStorage.getItem(pinnedKey) === '1';
  } catch {}
  root.toggleAttribute('data-embedded', embedded);
  function setPreview(expanded) {
    preview.hidden = !expanded;
    trigger.setAttribute('aria-expanded', String(expanded));
    hud.classList.toggle('is-expanded', expanded);
  }
  const collapse = document.getElementById('collapse-workspace');
  function setPinned(value) {
    pinned = value;
    pin.setAttribute('aria-pressed', String(value));
    collapse.disabled = value;
    collapse.title = value ? '先取消固定即可收起' : '收起到 HUD 横条';
    pin.title = value ? '取消固定，下次访问显示横条' : '固定展开，下次访问直接打开';
    try {
      localStorage.setItem(pinnedKey, value ? '1' : '0');
    } catch {}
  }
  function openWorkspace(moveFocus) {
    clearTimeout(hoverTimer);
    root.dataset.hudView = 'open';
    setPreview(false);
    measureFrameTop();
    if (moveFocus) document.getElementById('workspace').focus({ preventScroll: true });
  }
  function closeWorkspace() {
    if (embedded || pinned) return;
    if (pageIds.includes(location.hash.slice(1)))
      history.replaceState(history.state, '', location.pathname + location.search);
    root.dataset.hudView = 'compact';
    setPreview(false);
    restoringFocus = true;
    trigger.focus({ preventScroll: true });
    restoringFocus = false;
    window.scrollTo(0, 0);
  }
  function wantsFullWorkspace() {
    return embedded || standalone || pinned || pageIds.includes(location.hash.slice(1));
  }
  setPinned(pinned);
  if (wantsFullWorkspace()) openWorkspace(false);
  // Apply a saved launch preference only when the initial server state arrives.
  window.addEventListener('researchhub:preferences', (event) => {
    if (event.detail.start_view === 'overview' && root.dataset.hudView !== 'open') openWorkspace(false);
  }, {once:true});
  pin.addEventListener('click', () => {
    setPinned(!pinned);
  });
  collapse.addEventListener('click', closeWorkspace);
  document.getElementById('open-workspace').addEventListener('click', () => openWorkspace(true));
  function hidePreview() {
    restoringFocus = true;
    trigger.focus({ preventScroll: true });
    restoringFocus = false;
    setPreview(false);
  }
  document.getElementById('hide-preview').addEventListener('click', hidePreview);
  trigger.addEventListener('click', () => setPreview(true));
  hud.addEventListener('pointerenter', (e) => {
    clearTimeout(hoverTimer);
    if (e.pointerType === 'mouse' || e.pointerType === 'pen') setPreview(true);
  });
  hud.addEventListener('pointerleave', (e) => {
    if (e.pointerType === 'touch') return;
    hoverTimer = setTimeout(() => {
      if (!hud.querySelector(':focus-visible')) setPreview(false);
    }, 150);
  });
  hud.addEventListener('focusin', () => {
    clearTimeout(hoverTimer);
    if (!restoringFocus) setPreview(true);
  });
  hud.addEventListener('focusout', (e) => {
    if (!hud.contains(e.relatedTarget)) setPreview(false);
  });
  hud.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') hidePreview();
  });
  document.addEventListener('pointerdown', (e) => {
    if (!preview.hidden && !hud.contains(e.target)) setPreview(false);
  });
  // Handle a same-hash shortcut as well as navigation from the URL bar.
  preview.addEventListener('click', (e) => {
    if (e.target.closest('a[href^="#"]')) openWorkspace(true);
  });
  window.addEventListener('hashchange', () => {
    if (pageIds.includes(location.hash.slice(1))) openWorkspace(false);
  });
  const dimensions = ['width', 'height'];
  const storageKey = 'research-hub.workspace.v1';
  const preferences = { width: 100, height: 100 };

  try {
    const saved = JSON.parse(localStorage.getItem(storageKey) || '{}');
    for (const dimension of dimensions) {
      const range = document.getElementById('layout-' + dimension);
      const value = saved?.[dimension];
      if (Number.isFinite(value) && value >= Number(range.min) && value <= Number(range.max)) {
        preferences[dimension] = value;
      }
    }
  } catch {
    /* Private browsing can block local storage. */
  }

  function updateSize(persist) {
    for (const dimension of dimensions) {
      const value = preferences[dimension];
      const range = document.getElementById('layout-' + dimension);
      range.value = String(value);
      range.setAttribute('aria-valuetext', value + '%');
      document.getElementById(dimension + '-value').value = value + '%';
    }
    frame.style.setProperty('--frame-width', preferences.width + '%');
    root.style.setProperty('--desktop-width-ratio', String(preferences.width / 100));
    frame.style.setProperty('--frame-height-ratio', String(preferences.height / 100));
    if (persist) {
      try {
        localStorage.setItem(storageKey, JSON.stringify(preferences));
      } catch {
        /* Session-only sizing. */
      }
    }
  }
  dimensions.forEach((dimension) => {
    const input = document.getElementById('layout-' + dimension);
    input.addEventListener('input', () => {
      preferences[dimension] = Number(input.value);
      updateSize(true);
    });
  });
  document.getElementById('layout-reset').addEventListener('click', () => {
    preferences.width = 100;
    preferences.height = 100;
    updateSize(true);
  });
  document.addEventListener('pointerdown', (event) => {
    if (settings.open && !settings.contains(event.target)) settings.open = false;
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && settings.open) {
      settings.open = false;
      settings.querySelector('summary').focus();
    }
  });

  function measureFrameTop() {
    const top = Math.round(frame.getBoundingClientRect().top + window.scrollY);
    frame.style.setProperty('--frame-top', top + 'px');
  }
  if ('ResizeObserver' in window) {
    const observer = new ResizeObserver(measureFrameTop);
    for (const selector of ['.topbar', '.page-heading', '#notice'])
      observer.observe(document.querySelector(selector));
  }
  window.addEventListener('resize', measureFrameTop);
  window.addEventListener('load', measureFrameTop);
  function activeIndex() {
    return Math.max(0, pageIds.indexOf(location.hash.slice(1)));
  }
  function goToPage(index, focusDot = false) {
    if (index < 0 || index >= pageIds.length) return;
    location.hash = pageIds[index];
    if (focusDot) pager.children[index].focus({ preventScroll: true });
  }
  links.forEach((link, index) => {
    const dot = document.createElement('a');
    dot.href = link.hash;
    dot.title = link.textContent.trim();
    dot.setAttribute('aria-label', '第 ' + (index + 1) + ' 页，共 ' + links.length + ' 页，' + dot.title);
    pager.appendChild(dot);
  });
  function markPage() {
    [...pager.children].forEach((dot, index) => {
      if (index === activeIndex()) dot.setAttribute('aria-current', 'page');
      else dot.removeAttribute('aria-current');
    });
    measureFrameTop();
  }
  window.addEventListener('researchhub:page', markPage);
  document.addEventListener('keydown', (event) => {
    if (
      root.dataset.hudView !== 'open' ||
      event.defaultPrevented ||
      event.altKey ||
      event.ctrlKey ||
      event.metaKey ||
      event.shiftKey ||
      settings.open ||
      document.querySelector('dialog[open]')
    )
      return;
    const target = event.target;
    const onDot = pager.contains(target);
    const onSurface =
      target === document.body ||
      target === document.documentElement ||
      surface === target ||
      surface.contains(target) ||
      document.getElementById('navigation').contains(target);
    if (
      (!onDot && !onSurface) ||
      target.closest('input,textarea,select,[contenteditable="true"],[role="slider"],pre,code')
    )
      return;
    const index = activeIndex();
    let next;
    if (event.key === 'ArrowLeft') next = index - 1;
    else if (event.key === 'ArrowRight') next = index + 1;
    else if (event.key === 'Home' && onDot) next = 0;
    else if (event.key === 'End' && onDot) next = pageIds.length - 1;
    else return;
    if (next >= 0 && next < pageIds.length) {
      event.preventDefault();
      goToPage(next, onDot);
    }
  });

  let gesture = null;
  let suppressClickUntil = 0;
  surface.addEventListener('pointerdown', (event) => {
    if (
      event.pointerType !== 'touch' ||
      !event.isPrimary ||
      settings.open ||
      event.clientX < 24 ||
      event.clientX > window.innerWidth - 24 ||
      event.target.closest('input,textarea,select,pre,code,[contenteditable="true"]')
    ) {
      gesture = null;
      return;
    }
    gesture = { id: event.pointerId, x: event.clientX, y: event.clientY };
  });
  surface.addEventListener('pointercancel', () => {
    gesture = null;
  });
  surface.addEventListener('pointerup', (event) => {
    if (!gesture || event.pointerId !== gesture.id) return;
    const dx = event.clientX - gesture.x,
      dy = event.clientY - gesture.y;
    gesture = null;
    if (Math.abs(dx) < 56 || Math.abs(dx) < Math.abs(dy) * 1.4) return;
    const destination = activeIndex() + (dx < 0 ? 1 : -1);
    if (destination < 0 || destination >= pageIds.length) return;
    suppressClickUntil = performance.now() + 350;
    goToPage(destination);
  });
  surface.addEventListener(
    'click',
    (event) => {
      if (performance.now() < suppressClickUntil) {
        event.preventDefault();
        event.stopImmediatePropagation();
      }
    },
    true
  );
  updateSize(false);
  markPage();
})();
