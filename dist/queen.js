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
  // Drawn pixel for pixel at the size the whole-farm view shows her: a long banded abdomen, over twice
  // a worker's length, so she is easy to pick out.
  const abdomen=[[-6,-14,-8],[-5,-16,-6],[-4,-18,-5],[-3,-19,-4],[-2,-19,-4],[-1,-20,-4],[0,-20,-4],[1,-19,-5],[2,-18,-6],[3,-16,-7],[4,-14,-9]];
  const bands=[[-4,-15,-15],[-3,-16,-16],[-2,-16,-16],[-1,-16,-16],[0,-16,-16],[1,-16,-16],[2,-15,-15],[-5,-11,-11],[-4,-11,-11],[-3,-12,-12],[-2,-12,-12],[-1,-12,-12],[0,-12,-12],[1,-12,-12],[2,-11,-11],[3,-11,-11],[-4,-7,-7],[-3,-7,-7],[-2,-8,-8],[-1,-8,-8],[0,-8,-8],[1,-8,-8],[2,-7,-7]];
  const chest=[[-4,0,3],[-3,-1,5],[-2,-2,5],[-1,-2,6],[0,-2,5],[1,-1,4]];
  const head=[[-5,9,11],[-4,8,12],[-3,7,13],[-2,7,13],[-1,7,13],[0,8,13],[1,9,12]];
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
    const feel=Math.round(Math.sin(time*2.4)*.7);
    const body=(dx,dy)=>{
      const line=points=>stroke(g,points.map(([a,b])=>[a+dx,b+dy]));
      for (const side of [0,1]) for (let j=0;j<3;j++) {
        const hip=j*3-1+side, f=step+((j+side)%2)*Math.PI;
        const sweep=walking?Math.round(Math.cos(f)*2):0, lift=walking?Math.round(Math.max(0,Math.sin(f))*2):0;
        const knee=hip+(j-1)*3+side, foot=hip+(j-1)*6+side*2+sweep, ground=(side?8:7)-lift;
        line([[hip,0],[knee,3-side],[foot,ground],[foot+(j===0?-1:1),ground]]);
      }
      // Belly is a separate shape. Lower just the abdomen, not the head or feet.
      rows(g,abdomen,dx,dy+lower);line([[-5,lower],[-3,-1],[0,-1]]);
      rows(g,chest,dx,dy);rows(g,head,dx,dy);g.fillRect(5+dx,-2+dy,3,2);
      line([[11,-5],[11,-8],[13,-10+feel],[16,-10+feel]]);line([[13,-3],[15,-6],[18,-6],[19,-5-feel]]);
    };
    // A white rim keeps her apart from soil, brood and the workers around her.
    g.fillStyle='#fff';for(let dy=-1;dy<=1;dy++)for(let dx=-1;dx<=1;dx++)if(dx||dy)body(dx,dy);
    g.fillStyle='#000';body(0,0);
    g.fillStyle='#fff';rows(g,bands,0,lower);g.fillRect(10,-3,1,1);g.fillRect(1,-3,2,1);
    g.restore();
  }
  globalThis.AntQueen=Object.freeze({RULES,paint,pose,advanceLay,route,clamp});
})();
