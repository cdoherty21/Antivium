/* Farm backups: a small JSON file the owner can keep. A file may come from anywhere, so nothing in it
   is trusted: only plain numbers, flags and lower-case words pass, and every index must be in range. */
(() => {
 'use strict';
 const FORMAT=1, LIMIT=8e6;
 function pack(farm,now){return JSON.stringify({antivium:FORMAT,saved:now,farm});}
 function plain(v,depth=0){
  if(v===null||typeof v==='boolean')return true;
  if(typeof v==='number')return Number.isFinite(v);
  if(typeof v==='string')return /^[a-z]{1,16}$/i.test(v);
  if(depth>8||typeof v!=='object')return false;
  if(Array.isArray(v))return v.every(x=>plain(x,depth+1));
  return Object.keys(v).every(k=>/^[a-z]{1,24}$/i.test(k)&&plain(v[k],depth+1));
 }
 function sound(A){
  const num=Number.isFinite, list=Array.isArray, obj=v=>!!v&&typeof v==='object'&&!list(v);
  if(!obj(A)||!list(A.map)||!list(A.ants)||!list(A.roots)||!list(A.piles))return false;
  if(![A.time,A.seed,A.food,A.rain,A.roots[0]].every(num)||A.time<0||A.food<0||A.food>1000)return false;
  if(A.map.length>20000||A.ants.length<1||A.ants.length>500||A.piles.length>1000||!A.piles.every(num))return false;
  const n=A.map.length, at=i=>Number.isInteger(i)&&i>=0&&i<n, maybe=i=>i===undefined||i===null||at(i);
  const path=p=>list(p)&&p.every(at);
  if(!A.map.every((p,i)=>obj(p)&&num(p.x)&&num(p.y)&&Math.abs(p.x)<50&&Math.abs(p.y)<50&&(p.parent===null||at(p.parent)&&p.parent<i)&&
     [p.r,p.height,p.shape,p.seeds,p.deposits].every(v=>v===undefined||num(v)&&v>=0)&&(p.r||0)<200&&(p.seeds||0)<100&&(p.deposits||0)<100))return false;
  if(!A.ants.every(u=>obj(u)&&[u.x,u.y,u.angle,u.step,u.v].every(num)&&maybe(u.node)&&
     (!u.job||obj(u.job)&&path(u.job.path)&&[u.job.to,u.job.parent,u.job.spoil].every(maybe)&&(u.job.wait===undefined||num(u.job.wait)))&&
     (!u.brood||obj(u.brood)&&path(u.brood.path)&&at(u.brood.origin)&&at(A.queen?.room))))return false;
  const c=A.colony;
  if(c!==undefined&&c!==null){
   if(!obj(c)||!at(c.root)||!at(c.anchor)||![c.jobs,c.spoil,c.pantries,c.dumps,c.rooms].every(list))return false;
   if(c.jobs.length>200||!c.jobs.every((j,i)=>obj(j)&&num(j.x)&&num(j.y)&&num(j.r)&&(j.parent==='anchor'||Number.isInteger(j.parent)&&j.parent>=0&&j.parent<i)&&(j.done===undefined||at(j.done))))return false;
   if(![c.pantries,c.dumps,c.rooms].every(path)||!c.spoil.every(z=>obj(z)&&at(z.node)))return false;
   if(c.frontier!==undefined&&!(list(c.frontier)&&c.frontier.length&&c.frontier.every(t=>obj(t)&&at(t.id)&&num(t.angle))))return false;
   if(c.fill&&!(at(c.fill.node)&&c.fill.total>0&&[c.fill.loads,c.fill.left,c.fill.r].every(num)))return false;
  }
  const q=A.queen;
  if(q&&!(obj(q)&&[q.x,q.y,q.angle].every(num)&&maybe(q.room)&&path(q.route)))return false;
  if(A.eggs!==undefined&&!(list(A.eggs)&&A.eggs.length<100&&A.eggs.every(e=>obj(e)&&num(e.id)&&(e.state==='carried'||num(e.dx)&&num(e.dy)))))return false;
  return true;
 }
 // The farm inside a backup file, or null when the text is not a usable one.
 function unpack(text){
  if(typeof text!=='string'||text.length>LIMIT)return null;
  let o;try{o=JSON.parse(text)}catch{return null}
  if(o?.antivium!==FORMAT||!plain(o.farm)||!sound(o.farm))return null;
  return o.farm;
 }
 globalThis.AntBackup=Object.freeze({pack,unpack});
})();
