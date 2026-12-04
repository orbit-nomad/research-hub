/* Classic render-blocking store: applies theme before first paint (zero FOUC, CSP-safe) */
(function () {
  const THEME_KEY = 'rh.theme';
  const WIDTH_KEY = 'rh.assistantWidth';
  const DEVICE_KEY = 'rh.deviceId';
  const TOKEN_KEY = 'rh.accessToken';
  const OUTBOX_KEY = 'rh.ideaOutbox';
  const QUOTA_MODE_KEY = 'rh.quotaDisplayMode';

  function safeGet(k, fallback) {
    try {
      const v = localStorage.getItem(k);
      return v === null ? fallback : v;
    } catch (_) {
      return fallback;
    }
  }

  function safeSet(k, v) {
    try {
      if (v === null || v === undefined) localStorage.removeItem(k);
      else localStorage.setItem(k, String(v));
    } catch (_) {}
  }

  function resolveTheme(mode) {
    if (mode === 'light' || mode === 'dark') return mode;
    return window.matchMedia && window.matchMedia('(prefers-color-scheme: light)').matches
      ? 'light'
      : 'dark';
  }

  function applyTheme(mode) {
    const normalized = mode === 'light' || mode === 'dark' ? mode : 'system';
    const root = document.documentElement;
    if (normalized === 'system') {
      root.removeAttribute('data-theme');
    } else {
      root.setAttribute('data-theme', normalized);
    }
    const resolved = resolveTheme(normalized);
    const meta = document.getElementById('rh-theme-color');
    if (meta) {
      meta.setAttribute('content', resolved === 'light' ? '#eef0f3' : '#0c0c0d');
    }
    return resolved;
  }

  // Detect macOS native WKWebView immediately before first paint
  try {
    const params = new URLSearchParams(window.location.search);
    if (params.get('native') === 'macos') {
      document.documentElement.classList.add('macos-native');
    }
  } catch (_) {}

  const initialTheme = safeGet(THEME_KEY, 'system');
  applyTheme(initialTheme);

  // Restore saved split-screen assistant width
  const savedWidth = parseInt(safeGet(WIDTH_KEY, '420'), 10);
  if (!Number.isNaN(savedWidth) && savedWidth >= 320 && savedWidth <= 760) {
    document.documentElement.style.setProperty('--assistant-w', savedWidth + 'px');
  }

  let deviceId = safeGet(DEVICE_KEY, '');
  if (!deviceId) {
    const rand = Math.random().toString(16).slice(2, 10) + Date.now().toString(16).slice(-6);
    const platform = /iPhone|iPad/i.test(navigator.userAgent || '')
      ? 'ios'
      : /Mac/i.test(navigator.userAgent || '')
      ? 'mac'
      : 'web';
    deviceId = platform + '-' + rand;
    safeSet(DEVICE_KEY, deviceId);
  }

  const state = {
    theme: initialTheme,
    resolvedTheme: resolveTheme(initialTheme),
    assistantOpen: false,
    assistantPanel: 'chat',
    assistantWidth: Number.isNaN(savedWidth) ? 420 : savedWidth,
    deviceId,
    accessToken: safeGet(TOKEN_KEY, ''),
    quotaDisplayMode: safeGet(QUOTA_MODE_KEY, 'used'),
    agents: null,
    overview: null,
    settings: null,
    channels: [],
    activePaperContext: null,
    activeSessionId: null,
    online: navigator.onLine !== false,
    warnings: [],
  };

  const listeners = new Set();

  function notify(changedKey) {
    listeners.forEach((fn) => {
      try {
        fn(state, changedKey);
      } catch (err) {
        console.error('Store listener error:', err);
      }
    });
  }

  if (window.matchMedia) {
    const mq = window.matchMedia('(prefers-color-scheme: light)');
    const onSystemChange = () => {
      if (state.theme === 'system') {
        state.resolvedTheme = applyTheme('system');
        notify('theme');
      }
    };
    if (mq.addEventListener) mq.addEventListener('change', onSystemChange);
  }

  window.RHStore = {
    get(key) {
      return key ? state[key] : state;
    },
    set(key, value) {
      state[key] = value;
      if (key === 'theme') {
        safeSet(THEME_KEY, value);
        state.resolvedTheme = applyTheme(value);
      } else if (key === 'assistantWidth') {
        const clamped = Math.max(320, Math.min(760, Math.round(value)));
        state.assistantWidth = clamped;
        safeSet(WIDTH_KEY, clamped);
        document.documentElement.style.setProperty('--assistant-w', clamped + 'px');
      } else if (key === 'accessToken') {
        safeSet(TOKEN_KEY, value || '');
      } else if (key === 'quotaDisplayMode') {
        const normalized = value === 'remaining' ? 'remaining' : 'used';
        state.quotaDisplayMode = normalized;
        safeSet(QUOTA_MODE_KEY, normalized);
      }
      notify(key);
    },
    subscribe(fn) {
      listeners.add(fn);
      return () => listeners.delete(fn);
    },
    cycleTheme() {
      const order = ['system', 'light', 'dark'];
      const next = order[(order.indexOf(state.theme) + 1) % order.length];
      this.set('theme', next);
      return next;
    },
    getOutbox() {
      try {
        return JSON.parse(safeGet(OUTBOX_KEY, '[]')) || [];
      } catch (_) {
        return [];
      }
    },
    setOutbox(list) {
      safeSet(OUTBOX_KEY, JSON.stringify(list || []));
    },
  };
})();
