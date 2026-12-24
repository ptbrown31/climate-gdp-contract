# An ex ante hypothesis test of large economic damage from global warming

Patrick T. Brown · 24 December 2026 · [Interactive article](https://weather.weatherclimatehumansystems.org/climate-gdp.html) · [Preprint](https://weather.weatherclimatehumansystems.org/assets/Brown_2026_climate_GDP_preprint.pdf) · [Research brief](https://weather.weatherclimatehumansystems.org/assets/Brown_2026_climate_GDP_research_brief.pdf)

**Will world real GDP per capita grow by more than 1.6% per year, on average, from 2026 to 2031?** The comparison uses the World Bank world aggregate at purchasing power parity in constant 2021 international dollars. The annual rate is 100 times the natural log change divided by five. Growth exactly at 1.6% counts as No. The conditional version requires NOAA's reported 2027 anomaly to exceed 1.35°C.

| Temperature influence | Mean annual growth | Above 1.6% | At or below 1.6% |
|---|---:|---:|---:|
| Negligible | 2.01% | 84% | 16% |
| Full Bilal and Känzig response | 0.87% | 18% | 82% |

The two rows give the probability of each outcome conditional on a model. Youden’s J is the difference in the unrounded probabilities of Yes, approximately 0.66.

## Provisional inputs and test selection

The terms are open pending the January update. [The input file](inputs/provisional.json) fixes the 2026 NOAA-scale anomaly at 1.25°C and uses a normal distribution for 2027 with mean 1.48734°C and standard deviation 0.09306°C. These values are stand-ins. The final selection will use NOAA's 2026 annual anomaly and the [Berkeley Earth forecast](https://berkeleyearth.org/archive/temperature-reports/) converted to the NOAA scale.

For the January forecast, conversion.py accepts matched annual land–ocean anomalies and Berkeley Earth draws. It adds the mean 2007–2026 NOAA minus Berkeley Earth offset and reports rolling errors based on the preceding 20 years. Check coverage and baselines before use. Add conversion error only if it is independent of the uncertainty already in the forecast. This utility is separate from the December simulation.

For 2028 onward, fit a linear warming trend and first-order persistence to 1997–2026. Simulate 50,000 paths using the centered residuals with replacement. The same 2027 draws and response indices enter all 91 fitting-length comparisons.

### Choosing the historical fitting period

[Figure 3c](tables/accuracy.csv) compares fitting periods of 10–100 years. Each of the five qualifying strong El Niño years since 1970 (1973, 1983, 1992, 1998 and 2016) has a December–February RONI of at least 1.5°C and four subsequent observations. Fit each model through the preceding year, initialize with the observed anomaly in the event year, and predict the next four years without using subsequent observations. The sample contains five events and 20 forecast errors. The errors within each event are related.

The 25-year fit minimizes root mean squared error. The 35-year fit minimizes mean absolute error. The 13 lowest root mean squared errors occur at 24–36 years. The baseline uses the midpoint of that range, 30 years. The results do not establish a uniquely best fitting period.

### Selecting contract parameters

[Figure 12c](tables/summary.csv) repeats the search for each fitting length. The full grid has 520 combinations of base year (2024–2027), end year (2028–2037) and growth threshold (1.0–2.2% in 0.1-point increments). Rank by unrounded J and select among the 260 prospective tests with base year 2026 or 2027. The 30-year choice ranks third overall and first among those 260. The complete [47,320-row grid](tables/all-tests.csv) includes both sets.

| Years used to fit temperature | Base | End | Optimal threshold |
|---|---:|---:|---:|
| 10 | 2026 | 2031 | 1.5% |
| 11–40 | 2026 | 2031 | 1.6% |
| 41–86 | 2026 | 2030 | 1.5% |
| 87–100 | 2026 | 2031 | 1.6% |

All fits from 24 to 36 years select the same terms. Across all 91 fits the largest gain in J from changing the terms is 0.027 at 64 years. In summary.csv, fixed_J evaluates 2026–2031 and 1.6% under the indicated fit, best_J gives the highest prospective J, and lost_J is their difference.

## Explore the twelve figures

Open [web/index.html](web/index.html) in a browser after downloading the repository. This works offline. Each of the 31 overlapping five-year periods from 1990–2025 receives equal weight. The simulation crosses every period with the same 50,000 joint draws of temperature and the GDP response. Each path uses a complete curve sampled with replacement from the 4,000 estimates. Its historical adjustment and projection share that curve. Each band in Figure 2 spans the 5th to 95th percentile of the indicated quantity at that date.

Figures 1 and 7 share the seven response fits with Figure 2. Select a shock year in Figure 1 to trace its effect. Figure 5 separates the temperature reference, measured shock and adjustment for previous shocks. Figure 6 removes their historical influence. Summing each column of Figure 7a gives the annual temperature contribution. Summing a row over 2027–2031 gives a bar in Figure 10a and the 2031 endpoint in Figure 1c. The combined contribution is −6.54 percentage points. Removing the historical contribution of −0.86 points leaves a gap of −5.68 points, or −1.14 per year.

In Figure 2, the **Background growth** slider shifts both forecasts by the same number of percentage points each year after 2026, from −3 to +3 points. The default view keeps the contract threshold fixed at 1.6%. **Follow the best threshold** shows a hypothetical alternative maximizing J on the translated grid. Raising background growth by half a point moves the best threshold from 1.6% to 2.1%. Holding the threshold fixed changes the probabilities to 90% and 42%. Moving it to 2.1% restores the original probabilities.

An increase of 0.8 points per year raises the probabilities of exceeding 1.6% to 97% and 58%. The response scale changes the same draw in the historical adjustment and projection. At zero the distributions coincide and all thresholds tie. Figure 9c always evaluates the proposed threshold.

## Reproduce the results

Use Python 3.13 in a fresh environment. From the repository root run

    python3 -m venv .venv
    . .venv/bin/activate
    python -m pip install -r requirements.txt
    python reproduce.py

The run verifies the five supplied files using [inputs.sha256](inputs.sha256), then downloads two files from a pinned [Bilal and Känzig replication commit](https://github.com/dkaenzig/micc_replication/tree/2425cebfa85772441d3f0672b9bdb301c42131a2/1_empirics) and checks their hashes. Those files remain in the local proof directory. Subsequent runs work offline. The authors’ [paper](https://doi.org/10.1093/qje/qjag011) provides the response to one shock. The procedure for combining a sequence of shocks, the choice of a constant response after year ten and the growth test are extensions in this preprint.

The pipeline re-estimates seven GDP responses using 4,000 wild bootstrap draws (seed 123), simulates paths, rebuilds the tables and compares them with the published results. The fitting-period search uses a temporary compiled copy of count.c if a C compiler is installed. A NumPy fallback runs without a compiler. The frozen inputs and random seeds are included.

For an independent check of the interactive calculations on the saved draws, run `node test.js` with Node.js 20 or later. This tests the two threshold modes, growth and temperature edits, all seven estimates, and intermediate response magnitudes.

## Figure data

The [tables](tables) directory contains the published numerical results. A fresh run writes its outputs to results/. N or 0 denotes negligible influence and L or 1 the comparison response. Probabilities are fractions. Growth is in percent using the log convention. Contributions are in percentage points.

| Figure | Output files |
|---|---|
| 1. GDP response | response.csv, response_lines.csv, growth_since_2026.csv, growth_gap.csv |
| 2. Forecasts and growth distributions | temperature.csv, levels.csv, windows.csv, scenarios.csv |
| 3. Temperature forecast and accuracy | T.csv, verification.csv, accuracy.csv, hindcasts.csv, expanding.csv |
| 4. Growth samples | growth.csv, sampling.csv |
| 5. Shock construction | T.csv, shock_example.csv |
| 6. Historical adjustment | growth.csv, sums.csv |
| 7. Annual contributions | annual.csv, sums.csv |
| 8. Candidate tests | all_designs.csv, prospective_designs.csv |
| 9. Threshold and background growth | strikes.csv, figure9c.csv |
| 10. Contributions over the test period | shock_years.csv, bridge.csv, historical_windows.csv, parts.csv |
| 11. Conditional test | known_2027.csv, triggers.csv |
| 12. Sensitivity tests | figure12.csv, design_distributions.csv, summary.csv, all-tests.csv |

## Data and version

The supplied inputs are the November 2026 [World Bank series](https://data.worldbank.org/indicator/NY.GDP.PCAP.PP.KD), [NOAA global anomalies](https://www.ncei.noaa.gov/access/monitoring/climate-at-a-glance/global/time-series), [ONI](https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt) and [RONI](https://www.cpc.ncep.noaa.gov/data/indices/RONI.ascii.txt). The annual observations in the temperature series end in 2025. Code is under the [MIT license](LICENSE). Data retain their original terms, including [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) for World Bank WDI.
