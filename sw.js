/* İlankuşu service worker (site sürümü)
   - Uygulama (uygulama.html) önbellekten hemen açılır, arkada güncellenir.
   - Site sayfaları (ana sayfa, ilan sayfaları) önce internetten gelir; bağlantı yoksa son kaydedilen kopya gösterilir.
     Hiç açılmamış bir ilan sayfası çevrimdışı istenirse uygulamadaki ilana yönlendirilir.
   - İlan verisi her zaman önce internetten çekilir.
   Site dosyaları değişince SURUM'u güncelle. */
const SURUM = 'ilankusu-site-2026-12-29-v46';
const KABUK = [
  './',
  './uygulama.html',
  './manifest.json',
  './site.css',
  './site.js',
  './icons/icon-192.png',
  './icons/icon-512.png',
  './icons/icon-maskable-512.png',
  './icons/apple-touch-icon.png',
  './icons/favicon-32.png',
  './data/ilanlar.json',
  './data/duyurular.json',
  './data/sonuclar.json',
  './data/diger-ilanlar.json',
  './data/kadrolar.json',
  './data/nitelik-kodlari.json',
  './data/merkezi-kadrolar.json',
  './data/sertifika-rehberi.json'
];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(SURUM).then(c => c.addAll(KABUK)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys()
    .then(anahtarlar => Promise.all(anahtarlar.filter(k => k !== SURUM).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

const sorgusuz = istek => { const u = new URL(istek.url); return u.origin + u.pathname; };
const agdanKaydet = (c, istek, anahtar) => fetch(istek).then(yanit => {
  if (yanit && yanit.ok && yanit.type === 'basic') c.put(anahtar || istek, yanit.clone());
  return yanit;
});

self.addEventListener('fetch', e => {
  const istek = e.request;
  if (istek.method !== 'GET') return;
  const url = new URL(istek.url);

  if (url.origin === self.location.origin) {
    // Son tarama saati: her zaman canlı ağdan al, önbelleğe alma
    if (url.pathname.endsWith('/data/son-tarama.json')) {
      e.respondWith(fetch(istek, { cache: 'no-store' }).catch(() => Response.error()));
      return;
    }
    // İlan verisi: önce ağ
    if (url.pathname.indexOf('/data/') !== -1) {
      e.respondWith(caches.open(SURUM).then(c => agdanKaydet(c, istek, sorgusuz(istek)).catch(() => c.match(sorgusuz(istek)).then(r => r || Response.error()))));
      return;
    }
    // Uygulama: önce ağ (her zaman en güncel sürüm), çevrimdışıysa önbellek
    if (url.pathname === '/' || /\/(index|uygulama)(\.html)?$/.test(url.pathname)) {
      e.respondWith(caches.open(SURUM).then(c => agdanKaydet(c, istek, sorgusuz(istek)).catch(() => c.match(istek, { ignoreSearch: true }).then(r => r || Response.error()))));
      return;
    }
    // Site sayfaları: önce ağ, olmazsa kayıtlı kopya
    if (istek.mode === 'navigate') {
      e.respondWith(caches.open(SURUM).then(c => agdanKaydet(c, istek).catch(() => c.match(istek, { ignoreSearch: true }).then(r => {
        if (r) return r;
        const ilan = url.pathname.match(/\/ilan\/([a-z0-9-]+)\.html$/);
        const kok = new URL('./', self.registration.scope).href;
        return Response.redirect(kok + 'uygulama.html' + (ilan ? '#ilan-' + ilan[1] : ''), 302);
      }))));
      return;
    }
    // Diğer dosyalar: önbellekten ver, arkada yenile
    e.respondWith(caches.open(SURUM).then(c => c.match(istek, { ignoreSearch: true }).then(onbellek => {
      const ag = agdanKaydet(c, istek).catch(() => onbellek || Response.error());
      return onbellek || ag;
    })));
    return;
  }

  // Yazı tipleri
  if (url.hostname === 'fonts.googleapis.com' || url.hostname === 'fonts.gstatic.com') {
    e.respondWith(caches.open(SURUM).then(c => c.match(istek).then(onbellek => onbellek || fetch(istek).then(yanit => {
      if (yanit && (yanit.ok || yanit.type === 'opaque')) c.put(istek, yanit.clone());
      return yanit;
    }))));
  }
});
