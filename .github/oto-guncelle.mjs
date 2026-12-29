// İlankuşu günlük otomatik güncelleme (GitHub Actions'ta çalışır).
// Kariyer Kapısı ilan listesini data/canli.json'a, ÖSYM (KPSS) ve MSB personel temin duyurularını data/duyurular.json'a yazar.
// Ayrıntılı ilan kayıtları (data/ilanlar.json) burada DEĞİŞTİRİLMEZ; onları resmî metni okuyarak elle ekliyoruz.
import { readFile, writeFile } from 'node:fs/promises';

const UA = 'Mozilla/5.0 (compatible; IlanKusuBot/1.0; +https://ilankusu.com)';
const simdi = new Date().toISOString();
const oku = async (yol, varsayilan) => { try { return JSON.parse(await readFile(yol, 'utf8')); } catch { return varsayilan; } };
const yaz = (yol, veri) => writeFile(yol, JSON.stringify(veri, null, 1) + '\n');
const metin = s => String(s || '').replace(/<[^>]+>/g, ' ').replace(/&#x([0-9a-f]+);/gi, (m, h) => String.fromCodePoint(parseInt(h, 16))).replace(/&#(\d+);/g, (m, d) => String.fromCodePoint(+d)).replace(/&nbsp;/g, ' ').replace(/&amp;/g, '&').replace(/&#39;|&#x27;/g, "'").replace(/&quot;/g, '"').replace(/\s+/g, ' ').trim();
const rapor = [];

// 1) Kariyer Kapısı
try {
  const r = await fetch('https://api.kariyerkapisi.gov.tr/api/ilan/SearchIlanPublic', {
    method: 'POST', headers: { 'Content-Type': 'application/json', 'User-Agent': UA, Origin: 'https://kariyerkapisi.gov.tr', Referer: 'https://kariyerkapisi.gov.tr/isealim' },
    body: JSON.stringify({ krM_ID: 0, searchText: '', il: '0', ilanTuru: '0' }), signal: AbortSignal.timeout(30000)
  });
  if (!r.ok) throw new Error('HTTP ' + r.status);
  const j = await r.json();
  const arr = Array.isArray(j) ? j : (j.data || j.result || Object.values(j).find(Array.isArray) || []);
  const ilanlar = arr.map(x => ({ guid: x.guid, kurumAdi: x.kurumAdi, ilanBaslik: x.ilanBaslik, basTarih: x.basTarih, bitTarih: x.bitTarih, onayDate: x.onayDate })).filter(x => x.guid);
  if (!ilanlar.length) throw new Error('boş liste');
  const onceki = await oku('data/canli.json', null);
  if (!onceki || JSON.stringify(onceki.ilanlar) !== JSON.stringify(ilanlar)) await yaz('data/canli.json', { zaman: simdi, kaynak: 'Kariyer Kapısı', ilanlar });
  rapor.push('Kariyer Kapısı: ' + ilanlar.length + ' ilan');
} catch (e) { rapor.push('Kariyer Kapısı alınamadı: ' + e.message + (e.cause ? ' (' + (e.cause.code || '') + ' ' + (e.cause.message || '') + ')' : '')); }

// 2) ÖSYM ve MSB duyuruları
const eski = await oku('data/duyurular.json', { ogeler: [] });
const ilkGorulme = new Map((eski.ogeler || []).map(x => [x.url, x.ilk]));
const ogeler = [];
const ekle = (kaynak, baslik, url) => { baslik = metin(baslik); if (!baslik || !url || ogeler.some(o => o.url === url)) return; ogeler.push({ kaynak, baslik, url, ilk: ilkGorulme.get(url) || simdi }); };
async function sayfa(url) {
  const r = await fetch(url, { headers: { 'User-Agent': UA, 'Accept-Language': 'tr-TR,tr;q=0.9' }, redirect: 'follow', signal: AbortSignal.timeout(30000) });
  if (!r.ok) throw new Error('HTTP ' + r.status);
  return r.text();
}
try {
  const h = await sayfa('https://www.osym.gov.tr/Home/KarsilamaSonrasiIndex');
  for (const m of h.matchAll(/<a[^>]+href="([^"]+)"[^>]*>([\s\S]*?)<\/a>/gi)) {
    const t = metin(m[2]);
    if (t.length > 20 && /\bE?KPSS\b/i.test(t) && !/kullanıcı kılavuzu|sınav merkez/i.test(t))
      ekle('ÖSYM', t, new URL(m[1], 'https://www.osym.gov.tr/').href);
  }
  if (!ogeler.some(o => o.kaynak === 'ÖSYM')) throw new Error('Duyuru bağlantısı doğrulanamadı; önceki kayıtlar korunuyor');
  rapor.push('ÖSYM: ' + ogeler.filter(o => o.kaynak === 'ÖSYM').length + ' KPSS duyurusu');
} catch (e) { rapor.push('ÖSYM alınamadı: ' + e.message); for (const o of eski.ogeler || []) if (o.kaynak === 'ÖSYM') ogeler.push(o); }
try {
  const h = await sayfa('https://personeltemin.msb.gov.tr/');
  for (const m of h.matchAll(/<a[^>]+href="([^"]+)"[^>]*>([\s\S]*?)<\/a>/gi)) {
    const t = metin(m[2]);
    if (t.length > 25 && /TEMİN|ALIM|İLAN|ÇAĞRI|SONUÇ/i.test(t) && /\d{4}|TEMİN/i.test(t)) ekle('MSB', t, new URL(m[1], 'https://personeltemin.msb.gov.tr/').href);
  }
  if (!ogeler.some(o => o.kaynak === 'MSB')) throw new Error('Duyuru bağlantısı doğrulanamadı; önceki kayıtlar korunuyor');
  rapor.push('MSB: ' + ogeler.filter(o => o.kaynak === 'MSB').length + ' duyuru');
} catch (e) { rapor.push('MSB alınamadı: ' + e.message + (e.cause ? ' (' + (e.cause.code || '') + ' ' + (e.cause.message || '') + ')' : '')); for (const o of eski.ogeler || []) if (o.kaynak === 'MSB') ogeler.push(o); }
// Kurumların resmî duyuru sayfalarından yalnız sonuç/evrak/sınav ilanlarını al.
// İlk taramada eski duyurulara bildirim gönderme; kaynak hatasında geçmişi koru.
const kurumlar = [
  ['Adalet Bakanlığı','https://pgm.adalet.gov.tr/'],
  ['Gençlik ve Spor Bakanlığı','https://pgm.gsb.gov.tr/'],
  ['Kıyı Emniyeti','https://www.kiyiemniyeti.gov.tr/haberler_duyurular'],
  ['Sağlık Bakanlığı','https://yhgm.saglik.gov.tr/'],
  ['Tarım ve Orman Bakanlığı','https://www.tarimorman.gov.tr/']
];
await Promise.all(kurumlar.map(async ([ad, adres])=>{
  try {
    const h=await sayfa(adres), host=new URL(adres).hostname;
    const bulunan=[];
    for(const m of h.matchAll(/<a[^>]+href=["']([^"']+)["'][^>]*>([\s\S]*?)<\/a>/gi)){
      const t=metin(m[2]), u=new URL(m[1],adres);
      const norm=t.toLocaleLowerCase('tr-TR');
      if(t.length<24||u.protocol!=='https:'||u.hostname!==host||u.href===adres||u.pathname==='/'||
         !/(personel|işçi|aday|memur|sözleşmeli|kpss|atama|mülakat|sınav)/i.test(norm)||
         !/(sonuç|evrak|belge teslim|çağrı|mülakat|sözlü sınav|kura|itiraz|atama)/i.test(norm)||
         /(kurum içi|nakil|yer değiştirme|ihale)/i.test(norm))continue;
      u.hash='';
      if(!bulunan.some(x=>x.url===u.href))bulunan.push({baslik:t,url:u.href});
    }
    if(!bulunan.length)throw Error('Duyuru bağlantısı doğrulanamadı');
    const once=(eski.ogeler||[]).some(o=>o.kaynak===ad);
    for(const o of bulunan.slice(0,40)){
      ekle(ad,o.baslik,o.url);
      if(!once){const x=ogeler.find(x=>x.url===o.url&&x.kaynak===ad);if(x)x.ilk='2000-01-01T00:00:00Z';}
    }
    rapor.push(ad+': '+bulunan.length+' süreç duyurusu');
  }catch(e){rapor.push(ad+' alınamadı: '+e.message);for(const o of eski.ogeler||[])if(o.kaynak===ad&&!ogeler.some(x=>x.url===o.url))ogeler.push(o);}
}));
// Doğrudan resmî bağlantılar kullanılır; kurum adı benzerliği tek başına kişisel
// başvuru sonucuyla eşleştirilmez.

// İlk kez kurulurken eski duyuruları "yeni" saymamak için ilk görülme tarihini geçmişe çek
if (!(eski.ogeler || []).length) for (const o of ogeler) o.ilk = '2000-01-01T00:00:00Z';
const imza = l => JSON.stringify((l || []).map(o => o.url + '|' + o.baslik).sort());
const degisti = imza(ogeler) !== imza(eski.ogeler);
if (degisti || !eski.zaman) await yaz('data/duyurular.json', { zaman: simdi, ogeler });

// ÖSYM'nin resmî sonuç duyurularını yalnız tam dönem kodu taşıyan tek kayıtla eşleştir.
// Sadece doğrulanmış yayımlanma günü ve resmî detay bağlantısı varsa süreç kaydı üret.
const aylar=['ocak','şubat','mart','nisan','mayıs','haziran','temmuz','ağustos','eylül','ekim','kasım','aralık'];
const donem = t => {const m=String(t||'').match(/\b(E?KPSS)[\s-]*(20\d{2})\/(\d{1,2})\b/i);return m?m[1].toUpperCase()+'-'+m[2]+'-'+Number(m[3]):null;};
function duyuruGunu(h){
  const t=metin(h).toLocaleLowerCase('tr-TR');
  const m=t.match(/\bduyuru\s*[\s(:–-]*(\d{1,2})\s+(ocak|şubat|mart|nisan|mayıs|haziran|temmuz|ağustos|eylül|ekim|kasım|aralık)\s+(20\d{2})\b/);
  if(!m)return null;
  const d=m[3]+'-'+String(aylar.indexOf(m[2])+1).padStart(2,'0')+'-'+m[1].padStart(2,'0')+'T00:00:00+03:00';
  const age=Date.now()-Date.parse(d);
  return Number.isFinite(age)&&age>=0&&age<=3*86400000?d:null;
}
try{
  const oncekiSonuclar=await oku('data/sonuclar.json',{ogeler:[]});
  const ilanVerisi=await oku('data/ilanlar.json',{ilanlar:[]});
  const sonuclar=Array.isArray(oncekiSonuclar.ogeler)?oncekiSonuclar.ogeler.slice():[];
  let yeni=0;
  for(const o of ogeler.filter(o=>o.kaynak==='ÖSYM')){
    const kod=donem(o.baslik), t=o.baslik.toLocaleLowerCase('tr-TR');
    if(!kod||!t.includes('yerleştirme sonuçları açıklandı')||sonuclar.some(x=>donem(x.baslik)===kod&&x.tur==='sonuc'))continue;
    const u=new URL(o.url);if(u.protocol!=='https:'||!['osym.gov.tr','www.osym.gov.tr'].includes(u.hostname))continue;
    const aday=(ilanVerisi.ilanlar||[]).filter(i=>donem(i.baslik)===kod&&(/sağlık bakanlığı/.test(t)?/^sağlık bakanlığı$/i.test(i.kurum):/^ÖSYM merkezi yerleştirme$/i.test(i.kurum)));
    if(aday.length!==1||!(/^[a-z0-9-]{1,90}$/.test(aday[0].id)))continue;
    const h=await sayfa(u.href), tarih=duyuruGunu(h);
    if(!tarih)continue;
    const detail=metin(h).toLocaleLowerCase('tr-TR');if(!detail.includes('yerleştirme sonuçları açıklandı'))continue;
    sonuclar.push({id:kod.toLowerCase()+'-sonuc',ilanId:aday[0].id,tur:'sonuc',kurum:'ÖSYM',baslik:o.baslik,tarih,url:u.href,sonucUrl:'https://sonuc.osym.gov.tr/',detay:'Yerleştirme sonucu kişiye özeldir. Yalnız resmî ÖSYM ekranından doğrulayın.'});
    yeni++;
  }
  if(yeni)await yaz('data/sonuclar.json',{...oncekiSonuclar,ogeler:sonuclar});
  rapor.push('Doğrulanmış yeni ÖSYM süreç eşleşmesi: '+yeni);
}catch(e){rapor.push('ÖSYM süreç eşleşmesi alınamadı: '+e.message);}

console.log(rapor.join('\n'));
if (rapor.length && rapor.filter(x=>!x.startsWith('Doğrulanmış yeni ÖSYM süreç eşleşmesi:')).every(x => x.includes('alınamadı:'))) process.exitCode = 1;
