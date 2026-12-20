const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const psrc=fs.readFileSync('dist/colony.js','utf8');
const qsrc=fs.readFileSync('dist/queen.js','utf8'),src=fs.readFileSync('dist/index.html','utf8').split('<script>').at(-1).split('</script>')[0];
function sim(seed=10, width=870, height=600, save=null){
 const draw=new Proxy({}, {get:(t,k)=>t[k]??(()=>{}),set:(t,k,v)=>(t[k]=v,true)});
 const element=()=>({children:[],getContext:()=>draw,addEventListener(){},append(x){this.children.push(x)},setAttribute(key,value){this[key]=value},focus(){this.focused=true}});
 const els={};const storage=new Map(save?[['antarium-mono-1',save]]:[]);
 const ctx=vm.createContext({document:{getElementById:id=>els[id]??(els[id]=element()),createElement:element,querySelector:id=>els[id]??(els[id]=element()),hidden:false},localStorage:{getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v)},setInterval(){},clearTimeout(){},setTimeout(){},requestAnimationFrame(){},performance:{now:()=>0},innerWidth:width,innerHeight:height});
 const run=s=>vm.runInContext(s,ctx);
 run('let rng='+seed+'; Math.random=()=>((rng=Math.imul(1664525,rng)+1013904223|0)>>>0)/4294967296');
 run(qsrc);run(psrc);run(src);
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
 JSON.stringify({rooms,distinct:new Set(c.rooms).size===c.rooms.length,connected:A.map.every((p,i)=>p.parent===null||p.parent<i),workers:A.ants.length,soil:A.piles.length,locked:!c.unlocked,depth:bounds.bottom,food:c.pantries.some(i=>A.map[i].seeds>0),stage:c.stage})`));
 assert.ok(r.connected&&r.distinct&&r.soil>0&&r.food);
 assert.ok(r.rooms.includes('nursery')&&r.rooms.includes('pantry')&&r.rooms.includes('spoil')&&r.rooms.includes('rest'));
 assert.ok(r.stage>=3);assert.ok(r.depth>400&&!r.locked);
});
test('overview encompasses excavation, pan is bounded, and Home returns to exact original camera',()=>{
 const {run}=sim(42,390,844);
 const result=JSON.parse(run(`N=8;create();const h={...cam};for(let i=0;i<32000;i++)stepColony(.07);
 fitView();const ee=frameEdges(),fits=ee.bottom>=bounds.bottom&&ee.left<=bounds.left&&ee.right>=bounds.right;
 cam.y=1e6;clampView();const clamped=cam.y<1e6;resetView();
 JSON.stringify({fits,clamped,home:cam.x===h.x&&cam.y===h.y&&cam.z===h.z,unlocked:A.colony.unlocked})`));
 assert.deepEqual(result,{fits:true,clamped:true,home:true,unlocked:true});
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
  assert.ok(n.forks>=3&&n.depth>1&&n.queue<12,JSON.stringify([n.forks,n.depth,n.queue]));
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
 run("$('speed').onclick(); $('pause').onclick()");
 assert.equal(run("speed"),2);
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
