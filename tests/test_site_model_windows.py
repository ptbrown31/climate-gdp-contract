"""The page's in-browser model on the Letter's history-drawn design (analysis.WINDOWS, 14 Dec 2026), against the run.

``build_site_data.py --windows`` writes the design's bundle (site_tab/data/elnino_windows/) and, beside it, the run's
own statistic for a set of designs (tests/fixtures/site_model_windows_reference.npz). Node runs the page's model
(site_tab/js/elnino-model.js) on that bundle for each design: every path's M must land within the bundle's rounding of
the run's, with the same cutoff and error rates, and each row of the Letter's Table 3 that the page can set must give
the table's numbers. The page reads this bundle since it moved to this design in December 2026, and
tests/test_site_model.py keeps checking the IMF design's bundle, which it drew until then.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bk_elnino import wager as W  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "site_model_windows_reference.npz"
BASE = ROOT / "site_tab" / "data" / "elnino_windows"
BUNDLE = BASE / "model.json"
NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(NODE is None or not FIX.exists() or not BUNDLE.exists(),
                                reason="needs node and the output of build_site_data.py --windows")

# (fixture name, the page's settings for that design, end year)
CASES = [
    ("primary", {}, 2031),
    ("above", {"t27": "bin:above"}, 2031),              # the conditional contract (GT 2027 greater than 1.45 C)
    ("at_or_below", {"t27": "bin:at_or_below"}, 2031),
    ("panel", {"irf": "PWT_panel"}, 2031),
    ("bu", {"irf": "BU_ts"}, 2031),
    ("transitory", {"irf": "PWT_ts_transitory"}, 2031),
    ("wide", {"uncertainty": "wide"}, 2031),
    ("nw", {"uncertainty": "nw"}, 2031),
    ("point", {"uncertainty": "point"}, 2031),
    ("recent", {"scope": "recent"}, 2031),
    ("nofuture", {"future": "none"}, 2031),
    ("end2029", {"endYear": 2029}, 2029),
    ("end2035", {"endYear": 2035}, 2035),
    ("joined", {"record": "joined"}, 2031),
    ("hl10", {"halfLife": "10"}, 2031),
    ("hlinf", {"halfLife": "inf"}, 2031),
    ("years", {"draw": "years"}, 2031),
    ("smooth", {"smooth": 0.5}, 2031),
    ("years_smooth", {"draw": "years", "smooth": 0.5}, 2031),
    ("joined_smooth_end2033", {"record": "joined", "smooth": 0.5, "endYear": 2033}, 2033),
    ("raw", {"netting": False}, 2031),
    ("bu_years", {"irf": "BU_ts", "draw": "years", "record": "joined"}, 2031),
    ("end2036", {"endYear": 2036}, 2036),
    ("end2037", {"endYear": 2037}, 2037),                # the scan's last end year, on the same paths carried on
    ("from2027", {"from": 2027}, 2031),                  # Table 3's "Growth from 2027"
    ("from2027_end2028", {"from": 2027, "endYear": 2028}, 2028),
    ("from2027_years_smooth", {"from": 2027, "draw": "years", "smooth": 0.5}, 2031),
    ("years_smooth_end2037", {"draw": "years", "smooth": 0.5, "endYear": 2037}, 2037),
]
# The bundle stores the paths' inputs at int16 precision. Smoothing adds the run's normals at that precision, and the
# Barro-Ursua estimate's draws are stored more coarsely than the time series' (their range is wider), an error the
# netting adds up over each drawn year; the rest lands within 0.002 points.
TOL = {"smooth": 0.004, "years_smooth": 0.004, "joined_smooth_end2033": 0.004, "bu_years": 0.004,
       "from2027_years_smooth": 0.004, "years_smooth_end2037": 0.006}


def run_cases(tmp_path, cases):
    (tmp_path / "cases.json").write_text(json.dumps(cases))
    run = subprocess.run([NODE, str(ROOT / "tests" / "site_model_check.js"), str(tmp_path)], capture_output=True,
                         text=True, timeout=900, env={**os.environ, "SITE_MODEL_BASE": str(BASE)})
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


def test_page_model_replays_the_run(tmp_path):
    ref = np.load(FIX)
    for name, _, _ in CASES:
        for v in ("m0", "m1"):
            ref[f"{name}_{v}"].astype("<f8").tofile(tmp_path / f"{name}_{v}.bin")
    got = run_cases(tmp_path, [{"name": n, "settings": s, "E": e} for n, s, e in CASES])
    for name, _, _ in CASES:
        g, tol = got[name], TOL.get(name, 0.002)
        assert g["maxdiff0"] < tol and g["maxdiff1"] < tol, (name, g["maxdiff0"], g["maxdiff1"])
        oc = W.youden_threshold(ref[f"{name}_m0"], ref[f"{name}_m1"])
        y = g["youden"]
        assert abs(y["threshold"] - oc.threshold) < 0.02, (name, y["threshold"], oc.threshold)
        at = W.evaluate(ref[f"{name}_m0"], ref[f"{name}_m1"], y["threshold"])
        assert abs(y["sensitivity"] - at.sensitivity) < 5e-4, (name, y["sensitivity"], at.sensitivity)
        assert abs(y["falsePositive"] - at.false_positive) < 5e-4, (name, y["falsePositive"], at.false_positive)
        assert abs(y["sensitivity"] - y["falsePositive"] - oc.youden_j) < 0.0025, (name, y, oc.youden_j)


def test_table_3_rows_match_the_page_model(tmp_path):
    """Each row of the Letter's Table 3 (Fig. 9) that the page can set gives the table's numbers at that row's
    settings: each view's chance of Yes at the strike, the best threshold and J."""
    model = json.loads(BUNDLE.read_text())
    table = model["published"]["sensitivity"]
    rows = table["rows"]
    assert all(r["settings"] is not None for r in rows), "every row of Table 3 can be set on the page's controls"
    assert model["defaults"]["strike"] == table["strike"]
    got = run_cases(tmp_path, [{"name": f"row{i}", "settings": r["settings"],
                                "E": r["settings"].get("endYear", model["endYear"])} for i, r in enumerate(rows)])
    for i, r in enumerate(rows):
        g, y = got[f"row{i}"], got[f"row{i}"]["youden"]
        assert abs(g["pYes0"] - r["p_yes_no_effect_at_strike"]) < 2e-3, (r["label"], g["pYes0"])
        assert abs(g["pYes1"] - r["p_yes_paper_at_strike"]) < 2e-3, (r["label"], g["pYes1"])
        assert abs(y["growth"] - r["threshold_growth_pp"]) < 0.01, (r["label"], y["growth"])
        assert abs(y["sensitivity"] - y["falsePositive"] - r["youden_j"]) < 2e-3, (r["label"], y)


def test_page_opens_on_the_letters_contract():
    """The page opens on the plain contract at the Letter's strike (the best threshold rounded to 0.1, Patrick,
    14 Dec 2026), over all 2027 outcomes, with the background the Letter draws."""
    model = json.loads(BUNDLE.read_text())
    d, pub = model["defaults"], model["published"]
    assert model["design"] == "windows"
    assert d["t27"] == "forecast" and d["strike"] == pub["plain"]["strike"] == model["ladder"]["strikes"][0]
    assert d["strike"] == round(pub["contract"]["threshold_growth_equivalent_pp"], 1)
    assert (d["record"], d["halfLife"], d["draw"], d["smooth"], d["netting"]) == ("wdi", "20", "window", 0.0, True)
    assert d["endYear"] == model["endYear"]
    assert [s["side"] for s in pub["sides"]] == ["above", "at_or_below"]
    assert model["paths"]["binOrder"] == ["above", "at_or_below"]


WINDOW_TABLE_JS = r"""
const fs = require('fs');
const M = require(process.argv[1]);
const io = { json: f => Promise.resolve(JSON.parse(fs.readFileSync(f, 'utf8'))),
  bin: f => { const b = fs.readFileSync(f); return Promise.resolve(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength)); } };
M.load(process.argv[2], io).then(m => {
  const S = Object.assign({}, m.meta.defaults), P = m.meta.published.windows;
  process.stdout.write(JSON.stringify({ page: m.windowTable(S, P.length), run: P.rows,
                                        background: m.meta.published.contract.background_pp }));
});
"""


def test_window_table_matches_the_run():
    """The windows figure draws the page's own table of windows: each window's span, average growth, weight and the
    paper's effect on it must be the run's, and their weighted mean the no-effect view's mean."""
    run = subprocess.run([NODE, "-e", WINDOW_TABLE_JS, str(ROOT / "site_tab" / "js" / "elnino-model.js"), str(BASE)],
                         capture_output=True, text=True, timeout=300)
    assert run.returncode == 0, run.stderr
    out = json.loads(run.stdout)
    page, ref = out["page"], out["run"]
    assert len(page) == len(ref) == 31
    for a, b in zip(page, ref):
        assert (a["start"], a["end"]) == (b["start"], b["end"])
        for k in ("average", "weight", "paper"):
            assert abs(a[k] - b[k]) < 1e-5, (a["end"], k, a[k], b[k])
    assert abs(sum(r["weight"] for r in page) - 1) < 1e-9
    assert abs(sum(r["weight"] * r["average"] for r in page) - out["background"]) < 1e-4
