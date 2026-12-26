/* 메이저핏 MAJORFIT — 경량 Service Worker (오프라인/홈 화면 앱 지원) */
const CACHE = 'majorfit-2026-12-26-v5';
const ASSETS = [
  './',
  './index.html',
  './privacy.html',
  './config.js',
  './manifest.json',
  './data/trends.json',
  './data/celebrities.json',
  './favicon.svg',
  './favicon-32.png',
  './favicon.png',
  './apple-touch-icon.png',
  './icon-192.png',
  './icon-512.png',
  './icon-maskable-512.png',
  './og-image.png',
  './assets/logo-majorfit.png',
  './assets/looks/fall-f-daily.webp',
  './assets/looks/fall-f-date.webp',
  './assets/looks/fall-f-formal.webp',
  './assets/looks/fall-f-work.webp',
  './assets/looks/fall-m-daily.webp',
  './assets/looks/fall-m-date.webp',
  './assets/looks/fall-m-formal.webp',
  './assets/looks/fall-m-work.webp',
  './assets/looks/spring-f-daily.webp',
  './assets/looks/spring-f-date.webp',
  './assets/looks/spring-f-formal.webp',
  './assets/looks/spring-f-work.webp',
  './assets/looks/spring-m-daily.webp',
  './assets/looks/spring-m-date.webp',
  './assets/looks/spring-m-formal.webp',
  './assets/looks/spring-m-work.webp',
  './assets/looks/summer-f-daily.webp',
  './assets/looks/summer-f-date.webp',
  './assets/looks/summer-f-formal.webp',
  './assets/looks/summer-f-work.webp',
  './assets/looks/summer-m-daily.webp',
  './assets/looks/summer-m-date.webp',
  './assets/looks/summer-m-formal.webp',
  './assets/looks/summer-m-work.webp',
  './assets/looks/winter-f-daily.webp',
  './assets/looks/winter-f-date.webp',
  './assets/looks/winter-f-formal.webp',
  './assets/looks/winter-f-work.webp',
  './assets/looks/winter-m-daily.webp',
  './assets/looks/winter-m-date.webp',
  './assets/looks/winter-m-formal.webp',
  './assets/looks/winter-m-work.webp',
  './assets/looks/fall-f-daily.jpg',
  './assets/looks/fall-f-date.jpg',
  './assets/looks/fall-f-formal.jpg',
  './assets/looks/fall-f-work.jpg',
  './assets/looks/fall-m-daily.jpg',
  './assets/looks/fall-m-date.jpg',
  './assets/looks/fall-m-formal.jpg',
  './assets/looks/fall-m-work.jpg',
  './assets/looks/spring-f-daily.jpg',
  './assets/looks/spring-f-date.jpg',
  './assets/looks/spring-f-formal.jpg',
  './assets/looks/spring-f-work.jpg',
  './assets/looks/spring-m-daily.jpg',
  './assets/looks/spring-m-date.jpg',
  './assets/looks/spring-m-formal.jpg',
  './assets/looks/spring-m-work.jpg',
  './assets/looks/summer-f-daily.jpg',
  './assets/looks/summer-f-date.jpg',
  './assets/looks/summer-f-formal.jpg',
  './assets/looks/summer-f-work.jpg',
  './assets/looks/summer-m-daily.jpg',
  './assets/looks/summer-m-date.jpg',
  './assets/looks/summer-m-formal.jpg',
  './assets/looks/summer-m-work.jpg',
  './assets/looks/winter-f-daily.jpg',
  './assets/looks/winter-f-date.jpg',
  './assets/looks/winter-f-formal.jpg',
  './assets/looks/winter-f-work.jpg',
  './assets/looks/winter-m-daily.jpg',
  './assets/looks/winter-m-date.jpg',
  './assets/looks/winter-m-formal.jpg',
  './assets/looks/winter-m-work.jpg'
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
