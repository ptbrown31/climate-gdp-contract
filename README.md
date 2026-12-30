# An ex ante hypothesis test of large economic damage from global warming

Patrick T. Brown · January 2027 · [Interactive article](https://weather.weatherclimatehumansystems.org/climate-gdp.html) · [Preprint](https://weather.weatherclimatehumansystems.org/assets/Brown_2026_climate_GDP_preprint.pdf) · [Research brief](https://weather.weatherclimatehumansystems.org/assets/Brown_2026_climate_GDP_research_brief.pdf)

*Draft for January 2027. The 2026 temperature anomaly and the 2027 forecast are placeholders until NOAA and Berkeley Earth release their values.*

This repository holds the code and data for a hypothesis test of Bilal and Känzig’s (2026) estimate and for the ForecastEx contract based on it. I am employed by Trend Analytics, LLC, a subsidiary of Interactive Brokers Group, which owns and operates ForecastEx.

**Will world real GDP per capita grow by more than 1.6% per year, on average, from 2026 to 2031?** The comparison uses the World Bank world aggregate at purchasing power parity in constant 2021 international dollars. The annual rate is 100 times the natural log change divided by five. Growth exactly at 1.6% counts as No. The conditional version requires NOAA's reported 2027 anomaly to exceed 1.35°C.

| Temperature influence | Mean annual growth | Above 1.6% | At or below 1.6% |
|---|---:|---:|---:|
| Negligible | 2.01% | 84% | 16% |
| Large (Bilal and Känzig’s (2026) estimate) | 0.84% | 15% | 85% |

The two rows give the probability of each outcome conditional on a model. Youden’s J is the difference in the unrounded probabilities of Yes, approximately 0.69.

## Effect of temperature on growth

Bilal and Känzig (2026) estimate how GDP per capita responds to a 1°C temperature shock. Global temperature stays elevated after a shock, so this response includes the effect of the warmth that follows. study/response.py calculates the response to a transitory shock, which raises temperature for only one year, with the method in their Appendix B.4. simulate.py compares the result with the values in their replication files for Figure B.5. The loss from a transitory shock peaks at 6.4% after five years, and the loss from a shock peaks at 12.1% after six years.

The contribution of temperature to growth in a year is the sum, over that year and the ten preceding years, of the change in temperature from the year before multiplied by the response to a 1°C transitory shock at the corresponding lag. The same calculation gives the contribution removed from historical growth and the contribution added to projected growth. [response.csv](tables/response.csv) holds both responses, the temperature response and the 90% and 95% ranges. Its lasting columns give the running sum of the response to a transitory shock, which is the effect of a 1°C increase in temperature that persists. check_response.py compares the calculation with the authors’ files, and [response_checks.csv](tables/response_checks.csv) lists the largest differences.

### Results of Bilal and Känzig (2026) in this repository

| Result in their paper | Calculation here | Comparison with their files |
|---|---|---|
| Responses of temperature and GDP to a shock (Fig. III) | study/lp.py, study/response.py | [response_checks.csv](tables/response_checks.csv) |
| Response to a transitory shock (Appendix B.4, Fig. B.5) | study/response.py | [response_checks.csv](tables/response_checks.csv) |
| Bootstrap ranges with fixed and with resampled shocks | study/lp.py | [response_checks.csv](tables/response_checks.csv) |
| Damage function and growth model (Sections V and VI, Figs. XIII and XIV) | study/model.py, growth_model.py | [growth_model_checks.csv](tables/growth_model_checks.csv) |
| Country panel and 1860–2019 estimates (Figs. III and IV) | simulate.py | Read from their files |

### Another response to temperature

another_response.py runs the test with another estimate. After reproduce.py has finished, run

    python another_response.py response.csv

The file has one row for each year from 0 to 10 after a shock and the columns h, temperature (°C) and shock (effect on GDP per capita, percent). A file with the columns h and transitory gives the response to a 1°C transitory shock directly. The program prints mean growth, the probability of growth above 1.6% and J for the new estimate, next to the main estimate and the other estimates in Bilal and Känzig (2026). The bootstrap draws of the main estimate are shifted to center on the new response.

## Temperature inputs and test selection

*Draft for January 2027. The 2026 anomaly and the 2027 forecast are placeholders until NOAA and Berkeley Earth release their values. The contract terms will be final once the contract is listed.*

NOAA’s 2026 anomaly is 1.25°C. The 2027 forecast is the [Berkeley Earth forecast](https://berkeleyearth.org/archive/temperature-reports/) converted to the NOAA scale, a normal distribution with mean 1.48734°C and standard deviation 0.09306°C. [The input file](inputs/forecast.json) holds these values.

conversion.py converts the forecast. It takes the annual land–ocean anomalies of both datasets and the Berkeley Earth draws, adds the mean 2007–2026 NOAA minus Berkeley Earth offset, and reports rolling errors based on the preceding 20 years. Add conversion error only if it is independent of the uncertainty already in the forecast. reproduce.py does not run this utility. To compare the variability of the two records and calculate the error in the conversion, download the [Berkeley Earth annual summary](https://berkeleyearth.org/data/) and run `python berkeley_check.py Land_and_Ocean_summary.txt`.

For 2028 onward, fit a linear warming trend and first-order persistence to 2002–2026. Simulate 50,000 paths using the centered residuals with replacement. The same 2027 draws and response indices enter all 91 fitting-length comparisons.

### Choosing the historical fitting period

[Figure 3b](tables/accuracy.csv) compares fitting periods of 10–100 years. Each of the five qualifying strong El Niño years since 1970 (1973, 1983, 1992, 1998 and 2016) has a December–February RONI of at least 1.5°C and four subsequent observations. Fit each model through the preceding year, initialize with the observed anomaly in the event year, and predict the next four years without using subsequent observations. The sample contains five events and 20 forecast errors. The errors within each event are related.

The 25-year fit minimizes root mean squared error. The 35-year fit minimizes mean absolute error. The 13 lowest root mean squared errors occur at 24–36 years. The baseline uses 25 years, which has the lowest root mean squared error and best represents the current rate of warming. The results do not establish a uniquely best fitting period.

### Selecting contract parameters

[summary.csv](tables/summary.csv) repeats the search for each fitting length in Figure 3b. Every length from 11 through 44 years selects 2026–2031 and 1.6%. The full grid has 520 combinations of base year (2024–2027), end year (2028–2037) and growth threshold (1.0–2.2% in 0.1-point increments). Rank by unrounded J and select among the 260 prospective tests with base year 2026 or 2027. The 25-year choice ranks fifth overall and first among those 260. The complete [47,320-row grid](tables/all-tests.csv) includes both sets.

[Figure 11](tables/sensitivity.csv) changes one input or step at a time. Three rows use Bilal and Känzig’s (2026) other main estimates (a panel of countries over 1960–2019, and world GDP and a panel over 1860–2019), three re-estimate the response over other years, and two re-estimate it with NOAA temperatures or with World Bank GDP at market exchange rates. Others draw the response from a bootstrap that also resamples the shocks, end the response to a transitory shock after year eight, or let the year-ten effect last for 30 more years. Two rows replace the fitted trend after 2027 ([forced.csv](tables/forced.csv)). One follows the CMIP6 mean for SSP2-4.5 from the [KNMI Climate Explorer](https://climexp.knmi.nl) ([input file](inputs/CMIP6-SSP245.csv)), aligned with NOAA over 2017–2026. The other warms by 0.35°C per decade from 2015.

growth_model.py replaces the calculation with Bilal and Känzig’s (2026) damage function and growth model, using one damage function for each of the 4,000 bootstrap responses, centered on their country-panel estimate as in their paper. [growth_model.csv](tables/growth_model.csv) gives the annual contribution to growth, and [growth_model_checks.csv](tables/growth_model_checks.csv) compares the calculation with their output losses under 2°C of further warming and with their estimates for past warming (25% by 2019 and 32% by 2040), which their code calculates as the share of output lost.

imf.py calculates growth in world GDP per capita from the International Monetary Fund’s October 2026 forecast and the average error of its earlier five-year forecasts ([imf.csv](tables/imf.csv), [imf_errors.csv](tables/imf_errors.csv)).

[text_checks.csv](tables/text_checks.csv) contains further checks quoted in the text. They cover the standard deviation of the 2027 forecast, the mean forecast error in each year after an El Niño, the variability and persistence of the simulated temperatures, the share of the projected effect from temperatures already observed, the error rates of the test, the resampled history, and the comparison of World Bank and Penn World Table growth. [uncertainty.csv](tables/uncertainty.csv) gives the standard deviation of mean growth over 2026–2031 from background growth, the GDP response and future temperature, with the other two held at their means.

| Years used to fit temperature | Base | End | Optimal threshold |
|---|---:|---:|---:|
| 10 | 2026 | 2037 | 1.9% |
| 11–44 | 2026 | 2031 | 1.6% |
| 45–84 | 2026 | 2030 | 1.5% |
| 85–100 | 2026 | 2031 | 1.6% |

All fits from 24 to 36 years select the same terms. Across all 91 fits the largest gain in J from changing the terms is 0.032 at 10 years. In summary.csv, fixed_J evaluates 2026–2031 and 1.6% under the indicated fit, best_J gives the highest prospective J, and lost_J is their difference.

## Explore the eleven figures

Open [web/index.html](web/index.html) in a browser after downloading the repository. This works offline. Each of the 31 overlapping five-year periods from 1990–2025 receives equal weight. The simulation crosses every period with the same 50,000 joint draws of temperature and the GDP response. Each path uses a complete curve sampled with replacement from the 4,000 estimates. Its historical adjustment and projection share that curve. Each band in Figure 2 spans the 5th to 95th percentile of the indicated quantity at that date.

Figures 1, 2 and 6 use the same response. Select a year in Figure 1 to trace the effect of its change in temperature. Figure 5 shows how the response to a transitory shock and the response to a shock are related. Figures 6a and 6b show the influence of temperature on annual growth. Summing each column of Figure 6c gives the annual contribution in Figure 6b. Summing a row over 2027–2031 gives a bar in Figure 8a and the 2031 endpoint in Figure 1c. The combined contribution is −8.83 percentage points. Removing the historical contribution of −3.00 points leaves a gap of −5.83 points, or −1.17 per year. [warming.csv](tables/warming.csv) divides both contributions into the effect of steady warming at a linear trend and the effect of the fluctuations around it, as in Figure 8b.

In Figure 2, the **Background growth** slider shifts both expectations by the same number of percentage points each year after 2026, from −3 to +3 points. The default view keeps the contract threshold fixed at 1.6%. **Follow the best threshold** shows a hypothetical alternative maximizing J on the translated grid. Raising background growth by half a point moves the best threshold from 1.6% to 2.1%. Holding the threshold fixed changes the probabilities to 90% and 40%. Moving it to 2.1% returns the probabilities to 84% and 15%.

An increase of 0.8 points per year raises the probabilities of exceeding 1.6% to 97% and 57%. The response scale changes the same draw in the historical adjustment and projection. At zero the distributions coincide and all thresholds tie. Two rows of Figure 11 evaluate shifts of half a point at the proposed threshold.

## Reproduce the results

Use Python 3.13 in a fresh environment. From the repository root run

    python3 -m venv .venv
    . .venv/bin/activate
    python -m pip install -r requirements.txt
    python reproduce.py

The run verifies the seven supplied files using [inputs.sha256](inputs.sha256), then downloads nine files from a pinned [commit of the replication files of Bilal and Känzig (2026)](https://github.com/dkaenzig/micc_replication/tree/2425cebfa85772441d3f0672b9bdb301c42131a2) and checks their hashes. The run saves the files in the proof directory. Subsequent runs work offline. A full run takes two to six minutes and 3 GB of memory. [Bilal and Känzig (2026)](https://doi.org/10.1093/qje/qjag011) provide the response to a shock and the method for the response to a transitory shock. The projection from a sequence of temperatures and the growth test are extensions in this preprint.

The pipeline re-estimates six GDP responses using 4,000 wild bootstrap draws (seed 123), reads the other three main estimates of Bilal and Känzig (2026) from their files, repeats the main one with resampled shocks, simulates paths, rebuilds the tables and compares them with the published results. The fitting-period search uses a temporary compiled copy of count.c if a C compiler is installed. A NumPy fallback runs without a compiler. The inputs and random seeds are included.

For an independent check of the interactive calculations on the saved draws, run `node test.js` with Node.js 20 or later. This tests the two threshold modes, growth and temperature edits, all nine estimates, and intermediate response magnitudes.

## Figure data

The [tables](tables) directory contains the published numerical results. A fresh run writes its outputs to results/. N or 0 denotes negligible temperature influence and L or 1 large temperature influence. Probabilities are fractions. Growth is in percent using the log convention. Contributions are in percentage points.

| Figure | Output files |
|---|---|
| 1. GDP response | response.csv, response_lines.csv, growth_since_2026.csv, growth_gap.csv |
| 2. Expectations and growth distributions | temperature.csv, levels.csv, windows.csv, scenarios.csv, estimates.csv |
| 3. Temperature forecast and accuracy | T.csv, verification.csv, accuracy.csv, hindcasts.csv, expanding.csv, summary.csv, all-tests.csv |
| 4. Growth samples | growth.csv, sampling.csv |
| 5. The two responses | response.csv |
| 6. Annual contributions | growth.csv, sums.csv, annual.csv |
| 7. Candidate tests | all_designs.csv, prospective_designs.csv |
| 8. Contributions over the test period | year_contributions.csv, years.csv, bridge.csv, warming.csv, historical_windows.csv, parts.csv |
| 9. Threshold | strikes.csv |
| 10. Conditional test | known_2027.csv, triggers.csv |
| 11. Sensitivity tests | sensitivity.csv, estimates.csv, growth_model.csv, imf.csv, later.csv |

## Data and version

The supplied inputs are the November 2026 [World Bank series](https://data.worldbank.org/indicator/NY.GDP.PCAP.PP.KD), the International Monetary Fund’s [World Economic Outlook](https://www.imf.org/en/Publications/WEO) databases, [NOAA global anomalies](https://www.ncei.noaa.gov/access/monitoring/climate-at-a-glance/global/time-series) and [RONI](https://www.cpc.ncep.noaa.gov/data/indices/RONI.ascii.txt). The annual temperature series ends in 2025, and forecast.json holds the 2026 anomaly. Code is under the [MIT license](LICENSE). study/lp.py, study/response.py and study/model.py adapt Bilal and Känzig’s (2026) [replication code](https://github.com/dkaenzig/micc_replication) (BSD 3-Clause), and the tables and web page include results derived from their data (CC BY 4.0). [THIRD_PARTY.md](THIRD_PARTY.md) gives their license terms and the citation of their article. Data keep the terms of their sources, including [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) for World Bank WDI.
