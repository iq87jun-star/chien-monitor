# -*- coding: utf-8 -*-
"""docs/244 Q366(診断・セル 0・2026-12-26 登録): 動かしている足すべての 15 年の成績を年ごとに並べる(倍率 1 あたり・費用の後・年ごとの合計 %)。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q366_all_legs_15y_yearly_table.py   出力: results/q366_all_legs_yearly.csv・q366_all_legs_windows.csv"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import numpy as np, pandas as pd, importlib.util
sys.argv = ["x", "none"]
import q_common as qc, recentfit_screen as base
from q20_wed_swap_carry import RATES
spec = importlib.util.spec_from_file_location("q331", os.path.join(HERE, "q331_fx_hist15.py")); q331 = importlib.util.module_from_spec(spec); spec.loader.exec_module(q331)
T = pd.Timestamp; pd.set_option("display.width", 260); L = {}
# (1) 月曜の円クロス 4 本
WF = {"GBPJPY": 0.2603, "EURJPY": 0.2663, "AUDJPY": 0.2152, "USDJPY": 0.2583}; S = {s: q331.shots(s) for s in WF}
X = pd.DataFrame({s: S[s].r * S[s].fac * WF[s] for s in WF}).sort_index().fillna(0.0); L["月曜の円クロス(4 本)"] = X.sum(axis=1)
for s in WF: L[f"　{s}(月曜・1 本ぶん)"] = (S[s].r * S[s].fac).reindex(X.index).fillna(0.0)
w3 = round(float(L["月曜の円クロス(4 本)"]["2011-01-01":"2016-10-31"].sum()) * 600, 2); print("照合 (1) ③ × 6.0 =", w3, "(Q333 の基準 −47.17)"); assert abs(w3 + 47.17) < 0.005
# (2) 水曜ロール 5 本(金利差の門 2.0)
EXT = {"JPY": [("2008-12-19", 0.10)], "USD": [("2008-12-16", 0.25)], "GBP": [("2009-03-05", 0.50)],
       "EUR": [("2009-04-08", 0.25), ("2011-04-13", 0.50), ("2011-07-13", 0.75), ("2011-11-09", 0.50), ("2011-12-14", 0.25), ("2012-07-11", 0.00), ("2014-06-11", -0.10), ("2014-09-10", -0.20), ("2015-12-09", -0.30)],
       "CAD": [("2009-04-21", 0.25), ("2010-06-01", 0.50), ("2010-07-20", 0.75), ("2010-09-08", 1.00), ("2015-01-21", 0.75)],
       "AUD": [("2009-12-02", 3.75), ("2010-03-03", 4.00), ("2010-04-07", 4.25), ("2010-05-05", 4.50), ("2010-11-03", 4.75), ("2011-11-02", 4.50), ("2011-12-07", 4.25), ("2012-05-02", 3.75), ("2012-06-06", 3.50),
               ("2012-10-03", 3.25), ("2012-12-05", 3.00), ("2013-05-08", 2.75), ("2013-08-07", 2.50), ("2015-02-04", 2.25), ("2015-05-06", 2.00)]}
def rate(ccy, idx):
    s = pd.Series({T(d): r for d, r in EXT[ccy] + list(RATES[ccy])}).sort_index(); return s.reindex(idx.union(s.index)).ffill().reindex(idx)
RP = ["USDJPY", "EURJPY", "GBPJPY", "AUDJPY", "CADJPY"]
def rleg(sym):
    h = q331.spliced(sym); h = h[(h.high > h.low) | (h.volume > 0)]; o = h["open"]; t = o.index[(o.index.dayofweek == 2) & (o.index.hour == 20)]
    r = qc.trades(sym, t, o.reindex(t).values, -np.ones(len(t)), o.reindex(t + pd.Timedelta(hours=4)).values); r.index = r.index.normalize(); return r
RL = {s: rleg(s) for s in RP}; days = pd.DatetimeIndex(sorted(set().union(*[set(RL[s].index) for s in RP]))); jp = rate("JPY", days)
roll = sum((RL[s] * (rate(s[:3], days) - jp >= 2.0 - 1e-9).reindex(RL[s].index).astype(float)).reindex(days).fillna(0.0) for s in RP) / len(RP); L["水曜ロール(5 本・金利差の門あり)"] = roll
rollng = sum(RL[s].reindex(days).fillna(0.0) for s in RP) / len(RP); L["　参考: 門なし"] = rollng
R2 = pd.read_csv("results/q332_roll5_hist15.csv"); r2 = R2[(R2.series == "Roll5(門 2.0)")].set_index("window").total_pct; mine = {k: round(float(roll[a:b].sum()) * 100, 2) for k, a, b in (("③ 2011-01〜2016-10", "2011-01-01", "2016-10-31"), ("② 2016-11〜2021-07", "2016-11-01", "2021-07-31"), ("① 2021-08〜2026-07", "2021-08-01", "2026-07-31"))}
print("照合 (2) ロールの合計 %:", mine, "/ Q332:", r2.to_dict()); assert all(abs(mine[k] - float(r2[k])) < 0.02 for k in mine)
# (3) 金の順張り
g = pd.read_csv("data_dukascopy/XAUUSD_day.csv"); g["t"] = pd.to_datetime(g["timestamp"]); g = g[(g.volume > 0) & (g.t.dt.dayofweek <= 4)].set_index("t").sort_index()["close"]
px = g.resample("ME").last().dropna(); pos = np.sign(sum(np.sign(px.pct_change(lb)) for lb in (1, 3, 6, 12))).shift(1); pos.index = pos.index.to_period("M"); ret = g.pct_change().dropna(); mk = pd.PeriodIndex(ret.index, freq="M"); coef = pos.reindex(mk).fillna(0.0).values; first = ~pd.Series(mk).duplicated().values; lo = np.maximum(coef, 0.0)
L["金の順張り(買いの月だけ)"] = pd.Series(ret.values * lo - np.where(first & (lo != 0), 5e-4, 0.0), index=ret.index); L["　金の順張り(買いと売り)"] = pd.Series(ret.values * coef - np.where(first & (coef != 0), 5e-4, 0.0), index=ret.index)
c3 = round(float(L["金の順張り(買いの月だけ)"]["2011-01-01":"2016-10-31"].sum()) * 100, 1); print("照合 (3) 金・買いの月だけ ③ =", c3, "(Q354・Q359 −12.8)"); assert c3 == -12.8
# (4) GER40 のブレイク
src = open(os.path.join(HERE, "q52_donchian_vs_hold.py"), encoding="utf-8").read().split("cum = int(sys.argv[1])")[0]; P0 = qc.PRE0; qc.PRE0 = T("2013-01-01"); n = {"__name__": "q52"}; exec(compile(src, "q52", "exec"), n); bk = n["donchian"]("GER40", 120, "trail"); qc.PRE0 = P0
bk = bk.groupby(bk.index.normalize()).sum(); L["GER40 のブレイク(2013-10〜)"] = bk; c4 = round(float(bk.sum()) * 100, 1); print("照合 (4) GER40 の合計 =", c4, "(+46.5)"); assert c4 == 46.5
# (5) 荒れた週の月曜の夜の指数
VIX = q331.VIX; night = {}; cover = {}
for sym in ("US500", "NAS100", "US30", "JP225", "UK100"):
    P0 = qc.PRE0; qc.PRE0 = T("2011-01-01"); df = qc.load(sym); qc.PRE0 = P0; o, lw = df["open"], df["low"]; atr = qc.atr24(df); rows = {}
    for d in sorted(set(df.index[df.index.dayofweek == 0].normalize())):
        v = q331.fri(VIX, d)
        if not (v == v and v > 25): continue
        t = d + pd.Timedelta(hours=20); te = d + pd.Timedelta(hours=37)
        if t not in o.index or te not in o.index or np.isnan(atr.get(t, np.nan)): continue
        e = o[t]; sl = 3.0 * atr[t]; seg = lw[(lw.index >= t) & (lw.index < te)]; x = e - sl if (len(seg) and seg.min() <= e - sl) else o[te]
        rows[d] = (x / e - 1 - float(qc.cost(sym, np.array([e]))[0])) * (2.0 if v > 30 else 1.0)
    night[sym] = pd.Series(rows); cover[sym] = (str(df.index.min().date()), len(rows))
print("夜の指数: 銘柄ごとの始まりと回数", cover); NI = pd.DataFrame(night).sort_index(); L["荒れた週の月曜の夜の指数(5 本 × 0.2・ある銘柄だけ)"] = NI.fillna(0.0).sum(axis=1) * 0.2; L["　US500 だけ(1 本ぶん)"] = NI["US500"].dropna()
# (6) 月曜の指数(日足・月曜の始値 → 翌日の始値)
def duka_day(name):
    df = pd.read_csv(f"data_dukascopy/{name}_day.csv"); df["t"] = pd.to_datetime(df["timestamp"]); df = df[(df.high > df.low) & (df.t.dt.dayofweek <= 4)].set_index("t").sort_index(); return df
for sym in ("US500", "NAS100"):
    df = duka_day(sym); o2o = df["open"].shift(-1) / df["open"] - 1.0; L[f"月曜の指数 {sym}(日足)"] = (o2o[df.index.dayofweek == 0] - base.IDX_COST[sym]).dropna()
# (7) USDJPY の逆張り v4(日足・参考)
_orig = base.load_daily; a0, a1 = base.W_ALL0, base.W_ALL1
def dd_(name):
    df = pd.read_csv(f"data_dukascopy/{name}_day.csv"); df["t"] = pd.to_datetime(df["timestamp"]); df = df[(df.volume > 0) & (df.t.dt.dayofweek <= 4)].set_index("t").sort_index(); return df[["open", "high", "low", "close"]]
base.load_daily = dd_; base.W_ALL0, base.W_ALL1 = T("2003-01-01"), T("2025-12-31")
try: v4 = base.v4_cell("USDJPY")
finally: base.load_daily = _orig; base.W_ALL0, base.W_ALL1 = a0, a1
v4 = v4.groupby(v4.index.normalize()).sum(); L["USDJPY の逆張り v4(日足・参考)"] = v4; c7 = round(float(v4["2011-01-01":"2016-10-31"].sum()) * 100, 1); print("照合 (7) v4 ③ =", c7, "(Q354 −16.3)"); assert c7 == -16.3
# ---- 表 ----
Y = pd.DataFrame({k: (s.groupby(s.index.year).sum() * 100).round(2) for k, s in L.items()}).T; Y = Y[[y for y in range(2011, 2027) if y in Y.columns]]
first_ = {k: s.index.min() for k, s in L.items()}; last_ = {k: s.index.max() for k, s in L.items()}
for k in L:
    for y in Y.columns:
        if y < first_[k].year or y > last_[k].year: Y.loc[k, y] = np.nan
Y.to_csv("results/q366_all_legs_yearly.csv"); print(Y.to_string())
WN = (("③ 2011-01〜2016-10", "2011-01-01", "2016-10-31"), ("② 2016-11〜2021-07", "2016-11-01", "2021-07-31"), ("① 2021-08〜", "2021-08-01", "2026-12-31"), ("全部 2011-01〜", "2011-01-01", "2026-12-31")); rows = []
for k, s in L.items():
    r = dict(leg=k, first=str(first_[k].date()), last=str(last_[k].date()))
    for wn, a, b in WN:
        x = s[a:b]; yrs = max((min(T(b), last_[k]) - max(T(a), first_[k])).days / 365.25, 0.01) if len(x) else 0
        r[f"total_{wn[0]}"] = round(float(x.sum()) * 100, 1) if len(x) else np.nan; r[f"per_year_{wn[0]}"] = round(float(x.sum()) * 100 / yrs, 2) if len(x) else np.nan
    yy = s["2011-01-01":].groupby(s["2011-01-01":].index.year).sum(); r["plus_years"] = f"{int((yy > 0).sum())}/{len(yy)}"; r["worst_year"] = f"{round(float(yy.min()) * 100, 1)}({int(yy.idxmin())})"; rows.append(r)
Wd = pd.DataFrame(rows); Wd.to_csv("results/q366_all_legs_windows.csv", index=False); print(Wd.to_string(index=False))
