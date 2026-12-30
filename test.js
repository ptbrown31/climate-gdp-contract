// Check the browser model against the tables written by the Python calculation.
global.window={};require('./web/climate-gdp-draws.js');const input=window.figureInputs,m=require('./web/calculation.js')(input);
function same(x,y,eps=1e-8){if(!(Math.abs(x-y)<eps))throw Error(x+' differs from '+y)}
const fs=require('node:fs'),path=require('node:path');
const {base,end,windows,threshold}=input.design,H=end-base,start=base-2017;
function table(name){
 const [cols,...rows]=fs.readFileSync(path.join(__dirname,'tables',name+'.csv'),'utf8').trim().split(/\r?\n/).map(x=>x.split(','));
 return rows.map(row=>Object.fromEntries(cols.map((key,i)=>[key,isNaN(+row[i])?row[i]:+row[i]])));
}
const total=v=>v.reduce((a,b)=>a+b,0);
const tests=table('sensitivity'),cases=table('scenarios'),win=table('prospective_designs')[0];
function additivity(v){
 same(v.cohort.at(-1),2035);
 v.sums.forEach((sum,i)=>{
  same(sum,total(v.curves.map(c=>c.levels[start+i]-c.levels[start])));
  same(sum,total(v.curves.map(c=>c.sinceBase[i])));
  same(sum-i*v.average,v.gap[i]);
  for(const c of v.curves){
   same(c.sinceBase[0],0);same(c.sinceBase[i],c.levels[start+i]-c.levels[start]);
   if(c.year>base+i)same(c.sinceBase[i],0);
  }
 });
 same(v.sums[H],v.yearEffect);
 same(v.gap[H],100*Math.log(v.L.level[H]/v.N.level[H]));
 same(total(v.curves.map(c=>c.change)),v.yearEffect);
 for(let y=base+1;y<=2035;y++)same(total(v.annual.filter(c=>c.growth===y).map(c=>c.effect)),v.sums[y-base]-v.sums[y-base-1]);
}
let r;
input.responses.forEach((e,spec)=>{
 const v=m.run({spec}),name=spec?e.key:'Main';
 same(v.L.yes,input.checks[spec]);same(v.N.yes,win.yes_N);same(v.best.cut,tests.find(x=>x.scenario===name).best);
 additivity(v);console.log(name,v.L.yes,v.best.cut);if(!spec)r=v;
});
same(r.N.mean,win.mean_N);same(r.L.mean,win.mean_L);same(r.J,win.J);same(r.threshold,win.threshold);
for(const row of table('levels')){
 const k=row.year-base;
 for(const [key,v] of [['a',r.N],['b',r.L]])
  for(const [suffix,arr] of [['_mean',v.level],['05',v.lo],['95',v.hi]])same(100*arr[k]/r.level[base],row[key+suffix],2e-6);
}
for(const row of table('temperature').filter(row=>row.year>=base && row.year<=end)){
 const [t,c]=[r.tband[row.year],r.cband[row.year]];
 same(t[0],row.low);same(t[1],row.high);same(c[0],row.change_low);same(c[1],row.change_high);
 same(r.T[row.year],row.med,.05);same(r.change[row.year],row.change);
}
// Figure 1. Effects of each change on the level of GDP, contributions since 2026, their sum and the difference.
for(const [name,first,values] of [['response_lines',2017,c=>c.levels],['growth_since_2026',base,c=>c.sinceBase]])
 for(const row of table(name))values(r.curves[row.change_year-2017]).forEach((v,i)=>same(v,row[first+i]));
for(const row of table('growth_gap')){same(r.sums[row.year-base],row.sum);same(r.gap[row.year-base],row.gap)}
for(const row of table('year_contributions')){
 same(r.curves[row.change_year-2017].change,row.contribution);same(r.change[row.change_year],row.change);same(r.T[row.change_year],row.anomaly);
}
const response=table('response');
response.forEach((row,h)=>{
 const e=input.responses[0];
 for(const [a,b] of [['temperature','temperature'],['shock','shock'],['shockLo','shock_lo95'],['shockHi','shock_hi95'],['warm','transitory'],['warmLo','transitory_lo95'],['warmHi','transitory_hi95']])same(e[a][h],row[b],1e-6);
 // The warmth that follows a shock accounts for the difference between the two responses.
 same(e.shock[h],total(e.temperature.slice(0,h+1).map((t,j)=>t*e.warm[h-j])),1e-6);
});
const full=table('annual');
same(full.length,r.annual.length);
full.forEach((row,i)=>{for(const k of ['growth','change','effect'])same(row[k],r.annual[i][k])});
console.log('Matched nine responses, the 90% ranges, every line in Figure 1 and every annual effect.');

// Edited years, growth shifts and response magnitudes.
for(const v of [r.N,r.L])same(total(v.annual),v.mean*H);
const s=m.run({gdp:{2020:2,2021:2}});
additivity(s);same(s.N.mean,r.N.mean+(4-r.growth[2020]-r.growth[2021])/windows);
const a=m.run({temp:{2027:1.5,2028:1.2}}),b=m.run({temp:{2027:1.6,2028:1.2}});
additivity(b);same(b.change[2027]-a.change[2027],.1);same(b.change[2028]-a.change[2028],-.1);
same(b.T[2029],a.T[2029]);same(b.T[2028],1.2);same(b.tband[2027][0],1.6);same(b.N.yes,a.N.yes);
const edit=m.run({temp:{2027:r.T[2027]+.1}});
for(let i=2027;i<=2035;i++)same(edit.T[i]-r.T[i],.1*input.f[2]**(i-2027));
const flat=m.run({temp:{2027:r.T[2026]}});
additivity(flat);same(flat.L.yes,tests.find(x=>x.scenario==='No 2027 rise').yes1);
for(const row of cases.filter(v=>v.scale===1 && [-.5,.5,.8].includes(v.shift))){
 const {shift,yes_N:n,yes_L:l,J:j,best:opt}=row,x=m.run({shift});
 additivity(x);same(x.N.yes,n);same(x.L.yes,l);same(x.J,j);same(x.best.cut,opt);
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
 same(x.curves[10].change,fraction*r.curves[10].change);
 if(!fraction && (x.best!==null||x.J)) throw Error('No unique optimum at zero response');
 for(const shift of [-1,-.2,.3,1]){
   const v=m.run({fraction,shift,follow:true});
   if(fraction){same(v.threshold,x.best.cut+shift);same(v.J,x.best.J)}
   else {same(v.threshold,threshold);same(v.J,0)}
 }
}
for(const [row,key] of table('warming').map((v,i)=>[v,['past','future'][i]]))same(m.run().warming[key],row.long_term_warming,1e-6);
console.log('Checked edited temperatures and growth, growth shifts, both threshold modes and six response magnitudes.');
