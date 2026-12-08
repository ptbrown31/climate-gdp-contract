"""The Letter's figures, drawn from the published run's code, seed and outputs.

Run it after run_analysis.py. It draws every figure from the files the run writes, with the run's
seed, so the numbers match the Letter, the page and outputs/. Five figures are the article's
(docs/article_v2/make_figures.py), drawn without their in-figure titles since the Letter's legends
carry that text. Fig. 13 also needs Callahan and Mankin's posted files (README, step 1). The palette
is bk_elnino/plots.py's (blue = no temperature effect, orange = the paper's estimate), temperature
keeps a neutral gray so those two colors mean the same thing in every figure, and every panel has
one y-axis.

The file names keep an earlier numbering, and FIGURES gives each file's number in the Letter. The
script also writes numbers.json (every number the Letter quotes from these figures) and
ed_table2.md (the rows of Table 2, behind Fig. 12).

    python3 -I docs/letter/make_figures.py                   # every figure
    python3 -I docs/letter/make_figures.py fig1 response     # just these, merged into numbers.json
    python3 -I docs/letter/make_figures.py el_nino_losses    # just Fig. 13, merged into numbers.json
"""
from __future__ import annotations

import hashlib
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
OUT = HERE / "figures"
sys.path.insert(0, str(ROOT))

spec = importlib.util.spec_from_file_location("article_figures", ROOT / "docs/article_v2/make_figures.py")
A = importlib.util.module_from_spec(spec)
spec.loader.exec_module(A)
plt = A.plt
from bk_elnino import analysis as AN  # noqa: E402
from matplotlib.text import Text  # noqa: E402
from scipy.stats import gaussian_kde  # noqa: E402

BLUE, ORANGE, INK, INK2, MUTED, AXIS = A.BLUE, A.ORANGE, A.INK, A.INK2, A.MUTED, A.AXIS
TEMP = INK2
MINUS = A.MINUS
N, SEED, STRIKE = 50_000, 20261017, 1.1
# each file's figure number in the Letter
FIGURES = {"fig1_two_views.png": 1, "ed1_testability.png": 2, "ed2_timeline.png": 3, "ed3_temperature.png": 4,
           "fig5_response.png": 5, "ed4_background_growth.png": 6, "ed5_start_year.png": 7,
           "ed6_after_el_nino.png": 8, "ed7_end_year.png": 9, "fig3_separation.png": 10, "ed8_known_2027.png": 11,
           "fig4_sensitivity.png": 12, "fig13_el_nino_losses.png": 13}
# the article's figures that the Letter uses, the article's file name -> the Letter's
ARTICLE = {"extra_up_and_to_the_right.png": "ed1_testability.png", "fig1_temperature.png": "ed3_temperature.png",
           "fig3_background_growth.png": "ed4_background_growth.png", "fig5_after_el_nino.png": "ed6_after_el_nino.png",
           "fig6_end_year.png": "ed7_end_year.png"}
# their labels that are sentences with a colon, reworded; applied in order to every text in those figures
LABELS = [
    (r"^Accuracy will actually be assessed:\na dated forecast of world GDP per\nperson, scored against official data$",
     "A dated forecast of world GDP per\nperson is scored against official data"),
    (r"^Exceptions: volcanic eruptions\n", "Volcanic eruptions\n"),
    (r"^IMF projection:\n", "IMF projection,\n"),
    (r"^No temperature effect:\n(\S+) a year, most\nlikely (\S+) to (\S+)\n\(shaded, 80% range\)$",
     r"No temperature effect,\n\1 a year (80% range\n\2 to \3, shaded)"),
    (r"^No temperature effect: IMF projection\nless the IMF’s average past miss$",
     "No temperature effect (IMF projection\nless the IMF’s average past error)"),
    (r"^Paper’s estimate:\n", "Paper’s estimate,\n"),
    (r"^(2009|2020): ", r"\1 "),
    (r"^If the paper is right: chance of No$", "Chance of No if the paper is right"),
    (r"^If temperature shocks have no effect: chance of Yes$", "Chance of Yes if temperature shocks have no effect"),
    (r"^Best: ", "Highest, "),
    (r"^50% = a coin flip$", "50%, no better than chance"),
]


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / name, dpi=A.DPI, bbox_inches="tight", pad_inches=0.12, facecolor="white")
    plt.close(fig)


def letter(ax, s):
    ax.text(-0.01, 1.02, s, transform=ax.transAxes, fontsize=12, fontweight="bold", color=INK, ha="right", va="bottom")


def minus(v, d=0):
    return f"{v:.{d}f}".replace("-", MINUS)


def growth(sim, d):
    k = AN.mean_horizon(d)
    return sim.null.mu + sim.m0 / k, sim.null.mu + sim.m1 / k


def row(sim, d):
    g0, g1 = growth(sim, d)
    o = sim.oc()
    return {"yes_no_effect": float(np.mean(g0 > STRIKE)), "yes_paper": float(np.mean(g1 > STRIKE)),
            "cutoff": float(AN.growth_equivalent(sim.null.mu, d, o.threshold)), "J": float(o.youden_j),
            "drift": float(sim.null.mu)}


# ------------------------------------------------------------------ Figure 1: the two views
def fig1(res, ctx, prim, scen, shocks, events, nums):
    base, end = 2026, 2031
    yrs_obs = np.arange(2010, 2026)
    T = ctx.noaa
    c, b2, b3 = res["hamilton_fit_primary"]["coef"]
    Tp = {y: np.full(N, float(T.loc[y])) for y in range(2020, 2026)}
    Tp[2026] = np.asarray(prim.inputs["T26"], float) * np.ones(N)
    Tp[2027] = np.asarray(prim.inputs["T27"], float) * np.ones(N)
    for y in range(2028, end + 1):
        Tp[y] = c + b2 * Tp[y - 2] + b3 * Tp[y - 3] + np.asarray(prim.future[y], float)
    fut = np.arange(2026, end + 1)
    tq = {q: np.array([np.quantile(Tp[y], q) for y in fut]) for q in (0.05, 0.1, 0.5, 0.9, 0.95)}
    nums["temperature_median"] = {int(y): round(float(v), 2) for y, v in zip(fut, tq[0.5])}
    nums["temperature_80"] = {int(y): [round(float(a), 2), round(float(b), 2)] for y, a, b in zip(fut, tq[0.1], tq[0.9])}

    wdi = ctx.wdi
    lev = lambda col: scen.loc[fut, col].values / 1000  # noqa: E731
    obs = wdi.loc[yrs_obs].values / 1000
    nums["gdp_2025"] = round(float(wdi.loc[2025]))
    nums["gdp_2031_median"] = {"no_effect": round(float(scen.loc[end, "H0_level_q50"])),
                               "paper": round(float(scen.loc[end, "H1_level_q50"]))}

    fig = plt.figure(figsize=(7.2, 10.0))
    gs = fig.add_gridspec(5, 2, height_ratios=[1.0, 0.95, 2.3, 0.42, 2.7], width_ratios=[3.0, 1.35], hspace=0.12,
                          wspace=0.05)
    gs.update(bottom=0.06)
    axT = fig.add_subplot(gs[0, :])
    axS = fig.add_subplot(gs[1, :], sharex=axT)
    axG = fig.add_subplot(gs[2, :], sharex=axT)
    # temperature strip
    axT.plot(yrs_obs, T.loc[yrs_obs].values, color=TEMP, lw=1.7, marker="o", ms=3.2, zorder=3)
    axT.fill_between(fut[2:], tq[0.1][2:], tq[0.9][2:], color=TEMP, alpha=0.16, linewidth=0)
    axT.plot(np.r_[2025, fut], np.r_[T.loc[2025], tq[0.5]], color=TEMP, lw=1.4, ls=(0, (3, 2)), zorder=3)
    for i, y in enumerate((2026, 2027)):
        axT.errorbar([y], [tq[0.5][i]], yerr=[[tq[0.5][i] - tq[0.05][i]], [tq[0.95][i] - tq[0.5][i]]], fmt="o",
                     ms=4.2, mfc="white", mec=TEMP, ecolor=TEMP, elinewidth=1.2, capsize=2.2, zorder=4)
    axT.set_ylabel("°C above\n1901–2000", fontsize=9)
    axT.set_ylim(0.5, 1.8)
    axT.set_yticks([0.6, 1.0, 1.4])
    axT.text(2010.2, 1.62, "Global temperature (NOAA)", fontsize=9.3, color=TEMP, fontweight="semibold", va="center")
    axT.text(2026.75, tq[0.5][1] + 0.06, "2027\nforecast", fontsize=8.2, color=TEMP, va="bottom", ha="right")
    axT.text(2028.1, 0.93, "simulated,\n80% range", fontsize=8.2, color=TEMP, va="center", ha="left")
    plt.setp(axT.get_xticklabels(), visible=False)
    letter(axT, "a")
    # the shocks, measured with the paper's filter, on the same years
    s = shocks.loc[yrs_obs[0]:2025, "shock"]
    axS.bar(s.index, s.values, width=0.74, color=[INK2 if y >= 2023 else "#b9bcc2" for y in s.index], linewidth=0,
            zorder=2)
    pub = shocks.loc[yrs_obs[0]:, "bk_published_pwt_shock"].dropna()
    axS.plot(pub.index, pub.values, "o", ms=2.6, mfc="white", mec=INK, mew=0.8, zorder=3)
    for yr in (2026, 2027):
        m, sd = events.loc[yr, "shock"], events.loc[yr, "shock_sd"]
        axS.bar([yr], [m], width=0.74, color="#d9dbe0", edgecolor=INK2, linewidth=0.8, zorder=2)
        axS.errorbar([yr], [m], yerr=[[1.645 * sd], [1.645 * sd]], fmt="none", ecolor=INK2, elinewidth=1.1,
                     capsize=2.2, zorder=3)
    axS.axhline(0, color=AXIS, lw=0.9, zorder=1)
    axS.text(2010.2, 0.505, "Global temperature shock (the paper’s filter)", fontsize=9.3, color=TEMP,
             fontweight="semibold", va="center")
    axS.annotate(f"2024, +{s.loc[2024]:.2f} °C", (2024, s.loc[2024]), xytext=(-7, 0), textcoords="offset points",
                 ha="right", va="center", fontsize=8.2, color=INK)
    m27 = events.loc[2027, "shock"]
    axS.text(2027.6, m27, f"2027 estimate,\n+{m27:.2f} °C", fontsize=8.2, color=INK, va="center", ha="left")
    axS.text(2010.2, -0.205, "Open circles, the authors’ published shocks", fontsize=8.0, color=INK2, va="center")
    axS.set_ylim(-0.26, 0.6)
    axS.set_yticks([-0.2, 0.0, 0.2, 0.4])
    axS.yaxis.set_major_formatter(lambda v, _: minus(v, 1))
    axS.set_ylabel("Shock (°C)", fontsize=9)
    plt.setp(axS.get_xticklabels(), visible=False)
    # GDP levels
    axG.plot(yrs_obs, obs, color=INK, lw=1.8, marker="o", ms=3.2, zorder=3)
    for col, key in ((BLUE, "H0"), (ORANGE, "H1")):
        lo, mid, hi = lev(f"{key}_level_q10"), lev(f"{key}_level_q50"), lev(f"{key}_level_q90")
        axG.fill_between(np.r_[2025, fut], np.r_[obs[-1], lo], np.r_[obs[-1], hi], color=col, alpha=0.15, linewidth=0)
        axG.plot(np.r_[2025, fut], np.r_[obs[-1], mid], color=col, lw=2.2, zorder=3)
    g31 = nums["gdp_2031_median"]
    axG.text(end + 0.25, g31["no_effect"] / 1000, f"No temperature\neffect, ${g31['no_effect']:,}", color=BLUE,
             fontsize=9.2, fontweight="semibold", va="center")
    axG.text(end + 0.25, g31["paper"] / 1000 - 0.25, f"Paper’s estimate,\n${g31['paper']:,}", color=ORANGE,
             fontsize=9.2, fontweight="semibold", va="center")
    axG.text(2010.2, 25.4, "World GDP per person (World Bank)", fontsize=9.3, color=INK, fontweight="semibold")
    axG.annotate("2020", (2020, wdi.loc[2020] / 1000), xytext=(0, -14), textcoords="offset points", ha="center",
                 fontsize=8.2, color=INK2)
    axG.set_ylabel("Thousand 2021\ninternational dollars", fontsize=9)
    axG.set_xlim(2009.5, end + 2.9)
    axG.set_xticks([2010, 2015, 2020, 2025, 2031])
    axG.set_ylim(15, 26.2)
    # index and the ladder
    axI = fig.add_subplot(gs[4, 0])
    axL = fig.add_subplot(gs[4, 1], sharey=axI)
    g = res["baseline_primary"]["growth_pp"]
    yrs = np.arange(base, end + 1)
    cum = np.r_[0.0, np.cumsum([g[str(y)] for y in yrs[1:]])]
    idx = lambda dev: 100 * np.exp((cum + dev) / 100)  # noqa: E731
    get = lambda col: scen.loc[yrs, col].fillna(0).values  # noqa: E731
    for col, key in ((BLUE, "H0"), (ORANGE, "H1")):
        axI.fill_between(yrs, idx(get(f"{key}_devb_q10")), idx(get(f"{key}_devb_q90")), color=col, alpha=0.14,
                         linewidth=0)
        axI.plot(yrs, idx(get(f"{key}_devb_mean")), color=col, lw=2.2, marker="o", ms=4, mec="white", mew=1.0, zorder=3)
    cut = 100 * np.exp(STRIKE * (yrs - base) / 100)
    axI.plot(yrs, cut, color=INK, lw=1.4, ls=(0, (4, 3)), zorder=4)
    axI.set_xticks(yrs)
    axI.set_xlim(base - 0.2, end + 0.2)
    axI.set_ylabel(f"World GDP per person\n({base} = 100)", fontsize=9)
    letter(axI, "b")
    g0, g1 = growth(prim, prim.design)
    x = np.linspace(0, 2.6, 261)
    span = end - base
    ylev = 100 * np.exp(x * span / 100)
    axL.plot(100 * np.array([np.mean(g0 > v) for v in x]), ylev, color=BLUE, lw=2.0)
    axL.plot(100 * np.array([np.mean(g1 > v) for v in x]), ylev, color=ORANGE, lw=2.0)
    p0, p1 = float(np.mean(g0 > STRIKE)), float(np.mean(g1 > STRIKE))
    yk = 100 * np.exp(STRIKE * span / 100)
    axL.axhline(yk, color=INK, lw=1.2, ls=(0, (4, 3)))
    axL.plot([100 * p0], [yk], "o", color=BLUE, ms=6, mec="white", mew=1.0, zorder=4)
    axL.plot([100 * p1], [yk], "o", color=ORANGE, ms=6, mec="white", mew=1.0, zorder=4)
    axL.text(100 * p0 - 3, yk - 0.75, f"{p0:.0%}", color=BLUE, ha="right", fontsize=9, fontweight="semibold")
    axL.text(100 * p1 - 3, yk - 0.75, f"{p1:.0%}", color=ORANGE, ha="right", fontsize=9, fontweight="semibold")
    axL.text(52, yk + 0.35, f"Strike, {STRIKE:.1f}% a year", color=INK, ha="center", fontsize=8.4)
    axL.set_xlim(0, 100)
    axL.set_xticks([0, 50, 100])
    axL.set_xlabel("Chance of Yes (%)", fontsize=9)
    plt.setp(axL.get_yticklabels(), visible=False)
    lo = min(idx(get("H1_devb_q10"))) - 0.8
    axI.set_ylim(lo, 100 * np.exp(2.6 * span / 100) + 0.3)
    nums["chance_yes_at_strike"] = {"no_effect": round(p0, 3), "paper": round(p1, 3)}
    save(fig, "fig1_two_views.png")


# ------------------------------------------------------------------ Figure 5: the paper's response
# (until 6 Nov 2026 the shocks were its panel a; they are now Fig. 1a's middle strip)
def fig2(shocks, events, irf, ctx, nums):
    fig, ay = plt.subplots(figsize=(7.0, 3.4))
    s = shocks.loc[1953:2025, "shock"]
    m27 = events.loc[2027, "shock"]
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
    ay.set_ylabel("Change in world GDP\nper person (%)", fontsize=9)
    nums["shock_2024"], nums["shock_2027"] = round(float(s.loc[2024]), 2), round(float(m27), 2)
    nums["irf_trough"] = round(float(irf.theta_pct_per_C.min()), 1)
    save(fig, "fig5_response.png")


# ------------------------------------------------------------------ Figure 10: separation and the condition
# (until 30 Nov 2026 panel a was the central range and panel b the three ranges)
def fig3(res, prim, split, nums):
    base, end, mu, _ = A.design(res)
    fig, (ax, ay) = plt.subplots(2, 1, figsize=(7.0, 6.4), gridspec_kw={"hspace": 0.45, "height_ratios": [1.6, 1.0]})
    g0, g1 = growth(prim, prim.design)
    gc = STRIKE
    lo, hi = np.floor(2 * np.quantile(g1, 0.002)) / 2, np.ceil(2 * np.quantile(g0, 0.998)) / 2
    x = np.linspace(lo, hi, 600)
    k0, k1 = gaussian_kde(g0, bw_method=0.18)(x), gaussian_kde(g1, bw_method=0.18)(x)
    ax.fill_between(x, 0, k1, where=x <= gc, color=ORANGE, alpha=0.22, linewidth=0)
    ax.fill_between(x, 0, k0, where=x > gc, color=BLUE, alpha=0.2, linewidth=0)
    ax.plot(x, k1, color=ORANGE, lw=2.2)
    ax.plot(x, k0, color=BLUE, lw=2.2)
    top = max(k0.max(), k1.max())
    ax.axvline(gc, color=INK, lw=1.4, ls=(0, (4, 3)))
    ax.text(gc + 0.05, top * 1.18, f"{gc:.1f}% a year", ha="left", va="center", fontsize=9, color=INK)
    p1, p0 = float(np.mean(g1 <= gc)), float(np.mean(g0 > gc))
    ax.text(x[np.argmax(k1)] - 0.15, k1.max() * 1.04, f"If the paper is right,\n{p1:.0%} at or below", ha="right",
            va="bottom", color=ORANGE, fontsize=9.2, fontweight="semibold")
    ax.text(x[np.argmax(k0)] + 0.15, k0.max() * 1.0, f"If temperature shocks\nhave no effect, {p0:.0%} above",
            ha="left", va="bottom", color=BLUE, fontsize=9.2, fontweight="semibold")
    ax.set_xlim(lo, hi)
    ax.set_ylim(0, top * 1.32)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.xaxis.set_major_formatter(lambda v, _: minus(v))
    ax.set_xlabel(f"Average growth in world GDP per person, {base}–{end} (% a year)", fontsize=9)
    letter(ax, "a")
    gx = res["gt_condition"]["gt_threshold"]
    side = {r.side: r for r in split.itertuples()}
    rows = [("plain", "Plain contract, no condition", prim, 1.0),
            ("above", f"Conditional contract, 2027\nabove {gx:.2f} °C", side["above"].sim, side["above"].prob_now),
            ("at_or_below", f"2027 at or below {gx:.2f} °C\n(not listed)", side["at_or_below"].sim,
             side["at_or_below"].prob_now)]
    for i, (key, name, sim, chance) in enumerate(rows):
        y0, y1 = growth(sim, prim.design)
        q0, q1 = float(np.mean(y0 > STRIKE)), float(np.mean(y1 > STRIKE))
        ay.plot([100 * q1, 100 * q0], [i, i], color="#d3d5da", lw=2.0, zorder=1)
        ay.plot([100 * q0], [i], "o", color=BLUE, ms=7, mec="white", mew=1.0, zorder=3)
        ay.plot([100 * q1], [i], "o", color=ORANGE, ms=7, mec="white", mew=1.0, zorder=3)
        ay.text(100 * q0 + 3, i, f"{q0:.0%}", va="center", color=BLUE, fontsize=8.8, fontweight="semibold")
        ay.text(100 * q1 - 3, i, f"{q1:.0%}", va="center", ha="right", color=ORANGE, fontsize=8.8,
                fontweight="semibold")
        ay.text(101, i, f"J {q0 - q1:.2f}" + ("" if key == "plain" else f",\n{chance:.0%} likely today"),
                va="center", ha="left", fontsize=8.2, color=INK2)
        nums.setdefault("contracts", {})[key] = {"yes_no_effect": round(q0, 3), "yes_paper": round(q1, 3),
                                                 "J": round(q0 - q1, 3), "chance_today": round(chance, 3)}
    ay.set_yticks(range(3))
    ay.set_yticklabels([r[1] for r in rows], fontsize=9)
    ay.set_ylim(2.6, -0.6)
    ay.set_xlim(0, 100)
    ay.set_xlabel(f"Chance of Yes at {STRIKE:.1f}% a year (%)", fontsize=9)
    ay.grid(axis="y", visible=False)
    ay.tick_params(axis="y", length=0)
    letter(ay, "b")
    nums["plain_no_if_paper"], nums["plain_yes_if_none"] = round(p1, 3), round(p0, 3)
    save(fig, "fig3_separation.png")


# ------------------------------------------------------------------ Figure 12: sensitivity
def sensitivity_rows(ctx, P, res, split, cache):
    gx = res["gt_condition"]["gt_threshold"]
    side = {r.side: r.sim for r in split.itertuples()}
    specs = [
        ("Published design", None, P),
        ("The paper’s estimate", None, None),
        ("Country panel, every country weighted equally (Fig. IV)", "PWT_panel", replace(P, irf="PWT_panel")),
        ("Country panel, weighted by GDP (App. Fig. B.10)", "PWT_panel_gdpw", replace(P, irf="PWT_panel_gdpw")),
        ("Re-estimated with NOAA temperature (App. Fig. B.11)", "PWT_ts_noaa", replace(P, irf="PWT_ts_noaa")),
        ("Re-estimated on World Bank GDP (App. Fig. B.11)", "PWT_ts_wdi", replace(P, irf="PWT_ts_wdi")),
        ("Barro–Ursúa data from 1860, time series", "BU_ts", replace(P, irf="BU_ts")),
        ("Barro–Ursúa country panel", "BU_panel", replace(P, irf="BU_panel")),
        ("Transitory part of each shock only (App. B.4)", "PWT_ts_transitory", replace(P, irf="PWT_ts_transitory")),
        ("Central estimate, no uncertainty", None, replace(P, irf_uncertainty=False)),
        ("Newey–West widths", None, replace(P, irf="PWT_ts_NWscaled")),
        ("Uncertainty widened by half", None, replace(P, irf="PWT_ts_wide")),
        ("Background growth", None, None),
        ("IMF misses not netted in the paper’s world", None, replace(P, h1_background="raw")),
        ("Trend from 1991", None, replace(P, baseline="frozen", calib=(1991, 2019))),
        ("Trend from 2000", None, replace(P, baseline="frozen", calib=(2000, 2019))),
        ("Trend from 2005", None, replace(P, baseline="frozen", calib=(2005, 2019))),
        ("Temperatures", None, None),
        (f"2027 above {gx:.2f} °C (the conditional contract)", "above", "side"),
        (f"2027 at or below {gx:.2f} °C", "at_or_below", "side"),
        ("No shocks after 2027", None, replace(P, future_temps="none")),
        ("Shocks of 2023–27 only", None, replace(P, scope="recent")),
        ("Shocks of 2026–27 only", None, replace(P, scope="incremental")),
        ("The contract", None, None),
        ("Growth from 2027", None, replace(P, base_year=2027)),
        ("End year 2030", None, replace(P, window=(2030, 2030))),
        ("End year 2032", None, replace(P, window=(2032, 2032))),
    ]
    out = []
    for label, key, d in specs:
        if d is None:
            out.append({"label": label, "group": True})
            continue
        if d == "side":
            r = row(side[key], P)
        else:
            r = row(AN.simulate(ctx, d, N, SEED, D0_cache=cache), d)
        r["label"] = label
        out.append(r)
        print(f"  {label}: {r['yes_no_effect']:.2f} {r['yes_paper']:.2f} {r['cutoff']:.2f} {r['J']:.2f}", flush=True)
    return out


def fig4(rows):
    n = len(rows)
    fig, (ax, ay) = plt.subplots(1, 2, figsize=(7.2, 0.27 * n + 1.1), sharey=True,
                                 gridspec_kw={"width_ratios": [1.6, 1.0], "wspace": 0.06})
    for i, r in enumerate(rows):
        if r.get("group"):
            continue
        ref = r["label"] == "Published design"
        ax.plot([100 * r["yes_paper"], 100 * r["yes_no_effect"]], [i, i], color="#d3d5da", lw=1.6, zorder=1)
        ax.plot([100 * r["yes_no_effect"]], [i], "o", color=BLUE, ms=5.4, mec="white", mew=0.8, zorder=3)
        ax.plot([100 * r["yes_paper"]], [i], "o", color=ORANGE, ms=5.4, mec="white", mew=0.8, zorder=3)
        ay.plot([r["cutoff"]], [i], "D", color=INK, ms=4.6, zorder=3)
        ay.text(r["cutoff"] + 0.05, i, f"J {r['J']:.2f}", fontsize=7.6, color=INK2, va="center")
        if ref:
            for a in (ax, ay):
                a.axhspan(i - 0.45, i + 0.45, color="#f1f2f4", zorder=0)
    ax.set_yticks(range(n))
    ax.set_yticklabels([r["label"] if r.get("group") else "   " + r["label"] for r in rows], fontsize=8.2)
    for t, r in zip(ax.get_yticklabels(), rows):
        if r.get("group"):
            t.set_fontweight("semibold")
            t.set_fontsize(8.8)
    ax.set_ylim(n - 0.4, -1.4)
    ax.set_xlim(0, 100)
    ax.set_xlabel(f"Chance of Yes at {STRIKE:.1f}% a year (%)", fontsize=9)
    ax.text(97, -0.95, "No temperature effect", color=BLUE, fontsize=8.4, ha="right", va="center", fontweight="semibold")
    ax.text(3, -0.95, "Paper’s estimate", color=ORANGE, fontsize=8.4, ha="left", va="center", fontweight="semibold")
    ay.set_xlim(0.8, 2.1)
    ay.set_xlabel("Best threshold (% a year)", fontsize=9)
    for a in (ax, ay):
        a.grid(axis="y", visible=False)
        a.tick_params(axis="y", length=0)
    letter(ax, "a")
    letter(ay, "b")
    save(fig, "fig4_sensitivity.png")


def ed_table2(rows):
    lines = ["| Setting | Chance of Yes at 1.1%, no effect | Chance of Yes at 1.1%, paper right | Best threshold, % a year | J |",
             "|----------------------------------------|----------------|----------------|----------------|--------|"]
    for r in rows:
        if r.get("group"):
            lines.append(f"| *{r['label']}* | | | | |")
        else:
            lines.append(f"| {r['label']} | {r['yes_no_effect']:.0%} | {r['yes_paper']:.0%} | {r['cutoff']:.2f} | {r['J']:.2f} |")
    (HERE / "ed_table2.md").write_text("\n".join(lines) + "\n")


# ------------------------------------------------------------------ Figure 7: the start year
def ed5(ctx, P, cache, nums, res):
    rows = []
    for s in range(1991, 2006):
        d = replace(P, baseline="frozen", calib=(s, 2019))
        r = row(AN.simulate(ctx, d, N, SEED, D0_cache=cache), d)
        r["start"] = s
        rows.append(r)
    nums["start_year"] = rows
    s = [r["start"] for r in rows]
    fig, (ax, ay) = plt.subplots(2, 1, figsize=(7.0, 5.4), sharex=True, gridspec_kw={"hspace": 0.12})
    ax.plot(s, [r["cutoff"] for r in rows], color=INK, lw=1.8, marker="o", ms=4)
    imf = res["contract_primary"]["threshold_growth_equivalent_pp"]
    ax.axhline(imf, color=BLUE, lw=1.2, ls=(0, (4, 3)))
    ax.text(1991, imf + 0.03, f"IMF baseline, {imf:.2f}%", color=BLUE, fontsize=8.6, va="bottom")
    ax.set_ylim(0.9, 2.0)
    ax.set_ylabel("Best threshold\n(% a year)", fontsize=9)
    for r in rows[::2]:
        ax.text(r["start"], r["cutoff"] + 0.05, f"J {r['J']:.2f}", fontsize=7.4, color=INK2, ha="center")
    letter(ax, "a")
    ay.plot(s, [100 * r["yes_no_effect"] for r in rows], color=BLUE, lw=2.0, marker="o", ms=4)
    ay.plot(s, [100 * r["yes_paper"] for r in rows], color=ORANGE, lw=2.0, marker="o", ms=4)
    ay.text(1991, 100 * rows[0]["yes_no_effect"] - 10, "No temperature effect", color=BLUE, fontsize=8.6)
    ay.text(1991, 100 * rows[0]["yes_paper"] - 9, "Paper’s estimate", color=ORANGE, fontsize=8.6)
    ay.set_ylim(0, 100)
    ay.set_ylabel(f"Chance of Yes at\n{STRIKE:.1f}% a year (%)", fontsize=9)
    ay.set_xlabel("First year of the average (window ends in 2019)", fontsize=9)
    ay.set_xticks(range(1991, 2006, 2))
    letter(ay, "b")
    save(fig, "ed5_start_year.png")


# ------------------------------------------------------------------ Figure 11: a known 2027 value
def ed8(res, nums):
    gtab = pd.read_csv(ROOT / "outputs/threshold_grid.csv")
    t26 = min(gtab.T2026.unique(), key=lambda v: abs(v - res["provisional"]["T2026"]["mean"]))
    g = gtab[gtab.T2026 == t26]
    gc = res["gt_condition"]
    edge = next(s for s in gc["sides"] if s["side"] == "above")["lower"]
    fig, (ax, ay) = plt.subplots(2, 1, figsize=(7.0, 5.0), sharex=True, gridspec_kw={"hspace": 0.12})
    for a in (ax, ay):
        a.axvspan(edge, 1.85, color="#fbefe8", zorder=0)
    ax.plot(g.T2027, g.threshold_growth_pp, color=INK, lw=1.8, marker="o", ms=3.4)
    ax.set_ylabel("Best threshold\n(% a year)", fontsize=9)
    ax.text(edge + 0.01, float(g.threshold_growth_pp.max()), f"Above {gc['gt_threshold']:.2f} °C, the conditional\n"
            "contract counts", fontsize=8.4, color=INK2, va="top")
    letter(ax, "a")
    ay.plot(g.T2027, g.youden_j, color=INK, lw=1.8, marker="o", ms=3.4)
    ay.set_ylabel("Youden’s J", fontsize=9)
    ay.set_xlabel("NOAA’s 2027 value (°C above 1901–2000), with 2026 at today’s estimate", fontsize=9)
    ay.set_xlim(1.24, 1.81)
    letter(ay, "b")
    nums["known_2027"] = {"T2026": float(t26), "rows": g[["T2027", "threshold_growth_pp", "youden_j"]].round(3).to_dict("records")}
    save(fig, "ed8_known_2027.png")


# ------------------------------------------------------------------ Figure 13: past El Niños under both papers
# (added 8 Dec 2026). Callahan and Mankin's event losses are the files they posted with their code (commit 94ede5e
# of github.com/ccallahan45/CallahanMankin_ENSOEconomics, Data/SummaryData, retrieved 8 Dec 2026; hashes in
# CM_FILES). Each gives a country's GDP per capita relative to a world without
# the El Niño and the La Niña after it, in percent (observed / counterfactual − 1). Summed in Penn World Table GDP
# (2017 dollars, from the paper's replication files) they reproduce Callahan and Mankin's $4.1T and $5.7T.
CM_DIR = ROOT / "data/external/callahan_mankin_2023"
PWT_PANEL = ROOT / "data/external/micc_replication/1_empirics/data/micc_pwt_panel.dta"
CM_EVENTS = {1983: ("1982–83", 5), 1998: ("1997–98", 5), 2016: ("2015–16", 3)}
# Callahan and Mankin's text: losses by year 5 ($T), the 95% interval, and the losses without the La Niña's benefits
CM_PUBLISHED = {1983: (4.1, 2.3, 6.0, 4.4), 1998: (5.7, 2.3, 9.2, 8.0)}
# SHA-256 of each file as retrieved
CM_FILES = {1983: "a2a89c12f321d7fdaeb6c3adf03844c4e9f9eafc90b8e24aacfa8cb0584f230a",
            1998: "faca1b9bac8c8aca13012f39b37f40333ddab37d5f57200c12c23bbcb2e82f30",
            2016: "3c26187c40aebe456828ad61e8bd9db6e442f4170910fc9c909992d935c2c023"}


def el_nino_losses() -> dict:
    """Cumulative change in world income from the El Niño year on (trillions of 2017 dollars, PWT GDP): Callahan and
    Mankin's estimate, and the paper's time-series response applied to the authors' published shocks of the El Niño
    year and the two after it (the years whose El Niño and La Niña Callahan and Mankin remove) or of the El Niño year
    only. The 95% range comes from the paper's bootstrap draws of the response."""
    panel = (pd.read_stata(PWT_PANEL, columns=["country_code", "year", "rgdpna_pwt"])
             .rename(columns={"country_code": "iso"}))
    world = panel.groupby("year")["rgdpna_pwt"].sum(min_count=1) / 1e6
    shocks = pd.read_csv(ROOT / "outputs/shocks.csv").set_index("year")["bk_published_pwt_shock"]
    irf = pd.read_csv(ROOT / "outputs/irf.csv")
    theta = irf[irf.irf == "PWT_ts"].sort_values("h")["theta_pct_per_C"].to_numpy()
    draws = np.load(ROOT / "outputs/irf_draws.npz")["PWT_ts"]
    out = {}
    for t, (name, H) in CM_EVENTS.items():
        f = CM_DIR / f"event_damages_{t}_by_year-country.csv"
        if not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest() != CM_FILES[t]:
            sys.exit(f"{f.relative_to(ROOT)} is missing or differs from the file Callahan and Mankin posted "
                     "(README, step 1)")
        d = pd.read_csv(f).merge(panel, on=["iso", "year"], how="left")
        x = d["gdp_percapita_change_percent"] / 100
        cm = ((d["rgdpna_pwt"] * (1 - 1 / (1 + x))).groupby(d["year"]).sum() / 1e6).loc[t:t + H].cumsum().to_numpy()
        Y = world.loc[t:t + H].to_numpy()

        def paper(years, th):
            th = np.atleast_2d(th)
            L = np.zeros((th.shape[0], H + 1))
            for k in years:
                for h in range(k - t, H + 1):          # year k's shock acts from year k on
                    L[:, h] += th[:, t + h - k] * shocks[k] / 100
            return np.cumsum(Y * (1 - np.exp(-L)), axis=1)   # observed minus counterfactual income, summed

        three = [t, t + 1, t + 2]
        b3, b1 = paper(three, draws), paper([t], draws)
        out[t] = {"name": name, "H": H, "cm": cm, "three": paper(three, theta)[0], "one": paper([t], theta)[0],
                  "lo": np.percentile(b3, 2.5, axis=0), "hi": np.percentile(b3, 97.5, axis=0),
                  "one_95": np.percentile(b1[:, -1], [2.5, 97.5]), "shocks": [float(shocks[k]) for k in three],
                  "world_end": float(Y[-1])}
    for t, (v, *_) in CM_PUBLISHED.items():          # the files must give Callahan and Mankin's published totals
        if abs(out[t]["cm"][-1] + v) > 0.05:
            sys.exit(f"Callahan and Mankin's {t} files sum to {out[t]['cm'][-1]:.2f}, against −{v}")
    return out


def fig13(nums):
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    ev = el_nino_losses()
    fig, axes = plt.subplots(1, 3, figsize=(7.4, 3.3), sharey=True,
                             gridspec_kw={"wspace": 0.08, "width_ratios": [6.3, 6.3, 4.3]})
    for i, (ax, (t, e)) in enumerate(zip(axes, ev.items())):
        h = np.arange(e["H"] + 1)
        ax.axhline(0, color=AXIS, lw=0.9, zorder=1)
        ax.fill_between(h, e["lo"], e["hi"], color=ORANGE, alpha=0.14, linewidth=0, zorder=1)
        ax.plot(h, e["one"], color=ORANGE, lw=1.5, ls=(0, (3, 2)), zorder=2)
        ax.plot(h, e["three"], color=ORANGE, lw=2.0, marker="o", ms=3.8, mec="white", mew=0.8, zorder=3)
        ax.plot(h, e["cm"], color=INK, lw=2.0, marker="s", ms=3.6, mec="white", mew=0.8, zorder=4)
        if t in CM_PUBLISHED:
            v, lo, hi, _ = CM_PUBLISHED[t]
            ax.errorbar([e["H"] + 0.32], [-v], yerr=[[hi - v], [v - lo]], fmt="none", ecolor=INK, elinewidth=1.1,
                        capsize=2.4, zorder=4)
        s = ", ".join(f"{'+' if v > 0 else MINUS}{abs(v):.2f}" for v in e["shocks"])
        ax.text(0.03, 0.97, f"Paper’s shocks, {t}–{t + 2}\n{s} °C", transform=ax.transAxes, fontsize=7.6,
                color=INK2, va="top", ha="left")
        ax.text(0.045, 1.02, f"{e['name']} El Niño", transform=ax.transAxes, fontsize=9.6, fontweight="semibold",
                color=INK, va="bottom", ha="left")
        letter(ax, "abc"[i])
        ax.set_xticks(h)
        ax.set_xlim(-0.35, e["H"] + 0.6)
        ax.set_xlabel(f"Years from {t}", fontsize=8.6)
        ax.tick_params(labelsize=8.4)
    axes[0].set_ylim(-11.8, 5.8)
    axes[0].set_yticks(range(-10, 6, 2))
    axes[0].yaxis.set_major_formatter(lambda v, _: minus(v))
    axes[0].set_ylabel("Cumulative change in world\nincome (trillions of 2017 dollars)", fontsize=8.8)
    handles = [Line2D([], [], color=INK, lw=2.0, marker="s", ms=3.6, mec="white"),
               (Patch(color=ORANGE, alpha=0.14, linewidth=0), Line2D([], [], color=ORANGE, lw=2.0, marker="o", ms=3.8,
                                                                     mec="white")),
               Line2D([], [], color=ORANGE, lw=1.5, ls=(0, (3, 2)))]
    labels = ["Callahan and Mankin, relative to a world without the El Niño and the La Niña after it (bar, their 95% interval)",
              "Paper’s estimates, relative to a world without the shocks of the El Niño year and the two after it (95% range)",
              "Paper’s estimates, relative to a world without only the El Niño year’s shock"]
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.0), ncol=1, frameon=False, fontsize=8.2,
               handlelength=2.6)
    nums["el_nino_losses"] = {str(t): {
        "name": e["name"], "years": e["H"], "cm": round(float(e["cm"][-1]), 2),
        "cm_published": CM_PUBLISHED.get(t), "paper_three": round(float(e["three"][-1]), 2),
        "paper_three_95": [round(float(e["lo"][-1]), 2), round(float(e["hi"][-1]), 2)],
        "paper_one": round(float(e["one"][-1]), 2), "paper_one_95": [round(float(v), 2) for v in e["one_95"]],
        "shocks": [round(v, 3) for v in e["shocks"]], "world_end": round(e["world_end"], 1)} for t, e in ev.items()}
    save(fig, "fig13_el_nino_losses.png")


# ------------------------------------------------------------------ Figures 2, 4, 6, 8 and 9: the article's figures
def article_figures(res, T, djf, shocks):
    """Draw the article's figures that the Letter uses, under the Letter's file names (ARTICLE). Their in-figure
    titles are off, since the legends carry that text, a figure with two titled panels has them lettered a and b,
    and the labels that are sentences with a colon are reworded (LABELS)."""
    from bk_elnino import baseline as B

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
        OUT.mkdir(parents=True, exist_ok=True)
        fig.savefig(OUT / ARTICLE[name], dpi=A.DPI, bbox_inches="tight", pad_inches=0.12, facecolor=fig.get_facecolor())
        plt.close(fig)

    header, save_ = A.header, A.save
    A.header, A.save = (lambda *args, **kwargs: None), keep
    try:
        wdi, _ = A.S.read_wdi_json(ROOT / "data/raw/wdi_gdppc_ppp/WLD_NY.GDP.PCAP.PP.KD.json")
        A.fig_quadrant()
        A.fig_temperature(res, T, djf)
        A.fig_background(res, B.log_growth(wdi))
        A.fig_after_el_nino(res, shocks)
        A.fig_end_year(res)
    finally:
        A.header, A.save = header, save_


def main(only=()):
    OUT.mkdir(parents=True, exist_ok=True)
    if only == ("el_nino_losses",):
        # Fig. 13 needs none of the run's simulations; its numbers are merged into numbers.json
        nums: dict = {}
        fig13(nums)
        old = json.loads((HERE / "numbers.json").read_text())
        (HERE / "numbers.json").write_text(json.dumps(old | nums, indent=1, default=float))
        return
    res, T, djf, shocks, events, irf, scen, draws = A.load()
    ctx = AN.load_context(nboot=4000, seed=123, refresh=False)
    P = AN.primary_design(2031)
    cache: dict = {}
    prim = AN.simulate(ctx, P, N, SEED, D0_cache=cache)
    nums: dict = {"run": res["refreshed_utc"]}
    if only:
        # just the named figures, their numbers merged into numbers.json
        old = json.loads((HERE / "numbers.json").read_text())
        if "fig1" in only:
            fig1(res, ctx, prim, scen, shocks, events, nums)
        if "response" in only:
            fig2(shocks, events, irf, ctx, nums)
        (HERE / "numbers.json").write_text(json.dumps(old | nums, indent=1, default=float))
        return
    fig1(res, ctx, prim, scen, shocks, events, nums)
    fig2(shocks, events, irf, ctx, nums)
    split = AN.conditional_split(ctx, P, n=N, seed=SEED, D0_cache=cache)   # both sides of the GT threshold
    fig3(res, prim, split, nums)
    print("sensitivity rows")
    rows = sensitivity_rows(ctx, P, res, split, cache)
    fig4(rows)
    ed_table2(rows)
    nums["sensitivity"] = [r for r in rows if not r.get("group")]
    ed5(ctx, P, cache, nums, res)
    ed8(res, nums)
    fig13(nums)
    A.save = lambda fig, name: save(fig, "ed2_timeline.png")
    A.fig_timeline(2026, 2031)
    article_figures(res, T, djf, shocks)
    (HERE / "numbers.json").write_text(json.dumps(nums, indent=1, default=float))
    print("\n".join(sorted(str(p.relative_to(ROOT)) for p in OUT.glob("*.png"))))


if __name__ == "__main__":
    main(tuple(sys.argv[1:]))
