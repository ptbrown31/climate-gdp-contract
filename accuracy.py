"""Out-of-sample skill using the same information set at each El Nino.
reproduce.py runs this module before compare.py, which reads accuracy.csv.
"""
from pathlib import Path
import sys
import numpy as np, pandas as pd
D=Path(__file__).resolve().parent
import os
os.chdir(D/'results')
sys.path.insert(0,str(D))
from temperature_path import WINDOW, fit
T=pd.read_csv(D/'inputs/NOAA-annual.csv',comment='#',index_col=0).iloc[:,0]
assert T.index[0]==1850 and T.index[-1]==2025 and not T.isna().any()
winter=pd.read_csv(D/'inputs/RONI.txt',sep=r'\s+')
winter.columns=['season','year','roni']
events=winter.query("season=='DJF' & roni>=1.5 & year+4<=2025").year.tolist()
main=[e for e in events if e>=1970]
assert main==[1973,1983,1992,1998,2016]
assert events==[1958,1966]+main
W=list(range(10,101))
def train(w,e):
    start=e-w
    return start,*fit(T.loc[start:e-1].values)
def hindcast(w,e,leads=4):
    start,(alpha,beta,phi),_=train(w,e)
    last=T.loc[e]
    for lead in range(1,leads+1):
        y=e+lead
        last=alpha+beta*(y-start)+phi*last
        yield [w,e,lead,y,start,T.loc[y],last,last-T.loc[y]]
def evaluate():
    raw=[a for w in W for e in range(1970,2022) for a in hindcast(w,e,min(9,2025-e))]
    raw += [a for w in W for e in [1958,1966] for a in hindcast(w,e,9)]
    df=pd.DataFrame(raw,columns=['w','event','lead','year','start','actual','forecast','error'])
    df['sq']=df.error**2;df['ab']=abs(df.error)
    np.testing.assert_allclose(df.query('event in @main and lead<=4 and w==@WINDOW').error,pd.read_csv(D/'results/verification.csv').error)
    # Comparator fitted to all years since 1950, reported with Fig. 3.
    baseline=pd.DataFrame([a for e in main for a in hindcast(e-1950,e)],columns=df.columns[:8])
    baseline.to_csv('expanding.csv',index=False)
    print("Since 1950",np.sqrt((baseline.error**2).mean()),abs(baseline.error).mean())
    ev=df[df.event.isin(events)]
    ev.to_csv('hindcasts.csv',index=False,float_format='%.10g')
    q=ev[(ev.event>=1970)&(ev.lead<=4)]
    results=pd.DataFrame(index=pd.Index(W,name='w'))
    def add(s,x):
        g=x.groupby('w')
        results[s+'rmse']=np.sqrt(g.sq.mean())
        results[s+'mae']=g.ab.mean()
        results[s+'bias']=g.error.mean()
    add('',q)
    for l in range(1,5):add(f'h{l}_',q[q.lead==l])
    for e in main:
        add(f'omit{e}_',q[q.event!=e]);add(f'event{e}_',q[q.event==e])
    add('seven_',ev[ev.lead<=4])
    add('nineyr_',ev[ev.event>=1970])
    add('all_',df[(df.event>=1970)&(df.lead<=4)])
    add('early_',q[q.lead<=2]);add('late_',q[q.lead>2])
    add('recent_',q[q.event>=1990])
    results.to_csv('accuracy.csv')
    print('RMSE optimum, MAE optimum, scores of the main fit',flush=True)
    for s in [x.removesuffix('rmse') for x in results if x.endswith('rmse')]:
        a,b=results.loc[W,s+'rmse'],results.loc[W,s+'mae']
        print(s,a.idxmin(),round(a.min(),5),b.idxmin(),round(b.min(),5),round(a[WINDOW],5),round(b[WINDOW],5))
    print(results.loc[[10,15,20,25,30,35,40,45,50,60,70,77,80,90,100],['rmse','mae','bias','h4_bias','seven_rmse','all_rmse','nineyr_rmse']].round(4).to_string())
    print(results.loc[W].nsmallest(13,'rmse').iloc[:,:3])
if __name__=='__main__':evaluate()