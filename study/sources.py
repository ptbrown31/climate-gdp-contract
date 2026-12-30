"""Readers for the data files."""

from pathlib import Path
import json
import numpy as np
import pandas as pd

def read_noaa_cag(path: Path) -> pd.Series:
    """NOAA Climate-at-a-Glance global land-ocean annual (12-month ending Dec) anomaly."""
    text = path.read_text()
    lines = [ln for ln in text.splitlines() if ln and not ln.startswith("#")]
    # header lines are descriptive; data lines are YYYY12,value or YYYY,value
    recs = []
    for ln in lines:
        parts = ln.split(",")
        if len(parts) < 2:
            continue
        key = parts[0].strip()
        try:
            year = int(key[:4])
            val = float(parts[1])
        except ValueError:
            continue
        recs.append((year, val))
    ser = pd.Series(dict(recs), name="noaa").sort_index()
    return ser


def read_wdi_json(path: Path) -> tuple[pd.Series, dict]:
    """World Bank API JSON -> (Series by year, header metadata incl. lastupdated)."""
    payload = json.loads(path.read_text())
    header, data = payload[0], payload[1]
    recs = {}
    for d in data:
        if d.get("value") is None:
            continue
        recs[int(d["date"])] = float(d["value"])
    ser = pd.Series(recs).sort_index()
    if (ser <= 0).any():
        raise ValueError("non-positive GDP per capita in WDI data")
    if ser.index.duplicated().any():
        raise ValueError("duplicate WDI years")
    years = np.arange(ser.index.min(), ser.index.max() + 1)
    if len(years) != len(ser):
        raise ValueError(
            f"WDI series has interior gaps: {sorted(set(years) - set(ser.index))}"
        )
    meta = {
        "lastupdated": header.get("lastupdated"),
        "sourceid": header.get("sourceid"),
        "indicator": data[0]["indicator"] if data else None,
    }
    return ser, meta


def read_bk_ts(path: Path) -> pd.DataFrame:
    """Authors' Stata time-series file (micc_pwt_ts.dta), indexed by year."""
    df = pd.read_stata(path, convert_categoricals=False)
    df["year"] = df["year"].astype(int)
    return df.set_index("year")
