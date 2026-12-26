# -*- coding: utf-8 -*-
"""docs/244 Q363・Q364・Q365(2026-12-25 登録・ユーザー「登録実行」)。
Q363(改良系・セル 1): 月曜の円クロスに金利差の門(相手通貨 − 円 ≥ 2.0 ポイント・銘柄ごと)。判定 = Q333 の 3 条件。
Q364(改良系・セル 1): 20 日の値動きの大きさが直近 252 日の三分位の中の月曜だけ建てる門(Q6)。判定 = ③・② の両方で Sharpe が基準より高く最悪の月が悪化しない。
Q365(診断・セル 1): VIX ÷ VIX3M > 1 の翌営業日 14 UTC に US500 を買い 5 営業日後の 14 UTC に決済(Q35 の c)を 2011-09〜2015-12 に当てる。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q363_q365_mon_filters_and_vix_backwardation.py <累積セル数>"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import numpy as np, pandas as pd, importlib.util
cum = int(sys.argv[1]); sys.argv = ["x", "none"]
import q_common as qc
from q20_wed_swap_carry import RATES
spec = importlib.util.spec_from_file_location("q331", os.path.join(HERE, "q331_fx_hist15.py")); q331 = importlib.util.module_from_spec(spec); spec.loader.exec_module(q331)
T = pd.Timestamp; pd.set_option("display.width", 260)
WF = {"GBPJPY": 0.2603, "EURJPY": 0.2663, "AUDJPY": 0.2152, "USDJPY": 0.2583}; PAIRS = list(WF)
S = {s: q331.shots(s) for s in PAIRS}; X = pd.DataFrame({s: S[s].r * S[s].fac * WF[s] * 6.0 for s in PAIRS}).sort_index().fillna(0.0); tot = X.sum(axis=1)
print("週の数", len(X), X.index.min().date(), "〜", X.index.max().date(), flush=True)
W = {"W3": (T("2011-01-01"), T("2016-10-31")), "W2": (T("2016-11-01"), T("2021-07-31")), "W1": (T("2021-08-01"), T("2026-07-31")), "ALL": (T("2011-01-01"), T("2026-07-31"))}
def st(x, a, b):
    x = x[(x.index >= a) & (x.index <= b)]; c = x.cumsum(); dd = float((c - c.cummax()).min()) * 100; m = x.groupby(pd.PeriodIndex(x.index, freq="M")).sum()
    return dict(total=round(x.sum() * 100, 2), sharpe=round(float(x.mean() / x.std(ddof=1) * np.sqrt(52)), 2) if x.std() > 0 else 0.0, maxdd=round(dd, 2), worst_month=round(float(m.min()) * 100, 2))
def row(nm, x, on, cells):
    r = dict(form=nm, cells=cells)
    for k, (a, b) in W.items():
        z = st(x, a, b); r.update({f"{kk}_{k}": v for kk, v in z.items()}); r[f"on_{k}"] = round(float(on[(on.index >= a) & (on.index <= b)].mean()) * 100, 1)
    return r
base = row("基準(常に建てる)", tot, pd.Series(1.0, index=tot.index), 0)
R3 = pd.read_csv("results/q333_mon4_pause_rule_hist15.csv"); r3 = R3[R3.form == "基準(常に建てる)"].iloc[0]
assert all(abs(base[f"total_{k}"] - r3[f"total_{k}"]) < 0.005 and abs(base[f"sharpe_{k}"] - r3[f"sharpe_{k}"]) < 0.005 for k in ("W3", "W2", "W1")), (base, dict(r3)); print("照合 OK(基準が Q333 の基準の行を再現):", {k: (base[f"total_{k}"], base[f"sharpe_{k}"]) for k in ("W3", "W2", "W1")}, flush=True)
# ---------------- Q363: 金利差の門 ----------------
EXT = {"USD": [("2008-12-16", 0.25)], "JPY": [("2008-12-19", 0.10)], "GBP": [("2009-03-05", 0.50)],
       "AUD": [("2010-11-03", 4.75), ("2011-11-02", 4.50), ("2011-12-07", 4.25), ("2012-05-02", 3.75), ("2012-06-06", 3.50), ("2012-10-03", 3.25), ("2012-12-05", 3.00), ("2013-05-08", 2.75), ("2013-08-07", 2.50), ("2015-02-04", 2.25), ("2015-05-06", 2.00)],
       "EUR": [("2009-04-08", 0.25), ("2011-04-13", 0.50), ("2011-07-13", 0.75), ("2011-11-09", 0.50), ("2011-12-14", 0.25), ("2012-07-11", 0.00), ("2014-06-11", -0.10), ("2014-09-10", -0.20), ("2015-12-09", -0.30)]}
FIRST = {"USD": ("2015-12-17", 0.50), "JPY": ("2016-02-16", -0.10), "GBP": ("2016-08-04", 0.25), "AUD": ("2016-05-04", 1.75), "EUR": ("2016-03-16", -0.40)}
for c in EXT: assert tuple(RATES[c][0]) == FIRST[c], (c, RATES[c][0]); assert EXT[c][-1][0] < RATES[c][0][0]
def rate(ccy, idx):
    s = pd.Series({T(d): r for d, r in EXT[ccy] + list(RATES[ccy])}).sort_index(); return s.reindex(idx.union(s.index)).ffill().reindex(idx)
jp = rate("JPY", X.index); DIFF = pd.DataFrame({s: rate(s[:3], X.index) - jp for s in PAIRS}); GATE = DIFF >= 2.0 - 1e-9
print("門が開いている週の割合 %(銘柄 × 期間):"); print(pd.DataFrame({k: {s: round(float(GATE[s][(X.index >= a) & (X.index <= b)].mean()) * 100, 1) for s in PAIRS} for k, (a, b) in W.items()}).to_string(), flush=True)
rows = [dict(base)]
for nm, f, cells in (("G 金利差 2.0 以上の銘柄だけ", 0.0, 1), ("参考: 門の下は 0.5 倍", 0.5, 0)):
    x = sum(X[s] * np.where(GATE[s], 1.0, f) for s in PAIRS); on = sum(np.where(GATE[s], 1.0, f) for s in PAIRS) / len(PAIRS); r = row(nm, x, pd.Series(on, index=X.index), cells)
    c1 = (r["total_W3"] >= 0) or (base["total_W3"] < 0 and r["total_W3"] >= base["total_W3"] / 2); c2 = r["sharpe_W2"] >= base["sharpe_W2"] - 0.10 and r["sharpe_W1"] >= base["sharpe_W1"] - 0.10; c3 = (r["total_W2"] + r["total_W1"]) >= 0.8 * (base["total_W2"] + base["total_W1"])
    r.update(c1_w3_loss_half=bool(c1), c2_sharpe=bool(c2), c3_keep80=bool(c3), verdict=("改善" if (c1 and c2 and c3) else "棄却") if cells else ("参考: " + ("3 条件を満たす" if (c1 and c2 and c3) else "満たさない"))); rows.append(r)
rows[0]["verdict"] = "基準"; A = pd.DataFrame(rows); A.to_csv("results/q363_mon4_rate_diff_gate.csv", index=False)
print("== Q363 =="); print(A[["form", "verdict", "total_W3", "total_W2", "total_W1", "sharpe_W3", "sharpe_W2", "sharpe_W1", "on_W3", "on_W2", "on_W1", "c1_w3_loss_half", "c2_sharpe", "c3_keep80"]].to_string(index=False))
bys = {s: {k: round(float(X[s][(X.index >= a) & (X.index <= b)].sum()) * 100, 2) for k, (a, b) in W.items() if k != "ALL"} for s in PAIRS}; byg = {s: {k: round(float((X[s] * GATE[s])[(X.index >= a) & (X.index <= b)].sum()) * 100, 2) for k, (a, b) in W.items() if k != "ALL"} for s in PAIRS}
print("銘柄ごとの合計 %(基準):", bys); print("銘柄ごとの合計 %(門あり):", byg, flush=True)
# ---------------- Q364: 値動きの大きさが中くらいの週だけ ----------------
dcs = {}
for s in PAIRS:
    h = q331.spliced(s); h = h[(h.high > h.low) | (h.volume > 0)]; dc = h["close"].groupby((h.index + pd.Timedelta(hours=2)).floor("D")).last(); dcs[s] = dc[dc.index.dayofweek <= 4]
r = pd.concat([dcs[s].pct_change() for s in PAIRS], axis=1).mean(axis=1); v = r.rolling(20).std(); lo = v.rolling(252).quantile(1 / 3).shift(1); hi = v.rolling(252).quantile(2 / 3).shift(1); v1 = v.shift(1)
ter = pd.Series(np.where(v1 <= lo, 0, np.where(v1 <= hi, 1, 2)), index=v.index).where(~(v1.isna() | lo.isna() | hi.isna())); tm = ter.reindex(X.index)
print("三分位の状態が決まらない月曜(③):", int(tm[(X.index >= W["W3"][0]) & (X.index <= W["W3"][1])].isna().sum()), "・状態の内訳(全期間):", tm.value_counts(dropna=False).to_dict(), flush=True)
rows = [dict(base)]; rows[0]["verdict"] = "基準"
for nm, k, cells in (("V 中くらいの週だけ", 1, 1), ("参考: 小さい週だけ", 0, 0), ("参考: 大きい週だけ", 2, 0)):
    on = (tm == k).astype(float); x = tot * on; rr = row(nm, x, on, cells); ok3 = rr["sharpe_W3"] > base["sharpe_W3"] and rr["worst_month_W3"] >= base["worst_month_W3"]; ok2 = rr["sharpe_W2"] > base["sharpe_W2"] and rr["worst_month_W2"] >= base["worst_month_W2"]
    rr.update(ok_W3=bool(ok3), ok_W2=bool(ok2), verdict=("確認できた" if (ok3 and ok2) else "棄却") if cells else "参考"); rows.append(rr)
B = pd.DataFrame(rows); B.to_csv("results/q364_mon4_mid_vol_gate.csv", index=False)
print("== Q364 =="); print(B[["form", "verdict", "total_W3", "total_W2", "total_W1", "sharpe_W3", "sharpe_W2", "sharpe_W1", "worst_month_W3", "worst_month_W2", "worst_month_W1", "on_W3", "on_W2", "on_W1", "ok_W3", "ok_W2"]].to_string(index=False), flush=True)
# ---------------- Q365: VIX の期間構造の逆転の後の US500 買い ----------------
def cboe(n):
    d = pd.read_csv(f"data_ext/{n}_History.csv"); d["d"] = pd.to_datetime(d["DATE"]); return d.set_index("d")["CLOSE"]
sg = (cboe("VIX") / cboe("VIX3M")).dropna(); cov = pd.Series(1, index=pd.DatetimeIndex([])); print("VIX ÷ VIX3M:", sg.index.min().date(), "〜", sg.index.max().date(), "・1 超の日", int((sg > 1).sum()), flush=True)
P0 = qc.PRE0; qc.PRE0 = T("2011-01-01"); df = qc.load("US500"); qc.PRE0 = P0; o = df["open"]; print("US500 の 1 時間足:", df.index.min(), "〜", df.index.max(), flush=True)
t14 = o.index[(o.index.hour == 14) & (o.index.dayofweek < 5)]; print("14 UTC の足がある日数(月ごと・2011-09〜2012-03):", pd.Series(1, index=t14).groupby(pd.PeriodIndex(t14, freq="M")).sum()["2011-09":"2012-03"].to_dict()); days14 = pd.Series(t14, index=t14.normalize()); bd = pd.DatetimeIndex(sorted(set(t14.normalize()))); sig_d = sg.reindex(bd); t_in, t_out = [], []
for i in range(len(bd) - 6):
    if sig_d.iloc[i] > 1: t_in.append(days14[bd[i + 1]]); t_out.append(days14[bd[i + 6]])
m = dict(zip(t_in, t_out)); tk = qc.nonoverlap(pd.DatetimeIndex(t_in), lambda t: m[t]); to = pd.DatetimeIndex([m[t] for t in tk]); rh = qc.trades("US500", tk, o.reindex(tk).values, np.ones(len(tk)), o.reindex(to).values); hold = pd.Series((to - tk).days, index=tk); rh2 = rh[hold.reindex(rh.index).values <= 12]   # 登録外の訂正: 1 時間足の欠けで保有が 12 日を超えた取引を除く版
# 日足(参考): 古い年は出来高が 0 で入っているので、値幅のある平日で選ぶ(訂正)
dd = pd.read_csv("data_dukascopy/US500_day.csv"); dd["t"] = pd.to_datetime(dd["timestamp"]); dd = dd[(dd.high > dd.low) & (dd.t.dt.dayofweek <= 4)].set_index("t").sort_index(); cl = dd["close"]; bdd = cl.index; sgd = sg.reindex(bdd); di, do = [], []
for i in range(len(bdd) - 6):
    if sgd.iloc[i] > 1: di.append(bdd[i + 1]); do.append(bdd[i + 6])
md = dict(zip(di, do)); dk = qc.nonoverlap(pd.DatetimeIndex(di), lambda t: md[t]); dto = pd.DatetimeIndex([md[t] for t in dk]); rd = qc.trades("US500", dk, cl.reindex(dk).values, np.ones(len(dk)), cl.reindex(dto).values)
def ev(x, a, b):
    y = x[(x.index >= a) & (x.index <= b)]; n = len(y)
    if n == 0: return dict(n=0, wins=0, win_pct=np.nan, mean_bps=np.nan, median_bps=np.nan, total_pct=0.0, worst_bps=np.nan, months=0, plus_months=0)
    mm = y.groupby(pd.PeriodIndex(y.index, freq="M")).apply(lambda q_: (1 + q_).prod() - 1)
    return dict(n=n, wins=int((y > 0).sum()), win_pct=round(float((y > 0).mean()) * 100, 1), mean_bps=round(float(y.mean()) * 1e4, 1), median_bps=round(float(y.median()) * 1e4, 1), total_pct=round(float(y.sum()) * 100, 1), worst_bps=round(float(y.min()) * 1e4, 1), months=len(mm), plus_months=int((mm > 0).sum()))
SP = (("未見 2011-09〜2015-12", T("2011-09-01"), T("2015-12-31 23:00")), ("前の窓 2016-01〜2021-09", T("2016-01-01"), T("2021-09-30 23:00")), ("Q35 の IS 2021-10〜2024-12", T("2021-10-01"), T("2024-12-31 23:00")), ("2025-01〜", T("2025-01-01"), T("2026-12-31")))
rows = [dict(kind="1 時間足(Q35 と同じ)", span=nm, **ev(rh, a, b)) for nm, a, b in SP] + [dict(kind="1 時間足・欠けで延びた取引を除く", span=nm, **ev(rh2, a, b)) for nm, a, b in SP]
rows += [dict(kind="日足(参考)", span=nm, **ev(rd, a, b)) for nm, a, b in (("2009-10〜2015-12", T("2009-10-01"), T("2015-12-31")), ("2011-09〜2015-12", T("2011-09-01"), T("2015-12-31")), ("2016-01〜2025-12", T("2016-01-01"), T("2025-12-31")))]
C = pd.DataFrame(rows); i35 = C[(C.kind == "1 時間足(Q35 と同じ)") & (C.span.str.startswith("Q35"))].iloc[0]; print("照合(Q35: 11 か月中 10 か月プラス・平均 +255 bps 前後):", dict(i35)); assert i35.months == 11 and i35.plus_months == 10 and abs(i35.mean_bps - 255) <= 15, dict(i35)
C["verdict"] = ""; kept = None
for kd in ("1 時間足(Q35 と同じ)", "1 時間足・欠けで延びた取引を除く"):
    u = C[(C.kind == kd) & (C.span.str.startswith("未見"))].iloc[0]; k_ = bool(u.n >= 8 and u.mean_bps > 0 and u.win_pct >= 60.0); C.loc[(C.kind == kd) & (C.span.str.startswith("未見")), "verdict"] = "方向は保たれた(紙の上の観察)" if k_ else "保たれなかった"; kept = k_ if kept is None else (kept and k_)
C.to_csv("results/q365_vix_backwardation_us500.csv", index=False); print("== Q365 =="); print(C.to_string(index=False))
tr = pd.DataFrame(dict(t_in=rh.index, hold_days=hold.reindex(rh.index).values, ret_bps=(rh.values * 1e4).round(1))); tr.to_csv("results/q365_trades_hourly.csv", index=False); print("未見の窓の取引:"); print(tr[(tr.t_in >= T("2011-09-01")) & (tr.t_in <= T("2015-12-31 23:00"))].to_string(index=False))
print("Q363:", A.verdict.iloc[1], "/ Q364:", B.verdict.iloc[1], "/ Q365:", "方向は保たれた" if kept else "保たれなかった"); print("セル 3・累積", cum, "→", cum + 3)
