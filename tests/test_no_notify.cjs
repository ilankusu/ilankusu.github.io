const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const tmp = fs.mkdtempSync(path.join(os.tmpdir(),'ilankusu-event-'));
try {
  const e=path.join(tmp,'push.json');
  fs.writeFileSync(e,JSON.stringify({head_commit:{message:'[no-notify] 29 Aralık veri bakımı'}}));
  const env={...process.env,GITHUB_EVENT_NAME:'push',GITHUB_EVENT_PATH:e,ONESIGNAL_API_KEY:'FAKE-OFFLINE-KEY',TEST:'evet'};
  const result=spawnSync(process.execPath,['--input-type=module','-e',"globalThis.fetch=()=>{throw Error('NETWORK MUST NOT BE CALLED')};await import('./.github/bildirim.mjs')"],{env,encoding:'utf8'});
  assert.equal(result.status,0,result.stderr); assert.match(result.stdout,/Bakım push: bildirim atlandı/);
  fs.writeFileSync(e,'{}');
  const invalid=spawnSync(process.execPath,['--input-type=module','-e',"globalThis.fetch=()=>{throw Error('NETWORK MUST NOT BE CALLED')};await import('./.github/bildirim.mjs')"],{env,encoding:'utf8'});
  assert.equal(invalid.status,1); assert.match(invalid.stderr,/Push bilgisi doğrulanamadı/);
  assert.match(fs.readFileSync('.github/workflows/bildirim.yml','utf8'),/github.event_name != 'push' \|\| !contains\(github.event.head_commit.message, '\[no-notify\]'\)/);
  console.log('No-notify: bakım işaretli ve geçersiz push güvenle engellendi; ağ çağrısı yok.');
} finally {fs.rmSync(tmp,{recursive:true,force:true})}
