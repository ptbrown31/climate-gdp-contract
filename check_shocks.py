"""Check the temperature-filter lag convention, the GDP regression and the Letter's extension."""

from pathlib import Path
import numpy as np
import pandas as pd
import json

base = Path(__file__).resolve().parent
archive = base / "proof/upstream/1_empirics"
out = base / "results"
z = (
    pd.read_stata(archive / "data/micc_pwt_ts.dta", convert_categoricals=False)
    .set_index("year")
    .astype(float)
)
p = z.gtmp_bkly_aw_dtfe2s
r = z.gtmp_bkly_aw_dtfe2
T = z.gtmpanom_bkly_aw
cfg = json.loads((out / "assumptions.json").read_text())


def reg(y, *xs):
    X = np.column_stack((np.ones(len(y)), *xs))
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    return b, y - X @ b


# Recover the reference implicit in the released temperature errors.
# Fitting the reference to the difference between temperature and shock tests
# the exact identity without imposing an unavailable start or end of the series.
j = np.arange(1963, 2020)
series = []
for lags in [[2, 3], [2, 3, 4], [1, 2], [2, 4]]:
    b0, err = reg(T.loc[j].values - r.loc[j].values, *[T.loc[j - i] for i in lags])
    print(lags, b0, abs(err).max())
    series.append(
        dict(
            lags=",".join(map(str, lags)),
            constant=b0[0],
            **{f"b{k}": u for k, u in zip(lags, b0[1:])},
            max_error=abs(err).max(),
        )
    )
assert series[0]["max_error"] < 1.0e-12 and abs(series[1]["b4"]) < 1.0e-12
pd.DataFrame(series).to_csv(out / "bk_temperature_lags.csv", index=False)
scale = (p / r).dropna()
print("Stata LP shock normalization vs raw", scale.min(), scale.max())
assert np.max(np.abs(scale / scale.mean() - 1)) < np.finfo("float32").eps
ar, _ = reg(p.loc[j].values, p.loc[j - 1], p.loc[j - 2])
assert np.allclose(ar, cfg["ar"], rtol=0, atol=1e-12)
# Local projections in s01S_lp_ts_globalshock.do
g = z.lnrgdppc_world_pwt
dg = g.diff()
R = z.recessiondates
co = pd.read_csv(archive / "output/gshock_tsS.csv").blnrgdppc_world_pwt
lp = []
for h in range(11):
    k = j[j <= 2019 - h]
    controls = [
        p.loc[k - 1],
        p.loc[k - 2],
        dg.loc[k - 1],
        dg.loc[k - 2],
        R.loc[k],
        R.loc[k - 1],
        R.loc[k - 2],
        k - 1959,
    ]
    coef, _ = reg(g.loc[k + h].values - g.loc[k - 1].values, p.loc[k], *controls)
    aux, res = reg(p.loc[k].values, *controls)
    own = (
        p.loc[k].values
        - ar[0]
        - ar[1] * p.loc[k - 1].values
        - ar[2] * p.loc[k - 2].values
    )
    lp.append(
        dict(
            h=h,
            ours=coef[1],
            archive=co[h],
            shock_lag1_full_controls=aux[1],
            shock_lag2_full_controls=aux[2],
            corr_with_letter=np.corrcoef(own, res)[0, 1],
        )
    )
lp = pd.DataFrame(lp)
print("GDP response, max discrepancy", max(abs(lp.ours - lp.archive)))
assert max(abs(lp.ours - lp.archive)) < 1.0e-6
lp.to_csv(out / "bk_gdp_lags.csv", index=False)
t = (
    pd.read_csv(base / "inputs/NOAA-annual.csv", index_col=0, comment="#")
    .iloc[:, 0]
    .loc[1950:2025]
)
k = np.arange(1953, 2023)
b, _ = reg(t.loc[k].values, t.loc[k - 2], t.loc[k - 3])
assert np.allclose(b, cfg["frozen"], rtol=0, atol=1.0e-12)
t.loc[2026] = json.loads((out / "timeline.json").read_text())["T_mean"][0]
t.loc[2027] = json.loads((out / "timeline.json").read_text())["T_mean"][1]


def ref(t):
    return b[0] + b[1] * t.shift(2) + b[2] * t.shift(3)


s = t - ref(t)
a = ar[1] * s.shift(1)
c = ar[2] * s.shift(2)
pred = ar[0] + a + c
alt = t.copy()
alt.loc[2024] += 0.10
table = pd.DataFrame(
    dict(
        temperature=t,
        reference=ref(t),
        shock=s,
        intercept=ar[0],
        from_last=a,
        from_two_years_earlier=c,
        prediction=pred,
        adjusted=s - pred,
        delta_for_warmer_2024=alt - ref(alt) - s,
    )
)
years = pd.read_csv(out / "years.csv", index_col=0).loc[2017:2027]
assert np.allclose(
    table.loc[2017:2027, ["shock", "adjusted"]].values,
    years[["shock", "input"]].values,
    atol=1.0e-12,
    rtol=0,
)
table.loc[1953:].to_csv(out / "shock_example.csv", index_label="year")
print("Temperature filter, lag rule", b, ar)
