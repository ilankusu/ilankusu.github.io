// Veri denetimi: node tools/veri-denetim.mjs [data/ilanlar.json]
// Yayından önce ve her push'ta (GitHub Actions) çalışır. HATA varsa çıkış kodu 1 olur ve yayın durdurulmalıdır.
import { readFileSync } from 'node:fs';
const yol = process.argv[2] || 'data/ilanlar.json';
let d;
try { d = JSON.parse(readFileSync(yol, 'utf8')); } catch (e) { console.error('HATA: ' + yol + ' geçerli JSON değil: ' + e.message); process.exit(1); }
const hatalar = [], uyarilar = [];
const simdi = Date.now(), GUN = 864e5;
const gunNo = ms => Math.floor((ms + 3 * 3600e3) / GUN);
const ZORUNLU = ['id', 'kurum', 'baslik', 'tur', 'ogrenim', 'iller', 'basvuru', 'resmi', 'eklenme'];
const OGRENIM = new Set(['ortaogretim', 'onlisans', 'lisans', 'yukseklisans', 'doktora']);
if (!Array.isArray(d.ilanlar)) { console.error('HATA: ilanlar dizisi yok'); process.exit(1); }
const m = d.meta || {};
if (!m.sonKontrol || isNaN(new Date(m.sonKontrol))) hatalar.push('meta.sonKontrol eksik ya da geçersiz');
else if (new Date(m.sonKontrol) - simdi > 2 * 3600e3) hatalar.push('meta.sonKontrol gelecekte: ' + m.sonKontrol);
for (const il of d.ilanlar) {
  const id = il.id || '(kimliksiz)';
  for (const k of ZORUNLU) if (il[k] == null || il[k] === '') hatalar.push(id + ': ' + k + ' alanı boş');
  if (/işçi|ajans personeli|iş kanunu|proje bazlı/i.test(il.statu || '') || il.tur === 'isci') hatalar.push(id + ': kapsam dışı (yalnız memur ve sözleşmeli personel)');
  for (const o of il.ogrenim || []) if (!OGRENIM.has(o)) hatalar.push(id + ': bilinmeyen öğrenim düzeyi ' + o);
  const b = il.basvuru || {};
  if (b.baslangic && b.bitis && new Date(b.bitis) < new Date(b.baslangic)) hatalar.push(id + ': başvuru bitişi başlangıçtan önce');
  if (b.bitis && gunNo(simdi) - gunNo(Date.parse(b.bitis)) > 10 && !il.surecDevam) hatalar.push(id + ': başvurusu 10 günden önce bitti; silinmeli ya da "surecDevam": true işaretlenmeli');
  for (const k of (il.yas && il.yas.kurallar) || []) {
    if (/pozisyon|kadro|unvan/i.test(k.metin || '') && !k.kapsam && k.ogrenim !== '*') uyarilar.push(id + ': yaş kuralı belirli pozisyonlar için ama "kapsam" alanı yok (tüm adaylara uygulanır)');
    const m = /(\d{2}) yaş/.exec(k.metin || (il.yas.aciklama || ''));
    if (m && k.enErken && b.bitis) { const fark = (new Date(b.bitis) - new Date(k.enErken)) / (365.25 * GUN); if (Math.abs(fark - +m[1]) > 1.05) uyarilar.push(id + ': yaş kuralı (' + m[1] + ' yaş) ile enErken (' + k.enErken + ') tutarsız görünüyor'); }
  }
  if (!il.yas || (!(il.yas.kurallar || []).length && !String(il.yas.aciklama || '').trim())) uyarilar.push(id + ': yaş bilgisi yok (sınır yoksa yas.aciklama ile belirt)');
  if (b.bitis && new Date(b.bitis) > simdi && il.resmi && il.resmi.kontrol && simdi - new Date(il.resmi.kontrol) > 14 * GUN) uyarilar.push(id + ': açık ilan 14 günden uzun süredir resmî metinle yeniden karşılaştırılmadı');
  // Uygunluk motorunun yanlışlıkla "uygun" demesini önleyen kurallar (yalnız açık ilanlar)
  if (!b.bitis || new Date(b.bitis) >= simdi) {
    const metin = [].concat(il.sartlar || [], il.dagilim || [], il.bolumAciklama || '', (il.kpss || {}).aciklama || '', (il.yas || {}).aciklama || '').join(' • ').toLocaleLowerCase('tr');
    const kisaE = new Set((il.kisa || []).map(k => k.e));
    const kurallar = (il.yas && il.yas.kurallar) || [];
    if (/(yalnız|yalnızca|sadece)\s+(erkek|kadın)/.test(metin) && !il.cinsiyet && !il.cinsiyetDuzey && !kisaE.has('Şart')) hatalar.push(id + ': metinde tek cinsiyet şartı var ama "cinsiyet"/"cinsiyetDuzey" alanı ya da kisa "Şart" satırı yok');
    const yasM = metin.match(/(\d{2})\s*'?\s*[a-zçğıöşü]{0,3}\s*yaş(ın[ıi])?\s*(doldurmamış|bitirmemiş|gün almamış|geçmemiş|büyük olmamak)/);
    const dogM = /\d{2}[.\/]\d{2}[.\/]\d{4}[^•]{0,40}doğ/.test(metin);
    if (((yasM && +yasM[1] > 18) || dogM) && !kurallar.length && !(il.yas && il.yas.metinde)) hatalar.push(id + ': metinde yaş/doğum tarihi şartı var ama yas.kurallar boş (Gazi hatası); kural ekle ya da pozisyona göreyse "yas.metinde": true yaz');
    for (const k of kurallar) {
      if (!k.ogrenim) hatalar.push(id + ': yaş kuralında "ogrenim" yok (kural hiç uygulanmaz)');
      else if (k.ogrenim !== '*' && !(il.ogrenim || []).includes(k.ogrenim)) hatalar.push(id + ': yaş kuralının öğrenim düzeyi (' + k.ogrenim + ') ilanın öğrenim listesinde yok');
      if (!k.enErken && !k.enGec) hatalar.push(id + ': yaş kuralında enErken/enGec yok');
      for (const t of [k.enErken, k.enGec]) if (t && !/^\d{4}-\d{2}-\d{2}$/.test(t)) hatalar.push(id + ': yaş kuralı tarihi YYYY-AA-GG biçiminde değil: ' + t);
    }
    const kp = il.kpss || {};
    if (kp.gerekli === true && /en az\s*\d+|asgari[^.•]{0,25}\d{2}/.test(String(kp.aciklama || '').toLocaleLowerCase('tr')) && kp.taban == null && !kp.tabanlar) hatalar.push(id + ': KPSS asgari puanı metinde var ama kpss.taban/tabanlar boş');
    if (kp.gerekli === true && !(kp.puanTurleri || []).length) uyarilar.push(id + ': KPSS gerekli ama puanTurleri boş');
    if (Array.isArray(il.bolumTags) && !il.bolumTags.length && !il.bolumSerbest && il.bolumAciklama && !/herhangi|her bölüm|tüm bölüm|bütün bölüm|bölüm şartı (yok|aranmaz)|bölüm ayrımı|fark etmez/.test(il.bolumAciklama.toLocaleLowerCase('tr'))) uyarilar.push(id + ': bolumTags boş ama bölüm açıklaması belirli bölüm istiyor olabilir (uygulama "Kontrol et" gösterir); mümkünse etiket gir ya da "bolumSerbest": true yaz');
    if (/ehliyet|sürücü belgesi/.test(metin) && !il.belgeler && !kisaE.has('Belge') && !kisaE.has('Ehliyet')) uyarilar.push(id + ': ehliyet şartı metinde var ama "belgeler" alanı yok');
  }
}
uyarilar.forEach(u => console.log('UYARI: ' + u));
hatalar.forEach(h => console.error('HATA: ' + h));
console.log(`Veri denetimi: ${d.ilanlar.length} ilan, ${hatalar.length} hata, ${uyarilar.length} uyarı.`);
process.exit(hatalar.length ? 1 : 0);
