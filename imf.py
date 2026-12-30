"""IMF forecast of growth in world GDP per person and the average error of earlier IMF forecasts.

IMF-forecasts.csv holds world real GDP growth for the five years after each October World Economic Outlook from 1990
to 2020. IMF-world.csv holds the October 2026 estimates and forecasts of world real GDP growth and population growth.
"""

import numpy as np
import pandas as pd


def forecast(src, wdi, out, B=2026, E=2031):
    log = lambda g: 100 * np.log1p(g / 100)
    world = pd.read_csv(src / "IMF-world.csv", index_col=0)
    person = log(world.gdp_growth) - world.population_growth
    # The World Bank series grew slightly less per year than the IMF series implies.
    gap = (100 * np.log(wdi).diff() - person).loc[1991:2025].mean()
    issued = pd.read_csv(src / "IMF-forecasts.csv")
    issued["observed"] = world.gdp_growth.loc[issued.year].to_numpy()
    by_year = issued.assign(forecast=log(issued.gdp_growth), observed=log(issued.observed)).groupby("forecast_year")[["forecast", "observed"]].mean()
    by_year["error"] = by_year.observed - by_year.forecast
    by_year.to_csv(out / "imf_errors.csv")
    growth = person.loc[B + 1 : E].mean() + gap
    result = dict(
        growth=growth,
        mean_error=by_year.error.mean(),
        median_error=by_year.error.median(),
        below_forecast=int((by_year.error < 0).sum()),
        forecasts=len(by_year),
        series_gap=gap,
        total_growth=log(world.gdp_growth).loc[B + 1 : E].mean(),
        lowest_earlier_total=by_year.forecast.min(),
    )
    pd.Series(result, name="value").rename_axis("quantity").to_csv(out / "imf.csv")
    print("IMF", {k: round(float(v), 3) for k, v in result.items()})
    return result
