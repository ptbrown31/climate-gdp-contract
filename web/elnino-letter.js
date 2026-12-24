"use strict";
// All inputs are frozen at the Letter's run. Temperatures are anomalies in °C.
// GDP is in 100 times natural logs. Indices in time series are calendar years.
function letterModel(data) {
  const decode = s => new Float64Array(Uint8Array.from(atob(s), ch => ch.charCodeAt(0)).buffer);
  const weather=decode(data.weather), n=data.n, path=data.idx, b=data.b, r=data.r, f=data.f;
  const years=(first,last)=>Array.from({length:last-first+1},(_,i)=>first+i);
  const sum=v=>v.reduce((a,x)=>a+x,0), mean=v=>sum(v)/v.length;
  const quant=(x,p)=>{const i=p*(x.length-1), j=Math.floor(i);return x[j]+(x[Math.ceil(i)]-x[j])*(i-j)};
  // Interpolated quantiles without sorting every intermediate GDP path.
  function select(x,k){
    let a=0,b=x.length-1;
    while(a<b){
      const v=x[(a+b)>>>1];let i=a,j=b;
      while(i<=j){
        while(x[i]<v)i++;
        while(x[j]>v)j--;
        if(i<=j){const t=x[i];x[i++]=x[j];x[j--]=t}
      }
      if(k<=j)b=j;
      else if(k>=i)a=i;
      else break;
    }
    return x[k];
  }
  function percentile(x,p){
    const i=p*(x.length-1),j=Math.floor(i),a=select(x,j);
    return a+(select(x,Math.ceil(i))-a)*(i-j);
  }
  const chance=(v,x)=>{let a=0,z=v.length;while(a<z){const m=(a+z)>>>1;if(v[m]<=x)a=m+1;else z=m}return 1-a/v.length};
  const ref=(t,c,y)=>c[0]+c[1]*t[y-2]+c[2]*t[y-3];
  const sign=(s,y)=>r[0]+r[1]*s[y-1]+r[2]*s[y-2];
  const {end,windows:W,threshold:contract}=data.design, H=end-2026;
  const lastCandidate=2037,selected=Uint8Array.from(atob(data.study.sequence),c=>c.charCodeAt(0));
  const original=new Float64Array(lastCandidate+1);
  original.set(data.hist,1950);
  const zero=()=>new Float64Array(lastCandidate+1);
  const future=years(2026,end);
  // Reuse the same residual in every scenario. A changed annual
  // temperature becomes the new lag for the following forecast year.
  const expected=(year,prev)=>f[0]+f[1]*(year-1997)+f[2]*prev;
  const residual=weather.slice();
  for(let k=2;k<=H;k++)for(let p=0;p<n;p++)
    residual[k*n+p]-=expected(2026+k,weather[(k-1)*n+p]);
  let last=-1, lastFraction=-1, D,d;
  // All shifts are common additions in percentage points per growth year.
  // Use the translated comparison grid only for the diagnostic optimum.
  function simulate({temp={},gdp={},spec=0,fraction=1}={}) {
    const source=data.responses[spec];
    const e=fraction===1?source:{...source,...Object.fromEntries(['point','hi','lo'].map(k=>[k,source[k].map(x=>x*fraction)]))};
    if(last!==spec||lastFraction!==fraction){
      // Scale the entire response draw before computing either historical or future effects.
      D=decode(e.draws);last=spec;lastFraction=fraction;
      if(fraction!==1)for(let i=0;i<D.length;i++)D[i]*=fraction;
      d=D.slice();
      for(let i=0;i<D.length;i++)if(i%11)d[i]-=D[i-1];
    }
    const T=original.slice(),shock=zero(),input=zero(),growth=zero(),level=zero(),rolling=zero(),clean=zero();
    for(let y=1953;y<=2025;y++){
      T[y]=temp[y]??T[y];shock[y]=T[y]-ref(T,b,y);
      if(y>=1955)input[y]=shock[y]-sign(shock,y);
    }
    level[1990]=data.base;
    for(let y=1991;y<=2025;y++){
      growth[y]=gdp[y]??data.history[y-1991];
      level[y]=level[y-1]*Math.exp(growth[y]/100);
      if(y>=1990+H)rolling[y]=(100/H)*Math.log(level[y]/level[y-H]);
    }
    // For every bootstrap response, construct a prefix sum of historical
    // temperature effects. The same response draw removes and adds effects.
    const past=new Float64Array(D.length/11*36);
    for(let j=0;j<D.length/11;j++){
      let a=0;
      for(let y=1991;y<=2025;y++){
        for(let h=0;h<=10;h++)a+=d[11*j+h]*input[y-h];
        past[j*36+y-1990]=a;
      }
    }
    const tDraw=future.map(()=>new Float64Array(n)),sDraw=future.map(()=>new Float64Array(n));
    const uMean=zero(), contribution=zero(), gross=future.map(()=>new Float64Array(n));
    // Group the forecast shocks by bootstrap curve. This retains the
    // actual pairings, including the small sample covariance in each year.
    const weights = () => years(2026,lastCandidate).map(()=>new Float64Array(D.length/11));
    const rawWeights=weights(), adjustedWeights=weights(), stepWeights=weights();
    const row=new Uint32Array(n), freq=new Uint32Array(D.length/11);
    for(let i=0;i<n;i++){
      const a=path[i]*11;
      row[i]=path[i]*36;freq[path[i]]++;
      let effect=0;
      for(let k=0;k<=lastCandidate-2026;k++){
        const y=2026+k;
        T[y]=temp[y]??(k<2?weather[k*n+i]:expected(y,T[y-1])+(k<=H?residual[k*n+i]:data.study.innovations[selected[(k-H-1)*n+i]]));
        shock[y]=T[y]-ref(T,b,y);input[y]=shock[y]-sign(shock,y);
        rawWeights[k][path[i]]+=shock[y];
        stepWeights[k][path[i]]+=T[y]-T[y-1];
        adjustedWeights[k][path[i]]+=input[y];
        if(k>H)continue;
        tDraw[k][i]=T[y];sDraw[k][i]=shock[y];uMean[y]+=input[y]/n;
        if(k>0){
          for(let h=0;h<=10;h++)effect+=d[a+h]*input[y-h];
          gross[k][i]=effect;
        }
      }
      for(let y=2017;y<=end;y++){
        const lastLevel=D[a+Math.min(10,end-y)], start=y>2026?0:D[a+2026-y];
        contribution[y]+=input[y]*(lastLevel-start)/n;
      }
    }
    const tband={},sband={};
    for(let k=0;k<=H;k++){
      const y=2026+k,p=.05,tt=tDraw[k],ss=sDraw[k];
      T[y]=mean(tt);shock[y]=mean(ss);input[y]=uMean[y];
      tt.sort();ss.sort();tband[y]=[quant(tt,p),quant(tt,1-p)];sband[y]=[quant(ss,p),quant(ss,1-p)];
    }
    // Extend the annual diagnostics independently of the chosen contract window.
    for(let y=end+1;y<=lastCandidate;y++){
      shock[y]=sum(rawWeights[y-2026])/n;
      input[y]=sum(adjustedWeights[y-2026])/n;
      T[y]=shock[y]+ref(T,b,y);
    }
    const reference=zero(), predicted=zero();
    for(let y=1990;y<=lastCandidate;y++){reference[y]=ref(T,b,y);predicted[y]=sign(shock,y)}
    for(let j=0;j<W;j++){
      let a=0;
      for(let k=0;k<freq.length;k++)a+=freq[k]*(past[k*36+j+H]-past[k*36+j]);
      clean[j+1990+H]=rolling[j+1990+H]-a/(n*H);
    }
    const rateN=Float64Array.from(years(1990+H,2025),y=>rolling[y]).sort();
    level[2026]=level[2025]*Math.exp(mean(rateN)/100);
    const point=(x)=>level[2026]*Math.exp(x/100);
    const series=()=>({level:[level[2026]],lo:[level[2026]],hi:[level[2026]],annual:[],cumulative:0});
    const N=series(),L=series();
    // Cross each path with every window, at equal weight. A multi-year rate
    // remains a single draw even though it shares years with nearby windows.
    for(let k=1;k<=H;k++){
      const x=new Float64Array(W),z=new Float64Array(n*W);
      for(let j=0;j<W;j++)for(let c=1;c<=k;c++)x[j]+=growth[1990+j+c];
      for(let i=0;i<n;i++){
        const p=row[i],future=gross[k][i];
        for(let j=0;j<W;j++)z[W*i+j]=x[j]+future-(past[p+j+k]-past[p+j]);
      }
      for(const [view,v] of [[N,x],[L,z]]){
        let total=0;
        for(let h=0;h<v.length;h++)total+=v[h];
        const center=total/v.length;
        view.annual.push(center-view.cumulative);view.cumulative=center;
        view.level.push(point(center));
        view.lo.push(point(percentile(v,.05)));view.hi.push(point(percentile(v,.95)));
        if(k===H){
          for(let i=0;i<v.length;i++)v[i]/=H;
          v.sort();view.rates=v;view.mean=center/H;
        }
      }
    }
    const meanTheta=years(0,10).map(h=>freq.reduce((a,count,k)=>a+count*D[11*k+h],0)/n);
    // A contribution is indexed by the year of the shock, not by the
    // year of a temperature observation used in several different shocks.
    const annual=[];
    for(let year=1991;year<=lastCandidate;year++){
      for(let h=0;h<=10;h++){
        const t=year-h,dx=meanTheta[h]-(h?meanTheta[h-1]:0);
        const value=(z,weights)=>t<2026 ? dx*z[t]:
          weights[t-2026].reduce((a,u,i)=>a+u*d[11*i+h],0)/n;
        annual.push({growth:year,shock:t,adjusted:value(input,adjustedWeights),measured:value(shock,rawWeights)});
      }
    }
    const cohort=years(2017,end);
    function attribution(values,paired){
      const curves=cohort.map(year=>{
        const profile=meanTheta.map((theta,h)=>year<2026 ? theta*values[year] :
          paired[year-2026].reduce((a,v,j)=>a+v*D[11*j+h],0)/n);
        const levels=cohort.map(t=>t<year?0:profile[Math.min(t-year,10)]);
        // Both projections inherit 2026 GDP. Rebase each shock separately
        // before summing, including zeros before a forecast shock occurs.
        const base=cohort.indexOf(2026);
        const sinceBase=levels.slice(base).map(value=>value-levels[base]);
        return {year,levels,sinceBase,change:sinceBase.at(-1)};
      });
      const total=cohort.map((_,i)=>sum(curves.map(c=>c.levels[i])));
      // Apply the same rule to each successive prefix of the equally weighted
      // historical windows. Each window is crossed with every response.
      const past=[0],diff=meanTheta.map((v,i)=>v-(i?meanTheta[i-1]:0));
      for(let k=1;k<=H;k++){
        let a=0;
        for(let y=1990+k;y<=2025-H+k;y++)for(let h=0;h<=10;h++)a+=diff[h]*values[y-h];
        past.push(past[k-1]+a/W);
      }
      const gross=future.map((_,k)=>total[9+k]-total[9]);
      const gap=gross.map((x,k)=>x-past[k]);
      return {curves,total,gross,past,gap};
    }
    const raw=attribution(shock,rawWeights), adjusted=attribution(input,adjustedWeights);
    // A separate linear decomposition, indexed by temperature change.
    // Keep the path through 2016 and accumulate the subsequent annual
    // differences. Each difference acts on every applicable later shock.
    const stepS=h=>h<0?0:1-(h>=2?b[1]:0)-(h>=3?b[2]:0);
    const stepU=h=>stepS(h)-r[1]*stepS(h-1)-r[2]*stepS(h-2);
    const increments=cohort.map(year=>{
      const curve=meanTheta.map((v,h)=>year<2026 ? v*(T[year]-T[year-1]) :
        stepWeights[year-2026].reduce((a,val,j)=>a+val*D[11*j+h],0)/n);
      const at=h=>h<0?0:curve[Math.min(10,h)];
      let points=0;
      for(let t=year;t<=end;t++)points+=stepU(t-year)*(at(end-t)-at(2026-t));
      return points;
    });
    const flat=T.slice(),flatS=shock.slice();
    flat.fill(T[2016],2017);
    let constant=0;
    for(const t of cohort){
      flatS[t]=flat[t]-ref(flat,b,t);
      constant+=(flatS[t]-sign(flatS,t))*(meanTheta[Math.min(10,end-t)]-(t>2026?0:meanTheta[2026-t]));
    }
    return {annual,cohort,raw,adjusted,increments,constant,meanTheta,T,reference,shock,predicted,input,tband,sband,growth,level,rolling,clean,N,L,contribution,
      response:e,fraction,yearEffect:mean(gross[H])};
  }
  // A location shift preserves draw order. Reuse the paired simulations while
  // dragging the growth control, including when switching threshold modes.
  let cacheKey,base;
  function run({shift=0,threshold=contract,follow=false,...parameters}={}){
    const key=JSON.stringify(parameters);
    if(key!==cacheKey){base=simulate(parameters);cacheKey=key}
    function shifted(source){
      if(!shift)return {...source};
      const translate=arr=>arr.map((value,k)=>value*Math.exp(k*shift/100));
      const rates=source.rates.slice();
      for(let i=0;i<rates.length;i++)rates[i]+=shift;
      return {...source,rates,mean:source.mean+shift,cumulative:source.cumulative+H*shift,
        annual:source.annual.map(v=>v+shift),level:translate(source.level),
        lo:translate(source.lo),hi:translate(source.hi)};
    }
    const N=shifted(base.N),L=shifted(base.L);
    // All inputs except growth shift stay fixed across panel 9c rows.
    const scenarios=[...new Set([-.5,0,.5,shift])].sort((a,b)=>a-b).map(delta=>{
      const offset=delta-shift;
      const n=chance(N.rates,threshold-offset),l=chance(L.rates,threshold-offset);
      return {delta,n,l,J:n-l,mean:N.mean+offset};
    });
    const grid=years(10,22).map(q=>{
      const cut=Math.round(q+shift*10)/10;
      return {cut,J:chance(N.rates,cut)-chance(L.rates,cut)};
    });
    const peak=grid.reduce((a,v)=>v.J>a.J?v:a);
    const best=grid.every(v=>Math.abs(v.J-peak.J)<1e-12)?null:peak;
    const selected=follow&&best?best.cut:threshold;
    N.yes=chance(N.rates,selected);L.yes=chance(L.rates,selected);
    return {...base,N,L,shift,threshold:selected,follow,best,scenarios,J:N.yes-L.yes};
  }
  return {run,chance,years,mean};
}
if(typeof module!=='undefined')module.exports=letterModel;

