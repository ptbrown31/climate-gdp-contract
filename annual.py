from pathlib import Path
import numpy as np, pandas as pd,json,sys
D=Path(__file__).resolve().parent
import os
os.chdir(D/'results')
R=D/'results'
sys.path.insert(0,str(D))
from study import sources as S
from temperature_path import START, fit
df=S.read_bk_ts(D/'proof/upstream/1_empirics/data/micc_pwt_ts.dta')
wdi,_=S.read_wdi_json(D/'inputs/WDI.json')
T=S.read_noaa_cag(D/'inputs/NOAA-annual.csv')
m=json.loads((R/'assumptions.json').read_text())
v=np.load(R/'paths.npz')
n=50000
f,err=fit(np.r_[T.loc[START:2025].values,m["now"]])
k=v['idx'];dx=np.load(R/'main.npy')[k,:];dh=np.diff(dx,axis=1,prepend=0)
print('inputs',v['forecast'].shape,len(T),dx.shape,dh.mean(0).round(3))
z={y:float(T[y]) for y in range(1950,2026)}
z[2026]=v['forecast'][0];z[2027]=v['forecast'][1]
g=np.random.default_rng(m['seed']+2)
for y in range(2028,2038):
 z[y]=f[0]+f[1]*(y-START)+f[2]*z[y-1]+g.choice(err,size=n)
for i in range(12):np.testing.assert_allclose(z[2026+i],v['forecast'][i])
dT={t:z[t]-z[t-1] for t in range(1951,2038)}
annual=[]
for y in range(1991,2038):
 for j in range(11):
  annual.append([y,y-j,j,(dh[:,j]*dT[y-j]).mean()])
co=pd.DataFrame(annual,columns=['growth','change','lag','effect']); co.to_csv('annual.csv',index=False)
levels=co.groupby('growth')[['effect']].sum()
levels.to_csv('sums.csv')
tau=levels.effect
dat=pd.DataFrame([[t,np.mean(z[t]),*np.quantile(z[t],[.05,.95]),np.mean(dT[t]),*np.quantile(dT[t],[.05,.95])] for t in range(1990,2038)],columns=['year','anomaly','lo','hi','change','cl','ch']).set_index('year')
dat.to_csv('T.csv')
np.testing.assert_allclose(dat.loc[2026:,'lo'],pd.read_csv(R/'temperature.csv').set_index('year').loc[2026:,'low'])
print('yearly changes 2027',co.query('growth==2027').round(4).to_string(index=False))
print('annual effects',levels.loc[2025:].T.round(3).to_string())
gppp=pd.Series(v['growth'],index=np.arange(1991,2026))
hist=pd.DataFrame({'growth':gppp,'temperature':tau.loc[:2025],'adjusted':gppp-tau.loc[:2025]})
hist.to_csv('growth.csv')
print(hist.mean().round(5),hist.iloc[-5:].round(4))
for c in ['rgdppc_world_pwt','rgdppc_world_wdi']:
 q=df[c].dropna()
 print(c,q.index.min(),q.index.max(),q.loc[[1990,2019]].values,df['ln'+c].loc[[1990,2019]].values)
print('Observed 2009-10',gppp.loc[[2009,2010]])
rows=[]
for label,lev in [('WB PPP 1990',wdi),('WB PPP 2000',wdi.loc[2000:]),('WB PPP 2010',wdi.loc[2010:]),('WB PPP matched',wdi.loc[:2019]),('PWT',df.rgdppc_world_pwt.loc[1990:2019]),('WB MER',df.rgdppc_world_wdi.loc[1990:2019])]:
 assert not any(lev.isna())
 for h in range(1,14):
  growth=(100/h*np.log(lev/lev.shift(h))).dropna()
  rows.append([label,h,len(growth),growth.mean(),*np.quantile(growth,[.05,.95]),growth.std()])
stat=pd.DataFrame(rows,columns=['series','duration','count','mean','lo','hi','sd'])
stat.to_csv('sampling.csv',index=False)
print(stat[stat.duration.isin([1,5])].round(4).to_string(index=False))
p=pd.read_csv(R/'response_lines.csv',index_col=0)
q=co.pivot(index='change',columns='growth',values='effect').fillna(0)
for yr in range(2027,2036):
 np.testing.assert_allclose(p[str(yr)]-p[str(yr-1)],q.loc[p.index,yr],atol=1e-12)
a=hist.rolling(5).mean().dropna()
np.testing.assert_allclose(a.growth.values,pd.read_csv(R/'historical_windows.csv').observed.values)
np.testing.assert_allclose(a.adjusted.values,pd.read_csv(R/'historical_windows.csv').adjusted.values)
print(a.mean())
result=[]
for y in range(2027,2032):
 slot=y-2027
 span=hist.iloc[slot:slot+31]
 result.append([y,span.growth.mean(),span.temperature.mean(),span.adjusted.mean(),tau[y],span.adjusted.mean()+tau[y],tau[y]-span.temperature.mean()])
parts=pd.DataFrame(result,columns=['year','N','past','adjusted','future','L','gap']).set_index('year')
parts.to_csv('parts.csv')
print(parts.round(3))
levels=pd.read_csv(R/'levels.csv')
for k in ['a','b']: np.testing.assert_allclose(100*np.diff(np.log(levels[k+'_mean'])),parts[{'a':'N','b':'L'}[k]])
for expr in ['change==2027','change<2027','change>2027']:
 print(expr,co.query('2027<=growth<=2031 and '+expr).effect.sum())
print('Verified every annual component against levels and the test window.')
