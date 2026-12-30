"""Check the responses against the files of Bilal and Känzig (2026) and the calculation of growth against their definition of a shock."""

from pathlib import Path
from dataclasses import replace
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from study import lp, response as Q, sources as S

base = Path(__file__).resolve().parent
archive = base / "proof/upstream/1_empirics"
out = base / "results"
z = S.read_bk_ts(archive / "data/micc_pwt_ts.dta").astype(float)
z["dummyrecession"] = z.recessiondates
spec = lp.LPSpec(y="lnrgdppc_world_pwt", shock="gtmp_bkly_aw_dtfe2s", start=1960, end=2019)
rows = []


def add(check, quantity, value):
    rows.append((check, quantity, float(value)))


def reg(y, *xs):
    X = np.column_stack((np.ones(len(y)), *xs))
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    return b, y - X @ b


# Their shock is the difference between temperature and a prediction from temperatures two and three years earlier.
years = np.arange(1963, 2020)
T, raw = z.gtmpanom_bkly_aw, z.gtmp_bkly_aw_dtfe2
_, error = reg(T.loc[years].to_numpy() - raw.loc[years].to_numpy(), T.loc[years - 2], T.loc[years - 3])
assert abs(error).max() < 1e-12
add("Definition of a shock", "largest error of a prediction from lags two and three, °C", abs(error).max())

# Responses to a shock and to a transitory shock.
published = pd.read_csv(archive / "output/gshock_tsS.csv")
theta, warmth = published.blnrgdppc_world_pwt.to_numpy(), published.bgtmp_bkly_aw.to_numpy()
add("Response of GDP to a shock", "largest difference from their file, percent", abs(lp.lp_irf(z, spec).b.to_numpy() - theta).max())
add("Response of temperature to a shock", "largest difference from their file, °C", abs(Q.temperature_response(z, spec, "gtmp_bkly_aw") - warmth).max())
psi = Q.transitory(theta, warmth)[0]
add("Response to a transitory shock", "largest difference from their Figure B.5, percent", abs(psi - pd.read_csv(archive / "output/bootci_gshock_trans_tsS.csv").b).max())
assert max(r[2] for r in rows[1:]) < 1e-5

# Bootstrap ranges. Their files hold the 95% and 90% ranges in the columns lo1b, up1b, lo2b and up2b.
ours = pd.read_csv(out / "response.csv")
theirs = pd.read_csv(archive / "output/bootci_gshock_trans_tsS.csv")
pairs = {"transitory_lo95": "lo1b", "transitory_hi95": "up1b", "transitory_lo90": "lo2b", "transitory_hi90": "up2b"}
add("Response to a transitory shock", "largest difference from the ranges in their Figure B.5, percent", max(abs(ours[a] - theirs[b]).max() for a, b in pairs.items()))
ours = pd.read_csv(out / "estimates.csv").query("estimate == 'shock_bootstrap'").reset_index()
theirs = pd.read_csv(archive / "output/bootci_gshock_tsS_su.csv")
add("Response of GDP to a shock", "largest difference from their 95% range with resampled shocks, percent", max(abs(ours.shock_lo - theirs.lo1b).max(), abs(ours.shock_hi - theirs.up1b).max()))

# The warmth that follows a shock, written as yearly changes, gives back their response to the shock.
steps, lasting = np.diff(warmth, prepend=0), np.cumsum(psi)
rebuilt = np.array([sum(steps[j] * lasting[h - j] for j in range(h + 1)) for h in range(11)])
np.testing.assert_allclose(rebuilt, theta, atol=1e-10)
add("Their shock written as yearly changes", "largest difference from their response, percent", abs(rebuilt - theta).max())

# NOAA temperatures rebuilt from the shocks that they define give the same effect on growth as the yearly changes.
noaa = S.read_noaa_cag(base / "inputs/NOAA-annual.csv")
t = {y: float(noaa[y]) for y in range(1902, 2026)}
t.update(zip(range(2026, 2038), np.load(out / "paths.npz")["forecast"].mean(1)))
ix = np.arange(1953, 2023)
b, _ = reg(noaa.loc[ix].to_numpy(), noaa.loc[ix - 2], noaa.loc[ix - 3])
shock = {y: t[y] - b[0] - b[1] * t[y - 2] - b[2] * t[y - 3] for y in range(1905, 2038)}
quiet = {y: t[y] for y in range(1902, 1905)}
for y in range(1905, 2038):
    quiet[y] = b[0] + b[1] * quiet[y - 2] + b[2] * quiet[y - 3]
carry = [1.0, 0.0, b[1]]  # temperature in each year after a shock of 1°C
for k in range(3, 140):
    carry.append(b[1] * carry[k - 2] + b[2] * carry[k - 3])
by_shock = {y: quiet[y] + sum(carry[y - q] * shock[q] for q in range(1905, y + 1)) for y in range(1980, 2038)}
growth = lambda x, y: sum(psi[k] * (x[y - k] - x[y - k - 1]) for k in range(11))
gap = max(abs(growth(t, y) - growth(by_shock, y)) for y in range(1991, 2038))
assert gap < 1e-9
add("Temperatures rebuilt from the shocks that they define", "largest difference in the effect on growth, points", gap)
add("Temperatures rebuilt from the shocks that they define", "shock in 2024, °C", shock[2024])
add("Temperatures rebuilt from the shocks that they define", "change from 2023 to 2024, °C", t[2024] - t[2023])

# In an artificial economy in which psi is the response to a transitory shock, their regression recovers their response.
full = z.gtmp_bkly_aw.dropna().copy()
offset = np.mean([full[y] - noaa[y] for y in range(1958, 1978)])
for y in range(1935, 1958):
    full[y] = noaa[y] + offset
z["artificial"] = [sum(psi[k] * full[y - k] for k in range(11)) if y in full.index else np.nan for y in z.index]
z["artificial"] += 1.9 * (np.asarray(z.index) - 1960.0)
found = lp.lp_irf(z, replace(spec, y="artificial")).b.to_numpy()
se = lp.lp_irf(z, spec).se.to_numpy()
add("Artificial economy", "largest effect, percent", found.min())
add("Artificial economy", "correlation with their response", np.corrcoef(found, theta)[0, 1])
add("Artificial economy", "largest difference from their response, standard errors", (abs(found - theta) / se).max())
two = psi + np.r_[0, psi[:-1]]
add("Two consecutive transitory shocks", "largest effect, percent", two.min())
table = pd.DataFrame(rows, columns=["check", "quantity", "value"])
table.to_csv(out / "response_checks.csv", index=False)
print(table.to_string())
