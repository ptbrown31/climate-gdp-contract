"""Background growth drawn from history: the no-effect path (H0) as a weighted draw of whole historical stretches of
world GDP per capita growth (decided 14 Dec 2026, in place of the IMF projection).

Patrick's note in the Letter (14 Dec 2026) proposed dropping the IMF projection for a large Monte Carlo pull of
historical growth, weighted so that recent years are more likely to be pulled, which avoids arbitrary start years.
He chose the World Bank's own record (WDI NY.GDP.PCAP.PP.KD, growth 1991-2025), the settlement series.

Each path draws one stretch of the contract's own length (five years of growth for 2026-2031), so multi-year
slowdowns keep their persistence, with weights that halve every ``half_life`` years back from the last observed
year. The stretches are drawn as observed (Patrick, 14 Dec 2026). With ``smooth`` > 0 the draw is the smoothed
bootstrap the IMF misses had, an alternative: the stretch is shrunk toward the weighted mean and Gaussian noise with
the stretches' weighted covariance is added, so the mixture keeps their weighted mean and covariance but is continuous.
``draw="years"`` instead pulls each year independently.

The paper's world nets each drawn stretch of the growth effect that the paper's estimates give the temperature shocks
behind it (done in :mod:`analysis`, which knows the shocks and the response draws).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from . import baseline as B
from . import sources as S

RECORDS = ("wdi", "joined")
DRAWS = ("window", "years")
JOINED_SPANS = {"bu": (1860, 1960), "pwt": (1961, 1990), "wdi": (1991, None)}


@dataclass(frozen=True)
class GrowthRecord:
    name: str
    growth: pd.Series          # annual per-capita growth, 100 x log, indexed by consecutive years
    source: str

    @property
    def first(self) -> int:
        return int(self.growth.index.min())

    @property
    def last(self) -> int:
        return int(self.growth.index.max())


def wdi_record(wdi_levels: pd.Series) -> GrowthRecord:
    g = B.log_growth(wdi_levels)
    return GrowthRecord("wdi", g, f"World Bank WDI NY.GDP.PCAP.PP.KD, world, growth {g.index.min()}-{g.index.max()}")


def joined_record(wdi_levels: pd.Series, bk_dir: Path) -> GrowthRecord:
    """The paper's Barro-Ursua growth to 1960, its Penn World Table growth for 1961-1990 and the World Bank's after.

    The paper's own growth series (its int/vardataL.csv and vardataS.csv) handle the breaks in country coverage
    that the level indexes in its .dta files carry (for example 1858 in Barro-Ursua)."""
    bu = S.read_bk_vardata(bk_dir / "1_empirics/int/vardataL.csv")["dlnrgdppc_world_bud"].dropna()
    pwt = S.read_bk_vardata(bk_dir / "1_empirics/int/vardataS.csv")["dlnrgdppc_world_pwt"].dropna()
    wdi = B.log_growth(wdi_levels)
    parts = [bu.loc[JOINED_SPANS["bu"][0]:JOINED_SPANS["bu"][1]], pwt.loc[JOINED_SPANS["pwt"][0]:JOINED_SPANS["pwt"][1]],
             wdi.loc[JOINED_SPANS["wdi"][0]:]]
    g = pd.concat(parts).astype(float)
    g.index = g.index.astype(int)
    if (np.diff(g.index) != 1).any():
        raise ValueError("joined growth record has gaps")
    return GrowthRecord("joined", g.rename("growth"),
                        "Barro-Ursua (the paper's growth) 1860-1960, Penn World Table (the paper's growth) 1961-1990, "
                        f"World Bank WDI 1991-{g.index.max()}")


def recency_weights(years, last: int, half_life: float) -> np.ndarray:
    """Weights that halve every ``half_life`` years back from ``last``, normalized to sum to one."""
    w = 0.5 ** ((last - np.asarray(years, float)) / half_life)
    return w / w.sum()


@dataclass(frozen=True)
class Stretches:
    """Every run of ``length`` consecutive years in the record, with the weight of its last year."""
    years: np.ndarray          # (m, L) calendar years
    growth: np.ndarray         # (m, L)
    weight: np.ndarray         # (m,) sums to one

    @property
    def end(self) -> np.ndarray:
        return self.years[:, -1]

    @property
    def average(self) -> np.ndarray:
        return self.growth.mean(axis=1)

    def table(self) -> pd.DataFrame:
        """One row per stretch, labelled by its level years: growth in 2008-2012 is the window 2007-2012."""
        return pd.DataFrame({"window": [f"{a - 1}-{b}" for a, b in zip(self.years[:, 0], self.end)],
                             "start": self.years[:, 0], "end": self.end, "average_growth_pp": self.average,
                             "weight": self.weight})


def stretches(rec: GrowthRecord, length: int, half_life: float) -> Stretches:
    if length < 1 or length > len(rec.growth):
        raise ValueError(f"stretch length {length} does not fit the {rec.name} record")
    g = rec.growth.values
    yrs = rec.growth.index.values
    m = len(g) - length + 1
    ix = np.arange(m)[:, None] + np.arange(length)[None, :]
    years = yrs[ix]
    return Stretches(years, g[ix], recency_weights(years[:, -1], rec.last, half_life))


@dataclass(frozen=True)
class WindowNull:
    """H0 drawn from history; ``mu`` is the weighted mean growth over the stretch's years (pp a year)."""
    mu: float
    record: GrowthRecord
    half_life: float
    draw: str
    smooth: float
    length: int
    first_year: int            # first calendar year the stretch covers (the statistic's base year + 1)
    picks: np.ndarray          # (n, L) historical years behind each path's stretch
    anchor_year: int
    anchor_log_level: float    # 100 x log WDI level at the anchor

    @property
    def years(self) -> np.ndarray:
        return np.arange(self.first_year, self.first_year + self.length)

    def columns(self, years) -> np.ndarray:
        years = np.asarray(list(years))
        cols = np.flatnonzero((years >= self.first_year) & (years < self.first_year + self.length))
        if len(cols) != self.length:
            raise ValueError("the stretch's years are not all among the simulated years")
        return cols

    def forecast(self, years) -> np.ndarray:
        years = np.asarray(list(years))
        return self.anchor_log_level + self.mu * (years - self.anchor_year)

    def stretch_table(self) -> pd.DataFrame:
        if self.draw != "window":
            yrs = self.record.growth.index.values
            return pd.DataFrame({"year": yrs, "growth_pp": self.record.growth.values,
                                 "weight": recency_weights(yrs, self.record.last, self.half_life)})
        return stretches(self.record, self.length, self.half_life).table()


def simulate_deviation(rec: GrowthRecord, length: int, first_year: int, years, n: int, rng: np.random.Generator,
                       half_life: float = 20.0, draw: str = "window", smooth: float = 0.0,
                       anchor_year: int = 2025, anchor_log_level: float = 0.0) -> tuple[np.ndarray, WindowNull]:
    """D[n, t]: cumulative growth minus ``mu`` from the anchor, nonzero only over the stretch's years.

    Years before the stretch (the base year) and after it grow at ``mu``: the statistic does not see them.
    """
    shrink = 1.0 / np.sqrt(1.0 + smooth ** 2)
    if draw == "window":
        st = stretches(rec, length, half_life)
        P, w = st.growth, st.weight
        mean = w @ P
        C = (P - mean).T @ ((P - mean) * w[:, None])          # weighted covariance across the stretch's years
        pick = rng.choice(len(w), size=n, p=w)
        e = mean + shrink * (P[pick] - mean)
        if smooth > 0:
            e = e + shrink * smooth * rng.multivariate_normal(np.zeros(length), C + 1e-9 * np.eye(length), size=n,
                                                              method="eigh")
        picks = st.years[pick]
        mu = float(mean.mean())
    elif draw == "years":
        g, yrs = rec.growth.values, rec.growth.index.values
        w = recency_weights(yrs, rec.last, half_life)
        mean = float(w @ g)
        sd = float(np.sqrt(w @ (g - mean) ** 2))
        pick = rng.choice(len(g), size=(n, length), p=w)
        e = mean + shrink * (g[pick] - mean)
        if smooth > 0:
            e = e + shrink * smooth * sd * rng.standard_normal((n, length))
        picks = yrs[pick]
        mu = mean
    else:
        raise ValueError(draw)
    null = WindowNull(mu, rec, float(half_life), draw, float(smooth), int(length), int(first_year), picks,
                      int(anchor_year), float(anchor_log_level))
    inc = np.zeros((n, len(np.asarray(list(years)))))
    inc[:, null.columns(years)] = e - mu
    return np.cumsum(inc, axis=1), null
