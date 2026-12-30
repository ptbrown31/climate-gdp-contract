"""Calculate the checks quoted in the text."""

from pathlib import Path
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import simulate as S
from temperature_path import START

rows = []


def add(check, quantity, value):
    rows.append((check, quantity, float(value)))


def outcome(weather):
    h, y = S.components(U=S.changes(weather))
    r = S.chosen(*S.forecasts(S.B, S.E, h=h, y=y))
    return r["yes1"], r["mean1"], r["J"]


def record(check, case, weather):
    for name, value in zip(("probability of Yes", "mean growth", "J"), outcome(weather)):
        add(check, f"{case}, {name}", value)


# Standard deviation of the 2027 forecast.
for scale in (0.9, 1.0, 1.1):
    record("2027 standard deviation", f"multiplied by {scale}", S.weather(sdmult=scale))

# Mean error of the four-year forecasts from past El Niños, main fitting period.
errors = pd.read_csv(S.out / "verification.csv").groupby("lead").error.mean()
for lead in range(1, 5):
    add("Mean forecast error", f"year {lead}, forecast minus observed", errors[lead])
weather = {k: np.array(v, copy=True) if np.ndim(v) else v for k, v in S.t.items()}
for lead in range(1, 5):
    weather[2027 + lead] = weather[2027 + lead] - errors[lead]
record("Mean forecast error", "removed from 2028-2031", weather)

# Variability and persistence of simulated series of the same length as the fitting period.
phi = S.f[2]
seen = np.r_[S.T.loc[START:2025].values, S.T26]
rng = np.random.default_rng(1)
noise = rng.choice(S.errors, size=(20000, len(seen) + 200))
series = np.zeros_like(noise)
for k in range(1, series.shape[1]):
    series[:, k] = phi * series[:, k - 1] + noise[:, k]
series = series[:, -len(seen):]


def detrend(z):
    k = np.arange(z.shape[-1])
    X = np.column_stack([np.ones(len(k)), k])
    return z - (z @ X @ np.linalg.inv(X.T @ X)) @ X.T


def autocorrelation(lag):
    return lambda z: (z[..., lag:] * z[..., :-lag]).sum(-1) / (z**2).sum(-1)


a, b = detrend(seen), detrend(series)
measures = [("standard deviation", lambda z: z.std(axis=-1, ddof=2))]
measures += [(f"autocorrelation at lag {k}", autocorrelation(k)) for k in range(1, 5)]
for name, f in measures:
    add("Variability around the trend", f"observed {START}-2026, " + name, f(a))
    for q in (5, 50, 95):
        add("Variability around the trend", f"simulated percentile {q}, {name}", np.percentile(f(b), q))

# Projected effect from the temperatures observed through 2026.
later = pd.read_csv(S.out / "later.csv").set_index("year").loc[S.E]
add("Projected effect, 2026-2031", "points from changes through 2026", later.through_2026)
add("Projected effect, 2026-2031", "points from all changes", later.all_changes)
add("Projected effect, 2026-2031", "share from changes through 2026", later.through_2026 / later.all_changes)

# Errors of the test and evidence from each outcome.
N, L, total, drag = S.args
yes_N, yes_L = (N > S.C).mean(), (L > S.C).mean()
add("Test at 1.6%", "No under N, false positive", 1 - yes_N)
add("Test at 1.6%", "No under L, power", 1 - yes_L)
add("Test at 1.6%", "likelihood ratio of Yes, N to L", yes_N / yes_L)
add("Test at 1.6%", "likelihood ratio of No, L to N", (1 - yes_L) / (1 - yes_N))

# Resample the 35 years of growth, with their temperature effects, in blocks of five consecutive years.
rng = np.random.default_rng(5)
pick = rng.integers(0, S.n, 2500)
effect, future = S.H[S.idx[pick]], total[pick] / S.L
result = []
for _ in range(1500):
    years = np.concatenate([np.arange(q, q + 5) for q in rng.integers(0, 31, 7)])
    past = S.windows(S.growth[years], 5).mean(1)
    projected = past + future[:, None] - S.windows(effect[:, years], 5).mean(2)
    p, q = (past > S.C).mean(), (projected > S.C).mean()
    result.append((p, q, p - q, past.mean(), projected.mean()))
result = pd.DataFrame(result, columns=["yes_N", "yes_L", "J", "mean_N", "mean_L"])
for name in result:
    for q in (5, 95):
        add("Resampled history", f"percentile {q}, {name}", np.percentile(result[name], q))

# Differences between the two growth series, and mean annual growth with and without the effect of temperature.
implied = S.H.mean(0)
penn = S.df.lnrgdppc_world_pwt.diff().loc[1991:2019].to_numpy(float)
bank = S.growth[:29]
k = int(np.argmax(abs(penn - bank)))
add("World Bank and Penn World Table growth, 1991-2019", "correlation", np.corrcoef(penn, bank)[0, 1])
add("World Bank and Penn World Table growth, 1991-2019", f"largest difference, in {1991 + k}, points", abs(penn - bank)[k])
add("Annual growth, 1991-2025", "observed", S.growth.mean())
add("Annual growth, 1991-2025", "effect of temperature", implied.mean())
add("Annual growth, 1991-2025", "without the effect", (S.growth - implied).mean())

table = pd.DataFrame(rows, columns=["check", "quantity", "value"])
table.to_csv(S.out / "text_checks.csv", index=False)
print(table.to_string())
