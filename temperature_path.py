"""Conditional forecasts of the NOAA anomaly after the projected El Niño year."""
import numpy as np
import pandas as pd


START = 2002  # first year of the 25-year fit through 2026
WINDOW = 2027 - START


def fit(series):
    y = np.asarray(series, float)
    x = np.column_stack((np.ones(len(y)-1), np.arange(1, len(y)), y[:-1]))
    coef = np.linalg.lstsq(x, y[1:], rcond=None)[0]
    residuals = y[1:] - x @ coef
    return coef, residuals - residuals.mean()


def validation(T, winter, out):
    # Strong winter events with a complete four-year verification period
    # and the same post-1970 sample across all candidate fitting lengths.
    events = winter[(winter >= 1.5) & (winter.index >= 1970) &
                    (winter.index + 4 <= T.index.max())].index
    rows = []
    for event in events:
        (a,b,phi),_ = fit(T.loc[event-WINDOW:event-1])
        v = T[event]
        for lead in range(1,5):
            year = event + lead
            v = a + b * (year-(event-WINDOW)) + phi * v
            rows.append([event,lead,year,v,T[year],v-T[year]])
    q = pd.DataFrame(rows,columns=['event','lead','year','prediction','observed','error'])
    q.to_csv(out/'verification.csv',index=False)
    print('Post-event hindcast MAE, RMSE', q.error.abs().mean(), np.sqrt((q.error**2).mean()))
