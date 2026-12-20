/* Shared excavation plans. Coordinates are in the original Home world's pixels. */
(() => {
 'use strict';
 const W=540, GROUND=88, DEEP=312, STEP=14;
 // One rendered cut represents several mandible-sized pellets, not one bite.
 // The whole arc (dig-out and population growth) is tuned to about a month,
 // with the fastest change in the first days. Brood timings are at 24 °C.
 const CLOCK=Object.freeze({scoopMin:65,scoopMax:135,eggRest:20*60,
     eggDays:1.5,larvaDays:1.7,pupaDays:1.3,day:86400,displayPopulation:300,
     digTaper:.1}); // pause after each branch = colony age × digTaper, at most a day
 function scoopSeconds(unit){return CLOCK.scoopMin+(CLOCK.scoopMax-CLOCK.scoopMin)*clamp(unit,0,1);}
 function pelletCount(job){return job.kind&&job.kind!=='shaft'?12+Math.round(job.r*.32):5+Math.round(job.r/4);}
 function broodStage(age){
   return age<CLOCK.eggDays*CLOCK.day?'egg':
     age<(CLOCK.eggDays+CLOCK.larvaDays)*CLOCK.day?'larva':
     age<(CLOCK.eggDays+CLOCK.larvaDays+CLOCK.pupaDays)*CLOCK.day?'pupa':'adult';
 }
 const xy=(x,y)=>({x:x/W,y:y/DEEP});
 function newPlan(root){return {root,stage:0,anchor:root,laid:false,jobs:[],spoil:[],pantries:[],dumps:[],rooms:[],unlocked:false};}
 function route(map,from,to){return AntQueen.route(map,from,to);}
 // A frontier grows in short bursts, not paired tiers. Published excavations
 // remain a tree so workers and the queen can keep using their saved routes.
 function random(c,seed){
  let z=c.rng=((c.rng??(seed^0x28d56a31))+0x6d2b79f5)|0;
  z=Math.imul(z^z>>>15,z|1);z^=z+Math.imul(z^z>>>7,z|61);
  return ((z^z>>>14)>>>0)/4294967296;
 }
 const clamp=(v,l,h)=>Math.max(l,Math.min(h,v));
 const point=p=>[p.x*W,p.y*DEEP];
 function soil(seed,x,y){
  // Smooth seed-specific bands of more/less workable soil.
  return Math.sin(x*.031+y*.021+seed%79)*Math.cos(y*.048-x*.012+seed%41);
 }
 function clearRay(map,anchor,points,r){
  let [px,py]=point(map[anchor]);
  for(const [x,y] of points){
   for(let i=0;i<map.length;i++){
    if(i===anchor)continue;
    const [ax,ay]=point(map[i]);
    // Ignore the existing junction collar, but never intersect distant tunnels.
    if(Math.hypot(ax-map[anchor].x*W,ay-map[anchor].y*DEEP)<17)continue;
    const dx=x-px,dy=y-py,f=clamp(((ax-px)*dx+(ay-py)*dy)/(dx*dx+dy*dy||1),0,1);
    const existing=map[i].r||7;
    if(Math.hypot(ax-px-dx*f,ay-py-dy*f)<existing+9)return false;
    if(Math.hypot(ax-points.at(-1)[0],ay-points.at(-1)[1])<existing+r+4)return false;
   }
   px=x;py=y;
  }
  return true;
 }
 function grow(c,map,seed,env){
  const rand=()=>random(c,seed), range=(a,b)=>a+(b-a)*rand();
  // Branches must stay inside the visible Home area so a finished nest fills
  // the screen exactly, with nothing hidden past its edges.
  const box=frame(env);
  const inside=(X,Y,r)=>X-r>=box.left&&X+r<=box.right&&Y+r<=box.bottom;

  const frontier=c.frontier;
  const needsBrood=!c.rooms.some(i=>map[i].kind==='nursery');
  const needsFood=!c.pantries.length||c.pantries.every(i=>(map[i].seeds||0)>=10);
  const needsDump=!c.dumps.length&&c.stage>=3;
  const rootX=point(map[c.root])[0];
  let left=rootX,right=rootX,deepest=0;
  for(const p of map){const [px,py]=point(p);left=Math.min(left,px);right=Math.max(right,px);deepest=Math.max(deepest,py);}
  // Each colony has its own preferred shape (some broad, some deep) drawn
  // from its seed. Branches are aimed anywhere from sideways to straight down,
  // and the score favours whichever dimension is lagging that target, plus
  // open soil away from existing tunnels, so growth stays balanced but varied.
  const temper=((Math.imul(seed^0x5bd1e995,2654435761)>>>0)/4294967296);
  const aspect=.85+.7*temper; // >1 favours breadth, <1 favours depth
  const half=Math.max(rootX-left,right-rootX,1);
  const lag=clamp((half/(W/2))-(deepest/DEEP)*aspect,-1,1); // >0: too broad, dig deeper
  const sideBias=clamp((right+left-2*rootX)/250,-.55,.55); // fill the thinner flank
  const forkSites=frontier.filter(t=>t.id!==c.root&&t.id!==c.lastTip&&(t.uses||0)===1);
  const wantsFork=forkSites.length>0&&(c.sinceFork>=3||rand()<.55);
  const vacancy=(X,Y)=>{let m=80;for(const p of map){const [px,py]=point(p);m=Math.min(m,Math.hypot(px-X,py-Y)-(p.r||7))}return Math.max(0,m)};
  let best=null;
  for(let trial=0;trial<64;trial++){
   const forking=wantsFork&&trial<48;
   const sites=forking?forkSites:frontier;
   if(trial===48&&best&&wantsFork)break;
   const t=sites[Math.floor(rand()*sites.length)];
   const [x,y]=point(map[t.id]);
   const kind=needsBrood?'nursery':needsFood?'pantry':needsDump&&rand()<.65?'spoil':
      rand()<.45?'shaft':rand()<.55?'rest':rand()<.5?'pantry':'spoil';
   const r=kind==='nursery'?range(22,28):kind==='shaft'?range(7,9):range(12,22);
   // Fresh headings cover the whole lower half-circle; continuations bend from
   // the tip's heading. Left/right is chosen against whichever flank is fuller.
   const fresh=forking||trial%2===0;
   const flip=rand()<.5+sideBias*.5;
   const lower=range(-.43,Math.PI/2);
   const a=t.id===c.root?range(.64,2.52):
     fresh?(flip?Math.PI-lower:lower):clamp(t.angle+range(-1.1,1.1),-.43,Math.PI+.43);
   const length=t.id===c.root?range(43,69):range(35,91);
   const b=a+range(-.6,.6);
   const X=x+length*(Math.cos(a)*.5+Math.cos(b)*.5);
   const Y=y+length*(Math.sin(a)*.5+Math.sin(b)*.5);
   const points=[[x+Math.cos(a)*length*.5,y+Math.sin(a)*length*.5],[X,Y]];
   if(points[0][1]<14||Y<r+9||!inside(...points[0],8)||!inside(X,Y,r)||!clearRay(map,t.id,points,r))continue;
   const grewDown=Math.max(0,Y-deepest)/DEEP, grewOut=Math.max(0,left-X,X-right)/(W/2);
   const score=range(-1.1,1.1)+soil(seed,X,Y)*.9+
      lag*(grewDown-grewOut)*18+Math.min(60,vacancy(X,Y))*.03-
      (t.uses||0)*.6+Math.min(1,(t.recent||0)*.25)+
      (kind==='pantry'&&env.food>0?.55:0)+(kind==='spoil'&&c.spoil.length>5?.45:0);
   if(!best||score>best.score)best={t,points,kind,r:Math.round(r),b,score};
  }
  if(!best){
   // Nothing fit this time. Retry later from a fresh sample of older tunnels;
   // after several misses in a row the colony has filled its frame.
   c.misses=(c.misses||0)+1;c.retryAt=(env.time||0)+600;c.jobs=[];
   if(c.misses>=6){c.mature=true;return;}
   const pool=map.map((p,id)=>id).filter(id=>id!==c.root);
   for(let k=0;k<12&&pool.length;k++){const id=pool.splice(Math.floor(rand()*pool.length),1)[0];if(!frontier.some(f=>f.id===id))frontier.push({id,angle:range(-.4,Math.PI+.4),uses:0});}
   return;
  }
  c.misses=0;
  const {t,points,kind,r,b}=best;
  c.sinceFork=(t.uses||0)>0?0:(c.sinceFork||0)+1;
  c.anchor=t.id;t.uses=(t.uses||0)+1;t.recent=0;
  if(t.uses>=2)c.frontier=frontier.filter(v=>v!==t);
  let [x,y]=point(map[t.id]),parent='anchor';
  c.jobs=[];
  for(const [X,Y] of points){
   const n=Math.ceil(Math.hypot(X-x,Y-y)/STEP);
   for(let k=1;k<=n;k++){
    const key=c.jobs.length;
    c.jobs.push({...xy(x+(X-x)*k/n,y+(Y-y)*k/n),parent,key,r:Math.round(range(6,9)),activity:0});
    parent=key;
   }
   x=X;y=Y;
  }
  Object.assign(c.jobs.at(-1),{kind,r,angle:b,
     ...(kind==='shaft'?{}:{height:Math.round(r*range(.66,.84)),shape:Math.floor(range(1,0x7fffffff))})});
  c.laid=true;
 }
 function frame(env){
  const b=env.box||{};
  return {left:Math.max(4,b.left??0),right:Math.min(W-4,b.right??W),bottom:Math.min(DEEP-4,b.bottom??DEEP)};
 }
 // A mature colony stops adding tunnels. It still re-digs cave-ins and slowly
 // widens rooms where the soil allows, one small job at a time.
 function upkeep(c,map,seed,env){
  const box=frame(env), kids=new Array(map.length).fill(0);
  for(const p of map)if(Number.isInteger(p.parent))kids[p.parent]++;
  const roomy=(i,r)=>{const [x,y]=point(map[i]);if(x-r<box.left||x+r>box.right||y+r>box.bottom||y-r<6)return false;
   const gp=map[map[i].parent]?.parent;for(let k=0;k<map.length;k++){if(k===i||k===map[i].parent||k===gp||map[k].parent===i)continue;const [ax,ay]=point(map[k]);if(Math.hypot(ax-x,ay-y)<r+(map[k].r||7)+3)return false}return true};
  let target=map.findIndex(p=>p.slump),r=target>=0?map[target].slump:0;
  if(target<0){
   const rooms=c.rooms.filter(i=>map[i]&&map[i].r<28&&roomy(i,map[i].r+1));
   if(rooms.length){target=rooms[Math.floor(random(c,seed)*rooms.length)];r=map[target].r+1;}
  }
  if(target<0||c.mature)c.retryAt=(env.time||0)+(c.mature?(4+8*random(c,seed))*3600:600);
  if(target<0)return;
  c.anchor=target;
  c.jobs=[{x:map[target].x,y:map[target].y,parent:'anchor',key:0,r,enlarge:target,kind:map[target].kind==='tunnel'?undefined:map[target].kind,activity:0}];
 }
 function slump(c,map,rand){
  // Rain softens the soil: one dead-end tunnel partly caves in.
  const kids=new Array(map.length).fill(0);for(const p of map)if(Number.isInteger(p.parent))kids[p.parent]++;
  // Prefer dead ends; otherwise any passage segment (rooms are left intact).
  const open=map.map((p,i)=>i).filter(i=>i!==c.root&&!map[i].slump&&['tunnel','shaft'].includes(map[i].kind??'tunnel')&&map[i].y>.08);
  const leaves=open.filter(i=>!kids[i]),ends=leaves.length?leaves:open;
  if(!ends.length)return null;
  const i=ends[Math.floor(rand()*ends.length)],p=map[i];
  p.slump=p.r;p.r=Math.max(3,Math.round(p.r*.45));
  return i;
 }
 function pickJob(c,map,node,worker){
  let best=null, score=Infinity;
  for(const j of c.jobs){
   if(j.done!==undefined||j.claim!==undefined)continue;
   const parent=j.parent==='anchor'?c.anchor:c.jobs[j.parent].done;
   if(parent===undefined)continue;
   const path=route(map,node,parent);if(path===null)continue;
   const cost=path.length+(j.kind==='nursery'?-2:0)-Math.min(3,j.activity||0)*.4;
   if(cost<score){score=cost;best={j,parent,path}}
  }
  if(best)best.j.claim=worker;
  return best;
 }
 function excavate(c,map,job,parent,worker){
  if(job.claim!==worker||job.done!==undefined)return null;
  if(job.enlarge!==undefined){
   const p=map[job.enlarge];p.r=job.r;delete p.slump;if(p.height)p.height=Math.round(job.r*.75);
   job.done=job.enlarge;delete job.claim;if(!job.hauled)c.spoil.push({node:job.enlarge});
   return {p,index:job.enlarge};
  }
  const p={x:job.x,y:job.y,parent,r:job.r,kind:job.kind??'tunnel',...(job.height?{height:job.height,shape:job.shape}:{})};
  const index=map.push(p)-1;
  job.done=index;delete job.claim;
  if(c.strategy===2){
   for(const j of c.jobs)if(j.parent===job.key)j.activity=(job.activity||0)*.45+1;
  }
  if(!job.hauled)c.spoil.push({node:index});
  if(job.kind&& !['hub','shaft'].includes(job.kind))c.rooms.push(index);
  if(job.kind==='pantry')c.pantries.push(index);
  if(job.kind==='spoil')c.dumps.push(index);
  if(p.x*W-p.r<0||p.x*W+p.r>W||GROUND+p.y*DEEP+p.r>GROUND+DEEP)c.unlocked=true;
  return {p,index};
 }
 function advance(c,map,seed,env={}){
  if(c.strategy!==2){
   // Finish any older plan already in progress, then switch without moving
   // tunnels, brood, the queen, or invalidating workers' outstanding jobs.
   if(c.jobs.some(j=>j.done===undefined)){
    if(!c.legacyDraining){
     c.legacyDraining=true;
     for(const j of c.jobs)if(j.done===undefined)j.activity=0;
    }
    return;
   }
   c.strategy=2;
   const candidates=[c.root,...c.rooms.slice(-8),...c.jobs.filter(j=>j.kind==='shaft').map(j=>j.done)];
   c.frontier=[...new Set(candidates)].filter(i=>map[i]).map(id=>({id,angle:Math.PI/2,uses:0}));
   grow(c,map,seed,env);return;
  }
  if(!c.jobs.every(j=>j.done!==undefined))return;
  const end=c.jobs.at(-1);
  if(end&&end.enlarge===undefined&&!end.counted){
   end.counted=true;c.stage++;c.lastTip=end.done;
   // Digging is brisk at first and eases off as the colony ages, like real
   // excavation rates that decay over time.
   if(Number.isFinite(env.time))c.retryAt=Math.max(c.retryAt||0,env.time+Math.min(env.time*CLOCK.digTaper,CLOCK.day));
   c.frontier.push({id:end.done,angle:end.angle,recent:3});
   // Keep recent branches and the deepest tip available, not an ever-growing
   // list of exhausted sites.
   if(c.frontier.length>18){
    const down=c.frontier.reduce((a,b)=>map[a.id].y>=map[b.id].y?a:b);
    c.frontier=[...new Set([down,...c.frontier.slice(-16)])];
   }
  }
  if((c.retryAt||0)>(env.time||0))return;
  // Cave-ins are re-dug before new soil is opened.
  if(c.mature||map.some(p=>p.slump)){upkeep(c,map,seed,env);return;}
  grow(c,map,seed,env);
 }
 function fit(bounds,vw,vh,base){
  const spanX=Math.max(W,bounds.right-bounds.left+48),spanY=Math.max(GROUND+DEEP,bounds.bottom+46);
  return Math.min(base,vw/spanX,vh/spanY);
 }
 function home(vw,vh){return {x:W/2,y:(GROUND+DEEP)/2,z:Math.max(vw/W,vh/(GROUND+DEEP))};}
 globalThis.ColonyPlan=Object.freeze({W,GROUND,DEEP,CLOCK,scoopSeconds,pelletCount,broodStage,newPlan,advance,pickJob,excavate,fit,home,slump:(c,map,seed)=>slump(c,map,()=>random(c,seed))});
})();
