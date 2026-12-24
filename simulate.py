"""Run the ex ante test on the forecast and archived inputs."""

from pathlib import Path
import sys, json, hashlib
from dataclasses import replace
import numpy as np
import pandas as pd
from scipy.stats import norm

base = Path(__file__).resolve().parent

sys.path.insert(0, str(base))
from study import effects as I, sources as S, lp

BK = base / "proof/upstream"
src = base / "inputs"
out = base / "results"
out.mkdir(exist_ok=True)
n = 50000
seed = 20261017

df = S.read_bk_ts(BK / "1_empirics/data/micc_pwt_ts.dta")
df["dummyrecession"] = df["recessiondates"]
sp = lp.LPSpec(
    y="lnrgdppc_world_pwt",
    shock="gtmp_bkly_aw_dtfe2s",
    start=1960,
    end=2019,
    p=2,
    ps=2,
    pr=2,
)
T = S.read_noaa_cag(src / "NOAA-annual.csv")
roni = pd.read_csv(src / "RONI.txt", sep=r"\s+")
roni.columns = ["season", "year", "anom"]
roni["year"] = roni.year.astype(int)
djf = roni[roni.season=="DJF"].set_index("year").anom
wdi, meta = S.read_wdi_json(src / "WDI.json")
assert wdi.index.tolist() == list(range(1990, 2026))
assumed = json.loads((src/'provisional.json').read_text())
T26 = assumed['noaa_2026']
T27 = assumed['noaa_scale_2027_mean']
sd27 = assumed['noaa_scale_2027_sd']


def regress(y, *xs):
    return np.linalg.lstsq(np.column_stack([np.ones(len(y)), *xs]), y, rcond=None)[0]


def fitted(x, stop):
    ix = np.arange(1953, stop + 1)
    return regress(x.loc[ix], x.loc[ix - 2], x.loc[ix - 3])


def pred(b, x, t):
    return b[0] + b[1] * x[t - 2] + b[2] * x[t - 3]


b = fitted(T, 2022)
from temperature_path import fit, validation
validation(T, djf, out)
# Fit the trend and persistence jointly on 30 years including the fixed stand-in.
f, errors = fit(np.r_[T.loc[1997:2025].values,T26])


def temp_shocks(x, co):
    return pd.Series({t: x[t] - pred(co, x, t) for t in range(1953, 2026)})


st = temp_shocks(T, b)
df["NOAA"] = st
df["PPP"] = 100 * np.log(wdi)
s_pwt = df[sp.shock]
ix = np.arange(1963, 2020)
r = regress(s_pwt.loc[ix], s_pwt.loc[ix - 1], s_pwt.loc[ix - 2])
print("measurement", b, "forecast", f, "AR", r, st.tail())


# Direct matrix calculation with separate horizon samples, including lagged growth controls
def direct(spec, h):
    x = df[spec.shock]
    g = df[spec.y].astype(float)
    v = df[spec.rec]
    t = np.arange(spec.start + 3, spec.end - h + 1)
    return regress(
        g.loc[t + h].values - g.loc[t - 1].values,
        x.loc[t],
        x.loc[t - 1],
        x.loc[t - 2],
        g.diff().loc[t - 1],
        g.diff().loc[t - 2],
        v.loc[t],
        v.loc[t - 1],
        v.loc[t - 2],
        t - spec.start + 1,
    )[1]


def estimate(spec):
    fit = lp.lp_irf(df, spec)
    point = fit.b.to_numpy()
    own = np.array([direct(spec, h) for h in range(11)])
    assert np.allclose(own, point, atol=1e-5)
    draws = lp.recentre(lp.wild_bootstrap_irf(df, spec, 4000, seed=123), point)
    return point, draws


theta, draws = estimate(sp)
original = pd.read_csv(BK / "1_empirics/output/gshock_tsS.csv")
phi = original.bgtmp_bkly_aw.to_numpy()
err = max(abs(theta - original.blnrgdppc_world_pwt))
assert err < 1e-6
print("replication max error", err)
curve = []
for key, m, w in [("Original", theta, draws)]:
    lo, hi = np.quantile(w, [0.05, 0.95], axis=0)
    for h in range(11):
        curve.append(
            dict(
                spec=key,
                h=h,
                b=m[h],
                lo=lo[h],
                hi=hi[h],
                N=(57 if key == "Original" else 27) - h,
            )
        )
pd.DataFrame(curve).to_csv(out / "response.csv", index=False)
print("year six", pd.DataFrame(curve).query("h==6"))
rng = np.random.default_rng(seed + 1)
idx = rng.integers(0, 4000, size=n)
# Reserve the first random stream for comparability with the fixed 2026 input.
_, z27 = rng.standard_normal((2,n))


def weather(fixed=None, offset=0, sdmult=1.0):
    t = {j: float(T[j]) for j in range(1950, 2026)}
    t[2026] = np.full(n,T26)
    t[2027] = (
        (T27 + offset + sdmult * sd27 * z27) if fixed is None else np.full(n, fixed)
    )
    # Hold annual innovations fixed across all changes to the starting value.
    g = np.random.default_rng(seed + 2)
    for y in range(2028,2038):
        t[y] = f[0] + f[1]*(y-1997) + f[2]*t[y-1] + g.choice(errors,size=n)
    return t


t = weather()
print("2027 stand-in", T27, sd27, "post-2027 coefficients",f)


def inputs(t, b=b, ar=r):
    sh = {y: t[y] - pred(b, t, y) for y in range(1953, 2038)}
    u = {
        y: sh[y] - ar[0] - ar[1] * sh[y - 1] - ar[2] * sh[y - 2]
        for y in range(1955, 2038)
    }
    return u, sh


u, sh = inputs(t)


def stats(v):
    return np.percentile(v, [5, 50, 95])


def rowtemp(y):
    return [y, *stats(t[y]), np.median(pred(b, t, y)), *stats(sh[y]), np.mean(u[y])]


pd.DataFrame(
    [rowtemp(y) for y in range(2005, 2038)],
    columns="year low med high ref slo shock shi input".split(),
).to_csv(out / "temperature.csv", index=False)


# For each growth year multiply changes in the level response by current and lagged innovations.
# After h=10 the level response is flat. Pre-base effects therefore cancel by construction.
def components(U=u, D=draws):
    d = np.diff(D, axis=1, prepend=0)
    years = np.arange(1991, 2026)
    historical = d @ np.array([[U[int(y) - j] for y in years] for j in range(11)])
    future = {
        y: sum(d[idx, j] * U[y - j] for j in range(11)) for y in range(2026, 2038)
    }
    return historical, future


H, F = components()


def audit():
    # Verify every historical year and all future contributions at selected paths by level subtraction.
    for i in [0, 43, 812, 11855, n - 1]:
        paths = {
            y: np.asarray(v).flat[0] if np.ndim(v) == 0 else v[i] for y, v in u.items()
        }

        def level(y):
            return sum(
                draws[idx[i], min(10, y - k)] * v for k, v in paths.items() if k <= y
            )

        for y in range(1991, 2038):
            x = H[idx[i], y - 1991] if y <= 2025 else F[y][i]
            assert abs(x - (level(y) - level(y - 1))) < 1e-10
    hist = I.effect_path(
        draws, {j: v for j, v in u.items() if j <= 2025}, range(1990, 2026)
    )
    assert np.max(abs(np.diff(hist, axis=1) - H)) < 1e-9
    proj = I.effect_path(
        draws[idx],
        {j: v for j, v in u.items() if j >= 2015},
        range(2026, 2038),
        anchor=2025,
    )
    assert (
        np.max(
            abs(np.diff(proj, axis=1, prepend=0) - np.stack(list(F.values()), axis=1))
        )
        < 1e-9
    )
    print("Verified historical and future effects path by path")


audit()
# Enumerate every contiguous window exactly for each joint weather/response draw.
growth = 100 * np.diff(np.log(wdi.values))


def windows(v, l):
    return np.lib.stride_tricks.sliding_window_view(v, l, axis=-1)


def forecasts(start, end, h=H, y=F):
    known = growth[-1] if start == 2024 else 0.0
    k = max(start, 2025)
    l = end - k
    past = windows(growth, l).sum(1)
    drag = windows(h, l).sum(2)[idx]
    total = sum(y[j] for j in range(k + 1, end + 1))
    return (
        (past + known) / (end - start),
        (past + known + total[:, None] - drag) / (end - start),
        total,
        drag,
    )


def summary(a, o, total, drag, cut=None, w=None, select=None):
    if w is None:
        w = np.ones(len(a))
    w = w / w.sum()
    if select is not None:
        o, total, drag = o[select], total[select], drag[select]
    p0 = w @ (a > cut)
    p1 = w @ (o > cut).mean(0)
    return dict(
        yes0=p0,
        yes1=p1,
        J=p0 - p1,
        mean0=w @ a,
        mean1=w @ o.mean(0),
        gross=-total.mean(),
        credit=-w @ drag.mean(0),
        gap=-total.mean() + w @ drag.mean(0),
    )


cuts = np.arange(10,23)/10
designs = []
for start in range(2024,2028):
    for end in range(2028,2038):
        test = forecasts(start,end)
        emp, proj, _, _ = test
        for cutoff in cuts:
            pn, pl = (emp>cutoff).mean(), (proj>cutoff).mean()
            designs.append(dict(base=start, final=end, threshold=cutoff,
                                mean_N=emp.mean(),mean_L=proj.mean(),yes_N=pn,yes_L=pl,J=pn-pl))
ranked = pd.DataFrame(designs).sort_values("J",ascending=False,kind="stable")
prospective = ranked[ranked.base>=2026].copy()
assert len(ranked)==520 and len(prospective)==260
print(ranked.head(12).to_string(index=False))
print(prospective.head(8).to_string(index=False))
ranked.to_csv(out/"all_designs.csv", index=False)
prospective.insert(0,"rank",np.arange(1,261))
prospective.to_csv(out/"prospective_designs.csv", index=False)
winner=prospective.iloc[0]
B,E,C=int(winner.base),int(winner.final),float(winner.threshold)
L=E-B
W=36-L
args=forecasts(B,E)
# Paired Monte Carlo uncertainty at the closest competing prospective design.
alt=prospective.iloc[1]
a,o,total,drag=args
other=forecasts(int(alt.base),int(alt.final))[1]
diff=(other>alt.threshold).mean(1)-(o>C).mean(1)
print('Lead in J, paired simulation SE',winner.J-alt.J,diff.std(ddof=1)/np.sqrt(n))
assert winner.J-alt.J>2*diff.std(ddof=1)/np.sqrt(n)
assert len(a)==W
assert np.max(abs(L*(a-o)+total[:,None]-drag))<1e-10
# Reported anomalies are rounded to hundredths. Equality does not activate.
reported=np.floor(100*t[2027]+.5)/100
grid=np.arange(24,33)/20
trigger=max(k for k in grid if (reported>k).mean()>=.90)
events=reported>trigger
edge=trigger+.005
assert np.array_equal(events,t[2027]>=edge)
def chosen(*args,**kwargs):
    return summary(*args,cut=C,**kwargs)
print('Main',chosen(*args),'trigger',trigger,events.mean())
print('Conditional',chosen(*args,select=events))
grows = pd.DataFrame(
    {
        "end": np.arange(1990+L, 2026),
        "observed": a,
        "historical_effect": drag.mean(0) / L,
        "adjusted": a - drag.mean(0) / L,
        "yes": (o > C).mean(0),
    }
)
grows.to_csv(out / "windows.csv", index=False)
res = []
# Use unrounded values in every threshold comparison, including the rows shown in Figure 12.
cuts = np.round(np.arange(1.0, 2.21, 0.1), 1)
bin_edges = np.round(np.arange(-2.4, 4.4001, 0.2), 2)
assert np.isclose(bin_edges, C).any()
checks = []
histograms = []


def compare_grid(label, args, w=None, select=None, charts=True):
    past, paths, _, _ = args
    if select is not None:
        paths = paths[select]
    if w is None:
        w = np.ones(len(past))
    w = w / w.sum()
    # Count each possible background history explicitly, without Monte Carlo resampling.
    pb = w @ (past[:, None] > cuts)
    po = w @ np.stack([(paths > t).mean(0) for t in cuts], axis=1)
    J = pb - po
    best = int(J.argmax())
    z = int(np.flatnonzero(cuts == C)[0])
    result = dict(
        scenario=label,
        yes0=pb[z],
        yes1=po[z],
        J=J[z],
        best=cuts[best],
        J_best=J[best],
        gain=J[best] - J[z],
    )
    if charts:
        checks.append(result)

        # The first and last bins include their corresponding tails.
        def bins(x, w=None):
            return np.histogram(x, np.r_[-np.inf, bin_edges[1:-1], np.inf], weights=w)[
                0
            ]

        h0 = bins(past, w)
        h1 = w @ np.stack([bins(v) / len(v) for v in paths.T])
        assert np.isclose(h0.sum(), 1) and np.isclose(h1.sum(), 1)
        for lo, hi, v0, v1 in zip(bin_edges, bin_edges[1:], h0, h1):
            histograms.append(dict(scenario=label, lo=lo, hi=hi, blue=v0, orange=v1))
    return result


def save(label, args=args, **kw):
    stats_row = chosen(*args, **kw)
    res.append(dict(scenario=label, **stats_row))
    scan = compare_grid(label, args, **kw)
    assert max(abs(scan[x] - stats_row[x]) for x in ("yes0", "yes1", "J")) < 1.0e-12


from extensions import extend

extend(
    F,
    a,
    args,
    compare_grid,
    components,
    cuts,
    drag,
    forecasts,
    grows,
    inputs,
    B,E,C,grid,
    n,
    o,
    out,
    sh,
    t,
    total,
    u,
    weather,
)
save("Main")
save("Trigger", select=events)
save("No trigger", select=~events)

for start_year in [2000, 2010]:
    save("From " + str(start_year), w=(grows.end >= start_year + L).values)
save("Recent", w=2.0 ** ((np.arange(1990+L, 2026) - 2025) / 20))
for crisis in [2009, 2020]:
    save("Omit " + str(crisis), w=~grows.end.between(crisis, crisis + L - 1).values)
save("No historical adjustment", (a, o + drag / L, total, 0 * drag))


def scenario(key, U=u, D=draws):
    h, y = components(U, D)
    save(key, forecasts(B,E,h=h, y=y))


# These two comparisons alter only how consecutive temperature shocks are combined.
# In both cases, redo the historical adjustment and the future projection.
scenario("Raw", sh)
ar_ix = np.arange(1963, 2020)
noaa_ar = regress(st.loc[ar_ix], st.loc[ar_ix - 1], st.loc[ar_ix - 2])
scenario("NOAA lag fit", inputs(t, ar=noaa_ar)[0])


# Limit only projection inputs, preserving the full historical correction.
def selected(keys):
    return forecasts(
        B,E,h=H, y=components({k: (v if k in keys else 0.0) for k, v in u.items()})[1]
    )


save("Remove 2023 and 2024 inputs", selected(set(u) - {2023, 2024}))
for key, kw in [("Cool forecast", dict(offset=-0.1)), ("Wider forecast", dict(sdmult=1.5))]:
    v = weather(**kw)
    scenario(key, inputs(v)[0])
date_checks = [(f'Start {B+1}', B+1, E)] + [
    (f'End {end}', B, end) for end in (E-1, E+1, E+2)
]
for key, start, end in date_checks:
    save(key,forecasts(start,end))
pd.DataFrame(checks).to_csv(out / "design_checks.csv", index=False)
dfout = pd.DataFrame(res)
dfout.to_csv(out / "sensitivity.csv", index=False)
print(dfout.round(4).to_string(index=False))
# Sources of average change, all using the exact same draws
parts = []
for year in range(B-9, E+1):

    def response(tau):
        return draws[idx, min(10, tau - year)] if tau >= year else np.zeros(n)

    parts.append(
        dict(
            year=year,
            input=np.mean(u[year]),
            shock=np.mean(sh[year]),
            start=np.mean(u[year] * response(B)),
            end=np.mean(u[year] * response(E)),
            effect=np.mean(u[year] * (response(E) - response(B))),
        )
    )
p = pd.DataFrame(parts)
assert abs(p.effect.sum() - total.mean()) < 1e-8
p.to_csv(out / "years.csv", index=False)
print(p.round(4).to_string(index=False))
paths = []
g = windows(growth, L)
d = windows(H, L)
for j in range(L+1):
    x = g[:, :j].sum(1)
    gross = sum((F[year] for year in range(B+1, B+1+j)), start=np.zeros(n))
    hist = d[:, :, :j].sum(2)[idx]
    h1 = x + gross[:, None] - hist
    levels = lambda v: 100 * np.exp(np.percentile(v, [5, 50, 95]) / 100)
    # Transform mean cumulative log growth to an index, preserving distribution quantiles.
    paths.append(
        [
            B + j,
            *levels(x),
            *levels(h1),
            -gross.mean(),
            -hist.mean(),
            x.mean() - h1.mean(),
            100 * np.exp(x.mean() / 100),
            100 * np.exp(h1.mean() / 100),
        ]
    )
pd.DataFrame(
    paths, columns="year a05 a50 a95 b05 b50 b95 gross credit gap a_mean b_mean".split()
).to_csv(out / "levels.csv", index=False)
json.dump(dict(base=B,end=E,threshold=C,windows=W,trigger=trigger,
    draw_count=n,forecast_coefficients=list(f),simulation_se=diff.std(ddof=1)/np.sqrt(n)),
    open(out/'design.json','w'),indent=2)
scan = pd.DataFrame(
    [
        dict(cut=c, **summary(*args, cut=c))
        for c in np.round(np.arange(1.0, 2.21, 0.1), 1)
    ]
)
scan.to_csv(out / "strikes.csv", index=False)
print(scan.round(4).to_string(index=False))
# Sampling variation of probabilities conditional on fixed data and a fixed bootstrap bank
per_draw = (o > C).mean(axis=1)
print("MCSE", per_draw.std() / np.sqrt(n), "frequency", events.mean())

print("exact historical mean adjustment", -drag.mean() / L)
print("INFO", T26, 0.0, T27, sd27, f)
json.dump(
    dict(
        mean2024=list(draws[idx, :8].mean(axis=0) * u[2024]),
        now=T26,
        now_sd=0.0,
        forecast=T27,
        forecast_sd=sd27,
        prob=float(norm.sf(edge, T27, sd27)),
        draw_freq=events.mean(),
        triggeredge=edge,
        ar=list(r),
        noaa_ar=list(noaa_ar),
        frozen=list(b),
        rolling=list(f),

        growth=list(growth),
        gap_percentiles=np.quantile(L * (a - o), [0.05, 0.95]).tolist(),
        paths=n,
        seed=seed,
        files={
            file.name: hashlib.sha256(file.read_bytes()).hexdigest()
            for file in src.iterdir()
            if file.is_file()
        },
    ),
    open(out / "assumptions.json", "w"),
    indent=2,
)
# Compact summaries for the original timeline figure. Exact distributions, no injected smoothing.
qs = [0.05, 0.10, 0.50, 0.90, 0.95]
annual = range(2026, E+1)
lc = 100 * np.log(wdi)
timeline = {
    "q": qs,
    "T_mean": [float(np.mean(t[k])) for k in annual],
    "S_mean": [float(np.mean(sh[k])) for k in annual],
    "T": [np.quantile(t[k], qs).tolist() for k in annual],
    "S": [np.quantile(sh[k], qs).tolist() for k in annual],
    "observed": wdi.loc[2005:].tolist(),
    "history": lc.diff().loc[2005:].tolist(),
    "avg": (lc.diff(L).loc[2005:] / L).tolist(),
    "published": s_pwt.loc[2005:2019].tolist(),
}
json.dump(timeline, open(out / "timeline.json", "w"), indent=2)

# The six Figure 12 refits use the same dates, draws and filter for projection.
# Change only the response estimated in the local projections.
np.save(out / "PWT_ts.npy", draws)
variants = {
    "NOAA_letter": replace(sp, shock="NOAA"),
    "PWT_ts_wdi": replace(sp, y="lnrgdppc_world_wdi"),
    "short_PWT": replace(sp, start=1990),
    "short_NOAA": replace(sp, start=1990, shock="NOAA"),
    "short_PPP": replace(sp, start=1990, y="PPP"),
    "short_both": replace(sp, start=1990, y="PPP", shock="NOAA"),
}
for name, spec in variants.items():
    print("Estimating", name, flush=True)
    point, bank = estimate(spec)
    np.save(out / (name + ".npy"), bank)
    scenario(name, D=bank)
panels = [
    ("Main", "Proposed contract (1990 start)"),
    (None, "Background growth"),
    ("From 2000", "Start GDP history in 2000"),
    ("From 2010", "Start GDP history in 2010"),
    ("Recent", "Weights halve every 20 years"),
    ("Omit 2009", "Exclude periods spanning 2009"),
    ("Omit 2020", "Exclude periods spanning 2020"),
    ("No historical adjustment", "Leave past effects in growth"),
    (None, "Temperature shocks"),
    ("Raw", "Use Fig. 2 shocks directly"),
    ("NOAA lag fit", "Fit lag adjustment to NOAA"),
    ("Remove 2023 and 2024 inputs", "Omit 2023 and 2024 inputs"),
    ("Cool forecast", "Cool the 2027 forecast by 0.10°C"),
    ("Wider forecast", "Widen forecast spread by 50%"),
    ("Trigger", f"2027 above {trigger:.2f}°C"),
    ("No trigger", f"2027 at or below {trigger:.2f}°C"),
    (None, "Growth period"),
    *[(key, f"Start from {start} GDP" if start != B else f"End in {end}")
      for key, start, end in date_checks],

    (None, "GDP response, 1960–2019"),
    ("NOAA_letter", "NOAA temperature"),
    ("PWT_ts_wdi", "World Bank GDP at market rates"),
    (None, "GDP response, 1990–2019"),
    ("short_PWT", "Original data, shorter period"),
    ("short_NOAA", "NOAA temperature"),
    ("short_PPP", "World Bank GDP at PPP"),
    ("short_both", "NOAA and World Bank PPP"),
]

json.dump(panels, open(out / "panels.json", "w"))
order = [k for k, _ in panels if k]
rows = pd.DataFrame(checks).set_index("scenario").loc[order]
rows.to_csv(out / "figure12.csv")
pd.DataFrame(histograms).to_csv(out / "design_distributions.csv", index=False)
np.savez(
    out / "paths.npz",
    idx=idx,
    history=T.loc[1950:2025].values,
    growth=growth,
    b=b,
    r=r,
    theta=theta,
    forecast=np.stack([t[y] for y in range(2026, E+1)]),
)
# Keep the historical and future contributions paired when scaling the response.
# Shift only the selected growth years following the shared 2026 base.
records = []
for scale in [0, 0.25, 0.5, 0.75, 1]:
    adjusted = a[None, :] + scale * (total[:, None] - drag) / L
    if scale == 1:
        np.testing.assert_allclose(adjusted, o)
    objective = np.array([(a > c).mean() - (adjusted > c).mean() for c in cuts])
    for delta in np.arange(-30, 31) / 10:
        null = a + delta
        alternative = adjusted + delta
        pn = (null > C).mean()
        pl = (alternative > C).mean()
        # Translation preserves the value of J at every translated cutoff.
        gap = objective
        j = int(gap.argmax())
        records.append(
            dict(
                scale=scale,
                shift=delta,
                mean_N=null.mean(),
                mean_L=alternative.mean(),
                yes_N=pn,
                yes_L=pl,
                J=pn - pl,
                best=np.round(cuts[j] + delta, 1) if scale else np.nan,
                best_J=gap[j],
            )
        )
scenarios = pd.DataFrame(records)
scenarios.to_csv(out / "scenarios.csv", index=False)
panel = scenarios.query("scale == 1 and shift in [-0.5,0,0.5]")
panel.to_csv(out / "figure9c.csv", index=False)
np.testing.assert_allclose(panel.best, C+panel["shift"])
np.testing.assert_allclose(panel.best_J,winner.J)
assert np.isclose(panel.iloc[1].J,winner.J)
print(panel.to_string(index=False))
