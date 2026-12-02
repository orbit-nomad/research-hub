'use strict';

const CACHE_PREFIX = 'research-hub-shell-';
const CACHE_NAME = CACHE_PREFIX + 'v12';
const OFFLINE_PAGE = '/offline.html';
const STATIC_ASSETS = [
  OFFLINE_PAGE,
  '/tokens.css',
  '/styles.css',
  '/ideas.css',
  '/assistant.css',
  '/assets/orbit.svg',
  '/assets/app-icon-192.png',
  '/vendor/katex/katex.min.css'
];

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    const offlineResp = await fetch(OFFLINE_PAGE, { cache: 'reload', redirect: 'error' });
    if (!offlineResp.ok || !offlineResp.headers.get('Content-Type')?.startsWith('text/html')) {
      throw new Error('Research Hub offline page could not be loaded');
    }
    await cache.put(OFFLINE_PAGE, offlineResp);
    await Promise.allSettled(
      STATIC_ASSETS.slice(1).map(async (asset) => {
        const resp = await fetch(asset, { cache: 'reload', redirect: 'error' });
        if (resp.ok) await cache.put(asset, resp);
      })
    );
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    for (const key of await caches.keys()) {
      if ((key.startsWith(CACHE_PREFIX) || key.startsWith('research-hub-offline-')) && key !== CACHE_NAME) {
        await caches.delete(key);
      }
    }
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== 'GET' || url.origin !== self.location.origin) return;

  // Strictly never cache API responses (experiment logs, AI chat, API keys, quotas, settings).
  if (url.pathname.startsWith('/api/')) return;

  if (request.mode === 'navigate' && url.pathname === '/') {
    event.respondWith(
      fetch(request).catch(async () => {
        return (await (await caches.open(CACHE_NAME)).match(OFFLINE_PAGE)) || Response.error();
      })
    );
    return;
  }

  if (STATIC_ASSETS.includes(url.pathname)) {
    event.respondWith((async () => {
      const cache = await caches.open(CACHE_NAME);
      const cached = await cache.match(request);
      const networkPromise = fetch(request).then((response) => {
        if (response.ok) cache.put(request, response.clone());
        return response;
      }).catch(() => null);
      return cached || (await networkPromise) || Response.error();
    })());
  }
});
