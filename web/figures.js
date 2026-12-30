(function(){
"use strict";
const $=s=>document.querySelector(s), data=window.figureInputs;
const {run,chance,years}=testModel(data);
const K='#162d40',G='#556b79',B='#1466b0',O='#bf4d16',A='#007669',L='#dce4e8';
const fmt=(x,k=2)=>x.toFixed(k).replace(/^-(?=0*\.?0*$)/,'').replace('-','−'), signed=(x,k=2)=>(x>0?'+':'')+fmt(x,k), pct=v=>Math.round(v*100)+'%';
const future=years(2026,2031);
const START=+document.body.dataset.start||1990;   // first year shown when the page opens
let state={temp:{},gdp:{},spec:0,shift:0,fraction:1,follow:false}, focus=2027, firstYear=START,R,focusBack,active=false;
const tip=$('#figureTip'),panel=$('#fig2');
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
    (R.tband[t]&&!fixed?'Middle 90% of temperatures   '+fmt(R.tband[t][0],3)+' to '+fmt(R.tband[t][1],3)+' °C\n':'')+'Change from the preceding year   '+signed(R.change[t],3)+' °C':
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
// White outline that keeps a label readable over the histogram.
function halo(e){e.style.cssText+='paint-order:stroke;stroke:#fff;stroke-width:4px;stroke-linejoin:round'}
// The warming trend in Equation 1, fitted over 2002-2026.
const purple='#76519d',trend=t=>{const [a,b,p]=data.f;return (a+b*(t-2002)-p*b/(1-p))/(1-p)};
function draw(){
 const {text,line,box,dot,path,band}=brush(panel);
 panel.replaceChildren();
 const {N,L:large,T,change,growth,level,rolling,clean,tband,cband}=R;
 // The page chooses the height of the figure. The tall version fills a printed page.
 const [A0,A1,B0,B1,C0,C1,D0,D1]=panel.viewBox.baseVal.height>1200?[53,258,338,498,583,975,1058,1492]:[53,213,283,413,485,735,806,1071];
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
 const ty=ts.flatMap(t=>[T[t],...(tband[t]||[])]);
 const a=row('a','Global temperature anomaly relative to 1901–2000 (°C)',A0,A1,Math.min(...ty)-.12,Math.max(1.8,...ty)+.09,.5);
 const sim=future.filter(t=>t>=first);
 band(sim.map(x),sim.map(t=>a(tband[t][0])),sim.map(t=>a(tband[t][1])),G);
 const from=Math.max(first,2002);
 line(x(from),a(trend(from)),x(2031),a(trend(2031)),purple,2);
 path(ts.filter(t=>t<=2026).map(t=>[x(t),a(T[t])]),K);
 path([...future].filter(t=>t>=first).map(t=>[x(t),a(T[t])]),K,1.7,'5 3');
 if(first<=2027)line(x(2027),a(tband[2027][0]),x(2027),a(tband[2027][1]),K,1.4);
 key(side,A0+13,K,'Annual temperature');key(side,A0+33,K,'Forecast mean','5 3');key(side,A0+53,purple,'25-year trend');
 text(side,A0+80,weatherYear+(weatherYear===2027&&state.temp[2027]==null?' forecast':' temperature'),G,13.2);text(side,A0+106,fmt(T[weatherYear],3)+' °C',K,24,630);
 text(side,A0+126,state.temp[weatherYear]!=null?'Fixed in every path':'Mean of 50,000 paths',G,12);
 ts.forEach(t=>handle('temp',t,x(t),a,T[t],w));
 const ss=ts.flatMap(t=>[change[t],...(cband[t]||[])]);
 const low=Math.min(-.22,...ss)-.03,high=Math.max(.3,...ss)+.04;
 const b=row('b','Change in temperature from the preceding year (°C)',B0,B1,low,high,high-low>1.35?.5:.2);
 ts.forEach(t=>{
   const v=change[t],bb=box(x(t)-w*.31,Math.min(b(0),b(v)),w*.62,Math.max(1,Math.abs(b(v)-b(0))),t===tracked?O:'#90a3af',t>=2026?.7:.9);
   if(t>2026)line(x(t),b(cband[t][0]),x(t),b(cband[t][1]),G,1);
   bb.onpointermove=e=>hover(e,t+' change   '+signed(v,3)+' °C'+(t>2026?'\nMiddle 90%   '+signed(cband[t][0],3)+' to '+signed(cband[t][1],3)+' °C':''));
   bb.onpointerleave=hide;
   if(t>=2017){bb.style.cursor='pointer';bb.onclick=()=>{hide();focus=t;show()}}
 });
 line(61,b(0),790,b(0),'#a8b7c0');
 text(side,B0+16,tracked+' change',G,13.2);text(side,B0+43,signed(change[tracked],2)+' °C',K,24,630);
 text(side,B0+72,'Effect on growth, 2026–2031',G,12.5);text(side,B0+93,signed(R.curves[tracked-2017].change)+' points in total',K,14.5,620);
 text(side,B1-7,'Select a bar from 2017 onward',G,12);
 const gv=[...growthYears.map(t=>growth[t]),...N.annual,...large.annual];
 const bottom=Math.min(-4.7,Math.min(...gv)-.65),top=Math.max(6.35,Math.max(...gv)+.65);
 const c=row('c','World GDP per capita growth (% per year)',C0,C1,bottom,top,top-bottom>15?4:2);
 key(424,C0-13,K,'Five-year average');key(566,C0-13,A,'Effect of temperature removed','4 3');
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
 text(side,C0-13,'Annualized five-year growth',K,13,630);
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
 for(const [y,word,col,v] of [[C0+13,'negligible',B,N],[C1-43,'large',O,large]]){
   ['Distribution of expected annual','growth rates under '+word,'temperature influence'].forEach((msg,i)=>halo(text(1057,y+14*i,msg,col,12.9,570,'end')));
   halo(text(1057,y+43,'Mean   '+fmt(v.mean)+'%',col,13,690,'end'));
 }
 growthYears.forEach(t=>handle('gdp',t,x(t),c,growth[t],w));
 const amount=rate=>level[2026]*Math.exp(rate*5/100);
 const {onGDP,onT}=temperatureScale(ts);
 const lv=[...obs.map(t=>level[t]),...N.lo,...N.hi,...large.lo,...large.hi,amount(R.threshold),...ts.map(t=>onGDP(anchor[t].temp))];
 const loGDP=Math.min(...lv)/1000,hiGDP=Math.max(...lv)/1000;
 const lo=Math.floor((loGDP-.06*(hiGDP-loGDP))*2)/2;
 const hi=Math.ceil((hiGDP+.06*(hiGDP-loGDP))*2)/2;
 const q=row('d','GDP per capita (thousand 2021 international dollars)',D0,D1,lo,hi,hi-lo>23?4:2),d=v=>q(v/1000);
 const edge=855,px=scale(0,1,edge,1052);
 text(edge,D0-13,'Chance of exceeding level',K,13,630);
 for(const p of [0,.5,1]){line(px(p),D0,px(p),D1,L);text(px(p),D1+16,p*100+'%',G,11,450,'middle')}
 key(469,D0-13,K,pc(R.threshold)+' threshold','5 4');
 key(621,D0-13,A,'Temperature (right, °C)');
 // Keep all edited temperatures visible without changing or clipping the GDP axis.
 const temps=ts.map(t=>T[t]);
 const bottomT=Math.min(onT(lo*1000),Math.min(...temps)-.015);
 const topT=Math.max(onT(hi*1000),Math.max(...temps)+.015);
 const z=scale(bottomT,topT,D1,D0);
 const stepT=[.05,.1,.2,.25,.4,.5,1,2].find(v=>(topT-bottomT)/v<=9)||5;
 line(790,D0,790,D1,A,.95);line(842,D0,842,D1,L);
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
   const status=state.temp[t]!=null?'edited':t<=2026?'observed':'forecast mean';
   const levelText=t<2026?'World GDP per capita   '+money(level[t]):t===2026?'Illustrative GDP base   '+money(level[t]):'GDP per capita\nNegligible   '+money(N.level[t-2026])+'   ('+fmt(N.annual[t-2027])+'%)\nLarge   '+money(large.level[t-2026])+'   ('+fmt(large.annual[t-2027])+'%)';
   const bounds=t<=2026?'':'\nMiddle 90% of GDP per capita\nNegligible   '+money(N.lo[t-2026])+' to '+money(N.hi[t-2026])+'\nLarge   '+money(large.lo[t-2026])+' to '+money(large.hi[t-2026]);
   hot(panel,x(t)-.48*w,D0-3,.96*w,D1-D0+7,t+'   ·   Temperature '+status+'\nAnomaly   '+fmt(T[t],3)+' °C\n'+levelText+bounds);
 });
}



// Calibrate once from the unedited series. The two display axes share a center
// and span, with each year counted once, including after the projections diverge.
// Temperature is never regressed on GDP. Dragging a point cannot move the scale
// of other points relative to GDP. Zooming selects a new baseline period.
let anchor,proposed;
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
}
const lastCurve=2029,yearColors=['#67799d','#a47046','#855893','#3173a9','#4c9766','#a46991','#505b9d','#04796d','#c3932c','#3479b5','#bd4618','#8a699a','#4f8c9f','#9a6146','#849755'];
function info(t){
 return t+'  ·  '+(t<=2026?'Observed':'Projected mean')+
  '\nAnomaly   '+signed(R.T[t],3)+' °C    ·    Change from '+(t-1)+'   '+signed(R.change[t],3)+' °C'+
  '\nContribution to growth from 2026 to 2031   '+signed(R.curves[t-2017].change)+' points';
}
// Sort in endpoint order so that adjacent leaders can never cross. Project
// the endpoint positions onto a bounded column with a minimum label spacing.
function labelPositions(rows,top,bottom){
 rows.sort((a,b)=>a.y-b.y||a.year-b.year);
 const step=Math.min(17.4,(bottom-top)/(rows.length-1));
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
   const label=text(leftText,z+4.6,item.name||year,item.light?G:K,14,year||item.light?520:760);
   label.classList.add('end-label');
   if(year){
     yearTag(label,year,'label');yearTag(lead,year,'leader');
     const button=hit(leftText-10,z-height/2,47,height,info(year),()=>choose(year),()=>highlight(year),()=>highlight(focus));
     button.dataset.pick=year;button.setAttribute('aria-pressed',String(year===focus));
   }
 }
}
// Fig. 1b shows the level of each effect and Fig. 1c its change since 2026. Both run to 2035 and shade the test period.
function pathsPanel(c,l,r,rightText,top,bt,lim,since=false){
 const {axis,line,text,box,dot,path,tick,hit}=c;
 const ts=years(since?2026:2017,2035),x=scale(ts[0],2035,l,r),dx=(r-l)/(ts.length-1),suffix=since?' points':'%';
 box(x(2026),top,x(2031)-x(2026),bt-top,'#edf3f6');
 const y=axis(l,r,top,bt,...lim);
 for(const t of since?[2031]:[2026,2031])line(x(t),top,x(t),bt,'#788b97',1.2,'4 4');
 for(const t of since?[2026,2028,2031,2033,2035]:[2017,2020,2023,2026,2031,2035])tick(x(t),bt+20,t);
 const values=a=>since?a.sinceBase:a.levels,add=rows=>ts.map((_,j)=>rows.reduce((q,a)=>q+values(a)[j],0));
 const labels=[],rest=R.curves.filter(a=>a.year>lastCurve);
 for(const a of R.curves.filter(a=>a.year<=lastCurve)){
   const col=yearColors[a.year-2017],pts=ts.map((t,j)=>[x(t),y(values(a)[j])]).slice(since?0:a.year-2017);
   const p=yearTag(path(pts,col,1.75),a.year,'component');
   p.dataset.values=values(a).join(',');
   if(!since)yearTag(dot(...pts[0],2.9,col,'white',.7),a.year);
   yearTag(dot(...pts.at(-1),2.35,col,'white',.5),a.year);
   labels.push({year:a.year,y:pts.at(-1)[1],col});
 }
 const small=add(rest).map((v,j)=>[x(ts[j]),y(v)]).slice(ts.indexOf(lastCurve));
 path(small,G,1.4).setAttribute('opacity',.5);labels.push({year:0,name:(lastCurve+1)+'–35',light:true,y:small.at(-1)[1],col:G});
 const total=since?R.sums:R.total;
 if(since){
   const pts=ts.map((t,j)=>[x(t),y(R.gap[j])]);
   path(pts,K,2.7,'2 5').dataset.series='gap';labels.push({year:0,name:'Gap',y:pts.at(-1)[1],col:K});
 }
 const sumLine=path(ts.map((t,j)=>[x(t),y(total[j])]),K,3.3);
 sumLine.dataset.series='total';sumLine.dataset.values=total.join(',');
 labels.push({year:0,name:'Sum',y:y(total.at(-1)),col:K});
 const label=(t,v,below)=>{
   const j=ts.indexOf(t);dot(x(t),y(v[j]),3.6,'white',K,1.9);
   if(Math.abs(v[j])<.005)return;
   halo(text(x(t)-(below?6:-6),y(v[j])+(below?17:19),signed(v[j])+(since?'':'%'),K,14,720,below?'end':'start'));
 };
 if(since){label(2026,total,true);label(2031,total,true);label(2031,R.gap,false)}else{label(2026,total,true);label(2031,total,true)}
 ts.forEach((t,j)=>{
   const a=R.curves[focus-2017],left=Math.max(l-5,x(t)-dx/2),right=Math.min(r+4,x(t)+dx/2);
   hit(left,top,right-left,bt-top+23,t+'  ·  '+(since?'Change since 2026':'Effect on GDP per capita')+
      '\n'+focus+' change in temperature   '+signed(values(a)[j])+suffix+'\nSum of all changes   '+signed(total[j])+suffix+
      (since?'\nAverage effect in past periods   '+signed(R.average*j)+' points\nGap   '+signed(R.gap[j])+' points':''));
 });
 endLabels(c,labels,r,rightText,top,bt);
}
function trace(){
 const c=canvas('1a'),b=canvas('1b'),w=canvas('1c');
 const {path,dot,axis,band,tick,hit,text}=c,shockColor='#5d6f7c';
 const e=R.response,h=years(0,10);
 const top=63,bt=353;
 for(const [chart,head,units] of [
   [c,'a   Effects of 1°C shocks','GDP per capita (%)'],
   [b,'b   Effects of temperature changes','GDP per capita (%)'],
   [w,'c   Contributions since 2026','Cumulative growth (percentage points)']
 ]){
   chart.title(6,21,head);
   chart.text(6,43,units,G,14,520);
 }
 const x=scale(0,10,50,265);
 // Keep a common zero row while allowing different vertical units.
 const limits=[bounds([...e.shockLo,...e.shockHi,...e.warmLo,...e.warmHi],.05),bounds([...R.total,...R.curves.flatMap(row=>row.levels)]),bounds([...R.sums,...R.gap,...R.curves.flatMap(a=>a.sinceBase)])];
 const fraction=Math.max(.17,Math.min(.83,avg(limits.map(([lo,hi])=>hi/(hi-lo)))));
 for(const lim of limits){
   const size=Math.max(-lim[0]/(1-fraction),lim[1]/fraction);
   lim[0]=-size*(1-fraction);lim[1]=size*fraction;
   lim[2]=[.05,.1,.2,.5,1,2,3,4,5,10,20,25,50,100].find(v=>size<=v*6.8)||size/5;
   lim[4]=lim[2]>=1?0:lim[2]>=.1?1:2;
 }
 const y=axis(50,265,top,bt,...limits[0]);
 band(h.map(x),e.shockLo.map(y),e.shockHi.map(y),shockColor);band(h.map(x),e.warmLo.map(y),e.warmHi.map(y),O);
 path(h.map(i=>[x(i),y(e.shock[i])]),shockColor,2.4,'6 4');path(h.map(i=>[x(i),y(e.warm[i])]),O,2.6);
 for(const i of h){
   dot(x(i),y(e.shock[i]),3,shockColor);dot(x(i),y(e.warm[i]),3.6,O);if(i%2===0)tick(x(i),bt+20,i);
   hit(x(i)-10,top,20,bt-top+23,'Year '+i+'\nTransitory shock of 1°C   '+signed(e.warm[i])+'%   (95% range '+signed(e.warmLo[i])+'% to '+signed(e.warmHi[i])+'%)\nShock of 1°C   '+signed(e.shock[i])+'%   (95% range '+signed(e.shockLo[i])+'% to '+signed(e.shockHi[i])+'%)');
 }
 halo(text(56,top+13,'1°C transitory shock',O,13.5,650));
 halo(text(56,bt-24,'1°C shock, including the',shockColor,13.5,650));halo(text(56,bt-8,'warmth that follows it',shockColor,13.5,650));
 tick(157,bt+45,'Years since the shock');
 pathsPanel(b,53,282,342,top,bt,limits[1]);
 const lim=limits[2];lim[3]='';
 pathsPanel(w,42,268,326,top,bt,lim,true);
 b.tick(170,bt+45,'Calendar year');
 w.tick(155,bt+45,'Calendar year');
 const a=R.curves[focus-2017];
 $('#interpret').textContent=focus+' change of '+signed(R.change[focus])+' °C   ·   '+signed(a.levels[9])+'% in 2026 and '+signed(a.levels[14])+'% in 2031. Its contribution to five-year growth is '+signed(a.change)+' points.';
 $('#summary1').textContent='All years   '+signed(R.sums[5])+' points    ·    After subtracting the average past effect   '+signed(R.gap[5])+' points    ·    Annual difference   '+signed(R.gap[5]/5)+' points';
}
function forecast(){
 const {title,tick,line,box,text,dot,path,axis,hit}=canvas(10);
 const px=scale(1.2,1.8,82,1037),bounds=[S.mu-1.644854*S.sd,S.mu+1.644854*S.sd],base=196;
 // The trigger region and the forecast mean run through both panels, which share the temperature axis.
 box(px(S.edge),44,1037-px(S.edge),446,'#e5f3f1');
 title(8,24,'a   Forecast distribution of the 2027 global temperature anomaly');
 const bell=v=>base-128*Math.exp(-.5*((v-S.mu)/S.sd)**2);
 for(const [u,v,c] of [[1.2,S.edge,'#b6c5cb'],[S.edge,1.8,A]]){
  const pts=years(0,140).map(i=>u+(v-u)*i/140).map(z=>[px(z),bell(z)]);
  path([[px(u),base],...pts,[px(v),base]],c,.6,null,c)
 }
 line(65,base,1050,base,'#91a4ae');
 for(const [t,b] of [[44,base],[262,490]])line(px(S.edge),t,px(S.edge),b,K,1.3,'5 4');
 text(px(S.edge)-10,66,'1.35 °C trigger',K,14,600,'end');
 text(96,112,'Above 1.35 °C',K,16,600);text(96,137,pct(S.freq)+' trigger',A,15,620);text(96,160,pct(1-S.freq)+' do not',G,15);
 text(1030,66,'Conditional contract triggers',A,14,610,'end');
 text(px(S.mu),base-50,pct(S.freq),'white',17,650,'middle');
 text(px(S.mu),base+19,'Forecast   '+fmt(S.mu,2)+' °C',A,14,620,'middle');
 line(px(S.mu),base+26,px(S.mu),490,A,1.7,'5 3');
 hit(65,44,985,152,'Forecast mean   '+deg(S.mu)+'\nStandard deviation   '+deg(S.sd)+'\nMiddle 90%   '+fmt(bounds[0],2)+'–'+fmt(bounds[1],2)+' °C\nAbove 1.35 °C   '+pct(S.freq)+'\nNOAA reports to 0.01 °C.');
 title(8,246,'b   Maximum J and the growth threshold that maximizes it');
 const Jv=S.fixed.map(t=>t.maximum),zj=axis(65,1050,270,372,Math.floor(Math.min(...Jv)*10)/10,Math.ceil(Math.max(...Jv)*10)/10,.1,'',1);
 const bv=S.fixed.map(t=>t.best),zt=axis(65,1050,404,490,Math.min(...bv)-.06,Math.max(...bv)+.06,.1,'%',1);
 text(74,287,'Maximum J',A,14,640);text(px(S.now)+8,zt(1.5)+5,'Growth threshold that maximizes J',K,14,640);
 path(S.fixed.map(t=>[px(t.temp),zj(t.maximum)]),A,2.6);
 line(px(S.now),262,px(S.now),490,G,1.5,'5 4');text(px(S.now)+8,285,'2026 temperature',G,14,600);
 for(const v of [S.now,1.35,1.49]){
  const t=S.fixed.reduce((a,b)=>Math.abs(a.temp-v)<Math.abs(b.temp-v)?a:b);
  dot(px(t.temp),zj(t.maximum),5,'white',A,2.2);
  if(v<1.4)text(px(t.temp)-9,zj(t.maximum)-9,fmt(t.maximum),A,14,660,'end');else text(px(t.temp)+9,zj(t.maximum)+19,fmt(t.maximum),A,14,660);
 }
 const pts=[];
 S.fixed.forEach(({temp:t,best:b},i)=>{
  const xx=px(t),yy=zt(b);
  if(i&&b!==S.fixed[i-1].best)pts.push([px(t-.005),pts.at(-1)[1]],[px(t-.005),yy]);
  pts.push([xx,yy]);
  if(i%5===0)tick(xx,514,fmt(t,2));
 });
 path(pts,K,2.2);
 S.fixed.forEach(({temp:t,best:b,maximum:m,J})=>hit(px(t)-7.9,262,15.8,236,fmt(t)+' °C   ·   '+(t>S.edge?'conditional contract triggers':'conditional contract does not trigger')+'\nBest threshold   '+pc(b)+'\nMaximum J   '+fmt(m)+'\nJ at 1.6%   '+fmt(J)+'\nSelect to use in Fig. 2',()=>{edit('temp',2027,t);$('#experiment').scrollIntoView()}));
 tick(561,545,'2027 NOAA global temperature anomaly (°C above the 1901–2000 mean)');
}
function sensitivities(){
 const {title,tick,line,box,text,dot,key,hit}=canvas(11);
 title(5,23,'Probability of growth above 1.6%');
 key(11,51,O,'Large influence');key(181,51,B,'Negligible influence');
 const x=scale(0,1,345,765),foot=96+33*S.panels.length,rows=S.sensitivity;
 for(const c of [0,.25,.5,.75,1]){tick(x(c),92,pct(c));line(x(c),101,x(c),foot,L)}
 [[845,'J at 1.6%',''],[945,'Best','threshold'],[1032,'J at best','threshold']].forEach(([u,a,b])=>{text(u,b?74:92,a,G,13.5,560,'middle');if(b)text(u,92,b,G,13.5,560,'middle')});
 for(let [i,[id,name]] of S.panels.entries()){
  const y=117+33*i;
  if(!id){
   box(0,y-16,1069,31,'#f1f5f7');text(8,y+5,name,K,15.6,660);continue;
  }
  const r=rows.find(v=>v.scenario===id);
  if(!i)box(0,y-16,1069,32,'#dbeeea');
  text(8,y+5,name,K,14.5,i?480:670);
  line(x(r.yes1),y,x(r.yes0),y,'#becbd2',1.8);
  // The labels sit outside the pair so that they cannot overlap when the two probabilities are close.
  const dir=r.yes1<=r.yes0?1:-1;
  for(const [col,p,sign] of [[O,r.yes1,-dir],[B,r.yes0,dir]]){
   dot(x(p),y,5.5,col);text(x(p)+sign*11,y+5,pct(p),col,14.5,640,sign===1?'start':'end');
  }
  [[845,fmt(r.J)],[945,pc(r.best)],[1032,fmt(r.J_best)]].forEach(([u,v])=>text(u,y+5,v,K,15,600,'middle'));
  const spec=data.responses.findIndex(v=>v.key===id);
  hit(0,y-16,1068,32,name+'\nAt 1.6% per year\nNegligible   '+pct(r.yes0)+'\nLarge   '+pct(r.yes1)+'\nJ = '+fmt(r.J)+'\nBest   '+pc(r.best)+'   ·   J = '+fmt(r.J_best)+(spec>=0?'\nSelect to use in Fig. 2':''),spec>=0?()=>{state.spec=spec;$('#spec').value=String(spec);schedule();$('#experiment').scrollIntoView()}:null);
 }
}
// The event windows in panel c are held out when estimating the trend.
function temperatures(){
 const {svg,title,key,axis,line,path,text,tick,hit,dot,band,box,chain}=canvas(3);
 const D=S.T.filter(d=>d.year>=2010),xs=scale(2010,2037,79,1038);
 const y=axis(69,1050,80,264,.4,1.8,.2);
 title(9,23,'a   NOAA global temperature anomaly (°C above the 1901–2000 mean)');
 key(71,54,K,'NOAA through 2026');key(372,54,A,'Forecast and middle 90%','6 4');key(740,54,purple,'25-year trend');
 const p=D.filter(d=>d.year>=2026);
 band(p.map(d=>xs(d.year)),p.map(d=>y(d.lo)),p.map(d=>y(d.hi)),A);
 line(xs(2010),y(trend(2010)),xs(2037),y(trend(2037)),purple,2.4);
 chain(D.slice(0,17).map(d=>xs(d.year)),D.slice(0,17).map(d=>y(d.anomaly)),K);
 chain(p.map(d=>xs(d.year)),p.map(d=>y(d.anomaly)),A,'6 4');
 dot(xs(2026),y(S.now),3.9,K);dot(xs(2027),y(p[1].anomaly),5,A);
 D.forEach(d=>{
  const t=d.year,x=xs(t);
  if(t%3===0||t===2037)tick(x,288,t);
  hit(x-17,70,35,219,t+(t>2026?'   ·   Simulation mean':'   ·   NOAA')+'\nAnomaly   '+deg(d.anomaly)+'\nFitted trend   '+deg(trend(t))+(t>2026?'\nMiddle 90%   '+fmt(d.lo,2)+'–'+fmt(d.hi,2)+' °C':''));
 });
 // Panel b holds the search over fitting periods. Panel c shows the forecasts from the 25-year fit.
 const db=-257,dc=346;
 title(9,586+db,'b   Forecast errors by number of years used to fit the model (°C)');
 key(76,620+db,K,'Root mean squared error');key(343,620+db,G,'Mean absolute error','6 4');box(610,605+db,24,16,'#d5efe9');text(642,619+db,'24–36 years',A,14,600);key(833,620+db,A,'25-year fit','4 3');
 const x=scale(10,100,79,1036),z=axis(69,1050,650+db,838+db,.075,.145,.01,'',2);
 box(x(24),650+db,x(36)-x(24),188,'#ace1d6',.43);line(x(25),650+db,x(25),839+db,A,1.7,'4 3');
 // Neutral colours. Blue and orange are reserved for the two hypotheses.
 for(const [k,c,dash] of [['rmse',K,null],['mae',G,'6 4']]){
   const v=S.fit.reduce((a,b)=>a[k]<b[k]?a:b);
   path(S.fit.map(d=>[x(d.w),z(d[k])]),c,2.65,dash);
   dot(x(25),z(S.fit.find(d=>d.w===25)[k]),4,'white',A,2);
   dot(x(v.w),z(v[k]),5,c);
   const a=x(v.w),b=z(v[k]);
   if(k==='rmse')text(a-9,b-62,'25 years',c,14,650,'end');else{line(a,b+3,a+30,b+11,c,1.2);text(a+34,b+15,'35 years',c,14,650)}
 }
 for(const w of marks(10,100,10))tick(x(w),861+db,w);
 tick(x(25),861+db,25,A);
 tick(560,891+db,'Fitting period (years)');
 S.fit.forEach(d=>hit(x(d.w)-5,642+db,10.6,219,d.w+' years ending before each event\nRoot mean squared error   '+fmt(d.rmse,4)+' °C\nMean absolute error   '+fmt(d.mae,4)+' °C\n5 events   ·   4 forecast years per event'));
 title(9,329+dc,'c   Four years after each strong El Niño (°C)');
 key(610,329+dc,K,'Observed');key(790,329+dc,A,'25-year fit','6 4');
 const yy=axis(69,1050,356+dc,511+dc,-.12,1.1,.2);
 [1973,1983,1992,1998,2016].forEach((e,i)=>{
  const s=S.verification.filter(d=>d.event===e),l=90+198*i,xx=s.map(d=>l+45*(d.lead-1));
  if(i)line(l-32,351+dc,l-32,548+dc,L);
  for(const [k,c,m] of [['observed',K,null],['prediction',A,'6 4']])chain(xx,s.map(d=>yy(d[k])),c,m,2.5,4.5);
  tick(l+67,539+dc,(e+1)+'–'+(e+4),K);
  s.forEach((d,j)=>hit(xx[j]-22,347+dc,44,190,e+' El Niño   ·   '+d.year+'\nObserved   '+deg(d.observed)+'\nForecast   '+deg(d.prediction)+'\nError   '+signed(d.error,3)+' °C'));
 });
}
function historical(){
 const {title,tick,line,box,text,dot,hit,axis}=canvas(4);
 title(6,23,'a   Annual growth in world real GDP per capita (%)');
 const q=S.growth,mean=avg(q.map(d=>d.growth)),y=axis(66,1044,53,272,-4.25,6,2,'%',0),x=scale(1991,2025,80,1032);
 for(const d of q){
   const a=x(d.year);
   box(a-10,Math.min(y(0),y(d.growth)),20,Math.abs(y(0)-y(d.growth)),B);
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
function responses(){
 const {svg,title,tick,line,box,axis,path,dot,hit,text,band}=canvas(5),e=R.response,h=years(0,10),shockColor='#5d6f7c';
 const colors=['#bf4d16','#c3932c','#849755','#4c9766','#04796d','#4f8c9f','#3479b5','#505b9d','#855893','#a46991','#9a6146'];
 title(6,24,'a   Temperature after a 1°C shock (°C)');title(462,24,'b   Effect of each year of that warmth on GDP per capita (%)');
 const x=scale(0,10,72,398),y=axis(52,418,54,396,0,1.05,.2,'',1);
 for(const i of h){
  const v=e.temperature[i];
  box(x(i)-11,y(Math.max(0,v)),22,Math.abs(y(0)-y(v)),colors[i]);tick(x(i),418,i);
  text(x(i),y(v)-7,fmt(v),K,12.5,560,'middle');
  hit(x(i)-16,48,32,350,'Year '+i+'\nTemperature   '+signed(v,2)+' °C');
 }
 tick(235,446,'Years since the shock');
 // Each line is the response to a transitory shock, scaled by the temperature in panel a and starting in that year.
 const u=scale(0,10,520,868),part=j=>h.map(i=>i<j?0:e.temperature[j]*e.warm[i-j]),every=h.flatMap(part);
 const lo=Math.min(...e.shock,...every),hi=Math.max(0,...every),z=axis(500,881,54,396,lo-.8,hi+.8,2,'%',0);
 h.forEach(i=>tick(u(i),418,i));tick(694,446,'Years since the shock');
 const labels=[];
 for(const j of h){
  const v=part(j),pts=h.slice(j).map(i=>[u(i),z(v[i])]);
  path(pts,colors[j],j?1.9:2.8);dot(...pts[0],2.6,colors[j]);
  labels.push({name:j?'Year '+j:'Year 0, transitory shock',y:pts.at(-1)[1],col:colors[j]});
 }
 path(h.map(i=>[u(i),z(e.shock[i])]),shockColor,3.2,'6 4');h.forEach(i=>dot(u(i),z(e.shock[i]),3.6,shockColor));
 labels.push({name:'Sum, shock response',y:z(e.shock[10]),col:shockColor,bold:true});
 const step=labelPositions(labels,62,392);
 for(const {name,y:from,labelY:to,col,bold} of labels){
  path([[874,from],[885,from],[902,to],[907,to]],col,bold?1.7:1.1);text(912,to+4.6,name,bold?K:G,13.4,bold?690:540);
 }
 for(const i of h)hit(u(i)-17,48,34,350,'Year '+i+'\nTheir response to the shock   '+signed(e.shock[i])+'%\nWarmth in year 0   '+signed(e.warm[i])+'%\nWarmth in later years   '+signed(e.shock[i]-e.warm[i])+'%');
}
function annualGrowth(){
 const {svg,title,tick,line,box,chain,span,text,hit}=canvas(6);
 const ts=years(1991,2025),ys=years(2026,2037),every=ts.concat(ys),x=scale(1991,2037,80,1032);
 const sum=t=>R.annual.filter(d=>d.growth===t).reduce((s,d)=>s+d.effect,0);
 const g=ts.map(t=>R.growth[t]),a=ts.map(sum),adj=g.map((v,i)=>v-a[i]),total=a.concat(ys.map(sum));
 title(7,24,'a   Annual growth in world real GDP per capita (%)');
 const v=g.concat(adj),y=span(64,x(2025)+14,50,290,v,v,2,'%',.6);
 chain(ts.map(x),g.map(y),B);chain(ts.map(x),adj.map(y),A,'6 4');
 // Each line is named beside its last years, with its mean.
 [[B,null,'Observed',avg(g)],[A,'6 4','Effect of temperature removed',avg(adj)]].forEach(([c,dash,s,m],i)=>{
  const top=88+66*i;
  line(822,top-5,846,top-5,c,2.5,dash);text(853,top,s,c,14,600);text(853,top+20,'mean '+fmt(m)+'%',c,14,560);
 });
 title(7,358,'b   Effect of temperature on annual growth (percentage points)');
 const top=384,foot=548;
 box(x(2025.5),top,1046-x(2025.5),foot-top,'#e9eff2',.62);
 const z=span(64,1046,top,foot,total,total,.5,'',.2);
 text(x(2025.5)-10,top+15,'Mean 1991–2025   '+signed(avg(a)),K,14,640,'end');text(1040,foot-8,'Projection means',G,13,540,'end');
 every.forEach((t,i)=>{
  const w=total[i],past=i<ts.length;
  box(x(t)-8,Math.min(z(w),z(0)),16,Math.abs(z(0)-z(w)),w<0?O:A);
  if(t===1991||t%5===0||t===2037){if(past)tick(x(t),314,t);if(t!==2035)tick(x(t),572,t)}
  const msg=past?t+'\nGrowth   '+signed(g[i])+'%\nEffect of temperature   '+signed(w)+' pp\nWithout it   '+signed(adj[i])+'%':t+'\nEffect of temperature   '+signed(w)+' pp';
  if(past)hit(x(t)-10,44,20,256,msg);
  hit(x(t)-10,top-6,20,foot-top+12,msg);
 });
 title(7,636,'c   Effect of each year’s change in temperature on annual growth (percentage points)');
 text(560,664,'Growth year. Summing down a column gives the bar for that year in b.',G,13.4,560,'middle');
 node(svg,'text',{x:14,y:914,fill:G,'font-size':13.4,'font-weight':560,'text-anchor':'middle',transform:'rotate(-90 14 914)'},'Each row follows the change in temperature from the preceding year.');
 const w=74,h=20.4,cx=scale(2026,2037,187,1006),cy=t=>715+(t-2016)*21.4;text(112,692,'Change °C',G,13,560,'middle');
 for(const t of years(2016,2037)){text(68,cy(t)+5,t,t===2027?O:K,13.6,535,'end');text(134,cy(t)+5,signed(R.change[t]),t===2027?O:G,13,535,'end')}
 for(const t of ys){
  tick(cx(t),692,t,t===2027?O:K);
  for(const q of R.annual.filter(d=>d.growth===t)){
   const v=q.effect,depth=Math.min(1,Math.abs(v)/1.5);
   box(cx(t)-w/2,cy(q.change)-h/2,w,h,'#edf2f4');box(cx(t)-w/2,cy(q.change)-h/2,w,h,v>=0?A:O,depth);
   text(cx(t),cy(q.change)+4.6,Math.abs(v)<.005?'0.00':signed(v),depth>.62?'white':K,12.4,500,'middle');
   hit(cx(t)-w/2,cy(q.change)-h/2,w,h,q.change+' change in temperature   →   '+t+' growth\nEffect   '+signed(v,3)+' pp\nSum for '+t+'   '+signed(sum(t),3)+' pp');
  }
 }
}
function growthSteps(){
 const {title,tick,line,box,text,hit,span}=canvas(8);
 const ts=years(2017,2031),q=ts.map(t=>R.curves[t-2017].change),x=scale(2017,2031,98,1018);
 title(6,24,'a   Contributions to cumulative growth from 2026 to 2031 (percentage points)');
 text(1052,24,'Sum   '+signed(R.yearEffect),K,16,660,'end');
 const every=q.concat([0]),y=span(70,1048,55,263,every,every,2,'',.9);
 ts.forEach((t,i)=>{
  const v=q[i],c=t===2027?O:'#90a3af';
  box(x(t)-18,Math.min(y(0),y(v)),36,Math.abs(y(v)-y(0)),c);
  text(x(t),y(v)+(v<0?17:-8),signed(v),t===2027?O:K,13.5,580,'middle');tick(x(t),285,t,t===2027?O:K);
  hit(x(t)-30,52,60,234,t+' change of '+signed(R.change[t])+' °C   ·   '+signed(v,3)+' points\nSelect to trace in Figure 1',()=>{choose(t);$('#fig1').scrollIntoView()});
 });
 const past=R.average,d={historical:R.N.mean,past,projected:R.L.mean,future:R.L.mean-R.N.mean+past},base=d.historical-past;
 const values=[d.historical,base,d.projected],lo=Math.min(0,Math.floor(Math.min(...values))),hi=Math.max(3,Math.ceil(Math.max(...values)+.15));
 const lv=scale(lo,hi,598,372),rows=[['Historical','growth (N)'],['Effect of past','temperatures removed'],['Growth without','temperature effects'],['Effect of temperature','in 2026–2031'],['Projected','growth (L)']];
 title(6,340,'b   From historical growth to projected growth (% per year)');
 const w=134,cx=i=>170+194*i,W='#8fc4bb',{past:lr,future:lf}=R.warming;
 for(const v of marks(lo,hi,1)){line(70,lv(v),1048,lv(v),v?L:G);text(61,lv(v)+5,fmt(v,0),G,14,520,'end')}
 const bar=(i,a,b,c)=>box(cx(i)-w/2,Math.min(lv(a),lv(b)),w,Math.abs(lv(a)-lv(b)),c);
 bar(0,0,d.historical,B);bar(1,d.historical,base+lr,A);bar(1,base+lr,base,W);bar(2,0,base,'#90a3af');bar(3,base,base+lf,W);bar(3,base+lf,d.projected,A);bar(4,0,d.projected,O);
 [d.historical,base,base,d.projected].forEach((v,i)=>line(cx(i)+w/2,lv(v),cx(i+1)-w/2,lv(v),G,1.2,'3 3'));
 // Name a segment inside its bar where it is tall enough. The hover text gives every value.
 const inside=(i,a,b,name,v,c)=>{if(Math.abs(lv(a)-lv(b))<36)return;const m=(lv(a)+lv(b))/2;text(cx(i),m-3,name,c,13.2,560,'middle');text(cx(i),m+14,signed(v),c,14,660,'middle')};
 inside(1,base,base+lr,'Long-term warming',-lr,K);inside(3,base,base+lf,'Long-term warming',lf,K);
 inside(1,base+lr,d.historical,'Fluctuations',lr-past,'white');inside(3,base+lf,d.projected,'Fluctuations',d.future-lf,'white');
 if(Math.abs(lv(base+lr)-lv(d.historical))<36)text(cx(1),Math.max(lv(d.historical),lv(base+lr),lv(base))+18,'Fluctuations  '+signed(lr-past),A,13.2,600,'middle');
 const tops=[Math.max(0,d.historical),Math.max(d.historical,base),Math.max(0,base),Math.max(base,d.projected),Math.max(0,d.projected)];
 [fmt(d.historical),signed(-past),fmt(base),signed(d.future),fmt(d.projected)].forEach((s,i)=>text(cx(i),lv(tops[i])-8,s,K,16,660,'middle'));
 rows.forEach((r,i)=>r.forEach((s,k)=>text(cx(i),622+18*k,s,K,14,540,'middle')));
 [['Historical growth, also the mean under N',fmt(d.historical)+'%'],['Average effect of temperature on past growth',signed(past)+' pp\nLong-term warming   '+signed(lr)+' pp\nFluctuations   '+signed(past-lr)+' pp'],['Growth without the effect of temperature',fmt(base)+'%'],['Effect of temperature on growth in 2026–2031',signed(d.future)+' pp\nLong-term warming   '+signed(lf)+' pp\nFluctuations   '+signed(d.future-lf)+' pp'],['Projected growth under L',fmt(d.projected)+'%']].forEach(([s,v],i)=>hit(cx(i)-90,360,180,284,s+'\n'+v));
}

function drawStudy(){
 const changed=state.follow||state.shift||state.fraction!==1||state.spec||Object.keys(state.temp).length||Object.keys(state.gdp).length;
 document.querySelectorAll('.viewstate').forEach(el=>el.textContent=changed?'Your scenario  ·  Captions describe the baseline.':'Baseline');
 threshold();responses();annualGrowth();growthSteps();highlight(focus);
 document.body.dataset.ready='true';
}
temperatures();historical();forecast();sensitivities();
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
   note.textContent=state.follow&&R.best?'At the fixed 1.6% threshold  ·  Negligible '+pct(fixed.n)+'  ·  Large '+pct(fixed.l)+'  ·  J = '+fmt(fixed.J)+(state.shift?'. Shifting both expectations and the threshold together preserves their probabilities.':'.'):'Baseline  ·  “Yes” under negligible influence '+pct(proposed.n)+'  ·  “Yes” under large influence '+pct(proposed.l)+'  ·  J = '+fmt(proposed.J);
   $('#changes').append(note);
 }
 syncZoom();
 $('#status').textContent=(state.follow||state.shift||state.fraction!==1||state.spec||Object.keys(state.temp).length||Object.keys(state.gdp).length?'Your scenario':'Baseline')+'  ·  31 five-year periods  ×  50,000 temperature paths';
 draw();trace();drawStudy();
 scaleLabels();
 if(state.fraction!==1){
   $('#interpret').textContent='The selected response is scaled to '+pct(state.fraction)+' in both past and projected growth. '+$('#interpret').textContent;
 }
 if(focusBack)$(focusBack)?.focus({preventScroll:true});focusBack=null;
}
function scaleLabels(){
 if(state.fraction!==1){
   const name=(state.spec?'Refit':'Estimate')+' × '+pct(state.fraction);
   for(const el of document.querySelectorAll('#plot8 text,#plot9 text,#fig2 text,#summary1')){
     if(el.children.length===0&&/Large|under large$/.test(el.textContent))el.textContent=el.textContent.replace(/under large$/,'under '+name).replace(/Large influence|Large/g,name);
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
 $('#effectName').textContent=state.spec?'Share of selected response':'Share of estimated response';
 const name=fraction===1?'Large influence':(state.spec?'Selected':'Estimate')+' × '+pct(fraction);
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
    R=run(state);if(!anchor){anchor=baselineAxes(R);proposed=R.scenarios.find(r=>r.delta===0);}active=false;show();

  },0));
}
const slider=$('#firstYear');
function syncZoom(){
 slider.value=firstYear;
 slider.style.setProperty('--pct', ((firstYear-1990)/40*100)+'%');
 $('#yearRange').textContent=firstYear+'–2031';
 slider.setAttribute('aria-valuetext',firstYear+' to 2031');
 $('#reset').disabled=!state.follow&&!state.shift&&state.fraction===1&&!state.spec&&!Object.keys(state.temp).length&&!Object.keys(state.gdp).length&&focus===2027&&firstYear===START;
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
 state={temp:{},gdp:{},spec:0,shift:0,fraction:1,follow:false};firstYear=START;focus=2027;$('#spec').value='0';
 $('#contractMode').checked=true;$('#scroll2').scrollLeft=0;updateControls();syncZoom();schedule();
};
for(const el of document.querySelectorAll('input[name="cutMode"]')){
 el.onchange=()=>{state.follow=$('#bestMode').checked;schedule()};
}
for(const el of document.querySelectorAll('.response-fit')){
 const select=el.querySelector('select');
 data.responses.forEach((v,i)=>select.add(new Option(v.name,i)));
}
for(const el of document.querySelectorAll('.response-fit select,#spec')){
 el.onchange=e=>{state.spec=+e.target.value;updateControls();schedule()};
}
schedule();
})();