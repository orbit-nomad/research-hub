/* Research Hub Service Worker — Offline App Shell + Resilient Read Cache */
const SHELL_CACHE = 'rh-shell-v1';
const API_CACHE = 'rh-api-v1';

const SHELL_ASSETS = [
  '/',
  '/index.html',
  '/manifest.webmanifest',
  '/styles/tokens.css',
  '/styles/glass.css',
  '/styles/layout.css',
  '/styles/components.css',
  '/js/store.js',
  '/js/api.js',
  '/js/motion.js',
  '/js/spotlight.js',
  '/js/reader.js',
  '/js/assistant.js',
  '/js/views.js',
  '/js/app.js',
  '/vendor/katex/katex.min.css',
  '/vendor/katex/katex.min.js',
  '/vendor/katex/auto-render.min.js',
  '/vendor/katex/fallback.js',
  '/icons/brand.svg',
  '/icons/brand-mono.svg',
];

const CACHEABLE_API_PREFIXES = [
  '/api/overview',
  '/api/papers',
  '/api/ideas',
  '/api/deadlines',
  '/api/news',
  '/api/widget',
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(SHELL_CACHE).then((cache) => cache.addAll(SHELL_ASSETS).catch(() => {})),
  );
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys
          .filter((k) => k !== SHELL_CACHE && k !== API_CACHE)
          .map((k) => caches.delete(k)),
      ),
    ),
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  // Never cache streaming, assistant, collab, or live refresh calls
  if (
    url.pathname.startsWith('/api/assistant') ||
    url.pathname.startsWith('/api/collab') ||
    url.pathname.endsWith('/stream')
  ) {
    return;
  }

  // Network-first with offline cache fallback for read-only API endpoints
  if (CACHEABLE_API_PREFIXES.some((p) => url.pathname === p || url.pathname.startsWith(p + '/'))) {
    event.respondWith(
      fetch(request)
        .then((res) => {
          if (res.ok && !request.headers.has('Authorization')) {
            const copy = res.clone();
            caches.open(API_CACHE).then((c) => c.put(request, copy)).catch(() => {});
          }
          return res;
        })
        .catch(() => caches.match(request)),
    );
    return;
  }

  if (url.pathname.startsWith('/api/')) return;

  // Cache-first with background refresh for app shell assets
  event.respondWith(
    caches.match(request).then((cached) => {
      const networkFetch = fetch(request)
        .then((res) => {
          if (res.ok) {
            const copy = res.clone();
            caches.open(SHELL_CACHE).then((c) => c.put(request, copy)).catch(() => {});
          }
          return res;
        })
        .catch(() => cached);
      return cached || networkFetch;
    }),
  );
});
