const {test}=require('node:test'),assert=require('node:assert/strict');
const {sim}=require('./harness.cjs');
const DAY=86400;

test('temperature: soil damps the daily swing with depth, and the heat mat warms the base',()=>{
 const {run}=sim();
 const r=JSON.parse(run(`const B=AntBiology,hot=15*3600,cold=3*3600;JSON.stringify({
  airSwing:B.airTemp(hot)-B.airTemp(cold),
  deepSwing:Math.abs(B.soilTemp(hot,1)-B.soilTemp(cold,1)),
  matDeep:B.soilTemp(hot,1,true)-B.soilTemp(hot,1),matShallow:B.soilTemp(hot,0,true)-B.soilTemp(hot,0),
  dev21:B.devRate(21),dev24:B.devRate(24),dev28:B.devRate(28),dev40:B.devRate(40),
  slowCold:B.activity(14)<B.activity(21),day:B.daylight(12*3600),night:B.daylight(2*3600)})`));
 assert.ok(r.airSwing>4.9&&r.deepSwing<r.airSwing/3,JSON.stringify(r));
 assert.ok(r.matDeep>r.matShallow&&r.matDeep>5);
 assert.ok(r.dev21<1&&Math.abs(r.dev24-1)<1e-9&&r.dev28>1.2&&r.dev40===0);
 assert.ok(r.slowCold&&r.day&&!r.night);
});

test('trail pheromone evaporates with a 15-minute half-life and recruits more foragers',()=>{
 const {run}=sim();
 const r=JSON.parse(run(`const B=AntBiology,t=[];B.mark(t,2,4);B.decayTrail(t,15*60);
  JSON.stringify({half:t[2],cap:(B.mark(t,2,99),t[2]),gone:(B.decayTrail(t,6*3600),t[2]),one:B.recruits(0),many:B.recruits(6)})`));
 assert.ok(Math.abs(r.half-2)<1e-9&&r.cap===6&&r.gone===0&&r.one===1&&r.many===4,JSON.stringify(r));
});

test('a warm nursery raises brood faster than a cool one',()=>{
 const grow=heat=>JSON.parse(sim(5).run(`N=2;create();A.bio.heat=${heat};
  A.map=[{x:.5,y:0,parent:null,r:7},{x:.5,y:.6,parent:0,r:24,kind:'nursery'}];A.queen.room=1;
  A.eggs=[{id:1,state:'stored',storedAt:A.time,dev:0,dx:4,dy:10}];A.food=50;
  for(let i=0;i<3*24;i++){A.time+=3600;stepBiology(3600)}
  JSON.stringify(P.broodStage(A.eggs[0].dev)+' '+(A.eggs[0].dev/${DAY}).toFixed(1))`));
 const cool=grow(false),warm=grow(true);
 assert.ok(parseFloat(warm.split(' ')[1])>parseFloat(cool.split(' ')[1])*1.25,cool+' vs '+warm);
});

test('workers die of old age and undertakers carry bodies to a surface refuse pile',()=>{
 const {run}=sim(42,1024,600);
 const r=JSON.parse(run(`N=6;create();for(let i=0;i<6000;i++)stepColony(.1);
  const victim=A.ants.find(u=>!u.brood&&u.y>.05&&Number.isInteger(u.node));victim.life=A.time-victim.born-1;
  stepColony(.1);const right=A.bio.corpses.length,count=A.ants.length;
  for(let i=0;i<12000&&!A.bio.midden.length;i++)stepColony(.1);
  JSON.stringify({right,count,deaths:A.bio.deaths,midden:A.bio.midden.length,corpses:A.bio.corpses.length,
   offEntrance:Math.abs(A.bio.midden[0]?.x-A.roots[0])*P.W>20,claims:A.colony.jobs.filter(j=>j.claim!==undefined&&!A.ants.some(u=>u.worker===j.claim)).length})`));
 assert.deepEqual(r,{right:1,count:5,deaths:1,midden:1,corpses:0,offEntrance:true,claims:0});
});

test('starvation: crops empty, larvae stall, the queen stops laying, then workers die',()=>{
 const {run}=sim(9,1024,600,null,true);
 const r=JSON.parse(run(`N=10;create();for(let i=0;i<4000;i++)stepColony(.25);
  A.food=0;for(const i of A.colony.pantries)A.map[i].seeds=0;A.bio.nextSeed=1e12;A.bio.crop=.01;
  A.eggs.push({id:999,state:'stored',storedAt:A.time,dev:2*${DAY},dx:4,dy:10});
  for(let i=0;i<60;i++)stepBiology(60);
  const larva=A.eggs.find(e=>e.id===999),mark=larva.dev;for(let i=0;i<60;i++)stepBiology(60);
  const stalled=larva.dev===mark&&P.broodStage(mark)==='larva',status=hunger(),laying=(A.queen.state='rest',A.queen.wait=0,tickQueen(.1),A.queen.state);
  const before=A.ants.length;for(let i=0;i<4*24;i++){A.time+=3600;stepBiology(3600)}
  JSON.stringify({stalled,status,laying,before,after:A.ants.length,deaths:A.bio.deaths})`));
 assert.ok(r.stalled&&r.status==='Starving'&&r.laying==='rest',JSON.stringify(r));
 assert.ok(r.after<r.before&&r.after>0&&r.deaths===r.before-r.after,JSON.stringify(r));
});

test('a fed colony eats from its pantries and wind-blown seeds keep arriving',()=>{
 const {run}=sim(9,1024,600,null,true);
 const r=JSON.parse(run(`N=10;create();A.food=0;const start=A.bio.crop;
  for(let i=0;i<4*24*3600/.25;i++)stepColony(.25);
  JSON.stringify({start,status:hunger(),workers:A.ants.length,deaths:A.bio.deaths,stored:A.colony.pantries.reduce((n,i)=>n+(A.map[i].seeds||0),0),surface:A.food})`));
 assert.equal(r.status,'Fed',JSON.stringify(r));
 assert.equal(r.deaths,0);assert.ok(r.stored+r.surface>0,JSON.stringify(r));
});

test('with every worker gone the queen raises her own first brood',()=>{
 const {run}=sim(3,1024,600);
 const r=JSON.parse(run(`N=1;create();for(let i=0;i<14000&&A.queen.room===null;i++)stepColony(.05);
  A.ants=[];A.eggs.push({id:77,state:'fresh',dx:-15,dy:5});stepBiology(.1);
  JSON.stringify(A.eggs.find(e=>e.id===77).state)`));
 assert.equal(r,'stored');
});

test('biology state survives save and reload',()=>{
 const first=sim(4);first.run('N=4;create();A.bio.heat=true;for(let i=0;i<3000;i++)stepColony(.05);A.bio.deaths=3;store()');
 const second=sim(4,870,600,first.save());second.run('run()');
 assert.equal(second.run('JSON.stringify([A.bio.heat,A.bio.deaths,A.ants.every(u=>Number.isFinite(u.born)&&u.life>0)])'),'[true,3,true]');
});

test('foragers walk off-screen and come back carrying seeds, insect bits or plant matter',()=>{
 const {run}=sim(8,1280,720,null,true);
 const r=JSON.parse(run(`N=10;create();const seen={away:0,items:new Set(),offscreen:false};
  for(let i=0;i<4*3600*4;i++){stepColony(.25);
   for(const u of A.ants){if(u.away){seen.away++;const b=homeBox();if(u.x*P.W<b.left||u.x*P.W>b.right)seen.offscreen=true}
    if(u.job?.type==='homebound'&&u.job.item)seen.items.add(u.job.item)}}
  JSON.stringify({away:seen.away>0,offscreen:seen.offscreen,items:[...seen.items].sort()})`));
 assert.ok(r.away&&r.offscreen,JSON.stringify(r));
 assert.ok(r.items.includes('seed')&&r.items.length>=2,JSON.stringify(r));
});

test('brood capacity grows with the workforce and the device sets the population ceiling',()=>{
 const {run}=sim(8);
 const r=JSON.parse(run(`N=10;create();const small=broodCap();
  for(let i=0;i<190;i++)A.ants.push({...A.ants[0],worker:100+i});const big=broodCap();
  const p0=performance.now;let fake=0;performance.now=()=>fake;
  fake=20000;watchLoad(30);fake=40000;for(let k=0;k<200;k++)watchLoad(30);fake=60000;watchLoad(30);const strained=perfCap;
  fake=80000;for(let k=0;k<400;k++)watchLoad(1);fake=100000;watchLoad(1);const relaxed=perfCap;performance.now=p0;
  JSON.stringify({small,big,strained,relaxed,count:A.ants.length})`));
 assert.ok(r.big>r.small*5,JSON.stringify(r));
 assert.equal(r.strained,r.count);assert.equal(r.relaxed,300);
});

test('digging slows as the colony ages: day 1 out-digs any later day',()=>{
 const {run}=sim(21,1280,720,null,true);
 const d=JSON.parse(run(`N=10;create();const out=[];let prev=A.map.length;
  for(let day=0;day<6;day++){for(let i=0;i<86400*4;i++)stepColony(.25);out.push(A.map.length-prev);prev=A.map.length}
  JSON.stringify(out)`));
 assert.ok(d[0]>Math.max(...d.slice(2))*2,JSON.stringify(d));
});
