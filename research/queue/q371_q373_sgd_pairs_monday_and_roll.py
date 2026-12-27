# -*- coding: utf-8 -*-
"""docs/244 Q371(工学・照合)・Q372(セル 2)・Q373(セル 2)(2026-12-27 登録・ユーザー「登録実行」)。
データ = research/fetch_histdata.py で作った data_hist15/USDSGD_h1_hd.csv.gz・SGDJPY_h1_hd.csv.gz(HistData の 1 分足・売値)。
Q371: 照合(SGDJPY と USDJPY ÷ USDSGD の月曜 24 時間の値動きの相関 ≥ 0.98・Yahoo の日足との週次の相関 ≥ 0.98)。
Q372: SGDJPY に月曜の円クロスの決まり(Q331 の shots と同じ・費用 往復 4 pips)。新規 1 + 改良系 1(Mon5 対 Mon4)。
Q373: USDSGD・SGDJPY の水曜ロール(水曜 20:00 UTC 売り → 木曜 00:00 UTC 決済)。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q371_q373_sgd_pairs_monday_and_roll.py <累積セル数>"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import numpy as np, pandas as pd, importlib.util
from math import comb
cum = int(sys.argv[1]); sys.argv = ["x", "none"]; T = pd.Timestamp; pd.set_option("display.width", 260)
P331 = os.path.join(HERE, "q331_fx_hist15.py"); spec = importlib.util.spec_from_file_location("q331", P331); q331 = importlib.util.module_from_spec(spec); spec.loader.exec_module(q331)
def hd(sym): return pd.read_csv(os.path.join(ROOT, "data_hist15", f"{sym}_h1_hd.csv.gz"), parse_dates=["t"]).set_index("t")
SJ = hd("SGDJPY"); US = hd("USDSGD"); UJ = q331.spliced("USDJPY"); print("SGDJPY", SJ.index.min(), "〜", SJ.index.max(), len(SJ), "/ USDSGD", US.index.min(), "〜", US.index.max(), len(US), flush=True)
# ---------------- Q371: 照合 ----------------
chk = []
def mon24(o):
    t = o.index[(o.index.dayofweek == 0) & (o.index.hour == 4)]; t2 = t + pd.Timedelta(hours=24); ok = t2.isin(o.index); return pd.Series(o.reindex(t2[ok]).values / o.reindex(t[ok]).values - 1, index=t[ok])
j = SJ.index.intersection(US.index).intersection(UJ.index); syn = (UJ["open"].reindex(j) / US["open"].reindex(j)); a = mon24(SJ["open"].reindex(j)); b = mon24(syn); k = a.index.intersection(b.index)
c1 = float(np.corrcoef(a[k], b[k])[0, 1]); dev = float((a[k] - b[k]).abs().median()) * 1e4; chk.append(dict(check="SGDJPY と USDJPY ÷ USDSGD の月曜 24 時間の値動き", n=len(k), corr=round(c1, 4), median_abs_dev_bps=round(dev, 2), ok=bool(c1 >= 0.98))); print(chk[-1], flush=True)
lvl = float((SJ["open"].reindex(j) / syn - 1).abs().median()) * 1e4; print("水準のずれ(SGDJPY ÷ 合成 − 1 の絶対値の真ん中・bps):", round(lvl, 2))
try:
    import yfinance as yf
    for sym, tk in (("SGDJPY", "SGDJPY=X"), ("USDSGD", "USDSGD=X")):
        y = yf.download(tk, start="2010-01-01", end="2026-11-15", interval="1d", progress=False, auto_adjust=False)["Close"]; y = (y.iloc[:, 0] if hasattr(y, "columns") else y).dropna(); y.index = pd.DatetimeIndex(y.index).tz_localize(None)
        h = hd(sym)["close"]; hv = h.reindex(h.index.union(y.index)).ffill().shift(1).reindex(y.index).dropna(); y = y[hv.index]   # 訂正(docs/244 12/27): Yahoo の日付 D の終値 = D の 0 時 UTC ごろの値 → 1 時間足の「D の 0 時より前の最後の終値」と比べる
        wy = y.resample("W-FRI").last().pct_change().dropna(); wd = hv.resample("W-FRI").last().pct_change().dropna(); kk = wy.index.intersection(wd.index)
        cc = float(np.corrcoef(wy[kk], wd[kk])[0, 1]); chk.append(dict(check=f"{sym} の週次の変化: HistData と Yahoo の日足", n=len(kk), corr=round(cc, 4), median_abs_dev_bps=round(float((wy[kk] - wd[kk]).abs().median()) * 1e4, 2), ok=bool(cc >= 0.98))); print(chk[-1], flush=True)
except Exception as ex:
    chk.append(dict(check="Yahoo の日足との照合", n=0, corr=np.nan, median_abs_dev_bps=np.nan, ok=None)); print("Yahoo の日足は取得できず(照合 2 は未実施):", repr(ex)[:120], flush=True)
C = pd.DataFrame(chk); C.to_csv("results/q371_histdata_sgd_check.csv", index=False); assert bool(C.ok.iloc[0]), "照合 1 を満たさない → このデータは使わない"
if any(x is False for x in C.ok.tolist()): raise SystemExit("照合を満たさない → このデータは使わない")
# ---------------- Q372: SGDJPY の月曜 ----------------
WF = {"GBPJPY": 0.2603, "EURJPY": 0.2663, "AUDJPY": 0.2152, "USDJPY": 0.2583}; S = {s: q331.shots(s) for s in WF}; X = pd.DataFrame({s: S[s].r * S[s].fac * WF[s] for s in WF}).sort_index().fillna(0.0); mon4 = X.sum(axis=1)
W = {"W3": (T("2011-01-01"), T("2016-10-31")), "W2": (T("2016-11-01"), T("2021-07-31")), "W1": (T("2021-08-01"), T("2026-07-31"))}
w3 = round(float(mon4[W["W3"][0]:W["W3"][1]].sum()) * 600, 2); w2 = round(float(mon4[W["W2"][0]:W["W2"][1]].sum()) * 600, 2); w1 = round(float(mon4[W["W1"][0]:W["W1"][1]].sum()) * 600, 2); print("照合 Mon4 × 6.0:", w3, w2, w1, "(Q333: −47.17・+47.85・+85.11)"); assert (w3, w2, w1) == (-47.17, 47.85, 85.11)
src = open(P331, encoding="utf-8").read(); assert src.count("rs.append(x / e - 1 - 3 * 0.01 / e)") == 1
def shots_cost(cp):
    n = {"__name__": "q331c", "__file__": P331, "COSTP": cp}; exec(compile(src.replace("rs.append(x / e - 1 - 3 * 0.01 / e)", "rs.append(x / e - 1 - COSTP * 0.01 / e)"), P331, "exec"), n)
    n["spliced"] = lambda sym: hd(sym); return n["shots"]("SGDJPY")
def st(x, a, b):
    x = x[(x.index >= a) & (x.index <= b)]; m = x.groupby(pd.PeriodIndex(x.index, freq="M")).sum(); kpos = int((m > 0).sum()); n = len(m)
    return dict(total=round(float(x.sum()) * 100, 2), sharpe=round(float(x.mean() / x.std(ddof=1) * np.sqrt(52)), 2) if x.std() > 0 else 0.0, worst_month=round(float(m.min()) * 100, 2), months=n, plus=kpos, p=sum(comb(n, i) for i in range(kpos, n + 1)) / 2 ** n if n else 1.0)
SG = {cp: shots_cost(cp) for cp in (4, 3, 6)}; sg = (SG[4].r * SG[4].fac).reindex(mon4.index).fillna(0.0); mon5 = mon4 * 0.8 + sg * 0.2; rows = []
print("SGDJPY の月曜の数:", len(SG[4]), SG[4].index.min().date(), "〜", SG[4].index.max().date(), flush=True)
for nm, x, cells in (("Mon4(いまの 4 本・倍率 1)", mon4, 0), ("SGDJPY 単独(費用 4 pips・倍率 1)", sg, 1), ("Mon5(4 本 × 0.8 + SGDJPY × 0.2)", mon5, 1), ("参考: SGDJPY 費用 3 pips", (SG[3].r * SG[3].fac).reindex(mon4.index).fillna(0.0), 0), ("参考: SGDJPY 費用 6 pips", (SG[6].r * SG[6].fac).reindex(mon4.index).fillna(0.0), 0)):
    r = dict(form=nm, cells=cells)
    for k, (a, b) in W.items(): r.update({f"{kk}_{k}": v for kk, v in st(x, a, b).items()})
    rows.append(r)
A = pd.DataFrame(rows); b4 = A.iloc[0]; m5 = A.iloc[2]; ok = {k: bool(m5[f"sharpe_{k}"] > b4[f"sharpe_{k}"] and m5[f"worst_month_{k}"] >= b4[f"worst_month_{k}"]) for k in W}; improved = all(ok.values())
IS = st(sg, T("2021-10-01"), T("2024-12-31")); PRE = st(sg, T("2016-01-01"), T("2021-09-30")); OOS = st(sg, T("2025-01-01"), T("2026-12-31")); thr = 0.05 / (cum + 4); newok = bool(IS["p"] < thr and PRE["plus"] / max(PRE["months"], 1) >= 0.5 and IS["total"] > 0 and OOS["total"] > 0)
A["verdict"] = ["基準", "通過" if newok else "棄却", "改良 成立(口座模型での確認を次に登録する候補)" if improved else "改良 不成立(足さない)", "参考", "参考"]; A.to_csv("results/q372_sgdjpy_monday.csv", index=False)
print("== Q372 =="); print(A[["form", "verdict", "total_W3", "total_W2", "total_W1", "sharpe_W3", "sharpe_W2", "sharpe_W1", "worst_month_W3", "worst_month_W2", "worst_month_W1"]].to_string(index=False)); print("改良系の 3 窓:", ok, "・SGDJPY 単独(§1): 探索", IS["plus"], "/", IS["months"], "p", round(IS["p"], 4), "前の窓", PRE["plus"], "/", PRE["months"], "OOS 合計 %", OOS["total"], "閾値", f"{thr:.2e}")
Xw = X.copy(); Xw["SGDJPY"] = sg; print("週次の相関(SGDJPY と 4 本):", {s: round(float(np.corrcoef(Xw["SGDJPY"], Xw[s])[0, 1]), 2) for s in WF}); Y = pd.DataFrame({"Mon4": mon4, "SGDJPY": sg, "Mon5": mon5}); Yy = (Y.groupby(Y.index.year).sum() * 100).round(2).T; Yy.to_csv("results/q372_yearly.csv"); print(Yy.to_string(), flush=True)
# ---------------- Q373: 水曜ロール ----------------
def roll(h, cost):
    o = h["open"]; t = o.index[(o.index.dayofweek == 2) & (o.index.hour == 20)]; t2 = t + pd.Timedelta(hours=4); ok_ = t2.isin(o.index); e = o.reindex(t[ok_]).values; x = o.reindex(t2[ok_]).values; return pd.Series(-(x / e - 1) - cost / e, index=t[ok_].normalize())
RL = {"USDSGD の売り(費用 3 pips)": roll(US, 0.0003), "SGDJPY の売り(費用 4 pips)": roll(SJ, 0.04)}; rows = []
SP = (("2011〜15 年", "2011-01-01", "2015-12-31"), ("前の窓 2016-01〜2021-09", "2016-01-01", "2021-09-30"), ("探索 2021-10〜2024-12", "2021-10-01", "2024-12-31"), ("OOS 2025-01〜", "2025-01-01", "2026-12-31"), ("2016〜22 年", "2016-01-01", "2022-12-31"), ("2023〜25 年", "2023-01-01", "2025-12-31"), ("2026 年", "2026-01-01", "2026-12-31"))
for nm, s in RL.items():
    r = dict(leg=nm)
    for wn, a, b in SP:
        x = s[a:b]; m = x.groupby(pd.PeriodIndex(x.index, freq="M")).sum(); kpos = int((m > 0).sum()); n = len(m); r[f"mean_bps_{wn}"] = round(float(x.mean()) * 1e4, 2); r[f"n_{wn}"] = len(x); r[f"plus_{wn}"] = f"{kpos}/{n}"; r[f"p_{wn}"] = sum(comb(n, i) for i in range(kpos, n + 1)) / 2 ** n if n else 1.0
    pre = r["plus_前の窓 2016-01〜2021-09"].split("/"); r["verdict"] = "通過" if (r["p_探索 2021-10〜2024-12"] < thr and int(pre[0]) / max(int(pre[1]), 1) >= 0.5 and r["mean_bps_探索 2021-10〜2024-12"] > 0 and r["mean_bps_OOS 2025-01〜"] > 0) else "棄却"; rows.append(r)
B = pd.DataFrame(rows); B.to_csv("results/q373_sgd_wednesday_roll.csv", index=False); print("== Q373 =="); print(B[["leg", "verdict"] + [c for c in B.columns if c.startswith("mean_bps_")]].to_string(index=False)); print(B[["leg"] + [c for c in B.columns if c.startswith("plus_") or c.startswith("p_探索")]].to_string(index=False))
# いまのロール 5 本(門あり)との月次の相関: Q366 と同じ作りの系列を結果のファイルから読まず、USDJPY の水曜の売り(門なし)で代用
uj = roll(UJ, 0.03); mm = pd.DataFrame({"USDJPY の売り(門なし)": uj, **RL}).groupby(lambda d: pd.Period(d, "M")).sum().dropna(); print("月次の相関(2016 年〜):"); print(mm["2016-01":].corr().round(2).to_string())
print("Q372: SGDJPY 単独", A.verdict.iloc[1], "/ Mon5", A.verdict.iloc[2], "/ Q373:", dict(zip(B.leg, B.verdict))); print("セル 4・累積", cum, "→", cum + 4)
