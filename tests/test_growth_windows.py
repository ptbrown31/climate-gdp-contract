"""Tests for the background drawn from history (baseline="windows", chosen 14 Dec 2026)."""
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from bk_elnino import growth_windows as GW

ROOT = Path(__file__).resolve().parents[1]
BK = ROOT / "data" / "external" / "micc_replication"
WDI = ROOT / "data" / "raw" / "wdi_gdppc_ppp" / "WLD_NY.GDP.PCAP.PP.KD.json"


def _toy_record(first=1991, last=2025, seed=0):
    rng = np.random.default_rng(seed)
    yrs = np.arange(first, last + 1)
    return GW.GrowthRecord("toy", pd.Series(2.0 + rng.normal(0, 1.2, len(yrs)), index=yrs), "toy")


def test_stretches_count_and_weights():
    rec = _toy_record()
    st = GW.stretches(rec, 5, 20.0)
    assert st.years.shape == (31, 5) and st.end[0] == 1995 and st.end[-1] == 2025
    assert np.isclose(st.weight.sum(), 1.0)
    w = dict(zip(st.end, st.weight))
    assert np.isclose(w[2005] / w[2025], 0.5) and np.isclose(w[1995] / w[2015], 0.5)
    assert np.allclose(st.growth, rec.growth.values[st.years - rec.first])
    eq = GW.stretches(rec, 5, float("inf"))
    assert np.allclose(eq.weight, 1 / 31)
    with pytest.raises(ValueError):
        GW.stretches(rec, 36, 20.0)


def test_unsmoothed_paths_are_historical_stretches():
    rec = _toy_record()
    years = np.arange(2026, 2036)
    D, null = GW.simulate_deviation(rec, 5, 2027, years, 4000, np.random.default_rng(1), smooth=0.0)
    st = GW.stretches(rec, 5, 20.0)
    assert np.isclose(null.mu, st.weight @ st.average)
    inc = np.diff(np.c_[np.zeros(len(D)), D], axis=1)
    assert np.allclose(inc[:, 0], 0) and np.allclose(inc[:, 6:], 0)          # 2026 and the years after 2031
    assert np.allclose(inc[:, 1:6] + null.mu, rec.growth.values[null.picks - rec.first])
    assert ((null.picks[:, 1:] - null.picks[:, :-1]) == 1).all()             # whole consecutive stretches
    # the statistic: growth 2026-2031 is the drawn stretch's average
    assert np.allclose(null.mu + (D[:, 5] - D[:, 0]) / 5, rec.growth.values[null.picks - rec.first].mean(axis=1))


def test_smoothing_keeps_weighted_mean_and_covariance():
    rec = _toy_record(seed=3)
    years = np.arange(2026, 2036)
    D, null = GW.simulate_deviation(rec, 5, 2027, years, 200_000, np.random.default_rng(2), smooth=0.5)
    g = np.diff(np.c_[np.zeros(len(D)), D], axis=1)[:, 1:6] + null.mu
    st = GW.stretches(rec, 5, 20.0)
    mean = st.weight @ st.growth
    C = (st.growth - mean).T @ ((st.growth - mean) * st.weight[:, None])
    assert np.allclose(g.mean(axis=0), mean, atol=0.02)
    assert np.allclose(np.cov(g, rowvar=False), C, atol=0.03)
    # continuous: far more distinct averages than stretches
    assert len(np.unique(np.round(g.mean(axis=1), 6))) > 1000


def test_single_years_draw():
    rec = _toy_record(seed=4)
    years = np.arange(2026, 2036)
    D, null = GW.simulate_deviation(rec, 5, 2027, years, 100_000, np.random.default_rng(5), draw="years", smooth=0.0)
    w = GW.recency_weights(rec.growth.index.values, rec.last, 20.0)
    assert np.isclose(null.mu, w @ rec.growth.values)
    g = np.diff(np.c_[np.zeros(len(D)), D], axis=1)[:, 1:6] + null.mu
    assert np.allclose(g, rec.growth.values[null.picks - rec.first])
    assert abs(np.corrcoef(null.picks[:, 0], null.picks[:, 1])[0, 1]) < 0.02   # independent pulls
    with pytest.raises(ValueError):
        GW.simulate_deviation(rec, 5, 2027, years, 10, np.random.default_rng(0), draw="blocks")


def test_stretch_must_fit_the_simulated_years():
    rec = _toy_record()
    with pytest.raises(ValueError):
        GW.simulate_deviation(rec, 5, 2033, np.arange(2026, 2036), 10, np.random.default_rng(0))


@pytest.mark.skipif(not (BK / "1_empirics/int/vardataL.csv").exists() or not WDI.exists(),
                    reason="replication growth files or WDI download missing")
def test_joined_record_uses_the_papers_growth():
    from bk_elnino import sources as S
    wdi, _ = S.read_wdi_json(WDI)
    rec = GW.joined_record(wdi, BK)
    g = rec.growth
    assert g.index.min() == 1860 and (np.diff(g.index) == 1).all()
    bu = S.read_bk_vardata(BK / "1_empirics/int/vardataL.csv")["dlnrgdppc_world_bud"]
    pwt = S.read_bk_vardata(BK / "1_empirics/int/vardataS.csv")["dlnrgdppc_world_pwt"]
    assert np.allclose(g.loc[1860:1960], bu.loc[1860:1960]) and np.allclose(g.loc[1961:1990], pwt.loc[1961:1990])
    w = GW.wdi_record(wdi)
    assert w.first == 1991 and np.allclose(g.loc[1991:], w.growth.loc[1991:])


# ----------------------------------------------------------------------------- the run's design

@pytest.fixture(scope="module")
def ctx():
    if not WDI.exists() or not (BK / "1_empirics").exists():
        pytest.skip("data not downloaded")
    from bk_elnino import analysis as A
    return A.load_context(nboot=400, seed=123)


def test_history_shocks_match_the_designs_shocks(ctx):
    from bk_elnino import analysis as A
    from bk_elnino import hamilton as H
    ss = A.shock_set(ctx, A.WINDOWS)
    long = H.shocks(ss.fit, ctx.noaa.loc[:A.ANCHOR])
    assert long.index.min() < 1900
    assert np.allclose(long.reindex(ss.shocks.index), ss.shocks)


def test_paper_world_nets_each_stretch_of_its_own_shocks(ctx):
    """Point response, fixed temperatures, no later shocks: m1 - m0 is the future effect less the paper's effect
    on the drawn stretch's own years."""
    from bk_elnino import analysis as A
    d = replace(A.WINDOWS, window=(2031, 2031), bg_smooth=0.0, irf_uncertainty=False, future_temps="none")
    sim = A.simulate(ctx, d, 2000, 7, T26=ctx.T26[0], T27=ctx.T27[0])
    rec = ctx.growth_records["wdi"]
    _, Ep = A.paper_effects_on_history(ctx, d, rec.first, rec.last)
    net = Ep[0][sim.null.picks - rec.first].sum(axis=1)
    F = A.statistic(sim.effect, sim.years, d.window, d.base_year)
    assert np.allclose(sim.m1 - sim.m0, F - net)
    assert np.ptp(net) > 1.0                                     # stretches differ in their shocks
    raw = A.simulate(ctx, replace(d, h1_background="raw"), 2000, 7, T26=ctx.T26[0], T27=ctx.T27[0])
    assert np.allclose(raw.m1 - raw.m0, F) and np.allclose(raw.m0, sim.m0)


def test_netting_uses_each_paths_response_draw(ctx):
    from bk_elnino import analysis as A
    d = replace(A.WINDOWS, window=(2031, 2031), bg_smooth=0.0, future_temps="none")
    sim = A.simulate(ctx, d, 3000, 11, T26=ctx.T26[0], T27=ctx.T27[0])
    rec = ctx.growth_records["wdi"]
    Ed, _ = A.paper_effects_on_history(ctx, d, rec.first, rec.last)
    idx = np.random.default_rng(11 + 1).integers(0, ctx.irfs[d.irf].draws.shape[0], size=3000)   # simulate's draw
    net = Ed[idx[:, None], sim.null.picks - rec.first].sum(axis=1)
    F = A.statistic(sim.effect, sim.years, d.window, d.base_year)
    assert np.allclose(sim.m1 - sim.m0, F - net)


def test_windows_design_end_to_end(ctx):
    from bk_elnino import analysis as A
    d = replace(A.WINDOWS, window=(2031, 2031))
    sim = A.simulate(ctx, d, 20_000, 20261017)
    st = GW.stretches(ctx.growth_records["wdi"], 5, 20.0)
    assert np.isclose(sim.null.mu, st.weight @ st.average)
    assert abs(np.median(sim.m0) / 5) < 0.3                                       # centred on the weighted mean
    assert (sim.m1 < sim.m0).mean() > 0.8                                         # the paper's world grows slower
    oc = sim.oc()
    assert 0.3 < oc.youden_j < 0.95
    assert d.bg_smooth == 0.0 and d.bg_record == "wdi" and d.bg_half_life == 20.0     # Patrick, 14 Dec 2026
    labels = [s["label"] for s in A.sensitivity_specs(d)]
    assert not any("IMF" in lab for lab in labels)                                  # the Letter drops the IMF
    assert "Joined record since 1860 (Barro–Ursúa, Penn World Table, World Bank)" in labels
    assert not any(lab.startswith("Trend from") for lab in labels)
    assert any(lab.startswith("Trend from") for lab in (s["label"] for s in A.sensitivity_specs(A.primary_design(2031))))
