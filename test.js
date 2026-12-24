global.window={};require('./web/climate-gdp-draws.js');const input=window.letterInputs,m=require('./web/elnino-letter.js')(input);
function same(x,y,eps=1e-8){if(!(Math.abs(x-y)<eps))throw Error(x+' differs from '+y)}
const fs=require('node:fs'),path=require('node:path');
const {base,end,windows,threshold}=input.design,H=end-base;
function table(name){
 const [cols,...rows]=fs.readFileSync(path.join(__dirname,'tables',name+'.csv'),'utf8').trim().split(/\r?\n/).map(x=>x.split(','));
 return rows.map(row=>Object.fromEntries(cols.map((key,i)=>[key,isNaN(+row[i])?row[i]:+row[i]])));
}
const tests=table('figure12'),cases=table('scenarios'),win=table('prospective_designs')[0];
function additivity(v){
 same(v.cohort.length,end-2016);
 for (let i=0;i<=H;i++){
  for(const profile of [v.raw,v.adjusted]){
   const sum=profile.curves.reduce((s,c)=>s+c.levels[9+i]-c.levels[9],0);
   same(sum,profile.gross[i]);
   same(sum,profile.curves.reduce((s,c)=>s+c.sinceBase[i],0));
   for(const c of profile.curves){
     same(c.sinceBase[0],0);
     same(c.sinceBase[H],c.change);
     same(c.sinceBase[i],c.levels[9+i]-c.levels[9]);
     if(c.year>2026+i)same(c.sinceBase[i],0);
   }
   same(sum-profile.past[i],profile.gap[i]);
  }
  same(v.adjusted.gap[i],100*Math.log(v.L.level[i]/v.N.level[i]));
 }
 for(const c of v.adjusted.curves)same(c.change,v.contribution[c.year]);
 same(v.constant+v.increments.reduce((a,x)=>a+x,0),v.yearEffect);
}
let r;
for(let spec=0;spec<7;spec++){
 console.time('run');const v=m.run({spec}); console.timeEnd('run');
 same(v.L.yes,input.checks[spec]); same(v.N.yes,win.yes_N); same(v.best.cut,tests.find(x=>x.scenario===(spec?input.responses[spec].key:'Main')).best);
 console.log(spec,v.L.yes,v.best.cut);
 same(v.yearEffect,v.contribution.reduce((a,b)=>a+b,0));
 additivity(v);if(spec===0)r=v;
}
same(r.N.mean,win.mean_N);same(r.L.mean,win.mean_L);same(r.J,win.J);same(r.threshold,win.threshold);
for(const row of table('levels')){
 const k=row.year-base;
 for(const [key,v] of [['a',r.N],['b',r.L]]){
  for(const [suffix,arr] of [['_mean',v.level],['05',v.lo],['95',v.hi]])same(100*arr[k]/r.level[base],row[key+suffix],2e-6);
 }
}
for(const row of table('temperature').filter(row=>row.year>=base && row.year<=end)){
 const i=row.year;
 for(const [arr,lo,hi] of [[r.tband,row.low,row.high],[r.sband,row.slo,row.shi]]){
  same(arr[i][0],lo);same(arr[i][1],hi);
 }
}
for(const row of table('shock_years')){
 same(r.contribution[row.year??row.shock_year],row.adjusted_points);
}
for(const v of [r.N,r.L])same(v.annual.reduce((a,b)=>a+b,0),v.mean*H);
const s=m.run({gdp:{2020:2,2021:2}});
additivity(s);
same(s.N.mean,r.N.mean+(4-r.growth[2020]-r.growth[2021])/windows);
const a=m.run({temp:{2027:1.5,2028:1.2}}),b=m.run({temp:{2027:1.6,2028:1.2}});
additivity(b);same(b.shock[2027]-a.shock[2027],.1);same(b.input[2028]-a.input[2028],-input.r[1]*.1);
same(b.T[2029],a.T[2029]);same(b.T[2028],1.2);same(b.tband[2027][0],1.6);same(b.N.yes,a.N.yes);
const edit=m.run({temp:{2027:r.T[2027]+.1}});
for(let i=2027;i<=end;i++)same(edit.T[i]-r.T[i],.1*input.f[2]**(i-2027));
console.log('Checked seven responses, 2020–21 edits, temperature recursion, 90% ranges and growth distributions.');
for(const row of cases.filter(v=>v.scale===1 && [-.5,.5,.8].includes(v.shift))){
 const {shift,yes_N:n,yes_L:l,J:j,best:opt}=row;
 const x=m.run({shift});
 same(x.N.yes,n);same(x.L.yes,l);same(x.J,j);same(x.best.cut,opt);
 same(x.N.level[0],r.N.level[0]);same(x.L.mean,r.L.mean+shift);
 same(x.N.level[H]/r.N.level[H],Math.exp(H*shift/100));
 const follow=m.run({shift,follow:true});
 same(follow.threshold,opt);same(follow.J,r.J);same(follow.N.yes,r.N.yes);same(follow.L.yes,r.L.yes);
 same(follow.scenarios.find(v=>v.delta===shift).J,j);
}
for(const {scale:fraction,yes_L:p} of cases.filter(v=>v.shift===0)){
 const x=m.run({fraction});
 additivity(x);same(x.L.yes,p);
 same(x.L.mean,r.N.mean+fraction*(r.L.mean-r.N.mean));
 same(x.yearEffect,r.yearEffect*fraction);
 same(x.contribution[2027],fraction*r.contribution[2027]);
 if(!fraction && (x.best!==null||x.J)) throw Error('No unique optimum at zero response');
 for(const shift of [-1,-.2,.3,1]){
   const v=m.run({fraction,shift,follow:true});
   if(fraction){same(v.threshold,x.best.cut+shift);same(v.J,x.best.J)}
   else {same(v.threshold,threshold);same(v.J,0)}
 }
}
console.log('Checked growth shifts, both threshold modes and five response magnitudes.');

const boost=m.run({shift:.8});
additivity(boost);
console.log('Confirmed both contribution methods, the historical adjustment, the central GDP paths and the 0.8-point example.');
const full=table('annual');
same(full.length,r.annual.length);
full.forEach((row,i)=>{for(const s of ['growth','shock','measured','adjusted'])same(row[s],r.annual[i][s])});
for(const v of [r,a,b,s]){
 for(let y=2027;y<=2031;y++){
   const effect=v.annual.filter(c=>c.growth===y).reduce((x,c)=>x+c.adjusted,0);
   same(effect,v.adjusted.gross[y-2026]-v.adjusted.gross[y-2027]);
 }
}
console.log('Matched every annual cell and verified the sums after temperature and GDP edits.');
