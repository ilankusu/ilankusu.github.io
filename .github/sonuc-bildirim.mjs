// Send only verified process announcements to explicit per-listing subscribers.
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
const APP_ID = '3585a908-ea11-4c29-809e-ee6643dfc968';
const SITE = 'https://ilankusu.com/';
const idOK = x => typeof x === 'string' && /^[a-z0-9-]{1,90}$/.test(x);
const official = u => {try {const x=new URL(u);return x.protocol==='https:' && (x.hostname==='gov.tr'||x.hostname.endsWith('.gov.tr')||x.hostname==='edu.tr'||x.hostname.endsWith('.edu.tr'));}catch{return false;}};
export function validate(o) {
  if (!o || !idOK(o.id) || !idOK(o.ilanId) || !['sonuc','mulakat','evrak','atama','iptal','itiraz'].includes(o.tur) || !official(o.url) || (o.sonucUrl && !official(o.sonucUrl)) || typeof o.baslik!=='string' || !o.baslik.trim() || !Number.isFinite(Date.parse(o.tarih))) throw Error('Geçersiz doğrulanmış duyuru: '+JSON.stringify(o?.id));
}
export function payload(o) {
  validate(o);
  const b=createHash('sha256').update(APP_ID+'|'+o.id).digest('hex');
  const uuid=b.slice(0,8)+'-'+b.slice(8,12)+'-4'+b.slice(13,16)+'-8'+b.slice(17,20)+'-'+b.slice(20,32);
  return {app_id:APP_ID,target_channel:'push',idempotency_key:uuid,
    filters:[{field:'tag',key:'ik_res_'+o.ilanId,relation:'=',value:'1'}],
    headings:{en:'İlankuşu · Takip ettiğin ilan',tr:'İlankuşu · Takip ettiğin ilan'},
    contents:{en:o.baslik,tr:o.baslik},url:SITE+'#asistan',chrome_web_icon:SITE+'icons/icon-192.png'};
}
const send=process.argv.includes('--send');
const all=JSON.parse(readFileSync('data/sonuclar.json','utf8')).ogeler;
const seen=new Set();
for(const o of all){validate(o);if(seen.has(o.id))throw Error('Tekrarlanan duyuru: '+o.id);seen.add(o.id);}
const now=Date.now(), recent=all.filter(o=>Date.parse(o.tarih)<=now && now-Date.parse(o.tarih)<=48*3600000);
for(const o of recent){
  const p=payload(o);
  if(!send){console.log('DRY RUN:',JSON.stringify(p));continue;}
  if(!process.env.ONESIGNAL_API_KEY)throw Error('ONESIGNAL_API_KEY tanımlı değil');
  const r=await fetch('https://api.onesignal.com/notifications?c=push',{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Key '+process.env.ONESIGNAL_API_KEY},body:JSON.stringify(p)});
  const t=await r.text();console.log(o.id,r.status,t);if(!r.ok)process.exitCode=1;
}
console.log(recent.length+' güncel doğrulanmış süreç duyurusu, '+(send?'gönderim kipi':'deneme kipi'));

