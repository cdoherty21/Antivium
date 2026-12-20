const fs=require('node:fs'),vm=require('node:vm');
const psrc=fs.readFileSync('dist/colony.js','utf8');
const bsrc=fs.readFileSync('dist/biology.js','utf8'),qsrc=fs.readFileSync('dist/queen.js','utf8'),src=fs.readFileSync('dist/index.html','utf8').split('<script>').at(-1).split('</script>')[0];
function sim(seed=10, width=870, height=600, save=null, realPace=false){
 const draw=new Proxy({}, {get:(t,k)=>t[k]??(()=>{}),set:(t,k,v)=>(t[k]=v,true)});
 const element=()=>({children:[],getContext:()=>draw,addEventListener(){},append(x){this.children.push(x)},setAttribute(key,value){this[key]=value},focus(){this.focused=true}});
 const els={};const storage=new Map(save?[['antarium-mono-1',save]]:[]);
 const ctx=vm.createContext({document:{getElementById:id=>els[id]??(els[id]=element()),createElement:element,querySelector:id=>els[id]??(els[id]=element()),hidden:false},localStorage:{getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v)},setInterval(){},clearTimeout(){},setTimeout(){},requestAnimationFrame(){},performance:{now:()=>0},innerWidth:width,innerHeight:height});
 const run=s=>vm.runInContext(s,ctx);
 run('let rng='+seed+'; Math.random=()=>((rng=Math.imul(1664525,rng)+1013904223|0)>>>0)/4294967296');
 run(qsrc);run(bsrc);
 // Existing routing and animation tests exercise full sequences with shorter
 // durations. Real-clock tests below execute the unmodified production scripts.
 run(realPace?psrc:psrc.replace('scoopMin:65,scoopMax:135,eggRest:20*60','scoopMin:.17,scoopMax:.3,eggRest:12').replace(/function pelletCount\(job\)\{[^}]+\}/,'function pelletCount(job){return 1;}'));
 run(realPace?src:src.replace("q.state='orient';q.wait=90","q.state='orient';q.wait=3"));
 // A wall clock that starts at 09:00 and advances with the colony, for reproducible runs.
 run('localSeconds=()=>(9*3600+(A?A.time:0))%86400');
 return {run, save:()=>storage.get('antarium-mono-1')};
}
module.exports={sim};
