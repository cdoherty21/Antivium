/* Pixel silhouettes and deterministic queen animation. No external assets or services. */
(() => {
  'use strict';
  const clamp = (v, min, max) => Math.min(max, Math.max(min, v));
  const RULES = Object.freeze({walk: 11, turn: 4.5, rest: 7, lay: 2.4, drop: 1.35, maxEggs: 8});
  function stroke(g, points) {
    for (let i=1;i<points.length;i++) {
      let [x,y]=points[i-1], [X,Y]=points[i];
      let dx=Math.abs(X-x), dy=-Math.abs(Y-y), sx=x<X?1:-1, sy=y<Y?1:-1, e=dx+dy;
      for (;;) {
        g.fillRect(x,y,1,1);
        if (x===X && y===Y) break;
        let d=e*2;
        if(d>=dy){e+=dy;x+=sx} if(d<=dx){e+=dx;y+=sy}
      }
    }
  }
  function rows(g, data, dx=0, dy=0) {
    for (const [y,l,r] of data) g.fillRect(l+dx,y+dy,r-l+1,1);
  }
  const abdomen=[[-10,-19,-11],[-9,-22,-8],[-8,-24,-6],[-7,-25,-5],[-6,-26,-4],[-5,-26,-3],[-4,-27,-3],[-3,-27,-3],[-2,-27,-3],[-1,-27,-4],[0,-26,-5],[1,-25,-6],[2,-23,-8],[3,-21,-10],[4,-18,-12]];
  const chest=[[-9,0,3],[-8,-2,5],[-7,-3,6],[-6,-4,7],[-5,-4,7],[-4,-4,8],[-3,-4,8],[-2,-4,9],[-1,-3,8],[0,-2,7],[1,-1,6],[2,0,4]];
  const head=[[-8,11,14],[-7,10,15],[-6,9,16],[-5,9,17],[-4,9,17],[-3,9,17],[-2,9,16],[-1,10,16],[0,11,14]];
  function pose(q) {
    const t=q.layTime||0;
    return q.state==='lay' ? Math.round(4 * Math.min(1,t/.7,Math.max(0,(RULES.lay-t)/.85))) : 0;
  }
  function advanceLay(q,dt,onEgg) {
    const before=q.layTime||0; q.layTime=before+dt;
    if(before<RULES.drop && q.layTime>=RULES.drop) onEgg();
    if(q.layTime>=RULES.lay-1e-9){q.state='rest';q.wait=RULES.rest;q.layTime=0;}
  }
  function route(map,from,to) {
    const left=[]; const seen=new Map();
    for(let i=from;Number.isInteger(i)&&map[i]&&!seen.has(i);i=map[i].parent){seen.set(i,left.length);left.push(i)}
    const right=[]; const walked=new Set();
    for(let i=to;Number.isInteger(i)&&map[i]&&!walked.has(i);i=map[i].parent){
      if(seen.has(i)) return left.slice(1,seen.get(i)+1).concat(right.reverse());
      walked.add(i);right.push(i);
    }
    return null;
  }
  function paint(g,x,y,{angle=0,step=0,time=0,walking=false,lower=0,scale=1}={}) {
    g.save();g.translate(Math.round(x),Math.round(y));g.rotate(angle);g.scale(scale,Math.cos(angle)<0?-scale:scale);
    g.fillStyle='#000';
    for (const side of [0,1]) for (let j=0;j<3;j++) {
      const hip=j*4-3+side, f=step+((j+side)%2)*Math.PI;
      const sweep=walking?Math.round(Math.cos(f)*2):0, lift=walking?Math.round(Math.max(0,Math.sin(f))*3):0;
      const knee=hip+(j-1)*4+side, foot=hip+(j-1)*9+side*4+sweep, ground=(side?10:7)-lift;
      stroke(g,[[hip,0],[knee,4-side],[foot,ground],[foot+(j===0?-2:2),ground]]);
    }
    // Belly is a separate shape. Lower just the abdomen, not the head or feet.
    rows(g,abdomen,-2,lower);stroke(g,[[-8,-2+lower],[-2,-2],[1,-2]]);
    rows(g,chest);rows(g,head);g.fillRect(6,-4,5,2);
    const feel=Math.round(Math.sin(time*2.4)*.7);
    stroke(g,[[11,-8],[10,-11],[10,-14+feel],[12,-16+feel],[16,-16+feel]]);
    stroke(g,[[16,-5],[19,-8],[23,-8],[25,-7-feel]]);
    g.fillStyle='#fff';
    rows(g,[[-8,-20,-16],[-7,-23,-21],[-6,-24,-24]],-2,lower);
    g.fillRect(1,-7,2,1);g.fillRect(14,-5,1,1);
    g.restore();
  }
  globalThis.AntQueen=Object.freeze({RULES,paint,pose,advanceLay,route,clamp});
})();
