'use strict';

const CACHE_PREFIX = 'research-hub-offline-';
const CACHE_NAME = CACHE_PREFIX + 'v2';
const OFFLINE_PAGE = '/offline.html';

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const response = await fetch(OFFLINE_PAGE, { cache: 'reload', redirect: 'error' });
    if (!response.ok || !response.headers.get('Content-Type')?.startsWith('text/html')) {
      throw new Error('Research Hub offline page could not be loaded');
    }
    const cache = await caches.open(CACHE_NAME);
    await cache.put(OFFLINE_PAGE, response);
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    for (const key of await caches.keys()) {
      if (key.startsWith(CACHE_PREFIX) && key !== CACHE_NAME) await caches.delete(key);
    }
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  const url = new URL(request.url);
  // Only the static offline page is cached. Authenticated requests and API writes stay on the network.
  if (request.method !== 'GET' || request.mode !== 'navigate' ||
      url.origin !== self.location.origin || url.pathname !== '/') return;
  event.respondWith(fetch(request).catch(async () => {
    return (await (await caches.open(CACHE_NAME)).match(OFFLINE_PAGE)) || Response.error();
  }));
});
