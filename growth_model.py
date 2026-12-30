"""Sensitivity test with Bilal and Känzig's (2026) damage function and growth model (Fig. 11).

The model is applied to the whole change in temperature since 1960, as in their Fig. XIV. The effect is removed from
historical growth and the effect projected for 2026-2031 is added.
"""

import numpy as np
import pandas as pd
from study import model


def growth_model(T, t, theta, shock_draws, idx, upstream, out, save, forecasts, B, E):
    # Their model uses the panel response. Each bootstrap response is centered on it and gives one damage function.
    panel = pd.read_csv(upstream / "1_empirics/output/gshock_plS.csv")
    temperature, response = panel.bgtmp_bkly_awbasetsS.to_numpy(float), panel.blnrgdppc_pwt.to_numpy(float)
    parameters = model.fit_damage((shock_draws - theta + response) / 100, temperature)
    published = model.damage_parameters(upstream)
    n = len(idx)
    path = np.column_stack([np.full(n, T[y]) for y in range(1960, 2026)] + [np.broadcast_to(t[y], n) for y in range(2026, 2038)])
    annual = np.diff(model.output_effect(path, parameters[idx]), axis=1)  # effect on growth in 1961-2037
    H, F = annual[:, 30:65], {y: annual[:, y - 1961] for y in range(2026, 2038)}
    # The forecasts function expects one historical row per simulation here, so it is called with the paired rows.
    save("Growth model", forecasts(B, E, h=H, y=F, paired=True))
    pd.DataFrame(
        dict(year=np.arange(1961, 2038), effect=annual.mean(0), lo=np.quantile(annual, 0.05, axis=0), hi=np.quantile(annual, 0.95, axis=0))
    ).to_csv(out / "growth_model.csv", index=False)

    # Checks against the paper.
    rows = []
    k = np.arange(model.HORIZON)
    projected = 2.2 * (1 - np.exp(np.log(1 - 2 / 2.2) / 76 * k))
    loss = 100 * (np.exp(model.solve(model.productivity(projected[None], published[None]))[0] / 100) - 1)
    table = pd.read_csv(upstream / model.TABLES / "OutputPath011326.csv").World * 100
    for y in (2050, 2100):  # the path starts from zero in 2024, the first row of their file
        rows.append(dict(check="Output loss with 2°C of further warming by 2100, percent", year=y, published=table[y - 2024], here=loss[y - 2024]))
    # Their code reports the output lost through 2019 and through 2040 one year after each of those years, with the
    # temperature of 2019 in all later years.
    berkeley = pd.read_stata(upstream / "1_empirics/data/micc_pwt_ts.dta").set_index("year").gtmp_bkly_aw.loc[1960:2019].to_numpy(float)
    noaa = T.loc[1960:2019].to_numpy(float)
    for name, x in (("Berkeley Earth", berkeley), ("NOAA", noaa)):
        x = np.r_[x, np.full(82 - len(x), x[-1])][None]
        y = model.output_effect(x, published[None])[0]
        for year, value in ((2019, -25.0), (2040, -32.0)):
            rows.append(dict(check=f"Output lost to warming in 1960-2019, {name} temperatures, percent", year=year, published=value, here=100 * (np.exp(y[year + 1 - 1960] / 100) - 1)))
    table = pd.DataFrame(rows)
    table.to_csv(out / "growth_model_checks.csv", index=False)
    print(table.round(2).to_string(index=False))
