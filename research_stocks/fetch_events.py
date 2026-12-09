import pandas as pd, yfinance as yf, time, sys, os
mkt = sys.argv[1]
if mkt == 'us':
    tick = pd.read_csv('data/sp500_members.csv').Symbol.str.replace('.', '-', regex=False).tolist()
else:
    tick = [c + '.T' for c in open('data/jp_large_codes.txt').read().split()]
ern, div = [], []
for i, t in enumerate(tick):
    tk = yf.Ticker(t)
    for attempt in range(3):
        try:
            d = tk.dividends
            if len(d): div.append(pd.DataFrame({'ticker': t, 'ex': d.index.tz_localize(None), 'amt': d.values}))
            if mkt == 'us':
                e = tk.get_earnings_dates(limit=100)
                if e is not None and len(e):
                    e = e.reset_index(); e.columns = ['dt', 'est', 'rep', 'surp']; e['ticker'] = t; ern.append(e)
            break
        except Exception as ex:
            print(t, 'retry', ex, file=sys.stderr); time.sleep(5)
    if i % 50 == 0: print(i, t, flush=True)
    time.sleep(0.3)
pd.concat(div).to_csv(f'data/div_{mkt}.csv', index=False)
if ern:
    E = pd.concat(ern); E['dt'] = E['dt'].astype(str); E.to_csv('data/earn_us.csv', index=False)
print('done')
