"""The background drawn from history (A.WINDOWS, chosen 14 Dec 2026, the design of the Letter revised that day), run
beside the IMF design of run_analysis.py with the same seed and number of paths.

Writes outputs/windows/ only: results.json, horizon_scan.csv, sensitivity_table.csv, stretches.csv,
annual_records.csv, strike_ladder.csv, gt_condition.csv, annual_bands.csv and M_draws.npz. It changes nothing the
published run (run_analysis.py) writes, so the monthly refresh is unaffected until the design switches.

The strike follows the rule Patrick chose on 14 Dec 2026: the best threshold rounded to 0.1.
"""
from __future__ import annotations

import json
import sys
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from bk_elnino import analysis as A  # noqa: E402
from bk_elnino import growth_windows as GW  # noqa: E402
from run_analysis import N_PATHS, SEED, jsonable  # noqa: E402

OUT = ROOT / "outputs" / "windows"


def views(sim, d, x: float) -> dict:
    """Each view's chance of Yes (growth above ``x``), the four outcome rates and J at ``x``."""
    k = A.mean_horizon(d)
    g0, g1 = sim.null.mu + sim.m0 / k, sim.null.mu + sim.m1 / k
    y0, y1 = float((g0 > x).mean()), float((g1 > x).mean())
    return {"strike_pp": x, "p_yes_no_effect": y0, "p_no_no_effect": 1 - y0, "p_yes_paper": y1, "p_no_paper": 1 - y1,
            "youden_j": y0 - y1}


def growth_summary(sim, d) -> dict:
    k = A.mean_horizon(d)
    out = {}
    for lab, m in (("no_effect", sim.m0), ("paper", sim.m1)):
        g = sim.null.mu + m / k
        out[lab] = {"mean": float(g.mean()), **{f"q{round(100 * q):02d}": float(np.quantile(g, q))
                                                for q in (0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95)}}
    return out


def design_row(label: str, sim, d, strike: float) -> dict:
    o = sim.oc()
    gs = growth_summary(sim, d)
    return {"label": label, "baseline_growth_pp": float(sim.null.mu),
            "no_effect_median": gs["no_effect"]["q50"], "no_effect_q10": gs["no_effect"]["q10"],
            "no_effect_q90": gs["no_effect"]["q90"], "paper_median": gs["paper"]["q50"],
            "best_threshold_pp": float(A.growth_equivalent(sim.null.mu, d, o.threshold)), "youden_j": float(o.youden_j),
            "auc": float(o.auc), **{f"{k}_at_strike": v for k, v in views(sim, d, strike).items() if k != "strike_pp"}}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ctx = A.load_context(nboot=4000, seed=123)
    cache: dict = {}
    res: dict = {"note": "the background drawn from history (chosen 14 Dec 2026), beside the published IMF design; "
                         "not yet the published design", "n_paths": N_PATHS, "seed": SEED,
                 "refreshed_utc": pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds"),
                 "vintages": ctx.vintages}

    # ---------------------------------------------------------------- end year, as the rule picks it
    scan = A.horizon_scan(ctx, A.WINDOWS, A.SCAN_END_YEARS, N_PATHS, SEED, D0_cache=cache)
    scan_sm = A.horizon_scan(ctx, replace(A.WINDOWS, bg_smooth=0.5), A.SCAN_END_YEARS, N_PATHS, SEED, D0_cache=cache)
    for col in ("threshold", "growth_bar", "youden_j"):
        scan[f"{col}_smoothed"] = scan_sm[col].values
    scan.to_csv(OUT / "horizon_scan.csv", index=False, float_format="%.4f")
    end = A.select_end_year(scan)
    D = replace(A.WINDOWS, window=(end, end))
    res["design"] = asdict(D)
    res["end_year"] = {"selected": end, "rule": "highest Youden J to two decimals, ties to the earlier year",
                       "scan": scan.to_dict(orient="records")}

    # ---------------------------------------------------------------- the contract
    sim = A.simulate(ctx, D, N_PATHS, SEED, D0_cache=cache)
    oc = sim.oc()
    k = A.mean_horizon(D)
    bar = float(A.growth_equivalent(sim.null.mu, D, oc.threshold))
    strike = round(bar, 1)
    eff_M = A.statistic(sim.effect, sim.years, D.window, D.base_year)
    gap = sim.m1 - sim.m0
    res["contract"] = oc.as_dict() | {
        "baseline_growth_pp": float(sim.null.mu), "best_threshold_pp": bar, "strike_pp": strike,
        "strike_rule": "the best threshold rounded to 0.1 (Patrick, 14 Dec 2026)",
        "growth": growth_summary(sim, D),
        "at_strike": views(sim, D, strike), "at_1.1": views(sim, D, 1.1),
        "at_neighbours": [views(sim, D, round(strike + s, 1)) for s in (-0.2, -0.1, 0.1, 0.2)],
        "future_effect_pts": {"mean": float(eff_M.mean()), "q05": float(np.quantile(eff_M, 0.05)),
                              "q95": float(np.quantile(eff_M, 0.95))},
        "shortfall_pts": {"mean": float(gap.mean()), "q05": float(np.quantile(gap, 0.05)),
                          "q95": float(np.quantile(gap, 0.95))},
        "netting_pts_mean": float((gap - eff_M).mean())}
    np.savez_compressed(OUT / "M_draws.npz", m0=sim.m0.astype(np.float32), m1=sim.m1.astype(np.float32),
                        picks_end=sim.null.picks[:, -1].astype(np.int16))
    A.annual_bands(sim).to_csv(OUT / "annual_bands.csv", float_format="%.4f")
    # ROC curve for the figure: the two views' chances of Yes over thresholds
    xs = np.round(np.arange(-1.0, 4.001, 0.02), 2)
    g0, g1 = sim.null.mu + sim.m0 / k, sim.null.mu + sim.m1 / k
    pd.DataFrame({"threshold_pp": xs, "p_yes_no_effect": [(g0 > x).mean() for x in xs],
                  "p_yes_paper": [(g1 > x).mean() for x in xs]}).to_csv(OUT / "roc.csv", index=False,
                                                                        float_format="%.4f")

    # ---------------------------------------------------------------- the conditional contract (GT 2027 > 1.45 C)
    split = A.conditional_split(ctx, D, A.GT_CONDITION, N_PATHS, SEED, D0_cache=cache)
    sides = []
    for r in split.itertuples():
        sides.append({"side": r.side, "prob_now": r.prob_now, "mean_T2027": r.mean_T2027,
                      "best_threshold_pp": r.growth_bar, "youden_j_best": r.youden_j,
                      **views(r.sim, D, strike)})   # views' youden_j is J at the strike
    pd.DataFrame(sides).to_csv(OUT / "gt_condition.csv", index=False, float_format="%.4f")
    res["gt_condition"] = {"gt_threshold": A.GT_CONDITION, "strike_pp": strike, "sides": sides}

    # ---------------------------------------------------------------- the background and its alternatives
    rec = ctx.growth_records["wdi"]
    st = GW.stretches(rec, end - D.base_year, D.bg_half_life)
    _, Ep = A.paper_effects_on_history(ctx, D, rec.first, rec.last)
    tab = st.table()
    tab["paper_effect_pp"] = [Ep[0][y - rec.first].mean() for y in st.years]
    tab["net_of_paper_pp"] = tab.average_growth_pp - tab.paper_effect_pp
    tab.to_csv(OUT / "stretches.csv", index=False, float_format="%.4f")
    joined = ctx.growth_records["joined"]
    _, Ej = A.paper_effects_on_history(ctx, D, joined.first, joined.last)
    ann = pd.DataFrame({"growth_pp": joined.growth,
                        "weight_h20": GW.recency_weights(joined.growth.index, joined.last, D.bg_half_life),
                        "paper_effect_pp": Ej[0]}, index=joined.growth.index)
    ann["source"] = ["World Bank" if t >= 1991 else "Penn World Table" if t >= 1961 else "Barro-Ursua"
                     for t in ann.index]
    ann.index.name = "year"
    ann.to_csv(OUT / "annual_records.csv", float_format="%.4f")
    res["background"] = {
        "record": rec.source, "half_life": D.bg_half_life, "n_stretches": len(st.weight),
        "weighted_mean_pp": float(st.weight @ st.average),
        "weighted_mean_net_of_paper_pp": float(st.weight @ tab.net_of_paper_pp),
        "effective_n": float(1 / (st.weight ** 2).sum()),
        "smoothing": D.bg_smooth}

    rows = [design_row("Published design (history-drawn background)", sim, D, strike)]
    for label, d in A.background_alternatives(D):
        rows.append(design_row(label, A.simulate(ctx, d, N_PATHS, SEED, D0_cache=cache), d, strike))
    d2 = replace(D, baseline="imf")          # for the record only: the Letter drops the IMF (Patrick, 14 Dec 2026)
    rows.append(design_row("IMF projection with its past misses (published until the switch; not in the Letter)",
                           A.simulate(ctx, d2, N_PATHS, SEED, D0_cache=cache), d2, strike))
    alt = pd.DataFrame(rows)
    alt.to_csv(OUT / "background_alternatives.csv", index=False, float_format="%.4f")
    res["background_alternatives"] = alt.to_dict(orient="records")

    # ---------------------------------------------------------------- the full sensitivity table
    side_sims = {r.side: r.sim for r in split.itertuples()}
    srows = []
    for sp in A.sensitivity_specs(D):
        d = sp["design"] or D
        s = side_sims[sp["bin"]] if sp["bin"] else sim if d is D else A.simulate(ctx, d, N_PATHS, SEED,
                                                                                D0_cache=cache)
        srows.append({"group": sp["group"], **design_row(sp["label"], s, d, strike)})
    sens = pd.DataFrame(srows)
    sens.to_csv(OUT / "sensitivity_table.csv", index=False, float_format="%.4f")
    res["sensitivity_table"] = {"strike_pp": strike, "rows": srows}

    ladder = A.strike_ladder(sim, D, np.round(np.arange(1.0, 2.21, 0.1), 1))
    ladder.to_csv(OUT / "strike_ladder.csv", index=False, float_format="%.4f")
    res["strike_ladder"] = ladder.to_dict(orient="records")

    (OUT / "results.json").write_text(json.dumps(jsonable(res), indent=2))
    c = res["contract"]
    print(f"end year {end}; baseline {c['baseline_growth_pp']:.2f}; best threshold {bar:.3f} -> strike {strike}; "
          f"J {oc.youden_j:.3f}; AUC {oc.auc:.3f}")
    print("at strike", {k2: round(v, 3) for k2, v in c["at_strike"].items()})
    print("at 1.1", {k2: round(v, 3) for k2, v in c["at_1.1"].items()})
    print(scan[["end_year", "growth_bar", "youden_j", "growth_bar_smoothed", "youden_j_smoothed"]].round(3)
          .to_string(index=False))
    print(pd.DataFrame(sides).round(3).to_string(index=False))
    print(alt[["label", "baseline_growth_pp", "no_effect_median", "paper_median", "best_threshold_pp", "youden_j",
               "p_yes_no_effect_at_strike", "p_yes_paper_at_strike"]].round(3).to_string(index=False))
    print(sens[["group", "label", "best_threshold_pp", "youden_j", "p_yes_no_effect_at_strike",
                "p_yes_paper_at_strike"]].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
