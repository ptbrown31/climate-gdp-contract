"""Compare annual NOAA and Berkeley Earth anomalies. Usage: python berkeley_check.py Land_and_Ocean_summary.txt"""

from pathlib import Path
import sys
import numpy as np
import pandas as pd

root = Path(__file__).resolve().parent
noaa = {}
for line in open(root / "inputs/NOAA-annual.csv"):
    p = line.split(",")
    if len(p) > 1 and p[0][:4].isdigit():
        noaa[int(p[0][:4])] = float(p[1])
noaa = pd.Series(noaa)
rows = {}
for line in open(sys.argv[1], encoding="latin-1"):
    p = line.split()
    if len(p) > 2 and len(p[0]) == 4 and p[0].isdigit():
        rows[int(p[0])] = float(p[1])
berkeley = pd.Series(rows)
gap = (noaa - berkeley).dropna().loc[1950:]


def detrend(s):
    x = s.index.values.astype(float)
    return s - np.polyval(np.polyfit(x, s, 1), x)


a, b = (detrend(s.loc[2005:2024]) for s in (noaa, berkeley))
print("Years in common", gap.index.min(), gap.index.max())
print("Ratio of detrended standard deviations, NOAA to Berkeley Earth, 2005-2024", round(a.std() / b.std(), 3))
error = (gap - gap.shift().rolling(20).mean()).dropna()
sd = 0.09306
for start in (1970, 1990, 2005):
    rmse = np.sqrt((error.loc[start:] ** 2).mean())
    print("Conversion error from", start, round(rmse, 4), "| increase in the 2027 standard deviation", f"{np.hypot(sd, rmse) / sd - 1:.1%}")
