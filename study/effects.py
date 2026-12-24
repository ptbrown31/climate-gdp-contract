"""Independent level calculation for the annual growth checks."""

import numpy as np


def response(theta: np.ndarray, h, beyond: str = "hold") -> np.ndarray:
    """theta at horizons ``h`` for each IRF row: (m, H+1) x (T,) -> (m, T); h<0 gives 0.

    Beyond the last estimated horizon: 'hold' keeps theta_H (the paper's responses do not
    mean-revert by year 10); 'zero' truncates to 0 (optional truncation).
    """
    theta = np.atleast_2d(np.asarray(theta, float))
    h = np.atleast_1d(np.asarray(h))
    H = theta.shape[1] - 1
    val = theta[:, np.clip(h, 0, H)]
    val[:, h < 0] = 0.0
    if beyond == "zero":
        val[:, h > H] = 0.0
    elif beyond != "hold":
        raise ValueError(beyond)
    return val


def effect_path(
    theta: np.ndarray,
    impulses: dict[int, np.ndarray | float],
    years,
    anchor: int | None = None,
    beyond: str = "hold",
) -> np.ndarray:
    """sum_tau theta_{t-tau} * impulse_tau for each calendar year t, in percent (100 x log).

    ``theta`` is (H+1,) or (m, H+1) (one IRF draw per Monte Carlo path); each impulse is a
    scalar or an (n,) array (one shock draw per path). With ``anchor`` A the path is
    expressed relative to year A: for shocks dated tau <= A the part of their effect
    already embedded in the observed anchor level, theta_{A-tau} * impulse_tau, is removed.
    Returns a 2-D array (max(m, n), len(years)).
    """
    years = np.asarray(list(years))
    out = 0.0
    for tau, imp in impulses.items():
        imp = np.asarray(imp, float).reshape(-1, 1)  # (k, 1)
        resp = response(theta, years - tau, beyond)  # (m, T)
        if anchor is not None and tau <= anchor:
            resp = resp - response(theta, [anchor - tau], beyond)  # (m, 1) broadcast
        out = out + imp * resp
    return np.atleast_2d(out)
