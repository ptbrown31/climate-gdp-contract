"""Time-series local projections replicating the Stata and MATLAB code of Bilal and Känzig (2026).

PWT specification (s01S_lp_ts_globalshock.do, 1960-2019):

    y_{t+h} - y_{t-1} = a_h + theta_h s_t + sum_{j=1..2} g_j s_{t-j}
                        + sum_{j=1..2} d_j dy_{t-j} + sum_{j=0..2} r_j rec_{t-j}
                        + c * trend + e_{t+h}

with y = 100*log world real GDP per capita, Newey-West(4) standard errors. The wild-bootstrap ARX procedure follows
s02a_lp_ts_globalshock_bootstrap.m and yields joint draws of (theta_0..theta_10).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class LPSpec:
    y: str  # level variable (100*log)
    shock: str
    rec: str = "dummyrecession"
    start: int = 1960
    end: int = 2019
    p: int = 2  # lags of dy
    ps: int = 2  # lags of shock (besides contemporaneous)
    pr: int = 2  # lags of recession dummy (besides contemporaneous)
    horizon: int = 10
    nw_lags: int = 4


def _restricted(df: pd.DataFrame, spec: LPSpec) -> pd.DataFrame:
    full = df.sort_index()
    d = full.loc[spec.start : spec.end].copy()
    years = d.index.values
    if (np.diff(years) != 1).any():
        raise ValueError("LP sample must be consecutive years")
    d["dy"] = d[spec.y].diff()
    d["trend"] = np.arange(1, len(d) + 1, dtype=float)
    return d


def regressors(
    d: pd.DataFrame, spec: LPSpec, shock: pd.Series | None = None
) -> pd.DataFrame:
    s = d[spec.shock] if shock is None else shock
    X = pd.DataFrame(index=d.index)
    X["shock"] = s
    for j in range(1, spec.ps + 1):
        X[f"shock_L{j}"] = s.shift(j)
    for j in range(1, spec.p + 1):
        X[f"dy_L{j}"] = d["dy"].shift(j)
    for j in range(0, spec.pr + 1):
        X[f"rec_L{j}"] = d[spec.rec].shift(j)
    X["trend"] = d["trend"]
    X["const"] = 1.0
    return X


def newey_west(X: np.ndarray, e: np.ndarray, lags: int) -> np.ndarray:
    """Stata `newey` covariance: Bartlett kernel with n/(n-k) small-sample factor."""
    n, k = X.shape
    Xe = X * e[:, None]
    S = Xe.T @ Xe
    for lag in range(1, lags + 1):
        w = 1.0 - lag / (lags + 1.0)
        G = Xe[lag:].T @ Xe[:-lag]
        S += w * (G + G.T)
    S *= n / (n - k)
    XtXi = np.linalg.inv(X.T @ X)
    return XtXi @ S @ XtXi


def _ols(y: np.ndarray, X: np.ndarray):
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    return b, y - X @ b


def lp_irf(df: pd.DataFrame, spec: LPSpec) -> pd.DataFrame:
    """IRF of ``spec.y`` (cumulative change y_{t+h}-y_{t-1}).

    Returns a frame indexed by h with columns b, se (Newey-West), n, first, last.
    """
    d = _restricted(df, spec)
    lvl = d[spec.y]
    X = regressors(d, spec)
    rows = []
    for h in range(spec.horizon + 1):
        dep = lvl.shift(-h) - lvl.shift(1)
        Z = pd.concat([dep.rename("dep"), X], axis=1).dropna()
        Xm = Z.drop(columns="dep")
        Xm = Xm.loc[:, ~Xm.T.duplicated()]  # Stata drops collinear duplicates
        yv, Xv = Z["dep"].values, Xm.values
        b, e = _ols(yv, Xv)
        V = newey_west(Xv, e, spec.nw_lags)
        j = list(Xm.columns).index("shock")
        rows.append(
            {
                "h": h,
                "b": b[j],
                "se": float(np.sqrt(V[j, j])),
                "n": len(yv),
                "first": int(Z.index.min()),
                "last": int(Z.index.max()),
            }
        )
    return pd.DataFrame(rows).set_index("h")


def wild_bootstrap_irf(
    df: pd.DataFrame, spec: LPSpec, nboot: int = 4000, seed: int = 123
) -> np.ndarray:
    """Joint bootstrap draws of the GDP IRF (nboot x horizon+1), following s02a.

    1. Fit the h=0 ARX regression of dy on (shock, shock lags, dy lags, recession
       dummies, trend, const).
    2. Multiply its residuals by Rademacher draws, regenerate dy recursively from the
       ARX coefficients (shock and dummies held fixed), rebuild levels from y_start.
    3. Re-estimate the LP at every horizon on the bootstrap sample.
    """
    rng = np.random.default_rng(seed)
    d = _restricted(df, spec)
    X = regressors(d, spec)
    years = d.index.values
    T = len(years)

    dy = d["dy"].values.astype(float)
    y = d[spec.y].values.astype(float)
    Xv = X.values.astype(float)
    cols = list(X.columns)
    shock_j = cols.index("shock")
    ar_cols = [cols.index(f"dy_L{j}") for j in range(1, spec.p + 1)]
    other = [i for i in range(len(cols)) if i not in ar_cols]

    # h=0 ARX regression for growth
    ok0 = ~np.isnan(dy) & ~np.isnan(Xv).any(axis=1)
    est = np.flatnonzero(ok0)
    b, e = _ols(dy[est], Xv[est])
    fixed = Xv[est][:, other] @ b[other]  # shock, dummies, trend, const part
    b_ar = b[ar_cols]

    # LP masks per horizon do not change across draws (NaN pattern of bdy == dy)
    masks = []
    for h in range(spec.horizon + 1):
        idx = np.arange(T)
        ok = (idx - 1 >= 0) & (idx + h < T) & ~np.isnan(Xv).any(axis=1)
        masks.append(np.flatnonzero(ok))

    # Generate the same seeded innovations for every horizon of each draw.
    noise = e * rng.choice([-1.0, 1.0], size=(nboot, len(e)))
    growth = np.tile(dy, (nboot, 1))
    for k, i in enumerate(est):
        growth[:, i] = (
            fixed[k]
            + sum(b_ar[j] * growth[:, i - j - 1] for j in range(spec.p))
            + noise[:, k]
        )
    levels = np.column_stack(
        (np.full(nboot, y[0]), y[0] + np.cumsum(growth[:, 1:], axis=1))
    )
    draws = np.empty((nboot, spec.horizon + 1))
    for h, m in enumerate(masks):
        # Partial out the fixed regressors once per horizon (Frisch-Waugh-Lovell).
        # Only the two lagged growth columns differ between bootstrap samples.
        Xfixed = Xv[m][:, other]
        pinv = np.linalg.pinv(Xfixed)
        outcome = levels[:, m + h] - levels[:, m - 1]
        lag = np.stack([growth[:, m - j] for j in range(1, spec.p + 1)], axis=-1)
        resid = lag - (Xfixed @ pinv) @ lag
        cross = np.einsum("bti,btj->bij", resid, resid)
        rhs = np.einsum("bti,bt->bi", resid, outcome)
        beta = np.linalg.solve(cross, rhs[:, :, None])
        adjusted = outcome - (lag @ beta)[:, :, 0]
        draws[:, h] = adjusted @ pinv[other.index(shock_j)]
        # Verify the vectorized version against full regressions.
        for i in [0, nboot // 2, nboot - 1]:
            Xcheck = Xv[m].copy()
            Xcheck[:, ar_cols] = lag[i]
            check, _ = _ols(outcome[i], Xcheck)
            np.testing.assert_allclose(
                draws[i, h], check[shock_j], rtol=1e-8, atol=1e-9
            )
    return draws


def recentre(draws: np.ndarray, point: np.ndarray) -> np.ndarray:
    """Shift bootstrap draws so their median equals the point estimate (the rule in their code)."""
    return draws - np.median(draws, axis=0) + np.asarray(point)[None, :]


def shock_bootstrap_irf(
    df: pd.DataFrame, spec: LPSpec, nboot: int = 4000, seed: int = 123
) -> np.ndarray:
    """Bootstrap draws of the GDP IRF that also resample the shock, following s02b.

    As in wild_bootstrap_irf, growth is regenerated from the h=0 ARX regression with
    Rademacher-signed residuals. Here the sign of every shock is redrawn as well, and
    the regenerated growth and the local projections use the redrawn shock
    (Bilal and Känzig (2026), Appendix B.2).
    """
    rng = np.random.default_rng(seed)
    d = _restricted(df, spec)
    X = regressors(d, spec)
    cols = list(X.columns)
    Xv = X.values.astype(float)
    dy = d["dy"].values.astype(float)
    y = d[spec.y].values.astype(float)
    s = d[spec.shock].values.astype(float)
    T = len(dy)
    shock_cols = [cols.index("shock")] + [
        cols.index(f"shock_L{j}") for j in range(1, spec.ps + 1)
    ]
    ar_cols = [cols.index(f"dy_L{j}") for j in range(1, spec.p + 1)]
    est = np.flatnonzero(~np.isnan(dy) & ~np.isnan(Xv).any(axis=1))
    b, e = _ols(dy[est], Xv[est])
    rows = np.arange(T)
    draws = np.empty((nboot, spec.horizon + 1))
    for i in range(nboot):
        sign_e = rng.choice([-1.0, 1.0], size=len(est))
        sign_s = rng.choice([-1.0, 1.0], size=T)
        shock = s * sign_s
        Xb = Xv.copy()
        Xb[:, shock_cols[0]] = shock
        for j in range(1, spec.ps + 1):
            Xb[j:, shock_cols[j]] = shock[:-j]
        growth = dy.copy()
        for k, t in enumerate(est):
            for j in range(1, spec.p + 1):
                Xb[t, ar_cols[j - 1]] = growth[t - j]
            growth[t] = Xb[t] @ b + e[k] * sign_e[k]
        for j in range(1, spec.p + 1):
            Xb[j:, ar_cols[j - 1]] = growth[:-j]
        levels = np.concatenate([[y[0]], y[0] + np.cumsum(growth[1:])])
        complete = ~np.isnan(Xb).any(axis=1)
        for h in range(spec.horizon + 1):
            m = np.flatnonzero((rows >= 1) & (rows + h < T) & complete)
            coef, _ = _ols(levels[m + h] - levels[m - 1], Xb[m])
            draws[i, h] = coef[shock_cols[0]]
    return draws
