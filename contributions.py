"""Effect of each yearly change in temperature in Figures 1 and 8. Run after simulate.py."""

from pathlib import Path
import json
import numpy as np
import pandas as pd

out = Path(__file__).resolve().parent / "results"
v = np.load(out / "paths.npz")
design = json.loads((out / "design.json").read_text())
B, E, W = design["base"], design["end"], design["windows"]
LAST = 2035  # last year in Figure 1b and c
D = np.load(out / "main.npy")[v["idx"]]
T = dict(enumerate(v["history"], 1950))
T.update(dict(enumerate(v["forecast"], 2026)))
change = {y: T[y] - T[y - 1] for y in range(1951, LAST + 1)}
years = range(B - 9, LAST + 1)


def response(h):
    return D[:, min(h, 10)] if h >= 0 else 0


# Effect on the level of GDP in each year of the change in temperature in each year.
levels = pd.DataFrame(
    {y: {t: float(np.mean(change[y] * response(t - y))) for t in years} for y in years}
).T
levels.index.name = "change_year"
levels.to_csv(out / "response_lines.csv")
since = levels.loc[:, B:].sub(levels[B], axis=0)
since.to_csv(out / "growth_since_2026.csv")

# Figure 8a. Contributions to growth from 2026 to 2031.
rows = pd.DataFrame(
    dict(anomaly=[np.mean(T[y]) for y in years], change=[np.mean(change[y]) for y in years], contribution=since[E]), index=levels.index
).loc[:E]
np.testing.assert_allclose(rows.contribution, pd.read_csv(out / "years.csv").set_index("year").effect.loc[B - 9 :], atol=1e-10)
rows.to_csv(out / "year_contributions.csv")

# Figure 1c. The sum since 2026 and the same sum less the average effect in the historical five-year periods.
past = pd.read_csv(out / "windows.csv").historical_effect.mean()
total = since.sum()
gap = pd.DataFrame({"sum": total, "average_past_effect": [past * (y - B) for y in total.index]})
gap["gap"] = gap["sum"] - gap.average_past_effect
gap.index.name = "year"
gap.to_csv(out / "growth_gap.csv")
np.testing.assert_allclose(gap.gap[E], -pd.read_csv(out / "levels.csv").gap.iloc[-1], atol=1e-9)
assert gap.gap.idxmin() == E

# Figure 8b. The average effects on annual growth, divided into steady warming at a linear trend and the fluctuations around it.
f = design["forecast_coefficients"]
lasting = float(np.mean(response(10)))
split = pd.DataFrame(
    dict(
        first=[1981, 2017],
        last=[2025, E],
        trend=[np.polyfit(np.arange(1981, 2026), [T[y] for y in range(1981, 2026)], 1)[0], f[1] / (1 - f[2])],
        effect=[past, total[E] / (E - B)],
    ),
    index=pd.Index(["historical", "projected"], name="period"),
)
split["long_term_warming"] = split.trend * lasting
split["fluctuations"] = split.effect - split.long_term_warming
split.to_csv(out / "warming.csv")
np.testing.assert_allclose(split.effect.diff().iloc[-1], gap.gap[E] / (E - B), atol=1e-12)
# Standard deviation of mean growth over the test period from each source of uncertainty, with the other sources at their means.
growth, H = v["growth"], E - B
single = np.diff(D, axis=1, prepend=0)  # response to a transitory shock
center = np.broadcast_to(single.mean(0), single.shape)
blocks = range(1991, 2027 - H)
background = np.array([growth[y - 1991 : y - 1991 + H].mean() for y in blocks])


def mean_effect(first, d, u):
    """Average effect of temperature on annual growth over the H years that begin with first."""
    return sum(d[:, k] * u[y - k] for y in range(first, first + H) for k in range(11)) / H


mean_change = {y: np.mean(change[y]) for y in change}
past_draws = np.array([mean_effect(y, single, change) for y in blocks])
projected = background[:, None] - past_draws + mean_effect(B + 1, single, change)
np.testing.assert_allclose((projected > design["threshold"]).mean(), pd.read_csv(out / "prospective_designs.csv").yes_L[0], atol=1e-12)
response_only = mean_effect(B + 1, single, mean_change) - past_draws
spread = pd.DataFrame(
    [
        ("N", "background growth", background.std()),
        ("L", "background growth without the effect of temperature", (background - past_draws.mean(1)).std()),
        ("L", "GDP response", np.sqrt(response_only.var(axis=1).mean())),
        ("L", "future temperature", mean_effect(B + 1, center, change).std()),
        ("L", "all sources", projected.std()),
    ],
    columns=["hypothesis", "source", "standard_deviation"],
)
spread.to_csv(out / "uncertainty.csv", index=False)
print(spread.round(3).to_string(index=False))
print(split.round(4).to_string())
print(rows.round(3).to_string())
print(gap.round(2).to_string())
