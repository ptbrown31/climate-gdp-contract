"""Bilal and Känzig's (2026) structural model of output, used in the sensitivity tests.

The parameters are those of their paper. The damage function gives log productivity in each year after a
temperature change, and a neoclassical growth model with perfect foresight gives capital and output.
"""

from pathlib import Path
import numpy as np
import pandas as pd

TABLES = "2_model/tables/011326"
ALPHA, DELTA, RHO = 0.33, 0.08, 0.02
HORIZON = 300


def damage_parameters(upstream: Path) -> np.ndarray:
    """A, B and C in the World column of their published table."""
    return pd.read_csv(upstream / TABLES / "DamageParamers011326.csv", index_col=0)["World"][["A", "B", "C"]].to_numpy(float)


def damage_function(par: np.ndarray, n: int) -> np.ndarray:
    """Log productivity s years after a transitory shock of 1°C, zeta_s = A (exp(-B s) - exp(-C s)), one row per parameter set."""
    s, par = np.arange(n), np.atleast_2d(par)
    return par[:, [0]] * (np.exp(-par[:, [1]] * s) - np.exp(-par[:, [2]] * s))


def capital_matrix(n: int) -> np.ndarray:
    """Log-linear response of log capital in year i to log productivity in year j, as in EstimateAndSolve.m."""
    R = RHO + DELTA
    K = (ALPHA / R) ** (1 / (1 - ALPHA))
    Y = K**ALPHA
    E = Y - DELTA * K
    roots, vectors = np.linalg.eig(np.array([[RHO, -1.0], [-(1 - ALPHA) * E * R / K, 0.0]]))
    k = int(np.argmax(roots))  # the unstable root
    row, root = np.linalg.inv(vectors)[k], roots[k]
    kappa = -(RHO + row[0] / row[1])
    assert kappa > 0 and abs(root - (RHO + kappa)) < 1e-10
    i, j = np.arange(n, dtype=float)[:, None], np.arange(n, dtype=float)[None, :]
    J = np.exp(-root * j) * (np.exp((root + kappa) * np.minimum(i, j)) - 1) / (root + kappa)
    c = np.exp(-kappa * i) / K * (Y * np.exp(kappa * j) * (j <= i) - ((-row / row[1]) @ np.array([Y, E * R])) * J)
    c[0] = 0
    return c


def shock_to_output(temperature_response: np.ndarray, n: int) -> np.ndarray:
    """Matrix from a damage function to the response of log output to one temperature shock.

    The temperature response is extended beyond year 10 as in EstimateAndSolve.m, with the
    exponential decay fitted to its positive values in years 1 to 10.
    """
    later = temperature_response[1:]
    rate = np.mean(np.log(later[later > 0])) / np.mean(np.arange(1, 1 + (later > 0).sum()))
    path = np.r_[1.0, later, np.exp(rate * np.arange(len(temperature_response), n))]
    persistence = np.eye(n)
    for i in range(n):
        persistence[i, :i] = path[i - np.arange(i)]
    return (np.eye(n) + ALPHA * capital_matrix(n)) @ persistence


def fit_damage(responses: np.ndarray, temperature_response: np.ndarray) -> np.ndarray:
    """A, B and C fitted to each GDP response (log units, years 0-10) by their least-squares criterion."""
    to_output = shock_to_output(temperature_response, HORIZON)
    B = np.r_[np.linspace(0, 1.2, 121), np.linspace(1.25, 5, 40)]
    gap = np.r_[np.geomspace(0.004, 1, 40), 1.5, 2.5, 5]
    grid = np.array([(b, g) for b in B for g in gap])
    shapes = (damage_function(np.column_stack([np.ones(len(grid)), grid[:, 0], grid.sum(1)]), HORIZON) @ to_output.T)[:, :11]
    cross, square = responses @ shapes.T, (shapes**2).sum(1)
    A = np.clip(cross / square, -10, 10)
    k = ((responses**2).sum(1)[:, None] - 2 * A * cross + A**2 * square).argmin(1)
    return np.column_stack([A[np.arange(len(A)), k], grid[k, 0], grid[k].sum(1)])


def productivity(warming: np.ndarray, par: np.ndarray) -> np.ndarray:
    """Log productivity for each path of temperature relative to its first year.

    A temperature change first affects productivity in the next year, as in Counterfactual.m.
    """
    n = warming.shape[1]
    f = lambda x: np.fft.rfft(x, 2 * n, axis=1)
    out = np.fft.irfft(f(warming) * f(damage_function(par, n)), 2 * n, axis=1)
    return np.c_[np.zeros(len(warming)), out[:, : n - 1]]


def solve(z: np.ndarray) -> np.ndarray:
    """Effect on output, 100 times the log deviation, by Newton's method. z is log productivity, one row per path."""
    Z, beta = np.exp(z), 1 / (1 + RHO)
    KS = (ALPHA / (RHO + DELTA)) ** (1 / (1 - ALPHA))
    K = KS * np.exp(z @ capital_matrix(z.shape[1]).T)
    K[:, 0], K[:, -1] = KS, (ALPHA * Z[:, -1] / (RHO + DELTA)) ** (1 / (1 - ALPHA))
    for _ in range(40):
        q = ALPHA * Z * K ** (ALPHA - 1)
        C = (q / ALPHA * K + (1 - DELTA) * K)[:, :-1] - K[:, 1:]
        R, R1 = q + 1 - DELTA, (ALPHA - 1) * q / K
        g = C[:, 1:] - beta * R[:, 1:-1] * C[:, :-1]
        lo = -beta * R[:, 1:-1] * R[:, :-2]
        di = R[:, 1:-1] - beta * (R1[:, 1:-1] * C[:, :-1] - R[:, 1:-1])
        c, d = np.empty_like(di), np.empty_like(di)
        c[:, 0], d[:, 0] = -1 / di[:, 0], -g[:, 0] / di[:, 0]
        for i in range(1, di.shape[1]):
            w = di[:, i] - lo[:, i] * c[:, i - 1]
            c[:, i], d[:, i] = -1 / w, (-g[:, i] - lo[:, i] * d[:, i - 1]) / w
        step = np.empty_like(di)
        step[:, -1] = d[:, -1]
        for i in range(di.shape[1] - 2, -1, -1):
            step[:, i] = d[:, i] - c[:, i] * step[:, i + 1]
        K[:, 1:-1] *= 1 + np.clip(step / K[:, 1:-1], -0.3, 0.3)
        if np.abs(step).max() < 1e-8:
            return 100 * (z + ALPHA * np.log(K / KS))
    raise ArithmeticError("The growth model did not converge.")


def output_effect(path: np.ndarray, par: np.ndarray, block: int = 2500) -> np.ndarray:
    """Effect of temperature since the first year on output, 100 times the log deviation, for each path and year.

    Temperature stays at its last value after the path ends. The few damage functions that never fade (B = 0)
    have no steady state in 300 years, so they take the log-linear solution.
    """
    years = path.shape[1]
    out = np.empty_like(path)
    linear = np.eye(HORIZON) + ALPHA * capital_matrix(HORIZON)
    for k in range(0, len(path), block):
        x = path[k : k + block] - path[k : k + block, [0]]
        x = np.c_[x, np.repeat(x[:, [-1]], HORIZON - years, axis=1)]
        z = productivity(x, par[k : k + block])
        lasting = par[k : k + block, 1] == 0
        y = np.empty_like(z)
        y[~lasting] = solve(z[~lasting])
        y[lasting] = 100 * z[lasting] @ linear.T
        out[k : k + block] = y[:, :years]
    return out
