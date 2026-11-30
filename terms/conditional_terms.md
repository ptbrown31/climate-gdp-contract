# World GDP per Capita Growth, Conditional on NOAA's 2027 Global Temperature above 1.45 °C (ZGTWGDPC): Contract Terms and Conditions

*Draft for comment, 2026-11-30. Proposed by Patrick T. Brown for listing on ForecastEx, in the layout of ForecastEx's published contract terms; ForecastEx sets the final wording, product codes, listings and thresholds. The end year, the thresholds and the chances are indicative and refresh monthly with the analysis until the terms freeze in mid-January 2027.*

## Proposed terms

**Sample Question:** If NOAA's 2027 global temperature is greater than [threshold] °C, will world GDP per capita grow by more than [##]% a year, on average, from 2026 to 2031?

**Variables:** [threshold] is a threshold of ForecastEx's Global Temperature contract (GT) for 2027, in °C above the 1901–2000 average (1.45 °C in the proposed listing). [##] is the growth threshold, in percent a year.

**Product Code:** ZGTWGDPC (proposed; ForecastEx assigns product codes).

**Instructions:** This is a conditional contract and works as ForecastEx's conditional contracts do (ZUNRUSR and ZSENMUSR among them). It lists at the threshold of the plain contract (WGDPC). At the Conversion Time, if NOAA's 2027 value is greater than [threshold], positions convert into the WGDPC contract with the same threshold, at the same cost basis; if not, they are refunded at cost, and fees are not refunded. Converted positions then resolve as WGDPC contracts. This contract is not subject to early Resolution.

**Conditioning Event:** The final resolution of ForecastEx's GT contract for 2027 at [threshold]. The condition is met if it resolves Yes, that is, if NOAA's 2027 value is greater than [threshold]. GT resolves on NOAA's 2027 annual global temperature, the January–December mean of global land and ocean surface temperature (NOAAGlobalTemp) in NOAA's annual global climate report, in °C above the 1901–2000 average as first published to two decimals (https://data.forecastex.com/regulatory/GTTermsandConditions.pdf). ForecastEx's Annual Global Temperature Threshold contract (GTTA) states temperatures against 1850–1900 instead. For scale, NOAA's 2024 value, the record so far, is 1.25 °C.

**Conversion Time:** The Resolution Time of the GT 2027 contract, 10:00 AM CT on the day NOAA publishes its 2027 value. ForecastEx lists GT 2027 to resolve on 14 January 2028. If NOAA is late, Conversion waits under GT's Delay by Source Agency provision. No other dataset stands in.

**Underlying (after Conversion):** Average annual growth of world GDP per capita from 2026 to 2031, computed as 100 × ln(GDP per capita in 2031 ÷ GDP per capita in 2026) ÷ 5 and not rounded. GDP per capita is the WDI series NY.GDP.PCAP.PP.KD (GDP per capita, PPP, constant 2021 international $) for the World aggregate (code WLD), available at https://api.worldbank.org/v2/country/WLD/indicator/NY.GDP.PCAP.PP.KD?format=json&per_page=500 (the indicator's page, https://data.worldbank.org/indicator/NY.GDP.PCAP.PP.KD?locations=1W, shows the same series). Both years come from the WDI version current at the Resolution Time, so a revision of levels or a new price-comparison (PPP) base that moves both years cancels out. The contract resolves Yes if growth is strictly greater than [##]% a year, and No otherwise. No other GDP series, estimate or projection is used. Links are given for information; the Source Agency may publish the data elsewhere.

**Source Agencies:** NOAA National Centers for Environmental Information, through ForecastEx's GT contract (the Conditioning Event); World Bank, World Development Indicators (the Underlying).

**Minimum Tick:** $0.01.

**Listing Cycle:** One contract, proposed to list right after NOAA publishes its 2026 annual global temperature (expected mid-January 2027), alongside the plain contract (WGDPC). ForecastEx lists expirations at its discretion.

**Thresholds:** The proposed GT threshold is 1.45 °C, a listed GT 2027 strike. The proposed growth threshold is 1.1% a year, the same as WGDPC, so the two contracts' prices compare at one threshold and conditional positions convert into the one WGDPC contract. ForecastEx lists thresholds at its discretion.

**Position Accountability:** 250,000 contracts in any one Forecast Market (ForecastEx's standard level).

**Last Trading Time:** The Conversion Time. Converted positions go on trading as WGDPC contracts.

**Payout Criteria:** Positions refunded at the Conversion Time receive their cost; fees are not refunded. Converted positions settle as WGDPC contracts. Each contract settles at $1.00 or $0.00. If the outcome is Yes, each Yes contract receives $1.00 and each No contract $0.00; if it is No, each No contract receives $1.00 and each Yes contract $0.00.

**Incentive Coupon:** Positions earn ForecastEx's monthly incentive coupon, based on the contract's daily settlement value, at no less than the minimum rate set in ForecastEx Rule 612(c).

**Resolution Time:** For converted positions, the WGDPC Resolution Time applies, 1 October 2032, 10:00 AM CT (proposed). The WDI series is read once at that time; the response, its lastupdated date and the growth computed from it are published with these terms.

**Changes in Resolution Time:** GT's terms govern the Conversion Time, so a delay by NOAA delays Conversion. ForecastEx's standard provisions apply to the Resolution Time of converted positions, with the World Bank as the Source Agency. If the World Bank delays the data, Resolution waits for them; if it changes its release schedule, ForecastEx may move the Resolution Time to match; and ForecastEx may open its event review under Rule 415, which can delay Conversion or Resolution. ForecastEx posts a public notice in each case. For converted positions, if the WDI version current at the Resolution Time has no value for 2026 or 2031, the Resolution Time moves to 10:00 AM CT on the first business day of the next month, and so on each month until the version current at that time has both years. If the World Bank has discontinued the series, ForecastEx resolves the contract under its event review (Rule 415).

**Expiration Time:** If the condition is not met, the Conversion Time; if it is met, the Resolution Time.

**Settlement Time:** Under ForecastEx Rule 603(b)(3), settlement takes place at 1:00 PM CT on the day of Resolution if Resolution comes before noon CT, and at 1:00 PM CT the following day otherwise.

**Trading Restrictions:** Under ForecastEx Rule 509(h), no one may trade this contract who has material non-public information about it, is an employee of either Source Agency, or has any direct or indirect influence over its outcome.

## Notes for comment (not part of the exchange terms)

### What the contract tests

Bilal and Känzig (2026) estimate that a 1 °C global temperature shock lowers world GDP per capita by about 12% six years later. Applied to the temperature shocks since 2015, their estimate predicts growth of about 0.5% a year from 2026 to 2031, against 1.6% with no temperature effect (the IMF's projection less its average past miss). A warmer 2027 means a bigger predicted shortfall. If the paper is right, the chance of Yes at 1.1% is 15% when 2027 is greater than 1.45 °C and 24% when it is not. With no effect it is 87% either way. Together with the plain contract's price and GT's, this contract's price gives the market's chance of Yes on each side of 1.45 °C.

### The condition

| NOAA's 2027 value | Chance today | Threshold | Chance of Yes if no effect | Chance of Yes if the paper is right | J |
|---|---|---|---|---|---|
| Greater than 1.45 °C (this contract) | 66% | 1.1% | 87% | 15% | 0.72 |
| 1.45 °C or lower (not listed) | 34% | 1.1% | 87% | 24% | 0.62 |
| No condition (WGDPC) | 100% | 1.1% | 87% | 18% | 0.68 |

1.45 °C is a listed GT 2027 strike near the middle of the public forecasts of 2027, about 1.44 °C on NOAA's scale (Carbon Brief, November 2026, converted). This analysis's own forecast puts the chance that 2027 clears it at 66%. The growth rate that best separates the two views within the condition is 1.07% a year. Each chance comes from one of two sets of 50,000 simulated worlds (common random numbers, seed 20261017), one in which temperature shocks have no effect on GDP and one in which Bilal and Känzig's (2026) estimate holds. These terms never combine the two into one number.

For example, if NOAA's 2027 value is 1.55 °C, a position at 1.1% becomes a WGDPC 1.1% position at the same cost. At 1.45 °C or lower it is refunded at cost.

### Chance of Yes at other growth rates

| Growth rate | No condition: P(Yes) no effect / paper | Greater than 1.45 °C | 1.45 °C or lower (not listed) |
|---|---|---|---|
| 0.1% | 100% / 70% | 100% / 65% | 100% / 79% |
| 0.3% | 99% / 60% | 99% / 54% | 99% / 70% |
| 0.5% | 98% / 48% | 98% / 43% | 98% / 58% |
| 0.7% | 96% / 37% | 96% / 32% | 96% / 46% |
| 0.9% | 92% / 27% | 92% / 23% | 92% / 35% |
| 1.0% | 90% / 22% | 90% / 19% | 90% / 29% |
| **1.1%** | **87% / 18%** | **87% / 15%** | **87% / 24%** |
| 1.2% | 82% / 15% | 82% / 12% | 82% / 20% |
| 1.3% | 77% / 12% | 77% / 10% | 77% / 16% |
| 1.5% | 62% / 7% | 62% / 6% | 62% / 10% |
| 1.7% | 45% / 4% | 45% / 3% | 45% / 6% |
| 1.9% | 29% / 2% | 29% / 2% | 29% / 3% |
| 2.1% | 18% / 1% | 18% / 1% | 18% / 2% |

Each cell gives the chance of Yes if temperature shocks have no effect / if the paper is right. Only the threshold in bold lists, for this contract and the plain one. With no effect, 2027's temperature does not matter, so the first number is the same in every column.

### Timeline

| When | What happens |
|---|---|
| Now to mid-January 2027 | Comment period. The indicative numbers refresh monthly. |
| Mid-January 2027 | NOAA publishes its 2026 annual value and the terms freeze. The plain contract (WGDPC) and the conditional contract (ZGTWGDPC) list. |
| Mid-January 2028 | NOAA publishes its 2027 value, and ForecastEx's GT 2027 contract resolves on it. If 2027 is greater than 1.45 °C, conditional positions convert into WGDPC; if not, they are refunded at cost. |
| Mid-2032 | The World Bank publishes its first estimate for 2031. |
| 1 October 2032 | Resolution on the WDI version current that day, then settlement. |

### Data and code

Every number here comes from the analysis's latest run (outputs/results.json, 2026-11-30), and build_docs.py rewrites these terms from it at each monthly refresh until the freeze. The code, the published run and its data are at https://github.com/ptbrown31/climate-gdp-contract. The contract's page, https://weather.weatherclimatehumansystems.org/climate-gdp.html, re-runs the model in the browser with its main assumptions on controls. CONTRACT_TERMS.md sets out the full design, the reason for each choice and the objections we expect.
