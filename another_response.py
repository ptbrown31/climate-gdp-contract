"""Probability of growth above the threshold with another response of GDP to temperature. Run reproduce.py first.

    python another_response.py                 the main estimate and the other estimates in Bilal and Känzig (2026)
    python another_response.py response.csv    adds the response in a file

The file has one row for each year from 0 to 10 after a temperature shock and the columns h, temperature (°C) and shock
(effect on GDP per capita, percent). The response to a transitory shock is calculated from the two responses. A file with
the columns h and transitory gives the response to a 1°C transitory shock directly. The 4,000 bootstrap draws of the main
estimate are shifted to center on the new response, as for the other estimates in Bilal and Känzig (2026) in Figure 11.
"""

from pathlib import Path
import json, sys
import numpy as np
import pandas as pd

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root))
from study import response as Q

out, published = root / "results", root / "proof/upstream/1_empirics/output"
v, design = np.load(out / "paths.npz"), json.loads((out / "design.json").read_text())
B, E, threshold = design["base"], design["end"], design["threshold"]
H, idx = E - B, v["idx"]
theta, warmth = v["theta"], pd.read_csv(out / "response.csv").temperature.to_numpy()
shock_draws = np.load(out / "shock_draws.npy")
T = dict(enumerate(v["history"], 1950)) | dict(enumerate(v["forecast"], 2026))
change = {y: T[y] - T[y - 1] for y in range(1981, E + 1)}


def periods(x):
    """Sums over every period of H consecutive years."""
    return np.lib.stride_tricks.sliding_window_view(x, H, axis=-1).sum(-1)


def test(bank, temperature):
    """Outcome of the test for one bank of responses to a shock and the temperature that follows the shock."""
    d = np.diff(Q.lasting(bank, temperature), axis=1, prepend=0)  # response to a transitory shock
    past = periods(d @ np.array([[change[y - k] for y in range(1991, 2026)] for k in range(11)]))[idx]
    future = sum(d[idx, k] * change[y - k] for y in range(B + 1, E + 1) for k in range(11))
    N = periods(v["growth"]) / H
    L = N + (future[:, None] - past) / H
    yes_N, yes_L = (N > threshold).mean(), (L > threshold).mean()
    return dict(mean_N=N.mean(), mean_L=L.mean(), yes_N=yes_N, yes_L=yes_L, J=yes_N - yes_L)


rows = {"Main": test(shock_draws, warmth)}
for name, file, gdp, temperature in [
    ("panel", "gshock_plS", "blnrgdppc_pwt", "bgtmp_bkly_awbasetsS"),
    ("long_world", "gshock_tsL", "blnrgdppc_world_bud", "bgtmp_noaa_aw"),
    ("long_panel", "gshock_plL", "blnrgdppc_bud", "bgtmp_noaa_awbasetsL"),
]:
    q = pd.read_csv(published / f"{file}.csv")
    rows[name] = test(shock_draws - theta + q[gdp].to_numpy(float), q[temperature].to_numpy(float))
expected = pd.read_csv(out / "sensitivity.csv").set_index("scenario")
for name, row in rows.items():
    np.testing.assert_allclose([row["yes_N"], row["yes_L"]], expected.loc[name, ["yes0", "yes1"]].to_numpy(float), atol=1e-12)
if len(sys.argv) > 1:
    q = pd.read_csv(sys.argv[1]).set_index("h").sort_index()
    if q.index.tolist() != list(range(11)):
        raise ValueError("The file needs one row for each year from 0 to 10.")
    needed = ["transitory"] if "transitory" in q else ["temperature", "shock"]
    if not set(needed) <= set(q.columns) or not np.isfinite(q.reindex(columns=needed).apply(pd.to_numeric, errors="coerce").to_numpy(float)).all():
        raise ValueError("The file needs a number in every row of the column transitory, or of the columns temperature and shock.")
    if "transitory" in q:
        rows[sys.argv[1]] = test(Q.transitory(shock_draws, warmth) - v["psi"] + q.transitory.to_numpy(float), np.eye(11)[0])
    else:
        rows[sys.argv[1]] = test(shock_draws - theta + q.shock.to_numpy(float), q.temperature.to_numpy(float))
print(pd.DataFrame(rows).T.round(3).to_string())
