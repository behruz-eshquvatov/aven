const CACHE_NAME = 'aven-cache-v1';

self.addEventListener('install', (event) => {
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((cacheNames) => {
      return Promise.all(
        cacheNames
          .filter((name) => name !== CACHE_NAME)
          .map((name) => caches.delete(name))
      );
    }).then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  // Let browser handle non-GET or cross-origin requests normally
  if (event.request.method !== 'GET') return;

  const url = new URL(event.request.url);

  // Bypass API calls, websockets, and external analytics
  if (url.pathname.startsWith('/api') || url.origin !== self.location.origin) {
    return;
  }

  // Network-first strategy for navigation and assets
  event.respondWith(
    fetch(event.request)
      .then((response) => {
        // Cache valid basic responses
        if (response && response.status === 200 && response.type === 'basic') {
          const responseToCache = response.clone();
          caches.open(CACHE_NAME).then((cache) => {
            cache.put(event.request, responseToCache);
          });
        }
        return response;
      })
      .catch(() => {
        // Fallback to cache when offline
        return caches.match(event.request).then((cachedResponse) => {
          if (cachedResponse) {
            return cachedResponse;
          }
          if (event.request.mode === 'navigate') {
            return caches.match('/');
          }
          return null;
        });
      })
  );
});
