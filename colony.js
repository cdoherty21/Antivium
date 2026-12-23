/* Shared excavation plans. Coordinates are in the original Home world's pixels. */
(() => {
 'use strict';
 const W=540, GROUND=88, DEEP=312, STEP=14;
 // The farm is a fixed map shown whole at one zoom: the device's 606 x 355 view at MAP_ZOOM.
 // Tunnels never leave it, so the camera never has to zoom out.
 const MAP_ZOOM=.75, MAP_W=606/MAP_ZOOM, MAP_H=355/MAP_ZOOM, MAP_SKY=72;
 const MAP=Object.freeze({left:W/2-MAP_W/2,right:W/2+MAP_W/2,top:GROUND-MAP_SKY,bottom:GROUND-MAP_SKY+MAP_H});
 const EDGE=12, DEPTH=MAP.bottom-GROUND;
 // One rendered cut represents several mandible-sized pellets, not one bite.
 const CLOCK=Object.freeze({scoopMin:65,scoopMax:135,eggRest:20*60,
     eggDays:2,larvaDays:3,pupaDays:3,day:86400,displayPopulation:80});
 function scoopSeconds(unit){return CLOCK.scoopMin+(CLOCK.scoopMax-CLOCK.scoopMin)*clamp(unit,0,1);}
 // 3.5 times the original pellets per segment: the fixed map fills in about four weeks.
 function pelletCount(job){return Math.round(3.5*(job.kind&&job.kind!=='shaft'?12+Math.round(job.r*.32):5+Math.round(job.r/4)));}
 function broodStage(age){
   return age<CLOCK.eggDays*CLOCK.day?'egg':
     age<(CLOCK.eggDays+CLOCK.larvaDays)*CLOCK.day?'larva':
     age<(CLOCK.eggDays+CLOCK.larvaDays+CLOCK.pupaDays)*CLOCK.day?'pupa':'adult';
 }
 // A full map keeps changing: workers refill an old dead end with soil, one load at a time, and the
 // colony then digs a new branch. A filled spot stays in the list, ignored, until a later dig reuses it.
 const RENEW_FROM=300;
 const filled=p=>p.kind==='filled';
 function renew(c,map,rand){
  if(map.length<RENEW_FROM)return false;
  const kids=map.map(()=>0);for(const p of map)if(p.parent!==null)kids[p.parent]++;
  const recent=c.frontier.slice(-6).map(t=>t.id),ends=[];
  map.forEach((p,i)=>{if(p.parent!==null&&!kids[i]&&p.kind!=='nursery'&&!recent.includes(i))ends.push(i)});
  if(!ends.length)return false;
  startFill(c,map,ends[Math.floor(rand()*ends.length)]);return true;
 }
 function startFill(c,map,i){
  const p=map[i],r=p.r||7,total=p.kind==='tunnel'?3:Math.max(5,Math.round(r*.8));
  for(const k of ['rooms','pantries','dumps'])c[k]=c[k].filter(v=>v!==i);
  c.frontier=c.frontier.filter(t=>t.id!==i);
  c.fill={node:i,loads:total,left:total,total,r,height:p.height||0};
 }
 function refill(c,map,i){   // a worker has tipped one load of soil in: the walls close in
  const f=c.fill;if(!f||f.node!==i)return;
  f.left=Math.max(0,f.left-1);
  const p=map[i],part=f.left/f.total;
  p.r=Math.max(6,Math.round(f.r*part));if(f.height)p.height=Math.max(5,Math.round(f.height*part));
 }
 function finishFill(c,map){
  const i=c.fill.node,p=map[i],up=p.parent;
  map[i]={x:p.x,y:p.y,parent:null,r:0,kind:'filled'};
  c.spoil=c.spoil.filter(z=>z.node!==i);delete c.fill;
  // Follow the empty tunnel back until it meets a room or a fork.
  if(map[up].kind==='tunnel'&&!map.some(q=>q.parent===up))startFill(c,map,up);
  else if(c.frontier.length<18&&!c.frontier.some(t=>t.id===up))c.frontier.push({id:up,angle:Math.PI/2,uses:0,recent:0});
 }
 const xy=(x,y)=>({x:x/W,y:y/DEEP});
 function newPlan(root){return {root,stage:0,anchor:root,laid:false,jobs:[],spoil:[],pantries:[],dumps:[],rooms:[]};}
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
    if(i===anchor||filled(map[i]))continue;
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
 function inMap(x,y,r){return x-r>=MAP.left+EDGE&&x+r<=MAP.right-EDGE&&y+r<=DEPTH-EDGE;}
 // Free soil around a point: the distance to the nearest tunnel wall, capped.
 function emptiness(map,X,Y){
  let d=60;
  for(const p of map){if(filled(p))continue;const [x,y]=point(p);d=Math.min(d,Math.hypot(x-X,y-Y)-(p.r||7));}
  return Math.max(0,d);
 }
 function grow(c,map,seed,env){
  const rand=()=>random(c,seed), range=(a,b)=>a+(b-a)*rand();

  const frontier=c.frontier;
  const needsBrood=!c.rooms.some(i=>map[i].kind==='nursery');
  const needsFood=!c.pantries.length||c.pantries.every(i=>(map[i].seeds||0)>=10);
  const needsDump=!c.dumps.length&&c.stage>=3;
  const rootX=point(map[c.root])[0];
  let left=rootX,right=rootX,deepest=0;
  for(const p of map){if(filled(p))continue;const [px,py]=point(p);left=Math.min(left,px);right=Math.max(right,px);deepest=Math.max(deepest,py);}
  // Prefer vacant soil at the flanks. As the nest broadens, occasional deeper
  // exploratory branches expose a new band. Neither side is a mirrored template.
  const width=right-left, young=c.stage<9;
  const probeDown=c.stage>=5&&rand()<(young?.16:.26);
  const shallowFork=young&&!probeDown;
  const leftWeight=clamp((right+left-2*rootX)/250,-.55,.55);
  const forkSites=frontier.filter(t=>t.id!==c.root&&t.id!==c.lastTip&&(t.uses||0)===1);
  const wantsFork=forkSites.length>0&&(c.sinceFork>=3||rand()<(shallowFork?.72:.48));
  // Later digs also branch from anywhere in the nest toward the emptiest soil, so the
  // whole map fills evenly instead of a few long runs.
  const kids=map.map(()=>0);for(const p of map)if(p.parent!==null)kids[p.parent]++;
  const infillFrom=c.stage>=4;
  let best=null;
  for(let trial=0;trial<64;trial++){
   const forking=wantsFork&&trial<48;
   const sites=forking?forkSites:frontier;
   if(trial===48&&best&&wantsFork)break;
   let t=sites[Math.floor(rand()*sites.length)],aim=null;
   if(infillFrom&&trial%4===3){
    const tx=range(MAP.left+EDGE,MAP.right-EDGE),ty=range(30,DEPTH-EDGE);
    let near=-1,nd=Infinity;
    for(let i=0;i<map.length;i++){
     if(i===c.root||filled(map[i])||kids[i]>(map[i].kind==='tunnel'?1:2))continue;
     const [px,py]=point(map[i]),d=Math.hypot(px-tx,py-ty);
     if(d<nd){nd=d;near=i}
    }
    if(near>=0){const [px,py]=point(map[near]);t={id:near,angle:Math.atan2(ty-py,tx-px),uses:0};aim=t.angle}
   }
   const [x,y]=point(map[t.id]);
   const kind=needsBrood?'nursery':needsFood?'pantry':needsDump&&rand()<.65?'spoil':
      rand()<.45?'shaft':rand()<.55?'rest':rand()<.5?'pantry':'spoil';
   const r=kind==='nursery'?range(30,34):kind==='shaft'?range(7,9):range(12,22);
   const side=rand()<.5+leftWeight*.5?-1:1;
   const sideways=side===1?range(-.43,.64):range(2.5,3.57);
   const a=aim!==null?aim+range(-.35,.35):t.id===c.root?range(.64,2.52):
     (forking||(!probeDown&&trial%4!==0))?sideways:
     probeDown&&trial%3!==0?range(.67,2.47):clamp(t.angle+range(-1.28,1.28),-.43,Math.PI+.43);
   const length=t.id===c.root?range(43,69):range(35,91);
   const b=a+range(-.77,.77);
   const X=x+length*(Math.cos(a)*.5+Math.cos(b)*.5);
   const Y=y+length*(Math.sin(a)*.5+Math.sin(b)*.5);
   const points=[[x+Math.cos(a)*length*.5,y+Math.sin(a)*length*.5],[X,Y]];
   if(points[0][1]<14||Y<r+9||!inMap(points[0][0],points[0][1],7)||!inMap(X,Y,r)||!clearRay(map,t.id,points,r))continue;
   const room=emptiness(map,X,Y);
   const spread=Math.max(0,left-X,X-right);
   const score=range(-1.3,1.3)+soil(seed,X,Y)*1.05+
      (probeDown?Math.max(0,Y-deepest)*.038:
        Math.abs(X-x)*(width<210?.031:.02)+Math.min(55,spread)*.024-Math.max(0,Y-y)*.014)-
      (shallowFork?Math.max(0,Y-114)*.021:0)-(t.uses||0)*.6+
      Math.min(1,(t.recent||0)*.25)+
      (kind==='pantry'&&env.food>0?.55:0)+(kind==='spoil'&&c.spoil.length>5?.45:0)+room*.05;
   if(!best||score>best.score)best={t,points,kind,r:Math.round(r),b,score};
  }
  if(!best){
   // The lowest tip may have untouched soil directly below it. A narrow escape
   // shaft exposes a new frontier if all sampled branches were crowded out.
   const t=frontier.reduce((a,b)=>map[a.id].y>=map[b.id].y?a:b);
   const [x,y]=point(map[t.id]),r=needsBrood?30:8,X=x+range(-11,11);
   const points=[[x,y+34],[X,y+68]];
   if(inMap(X,y+68,r)&&clearRay(map,t.id,points,r))best={t,points,kind:needsBrood?'nursery':'shaft',r,b:Math.PI/2};
  }
  if(!best){
   // No room left to dig: close off an old branch to make some, or rest and look again in an hour.
   c.jobs=[];if(!renew(c,map,rand))c.waitUntil=(env.time||0)+3600;return;
  }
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
  const p={x:job.x,y:job.y,parent,r:job.r,kind:job.kind??'tunnel',...(job.height?{height:job.height,shape:job.shape}:{})};
  let index=map.findIndex((q,k)=>k>parent&&filled(q));
  if(index<0)index=map.push(p)-1;else map[index]=p;
  job.done=index;delete job.claim;
  if(c.strategy===2){
   for(const j of c.jobs)if(j.parent===job.key)j.activity=(job.activity||0)*.45+1;
  }
  if(!job.hauled)c.spoil.push({node:index});
  if(job.kind&& !['hub','shaft'].includes(job.kind))c.rooms.push(index);
  if(job.kind==='pantry')c.pantries.push(index);
  if(job.kind==='spoil')c.dumps.push(index);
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
  if(c.fill){   // true: a tunnel has just closed
   if(c.fill.loads>0||env.busy?.(c.fill.node))return;
   finishFill(c,map);return true;
  }
  if(!c.jobs.every(j=>j.done!==undefined))return;
  if(c.waitUntil!==undefined){if((env.time||0)<c.waitUntil)return;delete c.waitUntil}
  const end=c.jobs.at(-1);
  if(end){
   c.stage++;c.lastTip=end.done;
   c.frontier.push({id:end.done,angle:end.angle,recent:3});
   // Keep recent branches and the deepest tip available, not an ever-growing
   // list of exhausted sites.
   if(c.frontier.length>18){
    const down=c.frontier.reduce((a,b)=>map[a.id].y>=map[b.id].y?a:b);
    c.frontier=[...new Set([down,...c.frontier.slice(-16)])];
   }
  }
  grow(c,map,seed,env);
 }
 // The fixed camera: the whole map, centred, as large as the view allows.
 function home(vw,vh){return {x:(MAP.left+MAP.right)/2,y:(MAP.top+MAP.bottom)/2,z:Math.min(vw/MAP_W,vh/MAP_H)};}
 globalThis.ColonyPlan=Object.freeze({W,GROUND,DEEP,MAP,CLOCK,scoopSeconds,pelletCount,broodStage,newPlan,advance,pickJob,excavate,refill,home});
})();
