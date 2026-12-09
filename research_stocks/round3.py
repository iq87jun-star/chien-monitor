"""第3ラウンド（イベント型）: PREREGISTRATION.md の E1–E5, D1, D2。"""
import numpy as np, pandas as pd, sys
import backtest as B


def entries_from(events, C, offset):
    """events: DataFrame[ticker, i(=反応日などの行番号)] → 行番号 i+offset に True を立てた行列"""
    E = np.zeros(C.shape, bool)
    col = {t: j for j, t in enumerate(C.columns)}
    for t, i in zip(events.ticker, events.i):
        k = i + offset
        if t in col and 0 <= k < len(C):
            E[k, col[t]] = True
    return pd.DataFrame(E, index=C.index, columns=C.columns)


def rolling_pct(dates, vals, days=90):
    """各イベントの値を、直前 days 日間の全イベントの中での順位（0..1）に。"""
    order = np.argsort(dates.values); d = dates.values[order]; v = vals.values[order]
    out = np.full(len(d), np.nan)
    lo = 0
    for k in range(len(d)):
        while d[lo] < d[k] - np.timedelta64(days, 'D'):
            lo += 1
        win = v[lo:k]
        win = win[~np.isnan(win)]
        if len(win) >= 50 and not np.isnan(v[k]):
            out[k] = (win < v[k]).mean()
    res = np.empty(len(d)); res[order] = out
    return pd.Series(res, index=dates.index)


def earnings_events(C, Rcc, ew):
    E = pd.read_csv('data/earn_us.csv').dropna(subset=['rep'])
    ts = pd.to_datetime(E.dt, utc=True).dt.tz_convert('America/New_York')
    day = ts.dt.tz_localize(None).dt.normalize(); hr = ts.dt.hour + ts.dt.minute / 60
    cal = C.index
    i0 = cal.searchsorted(day.values)            # 当日（休日なら翌営業日）
    E = E.assign(i0=i0, hr=hr.values, day=day.values)
    E = E[(E.i0 < len(cal) - 1)]
    col = {t: j for j, t in enumerate(C.columns)}
    E = E[E.ticker.isin(col)]
    ab = Rcc.sub(ew, axis=0).to_numpy()
    jj = E.ticker.map(col).to_numpy(); ii = E.i0.to_numpy()
    a0 = ab[ii, jj]; a1 = ab[np.minimum(ii + 1, len(cal) - 1), jj]
    same_day_known = cal[ii] == pd.DatetimeIndex(E.day)  # 発表日が営業日
    rx = np.where(E.hr >= 16, ii + 1,                      # 引け後 → 翌営業日
         np.where((E.hr > 0) & (E.hr < 16), ii,            # 寄り前・場中 → 当日
                  np.where(np.abs(np.nan_to_num(a1)) > np.abs(np.nan_to_num(a0)), ii + 1, ii)))  # 時刻不明
    rx = np.where(~same_day_known & (E.hr >= 16), ii, rx)  # 休日の引け後 = 翌営業日 = ii
    E = E.assign(i=rx)
    E['car'] = ab[np.minimum(E.i.to_numpy(), len(cal) - 1), jj]
    E['rdate'] = cal[np.minimum(E.i.to_numpy(), len(cal) - 1)]
    E = E.drop_duplicates(['ticker', 'i'])
    E['p_surp'] = rolling_pct(E.rdate, E.surp)
    E['p_car'] = rolling_pct(E.rdate, E.car)
    return E


def run_us(rows):
    mkt = 'us'; c = B.COST[mkt]
    O, H, L, C, V = B.load(mkt); Rcc = C / C.shift(1) - 1
    elig = C.rolling(200, min_periods=200).mean().notna() & C.notna()
    ew = Rcc.where(elig.shift(1, fill_value=False)).mean(1).fillna(0)
    E = earnings_events(C, Rcc, ew)
    print('earnings events', len(E), 'with pct', E.p_surp.notna().sum(), file=sys.stderr)
    def add(l, net, act, tr, bench=ew): rows.extend(B.stats(net, act, bench, tr, l, mkt))
    sets = {'E1': E[E.p_surp >= 0.8], 'E2': E[E.p_car >= 0.8], 'E3': E[(E.p_surp >= 0.8) & (E.car > 0)]}
    for lab, ev in sets.items():
        M = entries_from(ev, C, 1)
        net, act = B.fixed_hold(M, 40, Rcc, c); add(lab, net, act, B.trades_fixed(M, C, 40, c))
    # E4 L/S
    ML = entries_from(E[E.p_surp >= 0.8], C, 1); MS = entries_from(E[E.p_surp <= 0.2], C, 1)
    nl, al = B.fixed_hold(ML, 40, Rcc, c); ns, _ = B.fixed_hold(MS, 40, Rcc, c)
    Es = MS.astype(float); Ws = sum(Es.shift(k + 1) for k in range(40)).fillna(0).where(Rcc.notna(), 0).sum(1)
    cs = (c * (Es.shift(1).fillna(0).sum(1) + Es.shift(40).fillna(0).sum(1)) / Ws.replace(0, np.nan)).fillna(0)
    net = 0.5 * (nl + (-ns - 2 * cs))
    trS = -(C.shift(-40) / C - 1)[MS].stack().dropna() - 2 * c; trS.index = trS.index.get_level_values(0)
    add('E4', net, al, pd.concat([B.trades_fixed(ML, C, 40, c), trS]).sort_index(), bench=ew * 0)
    # E5 決算またぎ
    M = entries_from(E, C, -5)
    net, act = B.fixed_hold(M, 5, Rcc, c); add('E5', net, act, B.trades_fixed(M, C, 5, c))
    return C, Rcc, ew, elig


def div_rules(mkt, rows):
    c = B.COST[mkt]
    O, H, L, C, V = B.load(mkt); Rcc = C / C.shift(1) - 1
    elig = C.rolling(200, min_periods=200).mean().notna() & C.notna()
    ew = Rcc.where(elig.shift(1, fill_value=False)).mean(1).fillna(0)
    D = pd.read_csv(f'data/div_{mkt}.csv', parse_dates=['ex'])
    D['i'] = C.index.searchsorted(D.ex.values)
    D = D[(D.i > 25) & (D.i < len(C))]
    specs = [('D1', D, 10)]
    if mkt == 'jp':
        specs.append(('D2', D[D.ex.dt.month.isin([3, 9])], 20))
    for lab, ev, n in specs:
        M = entries_from(ev, C, -n)
        net, act = B.fixed_hold(M, n - 1, Rcc, c)
        rows.extend(B.stats(net, act, ew, B.trades_fixed(M, C, n - 1, c), lab, mkt))


if __name__ == '__main__':
    rows = []
    run_us(rows)
    div_rules('us', rows); div_rules('jp', rows)
    df = pd.DataFrame(rows); df.to_csv('results/summary_round3.csv', index=False)
    pd.set_option('display.width', 250); print(df.round(3).to_string(index=False))
