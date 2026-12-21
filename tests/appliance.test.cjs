const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const ctx=vm.createContext({});vm.runInContext(fs.readFileSync('dist/appliance.js','utf8'),ctx);
const {RULES,nature,machine,step}=ctx.AntAppliance;
// Drive the machine for `seconds` with fixed inputs; return every event seen.
function hold(m,input,seconds,dt=.05){const ev=[];for(let t=0;t<seconds-1e-9;t+=dt)ev.push(...step(m,input,dt));return ev}

test('first plug-in stays dark; a short power press goes back to sleep',()=>{
 const m=machine(false);assert.equal(m.state,'off');
 const ev=hold(m,{power:true},1.2).concat(hold(m,{},.1));
 assert.deepEqual([...ev],['sleep']);assert.equal(m.state,'off');assert.equal(m.light,0);
});
test('holding power 2 s wakes into the logo, then fades into the farm',()=>{
 const m=machine(false);
 assert.deepEqual([...hold(m,{power:true},RULES.holdOn)],['wake']);assert.equal(m.scene,'logo');
 // Still holding after wake must not start a power-off.
 hold(m,{power:true},1);assert.equal(m.state,'logo');
 const ev=hold(m,{},RULES.logo+RULES.fade);assert.ok(ev.includes('enter-farm'));
 hold(m,{},.2);assert.equal(m.state,'farm');assert.equal(m.light,1);
});
test('plugging in after an unplug while on boots straight to the logo',()=>{
 const m=machine(true);assert.deepEqual([...step(m,{},.05)],['wake']);assert.equal(m.scene,'logo');
});
test('holding power in the farm fades, saves and sleeps at 3 s; letting go early cancels',()=>{
 const m=machine(true);hold(m,{},RULES.logo+RULES.fade+.2);
 hold(m,{power:true},1.5);assert.ok(m.light>.4&&m.light<.6);
 hold(m,{},.1);assert.equal(m.light,1);assert.equal(m.state,'farm');
 const ev=hold(m,{power:true},RULES.holdOff);assert.deepEqual([...ev],['save','sleep']);
 assert.equal(m.state,'off');
 // The same, still-held press must not turn it straight back on.
 assert.deepEqual([...hold(m,{power:true},3)],[]);assert.equal(m.state,'off');
});
test('reset: bar after 1 s, wipe at 5 s, early release cancels, ignored while off',()=>{
 const m=machine(true);hold(m,{},RULES.logo+RULES.fade+.2);
 hold(m,{reset:true},.9);assert.equal(m.bar,null);
 hold(m,{reset:true},1.1);assert.ok(m.bar>0&&m.bar<.5);
 hold(m,{},.1);assert.equal(m.bar,null);assert.equal(m.state,'farm');
 assert.deepEqual([...hold(m,{reset:true},RULES.resetHold)],['reset']);assert.equal(m.scene,'logo');
 const off=machine(false);assert.deepEqual([...hold(off,{reset:true},6)],[]);
});
test('autosave fires once a minute while the farm runs',()=>{
 const m=machine(true);hold(m,{},RULES.logo+RULES.fade+.2);
 const saves=hold(m,{},180,.5).filter(e=>e==='save').length;assert.equal(saves,3);
});
test('nature: seeds within 40 min, rain within 3 h, deterministic per seed, capped',()=>{
 const run=seed=>{const A={seed,time:0,food:0,rain:0},log=[];
  for(let t=0;t<3*86400;t+=10){A.time=t;A.rain=Math.max(0,A.rain-10);for(const e of nature(A))log.push(e+'@'+t);assert.ok(A.food<=RULES.seedsMax)}
  return log};
 const a=run(42),b=run(42),c=run(43);
 assert.deepEqual(a,b);assert.notDeepEqual(a,c);
 const first=k=>+a.find(e=>e.startsWith(k)).split('@')[1];
 assert.ok(first('seeds')<=40*60&&first('seeds')>=20*60);assert.ok(first('rain')<=3*3600);
 assert.ok(a.filter(e=>e.startsWith('rain')).length>=4);
});
test('index.html wires appliance mode without changing the normal app',()=>{
 const html=fs.readFileSync('dist/index.html','utf8');
 assert.match(html,/<script src="\.\/appliance\.js"><\/script>/);
 assert.match(html,/if\(APPLIANCE\)AntAppliance\.nature\(A\)/);
 assert.match(html,/if\(!APPLIANCE\)\{setInterval\(store,10000\)/);
});
