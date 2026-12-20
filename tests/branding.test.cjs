const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs');
const {createHash}=require('node:crypto');
const index=fs.readFileSync('dist/index.html','utf8'),manifest=JSON.parse(fs.readFileSync('dist/manifest.webmanifest'));
test('start-screen PNG is the exact approved file; each variant contains that same artwork',()=>{
 const png=fs.readFileSync('dist/brand/antivium-approved.png');
 assert.equal(createHash('sha256').update(png).digest('hex'),'f027cc424fa15510da982db13c80db4c03442c224eb6af5a16f13f3c621a0634');
 assert.match(index,/<img[^>]+antivium-approved\.png[^>]+width=2172 height=724 alt="ANTIVIUM"/);
 for(const name of ['logo-white-transparent','logo-black-transparent','wordmark-black','app-icon']){
  const svg=fs.readFileSync('dist/brand/'+name+'.svg','utf8');
  assert.equal(svg.match(/href="data:image\/png;base64,([^"]+)/)[1],png.toString('base64'));
 }
});
test('branding metadata and all application dependencies use local files',()=>{
 assert.equal(manifest.name,'ANTIVIUM');
 assert.equal(manifest.short_name,'ANTIVIUM');
 assert.match(index,/<title>ANTIVIUM<\/title>/);
 assert.match(index,/prefers-reduced-motion:reduce/);
 for(const ref of [...index.matchAll(/(?:src|href)="([^"]+)"/g)].map(m=>m[1]).concat(manifest.icons.map(i=>i.src))){
  assert.ok(ref.startsWith('./'),ref);
  assert.ok(fs.existsSync('dist/'+ref),ref);
 }
 const labels=index.replace(/antarium-mono-1|antarium-v1/g,'');
 assert.doesNotMatch(labels,/antarium/i);
 assert.match(index,/<div id=control-panel hidden>\s*<img[^>]+wordmark-black\.svg/);
});
