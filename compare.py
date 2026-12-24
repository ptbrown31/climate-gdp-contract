"""Vary the historical fitting length and rerun every candidate test."""
import sys,ctypes as ct,time, json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np,pandas as pd
from accuracy import D,T,fit,W
from concurrent.futures import ThreadPoolExecutor
start=time.time()
R=D/'results'
m=json.loads((R/'assumptions.json').read_text())
v=np.load(R/'paths.npz')
seed=m['seed']
idx=np.ascontiguousarray(v['idx'],dtype=np.int32)
n=len(idx)
assert n==50000
b,r,growth=v['b'],v['r'],v['growth']
bank=np.load(R/'PWT_ts.npy')
dd=np.diff(bank,axis=1,prepend=0.)
dm=dd[idx].T.copy()
hist={k:T[k] for k in range(1950,2026)}
hist[2026],hist[2027]=v['forecast'][:2]
assert (hist[2026]==m["now"]).all()
def shocks(t,to):
    s={y:t[y]-b[0]-b[1]*t[y-2]-b[2]*t[y-3] for y in range(1953,to+1)}
    return {y:s[y]-r[0]-r[1]*s[y-1]-r[2]*s[y-2] for y in range(1955,to+1)}
u=shocks(hist,2025)
H=dd @ np.array([[u[y-j] for y in range(1991,2026)] for j in range(11)])
win=np.lib.stride_tricks.sliding_window_view
cuts=np.arange(10,23)/10
sets={}
for B in range(2024,2028):
    k=max(B,2025)
    known=growth[-1] if B==2024 else 0.
    for E in range(2028,2038):
        l=E-k
        past=win(growth,l).sum(1)
        h=np.ascontiguousarray(win(H,l,axis=1).sum(2))
        emp=(past+known)/(E-B)
        pn=(emp[:,None]>cuts).mean(0)
        sets[B,E]=(k,known,past,h,pn,emp.mean(),h.mean(1)[idx].mean())
import tempfile,shutil,subprocess
compiler=shutil.which("cc")
if compiler and sys.platform!="win32":
    with tempfile.TemporaryDirectory() as tmp:
        lib=Path(tmp)/"count.so"
        subprocess.run([compiler,"-O3","-ffp-contract=off","-shared","-fPIC",str(D/"count.c"),"-o",str(lib)],check=True)
        count=ct.CDLL(str(lib)).count
    dbl=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS')
    it=np.ctypeslib.ndpointer(dtype=np.int32,flags='C_CONTIGUOUS')
    count.argtypes=(ct.c_int,ct.c_int,ct.c_int,ct.c_double,it,dbl,dbl,dbl,dbl,it)
    count.restype=None
else:
    def count(n,length,duration,known,idx,past,h,total,cuts,cnt):
        annual=(past+known+total[:,None]-h[idx])/duration
        cnt[:]=np.bincount(np.searchsorted(cuts,annual.ravel(),side="left"),minlength=14)
def project(w,sort_res=False):
    first=2027-w
    (a,beta,phi),errors=fit(np.r_[T.loc[first:2025].values,m["now"]])
    slope=beta/(1-phi)
    assert abs(phi)<1
    t=hist.copy()
    rng=np.random.default_rng(seed+2)
    if sort_res:errors=np.sort(errors)
    if sort_res:rng=np.random.default_rng(seed+9)
    for y in range(2028,2038):
        t[y]=a+beta*(y-first)+phi*t[y-1]+rng.choice(errors,size=n)
    if w==30 and not sort_res:
        for i in range(6):np.testing.assert_array_equal(t[i+2026],v['forecast'][i])
    u=shocks(t,2037)
    F={y:sum(dm[j]*u[y-j] for j in range(11)) for y in range(2026,2038)}
    result=[]
    for (B,E),(k,known,past,h,pn,mean,meanHist) in sets.items():
        total=sum(F[j] for j in range(k+1,E+1))
        cnt=np.zeros(14,np.int32)
        count(n,len(past),E-B,known,idx,past,h,total,cuts,cnt)
        assert cnt.sum()==n*len(past)
        pl=cnt[:0:-1].cumsum()[::-1]/cnt.sum()
        ml=mean+(total.mean()-meanHist)/(E-B)
        if w in [10,25,30,35,55,77,100] and (B,E) in [(2026,2031),(2026,2030)]:
            annual=(past+known+total[:,None]-h[idx])/(E-B)
            np.testing.assert_array_equal(pl,np.array([(annual>c).mean() for c in cuts]))
            np.testing.assert_allclose(ml,annual.mean())
        result.extend([(w,B,E,c,mean,ml,pi,pj,pi-pj) for c,pi,pj in zip(cuts,pn,pl)])
    table=pd.DataFrame(result,columns=['w','base','final','threshold','mean_N','mean_L','yes_N','yes_L','J'])
    rank=table.sort_values('J',ascending=False,kind='stable')
    if w==30 and not sort_res:
        np.testing.assert_allclose(rank.drop(columns='w').values,pd.read_csv(R/'all_designs.csv').values,atol=1e-12,rtol=0)
    elig=rank[rank.base>=2026]
    best,nextbest=elig.iloc[:2].itertuples(index=False)
    fixed=table.query('base==2026 and final==2031 and threshold==1.6').iloc[0]
    def est(z):
        B,E=z.base,z.final
        k,known,past,h,pn,mean,meanHist=sets[B,E]
        total=sum(F[j] for j in range(k+1,E+1))
        return z.yes_N-(((past+known+total[:,None]-h[idx])/(E-B))>z.threshold).mean(1)
    delta=est(best)-est(nextbest)
    assert abs(delta.mean()-(best.J-nextbest.J))<1e-12
    se=delta.std(ddof=1)/np.sqrt(n)
    lead=rank.iloc[0]
    row=dict(w=w,first=first,trend_decade=10*slope,phi=phi,residual_sd=errors.std(),**{f'T{y}':t[y].mean() for y in range(2028,2038)},fixed_N=fixed.yes_N,fixed_L=fixed.yes_L,fixed_J=fixed.J,mean_L_fixed=fixed.mean_L,best_base=best.base,best_end=best.final,best_cut=best.threshold,best_N=best.yes_N,best_L=best.yes_L,best_J=best.J,lost_J=best.J-fixed.J,next_J=nextbest.J,delta_se=se,overall_base=int(lead.base),overall_end=int(lead.final),overall_cut=lead.threshold,overall_J=lead.J)
    print(w,round(10*slope,3),round(fixed.yes_L,4),best.base,best.final,best.threshold,round(best.J,5),round(row['lost_J'],5),round(time.time()-start,1),flush=True)
    return row,table
if __name__=='__main__':
    test=[30,25,35,10,15,20,40,45,50,60,70,77,80,90,100]
    order=test+[w for w in W if w not in test]
    with ThreadPoolExecutor(4) as pool:
        trials=list(pool.map(project,order))
    out=pd.DataFrame([l[0] for l in trials]).sort_values('w')
    allsets=pd.concat([l[1] for l in trials]).sort_values(['w','base','final','threshold'])
    out=out.merge(pd.read_csv('accuracy.csv'),on='w')
    out.to_csv('summary.csv',index=False,float_format='%.11g')
    allsets.to_csv('all-tests.csv',index=False,float_format='%.11g')
    print(out.groupby(['best_base','best_end','best_cut']).w.agg(['min','max','count']))
    print('validated all 520 values for 30 years and checked fixed dates at 7 fitting lengths')
