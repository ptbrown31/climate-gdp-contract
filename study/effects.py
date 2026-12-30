"""Independent level calculation for the annual growth checks."""

import numpy as np


def response(lasting: np.ndarray, h) -> np.ndarray:
    """Response at horizons ``h`` for each row: (m, H+1) x (T,) -> (m, T); h<0 gives 0.

    lasting is the response to a lasting change in temperature, the running sum of the response to a transitory
    shock. A transitory shock has no further effect after the last estimated horizon, so the response stays at
    its value in that year.
    """
    lasting = np.atleast_2d(np.asarray(lasting, float))
    h = np.atleast_1d(np.asarray(h))
    H = lasting.shape[1] - 1
    val = lasting[:, np.clip(h, 0, H)]
    val[:, h < 0] = 0.0
    return val


def effect_path(
    lasting: np.ndarray,
    changes: dict[int, np.ndarray | float],
    years,
    anchor: int | None = None,
) -> np.ndarray:
    """Effect of the yearly changes in temperature on the level of GDP in each year, in percent (100 x log).

    ``lasting`` is (H+1,) or (m, H+1), one response per simulated path. Each change in temperature is a scalar
    or an (n,) array, one value per path. With ``anchor`` the effect is expressed relative to that year.
    Returns a 2-D array (max(m, n), len(years)).
    """
    years = np.asarray(list(years))
    out = 0.0
    for year, change in changes.items():
        change = np.asarray(change, float).reshape(-1, 1)  # (k, 1)
        resp = response(lasting, years - year)  # (m, T)
        if anchor is not None and year <= anchor:
            resp = resp - response(lasting, [anchor - year])  # (m, 1) broadcast
        out = out + change * resp
    return np.atleast_2d(out)
