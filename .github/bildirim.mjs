// Yeni eklenen ilanlar için OneSignal üzerinden telefon bildirimi gönderir.
import { execSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
// İkinci güvenlik katmanı: bakım push'unda workflow koşulu yanlışlıkla
// atlanırsa bile üretim bildirimine erişilmez.
if (process.env.GITHUB_EVENT_NAME === 'push') {
  try {
    const event = JSON.parse(readFileSync(process.env.GITHUB_EVENT_PATH, 'utf8'));
    const message = event.head_commit?.message;
    if (typeof message !== 'string') throw new Error('head commit yok');
    if (message.toLowerCase().includes('[no-notify]')) {
      console.log('Bakım push: bildirim atlandı.');
      process.exit(0);
    }
  } catch (e) {
    console.error('Push bilgisi doğrulanamadı; bildirim atlandı.');
    process.exit(1);
  }
}
const APP_ID = '3585a908-ea11-4c29-809e-ee6643dfc968';
const KEY = process.env.ONESIGNAL_API_KEY;
// Alan adı değişirse depo ayarlarında SITE_URL değişkeni (Settings → Variables) tanımlanır.
const SITE = (process.env.SITE_URL || 'https://ilankusu.com').replace(/\/?$/, '/');
if (!KEY) { console.error("ONESIGNAL_API_KEY missing."); process.exit(1); }

const slug = t => String(t || '').toLocaleLowerCase('tr').replace(/ç/g, 'c').replace(/ğ/g, 'g').replace(/ı/g, 'i').replace(/ö/g, 'o').replace(/ş/g, 's').replace(/ü/g, 'u').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
// Abonelerin anonim etiketleri: duzey (ortaogretim/onlisans/lisans/hepsi) ve il (il adı kısaltması ya da 'tum').
// Etiketi olmayanlar (eski aboneler) ve 'hepsi'/'tum' seçenler her ilanı alır.
function hedefFiltre(il) {
  // Lisans mezunu önlisans/ortaöğretim ilanlarına, önlisans mezunu ortaöğretim ilanlarına da başvurabildiği için
  // üst düzeydekilere de bildirim gider; ancak yalnızca ilan bunu açıkça kabul ediyorsa ("ustDuzeyKabul": true).
  // Varsayılan: bildirim yalnız ilanın ogrenim listesindeki düzeylere gider (uygulamadaki uygunluk değerlendirmesiyle aynı).
  const SIRA = ['ortaogretim', 'onlisans', 'lisans'];
  const duzeyler = new Set(il.ogrenim || []);
  if (il.ustDuzeyKabul === true) {
    const enAlt = Math.min(...[...duzeyler].map(d => SIRA.indexOf(d)).filter(i => i >= 0));
    if (isFinite(enAlt)) SIRA.slice(enAlt).forEach(d => duzeyler.add(d));
  }
  const D = [...duzeyler].map(v => ({ field: 'tag', key: 'duzey', relation: '=', value: v }))
    .concat([{ field: 'tag', key: 'duzey', relation: '=', value: 'hepsi' }, { field: 'tag', key: 'duzey', relation: 'not_exists' }]);
  const iller = (il.iller || []).filter(x => x && x !== '*');
  const tumTurkiye = !iller.length || (il.iller || []).includes('*') || iller.length > 12;
  const I = tumTurkiye ? [null] : iller.map(x => ({ field: 'tag', key: 'il', relation: '=', value: slug(x) }))
    .concat([{ field: 'tag', key: 'il', relation: '=', value: 'tum' }, { field: 'tag', key: 'il', relation: 'not_exists' }]);
  const kur = Iler => { const f = []; for (const d of D) for (const i of Iler) { if (f.length) f.push({ operator: 'OR' }); f.push(d); if (i) f.push(i); } return f; };
  // OneSignal tek bildirimde en fazla 200 filtre öğesi kabul eder; aşılırsa yalnız düzeye göre hedeflenir.
  const f = kur(I);
  return f.length <= 190 ? f : kur([null]);
}
async function gonder(baslik, metin, url, filtre, testSubscription) {
  const r = await fetch('https://api.onesignal.com/notifications?c=push', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json; charset=utf-8', Authorization: 'Key ' + KEY },
    body: JSON.stringify({
      app_id: APP_ID, target_channel: 'push', ...(testSubscription ? { include_subscription_ids: [testSubscription] } : filtre ? { filters: filtre } : { included_segments: ['Total Subscriptions'] }),
      headings: { en: baslik, tr: baslik }, contents: { en: metin, tr: metin },
      url, chrome_web_icon: SITE + 'icons/icon-192.png', chrome_web_badge: SITE + 'icons/favicon-32.png'
    })
  });
  const result = await r.json().catch(() => ({})); console.log("OneSignal HTTP", r.status, "accepted:", Boolean(result.id));
  if (!r.ok || (testSubscription && !result.id)) process.exitCode = 1;
}

if (process.env.GITHUB_EVENT_NAME === 'workflow_dispatch') {
  if (process.env.TEST === 'kontrol') {
    const r = await fetch('https://api.onesignal.com/notifications?app_id=' + APP_ID + '&limit=1', {headers:{Authorization:'Key '+KEY}});
    console.log('OneSignal read-only API check: HTTP',r.status);
    process.exit(r.ok ? 0 : 1);
  }
  const target = process.env.TEST_SUBSCRIPTION_ID || '';
  if (process.env.TEST !== 'evet' || !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(target)) {
    console.error('A valid test subscription UUID is required. No broadcast.');
    process.exit(1);
  }
  await gonder('Ilan Kusu', 'Test bildirimi: bildirimler calisiyor.', SITE, null, target);
  process.exit(process.exitCode || 0);
}
if (process.env.TEST) {
  console.error('Manual test mode requires workflow_dispatch.');
  process.exit(1);
}

const oku = s => { const d = JSON.parse(s.replace(/^\uFEFF/, '')); if (!Array.isArray(d.ilanlar)) throw new Error('ilanlar dizisi yok'); return d.ilanlar; };
const simdi = oku(readFileSync('data/ilanlar.json', 'utf8'));
let once = [];
// Tek push'ta birden çok commit gelebilir: push'tan önceki duruma (BEFORE) göre karşılaştır, yoksa bir önceki commit'e.
const ONCE = /^[0-9a-f]{40}$/.test(process.env.BEFORE || '') && !/^0+$/.test(process.env.BEFORE) ? process.env.BEFORE : 'HEAD~1';
try { once = oku(execSync('git show ' + ONCE + ':data/ilanlar.json', { encoding: 'utf8', maxBuffer: 64 << 20 })); } catch (e) { console.log('Önceki sürüm yok; bildirim atlanıyor.'); process.exit(0); }
const eski = new Set(once.map(i => i.id));
const yeni = simdi.filter(i => !eski.has(i.id));
console.log('Yeni ilan:', yeni.map(i => i.id).join(', ') || 'yok');
if (!yeni.length) process.exit(0);
const tarih = s => { try { return new Date(s).toLocaleDateString('tr-TR', { day: 'numeric', month: 'long', timeZone: 'Europe/Istanbul' }); } catch (e) { return ''; } };
if (yeni.length <= 3) {
  for (const i of yeni) {
    const son = i.basvuru && i.basvuru.bitis ? ' · Son başvuru ' + tarih(i.basvuru.bitis) : '';
    await gonder('Yeni ilan: ' + (i.kurumKisa || i.kurum), (i.kadroSayisi ? i.kadroSayisi + ' kişi · ' : '') + i.baslik + son, SITE + '#ilan-' + i.id, hedefFiltre(i));
  }
} else {
  await gonder(yeni.length + ' yeni kamu ilanı', yeni.slice(0, 4).map(i => i.kurumKisa || i.kurum).join(', ') + (yeni.length > 4 ? ' ve diğerleri' : ''), SITE);
}
