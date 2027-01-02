# -*- coding: utf-8 -*-
"""docs/244 Q354(診断・セル 0・2026-12-23 登録): 動かしている 3 つの足を 2016 年より前で確かめる。
(a) 金の順張り(TSMOM XAUUSD)= recentfit_screen.tsmom_cell を data_dukascopy/XAUUSD_day.csv(2003〜)に当てる。
(b) USDJPY の逆張り(v4)= recentfit_screen.v4_cell を data_dukascopy/USDJPY_day.csv(2003〜)に当てる。
(c) GER40 のブレイク = Q52 の donchian("GER40", 120, "trail") を data_dukascopy/GER40_hour(2013-09〜)に当てる。
照合: 2016 年以降(c は 2016-11 以降)の月次が、いまの研究の系列と相関 0.95 以上。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q354_deployed_legs_before_2016.py   出力: results/q354_deployed_legs_before_2016.csv"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import numpy as np, pandas as pd
import recentfit_screen as base
import q_common as qc
WINS = (("〜2010-12", pd.Timestamp("2004-02-01"), pd.Timestamp("2010-12-31")), ("③ 2011-01〜2016-10", pd.Timestamp("2011-01-01"), pd.Timestamp("2016-10-31")), ("② 2016-11〜2021-07", pd.Timestamp("2016-11-01"), pd.Timestamp("2021-07-31")), ("① 2021-08〜", pd.Timestamp("2021-08-01"), pd.Timestamp("2026-12-31")))
_orig_load = base.load_daily
def duka_daily(name):
    df = pd.read_csv(f"data_dukascopy/{name}_day.csv"); df["t"] = pd.to_datetime(df["timestamp"]); df = df[(df.volume > 0) & (df.t.dt.dayofweek <= 4)].set_index("t").sort_index()
    return df[["open", "high", "low", "close"]]
def live_daily(name):      # Yahoo の日足(data_live)。いまの研究の系列と同じ出どころ
    df = pd.read_csv(f"data_live/{name}_rf.csv"); df["t"] = pd.to_datetime(df["timestamp"], errors="coerce"); df = df.dropna(subset=["t"]).sort_values("t")
    df["trade_date"] = (df["t"] + pd.Timedelta(hours=2)).dt.floor("D"); df = df.groupby("trade_date").last(); return df[df.index.dayofweek <= 4][["open", "high", "low", "close"]]
def run(fn, name, loader, a, b):
    base.load_daily = loader; base.W_ALL0, base.W_ALL1 = a, b
    try: return fn(name)
    finally: base.load_daily = _orig_load
def stats(s, a, b):
    x = s[(s.index >= a) & (s.index <= b)]
    if len(x) < 20: return None
    yrs = x.groupby(x.index.year).sum(); span = (x.index[-1] - x.index[0]).days / 365.25
    return dict(first=str(x.index[0].date()), last=str(x.index[-1].date()), total_pct=round(float(x.sum()) * 100, 1), per_year_pct=round(float(x.sum()) / span * 100, 2), sharpe=round(float(x.mean() / x.std() * np.sqrt(252)), 2) if x.std() > 0 else 0.0,
                worst_year_pct=round(float(yrs.min()) * 100, 1), worst_year=int(yrs.idxmin()), plus_years=f"{int((yrs > 0).sum())}/{len(yrs)}")
def mcorr(x, y, a):
    mx = x[x.index >= a].groupby(pd.PeriodIndex(x[x.index >= a].index, freq="M")).sum(); my = y[y.index >= a].groupby(pd.PeriodIndex(y[y.index >= a].index, freq="M")).sum(); j = mx.index.intersection(my.index); return round(float(np.corrcoef(mx[j], my[j])[0, 1]), 3), len(j)
rows = []; A0, A1 = pd.Timestamp("2003-01-01"), pd.Timestamp("2025-12-31"); R0, R1 = pd.Timestamp("2016-01-01"), pd.Timestamp("2026-12-31")
def daily(s): return s.groupby(s.index.normalize()).sum()
# (a) 金の順張り
ga = run(base.tsmom_cell, "XAUUSD", duka_daily, A0, A1); gr = run(base.tsmom_cell, "XAUUSD", live_daily, R0, R1); ca = mcorr(ga, gr, pd.Timestamp("2017-02-01")); print("(a) 照合 月次の相関(2017-02〜):", ca, flush=True)
px = duka_daily("XAUUSD")["close"].resample("ME").last().dropna(); pos = np.sign(sum(np.sign(px.pct_change(lb)) for lb in (1, 3, 6, 12))).shift(1); pos.index = pos.index.to_period("M"); side = pos.reindex(pd.PeriodIndex(ga.index, freq="M")).values
# (b) USDJPY の逆張り
va = daily(run(base.v4_cell, "USDJPY", duka_daily, A0, A1)); vr = daily(run(base.v4_cell, "USDJPY", _orig_load, R0, R1)); cb = mcorr(va, vr, pd.Timestamp("2016-03-01")); print("(b) 照合 月次の相関(2016-03〜):", cb, flush=True)
# (c) GER40 のブレイク
src = open(os.path.join(HERE, "q52_donchian_vs_hold.py"), encoding="utf-8").read().split("cum = int(sys.argv[1])")[0]
def brk(pre0):
    qc.PRE0 = pre0; n = {"__name__": "q52"}; exec(compile(src, "q52", "exec"), n)
    for k in ("load",):
        pass
    return n["donchian"]("GER40", 120, "trail")
P0 = qc.PRE0; ba = brk(pd.Timestamp("2013-01-01")); br = brk(P0); qc.PRE0 = P0; ba = daily(ba); br = daily(br); cc = mcorr(ba, br, pd.Timestamp("2016-11-01")); print("(c) 照合 月次の相関(2016-11〜):", cc, flush=True)
for leg, s, c, accts in (("金の順張り(TSMOM XAUUSD)", ga, ca, "FTMO 0397・FTMO 7058・FN 6201"), ("金の順張り: 買いの月だけ", ga[side > 0], ca, ""), ("金の順張り: 売りの月だけ", ga[side < 0], ca, ""), ("USDJPY の逆張り(v4)", va, cb, "ルビー・パール"), ("GER40 のブレイク", ba, cc, "FTMO 0397")):
    for wn, a, b in WINS:
        r = stats(s, a, b)
        if r: rows.append(dict(leg=leg, accounts=accts, window=wn, check_corr=c[0], check_months=c[1], **r)); print(rows[-1], flush=True)
D = pd.DataFrame(rows)
def label(leg, c):
    if c[0] < 0.95: return "データの違いで比べられない"
    x = D[D.leg == leg]; old = x[x.window.isin(["〜2010-12", "③ 2011-01〜2016-10"])].total_pct.sum(); new = x[x.window.isin(["② 2016-11〜2021-07", "① 2021-08〜"])].total_pct.sum()
    return ("最近だけ効いた足" if (old <= 0 and new > 0) else ("古い時期も効いた足" if old > 0 else "どちらでもない")) + f"(2016-10 まで {old:+.1f}%・2016-11 以降 {new:+.1f}%)"
D["label"] = ""
for leg, c in (("金の順張り(TSMOM XAUUSD)", ca), ("USDJPY の逆張り(v4)", cb), ("GER40 のブレイク", cc)):
    lb = label(leg, c); D.loc[D.leg == leg, "label"] = lb; print(leg, "→", lb)
D.to_csv("results/q354_deployed_legs_before_2016.csv", index=False); pd.set_option("display.width", 300); print(D.drop(columns=["accounts", "label"]).to_string(index=False))
