"""Write CONTRACT_TERMS.md, MEMO.md and the three listing terms in terms/ from outputs/ (indicative numbers as
of the last run).

    python -I run_analysis.py      # outputs/
    python -I build_docs.py        # CONTRACT_TERMS.md, MEMO.md, terms/*.md

The design text lives here; every number comes from outputs/results.json and its CSV twins,
so the documents can be regenerated when an input changes (for example a new NOAA value or IMF
vintage).
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "outputs"
sys.path.insert(0, str(ROOT))
from bk_elnino import objections as OB  # noqa: E402


def m(x: float, d: int = 1) -> str:
    """Fixed decimals with a typographic minus (no "−0.0")."""
    x = 0.0 if round(x, d) == 0 else x
    return f"{x:.{d}f}".replace("-", "−")


def sg(x: float, d: int = 2) -> str:
    if round(x, d) == 0:
        return f"{0:.{d}f}"
    return f"{x:+.{d}f}".replace("-", "−")


def op(x: float, d: int = 6) -> str:
    """Signed term inside a formula: '+ 0.36' / '− 0.38'."""
    return ("+ " if x >= 0 else "− ") + f"{abs(x):.{d}f}"


WORDS = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine"}


def pc(p: float) -> str:
    return f"{100 * p:.0f}%"


def and_list(items: list[str]) -> str:
    """'a, b and c'."""
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def table(header: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


class R:
    """Named access to the numbers both documents use."""

    def __init__(self):
        r = json.loads((OUT / "results.json").read_text())
        self.r = r
        d = r["design_primary"]
        self.base, self.end = d["base_year"], d["window"][1]
        self.span = self.end - self.base
        self.settle = self.end + 1                                     # 1 October, ~3 months after the first estimate
        self.wdi = json.loads((OUT / "wdi_revisions.json").read_text())["summary"]   # from wdi_revisions.py
        self.c = r["contract_primary"]
        self.bins = r["conditional_contracts"]["bins"]                 # the three ranges, until 30 Nov 2026
        self.gtc = r["gt_condition"]                                   # the one conditional contract since then
        self.ladder = pd.DataFrame(r["conditional_contracts"]["ladder"])
        self.scan = pd.DataFrame(r["end_year"]["scan"]).set_index("end_year")
        self.sel = self.scan.loc[self.end]
        self.ru = int(self.scan.youden_j.drop(self.end).idxmax())      # runner-up end year
        self.peak = int(self.scan.mean_shift.idxmin())                 # where the predicted gap is largest
        self.pck = r["paper_checks"]
        self.bl = r["baseline_primary"]
        self.err = self.bl["errors"]
        self.stand_in = self.err["source"].startswith("stand-in")
        self.miss_c = r.get("imf_miss_if_centred", {})
        self.ft = r["future_temperatures"]
        self.contrib = r["effect_contributions_to_M"]
        self.prov = r["provisional"]
        self.ham = r["hamilton_fit_primary"]
        self.innov = r["innovation_filter"]["PWT"]["coef"]
        self.theta = r["irf_primary"]["theta"]
        self.var = pd.DataFrame(r["contract_variants"]).set_index("variant")
        self.ev = {e["year"]: e for e in r["event_shocks"]}
        self.hind = r["hindcast_2023_2025"]
        self.frozen = r["frozen_drift_reference"]
        self.vint = r["vintages"]
        self.val = r["validation"]
        self.scope = self.c["p_no_at_primary_c_by_scope"]
        self.shocks = pd.read_csv(OUT / "shocks.csv").set_index("year")
        self.bands = pd.read_csv(OUT / "scenario_annual.csv").set_index("year")
        imf = json.loads((ROOT / "data/raw/imf/NGDP_RPCH.json").read_text())
        self.imf_g = {int(k): float(v) for k, v in imf["values"]["NGDP_RPCH"]["WEOWORLD"].items()}
        self.refreshed = r.get("refreshed_utc", "")[:10]

    def v(self, name: str) -> pd.Series:
        return self.var.loc[name]

    def bin(self, name: str) -> dict:
        return next(b for b in self.bins if b["bin"] == name)

    def side(self, name: str) -> dict:
        """'above' (the conditional contract: NOAA's 2027 value greater than the GT threshold) or 'at_or_below'."""
        return next(b for b in self.gtc["sides"] if b["side"] == name)


def spread_text(x: R) -> str:
    """How the spread of background growth is built, including the IMF's average miss."""
    e = x.err
    if x.stand_in:
        return (f"**A placeholder is in use.** Until the IMF's historical forecast file is added, the spread uses the "
                f"errors of a 20-year trend forecast of WDI world GDP per capita (constant USD, {e['n_forecasts']} "
                f"forecasts made 1980–2013). Over {x.base + 1}–{x.end} these misses have sd "
                f"{e['sum_over_statistic_sd']:.1f} points and mean {sg(e['sum_over_statistic_mean'], 1)}.")
    return (f"The errors are those of the October World Economic Outlooks of {e['first_vintage']}–{e['last_vintage']} "
            f"({e['n_forecasts']} forecasts, IMF Historical WEO Forecasts Database), measured against the October 2026 "
            f"WEO's estimates of what happened. Years past the IMF's {WORDS.get(e['max_lead'], e['max_lead'])}-year "
            f"horizon are drawn independently from its {WORDS.get(e['max_lead'], e['max_lead'])}-year-ahead errors "
            "(misses in neighbouring years are close to uncorrelated). **The IMF's average miss is kept.** Over "
            f"{WORDS.get(x.span, x.span)}-year windows like {x.base + 1}–{x.end}, world growth came in "
            f"{m(abs(e['sum_over_statistic_mean']))} points in total below the IMF's forecast on average (sd "
            f"{e['sum_over_statistic_sd']:.1f}), or about {m(abs(e['sum_over_statistic_mean']) / x.span)} a year. It "
            f"came in below the forecast in {e['n_below_forecast']} of {e['n_forecasts']} windows. "
            f"With no temperature effect, growth is therefore expected to average {x.c['h0_growth_mean_pp']:.2f}% a "
            f"year, against the IMF's {x.bl['window_mean_pp']:.2f}%. "
            "In the paper's world the background leaves out the part of "
            f"those misses that the paper's own estimates put down to temperature shocks "
            f"({m(abs(x.pck['imf_windows']['paper_part_mean']))} of the {m(abs(x.pck['imf_windows']['miss_mean']))} "
            "points on average), because its climate damage enters through the shocks since 2015 instead.")


def runner_up(x: R) -> str:
    j0, j1 = x.sel["youden_j"], x.scan.loc[x.ru, "youden_j"]
    if round(j0, 2) == round(j1, 2):
        return f"{x.ru} ties at two decimals (J {j1:.3f} against {j0:.3f}), and the rule takes the earlier year."
    return f"{x.ru} comes next (J {j1:.2f} against {j0:.2f})."


def objection_lines(x: R) -> list[str]:
    return [f"- **{o['objection']}** *({o['side']}; {o['status']})* {o['answer']}" for o in OB.build(x.r)]


def question(x: R, strike: float) -> str:
    return (f"Will world real GDP per person grow by more than **{strike:.1f}%** a year, on average, "
            f"from {x.base} to {x.end}?")


def scan_table(x: R, years=None) -> str:
    years = years or [y for y in x.scan.index if y <= 2035]
    rows = [[f"**{y}**" if y == x.end else y, f"{x.scan.loc[y, 'youden_j']:.2f}", m(x.scan.loc[y, "mean_shift"]),
             f"{x.scan.loc[y, 'sd_h0']:.1f}", f"{x.scan.loc[y, 'growth_bar']:.2f}"] for y in years]
    return table(["End year", "J", "Paper's predicted shortfall (points)", "Spread of background growth (sd, points)",
                  "Cutoff (%/yr)"], rows)


def cond_table(x: R) -> str:
    """The conditional contract, the side that does not list and all 2027 outcomes, at the one listed strike."""
    s, gx, rows = flagship_strike(x), cond_x(x), []
    for name, lab in (("above", f"Greater than {gx:.2f} °C (listed)"),
                      ("at_or_below", f"{gx:.2f} °C or lower (not listed)")):
        b, (p0, p1) = x.side(name), chances_at(x, name, s)
        rows.append([lab, pc(b["prob_now"]), m(b["mean_shift"]), f"{b['growth_bar']:.2f}", pc(p0), pc(p1),
                     f"{p0 - p1:.2f}"])
    c, (p0, p1) = x.c, chances_at(x, "none", s)
    rows.append(["No condition (the plain contract)", "100%", m(c["shortfall_mean"]),
                 f"{c['threshold_growth_equivalent_pp']:.2f}", pc(p0), pc(p1), f"{p0 - p1:.2f}"])
    return table(["Condition on NOAA's 2027 value", "Chance today", f"Predicted shortfall {x.base}–{x.end} (points)",
                  "Cutoff (%/yr)", f"P(Yes) at {s:.1f}% if no effect", f"P(Yes) at {s:.1f}% if paper right",
                  f"J at {s:.1f}%"], rows)


def ladder_table(x: R, first: str = "Strike") -> str:
    L, s0, gx, rows = x.ladder, flagship_strike(x), cond_x(x), []
    cols = (("none", "No condition: P(Yes) no effect / paper"), ("above", f"Greater than {gx:.2f} °C"),
            ("at_or_below", f"{gx:.2f} °C or lower (not listed)"))
    for s in sorted(L[L.condition == "above"].strike_pct_yr.unique()):
        mark = "**" if abs(s0 - s) < 1e-9 else ""
        row = [f"{mark}{s:.1f}%{mark}"]
        for name, _ in cols:
            q = L[L.condition.str.startswith(name) & (L.strike_pct_yr.round(2) == round(s, 2))].iloc[0]
            row.append(f"{mark}{pc(q.p_yes_no_effect)} / {pc(q.p_yes_paper)}{mark}")
        rows.append(row)
    return table([first, *[lab for _, lab in cols]], rows)


def contrib_rows(x: R) -> list[list]:
    labs = [("2015-2022", "2015–2022"), ("2023-2025", "2023–2025"), ("2026-2027", "2026–2027 (El Niño)"),
            ("2028+ (simulated)", f"2028–{x.end} (simulated, cooler years after the El Niño)")]
    rows = [[lab, sg(x.contrib[k], 1)] for k, lab in labs]
    rows.append(["**Total**", f"**{sg(x.contrib['total'], 1)}**"])
    return rows


# ---------------------------------------------------------------------------------------------- terms

def terms(x: R) -> str:
    c, s, gx, up = x.c, flagship_strike(x), cond_x(x), x.side("above")
    b0, b1, b2 = x.bin("cool"), x.bin("central"), x.bin("warm")      # quoted by the 30 Oct changelog
    t24 = float(x.shocks.loc[2024, "noaa_T"])
    imf_years = [y for y in range(x.base + 1, 2032) if y in x.imf_g]
    stand = " " + spread_text(x)
    q_h0 = (x.sel["growth_h0_q10"], x.sel["growth_h0_q90"])
    raw = x.v("composition: raw shocks (handoff formula)")
    lines = [
        "# Draft contract specification for world GDP per capita after the 2023–27 global temperature shocks",
        "",
        f"*This is a **draft for comment**, refreshed {x.refreshed}. The contracts were redesigned on 30 Oct 2026, and "
        "on 4 Nov 2026 their conditioning event moved to ForecastEx's Global Temperature contract (see the changes at "
        "the end).*",
        "",
        "- One **conditional contract** is proposed to list right after NOAA publishes its **2026 annual value "
        f"(expected mid-January 2027)**. Its question counts only if ForecastEx's Global Temperature contract for 2027 "
        f"at {gx:.2f} °C resolves Yes, that is, if NOAA's 2027 global temperature is greater than {gx:.2f} °C.",
        "- The **plain contract** asks the same question at the same strike with no temperature condition and lists at "
        "the same time. Its terms are in `terms/plain_ladder_terms.md`.",
        "- When NOAA publishes its **2027** annual value (expected mid-January 2028), conditional positions convert into "
        f"the plain contract at the same cost basis if 2027 is greater than {gx:.2f} °C, and are refunded at cost if "
        "not; fees are not refunded. This follows ForecastEx's conditional contracts.",
        "- Every number below is **indicative** and refreshes monthly until the terms freeze at the refresh that follows "
        "NOAA's 2026 annual value.",
    ]
    if x.stand_in:
        lines.append("- **A placeholder is in use.** The spread of background growth is a labelled stand-in until the IMF's "
                     "historical forecast file is added (term 6).")
    lines += [
        "",
        "## The contracts",
        "",
        table(["Contract", "Condition on NOAA's 2027 global temperature", "Chance today", "Question",
               "P(Yes) if temperature shocks have no effect", "P(Yes) if the paper is right"],
              [[f"Plain ({CODE})", "None", "100%", question(x, s), *map(pc, chances_at(x, "none", s))],
               [f"Conditional ({CODE_T})", f"Greater than {gx:.2f} °C", pc(up["prob_now"]), question(x, s),
                *map(pc, chances_at(x, "above", s))]]),
        "",
        "- **Yes** means growth is above the strike, so the temperature shocks had no large effect.",
        "- **No** means growth is at or below the strike, as Bilal and Känzig (QJE 2026) predict.",
        "- A Yes contract pays $1 if the question resolves Yes; a No contract pays $1 if it resolves No. Participants "
        "take a financial position on either side, rewarded only for accuracy.",
        f"- Both contracts list the one strike, {s:.1f}% a year (term 9). The probabilities come from 50,000 "
        "simulated worlds of each kind (term 8).",
        f"- With no temperature effect, 2027's temperature does not matter, so both contracts have the same chance of "
        f"Yes. If the paper is right, the chance is {pc(chances_at(x, 'above', s)[1])} when 2027 is greater than "
        f"{gx:.2f} °C and {pc(chances_at(x, 'at_or_below', s)[1])} when it is not. The prices of the two contracts and "
        f"GT together give the market's chance of Yes on each side of {gx:.2f} °C (term 1).",
        "",
        "## Timeline",
        "",
        table(["When", "What happens"], [
            ["Now to mid-Jan 2027", "Proposal circulates for comment. Indicative numbers refresh monthly, after NOAA's "
                                    "monthly release."],
            ["~Mid-Jan 2027", "NOAA publishes its 2026 annual value. At the final refresh the end year, condition, "
                              "strike, IMF forecast and code are frozen and archived."],
            ["Right after", "**The plain and conditional contracts list.**"],
            ["~Mar 2027", "NOAA publishes the winter (DJF) El Niño strength. Market prices can move on it, and the "
                          "terms stay fixed."],
            ["~Mid-Jan 2028", f"NOAA publishes its 2027 annual value, and ForecastEx's GT 2027 contracts resolve on it "
                              f"(listed for {gt_when(2027)}). **If 2027 is greater than {gx:.2f} °C the conditional "
                              "positions convert into the plain contract; if not, they are refunded at cost.**"],
            [f"Mid-{x.end + 1}", f"World Bank publishes the first {x.end} figure."],
            [f"**1 Oct {x.settle}**", "**Resolve and settle** on the WDI version of that date, about three months after "
                                      "the first release."],
        ]),
        "",
        "## Proposed terms",
        "",
        "Each term is open for comment until the freeze.",
        "",
        "### 1. Conditioning event",
        f"- The conditioning event is the resolution of ForecastEx's Global Temperature contract (GT) for 2027 at "
        f"{gx:.2f} °C. The condition is met if that contract resolves Yes, meaning NOAA's 2027 value is greater than "
        f"{gx:.2f} °C ({up['condition'].replace(' C', ' °C')}, since NOAA publishes two decimals). ForecastEx's live "
        "conditional contracts (ZFFCP, ZSHNORUSGP, ZUNRUSR, ZSENMUSR, ZSENMFES) each condition on one listed contract "
        "in the same way, so the condition takes GT's own question.",
        "- GT resolves on NOAA's 2027 global temperature, the January–December mean of global land and ocean surface "
        "temperature (NOAAGlobalTemp) in NOAA's annual global climate report. It is in °C relative to the 1901–2000 "
        f"average, as first published to two decimals ({GT_TERMS}). For scale, the 2024 record is {t24:.2f} °C.",
        f"- {gx:.2f} °C is a listed GT 2027 strike near the middle of the public forecasts of 2027, about 1.44 °C on "
        "NOAA's scale (Carbon Brief, November 2026, converted). This analysis's own forecast puts the chance that "
        f"2027 clears it at {pc(up['prob_now'])}. That forecast is the filter's expectation for 2027 "
        f"({x.ev[2027]['filter_expectation']:.2f} °C) plus an ENSO-regression forecast of the 2027 shock "
        f"({sg(x.prov['s2027_regression_forecast'][0])} ± {x.prov['s2027_regression_forecast'][1]:.2f} °C), with winter "
        f"(DJF) RONI assumed ~N({x.prov['roni_djf_2027_assumption'][0]}, {x.prov['roni_djf_2027_assumption'][1]}). "
        "The threshold freezes with the other terms.",
        f"- The other side, 2027 at or below {gx:.2f} °C, does not list. Its chance of Yes can be read from the prices "
        "of the plain contract, the conditional contract and GT. The plain contract's chance is the average of the two "
        "sides' chances, weighted by GT's chance of each side.",
        f"- ForecastEx lists GT 2027 to resolve at 10:00 AM CT on {gt_when(2027)}, with a strike at {gx:.2f}. If NOAA "
        "is late, the GT resolution and the conversion wait for it. No other dataset stands in. NASA's GISTEMP takes "
        "its land and ocean data from NOAA and was delayed with it in 2019.",
        "",
        "### 2. Settlement event",
        f"- The settlement event is world GDP per capita growth from {x.base} to {x.end}, measured with World Bank WDI "
        "`NY.GDP.PCAP.PP.KD` (GDP per capita, PPP, constant 2021 international $) for country `WLD`.",
        series_reason(x),
        f"- **Growth = 100 × ln(y{x.end} / y{x.base}) / {x.span}**, with both levels from the single resolution-date "
        "version, so PPP rebasings and level revisions cancel. Growth is used unrounded, and the contract "
        "resolves **Yes if growth is strictly greater than the strike.**",
        f"- This is average log growth. At these rates it is within 0.03 points of the compound annual rate.",
        f"- {x.base} is the last full year before listing, so none of the growth being measured ({x.base + 1}–{x.end}) "
        "is known when the contracts list.",
        "",
        "### 3. End year",
        f"- The end year is {x.end}, chosen by a fixed rule. Among end years 2028–2037, the rule picks the one with the "
        "highest Youden J between simulated \"no effect\" and \"paper right\" outcomes, to two decimals. A tie goes to "
        "the earlier year.",
        "  - J = P(resolves No | paper right) + P(resolves Yes | no effect) − 1. It rewards a contract that resolves in "
        "line with whichever view is true, and favours neither side.",
        "  - The rule uses only the paper's published response, the IMF projection and its error record, and "
        "temperature forecasts, all available before listing. It uses no GDP data after 2025.",
        "",
        scan_table(x),
        "",
        f"- Separation peaks at {x.end}. The paper's response deepens for six years after a shock, so the predicted gap "
        f"grows through {x.peak}. After {x.peak} the 2023–24 shocks start to recover in the paper's response. "
        "Uncertainty about background growth grows with every added year.",
        f"- {runner_up(x)} The end year freezes with the other terms.",
        "",
        "### 4. Shock definition",
        f"- `s_t = T_t − ({x.ham['coef'][0]:.6f} + {x.ham['coef'][1]:.6f}·T_(t−2) + {x.ham['coef'][2]:.6f}·T_(t−3))`.",
        f"  - These are the Hamilton h=2, p=2 coefficients fitted on NOAA over the paper's own window (dependent years "
        f"{x.ham['fit_years'][0]}–{x.ham['fit_years'][1]}, data from 1950; paper footnote 2), on the annual series "
        "archived on 17 Oct 2026. The coefficients are frozen, so the 2023–27 warmth is measured out of sample, against a "
        "trend fitted without it.",
        f"  - Refitting through 2025 would shrink each 2023–27 shock by about 0.04–0.05 °C (gap "
        f"{m(abs(x.v('filter: refit through 2025 (until 30 Oct 2026)').mean_shift))} points, J "
        f"{x.v('filter: refit through 2025 (until 30 Oct 2026)').youden_j:.2f}).",
        f"- The **innovations** are `u_t = s_t − ({x.innov[0]:.6f} {op(x.innov[1])}·s_(t−1) {op(x.innov[2])}·s_(t−2))`.",
        "  - This matches how the paper's regression defines its response and avoids double counting back-to-back warm "
        "years.",
        f"  - The alternative, raw shocks, gives a predicted shortfall of {m(raw.mean_shift)} points (J {raw.youden_j:.2f}).",
        "",
        "### 5. The paper's prediction",
        "- The prediction uses the frozen Bilal–Känzig time-series local projection of log world real GDP per capita, "
        "PWT sample 1960–2019 (paper Fig. III), in 100×log points per 1 °C shock.",
        "  - For h = 0…10 the response is `" + ", ".join(m(t, 4) for t in x.theta) + "`.",
        "- Beyond h=10 the response is held at its h=10 value. Its uncertainty comes from the archived 4,000 "
        "wild-bootstrap draws (seed 123).",
        f"- The **shocks that count** are all shocks since 2015 whose effects change after {x.base}, plus simulated "
        f"shocks for 2028–{x.end} (term 7). The table gives the contribution of each period's shocks to the predicted "
        f"{x.base}–{x.end} shortfall at the point estimate, with central temperatures.",
        "",
        table(["Shocks", "Points"], contrib_rows(x)),
        "",
        f"- These shocks lower {x.base}–{x.end} growth by {m(abs(c['h1_effect_mean']))} points (90% range "
        f"{m(c['h1_effect_q05'])} to {m(c['h1_effect_q95'])}; response and temperature uncertainty). In the paper's "
        f"world the background is also {m(c['background_netting_pts'])} points better than the IMF's raw record "
        f"(term 6), so the two worlds differ by **{m(abs(c['shortfall_mean']))} points** on average.",
        "",
        "### 6. No-effect baseline",
        "- The no-effect baseline is the IMF projection in the October 2026 World Economic Outlook (DataMapper, "
        "retrieved 17 Oct 2026). It puts world real GDP growth at "
        + and_list([f"{x.imf_g[y]:.1f}% in {y}" for y in imf_years]) + ". World population comes from the same release.",
        f"- Per-capita growth = 100·ln(1 + g/100) − 100·Δln(population), plus the {x.bl['gap_years'][0]}–"
        f"{x.bl['gap_years'][1]} mean gap between WDI and IMF-implied per-capita growth ({sg(x.bl['wdi_gap_pp'])} points, "
        f"correlation {x.bl['gap_corr']:.2f}).",
        "- Baseline per-capita growth is "
        + and_list([f"{x.bl['growth_pp'][str(y)]:.2f}% in {y}" for y in range(x.base + 1, x.end + 1)])
        + f", a **mean of {x.bl['window_mean_pp']:.2f}% a year** (the 2000–2019 average was {x.frozen['mu_pp']:.2f}%). "
        "Beyond 2031 the 2031 rate is held.",
        "- The baseline stays frozen at the October 2026 WEO, because the January 2027 WEO Update usually appears "
        "after mid-January and projects only two years.",
        "- The **spread** comes from the IMF's own historical forecast errors for world real GDP growth by years ahead. "
        "They are resampled as whole forecast paths so that multi-year misses (recessions, slowdowns) keep their "
        f"persistence, then smoothed so the distribution is continuous.{stand}",
        f"- With no temperature effect, average growth {x.base}–{x.end} has a 10–90% range of {q_h0[0]:.1f}% to "
        f"{q_h0[1]:.1f}% a year. This spread is the largest uncertainty in the contract, larger than the uncertainty in "
        "the temperature record.",
        "",
        "### 7. Temperatures after 2027",
        "- These temperatures are simulated and form part of the paper's prediction.",
        "- Strong El Niños are usually followed by cooler years. After a strong El Niño winter (RONI ≥ 1.5, true in "
        "virtually every simulated 2027), each simulated path replays the winters that followed one of the seven strong "
        "El Niños since 1950 (1958, 1966, 1973, 1983, 1992, 1998, 2016). Otherwise winter RONI follows an AR(2).",
        "- Each year's shock is the ENSO regression's prediction plus a resampled residual; volcanic years stay in the "
        "residual pool.",
        "- The mean simulated shocks are " + and_list([f"{sg(float(v))} °C in {y}" for y, v in
                                                        list(x.ft["shock_mean_by_year"].items())[:3]]) + ".",
        "- They are measured with the same frozen filter (term 4). That filter was fitted before the 2023–24 jump, so "
        "it still counts a lasting warmer level as positive shocks, as the paper's method would. This partly or fully "
        "offsets the cooling that usually follows a strong El Niño.",
        f"- Under the paper's estimate, the simulated years change {x.base}–{x.end} growth by "
        f"{sg(x.ft['effect_on_M_mean'], 2)} points (90% range {sg(x.ft['effect_on_M_q05'], 1)} to "
        f"{sg(x.ft['effect_on_M_q95'], 1)}). Without them the cutoff would be {x.ft['cutoff_without_pp']:.2f}% a year "
        f"and J {x.ft['youden_j_without']:.2f}.",
        f"- The strike is fixed in advance, so actual 2028–{x.end} temperatures do not change it.",
        "",
        "### 8. Strike",
        "- Each side of the condition has 50,000 simulated worlds with no temperature effect and 50,000 with the "
        "paper's effect (common random numbers, seed 20261017). NOAA's 2027 value is drawn from the forecast on that "
        "side of the threshold.",
        "- The cutoff on each side is the growth rate that maximises J (tolerance 0.0025). Both contracts list the one "
        f"strike, {s:.1f}% a year (term 9), so the table gives the chances and J at that strike.",
        "",
        cond_table(x),
        "",
        f"- A warmer 2027 means a bigger predicted shortfall, so the condition above {gx:.2f} °C has a lower cutoff and "
        "more power than the plain contract.",
        "",
        "### 9. One strike",
        f"- The plain and conditional contracts list one strike, {s:.1f}% a year, the cutoff over all 2027 outcomes "
        f"({c['threshold_growth_equivalent_pp']:.2f}% a year) rounded to 0.1 point. One strike keeps all trading on "
        "one question, lets the two prices be compared directly and gives every conditional position one plain "
        f"contract to convert into. The cutoff within the condition is {up['growth_bar']:.2f}% a year"
        + (f", which also rounds to {s:.1f}%." if round(up["growth_bar"], 1) == s else "."),
        "- The table gives P(Yes) at other growth rates for reference, with the listed strike in bold. Only the listed "
        "strike trades. Each cell gives P(Yes) if temperature shocks have no effect / if the paper is right. With no "
        "effect, 2027's temperature does not matter, so the first number is the same in every column.",
        "",
        ladder_table(x, "Growth rate"),
        "",
        "### 10. Conversion and refunds",
        "- When GT 2027 resolves on NOAA's 2027 annual value, conditional positions convert into the plain contract at "
        f"the same strike and cost basis if 2027 is greater than {gx:.2f} °C.",
        "- If it is not, conditional positions are refunded at cost; fees are not refunded.",
        "- The cutoff for the realised 2026 and 2027 values comes from "
        "`python -I run_analysis.py --lock <T2026> <T2027>` on the archived data (`outputs/threshold_grid.csv` shows "
        "how it moves).",
        "",
        "### 11. Resolution and settlement",
        f"- **1 Oct {x.settle}.** Retrieve the WDI series once, archive the response and its `lastupdated` field, and "
        "compute growth with the archived code.",
        f"- If {x.base} or {x.end} is missing from that version, read the series again at the same time on the first "
        "business day of each following month, and resolve on the first version that has both years.",
        "- If the indicator is discontinued, ForecastEx resolves the contracts under its event review (Rule 415).",
        "",
        "### 12. Acknowledged limits",
        f"- One outcome cannot confirm or refute the paper. A global recession year can move "
        f"{WORDS.get(x.span, x.span)}-year growth by "
        "several points; 2020 alone was −3.9%.",
        f"- Under the paper's estimate, GDP per capita still grows (about {c['h1_growth_mean_pp']:.1f}% a year, against "
        f"{c['h0_growth_mean_pp']:.1f}% with no effect). The test is the shortfall against the baseline.",
        f"- The 2024 shock ({sg(x.ev[2024]['shock'])} °C with NOAA) already exceeds the largest in the filter's "
        f"sample ({sg(x.pck['largest_in_sample_shock']['value'])} °C, {x.pck['largest_in_sample_shock']['year']}), so "
        "the test relies on the paper's linear scaling.",
        "- The contract tests the paper's response to the whole 2023–27 warm sequence. If only the 2026–27 "
        f"shocks mattered, the unconditional contract would resolve No only "
        f"{pc(x.scope['scope: 2026-27 El Nino only'])} of the time.",
        "- The response was estimated with Berkeley Earth shocks and is applied to NOAA shocks; the two track each other "
        f"closely (corr {x.val['noaa_p2_vs_authors_pwt_shock']['corr']:.3f}, 1960–2019).",
    ]
    if x.stand_in:
        lines.append("- The spread of background growth is a stand-in until the IMF's historical forecast file is added.")
    lines += [
        "",
        "### 13. Objections we expect",
        "Each entry gives who would raise it, the answer, and whether the design addresses it or it stays a caveat.",
        "",
        *objection_lines(x),
        "",
        "### Open questions for comment",
        f"- Should the GT threshold sit higher? {cond_x(x):.2f} °C is near the middle of the public 2027 forecasts, "
        "and a higher one would give a sharper test that is met less often.",
        "",
        "## Changes on 30 Oct 2026",
        "- Three conditional contracts on NOAA's 2027 value replace a single contract whose cutoff was to be computed "
        "from the final 2027 value on 1 March 2028.",
        f"- Growth is now measured from 2026 instead of 2027, because the contracts list right after NOAA's 2026 "
        f"value, before any 2027 growth is known. J is {x.c['youden_j']:.2f}, against "
        f"{x.v('statistic: growth 2027-' + str(x.end) + ' (draft until 30 Oct 2026)').youden_j:.2f} from 2027.",
        f"- The end year ({x.end}) is chosen by a fixed rule, explained in term 3.",
        f"- The no-effect baseline is the IMF projection. The previous frozen 2000–2019 drift "
        f"({x.frozen['mu_pp']:.2f}%/yr) is kept as a sensitivity (J "
        f"{x.v('baseline: frozen 2000-2019 drift (until 30 Oct 2026)').youden_j:.2f}).",
        f"- Simulated temperatures after 2027 enter the paper's prediction; they change the gap by "
        f"{sg(x.ft['effect_on_M_mean'], 2)} points (J {x.ft['youden_j_without']:.2f} without them).",
        *([f"- The spread of background growth comes from the IMF's own forecast record (October WEOs "
           f"{x.err['first_vintage']}–{x.err['last_vintage']}), which replaced a stand-in. It keeps the IMF's average "
           "miss, so the no-effect expectation is below the IMF's projection."] if not x.stand_in else []),
        "- The design was checked against the paper and its online appendix. The temperature-shock filter is now "
        "fitted on the paper's own window (data 1950–2022) and frozen, so the 2023–27 warmth is measured out of "
        "sample. In the paper's world the background leaves out the part of the IMF's past misses that the paper puts "
        f"down to temperature shocks ({m(abs(x.pck['imf_windows']['paper_part_mean']))} points). Simulated post-2027 "
        "temperatures are measured with the same filter. Term 13 lists the objections these changes answer.",
        f"- With these changes the end-year rule picks {x.end} (J {x.c['youden_j']:.2f}). {runner_up(x)} The strikes "
        f"are {b0['strike']:.1f} / {b1['strike']:.1f} / {b2['strike']:.1f}% (cool / central / warm). They were 2.0 / "
        "1.9 / 1.8% for growth to 2030 before the IMF record was added.",
        "- The question asks whether growth will be **more than** the strike, so Yes means no large effect and No is "
        "the outcome the paper predicts.",
        "",
        "## Changes on 31 Oct 2026",
        f"- Term 13 now cites the paper's own GDP-weighted panel (App. Fig. B.10, "
        f"{m(x.pck['theta6']['PWT_panel_gdpw'])}% at year 6) and checks the paper-side spread with wider draws (cutoff "
        f"{x.v('IRF: draws widened by half').threshold_growth_pp:.2f}% a year, J "
        f"{x.v('IRF: draws widened by half').youden_j:.2f}). The contracts and strikes are unchanged.",
        "",
        "## Changes on 4 Nov 2026",
        f"- The conditional contracts' proposed code is {CODE_T}, following ForecastEx's pattern of Z, the "
        "conditioning contract's code and the settlement contract's code (ZSENMFES, ZSENMUSR). It was WGDPCT.",
        "- The conditioning event is the resolution of ForecastEx's GT contracts for 2027 at the two range bounds "
        "(term 1). Conversion moves from a reading of NOAA's value on 31 January 2028 to GT's resolution, expected in "
        "mid-January 2028.",
        "- The GISTEMP fallback is dropped. If NOAA is late, conversion waits under GT's terms. GISTEMP takes its land "
        "and ocean data from NOAA and was delayed with it in 2019, so it would not cover a NOAA outage.",
        "- Growth is used unrounded. It was rounded to two decimals.",
        "- A missing year or a discontinued series goes to ForecastEx's event review (Rule 415). The contracts used to "
        "fall back on archived versions or an official successor and were cancelled at cost otherwise.",
        "- The ranges, strikes and chances are unchanged.",
        "",
        "## Changes on 5 Nov 2026",
        f"- The contracts resolve on 1 October {x.settle}, about three months after the World Bank's first estimate "
        f"for {x.end}. They were to resolve a year later, on 1 October {x.settle + 1}, after the first round of "
        "revisions.",
        f"- In the World Bank's archive of past WDI versions, five-year growth for end years "
        f"{x.wdi['revision_end_years'][0]}–{x.wdi['revision_end_years'][1]} read on 1 October of the following year "
        f"differs from the reading a year later by {x.wdi['mean_abs_diff']:.2f} points a year on average. The earlier "
        f"reading is {x.wdi['rms_1oct_next_vs_latest']:.2f} points a year from the current version (root mean square) "
        f"and the later one {x.wdi['rms_1oct_second_vs_latest']:.2f} (`wdi_revisions.py`, "
        "`outputs/wdi_revisions.csv`).",
        f"- The version current on 1 October of the following year has had the end year every year since "
        f"{x.wdi['found_on_1oct_every_year_since']}. It lacked the end year for "
        f"{and_list([str(y) for y in x.wdi['missing_on_1oct_next']])}, when the World Bank published later. A version "
        "that lacks either year now moves the reading to the first business day of each following month until a "
        "version has both. A discontinued series still goes to ForecastEx's event review (Rule 415).",
        "- The ranges, strikes and chances are unchanged.",
        "",
        "## Changes on 30 Nov 2026",
        f"- Every contract lists one strike, {s:.1f}% a year, so trading stays on the narrow question. The plain "
        "contract had a ladder of 13 strikes from 0.1% to 2.1% a year, and each condition had its own headline strike "
        "(1.2, 1.1 and 1.0% a year, cool to warm). With one strike the conditional and plain prices compare directly, "
        "and conditional positions convert into the one plain contract.",
        f"- One conditional contract, on NOAA's 2027 value being greater than {gx:.2f} °C, replaces the three ranges. "
        "ForecastEx's conditional contracts take a listed contract's own question, and GT asks only whether a year is "
        "greater than a threshold. The side at or below the threshold does not list. Its chance can be read from the "
        "prices of the plain contract, the conditional contract and GT.",
        "- Term 9 keeps each view's chance of Yes at other growth rates, for reference.",
        "",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------------------------- listing terms
# Three documents in the layout of ForecastEx's published contract terms: the plain contract, the
# conditional contracts on NOAA's 2027 value and the flagship, which is the plain contract at its one
# strike with every blank filled in. The fields the plain contract and the flagship share are written
# once, in gdp_fields, so the two cannot drift apart.

TERMS = ROOT / "terms"
CODE, CODE_T = "WGDPC", "ZGTWGDPC"         # proposed product codes; the conditional follows ForecastEx's pattern of
                                           # Z, the conditioning code and the settlement code. ForecastEx assigns them
READ_CT = "10:00 AM CT"                    # proposed time of the WDI reading, and GT's resolution time
WDI_API = "https://api.worldbank.org/v2/country/WLD/indicator/NY.GDP.PCAP.PP.KD?format=json&per_page=500"
WDI_PAGE = "https://data.worldbank.org/indicator/NY.GDP.PCAP.PP.KD?locations=1W"
GT_TERMS = "https://data.forecastex.com/regulatory/GTTermsandConditions.pdf"
GT_LISTED = {2027: "14 January 2028"}      # GT's resolution date as ForecastEx lists it (public API, 4 Nov 2026)
REPO = "https://github.com/ptbrown31/climate-gdp-contract"
PAGE = "https://weather.weatherclimatehumansystems.org/climate-gdp.html"
PAYOUT = ("Each contract settles at $1.00 or $0.00. If the outcome is Yes, each Yes contract receives $1.00 and each "
          "No contract $0.00; if it is No, each No contract receives $1.00 and each Yes contract $0.00.")
TAIL = ("Position Accountability", "Last Trading Time", "Payout Criteria", "Incentive Coupon", "Resolution Time",
        "Changes in Resolution Time", "Expiration Time", "Settlement Time", "Trading Restrictions")


def gt_bounds(x: R) -> tuple[float, float]:
    """The two GT thresholds that bound the ranges. NOAA publishes two decimals and GT resolves Yes above its
    threshold, so the edge between the two-decimal values a and a + 0.01 is the threshold a."""
    lo, hi = (math.floor(round(x.bin(name)["upper"] * 100, 6)) / 100 for name in ("cool", "central"))
    return lo, hi


def gt_when(year: int) -> str:
    return GT_LISTED.get(year, f"a day in mid-January {year + 1}")


def plain_ladder(x: R) -> pd.DataFrame:
    """P(Yes) under each view at every threshold, over all 2027 outcomes."""
    L = x.ladder[x.ladder.condition.str.startswith("none")]
    return L.sort_values("strike_pct_yr").reset_index(drop=True)


def flagship_strike(x: R) -> float:
    """The one strike every contract lists (since 30 Nov 2026): the cutoff that best separates the views over all
    2027 outcomes, rounded to 0.1 point. The plain contract and each conditional range list only this strike."""
    return round(x.c["threshold_growth_equivalent_pp"], 1)


def chances_at(x: R, cond: str, s: float) -> tuple[float, float]:
    """P(Yes) with no effect and if the paper is right at strike s, for a range or "none" (all 2027 outcomes)."""
    L = x.ladder
    q = L[L.condition.str.startswith(cond) & (L.strike_pct_yr.round(2) == round(s, 2))].iloc[0]
    return float(q.p_yes_no_effect), float(q.p_yes_paper)


def j_at(x: R, cond: str, s: float) -> float:
    p0, p1 = chances_at(x, cond, s)
    return p0 - p1


def cond_x(x: R) -> float:
    """The conditional contract's GT threshold: it asks its question only if NOAA's 2027 value is greater than this,
    GT's own question (ForecastEx, 30 Nov 2026)."""
    return float(x.gtc["gt_threshold"])


def gdp_question(x: R, thr: str, rng: str | None = None) -> str:
    q = f"world GDP per capita grow by more than {thr}% a year, on average, from {x.base} to {x.end}?"
    return f"If NOAA's {x.base + 1} global temperature is {rng}, will {q}" if rng else f"Will {q}"


def restrict(agencies: str) -> str:
    return (f"Under ForecastEx Rule 509(h), no one may trade this contract who has material non-public information "
            f"about it, is an employee of {agencies}, or has any direct or indirect influence over its outcome.")


def series_reason(x: R) -> str:
    """Why the contract settles on WDI's PPP series: of the series published in time, it follows the paper's data most closely."""
    v = x.r["validation"]["settlement_series_vs_paper_gdp"]
    a, b = v["windows_ending"]
    return ("- The contract settles on the series that most closely follows the paper's GDP data among those "
            "published in time to settle it. The paper's estimate is fitted on the Penn World Table's world GDP per "
            "capita, whose releases lag several years. Of the World Bank's series, the PPP series tracks it most "
            f"closely, with five-year average growth {v['rms_5y_pwt_minus_ppp']:.2f} points a year apart (root mean "
            f"square over windows ending {a}–{b}). The World Bank's published growth rate, `NY.GDP.PCAP.KD.ZG`, "
            "measures growth in constant 2015 dollars at market exchange rates and sits "
            f"{v['rms_5y_pwt_minus_usd']:.2f} points apart. The paper's country panel gives very similar estimates "
            "with World Bank data (its App. Fig. B.11).")


def gdp_provisions(x: R, lead: str = "If") -> str:
    return (f"{lead} the WDI version current at the Resolution Time has no value for {x.base} or {x.end}, the "
            f"Resolution Time moves to {READ_CT} on the first business day of the next month, and so on each month until "
            "the version current at that time has both years. If the World Bank has discontinued the series, ForecastEx "
            "resolves the contract under its event review (Rule 415).")


def gdp_fields(x: R, thr: str) -> dict[str, str]:
    """The plain contract's fields after its question and listing, with the threshold filled in or left as [##].
    The flagship states them word for word, and converted conditional positions resolve on them."""
    return {
        "Instructions":
            f"The World Bank updates its World Development Indicators (WDI) several times a year. Its first estimate "
            f"of world GDP per capita for {x.end} usually appears in mid-{x.end + 1}. This contract resolves on the "
            f"WDI version current on 1 October {x.settle}, about three months later, with both years read from that "
            "one version. This contract is not subject to early Resolution.",
        "Underlying":
            f"Average annual growth of world GDP per capita from {x.base} to {x.end}, computed as 100 × ln(GDP per "
            f"capita in {x.end} ÷ GDP per capita in {x.base}) ÷ {x.span} and not rounded. GDP per capita "
            "is the WDI series NY.GDP.PCAP.PP.KD (GDP per capita, PPP, constant 2021 international $) for the World "
            f"aggregate (code WLD), available at {WDI_API} (the indicator's page, {WDI_PAGE}, shows the same series). Both "
            "years come from the WDI version current at the Resolution "
            "Time, so a revision of levels or a new price-comparison (PPP) base that moves both years cancels out. "
            f"The contract resolves Yes if growth is strictly greater than {thr}% a year, and No otherwise. No other "
            "GDP series, estimate or projection is used. Links are given for information; the Source Agency may "
            "publish the data elsewhere.",
        "Source Agency": "World Bank, World Development Indicators (compiled by its Development Data Group).",
        "Minimum Tick": "$0.01.",
        "Position Accountability": "250,000 contracts in any one Forecast Market (ForecastEx's standard level).",
        "Last Trading Time": "Same as the Resolution Time.",
        "Payout Criteria": PAYOUT,
        "Incentive Coupon":
            "Positions earn ForecastEx's monthly incentive coupon, based on the contract's daily settlement value, at "
            "no less than the minimum rate set in ForecastEx Rule 612(c).",
        "Resolution Time":
            f"1 October {x.settle}, {READ_CT} (proposed). The WDI series is read once at that time; the response, "
            "its lastupdated date and the growth computed from it are published with these terms.",
        "Changes in Resolution Time":
            "ForecastEx's standard provisions apply. If the Source Agency delays the data, Resolution waits for them; "
            "if it changes its release schedule, ForecastEx may move the Resolution Time to match; and ForecastEx may "
            "open its event review under Rule 415, which can delay Resolution. ForecastEx posts a public notice in "
            "each case. " + gdp_provisions(x),
        "Expiration Time": "Same as the Resolution Time.",
        "Settlement Time":
            "Under ForecastEx Rule 603(b)(3), settlement takes place at 1:00 PM CT on the day of Resolution if "
            "Resolution comes before noon CT, and at 1:00 PM CT the following day otherwise.",
        "Trading Restrictions": restrict("the Source Agency"),
    }


def terms_status(x: R, what: str) -> str:
    return (f"*Draft for comment, {x.refreshed}. Proposed by Patrick T. Brown for listing on ForecastEx, in the layout "
            "of ForecastEx's published contract terms; ForecastEx sets the final wording, product codes, listings and "
            f"thresholds. {what} are indicative and refresh monthly with the analysis until the terms freeze in "
            f"mid-January {x.base + 1}.*")


def views_note() -> str:
    return ("Each chance comes from one of two sets of 50,000 simulated worlds (common random numbers, seed "
            "20261017), one in which temperature shocks have no effect on GDP and one in which Bilal and Känzig's "
            "(2026) estimate holds. These terms never combine the two into one number.")


def paper_note(x: R) -> str:
    c = x.c
    return (f"Bilal and Känzig (2026) estimate that a 1 °C global temperature shock lowers world GDP per capita by "
            f"about {abs(x.theta[6]):.0f}% six years later. Applied to the temperature shocks since 2015, their "
            f"estimate predicts growth of about {c['h1_growth_mean_pp']:.1f}% a year from {x.base} to {x.end}, "
            f"against {c['h0_growth_mean_pp']:.1f}% with no temperature effect (the IMF's projection less its average "
            "past miss).")


def growth_note(x: R) -> str:
    s = x.sel
    return (f"With no temperature effect, average growth from {x.base} to {x.end} has a median of "
            f"{s['growth_h0_q50']:.1f}% a year and an 80% range of {m(s['growth_h0_q10'])} to "
            f"{m(s['growth_h0_q90'])}%. If the paper is right, the median is {s['growth_h1_q50']:.1f}% a year and the "
            f"80% range is {m(s['growth_h1_q10'])} to {m(s['growth_h1_q90'])}%. At these rates the average log growth "
            "in the Underlying is within 0.03 points of the compound annual rate.")


def data_note(x: R) -> str:
    return (f"Every number here comes from the analysis's latest run (outputs/results.json, {x.refreshed}), and "
            "build_docs.py rewrites these terms from it at each monthly refresh until the freeze. The code, the "
            f"published run and its data are at {REPO}. The contract's page, {PAGE}, re-runs the model in the browser "
            "with its main assumptions on controls. CONTRACT_TERMS.md sets out the full design, the reason for each "
            "choice and the objections we expect.")


def terms_timeline(x: R) -> str:
    y1, y2 = x.base + 1, x.base + 2
    return table(["When", "What happens"], [
        [f"Now to mid-January {y1}", "Comment period. The indicative numbers refresh monthly."],
        [f"Mid-January {y1}", f"NOAA publishes its {x.base} annual value and the terms freeze. The plain contract "
                              f"({CODE}) and the conditional contract ({CODE_T}) list."],
        [f"Mid-January {y2}", f"NOAA publishes its {y1} value, and ForecastEx's GT {y1} contract resolves on it. If "
                              f"{y1} is greater than {cond_x(x):.2f} °C, conditional positions convert into {CODE}; if "
                              "not, they are refunded at cost."],
        [f"Mid-{x.end + 1}", f"The World Bank publishes its first estimate for {x.end}."],
        [f"1 October {x.settle}", "Resolution on the WDI version current that day, then settlement."],
    ])


def plain_table(x: R) -> str:
    f, rows = flagship_strike(x), []
    for q in plain_ladder(x).itertuples():
        b = "**" if abs(q.strike_pct_yr - f) < 1e-9 else ""
        rows.append([f"{b}{q.strike_pct_yr:.1f}%{b}", f"{b}{pc(q.p_yes_no_effect)}{b}", f"{b}{pc(q.p_yes_paper)}{b}"])
    return table(["Threshold", "Chance of Yes if temperature shocks have no effect",
                  "Chance of Yes if the paper is right"], rows)


def terms_doc(title: str, lead: list[str], fields: list[tuple[str, str]], notes: list[tuple[str, list[str]]]) -> str:
    out = [f"# {title}", "", *lead, "", "## Proposed terms", ""]
    for label, text in fields:
        out += [f"**{label}:** {text}", ""]
    out += ["## Notes for comment (not part of the exchange terms)", ""]
    for head, body in notes:
        out += [f"### {head}", "", *body, ""]
    return "\n".join(out)


def plain_terms(x: R) -> str:
    g, f = gdp_fields(x, "[##]"), flagship_strike(x)
    fields = [
        ("Sample Question", gdp_question(x, "[##]")),
        ("Variables", "[##] is the growth threshold, in percent a year."),
        ("Product Code", f"{CODE} (proposed; ForecastEx assigns product codes)."),
        *[(k, g[k]) for k in ("Instructions", "Underlying", "Source Agency", "Minimum Tick")],
        ("Listing Cycle", f"One expiration, for growth from {x.base} to {x.end}, proposed to list right after NOAA "
                          f"publishes its {x.base} annual global temperature (expected mid-January {x.base + 1}), "
                          f"alongside the conditional contract ({CODE_T}). ForecastEx lists expirations at its "
                          "discretion."),
        ("Thresholds", f"The proposed threshold is {f:.1f}% a year, the one threshold for this contract and for the "
                       f"conditional contract ({CODE_T}), so every conditional position has a contract here to convert "
                       f"into. It is the cutoff that best separates the two views over all {x.base + 1} "
                       "outcomes, rounded to 0.1 point. The flagship terms set out this contract at that threshold "
                       "with every blank filled in. ForecastEx lists thresholds at its discretion."),
        *[(k, g[k]) for k in TAIL],
    ]
    notes = [
        ("What the contract tests", [
            paper_note(x) + f" A Yes outcome, growth above {f:.1f}% a year, means the temperature shocks had no large "
            f"effect on world output. A No outcome, growth at or below {f:.1f}% a year, is what the paper predicts."]),
        ("Chance of Yes by growth rate", [plain_table(x), "", f"Only the {f:.1f}% threshold lists (in bold). The other "
                                          f"rows show where each view puts growth. {views_note()}"]),
        ("Growth in each world", [growth_note(x)]),
        ("Timeline", [terms_timeline(x)]),
        ("Data and code", [data_note(x)]),
    ]
    return terms_doc(f"World GDP per Capita Growth ({CODE}): Contract Terms and Conditions",
                     [terms_status(x, "The end year, the thresholds and the chances")], fields, notes)


def flagship_terms(x: R) -> str:
    f = flagship_strike(x)
    thr, g, y1 = f"{f:.1f}", gdp_fields(x, f"{f:.1f}"), x.base + 1
    q = plain_ladder(x)
    row = q[q.strike_pct_yr.round(1) == f].iloc[0]
    j = row.p_yes_no_effect - row.p_yes_paper
    fields = [
        ("Question", gdp_question(x, thr)),
        ("Product Code", f"{CODE}, threshold {thr}% (proposed; ForecastEx assigns product codes)."),
        *[(k, g[k]) for k in ("Instructions", "Underlying", "Source Agency", "Minimum Tick")],
        ("Listing", f"Proposed to list right after NOAA publishes its {x.base} annual global temperature (expected "
                    f"mid-January {y1}), as the one {CODE} contract, alongside the conditional contract ({CODE_T}) at "
                    "the same threshold."),
        ("Threshold", f"{thr}% a year. It is the growth rate that best separates the two views over all {y1} "
                      f"outcomes, the cutoff that maximises Youden's J ({x.c['threshold_growth_equivalent_pp']:.2f}% a "
                      "year), rounded to 0.1 point."),
        *[(k, g[k]) for k in TAIL],
    ]
    feed = [f"If NOAA's {y1} value is greater than {cond_x(x):.2f} °C, the {thr}% conditional positions ({CODE_T}) "
            f"convert into this contract when ForecastEx's GT {y1} contract resolves, expected in mid-January "
            f"{x.base + 2}, at the same cost basis. If not, they are refunded at cost."]
    c0, c1 = chances_at(x, "central", f)
    notes = [
        ("What the contract tests", [
            paper_note(x) + f" A Yes outcome, growth above {thr}% a year, means the temperature shocks had no large "
            f"effect on world output. A No outcome, growth at or below {thr}% a year, is what the paper predicts."]),
        ("The two views", [
            f"- If temperature shocks have no effect, the chance of Yes is {pc(row.p_yes_no_effect)}.",
            f"- If the paper is right, the chance of Yes is {pc(row.p_yes_paper)}.",
            "",
            f"Youden's J is {j:.2f}, so the contract resolves in line with whichever view is true {pc((1 + j) / 2)} of "
            f"the time on average. These chances are over all {y1} outcomes. The article and the contract's page show "
            f"them within the central range of NOAA's {y1} value, where the {thr}% threshold gives {pc(c0)} and "
            f"{pc(c1)} (J {c0 - c1:.2f}). {views_note()}"]),
        ("Growth in each world", [growth_note(x)]),
        ("How the conditional contract feeds it", feed),
        ("Timeline", [terms_timeline(x)]),
        ("Data and code", [data_note(x)]),
    ]
    lead = [terms_status(x, "The end year, the threshold and the chances"), "",
            f"*This is the plain contract ({CODE}) at its one threshold, {thr}%, with every blank filled in. Its terms "
            "are the plain contract's, written from the same text.*"]
    return terms_doc(f"World GDP per Capita Growth {x.base}–{x.end}, above {thr}% ({CODE}, flagship): Contract Terms "
                     "and Conditions", lead, fields, notes)


def conditional_terms(x: R) -> str:
    g, y1 = gdp_fields(x, "[##]"), x.base + 1
    s, gx, up, dn = flagship_strike(x), cond_x(x), x.side("above"), x.side("at_or_below")
    t24 = float(x.shocks.loc[2024, "noaa_T"])
    fields = [
        ("Sample Question", gdp_question(x, "[##]", "greater than [threshold] °C")),
        ("Variables", f"[threshold] is a threshold of ForecastEx's Global Temperature contract (GT) for {y1}, in °C above "
                      f"the 1901–2000 average ({gx:.2f} °C in the proposed listing). [##] is the growth threshold, in "
                      "percent a year."),
        ("Product Code", f"{CODE_T} (proposed; ForecastEx assigns product codes)."),
        ("Instructions", "This is a conditional contract and works as ForecastEx's conditional contracts do (ZUNRUSR "
                         f"and ZSENMUSR among them). It lists at the threshold of the plain contract ({CODE}). At the "
                         f"Conversion Time, if NOAA's {y1} value is greater than [threshold], positions convert into the "
                         f"{CODE} contract with the same threshold, at the same cost basis; if not, they are refunded at "
                         f"cost, and fees are not refunded. Converted positions then resolve as {CODE} contracts. This "
                         "contract is not subject to early Resolution."),
        ("Conditioning Event", f"The final resolution of ForecastEx's GT contract for {y1} at [threshold]. The condition "
                               f"is met if it resolves Yes, that is, if NOAA's {y1} value is greater than [threshold]. GT "
                               f"resolves on NOAA's {y1} annual global temperature, the January–December mean of global "
                               "land and ocean surface temperature (NOAAGlobalTemp) in NOAA's annual global climate "
                               f"report, in °C above the 1901–2000 average as first published to two decimals ({GT_TERMS}). "
                               "ForecastEx's Annual Global Temperature Threshold contract (GTTA) states temperatures "
                               f"against 1850–1900 instead. For scale, NOAA's 2024 value, the record so far, is {t24:.2f} °C."),
        ("Conversion Time", f"The Resolution Time of the GT {y1} contract, {READ_CT} on the day NOAA publishes its {y1} "
                            f"value. ForecastEx lists GT {y1} to resolve on {gt_when(y1)}. If NOAA is late, Conversion "
                            "waits under GT's Delay by Source Agency provision. No other dataset stands in."),
        ("Underlying (after Conversion)", g["Underlying"]),
        ("Source Agencies", "NOAA National Centers for Environmental Information, through ForecastEx's GT contract (the "
                            "Conditioning Event); World Bank, World Development Indicators (the Underlying)."),
        ("Minimum Tick", g["Minimum Tick"]),
        ("Listing Cycle", f"One contract, proposed to list right after NOAA publishes its {x.base} annual global "
                          f"temperature (expected mid-January {y1}), alongside the plain contract ({CODE}). ForecastEx "
                          "lists expirations at its discretion."),
        ("Thresholds", f"The proposed GT threshold is {gx:.2f} °C, a listed GT {y1} strike. The proposed growth threshold "
                       f"is {s:.1f}% a year, the same as {CODE}, so the two contracts' prices compare at one threshold "
                       f"and conditional positions convert into the one {CODE} contract. ForecastEx lists thresholds at "
                       "its discretion."),
        ("Position Accountability", g["Position Accountability"]),
        ("Last Trading Time", f"The Conversion Time. Converted positions go on trading as {CODE} contracts."),
        ("Payout Criteria", "Positions refunded at the Conversion Time receive their cost; fees are not refunded. "
                            f"Converted positions settle as {CODE} contracts. {PAYOUT}"),
        ("Incentive Coupon", g["Incentive Coupon"]),
        ("Resolution Time", f"For converted positions, the {CODE} Resolution Time applies, {g['Resolution Time']}"),
        ("Changes in Resolution Time",
         "GT's terms govern the Conversion Time, so a delay by NOAA delays Conversion. ForecastEx's standard provisions "
         "apply to the Resolution Time of converted positions, with the World Bank as the Source Agency. If the World "
         "Bank delays the data, Resolution waits for them; if it changes its release schedule, ForecastEx may move the "
         "Resolution Time to match; and ForecastEx may open its event review under Rule 415, which can delay "
         "Conversion or Resolution. ForecastEx posts a public notice in each case. "
         + gdp_provisions(x, "For converted positions, if")),
        ("Expiration Time", "If the condition is not met, the Conversion Time; if it is met, the Resolution Time."),
        ("Settlement Time", g["Settlement Time"]),
        ("Trading Restrictions", restrict("either Source Agency")),
    ]
    rows = []
    for lab, cond, prob in ((f"Greater than {gx:.2f} °C (this contract)", "above", up["prob_now"]),
                            (f"{gx:.2f} °C or lower (not listed)", "at_or_below", dn["prob_now"]),
                            (f"No condition ({CODE})", "none", 1.0)):
        p0, p1 = chances_at(x, cond, s)
        rows.append([lab, pc(prob), f"{s:.1f}%", pc(p0), pc(p1), f"{p0 - p1:.2f}"])
    notes = [
        ("What the contract tests", [
            paper_note(x) + f" A warmer {y1} means a bigger predicted shortfall. If the paper is right, the chance of "
            f"Yes at {s:.1f}% is {pc(chances_at(x, 'above', s)[1])} when {y1} is greater than {gx:.2f} °C and "
            f"{pc(chances_at(x, 'at_or_below', s)[1])} when it is not. With no effect it is "
            f"{pc(chances_at(x, 'none', s)[0])} either way. Together with the plain contract's price and GT's, this "
            f"contract's price gives the market's chance of Yes on each side of {gx:.2f} °C."]),
        ("The condition", [
            table([f"NOAA's {y1} value", "Chance today", "Threshold", "Chance of Yes if no effect",
                   "Chance of Yes if the paper is right", "J"], rows),
            "",
            f"{gx:.2f} °C is a listed GT {y1} strike near the middle of the public forecasts of {y1}, about 1.44 °C on "
            "NOAA's scale (Carbon Brief, November 2026, converted). This analysis's own forecast puts the chance that "
            f"{y1} clears it at {pc(up['prob_now'])}. The growth rate that best separates the two views within the "
            f"condition is {up['growth_bar']:.2f}% a year. {views_note()}",
            "",
            f"For example, if NOAA's {y1} value is {up['mean_T2027']:.2f} °C, a position at {s:.1f}% becomes a {CODE} "
            f"{s:.1f}% position at the same cost. At {gx:.2f} °C or lower it is refunded at cost."]),
        ("Chance of Yes at other growth rates", [
            ladder_table(x, "Growth rate"),
            "",
            "Each cell gives the chance of Yes if temperature shocks have no effect / if the paper is right. Only the "
            f"threshold in bold lists, for this contract and the plain one. With no effect, {y1}'s temperature does not "
            "matter, so the first number is the same in every column."]),
        ("Timeline", [terms_timeline(x)]),
        ("Data and code", [data_note(x)]),
    ]
    return terms_doc(f"World GDP per Capita Growth, Conditional on NOAA's {y1} Global Temperature above {gx:.2f} °C "
                     f"({CODE_T}): Contract Terms and Conditions",
                     [terms_status(x, "The end year, the thresholds and the chances")], fields, notes)


# ---------------------------------------------------------------------------------------------- memo

VARIANT_LABELS = [
    ("primary", "**Proposed (conditional design, growth {base}→{end})**"),
    ("scope: 2023-27 spikes only", "2023–27 spikes only"),
    ("scope: 2026-27 El Nino only", "2026–27 El Niño only"),
    ("composition: raw shocks (handoff formula)", "Raw-shock composition (handoff formula)"),
    ("2026-27 only + raw shocks (handoff literal)", "2026–27 only + raw shocks (handoff, literally)"),
    ("IRF: BU time series (NOAA p=6 shocks)", "BU time-series IRF"),
    ("IRF: PWT panel (paper's 14%)", "PWT panel IRF (paper's 14%)"),
    ("IRF: PWT panel, GDP-weighted (paper App. Fig. B.10)", "PWT panel IRF, GDP-weighted (paper App. Fig. B.10)"),
    ("IRF: BU panel (paper's 18%)", "BU panel IRF (paper's 18%)"),
    ("IRF: Newey-West-scaled draws", "IRF draws rescaled to Newey–West s.e."),
    ("IRF: draws widened by half", "IRF draws widened by half"),
    ("IRF: transitory warmth only (Sims)", "Transitory warmth only (Sims)"),
    ("IRF beyond h=10: truncate to 0", "θ truncated to 0 after h=10"),
    ("filter: p+1 lags (paper eq. 1 literal)", "Filter with p+1 lags (paper eq. 1 literal)"),
    ("post-2027 temperatures: none (until 30 Oct 2026)", "No simulated post-2027 temperatures (until 30 Oct)"),
    ("baseline: frozen 2000-2019 drift (until 30 Oct 2026)", "Frozen 2000–2019 drift baseline (until 30 Oct)"),
    ("frozen baseline: 1991-2019 drift (handoff)", "Frozen 1991–2019 drift baseline (handoff)"),
    ("frozen baseline: + structural drift sd 0.5pp", "Frozen 2000–19 drift + 0.5 pp drift uncertainty"),
    ("statistic: growth 2027-{end} (draft until 30 Oct 2026)", "Growth 2027→{end} (draft until 30 Oct)"),
    ("statistic: mean level 2029-33 vs 2025 (earlier)", "Mean level 2029–33 vs 2025 (earlier draft)"),
    ("statistic: mean level 2031-35 vs 2025 (handoff)", "Mean level 2031–35 vs 2025 (handoff)"),
]


def model_text(s: str) -> str:
    """The post-2027 temperature model as sentences, from its one-line description in results.json."""
    g = re.fullmatch(r"winter RONI after a strong El Niño: replay of (\d+) analogs \[(.*)\]; otherwise AR\(2\) (.*); "
                     r"shock = ENSO regression \+ resampled residual \((.*)\)", s)
    if not g:
        return s + "."
    n, years, ar, resid = g.groups()
    return (f"After a strong El Niño, winter RONI replays the winters that followed one of {n} analog El Niños "
            f"({years}). Otherwise it follows an AR(2), {ar}. Each year's shock is the ENSO regression's prediction "
            f"plus a resampled residual ({resid}).")


def memo(x: R) -> str:
    c, ev = x.c, x.ev
    s = flagship_strike(x)
    var_rows = []
    for key, lab in VARIANT_LABELS:
        key = key.format(end=x.end)
        if key not in x.var.index:
            continue
        v = x.var.loc[key]
        var_rows.append([lab.format(base=x.base, end=x.end), m(v.mean_shift), f"{v.threshold_growth_pp:.2f}",
                         f"{v.youden_j:.2f}"])
    h0_lv, h1_lv = x.bands.loc[x.end, "H0_level_q50"], x.bands.loc[x.end, "H1_level_q50"]
    y25 = x.frozen["anchor_level"]
    gp = x.frozen["growth_by_period"]
    hind = x.hind
    stand_note = spread_text(x)
    t26, t27 = x.prov["T2026"], x.prov["T2027"]
    lines = [
        "# A prospective test of Bilal–Känzig with the 2026–27 El Niño and the design of the forecast contracts",
        "",
        "This memo was prepared on 17 October 2026 and revised on 23 October 2026 (NOAA temperature record), "
        "**30 October 2026** (conditional contracts, growth from 2026, an end-year rule, the IMF baseline with its own "
        "forecast record, simulated post-2027 temperatures, the paper's own filter window) and 31 October 2026 (the "
        "paper's GDP-weighted panel and two checks of the paper-side spread, as sensitivities). It is a draft for "
        "comment, refreshed monthly. The contracts list right after NOAA's 2026 annual value (mid-Jan 2027). The code "
        "is `bk_elnino/` and `run_analysis.py`, and the outputs are in `outputs/`.",
        "",
        "Everything below was produced by `python -I run_analysis.py` and written by `build_docs.py`. Every number "
        "also appears in a CSV in `outputs/` and under a design label in `outputs/results.json`.",
        "",
        "- **Every term is still provisional.** The terms freeze at the refresh that follows NOAA's 2026 annual value, "
        "and the plain and conditional contracts list right after.",
        f"- **2026 and 2027 temperatures are placeholders** ({t26['mean']:.3f} ± {t26['sd']:.3f} °C for 2026 and "
        f"{t27['mean']:.3f} ± {t27['sd']:.3f} °C for 2027). Each monthly refresh replaces them with whatever NOAA has "
        "published.",
    ]
    if x.stand_in:
        lines.append("- **The spread of background growth is a labelled stand-in** until the IMF's historical forecast "
                     "file is added (section 7).")
    lines += [
        "",
        "---",
        "",
        "## Summary",
        "",
        "1. **The handoff's shock formula used the wrong lags.** The authors' shock series is exactly "
        "`T_t − (a + b₂T_{t−2} + b₃T_{t−3})`, with two lagged regressors for h=2, p=2 and zero weight on `T_{t−4}`. The "
        "paper's Eq. (1) is typeset with p+1 lags, but the data the IRF was estimated on uses p.",
        "2. **The headline −14% / −18% numbers are panel estimates (paper Fig. IV).** The "
        "world real GDP per capita IRF (Fig. III), which fits a world-GDP contract, peaks at **−12.1% at h=6 (PWT)** per "
        "1 °C shock. The Python local projections reproduce the authors' Stata estimates to ~1e-7.",
        f"3. **The record shock came in 2024.** With NOAA it was {sg(ev[2024]['shock'])} °C, the largest since at "
        f"least 1953. 2023 gave {sg(ev[2023]['shock'])} °C. The 2027 placeholder implies a shock of "
        f"{sg(ev[2027]['shock'])} ± {ev[2027]['shock_sd']:.2f} °C.",
        f"4. **The paper predicts a {m(abs(c['shortfall_mean']))}-point shortfall.** Its published PWT response "
        f"implies that world per-capita growth from {x.base} to {x.end} falls that far short of the no-effect path "
        f"(90% range {m(c['shortfall_q05'])} to {m(c['shortfall_q95'])}). The shortfall is net of the part of the "
        f"IMF's past misses that the paper itself puts down to temperature. It means growth of about "
        f"{c['h1_growth_mean_pp']:.1f}% a year instead of {c['h0_growth_mean_pp']:.1f}%. The 2023–25 and 2026–27 "
        "shocks contribute "
        + (f"{sg(x.contrib['2023-2025'], 1)} points each"
           if sg(x.contrib['2023-2025'], 1) == sg(x.contrib['2026-2027'], 1) else
           f"{sg(x.contrib['2023-2025'], 1)} and {sg(x.contrib['2026-2027'], 1)} points")
        + f", and the simulated years after 2027 change it by {sg(x.contrib['2028+ (simulated)'], 2)}.",
        "5. **The proposal is a plain contract and one conditional contract**, listed right after NOAA's 2026 value. "
        f"Both ask whether world GDP per person will grow by more than {s:.1f}% a year, on average, from {x.base} to "
        f"{x.end}:",
        f"   - plain, with no condition (`terms/plain_ladder_terms.md`), J {j_at(x, 'none', s):.2f};",
        f"   - conditional, counting only if ForecastEx's GT 2027 contract at {cond_x(x):.2f} °C resolves Yes, that is, "
        f"if NOAA's 2027 value is greater than {cond_x(x):.2f} °C ({pc(x.side('above')['prob_now'])} likely today), J "
        f"{j_at(x, 'above', s):.2f}.",
        "   - If 2027 clears the threshold, conditional positions convert into the plain contract when NOAA publishes "
        "2027; if not, they are refunded.",
        f"6. **The test has moderate power.** Unconditionally the cutoff is {c['threshold_growth_equivalent_pp']:.2f}% a "
        f"year. The contract resolves No (the paper's outcome) {pc(c['sensitivity'])} of the time if the paper is right, "
        f"and Yes {pc(c['p_yes_no_effect'])} of the time if temperature shocks have no effect (J {c['youden_j']:.2f}, "
        f"AUC {c['auc']:.2f}).",
        f"7. **A rule chooses the end year, {x.end}.** It is the year with the highest separation (J) among "
        "2028–2037, and the rule uses no GDP data after 2025. Separation rises while the paper's response deepens, "
        f"and falls as background-growth uncertainty accumulates and the earlier shocks recover. {runner_up(x)}",
        f"8. **Background growth is the biggest uncertainty.** The IMF projection puts per-capita growth at "
        f"{x.bl['window_mean_pp']:.2f}% a year over {x.base + 1}–{x.end}"
        + (". The spread is a stand-in until the IMF's own forecast-error record is added." if x.stand_in else
           f". Its forecasts at these horizons have run high. Since {x.err['first_vintage']} growth has come in "
           f"{m(abs(x.err['sum_over_statistic_mean']))} points below them on average over "
           f"{WORDS.get(x.span, x.span)}-year windows, and below them in {x.err['n_below_forecast']} of "
           f"{x.err['n_forecasts']} windows. Keeping that miss, the no-effect expectation is "
           f"{c['h0_growth_mean_pp']:.2f}% a year.")
        + f" Over {WORDS.get(x.span, x.span)} years, background growth has an sd of {x.sel['sd_h0']:.1f} points, "
        f"against the paper's predicted shortfall of {m(abs(c['shortfall_mean']))}.",
        f"9. **Growth is measured from 2026**, the last full year before listing, so none of the measured growth is "
        f"known at listing. Starting at 2027, as in the drafts until 30 Oct, gives J "
        f"{x.v('statistic: growth 2027-' + str(x.end) + ' (draft until 30 Oct 2026)').youden_j:.2f}.",
        "10. **The temperature record changes the prediction.** Under the 23 Oct design, NASA GISTEMP (the proposal until 22 Oct) "
        "gave a 4.5-point prediction against NOAA's 3.6. NOAA was chosen because the paper uses it and reports that its "
        "Berkeley Earth measure tracks NOAA almost perfectly.",
        "",
        "---",
        "",
        "## 1. Corrections to the handoff",
        "",
        table(["#", "Handoff said", "Evidence", "What the code does"], [
            [1, "Regress `T_t` on `T_{t−2}, T_{t−3}, T_{t−4}` for h=2, p=2",
             "Exact regression of the authors' `gtmp_bkly_aw_dtfe2` on `[1, T_t, T_{t−2}, T_{t−3}, T_{t−4}]` returns "
             "weights `[−0.0387, 1, −0.5196, −0.4608, 0.0000]` with zero residual. The p+1-lag version correlates only "
             "0.91 with the authors' series. Curtin and Burgess (2026, App. H) independently rebuild the shocks with the "
             "same two lags.",
             "`hamilton.lag_set(h, p)` = lags h…h+p−1 (`bk_data`). The literal Eq. (1) reading is kept as `paper_eq1` "
             "for sensitivity."],
            [2, "Published IRF peaks at −14% (h=6, PWT) and −18% (h=5, BU)",
             "Those are the country-panel averages (paper Fig. IV). The world-GDP time-series IRF (Fig. III) is −12.1% "
             "(h=6) and −16.8% (h=6).", "The primary design uses the time-series PWT IRF. Panel IRFs are labelled "
             "sensitivities."],
            [3, "Provisional 2023/2024 shocks of +0.174 / +0.269", "Neither convention reproduces them.",
             f"NOAA h=2, p=2 gives **{sg(ev[2023]['shock'], 3)} / {sg(ev[2024]['shock'], 3)}**."],
            [4, "Apply `θ_h` to raw shocks (Σ θ_{t−τ} s_τ)",
             "The authors' LP controls for s_{t−1}, s_{t−2}, so θ_h is the response to the part of s_t not predicted by "
             "the two prior shocks, including the predictable follow-on shocks. Applying θ to raw consecutive shocks "
             "double counts.",
             "The primary design applies θ to innovations, estimated on the LP's own sample. The raw formula is a "
             "labelled variant."],
            [5, "Primary test on the incremental 2026–27 component",
             "The realised outcome will contain the effects of the 2023–25 shocks too (under the paper). A prediction "
             "that omits them is mis-specified for the statistic that will be resolved.",
             "The paper's side counts all shocks with effects in the measured years, plus simulated post-2027 shocks."],
            [6, "Null drift from 1991–2019",
             f"1991–2000 per-capita PPP growth averaged {gp['1991-2000']:.2f}%/yr (post-Soviet collapse); 2001–10 "
             f"{gp['2001-2010']:.2f}; 2011–19 {gp['2011-2019']:.2f}; 2022–25 {gp['2022-2025']:.2f}.",
             "Since 30 Oct the no-effect path follows the IMF projection. Frozen 2000–2019 and 1991–2019 drifts are "
             "sensitivities."],
        ]),
        "",
        "## 2. Data",
        "",
        table(["Series", "Source", "Use"], [
            ["Global mean temperature (contract record)", "NOAA NCEI Climate at a Glance (NOAAGlobalTemp), global land and "
             "ocean, °C vs 1901–2000, annual and monthly", "Shocks, placeholders, the conditioning event (through "
             "ForecastEx's GT)"],
            ["Comparison", "NASA GISTEMP v4 `GLB.Ts+dSST.csv`, J–D", "Alternative temperature record and validation"],
            ["Validation temperature", "Berkeley Earth Land+Ocean summary (ends 2024)", "Reproduces the authors' shocks"],
            ["ENSO", "CPC ONI and RONI", "2027 forecast; post-2027 simulation"],
            ["Outcome", "World Bank WDI `NY.GDP.PCAP.PP.KD`, WLD (constant 2021 PPP $)",
             f"Settlement; 2025 = ${y25:,.0f}"],
            ["No-effect baseline", "IMF WEO October 2026, DataMapper `NGDP_RPCH` and `LP`, WEOWORLD",
             "Baseline per-capita growth"],
            ["Spread of background growth", "IMF historical WEO forecasts (pending), with a stand-in from WDI `NY.GDP.PCAP.KD`, "
             "1960–2025" if x.stand_in else "IMF Historical WEO Forecasts Database (`WEOhistorical.xlsx`, sheet "
             f"`ngdp_rpch`), October WEOs {x.err['first_vintage']}–{x.err['last_vintage']}",
             "Forecast-error paths, including the average miss"],
            ["IRF and shocks", "`dkaenzig/micc_replication`; `dkaenzig/global-temperature-shocks`", "Response, validation"],
        ]),
        "",
        "Each download's address, time and checksum are recorded in `outputs/results.json → vintages`.",
        "",
        "## 3. Temperature shocks",
        "",
        f"The frozen **filter** is `{x.ham['formula'].split(';')[0]}`, fitted on NOAA over the paper's window (dependent "
        f"years {x.ham['fit_years'][0]}–{x.ham['fit_years'][1]}), with residual sd {x.ham['resid_sd']:.3f} °C. Later "
        "years are out of sample.",
        "",
        table(["Check", "Result"], [
            ["NOAA shocks (contract) vs authors' published PWT shocks, 1960–2019",
             f"corr {x.val['noaa_p2_vs_authors_pwt_shock']['corr']:.3f}"],
            ["GISTEMP shocks vs authors' published PWT shocks, 1960–2019",
             f"corr {x.val['gistemp_p2_vs_authors_pwt_shock']['corr']:.3f}"],
            ["NOAA (p=6) vs authors' BU shocks", f"corr {x.val['noaa_p6_vs_authors_bu_shock']['corr']:.3f}"],
            ["p+1-lag (Eq. 1 literal) vs authors' shock",
             f"corr {x.val['paper_eq1_convention_vs_authors']['corr']:.3f} (rejected)"],
        ]),
        "",
        table(["Year", "NOAA T (°C)", "Filter expectation", "Shock s", "Innovation u",
               f"Rank among {x.ham['fit_years'][0]}–{x.ham['fit_years'][1]}", "Status"],
              [[e["year"], f"{e['T_noaa']:.3f}" + (f" ± {e['T_sd']:.3f}" if e["T_sd"] else ""),
                f"{e['filter_expectation']:.3f}", sg(e["shock"], 3), sg(e["innovation"], 3),
                e["rank_in_fit_sample"], e["status"]] for e in x.r["event_shocks"]]),
        "",
        "Because the h=2 filter predicts 2026 from 2024 and 2023 (both record-warm), the 2026–27 El Niño has to beat an "
        "already high expectation to register as a shock. 2024 was predicted from 2022 and 2021 (La Niña years), which "
        "is why its shock is the record.",
        "",
        "## 4. The impulse response",
        "",
        "- The **primary** response is the PWT time-series LP (paper Fig. III), re-estimated in Python from the "
        "authors' data, with θ = " + ", ".join(m(t) for t in x.theta) + " for h = 0…10 (100×log points per 1 °C).",
        "- The **uncertainty** comes from 4,000 joint draws from the authors' wild-bootstrap procedure, re-centred on "
        "the point estimate.",
        "- **Beyond h=10** θ is held at θ₁₀, since the paper reports that responses do not fully mean-revert. "
        "Truncation to 0 is a variant.",
        "- The IRF is estimated on PWT world GDP and Berkeley Earth shocks and applied to WDI PPP world GDP and NOAA "
        "shocks, a **mismatch** the design accepts. The authors' panel estimate with WDI GDP is close to the PWT one, "
        "and the shock series track each other closely.",
        "",
        "## 5. The paper's GDP prediction",
        "",
        "`E_t = Σ_τ θ_{min(t−τ,10)} · u_τ − Σ_{τ≤2025} θ_{min(2025−τ,10)} · u_τ`. The second sum removes effects "
        f"already in the observed 2025 level. The contract measures growth from {x.base} to {x.end}, so the paper's "
        f"prediction is `E_{x.end} − E_{x.base}`. The table gives each period's contribution at the point IRF, with "
        "central placeholders.",
        "",
        table(["Contributing shocks", "Contribution (points)"], contrib_rows(x)),
        "",
        "## 6. Temperatures after 2027",
        "",
        "Simulated 2028+ shocks are part of the paper's prediction, because under its response any later shock moves "
        "GDP too. They enter through their innovations, the part the two prior shocks do not predict, so the typical "
        "follow-on path already inside θ is counted only once.",
        "",
        "- " + model_text(x.ft["model"].replace(" C,", " °C,").replace(" -0.", " −0.")),
        "- The **mean simulated shocks** are " + and_list([f"{sg(float(v))} °C in {y}" for y, v in
                                                          list(x.ft["shock_mean_by_year"].items())[:4]]) + ".",
        f"- Their **effect** on {x.base}–{x.end} growth is {sg(x.ft['effect_on_M_mean'], 2)} points (90% range "
        f"{sg(x.ft['effect_on_M_q05'], 1)} to {sg(x.ft['effect_on_M_q95'], 1)}). Without them the cutoff would be "
        f"{x.ft['cutoff_without_pp']:.2f}%/yr and J {x.ft['youden_j_without']:.2f}.",
        f"- The cutoffs are fixed in advance; realised 2028–{x.end} temperatures do not change them.",
        "",
        "## 7. The no-effect baseline",
        "",
        f"- The **path** is IMF WEO October 2026 world real GDP growth minus world population growth, plus the "
        f"{x.bl['gap_years'][0]}–{x.bl['gap_years'][1]} mean WDI gap ({sg(x.bl['wdi_gap_pp'])} points, correlation "
        f"{x.bl['gap_corr']:.2f}). Per-capita growth is "
        + and_list([f"{x.bl['growth_pp'][str(y)]:.2f}% in {y}" for y in range(x.base + 1, x.end + 1)])
        + f", a mean of {x.bl['window_mean_pp']:.2f}%/yr. The 2031 rate is held beyond 2031.",
        "- The **spread** comes from whole historical forecast-error paths, shrunk toward their mean and mixed with "
        "Gaussian noise of the same covariance (a smoothed bootstrap). Multi-year misses keep their persistence, and "
        "the distribution is continuous.",
        f"- {stand_note}",
        f"- With no effect, M has sd {c['sd_h0']:.2f}, and average growth over {x.base}–{x.end} has a 10–90% range "
        f"of {x.sel['growth_h0_q10']:.1f}–{x.sel['growth_h0_q90']:.1f}%/yr.",
        "- **Backtests** of a frozen 20-year drift give 8-year misses of about ±4.3 points (WDI USD), ±7.8 (PWT) and "
        "±10.6 (Barro–Ursúa, including wars and the Depression). `outputs/null_backtest.csv` has the contract horizon.",
        "",
        "## 8. The end year",
        "",
        "The rule picks the end year in 2028–2037 with the highest J, to two decimals, with ties going to the earlier "
        "year. It is applied before listing and uses no GDP data after 2025. J rewards a contract that resolves in line "
        "with whichever view is true, so choosing the end year this way favours neither side.",
        "",
        scan_table(x, [y for y in x.scan.index]),
        "",
        "## 9. The conditional contract",
        "",
        cond_table(x),
        "",
        "The table gives P(Yes) if no effect / if the paper is right at other growth rates, for reference; only the "
        "strike in bold lists.",
        "",
        ladder_table(x, "Growth rate"),
        "",
        "## 10. Robustness",
        "",
        "Each row changes one choice at a time and has its own cutoff.",
        "",
        table(["Variant", "Paper's shift (points)", "Cutoff (%/yr)", "J"], var_rows),
        "",
        f"- If the truth were only the 2023–27 or only the 2026–27 shocks, the unconditional contract would resolve No "
        f"{pc(x.scope['scope: 2023-27 spikes only'])} / {pc(x.scope['scope: 2026-27 El Nino only'])} of the time.",
        "- The predicted size moves most with the IRF family and with how long the warmth persists. What the cutoff "
        "means in growth terms moves most with the baseline.",
        "",
        "## 11. Interpretation of a result",
        "",
        "- **A result tests the paper's prediction for one episode.** Growth at or below the strike is evidence in the "
        "direction of the paper's linear world-GDP response, and growth above it is evidence against an effect of that "
        "size. Neither outcome identifies causation.",
        f"- **The test is relative.** Under the paper, median world GDP per capita still rises, to ≈${h1_lv / 1000:.1f}k "
        f"in {x.end} against ≈${h0_lv / 1000:.1f}k with no effect (the 2025 level is ${y25 / 1000:.1f}k).",
        "- **The test covers the whole warm sequence.** Both the prediction and the outcome carry the 2023–25 "
        "shocks.",
        f"- **The test relies on extrapolation.** The 2024 shock ({sg(ev[2024]['shock'])} °C) is above the "
        "largest in the authors' sample (+0.30 °C in 2016).",
        "- **Error rates depend on the baseline being right.** "
        + (f"The spread assumes the IMF's average miss continues. If its forecasts had become unbiased, the plain "
           f"contract would resolve No only {pc(x.miss_c['all']['p_no_paper'])} of the time when the paper is "
           f"right (instead of {pc(1 - chances_at(x, 'none', s)[1])}). If its misses grew, No would come more often "
           "with no effect." if x.miss_c.get("all") and not x.stand_in else
           "If the IMF's errors are wider or more biased than the spread assumes, the error rates are worse."),
        "- **The early look is uninformative.** Against a 2022-anchored frozen drift, realised 2023–25 deviations were "
        + " / ".join(sg(v, 1) for v in hind["realized_dev_pct"]) + "%. The paper's point IRF implied "
        + " / ".join(sg(v, 1) for v in hind["bk_implied_pct"]) + "% (sd under no effect "
        + "–".join(f"{v:.1f}" for v in hind["h0_sd_pct"][::2]) + ").",
        "",
        "## 12. Objections we expect",
        "",
        "These objections come from re-reading the paper and its online appendix against the design. Each entry gives "
        "who would raise it, the answer, and whether the design addresses it or it stays a caveat.",
        "",
        *objection_lines(x),
        "",
        "## 13. Timeline and open questions",
        "",
        "The full terms are in `CONTRACT_TERMS.md`.",
        "",
        "- The numbers refresh monthly until the freeze.",
        "- NOAA publishes its 2026 annual value ~mid-Jan 2027. The final refresh follows, the terms freeze and the "
        "**plain and conditional contracts list**.",
        "- NOAA publishes the DJF 2027 RONI ~Mar 2027. Market prices can move on it, and the terms stay fixed.",
        f"- NOAA publishes its 2027 annual value ~mid-Jan 2028. **If 2027 is greater than {cond_x(x):.2f} °C, "
        "conditional positions convert into the plain contract. If not, they are refunded at cost.**",
        f"- The first WDI {x.end} figure appears mid-{x.end + 1}, and **resolution is 1 Oct {x.settle}**.",
        "",
        "**Open questions**",
        *(["- Replace the stand-in spread with the IMF's historical forecast errors "
           "(`data/raw/imf_hist/WEOhistorical.xlsx`)."] if x.stand_in else []),
        f"- Should the GT threshold sit higher? {cond_x(x):.2f} °C is near the middle of the public 2027 forecasts, "
        "and a higher one would give a sharper test that is met less often.",
        "",
        "## 14. Reproduction and refresh",
        "",
        "```",
        "python -I run_analysis.py --refresh               # monthly refresh of data, placeholders and indicative terms",
        "python -I run_analysis.py                         # re-run on cached data in data/raw/",
        "python -I build_page.py && python -I build_docs.py  # comment page, CONTRACT_TERMS.md, MEMO.md",
        "python -I run_analysis.py --lock <T2026> <T2027>  # after conversion, the cutoff for the realised temperatures",
        "python -I -m pytest tests -q -p no:cacheprovider",
        "```",
        "",
        "### Sources",
        "",
        "- Bilal & Känzig (2026), *QJE* 141(2), https://doi.org/10.1093/qje/qjag011, with the replication package at "
        "https://github.com/dkaenzig/micc_replication and the shocks at "
        "https://github.com/dkaenzig/global-temperature-shocks",
        "- NOAA NCEI Climate at a Glance, https://www.ncei.noaa.gov/access/monitoring/climate-at-a-glance/global/time-series"
        " · NOAA CPC ENSO indices · NASA GISTEMP v4 (comparison), https://data.giss.nasa.gov/gistemp/",
        "- World Bank WDI `NY.GDP.PCAP.PP.KD`, https://data.worldbank.org/indicator/NY.GDP.PCAP.PP.KD",
        "- IMF World Economic Outlook, October 2026 (DataMapper API), https://www.imf.org/external/datamapper",
        "- The critiques cited in §1 and §12 are Curtin and Burgess, \"The empirically inscrutable climate-economy "
        "relationship\" (University of Wyoming working paper, 31 July 2026), and Kahn, \"Real-Time Information Shocks "
        "and Climate Change Economic Damage Estimation\" (working paper, 30 September 2026).",
        "",
    ]
    return "\n".join(lines)


def main():
    x = R()
    (ROOT / "CONTRACT_TERMS.md").write_text(terms(x))
    (ROOT / "MEMO.md").write_text(memo(x))
    TERMS.mkdir(exist_ok=True)
    (TERMS / "plain_ladder_terms.md").write_text(plain_terms(x))
    (TERMS / "conditional_terms.md").write_text(conditional_terms(x))
    (TERMS / "flagship_terms.md").write_text(flagship_terms(x))
    print(f"wrote CONTRACT_TERMS.md, MEMO.md and terms/ (base {x.base}, end {x.end}, refreshed {x.refreshed}, "
          f"one strike {flagship_strike(x):.1f}%)")


if __name__ == "__main__":
    main()
