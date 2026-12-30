"""Convert the draws and figure tables to the browser format."""

from pathlib import Path
import json, sys, base64
import pandas as pd
import numpy as np

base = Path(__file__).resolve().parent
res = base / "results"
sys.path.insert(0, str(base))
from study import sources as S

v = np.load(res / "paths.npz")
wdi, _ = S.read_wdi_json(base / "inputs/WDI.json")
T = v["history"]
design=json.loads((res / 'design.json').read_text())
f=design["forecast_coefficients"]
def blob(x, kind="<f8"):
    return base64.b64encode(x.astype(kind).tobytes()).decode()


data = dict(
    n=len(v["idx"]),
    hist=T.tolist(),
    history=v["growth"].tolist(),
    base=wdi.loc[1990],
    f=f, design=design,
    idx=v["idx"].tolist(),
    weather=blob(v["forecast"][:6]),
    responses=[],
)
names = {
    "main": "World GDP, 1960–2019 (main estimate)",
    "panel": "Country panel, 1960–2019",
    "long_world": "World GDP, 1860–2019",
    "long_panel": "Country panel, 1860–2019",
    "from_1980": "World GDP, 1980–2019",
    "to_2007": "World GDP, 1960–2007",
    "from_1990": "World GDP, 1990–2019",
    "noaa": "World GDP, 1960–2019, NOAA temperature",
    "market_rates": "World Bank GDP at market rates, 1960–2019",
}
estimates = pd.read_csv(res / "estimates.csv")
fields = dict(temperature="temperature", shock="shock", shockLo="shock_lo", shockHi="shock_hi", warm="transitory", warmLo="transitory_lo", warmHi="transitory_hi")
for key, name in names.items():
    q = estimates[estimates.estimate == key]
    m = np.load(res / (key + ".npy"))
    assert np.array_equal(m, m.astype("f4"))
    data["responses"].append(dict(key=key, name=name, **{k: q[c].tolist() for k, c in fields.items()}, draws=blob(m, "<f4")))
data["checks"] = (
    pd.read_csv(res / "sensitivity.csv")
    .set_index("scenario")
    .loc[["Main"] + list(names)[1:]]
    .yes1.tolist()
)


def table(file, folder=res):
    return pd.read_csv(folder / (file + ".csv"))


def raw(q):
    return json.loads(q.to_json(orient="records", double_precision=14))


config = json.loads((res / "assumptions.json").read_text())
extra = dict(
    rank=raw(
        table("all_designs")[
            ["base", "final", "threshold", "mean_N", "mean_L", "yes_N", "yes_L", "J"]
        ]
    ),
    fixed=raw(table("known_2027")),
    verification=raw(table("verification")),
    later=raw(table("later").query("year<=2035")),
    sd=config["forecast_sd"],
    mu=config["forecast"],
    freq=config["draw_freq"],
)
assert len(extra["rank"]) == 520
fig11 = table("sensitivity")
extra["sensitivity"] = raw(fig11)

extra.update(
    panels=json.loads((res / "panels.json").read_text()),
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
from temperature_path import START, fit
params,innovations=fit(np.r_[T[START-1950:],config["now"]])
np.testing.assert_allclose(params,f)
rng=np.random.default_rng(config["seed"]+2)
sequence=rng.choice(len(innovations),size=(10,len(v["idx"])))
for k in range(4):
    np.testing.assert_allclose(f[0]+f[1]*(2028+k-START)+f[2]*v["forecast"][1+k]+innovations[sequence[k]],v["forecast"][k+2])
extra["innovations"]=innovations.tolist()
extra["sequence"]=base64.b64encode(sequence[4:].astype('uint8').tobytes()).decode()
data["study"] = extra
blob = (
    "window.figureInputs="
    + json.dumps(data, separators=(",", ":"), allow_nan=False)
    + ";\n"
)
(res / "climate-gdp-draws.js").write_text(blob)
print("Built the input file for all eleven figures.")
