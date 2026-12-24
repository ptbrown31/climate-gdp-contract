"""Annual responses in Figures 1 and 10. Run after simulate.py."""
from pathlib import Path
import numpy as np
import pandas as pd

out = Path(__file__).resolve().parent / "results"
v = np.load(out / "paths.npz")
b, r = v["b"], v["r"]
D = np.load(out / "PWT_ts.npy")[v["idx"]]
T = dict(enumerate(v["history"], 1950))
T.update(dict(enumerate(v["forecast"], 2026)))
import json
design=json.loads((out/'design.json').read_text())
B,E=design['base'],design['end']
years = range(B-9,E+1)

def shocks(t):
    s = {y: t[y]-b[0]-b[1]*t[y-2]-b[2]*t[y-3] for y in range(1953, E+1)}
    u = {y: s[y]-r[0]-r[1]*s[y-1]-r[2]*s[y-2] for y in range(1955, E+1)}
    return s, u

def response(h):
    return D[:, min(h, 10)] if h >= 0 else 0

# Treat each annual change as a step in the level of the anomaly.
# The reference holds temperature at its 2016 value throughout the test end.
# Adding all annual steps recovers the original path draw by draw.
def growth_effect(values):
    return sum(values[y] * (response(E-y)-response(B-y)) for y in years)

s, u = shocks(T)
flat = {y:T[min(2016,y)] for y in T}
start = growth_effect(shocks(flat)[1])
rows, lines, bridges = [], [], []
step_sum = start.copy()
for year in years:
    increment = T[year]-T[year-1]
    added = {y: flat[y]+increment if y>=year else flat[y] for y in flat}
    diff = growth_effect(shocks(added)[1]) - start
    step_sum += diff
    row = dict(year=year, anomaly=np.mean(T[year]), annual_change=np.mean(increment),
               reference=np.mean(T[year]-s[year]), shock=np.mean(s[year]),
               predicted=np.mean(s[year]-u[year]), adjusted=np.mean(u[year]),
               temperature_step_points=diff.mean())
    for label, values in [('measured', s), ('adjusted', u)]:
        series = [float(np.mean(values[year]*response(y-year))) for y in years]
        row[label+'_points'] = series[-1]-series[9]
        lines.append(dict(rule=label, shock_year=year, **dict(zip(map(str,years),series))))
    rows.append(row)
np.testing.assert_allclose(step_sum, growth_effect(u), atol=1e-10)
np.testing.assert_allclose([i['adjusted_points'] for i in rows],
    pd.read_csv(out/'years.csv').query('year >= 2017').effect, atol=1e-10)
for label, values in [('measured', s), ('adjusted', u)]:
    total = np.sum([[line[str(y)] for y in years] for line in lines if line['rule']==label],axis=0)
    theta = D.mean(axis=0)
    def level(h):
        return theta[min(h,10)] if h >= 0 else 0.
    for k in range(E-B+1):
        past = np.mean([sum(values[t]*(level(j+k-t)-level(j-t)) for t in range(j-9,j+k+1))
                        for j in range(1990,1990+design["windows"])])
        gross = total[9+k]-total[9]
        bridges.append(dict(rule=label, year=B+k, sum_of_levels=total[9+k],
                            change_since_2026=gross, historical_change=past, gap=gross-past))
np.testing.assert_allclose(bridges[-1]['gap'],-pd.read_csv(out/'levels.csv').gap.iloc[-1],atol=1e-9)
pd.DataFrame(lines).to_csv(out/'response_lines.csv',index=False)
pd.DataFrame(rows).to_csv(out/'shock_years.csv',index=False)
# Figure 1c. Express all plotted effects as changes since the shared
# 2026 base. The last column is the independent endpoint check in Fig. 10a.
adjusted = pd.DataFrame(lines).query("rule == 'adjusted'").set_index("shock_year")
window = adjusted[[str(t) for t in range(2026, E+1)]].sub(adjusted["2026"], axis=0)
np.testing.assert_allclose(window[str(E)], [i["adjusted_points"] for i in rows], atol=1e-10)
np.testing.assert_allclose(window.sum(), [i["change_since_2026"] for i in bridges
                                          if i["rule"] == "adjusted"], atol=1e-10)
window.to_csv(out/"growth_since_2026.csv")
pd.DataFrame(bridges).to_csv(out/'growth_gap.csv',index=False)
print('All annual contributions verified. Flat 2016 temperature contribution:',start.mean())
