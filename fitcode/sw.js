/* 메이저핏 MAJORFIT — 경량 Service Worker (오프라인/홈 화면 앱 지원) */
const CACHE = 'majorfit-2026-12-26f';
const ASSETS = [
  './',
  './index.html',
  './config.js',
  './manifest.json',
  './favicon.svg',
  './favicon-32.png',
  './favicon.png',
  './apple-touch-icon.png',
  './icon-192.png',
  './icon-512.png',
  './icon-maskable-512.png',
  './og-image.png',
  './assets/logo-majorfit.png',
  './assets/look-m-daily.webp',
  './assets/look-m-work.webp',
  './assets/look-m-date.webp',
  './assets/look-m-formal.webp',
  './assets/look-f-daily.webp',
  './assets/look-f-work.webp',
  './assets/look-f-date.webp',
  './assets/look-f-formal.webp',
  './assets/look-m-daily.jpg',
  './assets/look-m-work.jpg',
  './assets/look-m-date.jpg',
  './assets/look-m-formal.jpg',
  './assets/look-f-daily.jpg',
  './assets/look-f-work.jpg',
  './assets/look-f-date.jpg',
  './assets/look-f-formal.jpg'
];

self.addEventListener('install', (e) => {
  e.waitUntil(
    caches.open(CACHE)
      .then((c) => Promise.all(ASSETS.map((u) => c.add(u).catch(() => null))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return; // 외부 폰트 CDN 등은 그대로 통과

  if (req.mode === 'navigate') {
    // 페이지: 네트워크 우선, 실패 시 캐시된 index.html
    e.respondWith(
      fetch(req)
        .then((res) => {
          const copy = res.clone();
          caches.open(CACHE).then((c) => c.put('./index.html', copy)).catch(() => {});
          return res;
        })
        .catch(() => caches.match('./index.html').then((hit) => hit || caches.match('./')))
    );
    return;
  }

  // 정적 파일: 캐시 우선 + 백그라운드 갱신
  e.respondWith(
    caches.match(req).then((cached) => {
      const network = fetch(req)
        .then((res) => {
          if (res && res.status === 200 && res.type === 'basic') {
            const copy = res.clone();
            caches.open(CACHE).then((c) => c.put(req, copy)).catch(() => {});
          }
          return res;
        })
        .catch(() => cached);
      return cached || network;
    })
  );
});
