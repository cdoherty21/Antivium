const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const psrc=fs.readFileSync('dist/colony.js','utf8')+fs.readFileSync('dist/backup.js','utf8');
const qsrc=fs.readFileSync('dist/queen.js','utf8'),src=fs.readFileSync('dist/index.html','utf8').split('<script>').at(-1).split('</script>')[0];
function sim(seed=10, width=870, height=600, save=null, realPace=false){
 const draw=new Proxy({}, {get:(t,k)=>t[k]??(()=>{}),set:(t,k,v)=>(t[k]=v,true)});
 const element=()=>({children:[],getContext:()=>draw,addEventListener(){},append(x){this.children.push(x)},setAttribute(key,value){this[key]=value},focus(){this.focused=true}});
 const els={};const storage=new Map(save?[['antarium-mono-1',save]]:[]);
 const ctx=vm.createContext({document:{getElementById:id=>els[id]??(els[id]=element()),createElement:element,querySelector:id=>els[id]??(els[id]=element()),hidden:false},localStorage:{getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v)},setInterval(){},clearTimeout(){},setTimeout(){},requestAnimationFrame(){},performance:{now:()=>0},innerWidth:width,innerHeight:height});
 const run=s=>vm.runInContext(s,ctx);
 run('let rng='+seed+'; Math.random=()=>((rng=Math.imul(1664525,rng)+1013904223|0)>>>0)/4294967296');
 run(qsrc);
 // Existing routing and animation tests exercise full sequences with shorter
 // durations. Real-clock tests below execute the unmodified production scripts.
 run(realPace?psrc:psrc.replace('scoopMin:65,scoopMax:135,eggRest:20*60','scoopMin:.17,scoopMax:.3,eggRest:12').replace(/function pelletCount\(job\)\{[^}]+\}/,'function pelletCount(job){return 1;}'));
 run(realPace?src:src.replace("q.state='orient';q.wait=90","q.state='orient';q.wait=3"));
 return {run, save:()=>storage.get('antarium-mono-1')};
}
test('routing stays on the connected tree and rejects disjoint roots',()=>{
 const {run}=sim();
 assert.equal(run('JSON.stringify(AntQueen.route([{parent:null},{parent:0},{parent:0},{parent:1}],3,2))'),'[1,0,2]');
 assert.equal(run('AntQueen.route([{parent:null},{parent:null}],0,1)'),null);
});
test('one egg at the pose trigger, no duplicate on later frames',()=>{
 const {run}=sim();
 const outcome=run("let egg=0, q={state:'lay',layTime:0}; for(let i=0;i<48;i++) AntQueen.advanceLay(q,.05,()=>egg++); JSON.stringify([egg,q.state,q.layTime])");
 assert.deepEqual(JSON.parse(outcome),[1,'rest',0]);
});
for(const [n,w,h,seed] of [[1,390,844,3],[5,1366,768,10],[10,1280,720,42]])test(n+' workers: traverse a tunnel, animate laying, carry/store the egg',()=>{
 const {run}=sim(seed,w,h);
 const result=JSON.parse(run(`N=${n};create();let visited=new Set(), statuses=new Set(), lowers=new Set();let startX=A.queen.x,startY=A.queen.y;
 for(let i=0;i<14000;i++){stepColony(.05);visited.add(A.queen.state);A.eggs.forEach(e=>statuses.add(e.state));lowers.add(Q.pose(A.queen));}
 JSON.stringify({states:[...visited],statuses:[...statuses],lowers:[...lowers],workers:A.ants.length,moved:Math.hypot(A.queen.x-startX,A.queen.y-startY)>.01,digs:A.map.length,cap:A.eggs.length<=8})`));
 assert.equal(result.workers,n);assert.ok(result.moved&&result.digs>6&&result.cap);
 assert.ok(result.states.includes('travel')&&result.states.includes('lay'));
 assert.ok(result.lowers.includes(4));assert.deepEqual(result.statuses,['fresh','carried','stored']);
});
test('legacy saved colony keeps its tunnels, piles and workers when resumed',()=>{
 const first=sim();first.run('N=2;create();for(let i=0;i<500;i++)stepColony(.05);store()');
 const raw=JSON.parse(first.save());delete raw.queen;delete raw.eggs;delete raw.colony;
 const loaded=sim(42,870,600,JSON.stringify(raw));loaded.run('run()');
 const saved=JSON.parse(loaded.save());
 assert.deepEqual(saved.ants,raw.ants);assert.deepEqual(saved.map,raw.map);assert.deepEqual(saved.piles,raw.piles);
 assert.equal(saved.queen.state,'entrance');assert.equal(saved.eggs.length,0);
});
test('save/resume restores an in-progress brood carry and avoids duplicate eggs',()=>{
 const first=sim();first.run("N=1;create();for(let i=0;i<14000&&!A.eggs.some(e=>e.state==='carried');i++){stepColony(.05)}store()");
 const a=JSON.parse(first.save());assert.equal(a.eggs[0].state,'carried');
 const second=sim(42,870,600,first.save());second.run("run();for(let i=0;i<500;i++){stepColony(.05)}store()");
 const b=JSON.parse(second.save());assert.equal(b.eggs[0].state,'stored');assert.equal(new Set(b.eggs.map(e=>e.id)).size,b.eggs.length);
});

test('managed colony starts with bare dirt and Home cannot zoom prematurely',()=>{
 const {run}=sim(14,390,844);
 assert.equal(run("N=5;create();let z0=cam.z;setZoom(cam.z/2);JSON.stringify([A.map.length,!!A.colony,cam.z===z0])"),'[0,false,true]');
});
test('shared plan builds several named rooms without duplicate claims or disconnected branches',()=>{
 const {run}=sim(42,1366,768);
 const r=JSON.parse(run(`N=8;create();A.food=12;for(let i=0;i<45000;i++)stepColony(.07);
 const c=A.colony,rooms=c.rooms.map(i=>A.map[i].kind);
 const m=P.MAP,inside=A.map.every(p=>{const [x,y]=xy(p),r=p.r||7;return x-r>=m.left&&x+r<=m.right&&y+r<=m.bottom});
 JSON.stringify({rooms,distinct:new Set(c.rooms).size===c.rooms.length,connected:A.map.every((p,i)=>p.parent===null||p.parent<i),workers:A.ants.length,soil:A.piles.length,inside,food:c.pantries.some(i=>A.map[i].seeds>0),stage:c.stage})`));
 assert.ok(r.connected&&r.distinct&&r.soil>0&&r.food);
 assert.ok(r.rooms.includes('nursery')&&r.rooms.includes('pantry')&&r.rooms.includes('spoil')&&r.rooms.includes('rest'));
 assert.ok(r.stage>=3);assert.ok(r.inside);
});
test('the whole map is always on screen: no zoom out, closer looks stay inside the map, Home returns',()=>{
 for(const [w,h] of [[390,844],[1024,600],[1366,768]]){
  const {run}=sim(42,w,h);
  const result=JSON.parse(run(`N=8;create();const h={...cam};for(let i=0;i<32000;i++)stepColony(.07);
  const m=P.MAP,e=frameEdges(),whole=e.left<=m.left+1e-9&&e.right>=m.right-1e-9&&e.top<=m.top+1e-9&&e.bottom>=m.bottom-1e-9;
  const still=cam.x===h.x&&cam.y===h.y&&cam.z===h.z;
  setZoom(cam.z/2);const noOut=cam.z===h.z&&cam.home;
  setZoom(cam.z*2,0,0);cam.x=-1e6;cam.y=1e6;clampView();const f=frameEdges(),inside=f.left>=m.left-1e-9&&(f.bottom-f.top>=m.bottom-m.top||f.bottom<=m.bottom+1e-9)&&cam.z>h.z;
  $('home').onclick();
  JSON.stringify({whole,still,noOut,inside,home:cam.x===h.x&&cam.y===h.y&&cam.z===h.z})`));
  assert.deepEqual(result,{whole:true,still:true,noOut:true,inside:true,home:true},w+'x'+h);
 }
});
test('the device view shows exactly the map at zoom 0.75',()=>{
 const {run}=sim();
 assert.equal(run('JSON.stringify(P.home(606,355))'),JSON.stringify({x:270,y:16+355/.75/2,z:.75}));
});
test('a long-running nest stays inside the map and fills it evenly, then renews old branches',()=>{
 const {run}=sim();
 const r=JSON.parse(run(`
 const map=[{x:.5,y:0,parent:null,r:7,kind:'entrance'}],c=P.newPlan(0),m=P.MAP;let batches=0;
 for(;batches<400&&c.waitUntil===undefined&&!c.fill;batches++){
   P.advance(c,map,77,{food:15,time:0});
   while(c.jobs.some(j=>j.done===undefined)){const t=P.pickJob(c,map,0,0);if(!t)throw Error('Unreachable dig');P.excavate(c,map,t.j,t.parent,0);}
 }
 const pts=map.map(p=>[p.x*P.W,P.GROUND+p.y*P.DEEP,p.r||7]);
 const inside=pts.every(([x,y,r])=>x-r>=m.left&&x+r<=m.right&&y+r<=m.bottom);
 // Coverage: the share of 50-unit soil cells with a tunnel or chamber within 45 units.
 let cells=0,near=0;
 for(let x=m.left+25;x<m.right;x+=50)for(let y=P.GROUND+25;y<m.bottom;y+=50){cells++;if(pts.some(([px,py,r])=>Math.hypot(px-x,py-y)-r<45))near++}
 // A full nest closes an old dead end, load by load, then digs somewhere new, for as long as it lives.
 const full=map.length,kinds=[];let closed=0,digs=0,shrunk=true;
 for(let turn=0;turn<60000&&digs<150;turn++){
  if(c.fill){const i=c.fill.node,r=map[i].r;kinds.push(map[i].kind);
   while(c.fill.left){c.fill.loads--;P.refill(c,map,i)}
   shrunk&&=map[i].r<=r&&map[i].r>=6;P.advance(c,map,77,{food:15,time:turn*60,busy:()=>false});closed++;continue}
  P.advance(c,map,77,{food:15,time:turn*60});if(!c.jobs.length)continue;digs++;
  while(c.jobs.some(j=>j.done===undefined)){const t=P.pickJob(c,map,0,0);if(!t)throw Error('Unreachable dig');P.excavate(c,map,t.j,t.parent,0);}
 }
 const live=map.filter(p=>p.kind!=='filled').length;
 const whole=map.every((p,i)=>p.kind==='filled'||p.parent===null||p.parent<i&&map[p.parent].kind!=='filled');
 const lists=[...c.rooms,...c.pantries,...c.dumps,...c.frontier.map(t=>t.id)].every(i=>map[i].kind!=='filled');
 JSON.stringify({batches,nodes:full,inside,cover:near/cells,closed,digs,shrunk,live,size:map.length,whole,lists,nursery:map.filter(p=>p.kind==='nursery').length,queenKept:!kinds.includes('nursery')})`));
 assert.ok(r.inside&&r.shrunk&&r.whole&&r.lists&&r.queenKept,JSON.stringify(r));
 assert.ok(r.digs===150&&r.closed>50&&r.nursery===1,JSON.stringify(r));
 assert.ok(r.live>r.nodes*.8&&r.size<r.nodes*1.6,JSON.stringify(r));
 assert.ok(r.cover>=.9&&r.nodes>400,JSON.stringify(r));
});

function growNest(seed){
 const {run}=sim();
 return JSON.parse(run(`
 const map=[{x:.5,y:0,parent:null,r:7,kind:'entrance'}],c=P.newPlan(0);
 for(let batch=0;batch<26;batch++){
   P.advance(c,map,${seed},{food:15});
   while(c.jobs.some(j=>j.done===undefined)){
     const target=P.pickJob(c,map,0,0);
     if(!target)throw Error('Unreachable dig');
     if(!P.excavate(c,map,target.j,target.parent,0))throw Error('Failed dig');
   }
 }
 const children=new Map();
 for(const p of map)if(p.parent!==null)children.set(p.parent,(children.get(p.parent)||0)+1);
 const forks=[...children].filter(([i,n])=>i>0&&n>1).length;
 JSON.stringify({rooms:c.rooms.map(i=>{const p=map[i];return [p.kind,p.x,p.y,p.r,p.height]}),
 graph:map.map(p=>p.parent),forks,depth:Math.max(...map.map(p=>p.y)),queue:c.jobs.length});
 `));
}
test('different seeds grow different connected topology, not mirrored copies of a preset',()=>{
 const base=growNest(1234);
 assert.deepEqual(base,growNest(1234));
 const nests=[base,...[42,99,120,177,1000,30000,83204].map(growNest)];
 assert.equal(new Set(nests.map(n=>JSON.stringify(n.graph))).size,nests.length);
 for(const n of nests){
  assert.equal(n.graph.filter(x=>x===null).length,1);
  assert.ok(n.graph.every((p,i)=>i===0?p===null:Number.isInteger(p)&&p<i));
  assert.ok(n.rooms.some(p=>p[0]==='nursery')&&n.rooms.some(p=>p[0]==='pantry'));
  assert.ok(n.forks>=3&&n.depth>.46&&n.queue<12,JSON.stringify([n.forks,n.depth,n.queue]));
 }
});
test('saved work frontier repeats exactly after browser reload',()=>{
 const first=sim(51);first.run('N=8;create();for(let i=0;i<9000;i++)stepColony(.05);store()');
 const second=sim(99,870,600,first.save());second.run('run()');
 const sample='for(let i=0;i<6000;i++)stepColony(.05);JSON.stringify([A.map,A.colony])';
 assert.equal(second.run(sample),first.run(sample));
});

test('one compact disclosure hides both groups by default and reopens on demand',()=>{
 const {run}=sim(10,390,844);
 assert.equal(run("$('controls').hidden"),true);
 run("create()");
 assert.equal(run("$('controls').hidden"),false);
 assert.equal(run("$('control-panel').hidden"),true);
 assert.equal(run("$('controls-toggle')['aria-expanded']"),'false');
 run("$('controls-toggle').onclick()");
 assert.equal(run("$('control-panel').hidden"),false);
 assert.equal(run("$('controls-toggle')['aria-expanded']"),'true');
 run("$('pause').onclick()");
 assert.equal(run("paused"),true);
 assert.equal(run("$('control-panel').hidden"),false);
 run("document.onkeydown({key:'Escape',preventDefault(){}})");
 assert.equal(run("$('control-panel').hidden"),true);
 assert.equal(run("$('controls-toggle').focused"),true);
 run("$('controls-toggle').onclick(); view.onclick({})");
 assert.equal(run("$('control-panel').hidden"),true);
 run("$('controls-toggle').onclick(); $('hide').onclick()");
 assert.equal(run("$('controls').hidden"),true);
 run("view.onclick({})");
 assert.equal(run("$('controls').hidden"),false);
 assert.equal(run("$('control-panel').hidden"),true);
});


test('wall-clock pacing: busy in minutes, but ten workers cannot fill the original frame in an hour',()=>{
 const {run}=sim(42,1024,600,null,true);
 const stats=JSON.parse(run(`N=10;create();let haul=false;
 for(let i=0;i<14400;i++){
   stepColony(.25);haul ||= A.ants.some(a=>a.job?.type==='haul');
 }
 JSON.stringify({elapsed:A.time,haul,digs:A.map.length,rooms:A.colony.rooms.length,bottom:bounds.bottom,l:bounds.left,r:bounds.right})`));
 assert.equal(stats.elapsed,3600);
 assert.ok(stats.haul&&stats.digs>1&&stats.digs<=8,JSON.stringify(stats));
 assert.ok(stats.rooms<=1&&stats.l===0&&stats.r===540&&stats.bottom===400,JSON.stringify(stats));
});

test('a legacy job in progress keeps its tunnel and converts the next scoop to real timing',()=>{
 const before=sim(42);before.run("create();for(let i=0;i<500;i++)stepColony(.05);store()");
 const raw=JSON.parse(before.save());
 const after=sim(42,1024,600,JSON.stringify(raw),true);
 after.run('run();store()');
 assert.deepEqual(JSON.parse(after.save()).map,raw.map);
 after.run(`let j={wait:.2};claimScooping(j,.25);if(!j.pelletPace||j.wait<64)throw Error('instant legacy scoop');`);
});

test('brood develops through egg, larva and pupa in about a week; an adult hatches only once',()=>{
 const {run}=sim(11,1024,600,null,true);
 assert.equal(run("JSON.stringify([0,2,5,7.9,8].map(d=>P.broodStage(d*CLOCK.day)))"),'["egg","larva","pupa","pupa","adult"]');
 const state=JSON.parse(run(`N=1;create(); A.map=[{x:.5,y:.3,r:26,parent:null,kind:'nursery'}]; A.queen.room=0;
 A.eggs=[{id:1,state:'stored',storedAt:0}];
 A.time=8*CLOCK.day-1;matureBrood();const before=A.ants.length;
 A.time++;matureBrood();matureBrood();
 JSON.stringify([before,A.ants.length,A.eggs.length,A.ants.at(-1).node])`));
 assert.deepEqual(state,[1,2,0,0]);
});

test('early frontier usually expands sideways around a starter shaft across distinct seeds',()=>{
 const choices=[42,99,120,177,1000,30000,83204,1234,92,80,20,33];
 const samples=choices.map(seed=>JSON.parse(sim(seed).run(`
  const map=[{x:.5,y:0,parent:null,r:7,kind:'entrance'}],c=P.newPlan(0);
  for(let b=0;b<8;b++){
   P.advance(c,map,${seed},{food:1});
   while(c.jobs.some(j=>j.done===undefined)){const x=P.pickJob(c,map,0,0);P.excavate(c,map,x.j,x.parent,0);}
  }
  const x=map.map(p=>p.x*P.W), y=map.map(p=>p.y*P.DEEP);
  JSON.stringify({width:Math.max(...x)-Math.min(...x),depth:Math.max(...y),both:Math.min(...x)<243&&Math.max(...x)>297});
 `)));
 assert.ok(samples.filter(x=>x.width>x.depth).length>=9,JSON.stringify(samples));
 assert.ok(samples.filter(x=>x.both).length>=8,JSON.stringify(samples));
});


test('after its first simulated day a desk colony has branched much wider than it has dug deep',()=>{
 const {run}=sim(42,1024,600,null,true);
 const stats=JSON.parse(run(`N=10;create();
 for(let i=0;i<345600;i++)stepColony(.25);
 const xs=A.map.map(p=>p.x*P.W),ys=A.map.map(p=>p.y*P.DEEP);
 JSON.stringify({width:Math.max(...xs)-Math.min(...xs),depth:Math.max(...ys),rooms:A.colony.rooms.length,
  connected:A.map.every((p,i)=>i===0?p.parent===null:Number.isInteger(p.parent)&&p.parent<i)})
 `));
 assert.ok(stats.connected&&stats.rooms>=2&&stats.width>=stats.depth*1.6,JSON.stringify(stats));
});
test('a new colony paces the surface and takes turns digging until everyone fits below',()=>{
 const {run}=sim(7,1024,600);
 const r=JSON.parse(run(`N=6;create();const spawn=A.ants.map(u=>(u.x-A.roots[0])*P.W);
 const diggers=new Set();let steps=0,bunched=0;
 for(let i=0;i<36000;i++){stepColony(.05);steps++;
  let near=0;for(const u of A.ants){if(u.job?.type==='dig')diggers.add(u.worker);if(u.y===0&&Math.abs(u.x-A.roots[0])*P.W<12)near++}
  if(near>=3)bunched++}
 JSON.stringify({left:spawn.filter(x=>x<-20).length,right:spawn.filter(x=>x>20).length,diggers:diggers.size,bunched:bunched/steps,
  inside:A.ants.every(u=>u.x*P.W>=P.MAP.left&&u.x*P.W<=P.MAP.right)})`));
 assert.equal(r.left,3);assert.equal(r.right,3);assert.ok(r.inside);
 assert.ok(r.diggers>=3,JSON.stringify(r));assert.ok(r.bunched<.1,JSON.stringify(r));
});
test('the mound is a dome that grows with the soil dug out and stops at its maximum',()=>{
 const {run}=sim(7,1024,600);
 const r=JSON.parse(run(`N=6;create();const at=n=>{A.map=Array.from({length:n},()=>({x:.5,y:.1,r:8,parent:0}));const m=mound();return {w:m.w,h:m.h,top:moundAt(m,m.x),side:moundAt(m,m.x+m.w/2),foot:moundAt(m,m.x+m.w)}};
 JSON.stringify({none:at(0),small:at(30),mid:at(200),full:at(700),more:at(1400)})`));
 assert.equal(r.none.top,0);assert.ok(r.small.w<r.mid.w&&r.mid.w<r.full.w);
 assert.equal(r.full.w,46);assert.deepEqual(r.full,r.more);
 assert.ok(r.full.top>r.full.side&&r.full.side>r.full.foot&&r.full.foot===0);
});
test('heaps have distinct, uneven spots that settle bottom row first',()=>{
 const {run}=sim();
 const p=JSON.parse(run('JSON.stringify(Array.from({length:14},(_,i)=>heapSpot(i,5,3.6,2.6,3)))'));
 assert.equal(new Set(p.map(q=>q[0].toFixed(2)+','+q[1].toFixed(2))).size,14);
 const gaps=new Set(p.slice(1,5).map((q,i)=>(q[0]-p[i][0]).toFixed(2)));assert.ok(gaps.size>1);
 assert.ok(p[13][1]<p[0][1]-4);
});
test('the day counter starts at day 1, turns over every 24 hours and has every letter it needs',()=>{
 const {run}=sim(7,1024,600);
 assert.equal(run("N=6;create();JSON.stringify([0,43200,86399,86400,29.5*86400].map(t=>{A.time=t;return dayNumber()}))"),'[1,1,1,2,30]');
 assert.ok(run("[...'DAY0123456789'].every(ch=>GLYPHS[ch]?.length===7)"));
});
test('a farm saved before the queen grew gets a chamber she fits in',()=>{
 const {run}=sim(7,1024,600);
 assert.ok(run("N=6;create();A.map=[{x:.5,y:0,parent:null,r:7,kind:'entrance'},{x:.5,y:.2,parent:0,r:23,height:16,shape:5,kind:'nursery'}];A.queen.room=1;ensureQueen();A.map[1].r===30&&A.map[1].height===20"));
});
test('workers carry soil down to close a branch, and nobody is left inside when it shuts',()=>{
 const {run}=sim(7,1024,600);
 const r=JSON.parse(run(`N=6;create();
 for(let i=0;i<20*3600*6;i++)stepColony(.05);
 // Pretend the map is full: rest the planner and close the end of a finished branch.
 const c=A.colony;for(const u of A.ants)delete u.job;c.jobs=[];c.spoil=[];c.waitUntil=1e12;
 const kids=new Set(A.map.map(p=>p.parent)),end=A.map.findLastIndex((p,i)=>p.parent!==null&&!kids.has(i)&&p.kind!=='nursery');
 c.rooms=c.rooms.filter(i=>i!==end);c.pantries=c.pantries.filter(i=>i!==end);c.dumps=c.dumps.filter(i=>i!==end);c.frontier=c.frontier.filter(t=>t.id!==end);
 c.fill={node:end,loads:6,left:6,total:6,r:A.map[end].r,height:A.map[end].height||0};
 let carried=false,most=0;
 for(let i=0;i<20*3600*3&&A.map[end].kind!=='filled';i++){stepColony(.05);const n=A.ants.filter(u=>u.job?.type==='fill').length;carried||=n>0;most=Math.max(most,A.ants.filter(u=>['load','fill'].includes(u.job?.type)).length)}
 JSON.stringify({closed:A.map[end].kind==='filled',carried,most,lost:A.ants.filter(u=>u.node===end||u.job?.path.includes(end)).length})`));
 assert.ok(r.closed&&r.carried&&r.most<=4&&r.lost===0,JSON.stringify(r));
});
test('a backup brings back the same farm, and a bad file is turned away',()=>{
 const {run}=sim(7,1024,600);
 const r=JSON.parse(run(`N=6;create();for(let i=0;i<20*3600*3;i++)stepColony(.05);
 const text=AntBackup.pack(A,'2026-01-01'),copy=JSON.stringify(AntBackup.unpack(text)),same=copy===JSON.stringify(A);
 const bad=change=>{const o=JSON.parse(text);change(o,o.farm);return AntBackup.unpack(JSON.stringify(o))===null};
 JSON.stringify({same,refused:[AntBackup.unpack('hello'),AntBackup.unpack('null'),AntBackup.unpack('{}'),AntBackup.unpack(text.slice(0,-9))].every(v=>v===null),
  each:[bad(o=>o.antivium=9),bad((o,f)=>f.food='<img src=x onerror=alert(1)>'),bad((o,f)=>f.map[2].parent=99999),bad((o,f)=>f.map[1].parent=1),bad((o,f)=>f.ants=[]),
   bad((o,f)=>f.ants[0].node=-4),bad((o,f)=>f.ants[0].x='a'),bad((o,f)=>f.colony.rooms=[1e6]),bad((o,f)=>f.queen.route=[-1]),bad((o,f)=>f.colony.jobs=5),bad((o,f)=>f.time=null)]})`));
 assert.ok(r.same&&r.refused,JSON.stringify(r));assert.ok(r.each.every(Boolean),JSON.stringify(r));
});
