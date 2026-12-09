"""事前登録 PREREGISTRATION.md の 9 ルール × 2 市場を実行する。
python3 backtest.py  →  results/summary.csv, results/daily_<mkt>_<id>.csv
"""
import numpy as np, pandas as pd, os, sys
os.makedirs('results', exist_ok=True)
IS = ('2010-01-01', '2018-12-31'); OOS = ('2019-01-01', '2026-12-31')
COST = {'us': 0.0005, 'jp': 0.0010}
BENCH = {'us': 'SPY', 'jp': '1306.T'}


def load(mkt):
    d = pd.read_pickle(f'data/{mkt}.pkl')
    O, H, L, C, V = (d[k].copy() for k in ['Open', 'High', 'Low', 'Close', 'Volume'])
    for X in (O, H, L, C):
        X.drop(columns=[BENCH[mkt]], inplace=True, errors='ignore')
    V = V.drop(columns=[BENCH[mkt]], errors='ignore')
    # 異常値・欠損の除去
    r1 = C / C.shift(1) - 1
    # 上場廃止→再上場などの水準断絶（日次 +300% 超）: その日より前を捨てる
    for col in r1.columns[(r1 > 3).any()]:
        cut = r1.index[r1[col] > 3][-1]
        for X in (O, H, L, C, V):
            X.loc[:cut, col] = np.nan
    bad = (C / C.shift(1) - 1).abs() > 0.5
    bad |= (O <= 0) | (C <= 0) | O.isna()
    for X in (O, H, L, C):
        X[bad] = np.nan
    return O, H, L, C, V


def rsi(C, n=2):
    d = C.diff(); up = d.clip(lower=0); dn = -d.clip(upper=0)
    au = up.ewm(alpha=1 / n, adjust=False).mean(); ad = dn.ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + au / ad.replace(0, np.nan))


def portfolio(R, W, n_trades_cost):
    """R: 各銘柄の当日リターン, W: 当日の保有口数, n_trades_cost: 当日に払う片道コストの合計(口数×c)。
    等金額: 当日リターン = Σ W·R / Σ W − コスト/Σ W。保有なしの日は 0。"""
    Wn = W.where(R.notna(), 0)
    tot = Wn.sum(1)
    gross = (Wn * R.fillna(0)).sum(1) / tot.replace(0, np.nan)
    net = gross - n_trades_cost / tot.replace(0, np.nan)
    return net.fillna(0), tot


def fixed_hold(E, h, Rcc, c):
    """E: 終値 t で建てるシグナル。t+1..t+h の終値→終値を保有。"""
    E = E.fillna(False).astype(float)
    W = sum(E.shift(k + 1) for k in range(h)).fillna(0)
    entries = E.shift(1).fillna(0).sum(1); exits = E.shift(h).fillna(0).sum(1)
    return portfolio(Rcc, W, c * (entries + exits))


def stats(net, active, ew, trades, label, mkt):
    out = []
    for nm, (a, b) in [('IS', IS), ('OOS', OOS), ('ALL', (IS[0], OOS[1]))]:
        s = net[a:b]; act = active[a:b] > 0
        ex = (s - ew[a:b])[act]
        tr = trades[(trades.index >= a) & (trades.index <= b)] if trades is not None else None
        out.append(dict(market=mkt, rule=label, period=nm,
                        ann_ret=s.mean() * 252, sharpe=s.mean() / s.std() * np.sqrt(252) if s.std() > 0 else np.nan,
                        maxdd=((1 + s).cumprod() / (1 + s).cumprod().cummax() - 1).min(),
                        active_days=int(act.sum()),
                        excess_ann=ex.mean() * 252 if len(ex) else np.nan,
                        excess_t=ex.mean() / ex.std() * np.sqrt(len(ex)) if len(ex) > 2 else np.nan,
                        n_trades=len(tr) if tr is not None else np.nan,
                        trade_mean_bps=tr.mean() * 1e4 if tr is not None and len(tr) else np.nan,
                        win_rate=(tr > 0).mean() if tr is not None and len(tr) else np.nan))
    return out


def trades_fixed(E, C, h, c):
    fwd = C.shift(-h) / C - 1 - 2 * c
    t = fwd[E.fillna(False)].stack().dropna()
    t.index = t.index.get_level_values(0)
    return t


def run(mkt):
    c = COST[mkt]
    O, H, L, C, V = load(mkt)
    Rcc = C / C.shift(1) - 1
    sma200 = C.rolling(200, min_periods=200).mean(); sma5 = C.rolling(5).mean()
    elig = sma200.notna() & C.notna()
    ew = Rcc.where(elig.shift(1, fill_value=False)).mean(1).fillna(0)   # 母集団の均等買い持ち
    ew_intra = (C / O - 1).where(elig.shift(1, fill_value=False)).mean(1).fillna(0)
    rows = []; daily = {}

    def add(label, net, active, trades, bench=ew):
        rows.extend(stats(net, active, bench, trades, label, mkt)); daily[label] = net

    # R1 週次リバーサル（下位10%買い・5日保有）
    r5 = (C / C.shift(5) - 1).where(elig)
    rk = r5.rank(axis=1, pct=True)
    E = rk <= 0.10
    net, act = fixed_hold(E, 5, Rcc, c); add('R1', net, act, trades_fixed(E, C, 5, c))
    # R2 市場調整リバーサル L/S
    adj = r5.sub(r5.mean(1), axis=0); rka = adj.rank(axis=1, pct=True)
    EL, ES = rka <= 0.10, rka >= 0.90
    nl, al = fixed_hold(EL, 5, Rcc, c); ns, _ = fixed_hold(ES, 5, Rcc, c)
    ns_short = -(ns + 0)  # 売り側: リターン符号反転（コストは fixed_hold 内で控除済みなので戻して再控除）
    # 売りのコスト: ns = gross - cost → short = -gross - cost = -(ns) - 2*cost; cost 部分を近似で再計算
    Es = ES.fillna(False).astype(float)
    Ws = sum(Es.shift(k + 1) for k in range(5)).fillna(0).where(Rcc.notna(), 0).sum(1)
    cs = (c * (Es.shift(1).fillna(0).sum(1) + Es.shift(5).fillna(0).sum(1)) / Ws.replace(0, np.nan)).fillna(0)
    short = -ns - 2 * cs
    netls = 0.5 * (nl + short)
    trL = trades_fixed(EL, C, 5, c); trS = -(C.shift(-5) / C - 1)[ES.fillna(False)].stack().dropna() - 2 * c
    trS.index = trS.index.get_level_values(0)
    add('R2', netls, al, pd.concat([trL, trS]).sort_index(), bench=ew * 0)

    # C1 RSI(2) 押し目買い（可変保有）
    r2 = rsi(C, 2)
    sig = (C > sma200) & (r2 < 10)
    W = pd.DataFrame(0.0, index=C.index, columns=C.columns); cost = pd.Series(0.0, index=C.index)
    tl = []
    Cv, Sv, S5 = C.to_numpy(float), sig.to_numpy(bool), sma5.to_numpy(float)
    Wv = np.zeros(C.shape); costv = np.zeros(len(C)); idx = C.index
    for j in range(C.shape[1]):
        i = 0; n = len(C)
        while i < n - 1:
            if Sv[i, j]:
                k = i + 1
                while k < n and k - i < 10 and not (Cv[k, j] > S5[k, j]) and not np.isnan(Cv[k, j]):
                    k += 1
                k = min(k, n - 1)
                if np.isnan(Cv[k, j]):
                    i = k + 1; continue
                Wv[i + 1:k + 1, j] += 1; costv[i + 1] += c; costv[k] += c
                tl.append((idx[i], Cv[k, j] / Cv[i, j] - 1 - 2 * c)); i = k + 1
            else:
                i += 1
    W = pd.DataFrame(Wv, index=C.index, columns=C.columns)
    net, act = portfolio(Rcc, W, pd.Series(costv, index=C.index))
    add('C1', net, act, pd.Series([x[1] for x in tl], index=[x[0] for x in tl]).sort_index())

    # C2 IBS
    ibs = (C - L) / (H - L).replace(0, np.nan)
    E = (C > sma200) & (ibs < 0.1)
    net, act = fixed_hold(E, 1, Rcc, c); add('C2', net, act, trades_fixed(E, C, 1, c))

    # G1 窓下げの日中戻り（寄り買い・引け売り）
    gap = O / C.shift(1) - 1
    E = (gap <= -0.03) & (C.shift(1) > sma200.shift(1))
    Ri = (C / O - 1)
    Wd = E.fillna(False).astype(float)
    tot = Wd.where(Ri.notna(), 0).sum(1)
    net = ((Wd * Ri.fillna(0)).sum(1) / tot.replace(0, np.nan) - 2 * c).fillna(0)
    t = (Ri - 2 * c)[E.fillna(False)].stack().dropna(); t.index = t.index.get_level_values(0)
    add('G1', net, tot, t, bench=ew_intra)

    # G2 出来高急増の窓上げ → 翌寄り買い 20日保有
    vavg = V.rolling(20).mean().shift(1)
    E0 = (gap >= 0.04) & (V >= 3 * vavg) & elig.shift(1, fill_value=False)
    # 建ては t+1 の寄り。初日は O→C、以降 C→C を 19 日 → 終値 t+20 で手仕舞い
    E0f = E0.fillna(False).astype(float)
    Rfirst = (C / O - 1)
    W1 = E0f.shift(1).fillna(0)                       # 初日（寄りから）
    Wr = sum(E0f.shift(k) for k in range(2, 21)).fillna(0)  # 2..20 日目
    Rmix = Rcc.fillna(0) * Wr + Rfirst.fillna(0) * W1
    tot = (Wr + W1).where(Rcc.notna(), 0).sum(1)
    costs = c * (E0f.shift(1).fillna(0).sum(1) + E0f.shift(20).fillna(0).sum(1))
    net = ((Rmix.sum(1) - costs) / tot.replace(0, np.nan)).fillna(0)
    t = (C.shift(-20) / O.shift(-1) - 1 - 2 * c)[E0.fillna(False)].stack().dropna(); t.index = t.index.get_level_values(0)
    add('G2', net, tot, t)

    # M1 / M2 月次
    me = C.groupby(C.index.to_period('M')).tail(1).index
    hi52 = C.rolling(252, min_periods=200).max()
    mom = C.shift(21) / C.shift(252) - 1
    for lab, score in [('M1', C / hi52), ('M2', mom)]:
        sc = score.where(elig).loc[me]
        sel = sc.rank(axis=1, pct=True) >= 0.90
        held = sel.reindex(C.index).shift(1).ffill().fillna(False).astype(float)  # 月末終値で建て翌月保有
        chg = sel.astype(float).diff().abs().sum(1) / 2   # 入替口数（片側）
        cost = pd.Series(0.0, index=C.index); cost.loc[me] = (2 * c * chg).values
        tot = held.where(Rcc.notna(), 0).sum(1)
        gross = ((held * Rcc.fillna(0)).sum(1) / tot.replace(0, np.nan)).fillna(0)
        net = gross - (cost.shift(1).fillna(0) / tot.replace(0, np.nan)).fillna(0)
        nxt = C.loc[me].shift(-1) / C.loc[me] - 1 - 2 * c
        t = nxt[sel].stack().dropna(); t.index = t.index.get_level_values(0)
        add(lab, net, tot, t)

    # O1 夜間（終値買い→翌寄り売り）
    Rov = O / C.shift(1) - 1
    Rov = Rov.where(elig.shift(1, fill_value=False))
    net = (Rov.mean(1) - 2 * c).fillna(0)
    add('O1', net, Rov.notna().sum(1), None, bench=ew * 0)

    pd.DataFrame(daily).to_csv(f'results/daily_{mkt}.csv')
    return rows


if __name__ == '__main__':
    rows = []
    for m in ['us', 'jp']:
        rows += run(m); print(m, 'done', file=sys.stderr)
    df = pd.DataFrame(rows)
    df.to_csv('results/summary.csv', index=False)
    pd.set_option('display.width', 250); pd.set_option('display.max_rows', 200)
    print(df.round(3).to_string(index=False))
