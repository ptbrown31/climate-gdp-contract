"""Run the ex ante test on the forecast and archived inputs."""

from pathlib import Path
import sys, json
from dataclasses import replace
import numpy as np
import pandas as pd

base = Path(__file__).resolve().parent

sys.path.insert(0, str(base))
from study import effects as I, response as Q, sources as S, lp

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
assumed = json.loads((src/'forecast.json').read_text())
T26 = assumed['noaa_2026']
T27 = assumed['noaa_scale_2027_mean']
sd27 = assumed['noaa_scale_2027_sd']


from temperature_path import START, fit, validation
validation(T, djf, out)
# Fit the trend and persistence jointly on 25 years including 2026.
f, errors = fit(np.r_[T.loc[START:2025].values,T26])


def regress(y, *xs):
    return np.linalg.lstsq(np.column_stack([np.ones(len(y)), *xs]), y, rcond=None)[0]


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


def estimate(spec, temperature="gtmp_bkly_aw"):
    """Responses of GDP and of temperature to a shock, with 4,000 bootstrap draws of the GDP response."""
    fit = lp.lp_irf(df, spec)
    point = fit.b.to_numpy()
    own = np.array([direct(spec, h) for h in range(11)])
    assert np.allclose(own, point, atol=1e-5)
    draws = lp.recentre(lp.wild_bootstrap_irf(df, spec, 4000, seed=123), point)
    return point, draws, Q.temperature_response(df, spec, temperature)


theta, shock_draws, warmth = estimate(sp)
published = pd.read_csv(BK / "1_empirics/output/gshock_tsS.csv")
assert max(abs(theta - published.blnrgdppc_world_pwt)) < 1e-6
assert max(abs(warmth - published.bgtmp_bkly_aw)) < 1e-6
# Appendix B.4. The response to a transitory shock and, as its running sum, the response to a lasting increase.
psi = Q.transitory(theta, warmth)[0]
year_draws = Q.transitory(shock_draws, warmth)
draws = Q.lasting(shock_draws, warmth)
print("Largest difference from their Figure B.5", max(abs(psi - pd.read_csv(BK / "1_empirics/output/bootci_gshock_trans_tsS.csv").b)))
band = lambda x: np.quantile(x, [0.025, 0.05, 0.95, 0.975], axis=0)
curves = {"h": range(11), "temperature": warmth}
for name, point, bank in (("shock", theta, shock_draws), ("transitory", psi, year_draws), ("lasting", np.cumsum(psi), draws)):
    curves[name] = point
    curves.update({f"{name}_{q}": v for q, v in zip(("lo95", "lo90", "hi90", "hi95"), band(bank))})
pd.DataFrame(curves).to_csv(out / "response.csv", index=False)
print(pd.DataFrame(curves)[["h", "temperature", "shock", "transitory", "transitory_lo95", "transitory_hi95", "lasting"]].round(2).to_string(index=False))
rng = np.random.default_rng(seed + 1)
idx = rng.integers(0, 4000, size=n)
# Draw two standard normal streams. The 2027 forecast uses the second.
_, z27 = rng.standard_normal((2,n))


def trend(year):
    """The fitted trend in Equation 1."""
    slope = f[1] / (1 - f[2])
    return (f[0] - f[2] * slope) / (1 - f[2]) + slope * (year - START)


def weather(fixed=None, offset=0, sdmult=1.0, forced=None):
    """Temperature paths. forced replaces the trend, persistence and residuals of Equation 1 after 2027."""
    t = {j: float(T[j]) for j in range(1950, 2026)}
    t[2026] = np.full(n,T26)
    t[2027] = (
        (T27 + offset + sdmult * sd27 * z27) if fixed is None else np.full(n, fixed)
    )
    # Hold annual innovations fixed across all changes to the starting value.
    g = np.random.default_rng(seed + 2)
    for y in range(2028,2038):
        if forced is None:
            t[y] = f[0] + f[1]*(y-START) + f[2]*t[y-1] + g.choice(errors,size=n)
        else:
            m, phi, e = forced
            t[y] = m(y) + phi*(t[y-1]-m(y-1)) + g.choice(e,size=n)
    return t


t = weather()
print("2027 forecast", T27, sd27, "post-2027 coefficients",f)


def changes(t):
    """Change in temperature from the preceding year."""
    return {y: t[y] - t[y - 1] for y in range(1951, 2038)}


u = changes(t)


def stats(v):
    return np.percentile(v, [5, 50, 95])


pd.DataFrame(
    [[y, *stats(t[y]), stats(u[y])[0], np.mean(u[y]), stats(u[y])[2]] for y in range(2005, 2038)],
    columns="year low med high change_low change change_high".split(),
).to_csv(out / "temperature.csv", index=False)


# Growth in a year is the sum over the current and ten preceding years of the change in temperature multiplied by the
# response to a transitory shock. D holds the running sums, so its differences are the response to a transitory shock.
def components(U=u, D=draws):
    d = np.diff(D, axis=1, prepend=0)
    years = np.arange(1991, 2026)
    lags = range(D.shape[1])
    historical = d @ np.array([[U[int(y) - j] for y in years] for j in lags])
    future = {y: sum(d[idx, j] * U[y - j] for j in lags) for y in range(2026, 2038)}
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


def forecasts(start, end, h=H, y=F, paired=False):
    # h has one row per response draw, or one row per simulation if paired.
    known = growth[-1] if start == 2024 else 0.0
    k = max(start, 2025)
    l = end - k
    past = windows(growth, l).sum(1)
    drag = windows(h, l).sum(2)
    if not paired:
        drag = drag[idx]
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
# Use unrounded values in every threshold comparison, including the rows shown in Figure 11.
cuts = np.round(np.arange(1.0, 2.21, 0.1), 1)
checks = []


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
    return result


def save(label, args=args, **kw):
    stats_row = chosen(*args, **kw)
    res.append(dict(scenario=label, **stats_row))
    scan = compare_grid(label, args, **kw)
    assert max(abs(scan[x] - stats_row[x]) for x in ("yes0", "yes1", "J")) < 1.0e-12


from extensions import extend

extend(F, a, args, compare_grid, components, cuts, drag, forecasts, grows, changes, B, E, C, grid, n, o, out, t, total, u, weather)
save("Main")
save("Trigger", select=events)
save("No trigger", select=~events)

for start_year in [2000, 2010]:
    save("From " + str(start_year), w=(grows.end >= start_year + L).values)
save("Recent", w=2.0 ** ((np.arange(1990+L, 2026) - 2025) / 20))
for crisis in [2009, 2020]:
    save("Omit " + str(crisis), w=~grows.end.between(crisis, crisis + L - 1).values)
save("No historical adjustment", (a, o + drag / L, total, 0 * drag))
# The same shift in annual growth under both hypotheses.
for label, delta in [("Growth 0.5 lower", -0.5), ("Growth 0.5 higher", 0.5)]:
    save(label, (a + delta, o + delta, total, drag))


def scenario(key, U=u, D=draws):
    h, y = components(U, D)
    save(key, forecasts(B,E,h=h, y=y))


# 2027 no warmer than 2026. Later temperatures follow Equation 1 from that value.
flat = weather(fixed=T26)
scenario("No 2027 rise", changes(flat))
for key, kw in [("Cool forecast", dict(offset=-0.1)), ("Wider forecast", dict(sdmult=1.5))]:
    v = weather(**kw)
    scenario(key, changes(v))
# Two other forced components after 2027. The first is the mean of the CMIP6 climate models (SSP2-4.5), aligned with NOAA
# over the ten years through 2026. The second follows the fitted trend to 2015 and warms by 0.35°C per decade afterwards.
models = pd.read_csv(src / "CMIP6-SSP245.csv", comment="#", index_col=0).iloc[:, 0]
seen = pd.concat([T.loc[START:2025], pd.Series({2026: T26})])
shift = (seen - models).loc[2017:2026].mean()
gone = (seen - models.reindex(seen.index) - shift).to_numpy()
carry = gone[1:] @ gone[:-1] / (gone[:-1] @ gone[:-1])
noise = gone[1:] - carry * gone[:-1]
forced = {
    "Climate models": (lambda y: models[y] + shift, carry, noise - noise.mean()),
    "Faster warming": (lambda y: trend(min(y, 2015)) + 0.035 * max(y - 2015, 0), f[2], errors),
}
assert np.allclose(weather(forced=(trend, f[2], errors))[2037], t[2037])
rates = [dict(scenario="Main", rate=10 * f[1] / (1 - f[2]), forced_2026=trend(2026), forced_2031=trend(2031), mean_2031=t[2031].mean())]
for key, value in forced.items():
    v = weather(forced=value)
    scenario(key, changes(v))
    rates.append(dict(scenario=key, rate=2 * (value[0](2031) - value[0](2026)), forced_2026=value[0](2026), forced_2031=value[0](2031), mean_2031=v[2031].mean()))
pd.DataFrame(rates).to_csv(out / "forced.csv", index=False)
print(pd.DataFrame(rates).round(3).to_string(index=False), "persistence with climate models", round(carry, 3))
date_checks = [(f'Start {B+1}', B+1, E)] + [
    (f'End {end}', B, end) for end in (E-1, E+1, E+2)
]
for key, start, end in date_checks:
    save(key,forecasts(start,end))
# IMF forecast of growth per person, as published and less its average error in earlier forecasts.
from imf import forecast as imf_forecast

imf = imf_forecast(src, wdi, out)
for label, mean in [("IMF forecast", imf["growth"]), ("IMF less error", imf["growth"] + imf["mean_error"])]:
    delta = mean - a.mean()
    save(label, (a + delta, o + delta, total, drag))
from growth_model import growth_model

growth_model(T, t, theta, shock_draws, idx, BK, out, save, forecasts, B, E)
print(pd.DataFrame(res).round(4).to_string(index=False))
# Sources of average change, all using the exact same draws
parts = []
for year in range(B-9, E+1):

    def response(tau):
        return draws[idx, min(10, tau - year)] if tau >= year else np.zeros(n)

    parts.append(
        dict(
            year=year,
            change=np.mean(u[year]),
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
print("INFO", T26, T27, sd27, f)
json.dump(
    dict(
        now=T26,
        forecast=T27,
        forecast_sd=sd27,
        draw_freq=events.mean(),
        triggeredge=edge,
        seed=seed,
    ),
    open(out / "assumptions.json", "w"),
    indent=2,
)
# Other estimates of the response (Figure 11). Each uses its own temperature response.
np.save(out / "main.npy", draws)
np.save(out / "shock_draws.npy", shock_draws)
responses = {"main": (theta, shock_draws, warmth)}
output = BK / "1_empirics/output"
for name, file, gdp, temperature in [
    ("panel", "gshock_plS", "blnrgdppc_pwt", "bgtmp_bkly_awbasetsS"),
    ("long_world", "gshock_tsL", "blnrgdppc_world_bud", "bgtmp_noaa_aw"),
    ("long_panel", "gshock_plL", "blnrgdppc_bud", "bgtmp_noaa_awbasetsL"),
]:
    # Published estimates. The 4,000 draws of the main estimate are shifted to center on them.
    q = pd.read_csv(output / f"{file}.csv")
    responses[name] = q[gdp].to_numpy(float), shock_draws - theta + q[gdp].to_numpy(float), q[temperature].to_numpy(float)
# Shocks in NOAA temperatures, estimated with their Equation 1 over the same years.
ix = np.arange(1953, 2023)
rule = regress(T.loc[ix].to_numpy(), T.loc[ix - 2], T.loc[ix - 3])
df["NOAA"] = T.reindex(df.index)
df["NOAA_shock"] = df.NOAA - rule[0] - rule[1] * T.reindex(df.index - 2).to_numpy() - rule[2] * T.reindex(df.index - 3).to_numpy()
variants = {
    "from_1980": (replace(sp, start=1980),),
    "to_2007": (replace(sp, end=2007),),
    "from_1990": (replace(sp, start=1990),),
    "noaa": (replace(sp, shock="NOAA_shock"), "NOAA"),
    "market_rates": (replace(sp, y="lnrgdppc_world_wdi"),),
}
for name, spec in variants.items():
    print("Estimating", name, flush=True)
    responses[name] = estimate(*spec)
resampled = lp.recentre(lp.shock_bootstrap_irf(df, sp, 4000, seed=123), theta)
responses["shock_bootstrap"] = theta, resampled, warmth
rows = []
for name, (point, bank, heat) in responses.items():
    level = Q.lasting(bank, heat)
    np.save(out / f"{name}.npy", level)
    single = Q.transitory(bank, heat)
    rows += [
        dict(estimate=name, h=h, temperature=heat[h] / heat[0], shock=point[h] / heat[0], shock_lo=lo / heat[0], shock_hi=hi / heat[0],
             transitory=mid, transitory_lo=l, transitory_hi=u_)
        for h, lo, hi, mid, l, u_ in zip(range(11), *band(bank)[[0, 3]], Q.transitory(point, heat)[0], *band(single)[[0, 3]])
    ]
    if name != "main":
        scenario(name, D=level)
pd.DataFrame(rows).to_csv(out / "estimates.csv", index=False)
# The response to a transitory shock ends after year eight, or stays at its year-ten value for 30 more years.
stop = draws.copy()
stop[:, 9:] = stop[:, [8]]
np.save(out / "eight_years.npy", stop)
scenario("eight_years", D=stop)
scenario("forty_years", D=np.column_stack([draws, draws[:, [10]] + (draws[:, [10]] - draws[:, [9]]) * np.arange(1, 31)]))
panels = [
    ("Main", "Proposed contract (GDP since 1990)"),
    (None, "Background growth"),
    ("From 2000", "Start GDP history in 2000"),
    ("From 2010", "Start GDP history in 2010"),
    ("Recent", "Weights halve every 20 years"),
    ("Omit 2009", "Exclude periods spanning 2009"),
    ("Omit 2020", "Exclude periods spanning 2020"),
    ("Growth 0.5 lower", "Growth 0.5 points lower under both"),
    ("Growth 0.5 higher", "Growth 0.5 points higher under both"),
    ("No historical adjustment", "Leave past effects in growth"),
    ("IMF forecast", "IMF forecast of October 2026"),
    ("IMF less error", "IMF forecast less its average error"),
    (None, "Temperature"),
    ("No 2027 rise", "2027 no warmer than 2026"),
    ("Cool forecast", "Cool the 2027 forecast by 0.10°C"),
    ("Wider forecast", "Widen forecast spread by 50%"),
    ("Climate models", "Climate-model warming after 2027"),
    ("Faster warming", "0.35°C of warming per decade since 2015"),
    ("Trigger", f"2027 above {trigger:.2f}°C"),
    ("No trigger", f"2027 at or below {trigger:.2f}°C"),
    (None, "Other estimates in Bilal and Känzig (2026)"),
    ("panel", "Country panel, 1960–2019"),
    ("long_world", "World GDP, 1860–2019"),
    ("long_panel", "Country panel, 1860–2019"),
    (None, "Years used to estimate the response"),
    ("from_1980", "1980–2019"),
    ("to_2007", "1960–2007"),
    ("from_1990", "1990–2019"),
    (None, "Data and calculation of the response"),
    ("noaa", "NOAA temperature"),
    ("market_rates", "World Bank GDP at market rates"),
    ("shock_bootstrap", "Bootstrap that resamples the shocks"),
    ("eight_years", "Transitory response ends after year 8"),
    ("forty_years", "Year-10 effect lasts 30 more years"),
    ("Growth model", "Damage function and growth model"),
    (None, "Growth period"),
    *[(key, f"Start from {start} GDP" if start != B else f"End in {end}")
      for key, start, end in date_checks],

]

json.dump(panels, open(out / "panels.json", "w"))
order = [k for k, _ in panels if k]
rows = pd.DataFrame(checks).set_index("scenario").loc[order]
rows.to_csv(out / "sensitivity.csv")
np.savez(
    out / "paths.npz",
    idx=idx,
    history=T.loc[1950:2025].values,
    growth=growth,
    theta=theta,
    psi=psi,
    forecast=np.stack([t[y] for y in range(2026, 2038)]),
)
# Keep the historical and future contributions paired when scaling the response.
# Shift only the selected growth years following the shared 2026 base.
records = []
for scale in [0, 0.1, 0.25, 0.5, 0.75, 1]:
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
np.testing.assert_allclose(rows.loc[["Growth 0.5 lower", "Main", "Growth 0.5 higher"], ["yes0", "yes1", "J", "best", "J_best"]], panel[["yes_N", "yes_L", "J", "best", "best_J"]])
np.testing.assert_allclose(panel.best, C+panel["shift"])
np.testing.assert_allclose(panel.best_J,winner.J)
assert np.isclose(panel.iloc[1].J,winner.J)
print(panel.to_string(index=False))
