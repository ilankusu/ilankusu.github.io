import fs from 'node:fs';
import assert from 'node:assert/strict';
import vm from 'node:vm';
const h=fs.readFileSync('index.html','utf8');
assert.equal(h,fs.readFileSync('uygulama.html','utf8'),'Web/PWA eşitliği');
const script=[...h.matchAll(/<script(?![^>]*src)[^>]*>([\s\S]*?)<\/script>/g)];
script.forEach(m=>new vm.Script(m[1]));
const merkez=h.slice(h.indexOf('  // İlankuşu kariyer merkezi.'),h.indexOf('  function gunlukRaporHtml'));
const code=h.slice(h.indexOf('  const ASISTAN_KAYIT'),h.indexOf('  function basvuruAsamaHtml'))+merkez;
const stageCode=h.slice(h.indexOf('  const BASVURU_ASAMALARI'),h.indexOf('  // Asistan:'));
const map=new Map(), first={id:'ornek',baslik:'Örnek ilan',kurum:'Örnek kurum',basvuru:{bitis:'2026-12-30T23:59:00+03:00'},resmiLink:'https://www.osym.gov.tr/'};
const el={innerHTML:'',querySelector:()=>null,querySelectorAll:()=>[]};const form={};const st={ilanlar:[first],sonuclar:JSON.parse(fs.readFileSync('data/sonuclar.json','utf8')).ogeler,surecBilgi:JSON.parse(fs.readFileSync('data/surec-bilgi.json','utf8')).ogeler,sonSekme:'asistan'};
const ctx=vm.createContext({S:st,URL,Date,durum:i=>({sira:1,metin:"Açık"}),localStorage:{getItem:k=>map.get(k),setItem:(k,v)=>map.set(k,v)},depoOku:k=>JSON.parse(map.get(k)||'null'),depoYaz:(k,v)=>map.set(k,JSON.stringify(v)),kova:()=>({favoriler:{}}),aktifProfil:()=>null,esc:x=>String(x).replace(/[<>&"]/g,''),sureIcinde:()=>true,$:s=>s==='#asistan-ic'?el:s==='#as-manuel'?form:null,osHazir:null,bildirimTercih:()=>({telefon:false}),Notification:{permission:'denied'}});
vm.runInContext(stageCode+code+'\n asistanDurum("ornek","basvurdum"); asistanCiz();',ctx);
assert.match(el.innerHTML,/Örnek ilan/);
st.ilanlar=[];
vm.runInContext('asistanCiz()',ctx);
assert.match(el.innerHTML,/Örnek ilan/,'İlan kalksa da kayıt kalır');
assert.match(el.innerHTML,/KPSS-2026\/2/);
assert.match(el.innerHTML,/8 Ocak 2027/,'Kurum özel evrak son tarihi gösterilir');
assert.equal(vm.runInContext('asistanOlaylar().find(o=>o.id==="kpss-2026-2-ticaret-evrak-20261229").bildirim',ctx),false);
assert.ok(!st.sonuclar.some(o=>o.id==='kpss-2026-2-ticaret-evrak-20261229'),'Kamu duyurusu gönderici kataloğuna girmez');
// A future verified process deadline stays visible even when publication is >10 days old.
assert.equal(vm.runInContext('asistanGuncel({tarih:"2026-12-25",gecerliSon:"2027-01-14"})',ctx),true);
const choose=vm.runInNewContext('('+h.match(/const asistanGuncel=(.*);/)[1]+')',{sureIcinde:t=>t==='2027-01-14'});
assert.equal(choose({tarih:'2026-12-25',gecerliSon:'2027-01-14'}),true);
assert.equal(choose({tarih:'2026-12-25'}),false);
assert.match(h,/tRes=res\.filter\(o=>o\.bildirim!==false/,'Yalnız kamu duyurusu olan kayıt telefona bildirilmez');
vm.runInContext('asistanDurum("ornek","atandim")',ctx);
assert.match(el.innerHTML,/Atandım/);
vm.runInContext('asistanDurum("ornek","")',ctx);
assert.doesNotMatch(el.innerHTML,/Örnek ilan/);
console.log('Asistan: web/PWA eşitliği, betik söz dizimi, kayıt, sonuç, arşiv, atama ve kaldırma testleri geçti.');


// Regression: live site's actual startup used to archive favorites before the account was initialized.
const boot=h.slice(h.indexOf('async function baslat() {'),h.indexOf('  baslat();'));
assert.ok(boot.indexOf('hesapYukle();') < boot.indexOf('olaylariBagla();'));
assert.ok(boot.indexOf('hesapYukle();') < boot.indexOf('await veriYukle()'));
const account=h.slice(h.indexOf('  const HESAP_ANAHTAR'),h.indexOf('  function hesapKaydet'));
const archive=h.slice(h.indexOf('  function zamaniGecenleriAyir'),h.indexOf('  function tarihIzle'));
const data=JSON.parse(fs.readFileSync('data/ilanlar.json','utf8'));
for (const saved of [null,{aktif:null,profiller:[],misafir:{favoriler:{[data.ilanlar[0].id]:true}}}]) {
  const jar=new Map(); if(saved)jar.set('kr-hesap-v1',JSON.stringify(saved));
  const state={hesap:null,ilanlar:data.ilanlar,meta:{}};
  const c=vm.createContext({S:state,Date,URL,puanGoc:p=>p,sureIcinde:()=>true,localStorage:{getItem:k=>jar.get(k),setItem:(k,v)=>jar.set(k,v)},depoOku:k=>JSON.parse(jar.get(k)||'null'),depoYaz:(k,v)=>jar.set(k,JSON.stringify(v))});
  vm.runInContext(account+stageCode+code+archive+'\n zamaniGecenleriAyir();',c);
  assert.ok(state.hesap,'Kova ilk açılışta güvenli hazırlanır');
  assert.equal(state.ilanlar.length,data.ilanlar.length);
  if(saved)assert.ok(JSON.parse(jar.get('ik-asistan-kayit-v1'))[data.ilanlar[0].id]);
}
console.log('İlk açılış, misafir ve kayıtlı favori arşivleme regresyon testi geçti.');

const cMerkez=vm.createContext({
  S:{ilanlar:[{id:'a'},{id:'b'}],filtre:{}},
  profilEslesme:i=>i.fit||null, depoOku:()=>['a','a','b','yok'],
  esc:x=>String(x).replace(/[<>&"]/g,''), aktifProfil:()=>null
});
vm.runInContext(merkez,cMerkez);
assert.equal(vm.runInContext("ikKesinUyum({fit:{seviye:'uygun'}})",cMerkez),true);
assert.equal(vm.runInContext("ikKesinUyum({fit:{seviye:'kontrol'}})",cMerkez),false);
assert.equal(vm.runInContext("ikKesinUyum({fit:{seviye:'uygun',disaridaIl:true}})",cMerkez),false);
assert.equal(vm.runInContext("ikSecilen().join(',')",cMerkez),'a,b');
assert.match(vm.runInContext("ikAsamaYolu('sonuc')",cMerkez),/aria-current="step">Sonuç bekliyorum/);
assert.match(vm.runInContext("ikSorguHtml()",cMerkez),/üretken yapay zekâ/);
assert.match(h,/İ?LETISIM_EPOSTA = 'iletisim@ilankusu\.com'/);
console.log('Kariyer merkezi: katı profil uyumu, karşılaştırma seçimi, kişisel süreç ve bilgi sınırı testleri geçti.');
