"""The Letter's figures for its revision of 14 December 2026.

The no-effect view draws background growth from the World Bank's record (analysis.WINDOWS: five-year windows of
PPP growth, 1991-2025, as observed, with weights halving every 20 years), and the IMF appears nowhere. Everything is
written as of mid-January 2027 with NOAA's 2026 value known; until NOAA publishes it, the current estimate stands in.

The script runs the design itself with the run's seed, so its numbers match run_windows.py. It writes
figures_v2/fig1.png ... fig9.png, numbers_v2.json (every number the figures show) and table2_v2.md (the
sensitivity table). The palette is bk_elnino/plots.py's: blue = no temperature effect, orange = the paper's
estimate, gray = temperature. Every panel has one y-axis. Growth distributions are histograms with 0.2-point bins,
one edge on the strike: the no-effect view is a weighted draw of 31 past windows, and a smoothed curve would move the
visible crossing and misstate the chances the shading stands for.

    python3 -I docs/letter/make_figures_v2.py            # every figure
    python3 -I docs/letter/make_figures_v2.py 2 7        # just these, merged into numbers_v2.json
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / "figures_v2"
sys.path.insert(0, str(ROOT))

spec = importlib.util.spec_from_file_location("article_figures", ROOT / "docs/article_v2/make_figures.py")
A = importlib.util.module_from_spec(spec)
spec.loader.exec_module(A)
plt = A.plt
from bk_elnino import analysis as AN  # noqa: E402
from bk_elnino import baseline as B  # noqa: E402
from bk_elnino import growth_windows as GW  # noqa: E402
import matplotlib.colors as mcolors  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402
from matplotlib.text import Text  # noqa: E402

BLUE, ORANGE, INK, INK2, MUTED, AXIS = A.BLUE, A.ORANGE, A.INK, A.INK2, A.MUTED, A.AXIS
RED_LIGHT = A.RED_LIGHT
TEMP = INK2
LIGHT = "#d3d5da"
BAR = "#d9dbe0"
SHADE = "#f1f2f4"
COND = "#f4eee3"        # 2027 above the GT threshold, where the conditional contract counts (light)
COND_BAR = "#d8cab0"    # the same side as a bar
MINUS = A.MINUS
N, SEED, END = 50_000, 20261017, 2031
BIN = 0.2                         # histogram bin width, % a year; one edge sits on the strike
DASH = (0, (4, 3))
# the analysis' row labels, shortened for the figure and the table
SHORT = {"Joined record since 1860 (Barro–Ursúa, Penn World Table, World Bank)": "Joined record since 1860",
         "Smoothed draw (each stretch spread over its neighbourhood)": "Smoothed draw",
         "Equal weights on every stretch": "Equal weights"}


def save(fig, n: int):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"fig{n}.png", dpi=A.DPI, bbox_inches="tight", pad_inches=0.12, facecolor="white")
    plt.close(fig)


def letter(ax, s, x=-0.01):
    ax.text(x, 1.02, s, transform=ax.transAxes, fontsize=12, fontweight="bold", color=INK, ha="right", va="bottom")


def minus(v, d=0):
    return f"{v:.{d}f}".replace("-", MINUS)


def pct(p):
    return f"{100 * p:.0f}%"


def growth(sim):
    k = AN.mean_horizon(sim.design)
    return sim.null.mu + sim.m0 / k, sim.null.mu + sim.m1 / k


def edges_for(strike, lo=-3.4, hi=4.8, width=BIN):
    k0, k1 = int(np.floor((lo - strike) / width)), int(np.ceil((hi - strike) / width))
    return np.round(strike + width * np.arange(k0, k1 + 1), 6)


def hist_pair(ax, g0, g1, strike, horizontal=False, scale=1.0, base=0.0, lw=1.5, shade=True, edges=None):
    """Both views' histograms (density per % a year), the no-effect view shaded above the strike and the paper's
    at or below it, so the shaded areas are the chances of a correct resolution."""
    e = edges_for(strike) if edges is None else edges
    h0 = np.histogram(np.clip(g0, e[0], e[-1] - 1e-9), e)[0] / (len(g0) * BIN) * scale
    h1 = np.histogram(np.clip(g1, e[0], e[-1] - 1e-9), e)[0] / (len(g1) * BIN) * scale
    k = int(np.argmin(np.abs(e - strike)))
    o = "horizontal" if horizontal else "vertical"
    if shade:
        ax.stairs(h0[k:] + base, e[k:], baseline=base, orientation=o, fill=True, color=BLUE, alpha=0.2, lw=0)
        ax.stairs(h1[:k] + base, e[:k + 1], baseline=base, orientation=o, fill=True, color=ORANGE, alpha=0.22, lw=0)
    ax.stairs(h0 + base, e, baseline=base, orientation=o, color=BLUE, lw=lw)
    ax.stairs(h1 + base, e, baseline=base, orientation=o, color=ORANGE, lw=lw)
    return h0, h1, e


def summary(sim, strike):
    g0, g1 = growth(sim)
    o = sim.oc()
    y0, y1 = float(np.mean(g0 > strike)), float(np.mean(g1 > strike))
    return {"best_threshold": float(AN.growth_equivalent(sim.null.mu, sim.design, o.threshold)),
            "J_best": float(o.youden_j), "auc": float(o.auc), "yes_no_effect": y0, "yes_paper": y1,
            "J_strike": y0 - y1, "median_no_effect": float(np.median(g0)), "median_paper": float(np.median(g1)),
            "background_mean": float(sim.null.mu)}


def key(ax, strike, items=("none", "paper", "strike")):
    """The colour key, in an empty cell."""
    h = {"none": (Line2D([], [], color=BLUE, lw=2.2), "No temperature effect"),
         "paper": (Line2D([], [], color=ORANGE, lw=2.2), "The paper’s estimate"),
         "strike": (Line2D([], [], color=INK, lw=1.2, ls=DASH), f"Strike, {strike:.1f}% a year from 2026"),
         "range": (Patch(color=INK2, alpha=0.16, lw=0), "80% range")}
    ax.legend([h[i][0] for i in items], [h[i][1] for i in items], loc="center left", frameon=False, fontsize=8.8,
              handlelength=2.2, borderaxespad=0.0)
    ax.axis("off")


class Run:
    """The design's context and simulations, shared by the figures."""

    def __init__(self):
        self.ctx = AN.load_context(nboot=4000, seed=123, refresh=False)
        self.cache: dict = {}
        self.D = replace(AN.WINDOWS, window=(END, END))
        self.sim = AN.simulate(self.ctx, self.D, N, SEED, D0_cache=self.cache)
        o = self.sim.oc()
        self.best = float(AN.growth_equivalent(self.sim.null.mu, self.D, o.threshold))
        self.strike = round(self.best, 1)            # the rule Patrick chose on 14 Dec 2026
        self._split = self._rows = None

    def simulate(self, d, **kw):
        return AN.simulate(self.ctx, d, N, SEED, D0_cache=self.cache, **kw)

    @property
    def split(self):
        if self._split is None:
            self._split = AN.conditional_split(self.ctx, self.D, AN.GT_CONDITION, N, SEED, D0_cache=self.cache)
        return self._split

    @property
    def rows(self):
        """The sensitivity rows (analysis.sensitivity_specs), each with its simulation."""
        if self._rows is None:
            side = {r.side: r.sim for r in self.split.itertuples()}
            out, group = [], None
            for sp in AN.sensitivity_specs(self.D):
                if sp["group"] != group:
                    group = sp["group"]
                    if group != "Published":
                        out.append({"label": group, "group": True})
                d = sp["design"] or self.D
                sim = side[sp["bin"]] if sp["bin"] else self.sim if d is self.D else self.simulate(d)
                lab = "Main design" if sp["group"] == "Published" else SHORT.get(sp["label"], sp["label"])
                out.append({"label": lab, "sim": sim, **summary(sim, self.strike)})
                print(f"  {lab}: {out[-1]['best_threshold']:.3f} J {out[-1]['J_best']:.3f}", flush=True)
            self._rows = out
        return self._rows


# ------------------------------------------------------------------ Figure 1: the paper's response
def fig1(run: Run, nums: dict):
    irf = pd.read_csv(ROOT / "outputs/irf.csv")
    irf = irf[irf.irf == "PWT_ts"].set_index("h")
    fig, ay = plt.subplots(figsize=(7.0, 3.4))
    h = irf.index.values
    ay.fill_between(h, irf.q05, irf.q95, color=ORANGE, alpha=0.16, linewidth=0)
    ay.plot(h, irf.theta_pct_per_C, color=ORANGE, lw=2.2, marker="o", ms=4.5, mec="white", mew=1.0, zorder=3)
    ay.axhline(0, color=INK2, lw=1.0, zorder=1)
    tr = int(irf.theta_pct_per_C.idxmin())
    ay.annotate(f"{MINUS}{abs(irf.theta_pct_per_C.min()):.1f}% after {tr} years", (tr, irf.theta_pct_per_C.min()),
                xytext=(0, -26), textcoords="offset points", ha="center", va="top", fontsize=9.2, color=INK,
                fontweight="semibold")
    ay.set_xlim(-0.3, 10.3)
    ay.set_ylim(-21, 4)
    ay.set_xticks(range(0, 11))
    ay.yaxis.set_major_formatter(lambda v, _: minus(v))
    ay.set_xlabel("Years after a 1 °C global temperature shock", fontsize=9)
    ay.set_ylabel("Change in world GDP\nper capita (%)", fontsize=9)
    nums["fig1"] = {"trough": round(float(irf.theta_pct_per_C.min()), 1), "trough_year": tr,
                    "range_90_at_trough": [round(float(irf.q05.loc[tr]), 1), round(float(irf.q95.loc[tr]), 1)]}
    save(fig, 1)


# ------------------------------------------------------------------ Figure 2: the two views, four rows
def fig2(run: Run, nums: dict):
    ctx, sim, D, strike = run.ctx, run.sim, run.D, run.strike
    base = D.base_year
    yrs_obs = np.arange(2010, 2026)
    fut = np.arange(base, END + 1)
    T = ctx.noaa
    Tp = AN.temperature_levels(ctx, sim)
    tq = {q: np.array([np.quantile(Tp[y], q) for y in fut]) for q in (0.05, 0.1, 0.5, 0.9, 0.95)}
    # shocks, measured with the paper's filter: observed, 2026 (known), 2027 (estimate) and simulated after
    s_obs, ss = AN.event_shocks(ctx, D, sim.inputs["T26"], sim.inputs["T27"])
    sq = {}
    for y in fut:
        v = np.asarray(s_obs[y] if y <= 2027 else sim.future[y], float) * np.ones(N)
        sq[y] = {q: float(np.quantile(v, q)) for q in (0.05, 0.1, 0.5, 0.9, 0.95)}
    pub = pd.read_csv(ROOT / "outputs/shocks.csv").set_index("year")["bk_published_pwt_shock"].dropna()
    # growth: World Bank annual growth and the contract's five-year average at each end year
    wdi = ctx.wdi
    g_ann = B.log_growth(wdi)
    run5 = pd.Series({t: 100 * np.log(wdi.loc[t] / wdi.loc[t - 5]) / 5 for t in range(1995, 2026)})
    g0, g1 = growth(sim)
    # GDP per person: both views from the same 2026 level, since the contract measures growth from 2026
    L25 = float(wdi.loc[2025])
    L26 = L25 * np.exp(sim.null.mu / 100)
    jb = int(np.flatnonzero(sim.years == base)[0])
    cols = [int(np.flatnonzero(sim.years == y)[0]) for y in fut]
    lev = {}
    for k, Dm in (("H0", sim.D0), ("H1", sim.D1)):
        path = L26 * np.exp((sim.null.mu * (fut - base) + Dm[:, cols] - Dm[:, [jb]]) / 100) / 1000
        lev[k] = {q: np.quantile(path, q, axis=0) for q in (0.1, 0.5, 0.9)}

    fig = plt.figure(figsize=(7.4, 11.0))
    gs = fig.add_gridspec(4, 2, height_ratios=[1.0, 1.05, 2.0, 2.2], width_ratios=[3.0, 1.2], hspace=0.13,
                          wspace=0.05)
    axT = fig.add_subplot(gs[0, 0])
    axS = fig.add_subplot(gs[1, 0], sharex=axT)
    axG = fig.add_subplot(gs[2, 0], sharex=axT)
    axL = fig.add_subplot(gs[3, 0], sharex=axT)
    axD = fig.add_subplot(gs[2, 1], sharey=axG)
    axY = fig.add_subplot(gs[3, 1], sharey=axL)
    key(fig.add_subplot(gs[0:2, 1]), strike, ("none", "paper", "strike", "range"))
    for ax in (axT, axS, axG, axL):
        ax.axvspan(base - 0.5, END + 0.5, color=SHADE, lw=0, zorder=0)

    # a: temperature, with 2026 known
    axT.plot(np.r_[yrs_obs, 2026], np.r_[T.loc[yrs_obs].values, tq[0.5][0]], color=TEMP, lw=1.7, marker="o",
             ms=3.2, zorder=3)
    axT.fill_between(fut[2:], tq[0.1][2:], tq[0.9][2:], color=TEMP, alpha=0.16, linewidth=0)
    axT.plot(fut, tq[0.5], color=TEMP, lw=1.4, ls=(0, (3, 2)), zorder=2)
    axT.errorbar([2027], [tq[0.5][1]], yerr=[[tq[0.5][1] - tq[0.05][1]], [tq[0.95][1] - tq[0.5][1]]], fmt="o",
                 ms=4.4, mfc="white", mec=TEMP, ecolor=TEMP, elinewidth=1.2, capsize=2.2, zorder=4)
    axT.set_ylabel("°C above\n1901–2000", fontsize=9)
    axT.set_ylim(0.5, 1.85)
    axT.set_yticks([0.6, 1.0, 1.4, 1.8])
    axT.yaxis.set_major_formatter(lambda v, _: f"{v:.1f}")
    axT.text(2010.0, 1.7, "Global temperature (NOAA)", fontsize=9.3, color=TEMP, fontweight="semibold", va="center")
    axT.text(2026.6, tq[0.5][1] + 0.03, "2027\nforecast", fontsize=8.2, color=TEMP, va="center", ha="right")
    axT.text(2028.0, tq[0.1][2:].min() - 0.05, "simulated,\n80% range", fontsize=8.2, color=TEMP, va="top", ha="left")
    letter(axT, "a")

    # b: the shocks, observed and simulated
    s = ss.shocks.loc[yrs_obs[0]:2025]
    axS.bar(s.index, s.values, width=0.74, color=[INK2 if y >= 2023 else "#b9bcc2" for y in s.index], linewidth=0,
            zorder=2)
    axS.bar([2026], [sq[2026][0.5]], width=0.74, color=INK2, linewidth=0, zorder=2)
    p = pub.loc[yrs_obs[0]:]
    axS.plot(p.index, p.values, "o", ms=2.6, mfc="white", mec=INK, mew=0.8, zorder=3)
    for y in fut[1:]:
        lo, hi = (0.05, 0.95) if y == 2027 else (0.1, 0.9)
        m = sq[y][0.5]
        axS.bar([y], [m], width=0.74, color="#e4e5e9", edgecolor=INK2, linewidth=0.8, zorder=2,
                ls="-" if y == 2027 else (0, (2, 1.5)))
        axS.errorbar([y], [m], yerr=[[m - sq[y][lo]], [sq[y][hi] - m]], fmt="none", ecolor=INK2, elinewidth=1.1,
                     capsize=2.2, zorder=3)
    axS.axhline(0, color=AXIS, lw=0.9, zorder=1)
    axS.text(2010.0, 0.52, "Global temperature shock (the paper’s filter)", fontsize=9.3, color=TEMP,
             fontweight="semibold", va="center")
    axS.annotate(f"2024, +{s.loc[2024]:.2f} °C", (2024, s.loc[2024]), xytext=(-7, 0), textcoords="offset points",
                 ha="right", va="center", fontsize=8.2, color=INK)
    axS.text(2026.6, sq[2027][0.5] + 0.02, "2027\nestimate", fontsize=8.2, color=INK, va="center", ha="right")
    axS.text(2010.0, -0.24, "Open circles, the authors’ published shocks", fontsize=8.0, color=INK2, va="center")
    axS.text(2028.55, 0.56, "simulated,\n80% range", fontsize=8.2, color=TEMP, va="top", ha="left")
    axS.set_ylim(min(-0.32, min(sq[y][0.1] for y in fut[2:]) - 0.06), 0.62)
    axS.set_yticks([-0.2, 0.0, 0.2, 0.4])
    axS.yaxis.set_major_formatter(lambda v, _: minus(v, 1))
    axS.set_ylabel("Shock (°C)", fontsize=9)
    letter(axS, "b")

    # c: growth, the contract's five-year average, and its 2026-2031 distribution under each view
    ga = g_ann.loc[2010:2025]
    axG.bar(ga.index, ga.values, width=0.74, color=BAR, linewidth=0, zorder=2)
    r5 = run5.loc[2010:2025]
    axG.plot(r5.index, r5.values, color=INK, lw=1.8, marker="o", ms=3.4, mec="white", mew=0.7, zorder=4)
    for col, g, dx in ((BLUE, g0, -0.17), (ORANGE, g1, 0.17)):
        q = np.quantile(g, [0.1, 0.5, 0.9])
        axG.errorbar([END + dx], [q[1]], yerr=[[q[1] - q[0]], [q[2] - q[1]]], fmt="o", ms=5.2, color=col, mec="white",
                     mew=0.9, ecolor=col, elinewidth=1.6, capsize=0, zorder=5)
    axG.axhline(strike, color=INK, lw=1.2, ls=DASH, zorder=3)
    axG.axhline(0, color=AXIS, lw=0.9, zorder=1)
    axG.text(2010.0, 6.05, "Growth in world GDP per capita (World Bank)", fontsize=9.3, color=INK, fontweight="semibold",
             va="center")
    axG.text(2010.0, -1.7, "Bars, each year\nLine, average over the\nfive years to that year,\nas the contract "
             "measures it", fontsize=8.0, color=INK2, va="top")
    axG.annotate("2020", (2020, ga.loc[2020]), xytext=(0, -3), textcoords="offset points", ha="center", va="top",
                 fontsize=8.0, color=INK2)
    axG.text(END + 0.45, -0.6, f"{base}–{END},\n80% range", fontsize=8.0, color=INK2, va="top", ha="right")
    axG.set_ylabel("% a year", fontsize=9)
    axG.set_ylim(-4.6, 6.6)
    axG.set_yticks(range(-4, 7, 2))
    axG.yaxis.set_major_formatter(lambda v, _: minus(v))
    letter(axG, "c")
    h0, h1, _ = hist_pair(axD, g0, g1, strike, horizontal=True)
    axD.axhline(strike, color=INK, lw=1.2, ls=DASH)
    top = max(h0.max(), h1.max())
    p0, p1 = float(np.mean(g0 > strike)), float(np.mean(g1 <= strike))
    axD.text(top * 1.02, 4.4, f"No temperature\neffect, {pct(p0)}\nabove the strike", color=BLUE, fontsize=8.5,
             fontweight="semibold", ha="right", va="top")
    axD.text(top * 1.02, -1.0, f"The paper’s\nestimate, {pct(p1)}\nat or below", color=ORANGE, fontsize=8.5,
             fontweight="semibold", ha="right", va="top")
    axD.text(0.5, 1.0, f"Average, {base}–{END}", transform=axD.transAxes, fontsize=9, color=INK2, ha="center",
             va="bottom")
    axD.set_xlim(0, top * 1.05)
    axD.set_xticks([])
    axD.spines["bottom"].set_visible(False)
    plt.setp(axD.get_yticklabels(), visible=False)
    axD.grid(False)

    # d: GDP per person and each view's chance of "Yes"
    obs = wdi.loc[yrs_obs].values / 1000
    axL.plot(yrs_obs, obs, color=INK, lw=1.8, marker="o", ms=3.2, zorder=3)
    axL.plot([2025, base], [obs[-1], L26 / 1000], color=INK2, lw=1.0, ls=(0, (2, 2)), zorder=2)
    for col, k in ((BLUE, "H0"), (ORANGE, "H1")):
        axL.fill_between(fut, lev[k][0.1], lev[k][0.9], color=col, alpha=0.15, linewidth=0)
        axL.plot(fut, lev[k][0.5], color=col, lw=2.2, zorder=3)
    axL.plot(fut, L26 * np.exp(strike * (fut - base) / 100) / 1000, color=INK, lw=1.2, ls=DASH, zorder=4)
    axL.text(2010.0, 26.6, "World GDP per capita (World Bank)", fontsize=9.3, color=INK, fontweight="semibold",
             va="center")
    axL.text(2010.0, 25.75, f"From {base}, both views start at the same level", fontsize=8.0, color=INK2,
             va="center")
    axL.annotate("2020", (2020, wdi.loc[2020] / 1000), xytext=(0, -14), textcoords="offset points", ha="center",
                 fontsize=8.0, color=INK2)
    axL.set_ylabel("Thousand 2021\ninternational dollars", fontsize=9)
    axL.set_xlim(2009.4, END + 0.6)
    axL.set_xticks([2010, 2015, 2020, 2025, END])
    for ax in (axT, axS, axG):
        plt.setp(ax.get_xticklabels(), visible=False)
    letter(axL, "d")
    # the chance of "Yes" against the strike, on the level axis: a strike of x a year needs the 2031 level shown
    xs = np.linspace(-2.0, 4.6, 661)
    ylev = L26 * np.exp(xs * (END - base) / 100) / 1000
    axY.plot(100 * np.array([np.mean(g0 > v) for v in xs]), ylev, color=BLUE, lw=1.9)
    axY.plot(100 * np.array([np.mean(g1 > v) for v in xs]), ylev, color=ORANGE, lw=1.9)
    yk = L26 * np.exp(strike * (END - base) / 100) / 1000
    q0, q1 = float(np.mean(g0 > strike)), float(np.mean(g1 > strike))
    axY.axhline(yk, color=INK, lw=1.2, ls=DASH)
    for q, col in ((q0, BLUE), (q1, ORANGE)):
        axY.plot([100 * q], [yk], "o", color=col, ms=6, mec="white", mew=1.0, zorder=4)
        axY.text(100 * q - 3, yk - 0.22, pct(q), color=col, ha="right", va="top", fontsize=9, fontweight="semibold")
    axY.text(0.5, 1.0, "Chance of “Yes”\nat each strike", transform=axY.transAxes, fontsize=9, color=INK2,
             ha="center", va="bottom")
    axY.set_xlim(0, 100)
    axY.set_xticks([0, 50, 100])
    axY.set_xlabel("%", fontsize=9)
    plt.setp(axY.get_yticklabels(), visible=False)
    axL.set_ylim(min(lev["H1"][0.1].min(), obs.min()) - 0.6, 27.2)
    nums["fig2"] = {
        "strike": strike, "best_threshold": round(run.best, 3), "temperature_2026": round(float(tq[0.5][0]), 3),
        "temperature_median": {int(y): round(float(v), 2) for y, v in zip(fut, tq[0.5])},
        "temperature_80": {int(y): [round(float(a), 2), round(float(b), 2)] for y, a, b in zip(fut, tq[0.1], tq[0.9])},
        "temperature_2027_90": [round(float(tq[0.05][1]), 2), round(float(tq[0.95][1]), 2)],
        "shock_median": {int(y): round(sq[y][0.5], 3) for y in fut},
        "shock_80": {int(y): [round(sq[y][0.1], 3), round(sq[y][0.9], 3)] for y in fut},
        "shock_2027_90": [round(sq[2027][0.05], 3), round(sq[2027][0.95], 3)],
        "five_year_average": {int(t): round(float(v), 2) for t, v in run5.items()},
        "growth_no_effect_10_50_90": [round(float(v), 2) for v in np.quantile(g0, [0.1, 0.5, 0.9])],
        "growth_paper_10_50_90": [round(float(v), 2) for v in np.quantile(g1, [0.1, 0.5, 0.9])],
        "gdp_2025": round(L25), "gdp_2026_start": round(L26),
        "gdp_2031_median": {"no_effect": round(1000 * float(lev["H0"][0.5][-1])),
                            "paper": round(1000 * float(lev["H1"][0.5][-1]))},
        "gdp_2031_80": {"no_effect": [round(1000 * float(lev["H0"][q][-1])) for q in (0.1, 0.9)],
                        "paper": [round(1000 * float(lev["H1"][q][-1])) for q in (0.1, 0.9)]},
        "chance_yes": {"no_effect": round(q0, 3), "paper": round(q1, 3)},
        "no_if_paper": round(p1, 3), "yes_if_none": round(p0, 3)}
    save(fig, 2)


# ------------------------------------------------------------------ Figure 3: separation by end year
def fig3(run: Run, nums: dict):
    sc = AN.horizon_scan(run.ctx, AN.WINDOWS, AN.SCAN_END_YEARS, N, SEED, D0_cache=run.cache).set_index("end_year")
    end = AN.select_end_year(sc.reset_index())
    p_no, p_yes = sc.sensitivity, 1 - sc.false_positive
    avg = (p_no + p_yes) / 2
    fig, ax = plt.subplots(figsize=(7.0, 3.6))
    ax.plot(sc.index, 100 * p_no, color=ORANGE, lw=1.8, marker="o", ms=4, mec="white", mew=0.8,
            label="Chance of “No” if the paper is right")
    ax.plot(sc.index, 100 * p_yes, color=BLUE, lw=1.8, marker="o", ms=4, mec="white", mew=0.8,
            label="Chance of “Yes” if temperature shocks have no effect")
    ax.plot(sc.index, 100 * avg, color=INK, lw=2.6, zorder=3, label="Average of the two")
    ax.scatter([end], [100 * avg.loc[end]], s=80, color=INK, edgecolor="white", linewidth=1.5, zorder=4)
    ax.annotate(f"Highest, {end}\n({100 * avg.loc[end]:.0f}% average, J {sc.youden_j.loc[end]:.2f})",
                (end, 100 * avg.loc[end]), xytext=(0, 22), textcoords="offset points", ha="center", va="bottom",
                fontsize=9.0, color=INK, fontweight="semibold")
    ax.axhline(50, color=AXIS, lw=0.9)
    ax.text(sc.index[-1], 50.8, "50%, no better than chance", ha="right", va="bottom", fontsize=8.4, color=INK2)
    ax.set_xticks(sc.index)
    ax.set_ylim(22, 106)
    ax.set_ylabel("Chance the contract resolves\nin line with the true view (%)", fontsize=9)
    ax.set_xlabel("Last year of the growth period", fontsize=9)
    ax.legend(loc="lower left", fontsize=8.4)
    nums["fig3"] = {"end_year": end, "rows": sc[["growth_bar", "youden_j", "sensitivity", "false_positive"]]
                    .round(3).reset_index().to_dict("records")}
    save(fig, 3)


# ------------------------------------------------------------------ Figure 4: global temperature, 2026 known
def fig4(run: Run, nums: dict):
    res = json.loads((ROOT / "outputs/results.json").read_text())
    T = run.ctx.noaa
    oni = A.S.read_oni(ROOT / "data/raw/oni/oni.ascii.txt")
    djf = oni[oni.season == "DJF"].set_index("year")["anom"]
    t26, (t27, s27) = run.ctx.T26[0], run.ctx.T27
    t = pd.concat([T.loc[1950:2025], pd.Series({2026: t26})])
    strong = [y for y, v in djf.items() if v >= 1.5 and 1950 <= y <= 2025]
    fig, ax = plt.subplots(figsize=(7.0, 3.9))
    ax.plot(t.index, t.values, color=INK2, lw=1.7, zorder=2, label="Observed yearly average")
    ax.plot([2026, 2027], [t26, t27], color=INK2, lw=1.2, ls=(0, (2, 2)), zorder=1)
    ax.scatter(strong, T.loc[strong], s=46, color=INK, edgecolor="white", linewidth=1.2, zorder=4,
               label="Year began during a strong El Niño")
    ax.errorbar([2027], [t27], yerr=[[1.645 * s27], [1.645 * s27]], fmt="o", ms=6.5, mfc="white", mec=INK2, mew=1.8,
                ecolor=INK2, elinewidth=1.4, capsize=3, zorder=5, label="2027 forecast (90% range)")
    for yr in (1998, 2016):
        ax.annotate(f"{yr}", (yr, T.loc[yr]), xytext=(0, 9), textcoords="offset points", fontsize=9, color=INK,
                    ha="center")
    ax.annotate("2024\nrecord", (2024, T.loc[2024]), xytext=(-6, 8), textcoords="offset points", fontsize=9,
                color=INK, ha="right", va="bottom")
    ax.plot([2026], [t26], "o", ms=4.2, color=INK2, zorder=3)
    ax.annotate("2026", (2026, t26), xytext=(4, -5), textcoords="offset points", fontsize=8.6, color=INK2, va="top")
    lo, hi = t27 - 1.645 * s27 - 0.03, t27 + 1.645 * s27 + 0.03
    gc = res["gt_condition"]
    gx = gc["gt_threshold"]
    edge = next(s for s in gc["sides"] if s["side"] == "above")["lower"]
    x0, w = 2028.1, 0.75
    for (a, b), col in (((lo, edge), "#c9c8c0"), ((edge, hi), COND_BAR)):
        ax.add_patch(plt.Rectangle((x0, a), w, b - a, color=col, lw=0, zorder=3))
    side = {r.side: r for r in run.split.itertuples()}
    pa, pb = float(side["above"].prob_now), float(side["at_or_below"].prob_now)
    ax.text(x0 + w + 0.35, edge + 0.02, f"Above {gx:.2f} °C ({pct(pa)}), the\nconditional contract counts",
            va="bottom", ha="left", fontsize=8.3, color=INK)
    ax.text(x0 + w + 0.35, edge - 0.02, f"{gx:.2f} °C or lower ({pct(pb)}),\nrefunded at cost", va="top", ha="left",
            fontsize=8.3, color=INK)
    ax.plot([2027.25, x0 - 0.1], [t27, t27], color=MUTED, lw=0.8, zorder=2)
    ax.annotate("Volcanic eruptions\ncooled 1983 and 1992", (1992, T.loc[1992]), xytext=(1987.5, -0.17),
                textcoords="data", fontsize=8.6, color=INK2, ha="center", va="center",
                arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.8, shrinkA=3, shrinkB=4))
    ax.annotate("", (1983, T.loc[1983]), xytext=(1987.5, -0.12), textcoords="data",
                arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.8, shrinkA=3, shrinkB=4))
    ax.set_xlim(1949, 2042.5)
    ax.set_xticks(range(1950, 2031, 10))
    ax.set_ylim(min(-0.3, float(t.min()) - 0.1), 1.78)
    ax.set_ylabel("°C above the 1901–2000 average", fontsize=9)
    ax.legend(loc="upper left", handletextpad=0.5, borderaxespad=0.2, fontsize=8.6)
    nums["fig4"] = {"T2026": round(float(t26), 3), "T2027": [round(float(t27), 3), round(float(s27), 3)],
                    "chance_above_condition_now": round(float(next(r.prob_now for r in run.split.itertuples()
                                                                  if r.side == "above")), 3)}
    save(fig, 4)


# ------------------------------------------------------------------ Figure 5: the best threshold against NOAA's 2027 value
def fig5(run: Run, nums: dict):
    t26 = round(float(run.ctx.T26[0]), 3)
    rows = []
    for t27 in np.round(np.arange(1.25, 1.801, 0.025), 3):
        r = summary(run.simulate(run.D, T26=t26, T27=float(t27)), run.strike)
        rows.append({"T2027": float(t27), **{k: r[k] for k in ("best_threshold", "J_best", "J_strike", "yes_no_effect",
                                                                "yes_paper")}})
    g = pd.DataFrame(rows)
    res = json.loads((ROOT / "outputs/results.json").read_text())
    edge = next(x for x in res["gt_condition"]["sides"] if x["side"] == "above")["lower"]
    m27 = float(run.ctx.T27[0])
    fig, (ax, ay) = plt.subplots(2, 1, figsize=(7.0, 5.2), sharex=True, gridspec_kw={"hspace": 0.2})
    for a in (ax, ay):
        a.axvspan(edge, 1.85, color=COND, lw=0, zorder=0)
        a.axvline(m27, color=MUTED, lw=0.9, ls=(0, (2, 2)), zorder=1)
    ax.plot(g.T2027, g.best_threshold, color=INK, lw=1.8, marker="o", ms=3.4, zorder=3)
    ax.axhline(run.strike, color=INK, lw=1.2, ls=DASH, zorder=2)
    ax.text(1.255, run.strike - 0.008, f"Strike, {run.strike:.1f}%", fontsize=8.4, color=INK, va="top")
    ax.text(edge + 0.008, 1.535, f"Above {AN.GT_CONDITION:.2f} °C, the\nconditional contract counts", fontsize=8.4,
            color=INK2, va="top")
    ax.text(m27 - 0.006, 1.712, f"2027 forecast,\n{m27:.2f} °C", fontsize=8.2, color=INK2, va="top", ha="right")
    ax.set_ylabel("Best threshold\n(% a year)", fontsize=9)
    ax.set_ylim(1.45, 1.72)
    letter(ax, "a")
    ay.plot(g.T2027, g.J_best, color=INK, lw=1.8, marker="o", ms=3.4, zorder=3, label="At the best threshold")
    ay.plot(g.T2027, g.J_strike, color=INK2, lw=1.4, ls=DASH, zorder=3, label=f"At the {run.strike:.1f}% strike")
    ay.legend(loc="lower right", fontsize=8.4)
    ay.set_ylabel("Youden’s J", fontsize=9)
    ay.set_xlabel("NOAA’s 2027 value (°C above 1901–2000), with 2026 at its known value", fontsize=9)
    ay.set_xlim(1.24, 1.81)
    letter(ay, "b")
    nums["fig5"] = {"T2026": t26, "T2027_forecast": round(m27, 3), "rows": g.round(3).to_dict("records")}
    save(fig, 5)


# ------------------------------------------------------------------ Figure 6: the years after 2027 (the article's)
LABELS = [(r"^Exceptions: volcanic eruptions\n", "Volcanic eruptions\n"), (r"^Best: ", "Highest, "),
          (r"\(gray: each one\)", "(gray lines, each one)"), (r"GDP per person", "GDP per capita"),
          (r"^GDP per (person|capita) vs no-effect path,\n", "Effect of the shocks on\nGDP per capita, "),
          (r"the 2026–2031 gap$", "the effect by 2031")]


def fig6(run: Run, nums: dict):
    res = json.loads((ROOT / "outputs/results.json").read_text())
    shocks = pd.read_csv(ROOT / "outputs/shocks.csv").set_index("year")

    def keep(fig, name):
        titled = [ax for ax in fig.axes if ax.get_title(loc="left")]
        for s, ax in zip("ab", titled if len(titled) > 1 else []):
            ax.set_title(s, loc="left", fontsize=12, fontweight="bold", color=INK)
        for t in fig.findobj(Text):
            s = t.get_text()
            for pat, rep in LABELS:
                s = re.sub(pat, rep, s)
            if s != t.get_text():
                t.set_text(s)
        ax0 = fig.axes[0]
        for ln in list(ax0.get_lines()) + (ax0.get_legend().get_lines() if ax0.get_legend() else []):
            if mcolors.same_color(ln.get_color(), BLUE):
                ln.set_color(INK)
                ln.set_markerfacecolor(INK)
            elif mcolors.same_color(ln.get_color(), ORANGE):
                ln.set_color(INK2)
                ln.set_markerfacecolor(INK2)
        save(fig, 6)

    header, save_ = A.header, A.save
    A.header, A.save = (lambda *args, **kwargs: None), keep
    try:
        gap = A.fig_after_el_nino(res, shocks)
    finally:
        A.header, A.save = header, save_
    nums["fig6"] = {"gap_change_from_later_years": round(float(gap), 2)}


# ------------------------------------------------------------------ Figure 7: the background, drawn from history
def fig7(run: Run, nums: dict):
    ctx, D, strike = run.ctx, run.D, run.strike
    rec, joined = ctx.growth_records["wdi"], ctx.growth_records["joined"]
    L = END - D.base_year
    st = GW.stretches(rec, L, D.bg_half_life)
    _, Ep = AN.paper_effects_on_history(ctx, D, rec.first, rec.last)
    eff = np.array([Ep[0][y - rec.first].mean() for y in st.years])
    avg, net, ends, w = st.average, st.average - eff, st.end, st.weight
    fig = plt.figure(figsize=(7.2, 8.9))
    outer = fig.add_gridspec(2, 1, height_ratios=[3.1, 2.0], hspace=0.2)
    top = outer[0].subgridspec(2, 1, height_ratios=[0.8, 2.3], hspace=0.2)
    axW = fig.add_subplot(top[0])
    axB = fig.add_subplot(top[1], sharex=axW)
    axJ = fig.add_subplot(outer[1])
    # a: the weights
    axW.bar(ends, 100 * w, width=0.6, color=MUTED, alpha=0.7, linewidth=0)
    axW.set_ylabel("Weight (%)", fontsize=9)
    axW.set_ylim(0, 100 * w.max() * 1.42)
    axW.text(1990.6, 100 * w.max() * 1.27, f"Each window’s weight halves every {D.bg_half_life:.0f} years back from "
             "2025", fontsize=8.6, color=INK2, va="center")
    plt.setp(axW.get_xticklabels(), visible=False)
    letter(axW, "a")
    # b: World Bank growth, the windows, and the same windows in the paper's world
    g = rec.growth
    axB.bar(g.index, g.values, width=0.7, color=BAR, linewidth=0, zorder=1)
    style0 = dict(color=BLUE, lw=1.8, marker="o", ms=4.2, mec="white", mew=0.8)
    style1 = dict(color=ORANGE, lw=1.2, ls=(0, (3, 2)), marker="o", ms=4.0, mfc="white", mec=ORANGE, mew=1.1)
    axB.plot(ends, avg, zorder=4, **style0)
    axB.plot(ends, net, zorder=3, **style1)
    axB.axhline(strike, color=INK, lw=1.2, ls=DASH, zorder=2)
    axB.axhline(0, color=AXIS, lw=0.9, zorder=0)
    axB.text(1990.6, strike + 0.12, f"Strike, {strike:.1f}%", fontsize=8.2, color=INK, va="bottom")
    axB.annotate("2020", (2020, g.loc[2020]), xytext=(0, -3), textcoords="offset points", ha="center", va="top",
                 fontsize=8.0, color=INK2)
    axB.legend([Patch(color=BAR, lw=0), Line2D([], [], **style0), Line2D([], [], **style1)],
               ["Each year (World Bank)",
                "Average over each five-year window\n(the no-effect view draws these)",
                "The same windows net of the\npaper’s estimated effect (the\npaper’s view draws these)"],
               loc="lower left", fontsize=8.0, handlelength=2.4, borderaxespad=0.3, labelspacing=0.6)
    axB.set_xlim(1990, 2026)
    axB.set_ylim(-5.2, 6.2)
    axB.set_yticks(range(-4, 7, 2))
    axB.yaxis.set_major_formatter(lambda v, _: minus(v))
    axB.set_ylabel("% a year", fontsize=9)
    axB.set_xlabel("Year (each window at its last year)", fontsize=9)
    letter(axB, "b")
    # c: the long record the paper uses, for context
    gj = joined.growth
    r5 = gj.rolling(L).mean()
    axJ.axvspan(1990.5, 2025.5, color=SHADE, lw=0, zorder=0)
    axJ.bar(gj.index, gj.values, width=0.8, color=BAR, linewidth=0, zorder=1)
    axJ.plot(r5.index, r5.values, color=INK, lw=1.4, zorder=3)
    axJ.axhline(strike, color=INK, lw=1.0, ls=DASH, zorder=2)
    axJ.axhline(0, color=AXIS, lw=0.9, zorder=0)
    for x, lab in ((1910, "Barro–Ursúa"), (1975.5, "Penn World\nTable"), (2008, "World\nBank")):
        axJ.text(x, 9.0, lab, fontsize=8.2, color=INK2, ha="center", va="top")
    for x in (1960.5, 1990.5):
        axJ.axvline(x, color=AXIS, lw=0.8, ls=(0, (2, 2)), zorder=0)
    axJ.legend([Patch(color=BAR, lw=0), Line2D([], [], color=INK, lw=1.4)],
               ["Each year", "Average over five years"], loc="lower right", fontsize=8.0, borderaxespad=0.3)
    axJ.set_xlim(1858, 2027)
    axJ.set_ylim(float(np.floor(gj.min())) - 0.8, 9.4)
    axJ.yaxis.set_major_formatter(lambda v, _: minus(v))
    axJ.set_ylabel("% a year", fontsize=9)
    letter(axJ, "c")
    nums["fig7"] = {"n_windows": int(len(w)), "weighted_mean": round(float(w @ avg), 3),
                    "weighted_mean_paper_view": round(float(w @ net), 3),
                    "effective_n": round(float(1 / (w ** 2).sum()), 1),
                    "weight_first_last": [round(float(w[0]), 4), round(float(w[-1]), 4)],
                    "weighted_share_above_strike": round(float(w @ (avg > strike)), 3),
                    "windows": [{"window": f"{int(a) - 1}–{int(b)}", "average": round(float(x), 3),
                                 "paper_view": round(float(y), 3), "weight": round(float(z), 4)}
                                for a, b, x, y, z in zip(st.years[:, 0], ends, avg, net, w)],
                    "joined_first_last": [int(gj.index[0]), int(gj.index[-1])],
                    "joined_min": [int(gj.idxmin()), round(float(gj.min()), 2)],
                    "joined_share_five_year_above_strike": round(float((r5.dropna() > strike).mean()), 3)}
    save(fig, 7)


# ------------------------------------------------------------------ Figure 8: the confusion matrix, ROC and contracts
def fig8(run: Run, nums: dict):
    strike = run.strike
    g0, g1 = growth(run.sim)
    y0, y1 = float(np.mean(g0 > strike)), float(np.mean(g1 > strike))
    fig = plt.figure(figsize=(7.2, 6.8))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.0, 0.9], width_ratios=[1.0, 1.0], hspace=0.55, wspace=0.42)
    axC, axR, axK = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1]), fig.add_subplot(gs[1, :])
    # a: the four outcomes at the strike
    cells = [[(y0, BLUE, True), (1 - y0, INK2, False)], [(y1, INK2, False), (1 - y1, ORANGE, True)]]
    for i, row in enumerate(cells):
        for j, (v, col, right) in enumerate(row):
            axC.add_patch(Rectangle((j, 1 - i), 1, 1, facecolor=col, alpha=(0.12 + 0.5 * v) if right else 0.08,
                                    edgecolor="white", lw=2))
            axC.text(j + 0.5, 1.5 - i + 0.08, pct(v), ha="center", va="center", fontsize=15, fontweight="semibold",
                     color=INK if right else INK2)
            axC.text(j + 0.5, 1.5 - i - 0.22, "in line" if right else "against", ha="center", va="center",
                     fontsize=8.2, color=INK2)
    axC.set_xlim(0, 2)
    axC.set_ylim(0, 2)
    axC.set_xticks([0.5, 1.5], ["Resolves “Yes”", "Resolves “No”"], fontsize=8.8)
    axC.set_yticks([1.5, 0.5], ["No temperature\neffect", "The paper’s\nestimate"], fontsize=8.8)
    axC.xaxis.tick_top()
    axC.tick_params(length=0)
    axC.grid(False)
    for sp in axC.spines.values():
        sp.set_visible(False)
    axC.set_title(f"At {strike:.1f}% a year", fontsize=9, color=INK2, loc="center", pad=26)
    letter(axC, "a", x=-0.28)
    # b: ROC, with "No" as the call that the paper is right
    xs = np.linspace(-4, 6.5, 2101)
    fpr = np.array([np.mean(g0 <= v) for v in xs])
    tpr = np.array([np.mean(g1 <= v) for v in xs])
    auc = float(run.sim.oc().auc)
    axR.plot([0, 100], [0, 100], color=AXIS, lw=1.0, ls=(0, (3, 2)))
    axR.plot(100 * fpr, 100 * tpr, color=INK, lw=1.9, drawstyle="steps-post")
    axR.plot([100 * (1 - y0)], [100 * (1 - y1)], "o", color=INK, ms=6.5, mec="white", mew=1.0, zorder=4)
    axR.annotate(f"The strike, {strike:.1f}%", (100 * (1 - y0), 100 * (1 - y1)), xytext=(12, -4),
                 textcoords="offset points", fontsize=8.6, color=INK, va="top")
    axR.text(96, 6, f"Area under\nthe curve, {auc:.2f}", fontsize=8.6, color=INK, ha="right", va="bottom")
    axR.text(52, 40, "No better\nthan chance", fontsize=8.0, color=MUTED, ha="left", va="top", rotation=0)
    axR.set_xlim(0, 100)
    axR.set_ylim(0, 102)
    axR.set_aspect("equal")
    axR.set_xlabel("Chance of “No” if there is\nno temperature effect (%)", fontsize=8.8)
    axR.set_ylabel("Chance of “No” if the\npaper is right (%)", fontsize=8.8)
    letter(axR, "b", x=-0.2)
    # c: each contract's chance of "Yes"
    gx = AN.GT_CONDITION
    side = {r.side: r for r in run.split.itertuples()}
    rows = [("plain", "Plain contract, no condition", run.sim, 1.0),
            ("above", f"Conditional contract, 2027\nabove {gx:.2f} °C", side["above"].sim, side["above"].prob_now),
            ("at_or_below", f"2027 at or below {gx:.2f} °C\n(not listed)", side["at_or_below"].sim,
             side["at_or_below"].prob_now)]
    out = {}
    for i, (k, name, sim, chance) in enumerate(rows):
        a0, a1 = growth(sim)
        q0, q1 = float(np.mean(a0 > strike)), float(np.mean(a1 > strike))
        axK.plot([100 * q1, 100 * q0], [i, i], color=LIGHT, lw=2.0, zorder=1)
        axK.plot([100 * q0], [i], "o", color=BLUE, ms=7, mec="white", mew=1.0, zorder=3)
        axK.plot([100 * q1], [i], "o", color=ORANGE, ms=7, mec="white", mew=1.0, zorder=3)
        axK.text(100 * q0 + 3, i, pct(q0), va="center", color=BLUE, fontsize=8.8, fontweight="semibold")
        axK.text(100 * q1 - 3, i, pct(q1), va="center", ha="right", color=ORANGE, fontsize=8.8, fontweight="semibold")
        axK.text(101, i, f"J {q0 - q1:.2f}" + ("" if k == "plain" else f"\n({pct(chance)} chance of\nthis 2027 range)"),
                 va="center", ha="left", fontsize=8.2, color=INK2)
        o = sim.oc()
        out[k] = {"yes_no_effect": round(q0, 3), "yes_paper": round(q1, 3), "J_strike": round(q0 - q1, 3),
                  "chance_today": round(float(chance), 3), "J_best": round(float(o.youden_j), 3),
                  "best_threshold": round(float(AN.growth_equivalent(sim.null.mu, run.D, o.threshold)), 3)}
    axK.text(101, -0.5, f"J at {strike:.1f}%", va="center", ha="left", fontsize=8.2, color=INK, fontweight="semibold")
    axK.set_yticks(range(3))
    axK.set_yticklabels([r[1] for r in rows], fontsize=8.8)
    axK.set_ylim(2.6, -0.6)
    axK.set_xlim(0, 100)
    axK.set_xlabel(f"Chance of “Yes” at {strike:.1f}% a year (%)", fontsize=9)
    axK.grid(axis="y", visible=False)
    axK.tick_params(axis="y", length=0)
    letter(axK, "c", x=-0.33)
    nums["fig8"] = {"strike": strike, "yes_no_effect": round(y0, 3), "no_no_effect": round(1 - y0, 3),
                    "yes_paper": round(y1, 3), "no_paper": round(1 - y1, 3), "auc": round(auc, 3), "contracts": out}
    save(fig, 8)


# ------------------------------------------------------------------ Figure 9 and Table 2: the alternatives
def fig9(run: Run, nums: dict):
    rows, strike = run.rows, run.strike
    n = len(rows)
    fig, (ax, ay) = plt.subplots(1, 2, figsize=(7.6, 0.33 * n + 1.3), sharey=True,
                                 gridspec_kw={"width_ratios": [1.0, 1.55], "wspace": 0.14})
    e = edges_for(strike, lo=-2.0, hi=4.4)
    for i, r in enumerate(rows):
        if r.get("group"):
            continue
        if r["label"] == "Main design":
            for a in (ax, ay):
                a.axhspan(i - 0.5, i + 0.5, color=SHADE, zorder=0)
        ax.plot([100 * r["yes_paper"], 100 * r["yes_no_effect"]], [i, i], color=LIGHT, lw=1.6, zorder=1)
        ax.plot([100 * r["yes_no_effect"]], [i], "o", color=BLUE, ms=5.2, mec="white", mew=0.8, zorder=3)
        ax.plot([100 * r["yes_paper"]], [i], "o", color=ORANGE, ms=5.2, mec="white", mew=0.8, zorder=3)
        g0, g1 = growth(r["sim"])
        hist_pair(ay, g0, g1, strike, scale=-0.5, base=i + 0.4, lw=1.0, shade=False, edges=e)
        ay.plot([r["best_threshold"]], [i + 0.4], marker="^", color=INK, ms=4.6, zorder=4, clip_on=False)
        ay.text(4.47, i + 0.05, f"J {r['J_best']:.2f}", fontsize=7.4, color=INK2, va="center", ha="left")
    ay.axvline(strike, color=INK, lw=1.0, ls=DASH, zorder=2)
    ax.set_yticks(range(n))
    ax.set_yticklabels([r["label"] if r.get("group") else r["label"] for r in rows], fontsize=7.9)
    for t, r in zip(ax.get_yticklabels(), rows):
        if r.get("group"):
            t.set_fontweight("bold")
            t.set_fontsize(8.3)
            t.set_color(INK)
    ax.set_ylim(n - 0.45, -1.6)
    ax.set_xlim(0, 100)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xlabel(f"Chance of “Yes” at {strike:.1f}% a year (%)", fontsize=8.8)
    ax.text(87, -1.0, "No temperature\neffect", color=BLUE, fontsize=7.8, ha="center", va="center",
            fontweight="semibold")
    ax.text(22, -1.0, "The paper’s\nestimate", color=ORANGE, fontsize=7.8, ha="center", va="center",
            fontweight="semibold")
    ay.set_xlim(-2.0, 4.4)
    ay.set_xlabel("Average growth over the growth period (% a year)\nTriangles mark each row’s best threshold", fontsize=8.8)
    ay.xaxis.set_major_formatter(lambda v, _: minus(v))
    ay.text(strike + 0.06, -1.0, f"Strike, {strike:.1f}%", fontsize=8.0, color=INK, va="center")
    ay.text(4.47, -1.0, "J at the best\nthreshold", fontsize=7.4, color=INK, va="center", ha="left", fontweight="semibold")
    for a in (ax, ay):
        a.grid(axis="y", visible=False)
        a.tick_params(axis="y", length=0)
    letter(ax, "a")
    letter(ay, "b")
    save(fig, 9)
    lines = [f"| Setting | Chance of “Yes” at {strike:.1f}%, no effect | Chance of “Yes” at {strike:.1f}%, paper right "
             "| Best threshold, % a year | J |", "|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| *{r['label']}* | | | | |" if r.get("group") else
                     f"| {r['label']} | {pct(r['yes_no_effect'])} | {pct(r['yes_paper'])} | {r['best_threshold']:.2f} "
                     f"| {r['J_best']:.2f} |")
    (HERE / "table2_v2.md").write_text("\n".join(lines) + "\n")
    nums["fig9"] = [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items() if k != "sim"}
                    for r in rows if not r.get("group")]


FIGS = {1: fig1, 2: fig2, 3: fig3, 4: fig4, 5: fig5, 6: fig6, 7: fig7, 8: fig8, 9: fig9}


def main(only=()):
    run = Run()
    want = [int(x) for x in only] or sorted(FIGS)
    nums: dict = {"design": "analysis.WINDOWS", "end_year": END, "strike": run.strike,
                  "best_threshold": round(run.best, 3), "n_paths": N, "seed": SEED}
    for k in want:
        print(f"Fig. {k}", flush=True)
        FIGS[k](run, nums)
    path = HERE / "numbers_v2.json"
    old = json.loads(path.read_text()) if path.exists() and only else {}
    path.write_text(json.dumps(old | nums, indent=1, default=float))
    print("\n".join(sorted(str(p.relative_to(ROOT)) for p in OUT.glob("*.png"))))


if __name__ == "__main__":
    main(tuple(sys.argv[1:]))
