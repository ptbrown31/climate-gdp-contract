"""Response of GDP to a transitory temperature shock, following Appendix B.4 of Bilal and Känzig (2026).

Global temperature stays elevated for several years after a temperature shock, so the response of GDP to a shock
includes the effects of that later warmth. Their temperature response (Equation B.5) measures the warmth that
follows a shock. Solving the two responses for the effect of a shock that raises temperature by 1°C for only one
year gives the response to a transitory shock (their Figure B.5, after Sims 1986).
"""

import numpy as np
import pandas as pd


def temperature_response(df, spec, column):
    """Temperature 0-10 years after a shock, with the controls of the GDP regression and two lags of the change in temperature."""
    d = df.sort_index().loc[spec.start : spec.end]
    x, shock, rec, growth = d[column], d[spec.shock], d[spec.rec], d["lnrgdppc_world_pwt"].diff()
    controls = [shock, shock.shift(1), shock.shift(2), x.diff().shift(1), x.diff().shift(2)]
    controls += [rec, rec.shift(1), rec.shift(2), growth.shift(1), growth.shift(2)]
    controls += [pd.Series(np.arange(1.0, len(d) + 1), index=d.index), pd.Series(1.0, index=d.index)]
    out = []
    for h in range(spec.horizon + 1):
        z = pd.concat([x.shift(-h) - x.shift(1), *controls], axis=1).dropna().to_numpy(float)
        out.append(np.linalg.lstsq(z[:, 1:], z[:, 0], rcond=None)[0][0])
    return np.array(out)


def persistence(temperature):
    """Matrix whose column j is the temperature response to a shock in year j."""
    n = len(temperature)
    return np.array([[temperature[i - j] if i >= j else 0.0 for j in range(n)] for i in range(n)])


def transitory(response, temperature):
    """Effect on GDP 0-10 years after a 1°C transitory shock, one row per response."""
    return np.linalg.solve(persistence(temperature), np.atleast_2d(response).T).T


def lasting(response, temperature):
    """Effect on GDP 0-10 years after a lasting increase of 1°C, the running sum of the response to a transitory shock.

    Rounded to single precision, as stored for the web page, so that both calculations use the same numbers.
    """
    return np.cumsum(transitory(response, temperature), axis=1).astype("f4").astype(float)
