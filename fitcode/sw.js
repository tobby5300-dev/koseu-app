/* 메이저핏 MAJORFIT — 경량 Service Worker (오프라인/홈 화면 앱 지원) */
/* round84 → round85: drop stale shell cache before loading the AI try-on assets. */
const CACHE = 'majorfit-2027-01-02-v42-round94-free-feedback';
const ASSETS = [
  './',
  './index.html',
  './assets/embedded/m_age20.webp',
  './assets/embedded/m_age25.webp',
  './assets/embedded/m_age30.webp',
  './assets/embedded/m_age35.webp',
  './assets/embedded/m_age40.webp',
  './assets/embedded/m_age45.webp',
  './assets/embedded/m_age50.webp',
  './assets/embedded/m_age55.webp',
  './assets/embedded/f_age20.webp',
  './assets/embedded/f_age25.webp',
  './assets/embedded/f_age30.webp',
  './assets/embedded/f_age35.webp',
  './assets/embedded/f_age40.webp',
  './assets/embedded/f_age45.webp',
  './assets/embedded/f_age50.webp',
  './assets/embedded/f_age55.webp',
  './assets/embedded/m_age0.webp',
  './assets/embedded/m_age5.webp',
  './assets/embedded/m_age10.webp',
  './assets/embedded/m_age15.webp',
  './assets/embedded/m_age60.webp',
  './assets/embedded/m_age65.webp',
  './assets/embedded/m_age70.webp',
  './assets/embedded/m_age75.webp',
  './assets/embedded/m_age80.webp',
  './assets/embedded/m_age85.webp',
  './assets/embedded/m_age90.webp',
  './assets/embedded/m_age95.webp',
  './assets/embedded/f_age0.webp',
  './assets/embedded/f_age5.webp',
  './assets/embedded/f_age10.webp',
  './assets/embedded/f_age15.webp',
  './assets/embedded/f_age60.webp',
  './assets/embedded/f_age65.webp',
  './assets/embedded/f_age70.webp',
  './assets/embedded/f_age75.webp',
  './assets/embedded/f_age80.webp',
  './assets/embedded/f_age85.webp',
  './assets/embedded/f_age90.webp',
  './assets/embedded/f_age95.webp',
  './assets/embedded/f_40s-formal.webp',
  './assets/embedded/f_30s-date.webp',
  './assets/embedded/m_20s-date.webp',
  './assets/embedded/m_40s-date.webp',
  './privacy.html',
  './insights.html',
  './config.js',
  './manifest.json',
  './data/trends.json',
  './data/celebrities.json',
  './data/products.json',
  './favicon.svg',
  './favicon-32.png',
  './favicon.png',
  './apple-touch-icon.png',
  './icon-192.png',
  './icon-512.png',
  './icon-maskable-512.png',
  './og-image.png',
  './assets/logo-majorfit.png',
  './assets/majorfit-editorial.css',
  './assets/majorfit-ai-tryon.css',
  './assets/majorfit-ai-tryon.js',
  './assets/fitcode-trend-sync.js',
  './assets/hero-fashion-editorial.webp',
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
  './assets/looks-age/f_20s-daily.webp',
  './assets/looks-age/f_20s-date.webp',
  './assets/looks-age/f_20s-formal.webp',
  './assets/looks-age/f_20s-work.webp',
  './assets/looks-age/f_30s-daily.webp',
  './assets/looks-age/f_30s-formal.webp',
  './assets/looks-age/f_30s-work.webp',
  './assets/looks-age/f_40s-daily.webp',
  './assets/looks-age/f_40s-date.webp',
  './assets/looks-age/f_40s-work.webp',
  './assets/looks-age/f_50s-daily.webp',
  './assets/looks-age/f_50s-date.webp',
  './assets/looks-age/f_50s-formal.webp',
  './assets/looks-age/f_50s-work.webp',
  './assets/looks-age/f_body-heavy-daily.webp',
  './assets/looks-age/f_body-heavy-date.webp',
  './assets/looks-age/f_body-heavy-formal.webp',
  './assets/looks-age/f_body-heavy-work.webp',
  './assets/looks-age/f_body-slim-daily.webp',
  './assets/looks-age/f_body-slim-date.webp',
  './assets/looks-age/f_body-slim-formal.webp',
  './assets/looks-age/f_body-slim-work.webp',
  './assets/looks-age/f_height-petite-daily.webp',
  './assets/looks-age/f_height-petite-date.webp',
  './assets/looks-age/f_height-petite-formal.webp',
  './assets/looks-age/f_height-petite-work.webp',
  './assets/looks-age/f_height-tall-daily.webp',
  './assets/looks-age/f_height-tall-date.webp',
  './assets/looks-age/f_height-tall-formal.webp',
  './assets/looks-age/f_height-tall-work.webp',
  './assets/looks-age/m_20s-daily.webp',
  './assets/looks-age/m_20s-formal.webp',
  './assets/looks-age/m_20s-work.webp',
  './assets/looks-age/m_30s-daily.webp',
  './assets/looks-age/m_30s-date.webp',
  './assets/looks-age/m_30s-formal.webp',
  './assets/looks-age/m_30s-work.webp',
  './assets/looks-age/m_40s-daily.webp',
  './assets/looks-age/m_40s-formal.webp',
  './assets/looks-age/m_40s-work.webp',
  './assets/looks-age/m_50s-daily.webp',
  './assets/looks-age/m_50s-date.webp',
  './assets/looks-age/m_50s-formal.webp',
  './assets/looks-age/m_50s-work.webp',
  './assets/looks-age/m_body-heavy-daily.webp',
  './assets/looks-age/m_body-heavy-date.webp',
  './assets/looks-age/m_body-heavy-formal.webp',
  './assets/looks-age/m_body-heavy-work.webp',
  './assets/looks-age/m_body-slim-daily.webp',
  './assets/looks-age/m_body-slim-date.webp',
  './assets/looks-age/m_body-slim-formal.webp',
  './assets/looks-age/m_body-slim-work.webp',
  './assets/looks-age/m_height-petite-daily.webp',
  './assets/looks-age/m_height-petite-date.webp',
  './assets/looks-age/m_height-petite-formal.webp',
  './assets/looks-age/m_height-petite-work.webp',
  './assets/looks-age/m_height-tall-daily.webp',
  './assets/looks-age/m_height-tall-date.webp',
  './assets/looks-age/m_height-tall-formal.webp',
  './assets/looks-age/m_height-tall-work.webp',
  './assets/looks-age/m_height-tall-work.jpg'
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
      .then((keys) => Promise.all(keys.filter((k) => k.indexOf('majorfit-') === 0 && k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

// 항상 네트워크에서 최신본을 먼저 받는 파일(캐시가 옛 버전을 붙잡지 못하게 함)
const NETWORK_FIRST = [/\/fitcode\/?$/, /\/index\.html$/, /\/data\/trends\.json$/, /\/data\/celebrities\.json$/, /\/data\/products\.json$/, /\/data\/products-ably\.json$/, /\/data\/products-temuali\.json$/, /\/config\.js$/];

self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return; // 외부 폰트 CDN 등은 그대로 통과

  const isNav = req.mode === 'navigate';
  const netFirst = isNav || NETWORK_FIRST.some((re) => re.test(url.pathname));

  if (netFirst) {
    // 페이지·데이터·설정: 네트워크 우선(no-store) → 성공 시 캐시 갱신, 실패 시 캐시로 대체
    e.respondWith(
      fetch(req, { cache: 'no-store' })
        .then((res) => {
          if (res && res.status === 200) {
            const copy = res.clone();
            const key = isNav ? './index.html' : req;
            caches.open(CACHE).then((c) => c.put(key, copy)).catch(() => {});
          }
          return res;
        })
        .catch(() =>
          caches.match(isNav ? './index.html' : req).then((hit) => hit || (isNav ? caches.match('./') : undefined))
        )
    );
    return;
  }

  // 정적 이미지·아이콘: 캐시 우선 + 백그라운드 갱신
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
