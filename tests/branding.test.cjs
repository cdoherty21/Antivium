const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs');
const {createHash}=require('node:crypto');
const index=fs.readFileSync('dist/index.html','utf8'),manifest=JSON.parse(fs.readFileSync('dist/manifest.webmanifest'));
test('start-screen PNG is the exact approved file; each variant contains that same artwork',()=>{
 const png=fs.readFileSync('dist/brand/antivium-approved.png');
 assert.equal(createHash('sha256').update(png).digest('hex'),'f027cc424fa15510da982db13c80db4c03442c224eb6af5a16f13f3c621a0634');
 assert.match(index,/<img[^>]+antivium-approved\.png[^>]+width=2172 height=724 alt="ANTIVIUM"/);
 // Every variant is a crop of those exact pixels with luminance carried as opacity.
 const {decode,luminance}=require('../scripts/png.cjs'),{VARIANTS,src}=require('../scripts/brand-assets.cjs');
 for(const [name,{box:[x0,y0,w,h],ink,opaque}] of Object.entries(VARIANTS)){
  const file=fs.readFileSync('dist/brand/'+name+'.png'),v=decode(file);
  assert.deepEqual([v.width,v.height],[w,h],name);
  assert.ok(file.length<100e3,name+' should stay small for the Pi');
  for(let y=0;y<h;y+=3)for(let x=0;x<w;x+=3){
   const i=((y0+y)*src.width+x0+x)*3,l=luminance(src.pixels[i],src.pixels[i+1],src.pixels[i+2]),o=(y*w+x)*v.channels;
   if(opaque)assert.equal(v.pixels[o],l);else{assert.equal(v.pixels[o],ink);assert.equal(v.pixels[o+1],l)}
  }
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
 assert.match(index,/<div id=page-settings[^>]*>\s*<img[^>]+wordmark-black\.png/);
});
