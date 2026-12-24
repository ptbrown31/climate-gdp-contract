"""Compare the public tables with a fresh run, including all 47,320 designs."""
from pathlib import Path
import pandas as pd
import numpy as np
root=Path(__file__).resolve().parent
for path in sorted((root/'tables').glob('*.csv')):
    built=pd.read_csv(root/'results'/path.name)
    published=pd.read_csv(path)
    pd.testing.assert_frame_equal(built,published,check_dtype=False,rtol=1e-6,atol=1.1e-6)
    print("Matched",path.name,len(built))
q=pd.read_csv(root/'results/summary.csv')
assert len(q)==91
assert len(pd.read_csv(root/'results/all-tests.csv'))==91*520
assert q.loc[q.rmse.idxmin(),'w']==25 and q.loc[q.mae.idxmin(),'w']==35
assert sorted(q.nsmallest(13,'rmse').w)==list(range(24,37))
assert (q.best_base==2026).all()
np.testing.assert_array_equal(q.best_end,np.where(q.w.between(41,86),2030,2031))
np.testing.assert_allclose(q.best_cut,np.where(q.w.between(41,86)|(q.w==10),1.5,1.6))
assert abs(q.lost_J.max()-.026881895)<1e-6
print('Verified the forecast comparison and prospective parameters for every fit.')
