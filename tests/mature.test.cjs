const {test}=require('node:test'),assert=require('node:assert/strict');
const {sim}=require('./harness.cjs');
// Dig every planned job instantly and advance the planner clock, until the colony matures.
const growToMaturity=`(seed,box)=>{
 const map=[{x:.5,y:0,parent:null,r:7,kind:'entrance'}],c=P.newPlan(0);let time=0;
 for(let g=0;g<20000&&!c.mature;g++){time+=900;P.advance(c,map,seed,{food:0,time,box});
  for(const j of c.jobs){const par=j.parent==='anchor'?c.anchor:c.jobs[j.parent].done;if(j.done===undefined&&par!==undefined){j.claim=1;P.excavate(c,map,j,par,1)}}}
 return {map,c,time};
}`;

test('growth fills the visible frame, never leaves it, and then stops',()=>{
 const {run}=sim();
 const r=JSON.parse(run(`const grow=${growToMaturity},box={left:20,right:520,bottom:250};
  const out=[1,2,3].map(s=>{const {map,c}=grow(s*7919,box);
   const outside=map.slice(1).filter(p=>p.x*540-p.r<box.left-.5||p.x*540+p.r>box.right+.5||p.y*312+p.r>box.bottom+.5).length;
   const n=map.length;for(let k=0;k<40;k++)P.advance(c,map,s,{food:0,time:1e9+k*1e5,box});
   return {mature:c.mature,outside,digs:n,newDigs:map.length-n};});
  JSON.stringify(out)`));
 for(const o of r){assert.equal(o.mature,true);assert.equal(o.outside,0);assert.equal(o.newDigs,0);assert.ok(o.digs>150&&o.digs<900,JSON.stringify(o))}
 assert.equal(new Set(r.map(o=>o.digs)).size,3);
});

test('rain cave-ins are re-dug and mature rooms slowly widen within the frame',()=>{
 const {run}=sim();
 const r=JSON.parse(run(`const grow=${growToMaturity},box={left:20,right:520,bottom:250};
  const {map,c}=grow(5*7919,box);let t=1e7;
  const i=P.slump(c,map,5),caved=map[i].r,was=map[i].slump;
  const roomsBefore=c.rooms.map(k=>map[k].r).reduce((a,b)=>a+b,0);
  for(let k=0;k<80;k++){t+=13*3600;P.advance(c,map,5,{food:0,time:t,box});
   for(const j of c.jobs){if(j.done===undefined){j.claim=1;P.excavate(c,map,j,c.anchor,1)}}}
  JSON.stringify({caved,was,restored:map[i].r,slumpGone:!map[i].slump,wider:c.rooms.map(k=>map[k].r).reduce((a,b)=>a+b,0)-roomsBefore,
   maxRoom:Math.max(...c.rooms.map(k=>map[k].r))})`));
 assert.ok(r.caved<r.was&&r.restored===r.was&&r.slumpGone,JSON.stringify(r));
 assert.ok(r.wider>0&&r.maxRoom<=28,JSON.stringify(r));
});

test('the page keeps growth inside the Home view on its screen',()=>{
 const {run}=sim(11,800,480,null,true);
 const r=JSON.parse(run(`N=10;create();for(let i=0;i<20*3600*4;i++)stepColony(.25);
  const hb=homeBox();JSON.stringify({outside:A.map.slice(1).filter(p=>p.x*P.W-p.r<hb.left-.5||p.x*P.W+p.r>hb.right+.5||p.y*P.DEEP+p.r>hb.bottom+.5).length,locked:!A.colony.unlocked,digs:A.map.length})`));
 assert.deepEqual([r.outside,r.locked],[0,true],JSON.stringify(r));
});

test('autosave is gentle and import rejects files that are not colonies',()=>{
 const {run}=sim();
 run('N=3;create()');
 assert.match(run('String(setInterval)')||'',/./);
 const src=require('node:fs').readFileSync('dist/index.html','utf8');
 assert.match(src,/setInterval\(store,180000\)/);
 run(`$('importfile').files=[{text:async()=>'{"hello":1}'}]`);
 return run(`(async()=>{const seed=A.seed;await $('importfile').onchange({target:$('importfile')});return A.seed===seed&&pendingImport===null})()`).then(ok=>assert.equal(ok,true));
});
