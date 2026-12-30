"""Convert Berkeley Earth forecast draws to the NOAA scale.

Run with annual.csv (year,NOAA,Berkeley) and draws.csv (Berkeley), in °C.
The offset is the mean NOAA minus Berkeley Earth difference over 2007–2026,
so annual.csv must hold both series for each of those years.
reproduce.py does not run this module.
"""
import argparse
import numpy as np
import pandas as pd


def convert(history, draws, include_transfer_error=False):
    h = history.set_index('year',verify_integrity=True).sort_index()
    delta = (h.NOAA - h.Berkeley).loc[:2026].dropna()
    offset = delta.loc[list(range(2007,2027))].mean()
    rolling = delta.reindex(range(delta.index.min(),2027)).shift().rolling(20).mean()
    errors = (delta - rolling).dropna()
    if len(errors) < 5:
        raise ValueError('Include earlier paired years for rolling verification.')
    samples = np.array(draws, dtype=float) + offset
    if include_transfer_error:
        samples += np.random.default_rng(20261022).choice(errors-errors.mean(),size=len(samples))
    print('NOAA minus Berkeley offset (°C)',offset)
    print('Rolling bias and RMSE (°C)',errors.mean(),np.sqrt(np.mean(errors**2)))
    print('Recent offset slope (°C per year)',np.polyfit(range(20),delta.loc[2007:2026],1)[0])
    print('Mean and middle 90% (°C)',samples.mean(),np.quantile(samples,[.05,.95]))
    return samples


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('annual')
    parser.add_argument('draws')
    parser.add_argument('--add-transfer-error',action='store_true',
                        help='Only use if independent of the uncertainty already in the forecast.')
    args=parser.parse_args()
    converted=convert(pd.read_csv(args.annual),pd.read_csv(args.draws).Berkeley,args.add_transfer_error)
    pd.DataFrame({'NOAA':converted}).to_csv('converted.csv',index=False)
