# -*- coding: utf-8 -*-
"""docs/244 Q332(診断・セル 0・2026-12-16 登録・「実行」): 水曜ロール(Roll5・金利差門 2.0)の 15 年(2011〜)の成績。
形 = Q205 の基準(水曜 20:00 UTC の始値で売り → 木曜 00:00 UTC の始値で決済・5 本等分・往復 3 pips・政策金利の差 2.0 未満の本は 0)。
データ = Q331 の継いだ 1 時間足(HistData 2010〜2011・FXCM 2012〜2015・いまのデータ 2016〜)+ CADJPY を同じ作りで足す。
政策金利の表(q20 の RATES)を 2010 年まで延ばす(下の EXT)。AUD は RBA の公表値の表(rba.gov.au/statistics/cash-rate)で確かめた。
ほかの通貨は 2010〜2015 年の間ずっと 1.0% 以下で、円(0.1%)との差は 2.0 に届かない(門は閉じたまま)。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q332_roll5_hist15.py   出力: results/q332_roll5_hist15.csv・_yearly.csv・_check.csv"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, ROOT); sys.path.insert(0, HERE); os.chdir(ROOT)
import numpy as np, pandas as pd, importlib.util
_argv = list(sys.argv); sys.argv = ["x", "none"]
spec = importlib.util.spec_from_file_location("q331", os.path.join(HERE, "q331_fx_hist15.py")); q331 = importlib.util.module_from_spec(spec); spec.loader.exec_module(q331); sys.argv = _argv
import q_common as q
from q20_wed_swap_carry import RATES
import q205_roll5_sma200_state as q205
PAIRS = ["USDJPY", "EURJPY", "GBPJPY", "AUDJPY", "CADJPY"]; GATE = 2.0; H15 = q331.H15
EXT = {"JPY": [("2008-12-19", 0.10)], "USD": [("2008-12-16", 0.25)], "GBP": [("2009-03-05", 0.50)],
       "EUR": [("2009-04-08", 0.25), ("2011-04-13", 0.50), ("2011-07-13", 0.75), ("2011-11-09", 0.50), ("2011-12-14", 0.25), ("2012-07-11", 0.00), ("2014-06-11", -0.10), ("2014-09-10", -0.20), ("2015-12-09", -0.30)],
       "CAD": [("2009-04-21", 0.25), ("2010-06-01", 0.50), ("2010-07-20", 0.75), ("2010-09-08", 1.00), ("2015-01-21", 0.75)],
       "AUD": [("2009-12-02", 3.75), ("2010-03-03", 4.00), ("2010-04-07", 4.25), ("2010-05-05", 4.50), ("2010-11-03", 4.75), ("2011-11-02", 4.50), ("2011-12-07", 4.25), ("2012-05-02", 3.75), ("2012-06-06", 3.50),
               ("2012-10-03", 3.25), ("2012-12-05", 3.00), ("2013-05-08", 2.75), ("2013-08-07", 2.50), ("2015-02-04", 2.25), ("2015-05-06", 2.00)]}
def rate_ext(ccy, idx):
    rows = EXT[ccy] + list(RATES[ccy]); assert all(pd.Timestamp(a[0]) < pd.Timestamp(RATES[ccy][0][0]) for a in EXT[ccy])
    s = pd.Series({pd.Timestamp(d): r for d, r in rows}).sort_index(); return s.reindex(idx.union(s.index)).ffill().reindex(idx)
def wed_moves(h, t0, t1):
    o = h["open"]; t = o.index[(o.index.dayofweek == 2) & (o.index.hour == 20) & (o.index >= t0) & (o.index <= t1)]; t2 = t + pd.Timedelta(hours=4); ok = t2.isin(o.index)
    return pd.Series((o.reindex(t2[ok]).values - o.reindex(t[ok]).values) / 0.01, index=t[ok])
# ---- CADJPY の照合と継ぎ足し ----
chk = []; a16, b16, b26 = pd.Timestamp("2016-01-01"), pd.Timestamp("2016-12-31"), pd.Timestamp("2026-07-31")
hd = q331.load_hd("CADJPY", (2010, 2011)); hd16 = q331.load_hd("CADJPY", (2016,)); fx = q331.load_fxcm("CADJPY").apply(pd.to_numeric, errors="coerce").dropna(); dk = q331.load_dk("CADJPY"); dk = dk[(dk.high > dk.low) | (dk.volume > 0)]   # FXCM の一部の週に数値でない行がある → 数値に直して落とす
for nm, src, a, b in (("FXCM", fx, a16, min(b26, dk.index.max())), ("HistData", hd16, a16, b16)):
    x = wed_moves(src, a, b); y = wed_moves(dk, a, b); j = x.index.intersection(y.index); dev = float((x[j] - y[j]).abs().median()); cor = float(np.corrcoef(x[j], y[j])[0, 1])
    chk.append(dict(check=f"CADJPY {nm} 水曜 20→24 UTC", n=len(j), median_abs_dev_pips=round(dev, 3), corr=round(cor, 4), ok=bool(dev <= 0.5 and cor >= 0.98))); print(chk[-1], flush=True)
sp = pd.concat([hd[hd.index < q331.FX_CUT], fx[(fx.index >= q331.FX_CUT) & (fx.index < q331.DK_CUT)], dk[dk.index >= q331.DK_CUT][["open", "high", "low", "close", "volume"]], fx[fx.index > dk.index.max()]]); sp.index.name = "t"   # CADJPY のいまのデータは 2025-12 まで → 以降は FXCM
sp.to_csv(os.path.join(H15, "CADJPY_h1_spliced.csv.gz"), compression="gzip")
# ---- ロールの本 ----
def leg(sym):
    h = q331.spliced(sym); h = h[(h.high > h.low) | (h.volume > 0)]; o = h["open"]; t = o.index[(o.index.dayofweek == 2) & (o.index.hour == 20)]
    r = q.trades(sym, t, o.reindex(t).values, -np.ones(len(t)), o.reindex(t + pd.Timedelta(hours=4)).values); r.index = r.index.normalize(); return r
L = {s: leg(s) for s in PAIRS}; days = pd.DatetimeIndex(sorted(set().union(*[set(L[s].index) for s in PAIRS]))); jp = rate_ext("JPY", days)
G = {s: (rate_ext(s[:3], days) - jp >= GATE).reindex(L[s].index).fillna(False).astype(float) for s in PAIRS}
roll = pd.DataFrame({s: L[s] * G[s] for s in PAIRS}).fillna(0.0).sum(axis=1) / len(PAIRS); nogate = pd.DataFrame(L).fillna(0.0).sum(axis=1) / len(PAIRS)
nopen = pd.DataFrame(G).reindex(days).fillna(0.0).sum(axis=1)
# 照合 (ii): いまの模型(q208 の roll_daily と同じ式)と 2016-11〜2026-07 の週次の相関
from q20_wed_swap_carry import rate_series
L0 = {s: q205.leg(s) for s in q205.PAIRS}; d0 = pd.DatetimeIndex(sorted(set().union(*[set(L0[s].index) for s in q205.PAIRS]))); jp0 = rate_series("JPY", d0)
ref = pd.DataFrame({s: L0[s] * (rate_series(s[:3], d0) - jp0 >= q205.GATE).reindex(L0[s].index).fillna(False).astype(float) for s in q205.PAIRS}).fillna(0.0).sum(axis=1) / len(q205.PAIRS)
P0, PM, P1 = pd.Timestamp("2016-11-01"), pd.Timestamp("2021-08-01"), pd.Timestamp("2026-07-31"); j = roll.index.intersection(ref.index); j = j[(j >= P0) & (j <= P1)]
cor = float(np.corrcoef(roll[j], ref[j])[0, 1]); chk.append(dict(check="Roll5 の週次 2016-11〜2026-07(いまの模型と)", n=len(j), median_abs_dev_pips=round(float((roll[j] - ref[j]).abs().median() * 1e4), 3), corr=round(cor, 4), ok=bool(cor >= 0.98)))
print(chk[-1], "平均 bps:", round(roll[j].mean() * 1e4, 2), "vs", round(ref[j].mean() * 1e4, 2), flush=True)
pd.DataFrame(chk).to_csv("results/q332_roll5_hist15_check.csv", index=False)
WINS = (("③ 2011-01〜2016-10", pd.Timestamp("2011-01-01"), pd.Timestamp("2016-10-31")), ("② 2016-11〜2021-07", P0, pd.Timestamp("2021-07-31")), ("① 2021-08〜2026-07", PM, P1))
def stat(x, a, b):
    x = x[(x.index >= a) & (x.index <= b)]; m = x.groupby(x.index.to_period("M")).sum() * 100; nz = x[x != 0]
    return dict(weeks=len(x), traded=len(nz), mean_bps=round(x.mean() * 1e4, 2), t=round(float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))), 2) if x.std() > 0 else 0.0, month_mean_pct=round(m.mean(), 3), win_months=round((m > 0).mean() * 100, 1), worst_month=round(m.min(), 2), total_pct=round(x.sum() * 100, 2))
rows = []
for wn, a, b in WINS:
    rows.append(dict(series="Roll5(門 2.0)", window=wn, open_legs=round(float(nopen[(nopen.index >= a) & (nopen.index <= b)].mean()), 2), **stat(roll, a, b)))
    rows.append(dict(series="参考: 門なし(5 本とも)", window=wn, open_legs=5.0, **stat(nogate, a, b)))
    for s in PAIRS:
        g = G[s]; rows.append(dict(series=f"{s}(門あり・1 本ぶん)", window=wn, open_legs=round(float(g[(g.index >= a) & (g.index <= b)].mean()), 2), **stat(L[s] * g, a, b)))
        rows.append(dict(series=f"{s}(門なし・1 本ぶん)", window=wn, open_legs=1.0, **stat(L[s], a, b)))
D = pd.DataFrame(rows); D.to_csv("results/q332_roll5_hist15.csv", index=False); print(D.to_string(index=False))
Y = pd.DataFrame({"Roll5(門 2.0)": roll.groupby(roll.index.year).sum() * 100, "門なし": nogate.groupby(nogate.index.year).sum() * 100, "開いていた本(平均)": nopen.groupby(nopen.index.year).mean()}).round(2)
for s in PAIRS: Y[f"{s} 門なし"] = (L[s].groupby(L[s].index.year).sum() * 100).round(2)
Y.to_csv("results/q332_roll5_hist15_yearly.csv"); print(Y.to_string())
