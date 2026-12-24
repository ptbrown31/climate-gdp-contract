(function(){
"use strict";
const $=s=>document.querySelector(s), data=window.letterInputs;
const {run,chance,years}=letterModel(data);
const K='#162d40',G='#556b79',B='#1466b0',O='#bf4d16',A='#007669',L='#dce4e8';
const fmt=(x,k=2)=>x.toFixed(k).replace('-','−'), signed=(x,k=2)=>(x>0?'+':'')+fmt(x,k), pct=v=>Math.round(v*100)+'%';
const future=years(2026,2031), period=years(2027,2031);
let state={temp:{},gdp:{},spec:0,shift:0,fraction:1,follow:false}, focus=2027, firstYear=+document.body.dataset.start||1990,R,focusBack,active=false;
const tip=$('#letterTip'),panel=$('#fig2');
function hover(e,str){
  tip.textContent=R&&R.fraction!==1&&e.target?.closest?.('#plot9,#fig2')?str.replace(/Large   /g,'Scaled response   '):str;tip.hidden=false;
  tip.style.left=Math.max(6,Math.min(innerWidth-tip.offsetWidth-7,e.clientX+14))+'px';
  tip.style.top=(e.clientY>tip.offsetHeight+20?e.clientY-tip.offsetHeight-10:e.clientY+14)+'px';
}
function hide(){tip.hidden=true}
function node(parent,tag,attrs={},text){
  const q=document.createElementNS('http://www.w3.org/2000/svg',tag);
  for(const [k,v] of Object.entries(attrs))if(v!=null)q.setAttribute(k,v);
  if(text!=null)q.textContent=text;
  parent.append(q);return q;
}
function brush(svg){
 const text=(x,y,s,c=K,size=13,w=400,align='start')=>node(svg,'text',{x,y,fill:c,'font-size':size,'font-weight':w,'text-anchor':align},s);
 const line=(x1,y1,x2,y2,c=L,w=1,dash)=>node(svg,'line',{x1,y1,x2,y2,stroke:c,'stroke-width':w,'stroke-dasharray':dash});
 const box=(x,y,width,height,fill,opacity=1)=>node(svg,'rect',{x,y,width,height,fill,opacity});
 const dot=(cx,cy,r,fill,stroke='white',w=1)=>node(svg,'circle',{cx,cy,r,fill,stroke,'stroke-width':w});
 const path=(pts,stroke,w=1.9,dash,fill='none',opacity=1)=>node(svg,'path',{d:pts.map(([x,y],i)=>(i?'L':'M')+x.toFixed(2)+' '+y.toFixed(2)).join(''),stroke,'stroke-width':w,'stroke-linejoin':'round','stroke-dasharray':dash,fill,opacity});
 const band=(xx,lo,hi,c)=>path(xx.map((x,i)=>[x,hi[i]]).concat(xx.map((x,i)=>[x,lo[i]]).reverse()),'none',0,'',c,.14);
 return {text,line,box,dot,path,band};
}
const scale=(a,b,c,d)=>v=>c+(v-a)*(d-c)/(b-a);
function marks(lo,hi,step){let q=[];for(let i=Math.ceil(lo/step);i<=Math.floor(hi/step);i++)q.push(+(step*i).toFixed(3));return q}
function edit(kind,t,v,keyboard=false){
  if(active)return;
  if(v==null)delete state[kind][t];else state[kind][t]=v;
  if(kind==='temp'&&t>=2017)focus=t;
  focusBack=keyboard?'#'+kind+t:null;hide();schedule();
}
function handle(kind,t,x,y,value,width){
  const temp=kind==='temp',step=temp?.01:.1,lo=temp?-1:-10,hi=temp?3:12;
  const unit=temp?' °C':'%',fixed=state[kind][t]!=null;
  const g=node(panel,'g',{id:kind+t,class:'grip',role:'slider',tabindex:0,'aria-label':t+(temp?' temperature':' growth'),
    'aria-valuemin':lo,'aria-valuemax':hi,'aria-valuenow':+value.toFixed(5),'aria-orientation':'vertical','aria-valuetext':fmt(value)+unit});
  const yy=y(value),w=Math.min(13,width*.46),vstr=v=>fmt(v,temp?2:1)+unit;
  node(g,'ellipse',{cx:x,cy:yy,rx:w,ry:12,fill:'transparent'});
  const att={class:'dot',stroke:fixed?'white':K,'stroke-width':1.5,fill:fixed?A:'white'};
  const mark=temp?node(g,'circle',{...att,cx:x,cy:yy,r:fixed?5:4}):
    node(g,'rect',{...att,x:x-w*.58,y:yy-2.6,width:w*1.16,height:5.2,rx:2.6});
  const info=()=>t+'    '+vstr(value)+(fixed?'   ·   edited':'')+'\n'+(temp?
    (R.tband[t]&&!fixed?'Middle 90% of temperatures   '+fmt(R.tband[t][0],3)+' to '+fmt(R.tband[t][1],3)+' °C\n':'')+'Reference   '+fmt(R.reference[t],3)+' °C\nShock   '+signed(R.shock[t],3)+' °C\nAdjusted   '+signed(R.input[t],3)+' °C':
    'Annual GDP per capita growth'+(t>=1995?'\nFive-year average   '+fmt(R.rolling[t])+'%':''));
  const bounded=v=>+Math.max(lo,Math.min(hi,Math.round(v/step)*step)).toFixed(2);
  let drag;
  g.onpointerdown=e=>{
    if(!e.isPrimary||e.button!==0||active)return;
    e.preventDefault();g.setPointerCapture(e.pointerId);
    drag={id:e.pointerId,start:e.clientY,unit:panel.getScreenCTM().d*(y(1)-y(0))};hover(e,info());
  };
  g.onpointermove=e=>{
    if(!drag){if(e.pointerType==='mouse')hover(e,info());return}
    const dy=e.clientY-drag.start;if(Math.abs(dy)<2&&drag.v==null)return;
    drag.v=bounded(value+dy/drag.unit);
    mark.setAttribute('transform','translate(0 '+(y(drag.v)-yy)+')');
    hover(e,t+'    '+vstr(drag.v)+'\nRelease to recalculate');
  };
  function finish(ok){
    if(!drag)return;
    const {id,v}=drag;drag=null;
    if(g.hasPointerCapture(id))g.releasePointerCapture(id);
    mark.removeAttribute('transform');hide();if(ok&&v!=null)edit(kind,t,v);
  }
  g.onpointerup=()=>finish(true);g.onpointercancel=g.onlostpointercapture=()=>finish(false);
  g.onpointerleave=()=>{if(!drag)hide()};
  g.onkeydown=e=>{
    if(e.key==='Escape'){finish(false);return}
    const delta={ArrowUp:1,ArrowRight:1,ArrowDown:-1,ArrowLeft:-1,PageUp:10,PageDown:-10}[e.key];
    if(!delta&&!['Delete','Backspace','Home','End'].includes(e.key))return;
    e.preventDefault();edit(kind,t,delta?bounded(value+step*delta):e.key==='Home'?lo:e.key==='End'?hi:null,true);
  };
}
function draw(){
 const {text,line,box,dot,path,band}=brush(panel);
 panel.replaceChildren();
 const {N,L:large,reference:T0,T,input,shock,growth,level,rolling,clean,tband,sband}=R;
 // The viewport affects only calendar-year panels. All estimates still use the entire sample.
 const first=firstYear,ts=years(first,2031),obs=ts.filter(t=>t<=2025),growthYears=obs.filter(t=>t>1990);
 const projected=future.filter(t=>t>=first),x=scale(first-.55,2031.55,61,790),w=x(1)-x(0);
 const ticks=[first];
 const step=w>=44?1:w>=22?2:5;
 for(let y=first+1;y<2031;y++){
   if(y%step===0 && x(y)-x(ticks.at(-1))>=42 && x(2031)-x(y)>=42)ticks.push(y);
 }
 ticks.push(2031);
 const tracked=focus<first?Math.max(first,2027):focus;
 const weatherYear=Math.max(2027,first);
 const side=818;
 function row(id,title,top,bot,lo,hi,step){
    const y=scale(lo,hi,bot,top);
    line(0,top-36,1066,top-36);
    text(6,top-13,id,A,17,700);text(61,top-13,title,K,15,650);
    box(Math.max(61,x(2025.5)),top,x(2031.5)-Math.max(61,x(2025.5)),bot-top,'#f0f4f6');
    for(const v of marks(lo,hi,step)){line(61,y(v),790,y(v),v?L:'#a8b7c0');text(50,y(v)+4,String(v).replace('-','−'),G,12,400,'end')}
    ticks.forEach(t=>text(x(t),bot+16,t,G,11.5,450,'middle').setAttribute('data-year',t));
    if(id!=='d')line(802,top,802,bot,L);
    return y;
 }
 function key(x,y,c,s,dash){
   line(x,y-4,x+21,y-4,c,2.3,dash);text(x+27,y,s,G,12.5,500)
 }
 const ty=ts.flatMap(t=>[T[t],T0[t],...(tband[t]||[])]);
 const a=row('a','Global temperature anomaly relative to 1901–2000 (°C)',53,186,Math.min(.15,...ty)-.07,Math.max(1.8,...ty)+.09,.5);
 const sim=future.filter(t=>t>=first);
 band(sim.map(x),sim.map(t=>a(tband[t][0])),sim.map(t=>a(tband[t][1])),G);
 for(const t of ts)line(x(t),a(T0[t]),x(t),a(T[t]),A,1.1);
 path(ts.map(t=>[x(t),a(T0[t])]),A,1.8,'4 3');path(ts.filter(t=>t<=2026).map(t=>[x(t),a(T[t])]),K);
 path([...future].filter(t=>t>=first).map(t=>[x(t),a(T[t])]),K,1.7,'5 3');
 if(first<=2027)line(x(2027),a(tband[2027][0]),x(2027),a(tband[2027][1]),K,1.4);
 key(side,67,K,'Annual temperature');key(side,90,A,'Reference','4 3');
 text(side,126,weatherYear+(weatherYear===2027&&state.temp[2027]==null?' forecast':' temperature'),G,13.2);text(side,153,fmt(T[weatherYear],3)+' °C',K,24,630);
 text(side,176,state.temp[weatherYear]!=null?'Fixed in every path':'Mean of 50,000 paths',G,12);
 ts.forEach(t=>handle('temp',t,x(t),a,T[t],w));
 const ss=ts.flatMap(t=>[shock[t],input[t],...(sband[t]||[])]);
 const low=Math.min(-.27,...ss)-.03,high=Math.max(.46,...ss)+.04;
 const b=row('b','Temperature shocks (°C)',256,374,low,high,high-low>1.35?.5:.2);
 dot(349,238,4.1,'white',K,1.6);text(360,243,'Published',G,12.5);
 key(489,243,'#7b909d','Measured');key(606,243,A,'Adjusted for GDP','4 3');
 ts.forEach(t=>{
   const v=shock[t],bb=box(x(t)-w*.31,Math.min(b(0),b(v)),w*.62,Math.max(1,Math.abs(b(v)-b(0))),t===tracked?O:'#90a3af',t>=2026?.65:.85);
   if(sband[t])line(x(t),b(sband[t][0]),x(t),b(sband[t][1]),G,1);
   bb.onpointermove=e=>hover(e,t+' shock   '+signed(v,3)+' °C\nAdjusted   '+signed(input[t],3)+' °C'+(sband[t]?'\nMiddle 90% of measured shocks   '+signed(sband[t][0],3)+' to '+signed(sband[t][1],3)+' °C':''));
   bb.onpointerleave=hide;
   if(t>=2017){bb.style.cursor='pointer';bb.onclick=()=>{hide();focus=t;show()}}
 });
 path(ts.map(t=>[x(t),b(input[t])]),A,1.65,'4 3');
 ts.forEach(t=>dot(x(t),b(input[t]),3,A,'white'));
 for(let i=0;i<data.published.length;i++){
  const t=i+2005;if(t<first)continue;
  const p=dot(x(t),b(data.published[i]),4.1,'white',K,1.5);
  p.onpointermove=e=>hover(e,t+'  ·  Published shock  '+signed(data.published[i],3)+' °C');p.onpointerleave=hide;
 }
 text(side,272,tracked+' shock',K,14,640);
 [['Measured',shock[tracked]],['Predicted',R.predicted[tracked]],['Adjusted',input[tracked]]].forEach(([s,v],i)=>{
   text(side,300+22*i,s,G);text(1055,300+22*i,signed(v,3)+' °C',i===2?A:K,14,620,'end');
 });
 text(side,367,'Select a bar from 2017 onward',G,12);
 const gv=[...growthYears.map(t=>growth[t]),...N.annual,...large.annual];
 const bottom=Math.min(-4.7,Math.min(...gv)-.65),top=Math.max(6.35,Math.max(...gv)+.65);
 const c=row('c','World GDP per capita growth (% per year)',446,641,bottom,top,top-bottom>15?4:2);
 key(444,433,K,'Five-year average');key(600,433,A,'Past effect removed','4 3');
 for(const t of growthYears)box(x(t)-w*.34,Math.min(c(0),c(growth[t])),w*.68,Math.abs(c(growth[t])-c(0)),state.gdp[t]==null?'#d1d9df':'#86c7ba');
 const rollingYears=obs.filter(t=>t>=1995);
 for(const [v,col,dash] of [[rolling,K,null],[clean,A,'4 3']]){
    path(rollingYears.map(t=>[x(t),c(v[t])]),col,1.8,dash);
    rollingYears.forEach(t=>dot(x(t),c(v[t]),2.6,col,'white',.6));
 }
 const views=[[N,B,-.18],[large,O,.18]];
 for(const [v,col,dx] of views)v.annual.forEach((value,i)=>{
    if(2027+i<first)return;
    const bar=box(x(2027+i+dx)-w*.14,Math.min(c(0),c(value)),w*.28,Math.abs(c(value)-c(0)),col);
    bar.onpointermove=e=>hover(e,(2027+i)+' mean growth   '+fmt(value)+'%');bar.onpointerleave=hide;
 });
 const edges=marks(Math.min(-6,bottom),Math.max(8,top),.4),freq=views.map(([v])=>edges.slice(1).map((hi,i)=>chance(v.rates,edges[i])-chance(v.rates,hi)));
 const hist=scale(0,Math.max(...freq.flat()),side,1052);
 text(side,433,'Annualized five-year growth',K,13,630);
 views.forEach(([v,col],j)=>{
   const pts=[];
   freq[j].forEach((p,i)=>{if(edges[i]<bottom||edges[i+1]>top)return;
    const px=hist(p);box(side,c(edges[i+1]),px-side,c(edges[i])-c(edges[i+1]),col,.12);
    pts.push([px,c(edges[i])],[px,c(edges[i+1])])});
   path(pts,col,1.7);
 });
 line(61,c(R.threshold),1055,c(R.threshold),K,1.3,'5 4');
 for(let j=0;j<freq[0].length;j++){
   if(edges[j]<bottom||edges[j+1]>top)continue;
   hot(panel,side,c(edges[j+1]),232,c(edges[j])-c(edges[j+1]),'Annual growth   '+fmt(edges[j],1)+' to '+fmt(edges[j+1],1)+'%\nNegligible   '+pct(freq[0][j])+'\nLarge   '+pct(freq[1][j]));
 }
 for(const [y,word,col,v] of [[459,'negligible',B,N],[598,'large',O,large]]){
   ['Distribution of expected annual','growth rates under '+word,'temperature influence'].forEach((msg,i)=>text(1057,y+14*i,msg,col,12.9,570,'end'));
   text(1057,y+43,'Mean   '+fmt(v.mean)+'%',col,13,690,'end');
 }
 growthYears.forEach(t=>handle('gdp',t,x(t),c,growth[t],w));
 const amount=rate=>level[2026]*Math.exp(rate*5/100);
 const {onGDP,onT}=temperatureScale(ts);
 const lv=[...obs.map(t=>level[t]),...N.lo,...N.hi,...large.lo,...large.hi,amount(R.threshold),...ts.map(t=>onGDP(anchor[t].temp))];
 const loGDP=Math.min(...lv)/1000,hiGDP=Math.max(...lv)/1000;
 const lo=Math.floor((loGDP-.06*(hiGDP-loGDP))*2)/2;
 const hi=Math.ceil((hiGDP+.06*(hiGDP-loGDP))*2)/2;
 const q=row('d','GDP per capita (thousand 2021 international dollars)',712,917,lo,hi,hi-lo>23?4:2),d=v=>q(v/1000);
 const edge=855,px=scale(0,1,edge,1052);
 text(edge,699,'Chance of exceeding level',K,13,630);
 for(const p of [0,.5,1]){line(px(p),712,px(p),917,L);text(px(p),933,p*100+'%',G,11,450,'middle')}
 key(469,699,K,pc(R.threshold)+' threshold','5 4');
 key(621,699,A,'Temperature (right, °C)');
 // Keep all edited temperatures visible without changing or clipping the GDP axis.
 const temps=ts.map(t=>T[t]);
 const bottomT=Math.min(onT(lo*1000),Math.min(...temps)-.015);
 const topT=Math.max(onT(hi*1000),Math.max(...temps)+.015);
 const z=scale(bottomT,topT,917,712);
 const stepT=[.05,.1,.2,.25,.4,.5,1,2].find(v=>(topT-bottomT)/v<=9)||5;
 line(790,712,790,917,A,.95);line(842,712,842,917,L);
 for(const v of marks(bottomT,topT,stepT)){
   line(790,z(v),795,z(v),A,1.2);
   text(799,z(v)+4,fmt(v,stepT===.05||stepT===.25?2:1)+'°',A,12,590).setAttribute('class','temp-axis');
 }
 for(const [v,col] of views)
   band(projected.map(x),projected.map(t=>d(v.lo[t-2026])),projected.map(t=>d(v.hi[t-2026])),col);
 // Paint temperature behind both GDP lines and their observations.
 const tempLine=(seq,dash)=>{
    if(seq.length<2)return;
    path(seq.map(t=>[x(t),z(T[t])]),'#348F84',1.85,dash).setAttribute('class',dash?'temp-dashed':'temp-solid');
 };
 tempLine(ts.filter(t=>t<=2026),null);tempLine(ts.filter(t=>t>=2026),'5 3');
 ts.forEach(t=>{
   const dotT=dot(x(t),z(T[t]),t===2027?3.9:2.7,'white',A,1.4);
   dotT.setAttribute('data-overlay-year',t);dotT.setAttribute('data-temperature',T[t]);
 });
 if(obs.length)path(obs.map(t=>[x(t),d(level[t])]),K,2);
 obs.forEach(t=>dot(x(t),d(level[t]),2.7,K).setAttribute('data-gdp-year',t));
 if(first<=2025)line(x(2025),d(level[2025]),x(2026),d(level[2026]),G,1.7,'4 2');
 path(projected.map(t=>[x(t),d(level[2026]*Math.exp((R.threshold/100)*(t-2026)))]),K,1.4,'5 4');
 const cut=d(amount(R.threshold));
 line(x(2031),cut,790,cut,K,1.3,'5 4');line(edge,cut,1052,cut,K,1.3,'5 4');
 for(const [v,col] of views){
   path(projected.map(t=>[x(t),d(v.level[t-2026])]),col,2.4);
   projected.forEach(t=>dot(x(t),d(v.level[t-2026]),3.6,col).setAttribute('data-gdp-year',t));
   const tail=[];
   for(let i=0;i<=400;i++){
      const target=lo+(hi-lo)*i/400;
      const prob=target<=0?1:chance(v.rates,20*Math.log(target*1000/level[2026]));
      tail.push([px(prob),q(target)]);
   }
   path(tail,col,1.9);
   dot(px(v.yes),cut,4.2,col);
   text(px(v.yes),cut+(col===B?-11:20),pct(v.yes),col,14,680,v.yes>.85?'end':v.yes<.15?'start':'middle');
 }
 const money=v=>Math.round(v).toLocaleString('en-US');
 ts.forEach(t=>{
   const status=state.temp[t]!=null?'edited':t<2026?'observed':t===2026?'estimate':'forecast mean';
   const levelText=t<2026?'World GDP per capita   '+money(level[t]):t===2026?'Illustrative GDP base   '+money(level[t]):'GDP per capita\nNegligible   '+money(N.level[t-2026])+'   ('+fmt(N.annual[t-2027])+'%)\nLarge   '+money(large.level[t-2026])+'   ('+fmt(large.annual[t-2027])+'%)';
   const bounds=t<=2026?'':'\nMiddle 90% of GDP per capita\nNegligible   '+money(N.lo[t-2026])+' to '+money(N.hi[t-2026])+'\nLarge   '+money(large.lo[t-2026])+' to '+money(large.hi[t-2026]);
   hot(panel,x(t)-.48*w,709,.96*w,212,t+'   ·   Temperature '+status+'\nAnomaly   '+fmt(T[t],3)+' °C\n'+levelText+bounds);
 });
}



// Calibrate once from the unedited series. The two display axes share a center
// and span, with each year counted once, including after the projections diverge.
// Temperature is never regressed on GDP. Dragging a point cannot move the scale
// of other points relative to GDP. Zooming selects a new baseline period.
let anchor;
function baselineAxes(base){
 const byYear={};
 for(const t of years(1990,2031)){
   const n=t<=2026?base.level[t]:base.N.level[t-2026];
   const l=t<=2026?base.level[t]:base.L.level[t-2026];
   byYear[t]={n,l,mid:(n+l)/2,temp:base.T[t]};
 }
 return byYear;
}
function temperatureScale(ts){
 const series=ts.map(t=>anchor[t]);
 const temperatures=series.map(v=>v.temp);
 const levels=series.flatMap(v=>[v.n,v.l]);
 const mean=a=>a.reduce((a,b)=>a+b,0)/a.length;
 const range=a=>Math.max(...a)-Math.min(...a);
 const centerT=mean(temperatures),centerG=mean(series.map(v=>v.mid));
 // Limit magnification when the slider exposes only the last two years.
 const slope=range(levels)/Math.max(.2,range(temperatures));
 return {onGDP:t=>centerG+(t-centerT)*slope,onT:g=>centerT+(g-centerG)/slope};
}


const S=data.study;
const avg=v=>v.reduce((a,b)=>a+b,0)/v.length,pc=x=>fmt(x,1)+'%',deg=x=>fmt(x,3)+' °C';
function hot(svg,x,y,w,h,msg,action,enter,leave){
 const a=node(svg,'rect',{x,y,width:w,height:h,fill:K,'fill-opacity':0,tabindex:0,role:action?'button':'img','aria-label':msg,class:'probe'});
 const start=()=>{a.setAttribute('fill-opacity',.06);if(enter)enter()};
 a.onpointerenter=start;a.onpointermove=e=>hover(e,msg);
 a.onfocus=()=>{start();const b=a.getBoundingClientRect();hover({clientX:b.left+b.width/2,clientY:b.top+20},msg)};
 a.onblur=a.onpointerleave=()=>{a.setAttribute('fill-opacity',0);hide();if(leave)leave()};
 if(action){a.style.cursor='pointer';a.onclick=()=>{hide();action()};a.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();a.onclick()}}}
 return a;
}
function canvas(id){
 const svg=$('#plot'+id);svg.replaceChildren();
 const p=brush(svg),{text,line,dot,path,box}=p;
 function title(x,y,s){text(x,y,s,K,17,660)}
 function key(x,y,c,s,dash){line(x,y-5,x+23,y-5,c,2.5,dash);text(x+29,y,s,c,14,560)}
 function axis(l,r,t,b,lo,hi,d,unit='',dec=1){
  const y=scale(lo,hi,b,t);
  for(let v of marks(lo,hi,d)){line(l,y(v),r,y(v),v?L:'#91a4ae');text(l-9,y(v)+5,fmt(v,dec)+unit,G,13,480,'end')}
  return y;
 }
 function span(l,r,t,b,lo,hi,d,unit='%',space=.3){
  const min=Math.min(...lo),max=Math.max(...hi);
  const dd=max-min>9*d?2*d:d;
  return axis(l,r,t,b,min-space,max+space,dd,unit,dd>=1?0:1)
 }
 function chain(xx,yy,c,dash,w=2.35,r=3.9){
  path(xx.map((x,i)=>[x,yy[i]]),c,w,dash);
  if(r)xx.forEach((x,i)=>dot(x,yy[i],r,c));
 }
 const tick=(x,y,s,c=G)=>text(x,y,s,c,13,500,'middle');
 return {...p,svg,axis,span,chain,key,title,tick,hit:(...args)=>hot(svg,...args)};
}
function ranking(){
 const subset=$('#rankselect').value==='future';
 const rows=S.rank.filter(q=>!subset||q.base>=2026).slice(0,10);
 $('#rankrows').replaceChildren();
 for(const [i,r] of rows.entries()){
  const tr=document.createElement('tr');tr.tabIndex=0;
  if(r.base===2026&&r.final===2031&&r.threshold===data.design.threshold)tr.className='choice';
  tr.innerHTML=[i+1,r.base,r.final,pc(r.threshold),pc(r.mean_N),pc(r.mean_L),pct(r.yes_N),pct(r.yes_L),fmt(r.J)].map(x=>'<td>'+x+'</td>').join('');
  const msg=r.base+'–'+r.final+'  ·  '+(r.final-r.base)+' years\nAbove '+pc(r.threshold)+' per year\nNegligible   '+pct(r.yes_N)+'\nLarge   '+pct(r.yes_L)+'\nJ = '+fmt(r.J)+'   ·   Overall rank '+(1+S.rank.indexOf(r));
  tr.onpointermove=e=>hover(e,msg);tr.onpointerleave=tr.onblur=hide;tr.onfocus=()=>{const b=tr.getBoundingClientRect();hover({clientX:b.left+100,clientY:b.top},msg)};
  $('#rankrows').append(tr)
 }
}
$('#rankselect').onchange=ranking;ranking();
function threshold(){
 const {svg,title,tick,axis,line,dot,box,chain,key,text,hit}=canvas(9);
 title(9,24,'a   Probability of “Yes”'); title(618,24,'b   Outcomes at the selected threshold');
 const start=Math.min(10,Math.round(10+10*R.shift)),end=Math.max(22,Math.round(22+10*R.shift));
 const x=scale(start/10,end/10,73,558),y=axis(57,575,74,309,0,100,20,'%',0);
 key(60,53,B,'Negligible influence');key(300,53,O,'Large influence');
 const cuts=years(start,end).map(i=>i/10);
 const points=cuts.map(c=>[chance(R.N.rates,c),chance(R.L.rates,c)]);
 const best=R.best?.cut;
 if(R.best)line(x(best),68,x(best),311,G,1.4,'5 4');
 [B,O].forEach((col,i)=>chain(cuts.map(x),points.map(a=>y(100*a[i])),col));
 cuts.forEach((c,i)=>{if(end-start<=15||Math.round(c*10)%(end-start>26?5:2)===0)tick(x(c),333,fmt(c,1))});
 tick(310,360,'Threshold for annual growth (%)');
 const label=(x,y,s,col=K,size=15)=>text(x,y,s,col,size,620,'middle');
 label(862,123,'Yes');label(982,123,'No');
 const matrix=[[],[]];
 ['Negligible','Large'].forEach((s,i)=>{
  text(626,179+78*i,s,K,16,560);
  for(let j=0;j<2;j++){box(804+j*120,134+i*78,116,74,i===j&&R.best?[B,O][i]:'#edf1f4');matrix[i].push(label(862+120*j,181+78*i,'',i===j&&R.best?'white':K,26))}
 });
 const cut=label(820,83,'',K,18),J=label(820,338,'',K,22);
 function showCut(i){
  const a=points[i];cut.textContent='Growth above '+pc(cuts[i])+' per year';J.textContent='J = '+fmt(a[0]-a[1]);
  a.forEach((p,k)=>{matrix[k][0].textContent=pct(p);matrix[k][1].textContent=(100-Math.round(100*p))+'%'})
 }
 showCut(Math.round(R.threshold*10)-start);
 cuts.forEach((v,i)=>{
  const [n,l]=points[i];
  hit(x(v)-242/(end-start),60,484/(end-start),280,pc(v)+' per year\nNegligible   '+pct(n)+'\nLarge   '+pct(l)+'\nJ = '+fmt(n-l),null,()=>showCut(i),()=>showCut(Math.round(R.threshold*10)-start));
 });
 // Keep 9c at the contract threshold even when inspecting another cut in 9a.
 const rows=R.scenarios;
 svg.setAttribute('viewBox','0 0 1070 '+(462+40*rows.length));
 line(8,380,1060,380,L);
 title(9,410,'c   Background growth and the probability of exceeding 1.6% per year');
 const xp=scale(0,1,365,775);
 for(const row of rows){
    const y=467+rows.indexOf(row)*40;
    if(row.delta===R.shift)box(6,y-19,1053,38,'#e7f2f1');
 }
 for(const p of [0,.25,.50,.75,1]){
    tick(xp(p),438,pct(p));line(xp(p),446,xp(p),446+40*rows.length,'#d7e2e6');
 }
 [[80,'Annual shift'],[234,'Mean under N'],[865,'J at 1.6%'],[993,'Best threshold']].forEach(([x,v])=>label(x,438,v,G,14));
 rows.forEach((row,i)=>{
    const {n,l,J,delta,mean}=row, y=467+i*40;
    const optimum=R.best?R.best.cut+delta-R.shift:null;
    const shift=delta===0?'No shift':signed(delta,1)+' pp';
    label(80,y+5,shift,delta===R.shift?A:K,15);label(234,y+5,fmt(mean)+'%',B,16);
    line(xp(n),y,xp(l),y,'#96aab5',2.5);
    for(const [v,c,d] of [[n,B,n>=l?1:-1],[l,O,n>=l?-1:1]]){
      dot(xp(v),y,5,c);text(xp(v)+d*11,y+5,pct(v),c,15,650,d>0?'start':'end');
    }
    label(865,y+5,fmt(J),K,16);label(993,y+5,optimum==null?'—':pc(optimum),K,16);
    const msg=shift+' per year\nMean under negligible influence   '+fmt(mean)+'%\nAt the fixed 1.6% threshold\nNegligible   '+pct(n)+'\nAlternative   '+pct(l)+'\nJ = '+fmt(J)+'\n'+(optimum==null?'All thresholds tie':'Best threshold   '+pc(optimum));
    hit(7,y-19,1050,38,msg);
 });
}
const yearColors=['#67799d','#a47046','#855893','#3173a9','#4c9766','#a46991','#505b9d','#04796d','#c3932c','#3479b5','#bd4618','#8a699a','#4f8c9f','#9a6146','#849755'];
function info(i){
 const t=2017+i;
 return t+'  ·  '+(t<=2025?'Observed':t===2026?'Estimate':'Projected mean')+
  '\nAnomaly   '+signed(R.T[t],3)+' °C    ·    Annual change   '+signed(R.T[t]-R.T[t-1],3)+' °C'+
  '\nReference   '+fmt(R.reference[t],3)+' °C    ·    Shock   '+signed(R.shock[t],3)+' °C'+
  '\nPredicted from earlier shocks   '+signed(R.predicted[t],3)+' °C'+
  '\nAdjusted shock   '+signed(R.input[t],3)+' °C'+
  '\nContribution to 2026–2031 growth (points)'+
  '\nMeasured   '+signed(R.raw.curves[i].change)+'    ·    Adjusted   '+signed(R.adjusted.curves[i].change);
}
// Sort in endpoint order so that adjacent leaders can never cross. Project
// the endpoint positions onto a bounded column with a minimum label spacing.
function labelPositions(rows,top,bottom){
 rows.sort((a,b)=>a.y-b.y||a.year-b.year);
 const step=Math.min(17.0,(bottom-top)/(rows.length-1));
 const blocks=[];
 for(const [i,row] of rows.entries()){
   blocks.push({sum:row.y-i*step,n:1});
   while(blocks.length>1){
     const b=blocks.at(-1),a=blocks.at(-2);
     if(a.sum/a.n<=b.sum/b.n)break;
     a.sum+=b.sum;a.n+=b.n;blocks.pop();
   }
 }
 const upper=bottom-(rows.length-1)*step;
 let i=0;
 for(const block of blocks){
   const pos=Math.min(upper,Math.max(top,block.sum/block.n));
   for(let j=0;j<block.n;j++,i++)rows[i].labelY=pos+i*step;
 }
 return step;
}
function highlight(year){
 for(const el of document.querySelectorAll('[data-cohort]')){
   const yes=+el.dataset.cohort===year,kind=el.dataset.series;
   el.setAttribute('opacity',yes?1:year===focus?(kind==='label'?1:.84):(kind==='label' ? .53 : .22));
   if(kind==='component')el.setAttribute('stroke-width',yes?3.3:1.75);
   if(kind==='leader')el.setAttribute('stroke-width',yes?1.65:1);
   if(kind==='label'){
     el.setAttribute('fill',yes?yearColors[year-2017]:K);
     el.setAttribute('font-weight',yes?780:520);
   }
 }
}
function choose(t){
 const previous=document.activeElement;
 const origin=previous?.dataset?.pick?previous.closest('svg').id:null;
 focus=t;hide();show();
 if(origin)document.querySelector('#'+origin+' [data-pick="'+t+'"]')?.focus({preventScroll:true});
}
function bounds(v,pad=.14){
 const mn=Math.min(0,...v),mx=Math.max(0,...v),range=Math.max(.2,mx-mn);
 const step=[.05,.1,.2,.5,1,2,3,4,5,10,20,25,50,100].find(z=>range<=z*5.8)||range/5;
 return [mn-pad*range,mx+.1*range,step,'%',step>=1?0:step>=.1?1:2];
}
function yearTag(obj,y,kind){
 obj.dataset.cohort=y;if(kind)obj.dataset.series=kind;return obj;
}
function endLabels(c,rows,right,leftText,top,bt){
 const {svg,text,hit}=c;
 const height=labelPositions(rows,top+7,bt-5);
 c.line(right+3,top,right+3,bt,'#c0cdd4',.9);
 for(const item of rows){
   const {year,y,labelY:z,col}=item;
   const x1=right+7,x2=leftText-10,d=(x2-x1)*.35;
   const lead=node(svg,'path',{
     d:'M'+(right+4)+' '+y+' H'+x1+' C'+(x1+d)+' '+y+' '+(x2-d)+' '+z+' '+x2+' '+z+' H'+(leftText-5),
     stroke:col,'stroke-width':year?1:1.65,fill:'none','pointer-events':'none','class':'end-line'
   });
   const label=text(leftText,z+4.6,year||'Sum',K,14,year?520:760);
   label.classList.add('end-label');
   if(year){
     yearTag(label,year,'label');yearTag(lead,year,'leader');
     const button=hit(leftText-10,z-height/2,47,height,info(year-2017),()=>choose(year),()=>highlight(year),()=>highlight(focus));
     button.dataset.pick=year;button.setAttribute('aria-pressed',String(year===focus));
   }
 }
}
function pathsPanel(c,v,l,r,rightText,top,bt,lim,windowOnly=false){
 const {axis,line,text,box,dot,path,tick,hit}=c;
 const ts=windowOnly?future:R.cohort;
 const x=scale(ts[0],2031,l,r),dx=(r-l)/(ts.length-1);
 const suffix=windowOnly?' points':'%';
 if(!windowOnly)box(x(2026),top,r-x(2026),bt-top,'#edf3f6');
 const y=axis(l,r,top,bt,...lim);
 if(!windowOnly)line(x(2026),top,x(2026),bt,'#788b97',1.2,'4 4');
 for(const t of windowOnly?ts:[2017,2020,2023,2026,2031])tick(x(t),bt+20,t);
 text(rightText+35,top-20,'Shock year',G,13,570,'end');
 const labels=[];
 for(const [i,a] of v.curves.entries()){
   const col=yearColors[i];
   const values=windowOnly?a.sinceBase:a.levels;
   const pts=ts.map((t,j)=>[x(t),y(values[j])]).slice(windowOnly?0:i);
   const p=yearTag(path(pts,col,1.75),a.year,'component');
   p.dataset.values=values.join(',');
   if(!windowOnly)yearTag(dot(...pts[0],2.9,col,'white',.7),a.year);
   yearTag(dot(...pts.at(-1),2.35,col,'white',.5),a.year);
   labels.push({year:a.year,y:pts.at(-1)[1],col});
 }
 const total=windowOnly?v.gross:v.total;
 const sumLine=path(ts.map((t,i)=>[x(t),y(total[i])]),K,3.3);
 sumLine.dataset.series='total';sumLine.dataset.values=total.join(',');
 labels.push({year:0,y:y(total.at(-1)),col:K});
 for(const i of [ts.indexOf(2026),ts.length-1]){
   const xx=x(ts[i]),yy=y(total[i]);
   dot(xx,yy,3.6,'white',K,1.9);
   if((windowOnly&&i===0)||Math.abs(total[i])<.005)continue;
   const tag=text(xx-6,yy+(yy>bt-20?-11:17),signed(total[i])+(windowOnly?'':'%'),K,14,720,'end');
   tag.style.cssText='paint-order:stroke;stroke:white;stroke-width:3px';
 }
 ts.forEach((t,i)=>{
   const a=v.curves[focus-2017],val=windowOnly?a.sinceBase[i]:a.levels[i];
   const msg=t+'  ·  '+(windowOnly?'Change since 2026':'Effect on GDP')+
      '\n'+focus+' shock   '+signed(val)+suffix+'\nSum of all shocks   '+signed(total[i])+suffix+
      (windowOnly?'\nHistorical effect   '+signed(v.past[i])+' points\nGDP gap in Figure 2   '+signed(v.gap[i])+' points':'');
   const left=Math.max(l-5,x(t)-dx/2),right=Math.min(r+4,x(t)+dx/2);
   hit(left,top,right-left,bt-top+23,msg);
 });
 endLabels(c,labels,r,rightText,top,bt);
}
function trace(){
 const c=canvas('1a'),b=canvas('1b'),w=canvas('1c');
 const {path,dot,axis,band,tick,hit}=c;
 const e=R.response,v=R.adjusted,h=years(0,10);
 const top=63,bt=353;
 for(const [chart,head,units] of [
   [c,'a   Response to a 1°C shock','GDP per capita (%)'],
   [b,'b   Effects of individual shocks','GDP per capita (%)'],
   [w,'c   Contributions since 2026','Cumulative growth (percentage points)']
 ]){
   chart.title(6,21,head);
   chart.text(6,43,units,G,14,520);
 }
 const x=scale(0,10,50,249);
 // Keep a common zero row while allowing different vertical units.
 const limits=[bounds([...e.lo,...e.hi],.05),bounds([...v.total,...v.curves.flatMap(row=>row.levels)]),bounds([...v.gross,...v.curves.flatMap(a=>a.sinceBase)])];
 const fraction=Math.max(.17,Math.min(.83,avg(limits.map(([lo,hi])=>hi/(hi-lo)))));
 for(const lim of limits){
   const size=Math.max(-lim[0]/(1-fraction),lim[1]/fraction);
   lim[0]=-size*(1-fraction);lim[1]=size*fraction;
   lim[2]=[.05,.1,.2,.5,1,2,3,4,5,10,20,25,50,100].find(v=>size<=v*6.8)||size/5;
   lim[4]=lim[2]>=1?0:lim[2]>=.1?1:2;
 }
 const y=axis(50,249,top,bt,...limits[0]);
 band(h.map(x),e.lo.map(y),e.hi.map(y),O);
 path(h.map(i=>[x(i),y(e.point[i])]),O,2.6);
 for(const i of h){
   dot(x(i),y(e.point[i]),3.6,O);if(i%2===0)tick(x(i),bt+20,i);
   hit(x(i)-9.9,top,19.8,bt-top+23,'Year '+i+'   '+signed(e.point[i])+'%\nMiddle 90%   '+signed(e.lo[i])+'% to '+signed(e.hi[i])+'%');
 }
 tick(149,bt+45,'Years since the shock');
 pathsPanel(b,v,53,299,363,top,bt,limits[1]);
 const lim=limits[2];lim[3]='';
 pathsPanel(w,v,42,285,350,top,bt,lim,true);
 b.tick(176,bt+45,'Calendar year');
 w.tick(163,bt+45,'Test period');
 const a=v.curves[focus-2017];
 $('#interpret').textContent=focus+' shock   ·   '+signed(a.levels[9])+'% in 2026 and '+signed(a.levels.at(-1))+'% in 2031. Its contribution to five-year growth is '+signed(a.change)+' points.';
 $('#summary1').textContent='All years   '+signed(v.gross[5])+' points    ·    After removing the historical effect   '+signed(v.gap[5])+' points    ·    Annual difference   '+signed(v.gap[5]/5)+' points';
}
function forecast(){
 const {title,tick,line,box,chain,text,dot,path,key,axis,hit}=canvas(11);
 title(8,24,'a   Global temperature above the 1901–2000 mean (°C)');title(824,24,'b   2027 forecast');
 const x=scale(1950,2027,70,777),y=axis(61,803,52,322,-.32,1.82,.25,'',2);
 const ts=years(1950,2027),T=[...data.hist,S.now,S.mu];
 chain(ts.slice(0,-1).map(x),T.slice(0,-1).map(y),G,null,1.8,0);
 chain(ts.slice(-2).map(x),T.slice(-2).map(y),G,'4 4',1.6,0);
 for(const t of S.strong)dot(x(t),y(T[t-1950]),5.4,K);
 dot(x(2026),y(S.now),2.6,G);
 const bounds=[S.mu-1.644854*S.sd,S.mu+1.644854*S.sd];
 line(777,y(bounds[0]),777,y(bounds[1]),A,2);
 bounds.forEach(v=>line(771,y(v),783,y(v),A,2));
 dot(777,y(S.mu),5.4,'white',A,2.4);
 key(76,69,G,'NOAA through 2025');dot(90,90,5,K);text(104,95,'Strong El Niño',K,14,580);
 text(515,y(1.54),'2027 forecast   1.49 °C',A,15,660);
 ts.forEach((t,i)=>{
  if(t%10===0)tick(x(t),345,t);
  hit(x(t)-4.55,46,9.1,272,t+'   '+deg(T[i])+(S.strong.includes(t)?'\nStrong El Niño':'')+(t===2026?'\nEleven-month estimate':t===2027?'\n90% range   1.33–1.64 °C':''));
 });
 const bell=v=>834+203*Math.exp(-.5*((v-S.mu)/S.sd)**2);
 for(const [u,v,c] of [[.94,S.edge,'#b6c5cb'],[S.edge,1.82,A]]){
  const pts=years(0,140).map(i=>u+(v-u)*i/140).map(z=>[bell(z),y(z)]);
  path([[834,y(u)],...pts,[834,y(v)]],c,.6,null,c)
 }
 line(834,y(S.edge),1050,y(S.edge),K,1.3,'5 4');
 text(901,y(1.49)+5,pct(S.freq),'white',16,640);
 text(841,156,'Above 1.35 °C',K,16,600);text(841,185,pct(S.freq)+' activate',A,15,620);
 text(841,209,pct(1-S.freq)+' do not',G,15);
 hit(824,37,225,284,'Forecast mean   '+deg(S.mu)+'\nStandard deviation   '+deg(S.sd)+'\nAbove 1.35 °C   '+pct(S.freq)+'\nNOAA reports to 0.01 °C.');
 title(8,390,'c   Growth threshold that maximizes J for each 2027 temperature');
 const px=scale(1.2,1.8,82,1037);
 box(px(S.edge),410,1037-px(S.edge),164,'#e5f3f1');
 const z=axis(65,1050,410,574,Math.min(...S.fixed.map(t=>t.best))-.06,Math.max(...S.fixed.map(t=>t.best))+.19,.1,'%',1);
 line(px(S.mu),410,px(S.mu),574,A,1.7,'5 3');
 text(px(S.mu)-12,433,'Forecast   1.49 °C',A,14,620,'end');
 text(848,433,'Conditional test active',A,14,610);
 const pts=[];
 S.fixed.forEach(({temp:t,best:b},i)=>{
  const xx=px(t),yy=z(b);
  if(i&&b!==S.fixed[i-1].best)pts.push([px(t-.005),pts.at(-1)[1]],[px(t-.005),yy]);
  pts.push([xx,yy]);
  if(i%5===0)tick(xx,598,fmt(t,2));
 });
 path(pts,K,1.9);
 S.fixed.forEach(({temp:t,best:b,maximum:m,J})=>dot(px(t),z(b),3.3,K));
 S.fixed.forEach(({temp:t,best:b,maximum:m,J})=>hit(px(t)-7.9,403,15.8,189,fmt(t)+' °C   ·   '+(t>S.edge?'active':'inactive')+'\nBest threshold   '+pc(b)+'\nMaximum J   '+fmt(m)+'\nJ at 1.6%   '+fmt(J)+'\nSelect to use in Fig. 2',()=>{edit('temp',2027,t);$('#experiment').scrollIntoView()}));
 tick(561,630,'2027 global temperature above the 1901–2000 mean (°C)');
}
function sensitivities(){
 const {svg,title,tick,line,box,text,dot,path,key,hit}=canvas(12);
 title(5,23,'a   Probability of growth above 1.6%');title(621,23,'b   Annual growth (%)');
 key(11,51,O,'Large influence');key(211,51,B,'Negligible influence');
 text(624,51,'▲  Best threshold',K,14,560);key(794,51,K,'1.6%','4 3');
 const x=scale(0,1,314,584),u=scale(-2.4,4.4,621,928);
 for(const c of [0,.25,.5,.75,1]){tick(x(c),81,pct(c));line(x(c),90,x(c),1041,L)}
 for(let v=-2;v<=4;v++) {tick(u(v),81,v);line(u(v),90,u(v),1041,L)}
 tick(976,58,'Best');tick(976,81,'% / yr');tick(1038,81,'J');
 const rows=S.sensitivity;
 for(const [i,[id,name]] of S.panels.entries()){
  const y=105+33*i;
  if(!id){
   box(0,y-16,1069,31,'#f1f5f7');text(8,y+5,name,K,15.6,660);continue;
  }
  const r=rows.find(v=>v.scenario===id);
  if(!i)box(0,y-16,1069,32,'#dbeeea');
  text(8,y+5,name,['Raw','NOAA lag fit'].includes(id)?A:K,14.5,i?480:670);
  line(x(r.yes1)+44,y,x(r.yes0)-44,y,'#becbd2',1.6);
  for(const [col,p,sign,k] of [[O,r.yes1,1,'orange'],[B,r.yes0,-1,'blue']]){
   dot(x(p),y,5,col);text(x(p)+sign*10,y+5,pct(p),col,14.5,640,sign===1?'start':'end');
   const stairs=r[k].flatMap((v,j)=>[[u(-2.4+j*.2),y+11-v*69],[u(-2.2+j*.2),y+11-v*69]]);
   path(stairs,col,1.55);
  }
  line(u(data.design.threshold),y-16,u(data.design.threshold),y+16,K,1.3,'4 3');
  path([[u(r.best)-5,y+12],[u(r.best),y+3],[u(r.best)+5,y+12]],K,.6,null,K);
  text(976,y+5,fmt(r.best,1),K,15,600,'middle');text(1038,y+5,fmt(r.J_best),K,15,600,'middle');
  const spec=data.responses.findIndex(v=>v.key===id);
  hit(0,y-16,1068,32,name+'\nAt 1.6% per year\nNegligible   '+pct(r.yes0)+'\nLarge   '+pct(r.yes1)+'\nJ = '+fmt(r.J)+'\nBest   '+pc(r.best)+'   ·   J = '+fmt(r.J_best)+(spec>=0?'\nSelect to use in Fig. 2':''),spec>=0?()=>{state.spec=spec;$('#spec').value=String(spec);schedule();$('#experiment').scrollIntoView()}:null);
 }
}
// The event windows in panel b are held out when estimating the trend.
function temperatures(){
 const {svg,title,key,axis,line,path,text,tick,hit,dot,band,box,chain}=canvas(3);
 const purple='#76519d',D=S.T.filter(d=>d.year>=2010),xs=scale(2010,2037,79,1038);
 const y=axis(69,1050,80,264,.4,1.8,.2);
 title(9,23,'a   Global mean temperature relative to 1901–2000 (°C)');
 key(71,54,K,'NOAA through 2025');key(305,54,G,'2026 input');key(479,54,A,'Forecast and middle 90%','6 4');key(815,54,purple,'30-year trend');
 const trend=t=>{const [a,b,p]=data.f;return (a+b*(t-1997)-p*b/(1-p))/(1-p)};
 const p=D.filter(d=>d.year>=2026);
 band(p.map(d=>xs(d.year)),p.map(d=>y(d.lo)),p.map(d=>y(d.hi)),A);
 line(xs(2010),y(trend(2010)),xs(2037),y(trend(2037)),purple,2.4);
 chain(D.slice(0,17).map(d=>xs(d.year)),D.slice(0,17).map(d=>y(d.anomaly)),K);
 chain(p.map(d=>xs(d.year)),p.map(d=>y(d.anomaly)),A,'6 4');
 dot(xs(2026),y(S.now),5,G);dot(xs(2027),y(p[1].anomaly),5,A);
 D.forEach(d=>{
  const t=d.year,x=xs(t);
  if(t%3===0||t===2037)tick(x,288,t);
  hit(x-17,70,35,219,t+(t===2026?'   ·   Provisional input':t>2026?'   ·   Simulation mean':'   ·   NOAA')+'\nAnomaly   '+deg(d.anomaly)+'\nFitted trend   '+deg(trend(t))+(t>2026?'\nMiddle 90%   '+fmt(d.lo,2)+'–'+fmt(d.hi,2)+' °C':''));
 });
 title(9,329,'b   Four years after each strong El Niño (°C)');
 key(610,329,K,'Observed');key(790,329,A,'30-year fit','6 4');
 const yy=axis(69,1050,356,511,-.12,1.1,.2);
 [1973,1983,1992,1998,2016].forEach((e,i)=>{
  const s=S.verification.filter(d=>d.event===e),l=90+198*i,xx=s.map(d=>l+45*(d.lead-1));
  if(i)line(l-32,351,l-32,548,L);
  for(const [k,c,m] of [['observed',K,null],['prediction',A,'6 4']])chain(xx,s.map(d=>yy(d[k])),c,m,2.5,4.5);
  tick(l+67,539,(e+1)+'–'+(e+4),K);
  s.forEach((d,j)=>hit(xx[j]-22,347,44,190,e+' El Niño   ·   '+d.year+'\nObserved   '+deg(d.observed)+'\nForecast   '+deg(d.prediction)+'\nError   '+signed(d.error,3)+' °C'));
 });
 title(9,586,'c   Forecast errors by number of years used to fit the model (°C)');
 key(76,620,B,'Root mean squared error');key(343,620,O,'Mean absolute error');box(610,605,24,16,'#d5efe9');text(642,619,'24–36 years',A,14,600);key(833,620,A,'30-year fit','4 3');
 const x=scale(10,100,79,1036),z=axis(69,1050,650,838,.075,.145,.01,'',2);
 box(x(24),650,x(36)-x(24),188,'#ace1d6',.43);line(x(30),650,x(30),839,A,1.7,'4 3');
 for(const [k,c] of [['rmse',B],['mae',O]]){
   const v=S.fit.reduce((a,b)=>a[k]<b[k]?a:b);
   path(S.fit.map(d=>[x(d.w),z(d[k])]),c,2.65);
   dot(x(v.w),z(v[k]),5,c);
   const a=x(v.w),b=z(v[k]),edge=k==='rmse'?a-11:a+30;
   if(k==='rmse'){line(a,b-5,a, b-55,c,1.3);text(a,b-62,'25 years',c,14,650,'middle')}else{line(a,b+3,edge,b+11,c,1.2);text(edge+4,b+15,'35 years',c,14,650)}
   dot(x(30),z(S.fit[20][k]),4,'white',A,2);
 }
 for(const w of marks(10,100,10))tick(x(w),861,w,w===30?A:G);
 tick(560,891,'Fitting period (years)');
 S.fit.forEach(d=>hit(x(d.w)-5,642,10.6,219,d.w+' years ending before each event\nRoot mean squared error   '+fmt(d.rmse,4)+' °C\nMean absolute error   '+fmt(d.mae,4)+' °C\n5 events   ·   4 forecast years per event'));
}
function fitDesign(){
 const svg=$('#plot12'),{text,line,box,path,dot}=brush(svg);
 const x=scale(10,100,84,1035),y=scale(0,.03,1237,1126);
 text(6,1085,'c   Optimal prospective test by temperature fitting period',K,18,660);
 text(1060,1085,'All selected tests start in 2026',G,15,500,'end');
 const spans=[[10,10,'2031 · 1.5%',G],[11,40,'2031  ·  1.6%',A],[41,86,'2030  ·  1.5%',O],[87,100,'2031  ·  1.6%',A]];
 for(const [l,r,s,c] of spans){
    const left=x(l-.5),w=x(r+.5)-left;
    box(left,1126,w,111,c,.065);box(left,1118,w,5,c);
    if(l===10){text(4,1110,s,c,13.2,620);line(73,1112,84,1118,c)}
    else text(left+w/2,1110,s,c,15,660,'middle');
 }
 for(let i=0;i<=3;i++){text(64,y(i/100)+5,fmt(i/100,2),G,14,520,'end');line(78,y(i/100),1040,y(i/100),i?L:G)}
 path(S.fit.map(d=>[x(d.w),y(d.lost_J)]),K,2.7);
 line(x(30),1124,x(30),1238,A,2,'4 3');dot(x(30),1237,5,A);
 text(x(30)-12,1160,'30 years',A,14,650,'end');
 text(x(30)-12,1181,'No gain in J',A,14,520,'end');
 text(775,1149,'Gain in J from changing the terms',K,14,600);
 for(let i=10;i<=100;i+=10)text(x(i),1259,i,i===30?A:G,14,550,'middle');
 text(557,1287,'Fitting period (years)',G,15,530,'middle');
 S.fit.forEach(d=>hot(svg,x(d.w)-5.3,1092,10.6,170,d.w+' years   ·   '+(2027-d.w)+'–2026\nOptimal   '+d.best_base+'–'+d.best_end+'  ·  '+pc(d.best_cut)+'   ·   J = '+fmt(d.best_J)+'\nFixed 2026–2031, 1.6%   ·   J = '+fmt(d.fixed_J)+'\nYes under N   '+pct(d.fixed_N)+'   ·   Yes under L   '+pct(d.fixed_L)+'\nGain in J   '+fmt(d.lost_J,3)));
}

function historical(){
 const {title,tick,line,box,text,dot,hit,axis}=canvas(4);
 title(6,23,'a   Annual growth in world real GDP per capita (%)');
 const q=S.growth,mean=avg(q.map(d=>d.growth)),y=axis(66,1044,53,272,-4.25,6,2,'%',0),x=scale(1991,2025,80,1032);
 for(const d of q){
   const a=x(d.year);
   box(a-10,Math.min(y(0),y(d.growth)),20,Math.abs(y(0)-y(d.growth)),d.growth<0?O:B);
   if(d.year===1991||d.year%5===0)tick(a,294,d.year);
   hit(a-14,47,28,246,d.year+'   ·   '+signed(d.growth)+'%');
 }
 line(64,y(mean),1045,y(mean),K,2,'6 4');
 text(1038,25,'Mean   '+fmt(mean)+'%',B,16,660,'end');
 title(6,336,'b   Mean and middle 90% of annual growth rates (%)');
 const rows=S.sampling.filter(d=>d.duration===1);
 for(const j of [0,1]){
   const l=535*j;
   text(l+11,375,j?'Common period, 1990–2019':'World Bank at PPP, through 2025',K,16,640);
   const u=scale(-1.6,4.2,l+180,l+464);
   for(const v of [-1,0,1,2,3,4]){line(u(v),390,u(v),519,v?L:G);tick(u(v),542,v+'%')}
   for(let k=0;k<3;k++){
     const d=rows[j*3+k],yy=411+44*k,c=k===0?B:A;
     const label=j?['World Bank PPP','Penn World Table','World Bank MER'][k]:'Start in '+[1990,2000,2010][k];
     text(l+12,yy+5,label,K,15,510);line(u(d.lo),yy,u(d.hi),yy,c,3.2);dot(u(d.mean),yy,6,c);
     text(l+522,yy+5,fmt(d.mean)+'%',c,15,650,'end');
     hit(l+5,yy-21,520,42,label+'   ·   '+d.count+' years\nMean   '+fmt(d.mean)+'%\nMiddle 90%   '+fmt(d.lo)+'% to '+fmt(d.hi)+'%');
   }
 }
}
function shocks(){
 const {svg,title,tick,line,box,chain,key,hit,span,dot}=canvas(5);
 const ts=years(2019,2037),x=scale(2019,2037,92,1021),vals=arr=>ts.map(t=>arr[t]);
 title(6,24,'a   Global temperature anomaly (°C)');key(644,24,K,'Temperature');key(843,24,A,'Reference');
 const q=[...vals(R.T),...vals(R.reference)],a=span(68,1045,51,192,q,q,.2,'',.06);
 chain(ts.map(x),vals(R.T).map(a),K);chain(ts.map(x),vals(R.reference).map(a),A);
 title(6,240,'b   Measured shock and prediction from preceding shocks (°C)');
 node(svg,'rect',{x:-5,y:-5,width:10,height:10,transform:'translate(847 235) rotate(45)',fill:A});tick(930,240,'Predicted shock',A);
 title(6,453,'c   Adjusted shock used to estimate the GDP effect (°C)');
 const v=[0,...vals(R.shock),...vals(R.predicted),...vals(R.input)];
 const b=span(68,1045,264,403,v,v,.1,'',.045),c=span(68,1045,478,617,v,v,.1,'',.045);
 for(const t of ts){
   const col=t===2027?O:B;
   if(t===2027)dot(x(t),a(R.T[t]),5.5,O);
   for(const [y,m] of [[b,R.shock[t]],[c,R.input[t]]])box(x(t)-13,Math.min(y(m),y(0)),26,Math.abs(y(0)-y(m)),col);
   node(svg,'rect',{x:-5,y:-5,width:10,height:10,transform:'translate('+x(t)+' '+b(R.predicted[t])+') rotate(45)',fill:A,stroke:'white'});
   for(const z of [213,425,642])tick(x(t),z,t,t===2027?O:G);
   for(const [l,h] of [[43,172],[254,175],[466,180]])hit(x(t)-24,l,48,h,t+'\nTemperature   '+deg(R.T[t])+'\nReference   '+deg(R.reference[t])+'\nMeasured   '+deg(R.shock[t])+'\nPredicted   '+deg(R.predicted[t])+'\nAdjusted   '+deg(R.input[t]));
 }
}
function annualGrowth(){
 const {title,tick,line,box,chain,key,span,text,hit}=canvas(6);
 const ts=years(1991,2025),x=scale(1991,2025,80,1032),g=ts.map(t=>R.growth[t]),a=ts.map(t=>R.annual.filter(d=>d.growth===t).reduce((s,d)=>s+d.adjusted,0)),adj=g.map((v,i)=>v-a[i]);
 title(7,24,'a   Annual growth in world real GDP per capita (%)');
 key(67,56,B,'Observed   ·   mean '+fmt(avg(g))+'%');key(434,56,A,'After removing the temperature effect   ·   mean '+fmt(avg(adj))+'%','6 4');
 const v=g.concat(adj),y=span(64,1046,78,314,v,v,2,'%',.6);
 chain(ts.map(x),g.map(y),B);chain(ts.map(x),adj.map(y),A,'6 4');
 title(7,383,'b   Temperature contribution subtracted from growth (percentage points)');
 text(1041,383,'Mean   '+signed(avg(a)),K,16,650,'end');
 const z=span(64,1046,412,553,a,a,.5,'',.2);
 ts.forEach((t,i)=>{
   box(x(t)-9,Math.min(z(a[i]),z(0)),18,Math.abs(z(0)-z(a[i])),a[i]<0?O:A);
   if(t===1991||t%5===0)for(const pos of [338,578])tick(x(t),pos,t);
   for(const [p,h] of [[68,265],[402,171]])hit(x(t)-14,p,28,h,t+'\nGrowth   '+signed(g[i])+'%\nTemperature effect   '+signed(a[i])+' pp\nAdjusted growth   '+signed(adj[i])+'%');
 });
}
function annualEffects(){
 const {title,tick,line,box,chain,key,text,hit,span}=canvas(7);
 const ys=years(2026,2037),ts=years(2016,2037),d=R.annual.filter(r=>r.growth>=2026);
 const x=scale(2026,2037,96,633),y=t=>96+(t-2016)*19.8;
 title(6,23,'a   Effect on annual growth by shock year (percentage points)');
 title(708,23,'b   Contributions in 2027');
 for(const [name,c,x1] of [['−0.75 or less',O,68],['Zero','#edf2f4',263],['+0.75 or more',A,381]]){
   box(x1,42,24,13,c);text(x1+33,54,name,G,14,520);
 }
 for(const t of ts)text(57,y(t)+5,t,K,13.6,535,'end');
 const cols=ys.map(t=>d.filter(r=>r.growth===t));
 const vals=k=>cols.map(col=>col.reduce((v,r)=>v+r[k],0)),a=vals('adjusted'),r=vals('measured');
 for(const [i,t] of ys.entries()){
   tick(x(t),78,t,t===2027?O:K);
   for(const q of cols[i]){
     const v=q.adjusted,c=v>=0?A:O;
     box(x(t)-23,y(q.shock)-9,46,18,'#edf2f4');
     box(x(t)-23,y(q.shock)-9,46,18,c,Math.min(1,Math.abs(v)/.75));
     hit(x(t)-23,y(q.shock)-9,46,18,q.shock+' shock   →   '+t+' growth\nContribution   '+signed(v,3)+' pp\nSum for '+t+'   '+signed(a[i],3)+' pp');
   }
 }
 for(const xx of [x(2027)-24,x(2027)+24])line(xx,y(2017)-10,xx,y(2027)+10,K,2);
 for(const yy of [y(2017)-10,y(2027)+10])line(x(2027)-24,yy,x(2027)+24,yy,K,2);
 const scaleMax=Math.max(.25,...cols[1].map(q=>Math.abs(q.adjusted)));
 const u=scale(-scaleMax,scaleMax,778,997);
 text(708,55,'Shock year',G,14,540);text(1056,55,'Percentage points',G,14,540,'end');
 line(u(0),78,u(0),458,G);
 cols[1].slice().reverse().forEach((q,i)=>{
   const b=96+i*34,v=q.adjusted,c=v<0?O:A;
   text(711,b+5,q.shock,K,14,530);box(Math.min(u(0),u(v)),b-9,Math.abs(u(0)-u(v)),18,c);
   text(1062,b+5,signed(v),c,14,620,'end');
   hit(708,b-16,354,32,q.shock+' shock   →   2027 growth\n'+signed(v,4)+' percentage points');
 });
 line(708,467,1060,467,L);text(710,494,'Total in 2027',K,16,660);text(1062,494,signed(a[1])+' pp',K,16,680,'end');
 title(6,561,'c   Combined effect on annual growth (percentage points)');
 key(606,561,O,'Adjusted shocks');key(830,561,G,'Measured shocks','6 4');
 const v=a.concat(r,[0]),z=span(64,1043,587,782,v,v,.5,'',.3),xx=scale(2026,2037,86,1025);
 chain(ys.map(xx),r.map(z),G,'6 4');chain(ys.map(xx),a.map(z),O);
 ys.forEach((t,i)=>{tick(xx(t),808,t);hit(xx(t)-28,582,56,218,t+' growth\nAdjusted shocks   '+signed(a[i],3)+' pp\nMeasured shocks   '+signed(r[i],3)+' pp')});
}
function growthBridge(){
 const {title,tick,line,box,text,hit,span}=canvas(10);
 const ts=years(2017,2031),q=ts.map(t=>R.contribution[t]),x=scale(2017,2031,98,1018);
 title(6,24,'a   Contributions to cumulative growth from 2026 to 2031 (percentage points)');
 text(1052,24,'Sum   '+signed(R.yearEffect),K,16,660,'end');
 const all=q.concat([0]),y=span(70,1048,55,263,all,all,.5,'',.48);
 ts.forEach((t,i)=>{
  const v=q[i],c=v<0?O:A;
  box(x(t)-18,Math.min(y(0),y(v)),36,Math.abs(y(v)-y(0)),c);
  text(x(t),y(v)+(v<0?17:-8),signed(v),c,13.5,580,'middle');tick(x(t),285,t);
  hit(x(t)-30,52,60,234,t+' shock   ·   '+signed(v,3)+' points\nSelect to trace in Figure 1',()=>{choose(t);$('#fig1').scrollIntoView()});
 });
 title(6,337,'b   From historical growth to projected annual growth');
 const a=R.N.mean,b=a-R.adjusted.past[5]/5,c=R.L.mean,v=[0,a,b,c],z=span(70,1048,377,570,v,v,.5,'%',.4);
 const bar=(i,lo,hi,s,col,lbl)=>{
   const u=191+i*239;
   box(u-66,Math.min(z(lo),z(hi)),132,Math.abs(z(hi)-z(lo)),col);
   text(u,Math.min(z(lo),z(hi))-10,lbl,col,16,670,'middle');tick(u,599,s);
   if(i<3)line(u+66,z(hi),u+173,z(hi),G,1.4,'5 4');
   hit(u-84,370,168,236,s+'\n'+lbl+'\nRunning mean   '+fmt(hi,3)+'%');
 };
 bar(0,0,a,'Negligible influence',B,fmt(a)+'%');bar(1,a,b,'Remove past effects',A,signed(b-a)+' pp');
 bar(2,b,c,'Add projected effects',O,signed(c-b)+' pp');bar(3,0,c,'Large influence',O,fmt(c)+'%');
}

function drawStudy(){
 const changed=state.follow||state.shift||state.fraction!==1||state.spec||Object.keys(state.temp).length||Object.keys(state.gdp).length;
 document.querySelectorAll('.viewstate').forEach(el=>el.textContent=changed?'Your scenario  ·  Captions describe the baseline.':'Baseline');
 threshold();shocks();annualGrowth();annualEffects();growthBridge();highlight(focus);
 document.body.dataset.ready='true';
}
temperatures();historical();forecast();sensitivities();fitDesign();
for(const eq of document.querySelectorAll('.math'))katex.render(eq.textContent,eq,{displayMode:true,throwOnError:true});
document.addEventListener('scroll',hide,{passive:true});

function show(){
 const {N,L,J,best}=R;
 // Round only the displayed probabilities. Complementary cells always add up to 100%.
 for(const [key,v] of [['n',N],['l',L]]){
   const yes=Math.round(v.yes*100);
   $('#'+key+'Yes').textContent=yes+'%';
   $('#'+key+'No').textContent=(100-yes)+'%';
 }
 $('#jScore').textContent='J = '+fmt(J,2);
 $('#cutHeader').textContent='Above '+pc(R.threshold)+'?';
 $('#cutLabel').textContent=R.follow&&best?'At the best threshold of '+pc(R.threshold):'At the fixed 1.6% contract threshold';
 $('#bestLabel').textContent=!best?'All thresholds tie':R.follow?'Fixed contract threshold':'Threshold maximizing J';
 $('#best').textContent=!best?'':R.follow?'1.6%':pc(best.cut);
 $('#scores').classList.toggle('no-signal',!best);
 updateControls();
 $('#changes').replaceChildren();
 for(const kind of ['temp','gdp'])for(const [k,v] of Object.entries(state[kind])){
   const b=document.createElement('button');
   b.textContent=k+(kind==='temp'?' temperature '+fmt(v)+' °C':' growth '+fmt(v,1)+'%')+'  ×';
   b.title='Restore '+k;b.onclick=()=>edit(kind,+k,null);$('#changes').append(b);
 }
 {
   const note=document.createElement('div');
   note.className='help';note.style.width='100%';note.style.margin='0';
   const fixed=R.scenarios.find(r=>r.delta===R.shift);
   note.textContent=state.follow&&R.best?'At the fixed 1.6% threshold  ·  Negligible '+pct(fixed.n)+'  ·  Alternative '+pct(fixed.l)+'  ·  J = '+fmt(fixed.J)+'. Shifting both forecasts and the threshold together preserves their probabilities.':'Baseline  ·  “Yes” under negligible influence 84%  ·  “Yes” under large influence 18%  ·  J = 0.66';
   $('#changes').append(note);
 }
 syncZoom();
 $('#status').textContent=(state.follow||state.shift||state.fraction!==1||state.spec||Object.keys(state.temp).length||Object.keys(state.gdp).length?'Your scenario':'Baseline')+'  ·  31 windows  ×  50,000 paths';
 draw();trace();drawStudy();
 scaleLabels();
 if(state.fraction!==1){
   $('#interpret').textContent='The selected response is scaled to '+pct(state.fraction)+' in both the historical adjustment and the projection. '+$('#interpret').textContent;
 }
 if(focusBack)$(focusBack)?.focus({preventScroll:true});focusBack=null;
}
function scaleLabels(){
 if(state.fraction!==1){
   const name=(state.spec?'Refit':'BK26')+' × '+pct(state.fraction);
   for(const el of document.querySelectorAll('#plot9 text,#fig2 text,#summary1')){
     if(el.children.length===0&&el.textContent.includes('Large'))el.textContent=el.textContent.replace(/Large influence|Large/g,name);
   }
 }
}
let ticket=0,timer=0;
function updateControls(){
 for(const el of document.querySelectorAll('.response-fit select,#spec'))el.value=String(state.spec);
 for(const el of document.querySelectorAll('.scale-current'))el.textContent='Response scale  '+pct(state.fraction);
 const shift=state.shift,fraction=state.fraction;
 const mean=R?R.N.mean-R.shift+shift:2.01+shift;
 $('#growthShift').value=shift;$('#effectSize').value=Math.round(fraction*100);
 $('#shiftValue').textContent=signed(shift,1)+' pp';
 $('#growthMean').textContent=fmt(mean)+'%';
 $('#growthShift').setAttribute('aria-valuetext',signed(shift,1)+' percentage points per year, mean growth '+fmt(mean)+' percent');
 $('#effectValue').textContent=pct(fraction);
 $('#effectSize').setAttribute('aria-valuetext',pct(fraction)+' of the selected response');
 $('#effectName').textContent=state.spec?'Share of selected response':'Share of BK26 response';
 const name=fraction===1?'Large influence':(state.spec?'Selected':'BK26')+' × '+pct(fraction);
 $('#lYes').previousElementSibling.textContent=name;
}
for(const [id,key,factor] of [['growthShift','shift',1],['effectSize','fraction',100]]){
 const el=$('#'+id);
 el.oninput=()=>{
   state[key]=el.valueAsNumber/factor;updateControls();syncZoom();ticket++;
   $('#status').textContent='Recalculating…';clearTimeout(timer);
   if(key==='shift')schedule();else timer=setTimeout(schedule,150);
 };
 el.onchange=()=>{if(key==='fraction'){clearTimeout(timer);schedule()}};
}
function schedule(){
  clearTimeout(timer);const current=++ticket;
  hide();active=true;$('#status').textContent='Recalculating…';
  requestAnimationFrame(()=>setTimeout(()=>{
    if(ticket!==current)return;
    R=run(state);if(!anchor)anchor=baselineAxes(R);active=false;show();

  },0));
}
const slider=$('#firstYear');
function syncZoom(){
 slider.value=firstYear;
 slider.style.setProperty('--pct', ((firstYear-1990)/40*100)+'%');
 $('#yearRange').textContent=firstYear+'–2031';
 slider.setAttribute('aria-valuetext',firstYear+' to 2031');
 $('#reset').disabled=!state.follow&&!state.shift&&state.fraction===1&&!state.spec&&!Object.keys(state.temp).length&&!Object.keys(state.gdp).length&&focus===2027&&firstYear===1990;
}
let pendingFrame=0;
slider.oninput=()=>{
 firstYear=slider.valueAsNumber;
 syncZoom();hide();
 if(!pendingFrame)pendingFrame=requestAnimationFrame(()=>{
   pendingFrame=0;
   if(R){draw();scaleLabels()}
 });
};
$('#reset').onclick=()=>{
 state={temp:{},gdp:{},spec:0,shift:0,fraction:1,follow:false};firstYear=1990;focus=2027;$('#spec').value='0';
 $('#contractMode').checked=true;$('#scroll2').scrollLeft=0;updateControls();syncZoom();schedule();
};
for(const el of document.querySelectorAll('input[name="cutMode"]')){
 el.onchange=()=>{state.follow=$('#bestMode').checked;schedule()};
}
for(const el of document.querySelectorAll('.response-fit')){
 const select=el.querySelector('select');
 for(const [i,name] of ['BK26 original data','NOAA temperature','World Bank GDP at market rates','BK26 original data','NOAA temperature','World Bank PPP GDP','NOAA + World Bank PPP GDP'].entries()){
   select.add(new Option(name+'  ·  '+(i<3?'1960':'1990')+'–2019',i));
 }
}
for(const el of document.querySelectorAll('.response-fit select,#spec')){
 el.onchange=e=>{state.spec=+e.target.value;updateControls();schedule()};
}
schedule();
})();