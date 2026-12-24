"""Convert the reconstructed draws and figure tables to the browser format."""

from pathlib import Path
import json, sys, base64
import pandas as pd
import numpy as np

base = Path(__file__).resolve().parent
orig = res = base / "results"
sys.path.insert(0, str(base))
from study import sources as S

v = np.load(res / "paths.npz")
tl = json.loads((orig / "timeline.json").read_text())
wdi, _ = S.read_wdi_json(base / "inputs/WDI.json")
T = v["history"]
design=json.loads((outdir := res / 'design.json').read_text())
f=design["forecast_coefficients"]
def blob(x):
    return base64.b64encode(x.astype("<f8").tobytes()).decode()


names = [
    "PWT_ts",
    "NOAA_letter",
    "PWT_ts_wdi",
    "short_PWT",
    "short_NOAA",
    "short_PPP",
    "short_both",
]
data = dict(
    n=len(v["idx"]),
    hist=T.tolist(),
    history=v["growth"].tolist(),
    base=wdi.loc[1990],
    b=v["b"].tolist(),
    r=v["r"].tolist(),
    f=f, design=design,
    theta=v["theta"].tolist(),
    published=tl["published"],
    idx=v["idx"].tolist(),
    weather=blob(v["forecast"][:6]),
    responses=[],
)
for name in names:
    m = np.load(res / (name + ".npy"))

    data["responses"].append(
        dict(
            key=name,
            point=(v["theta"] if name == "PWT_ts" else np.mean(m, axis=0)).tolist(),
            lo=np.quantile(m, 0.05, axis=0).tolist(),
            hi=np.quantile(m, 0.95, axis=0).tolist(),
            draws=blob(m),
        )
    )
data["checks"] = (
    pd.read_csv(res / "figure12.csv")
    .set_index("scenario")
    .loc[["Main"] + names[1:]]
    .yes1.tolist()
)


def table(file, folder=orig):
    return pd.read_csv(folder / (file + ".csv"))


def raw(q):
    return json.loads(q.to_json(orient="records", double_precision=14))


config = json.loads((orig / "assumptions.json").read_text())
oni = pd.read_csv(base / "inputs/ONI.txt", sep=r"\s+")
extra = dict(
    rank=raw(
        table("all_designs")[
            ["base", "final", "threshold", "mean_N", "mean_L", "yes_N", "yes_L", "J"]
        ]
    ),
    fixed=raw(table("known_2027")),
    verification=raw(table("verification")),
    later=raw(table("later").query("year<=2035")),
    mean24=config["mean2024"],
    strong=oni.query("SEAS=='DJF' and ANOM>=1.5").YR.astype(int).tolist(),
    sd=config["forecast_sd"],
    mu=config["forecast"],
    freq=config["draw_freq"],
)
assert len(extra["rank"]) == 520
fig12 = table("figure12")
dist = table("design_distributions")
details = []
for r in raw(fig12):
    q = dist[dist.scenario == r["scenario"]]
    assert (
        len(q) == 34 and abs(q.blue.sum() - 1) < 1e-6 and abs(q.orange.sum() - 1) < 1e-6
    )
    r.update(blue=q.blue.tolist(), orange=q.orange.tolist())
    details.append(r)
extra["sensitivity"] = details

extra.update(
    panels=json.loads((orig / "panels.json").read_text()),
    now=config["now"],
    edge=config["triggeredge"],
)
for name in ["annual","T","sums","parts","sampling","growth"]:
    extra[name]=raw(table(name).rename(columns={"Unnamed: 0":"year"}))
fit=table("summary")
assert len(fit)==91
extra["fit"]=raw(fit[["w","rmse","mae","best_base","best_end","best_cut","best_J","fixed_N","fixed_L","fixed_J","lost_J","trend_decade"]])
# Store the remaining annual residual choices as byte indices, so changing
# a temperature updates annual growth through the last candidate end year.
from temperature_path import fit
params,innovations=fit(np.r_[T[-29:],config["now"]])
np.testing.assert_allclose(params,f)
rng=np.random.default_rng(config["seed"]+2)
sequence=rng.choice(len(innovations),size=(10,len(v["idx"])))
for k in range(4):
    np.testing.assert_allclose(f[0]+f[1]*(2028+k-1997)+f[2]*v["forecast"][1+k]+innovations[sequence[k]],v["forecast"][k+2])
extra["innovations"]=innovations.tolist()
extra["sequence"]=base64.b64encode(sequence[4:].astype('uint8').tobytes()).decode()
data["study"] = extra
blob = (
    "window.letterInputs="
    + json.dumps(data, separators=(",", ":"), allow_nan=False)
    + ";\n"
)
(res / "climate-gdp-draws.js").write_text(blob)
print("Built the input file for all twelve figures.")
