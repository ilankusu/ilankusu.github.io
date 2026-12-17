/* İlankuşu sitesi: kalan günleri canlı hesaplar, listeleri süzer, takvim ve paylaşım düğmelerini çalıştırır. */
(function () {
  'use strict';
  var GUN = 864e5;
  var simdi = new Date();
  var gunNo = function (d) { return Math.floor((d.getTime() + 3 * 3600 * 1000) / GUN); };
  var $ = function (s, el) { return (el || document).querySelector(s); };
  var $$ = function (s, el) { return Array.prototype.slice.call((el || document).querySelectorAll(s)); };
  var ayKisa = function (d) { return new Intl.DateTimeFormat('tr-TR', { timeZone: 'Europe/Istanbul', day: 'numeric', month: 'short' }).format(d); };
  var PILL = { acik: 'Başvuru açık', songunler: 'Son günler', songun: 'Bugün son gün', yakinda: 'Yakında', bitti: 'Süresi doldu', bekleniyor: 'Takvim bekleniyor' };

  function durum(basS, bitS) {
    var bas = basS ? new Date(basS) : null, bit = bitS ? new Date(bitS) : null;
    if (!bas && !bit) return { kod: 'bekleniyor', metin: 'Takvim açıklanmadı' };
    if (bas && simdi < bas) { var g0 = gunNo(bas) - gunNo(simdi); return { kod: 'yakinda', kalan: g0, metin: g0 <= 0 ? 'Bugün açılıyor' : g0 === 1 ? 'Yarın açılıyor' : g0 + ' gün sonra açılıyor' }; }
    if (bit && simdi > bit) return { kod: 'bitti', metin: 'Başvuru süresi doldu' };
    if (!bit) return { kod: 'acik', kalan: 99, metin: 'Başvuru açık' };
    var g = gunNo(bit) - gunNo(simdi);
    if (g <= 0) return { kod: 'songun', kalan: 0, metin: 'Bugün son gün' };
    if (g <= 3) return { kod: 'songunler', kalan: g, metin: g + ' gün kaldı' };
    return { kod: 'acik', kalan: g, metin: g + ' gün kaldı' };
  }
  var KODLAR = ['acik', 'songunler', 'songun', 'yakinda', 'bitti', 'bekleniyor'];
  function sinifAyarla(el, kod) { KODLAR.forEach(function (k) { el.classList.toggle(k, k === kod); }); }

  // Sayfa önbellekten ya da günler sonra açılsa bile kalan günler doğru görünsün
  function zamanlariTazele() {
    $$('[data-kip]').forEach(function (el) {
      var d = durum(el.getAttribute('data-bas'), el.getAttribute('data-bit'));
      var kip = el.getAttribute('data-kip');
      sinifAyarla(el, d.kod);
      if (kip === 'kalan') {
        var b = el.querySelector('b'), s = el.querySelector('small');
        if (b) b.textContent = d.metin;
        if (s) { var bas = el.getAttribute('data-bas'), bit = el.getAttribute('data-bit'); s.textContent = d.kod === 'yakinda' && bas ? 'Açılış ' + ayKisa(new Date(bas)) : bit ? 'Son gün ' + ayKisa(new Date(bit)) : ''; }
      } else if (kip === 'pill') el.textContent = PILL[d.kod];
      else if (kip === 'buyuk') el.textContent = d.metin;
    });
    // Süreç adımları
    var adimlar = $$('.surec li[data-t]'), siradaki = -1;
    adimlar.forEach(function (li, i) {
      var t = new Date(li.getAttribute('data-t'));
      var gecti = t < simdi && gunNo(t) !== gunNo(simdi);
      li.classList.toggle('gecti', gecti);
      if (!gecti && siradaki === -1) siradaki = i;
    });
    if (siradaki >= 0) adimlar[siradaki].classList.add('sirada');
    // Ana sayfa sayaçları
    var veri = $('#site-ozet');
    if (veri) {
      try {
        var liste = JSON.parse(veri.textContent), acik = 0, kadro = 0, hafta = 0, yakin = 0;
        liste.forEach(function (x) {
          var d = durum(x[0] || null, x[1] || null);
          if (d.kod === 'acik' || d.kod === 'songunler' || d.kod === 'songun') { acik++; kadro += x[2] || 0; if (d.kalan <= 7) hafta++; }
          else if (d.kod === 'yakinda') yakin++;
        });
        var h = $('[data-sayac="acik"]');
        if (h) h.innerHTML = acik ? 'Bugün kamuda <span class="sayi">' + acik.toLocaleString('tr-TR') + '</span> ilan açık.' : 'Bugün başvurusu açık ilan yok.';
        var o = $('[data-sayac="ozet"]');
        if (o) o.innerHTML = (kadro ? '<b>' + kadro.toLocaleString('tr-TR') + '</b> kadro için başvuru sürüyor' : 'Başvurular sürüyor') + (hafta ? '; <b>' + hafta + '</b> ilanın son günü bu hafta' : '') + (yakin ? '. <b>' + yakin + '</b> ilanın başvurusu yakında açılıyor' : '') + '.';
      } catch (e) { /* özet okunamazsa sayfadaki hazır metin kalır */ }
    }
  }

  var tostZaman;
  function tost(m) {
    var el = $('#tost');
    if (!el) { el = document.createElement('div'); el.id = 'tost'; el.className = 'tost'; el.setAttribute('role', 'status'); document.body.appendChild(el); }
    el.textContent = m; el.classList.add('goster'); clearTimeout(tostZaman);
    tostZaman = setTimeout(function () { el.classList.remove('goster'); }, 2600);
  }

  // İlan listesi süzgeci
  function ilanSuzgeci() {
    var form = $('#suzgec'); if (!form) return;
    var ara = $('#s-ara'), il = $('#s-il'), ogr = $('#s-ogr'), sonuc = $('#s-sonuc'), bos = $('#s-bos'), tur = '';
    function uygula() {
      var q = (ara.value || '').trim().toLocaleLowerCase('tr'), iv = il.value, ov = ogr.value, gorunen = 0;
      $$('.grup').forEach(function (g) {
        var say = 0;
        $$('.satir', g).forEach(function (s) {
          var iller = (s.getAttribute('data-iller') || '').split('|'), ogrs = (s.getAttribute('data-ogrenim') || '').split('|');
          var tamam = (!tur || s.getAttribute('data-tur') === tur) && (!q || s.getAttribute('data-ara').indexOf(q) !== -1) &&
            (!iv || (iv === '*' ? iller.indexOf('*') !== -1 : iller.indexOf(iv) !== -1 || iller.indexOf('*') !== -1)) && (!ov || !ogrs[0] || ogrs.indexOf(ov) !== -1);
          s.hidden = !tamam; if (tamam) say++;
        });
        g.hidden = !say; gorunen += say;
        var n = g.querySelector('h2 span'); if (n) n.textContent = say;
      });
      var filtreli = q || tur || iv || ov;
      sonuc.textContent = filtreli ? gorunen + ' ilan bulundu' : '';
      bos.hidden = gorunen > 0;
    }
    ara.addEventListener('input', uygula); il.addEventListener('change', uygula); ogr.addEventListener('change', uygula);
    $$('[data-tur]', form).forEach(function (b) {
      b.addEventListener('click', function () { tur = b.getAttribute('data-tur'); $$('[data-tur]', form).forEach(function (x) { x.setAttribute('aria-pressed', x === b); }); uygula(); });
    });
    var t = $('#s-temizle');
    if (t) t.addEventListener('click', function () { ara.value = ''; il.value = ''; ogr.value = ''; tur = ''; $$('[data-tur]', form).forEach(function (x) { x.setAttribute('aria-pressed', x.getAttribute('data-tur') === ''); }); uygula(); });
  }

  // Sertifika rehberi araması
  function belgeArama() {
    var ara = $('#b-ara'); if (!ara) return;
    ara.addEventListener('input', function () {
      var q = ara.value.trim().toLocaleLowerCase('tr'), top = 0;
      $$('.belge-grup').forEach(function (g) {
        var say = 0;
        $$('.belge', g).forEach(function (b) { var ok = !q || b.getAttribute('data-ara').indexOf(q) !== -1; b.hidden = !ok; if (ok) say++; });
        g.hidden = !say; top += say;
      });
      $('#b-sonuc').textContent = q ? top + ' belge bulundu' : '';
      $('#b-bos').hidden = top > 0;
    });
  }

  // Takvime ekle (.ics)
  function ics(ad, basS, bitS, url) {
    var p = function (n) { return String(n).padStart(2, '0'); };
    var utc = function (d) { return d.getUTCFullYear() + p(d.getUTCMonth() + 1) + p(d.getUTCDate()) + 'T' + p(d.getUTCHours()) + p(d.getUTCMinutes()) + '00Z'; };
    var temiz = function (s) { return String(s).replace(/[\\;,]/g, function (c) { return '\\' + c; }).replace(/\n/g, '\\n'); };
    var bit = new Date(bitS), satir = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//İlankuşu//TR', 'CALSCALE:GREGORIAN', 'METHOD:PUBLISH'];
    var olay = function (t, baslik, uid) {
      var bas = new Date(t.getTime() - 3600 * 1000);
      satir.push('BEGIN:VEVENT', 'UID:' + uid + '@ilankusu', 'DTSTAMP:' + utc(new Date()), 'DTSTART:' + utc(bas), 'DTEND:' + utc(t), 'SUMMARY:' + temiz(baslik), 'DESCRIPTION:' + temiz(ad + '\n' + url + '\nTarih ve şartlarda resmî ilan esastır.'), 'URL:' + url,
        'BEGIN:VALARM', 'TRIGGER:-P1D', 'ACTION:DISPLAY', 'DESCRIPTION:' + temiz(baslik), 'END:VALARM', 'END:VEVENT');
    };
    if (basS && new Date(basS) > simdi) olay(new Date(basS), 'Başvuru açılıyor: ' + ad, 'acilis-' + bit.getTime());
    olay(bit, 'Son başvuru: ' + ad, 'son-' + bit.getTime());
    satir.push('END:VCALENDAR');
    return satir.join('\r\n');
  }
  function ilanDugmeleri() {
    $$('[data-takvim]').forEach(function (b) {
      b.addEventListener('click', function () {
        var blob = new Blob([ics(b.getAttribute('data-ad'), b.getAttribute('data-bas'), b.getAttribute('data-bit'), b.getAttribute('data-url'))], { type: 'text/calendar' });
        var a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'kadrovar-son-basvuru.ics';
        document.body.appendChild(a); a.click(); setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
        tost('Takvim dosyası indirildi; açınca takvimine eklenir');
      });
    });
    $$('[data-paylas]').forEach(function (b) {
      b.addEventListener('click', function () {
        var url = b.getAttribute('data-url'), baslik = b.getAttribute('data-baslik');
        if (navigator.share) { navigator.share({ title: baslik, url: url }).catch(function () {}); return; }
        if (navigator.clipboard) navigator.clipboard.writeText(url).then(function () { tost('Bağlantı kopyalandı'); }, function () { tost(url); });
        else tost(url);
      });
    });
  }

  // Ana ekrana ekleme düğmesi (Android Chrome)
  function kurulum() {
    var dugme = $('#kur-dugme'); if (!dugme) return;
    var olay = null;
    window.addEventListener('beforeinstallprompt', function (e) { e.preventDefault(); olay = e; dugme.hidden = false; });
    dugme.addEventListener('click', function () { if (!olay) return; olay.prompt(); olay.userChoice.finally(function () { olay = null; dugme.hidden = true; }); });
    window.addEventListener('appinstalled', function () { dugme.hidden = true; tost('İlankuşu ana ekrana eklendi'); });
  }

  zamanlariTazele();
  ilanSuzgeci();
  belgeArama();
  ilanDugmeleri();
  kurulum();
  // Başka bir sitenin içinde (önizleme) açılmadıysa çevrimdışı çalışma için service worker'ı kaydet
  var gomulu = false; try { gomulu = window.self !== window.top; } catch (e) { gomulu = true; }
  if ('serviceWorker' in navigator && !gomulu && location.protocol === 'https:') {
    var kok = (document.querySelector('link[rel="manifest"]') || {}).getAttribute ? document.querySelector('link[rel="manifest"]').getAttribute('href').replace('manifest.json', '') : '';
    navigator.serviceWorker.register(kok + 'sw.js').catch(function () {});
  }
})();
