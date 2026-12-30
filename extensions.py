"""Tables for Figures 8 and 10, evaluated on the main simulation draws."""

import pandas as pd
import numpy as np


def extend(F, a, args, compare_grid, components, cuts, drag, forecasts, grows, changes, B, E, C, grid, n, o, out, t, total, u, weather):
    L=E-B
    W=36-L
    z=int(np.flatnonzero(cuts==C)[0])
    adj = a - drag / L
    effects = {
        "observed": a,
        "past removed": adj,
        "projected": o,
        "historical": drag / L,
        "future": total / L,
        "net change": o - a,
    }
    frame = []
    for key, M in effects.items():
        line = dict(
            series=key,
            mean=M.mean(),
            p05=np.percentile(M, 5),
            median=np.median(M),
            p95=np.percentile(M, 95),
        )
        frame.append(line)
    pd.DataFrame(frame).to_csv(out / "bridge.csv", index=False)
    print(pd.DataFrame(frame).round(5))
    # Figure 8. Use the same future effect in each pair of simulations.
    # Average across the draws within each window, then give each window 1/W.
    future = total[:, None] / L
    assert adj.shape == o.shape == (n, W)
    assert np.allclose(o, adj + future, rtol=0, atol=1e-12)
    four = pd.DataFrame(
        dict(
            base_year=range(1990, 1990+W),
            final_year=range(1990+L, 2026),
            observed=a,
            adjusted=adj.mean(axis=0),
            observed_plus_future=(a + future).mean(axis=0),
            adjusted_plus_future=o.mean(axis=0),
        )
    )
    assert np.allclose(four.adjusted, grows.adjusted, rtol=0, atol=1e-12)
    assert np.allclose(
        four.observed_plus_future - four.observed, future.mean(), rtol=0, atol=1e-12
    )
    assert np.allclose(
        four.adjusted_plus_future - four.adjusted, future.mean(), rtol=0, atol=1e-12
    )
    assert np.allclose(four.adjusted.mean() - four.observed.mean(), -drag.mean() / L)
    assert np.allclose(four.adjusted_plus_future.mean(), o.mean())
    four.to_csv(out / "historical_windows.csv", index=False)
    print("Historical means", four.iloc[:, 2:].mean().to_dict())
    tr = []
    for v in grid:
        pick = t[2027] >= (v + 0.005)
        tr.append(
            dict(
                trigger=v,
                frequency=pick.mean(),
                below=(o[~pick] > C).mean(),
                median=np.median(o[pick]),
                **compare_grid(v, args, select=pick, charts=False),
            )
        )
    pd.DataFrame(tr).to_csv(out / "triggers.csv", index=False)

    # Forecast paths are affine in the 2027 input. Reuse the same response draw, later
    # annual forecast errors, and 2026 value in each comparison.
    def force(v):
        temp = weather(fixed=v)
        return forecasts(B,E,y=components(changes(temp))[1])

    low = force(1.25)[2]
    step = (force(1.75)[2] - low) / 0.50
    assert np.max(abs(total - low - step * (t[2027] - 1.25))) < 1.0e-10
    fixed = []
    for v in np.round(np.arange(1.20, 1.801, 0.01), 2):
        Tnew = low + step * (v - 1.25)
        growth_rates = a + (Tnew[:, None] - drag) / L
        if v in (1.3, 1.49, 1.6):
            assert np.max(abs(growth_rates - force(v)[1])) < 1.0e-10
        p0 = (a[:, None] > cuts).mean(0)
        p1 = np.stack([(growth_rates > k).mean() for k in cuts])
        gap = p0 - p1
        j = gap.argmax()
        fixed.append(
            dict(
                temp=v,
                best=cuts[j],
                J=gap[z],
                maximum=gap[j],
                loss=gap[j] - gap[z],
                p1=p1[z],
                **{"J%.1f" % k: g for k, g in zip(cuts, gap)},
            )
        )
    pd.DataFrame(fixed).to_csv(out / "known_2027.csv", index=False)
    # Contributions of the changes in temperature through 2026 and through 2027.
    earlier = {k: v if k <= 2027 else np.zeros(n) for k, v in u.items()}
    alt = components(earlier)[1]
    seen = components({k: v if k <= 2026 else np.zeros(n) for k, v in u.items()})[1]
    pd.DataFrame(
        [
            dict(
                year=y,
                all_changes=sum(F[k].mean() for k in range(B+1, y + 1)),
                through_2026=sum(seen[k].mean() for k in range(B+1, y + 1)),
                through_2027=sum(alt[k].mean() for k in range(B+1, y + 1)),
            )
            for y in range(B, E+1)
        ]
    ).to_csv(out / "later.csv", index=False)
