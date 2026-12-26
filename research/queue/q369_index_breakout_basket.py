# -*- coding: utf-8 -*-
"""docs/244 Q369(セル 7 = 新規 6 + 改良系 1・2026-12-26 登録・ユーザー「登録実行」): GER40 のブレイクと同じ決まりを指数 6 本に当て、7 本の束にする。
決まり = q52 の donchian(sym, 120, "trail")(1 時間足・直前 120 本の高値を終値で上抜き → 次の足の始値で買い・建て時 ATR24 × 2.0 のトレイル・最長 240 本)。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q369_index_breakout_basket.py <累積セル数>"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import numpy as np, pandas as pd
from math import comb
cum = int(sys.argv[1]); sys.argv = ["x", "none"]
import q_common as qc
T = pd.Timestamp; pd.set_option("display.width", 260)
NEW = ["EUSTX50", "UK100", "JP225", "US30", "AUS200", "HK50"]; SYMS = ["GER40"] + NEW
src = open(os.path.join(HERE, "q52_donchian_vs_hold.py"), encoding="utf-8").read().split("cum = int(sys.argv[1])")[0]; P0 = qc.PRE0
def brk(sym, pre0):
    qc.PRE0 = pre0; n = {"__name__": "q52"}; exec(compile(src, "q52", "exec"), n); r = n["donchian"](sym, 120, "trail"); qc.PRE0 = P0; return r
# 照合: GER40 の年ごと(Q366 と同じ作り = 2013 年からの系列)
g13 = brk("GER40", T("2013-01-01")); g13 = g13.groupby(g13.index.normalize()).sum(); yy = (g13.groupby(g13.index.year).sum() * 100).round(2); print("照合 GER40 の年ごと(2018・2019・2020):", yy[2018], yy[2019], yy[2020]); assert (yy[2018], yy[2019], yy[2020]) == (-2.67, 1.50, 2.58)
A0 = T("2018-01-01"); R = {s: brk(s, A0) for s in SYMS}; D = {s: R[s].groupby(R[s].index.normalize()).sum() for s in SYMS}
BD = pd.bdate_range(A0, max(d.index.max() for d in D.values())); X = pd.DataFrame({s: D[s].reindex(BD).fillna(0.0) for s in SYMS}); X["B7"] = X[SYMS].mean(axis=1)
WN = (("前の窓 2018-01〜2021-09", T("2018-01-01"), T("2021-09-30")), ("探索 2021-10〜2024-12", T("2021-10-01"), T("2024-12-31")), ("OOS 2025-01〜", T("2025-01-01"), T("2026-12-31")), ("全部 2018-01〜", T("2018-01-01"), T("2026-12-31")))
def perf(x):
    m = x.groupby(pd.PeriodIndex(x.index, freq="M")).sum(); c = x.cumsum(); dd = float((c - c.cummax()).min()) * 100; k = int((m > 0).sum()); n = len(m); p = sum(comb(n, j) for j in range(k, n + 1)) / 2 ** n if n else 1.0
    return dict(total=round(float(x.sum()) * 100, 2), sharpe=round(float(x.mean() / x.std() * np.sqrt(252)), 2) if x.std() > 0 else 0.0, worst_month=round(float(m.min()) * 100, 2), maxdd=round(dd, 2), months=n, plus=k, p=p)
rows = []
for s in SYMS + ["B7"]:
    r = dict(leg=s, trades=len(R[s]) if s in R else int(sum(len(R[k]) for k in SYMS)))
    for wn, a, b in WN:
        z = perf(X[s][a:b]); tag = wn.split()[0]; r.update({f"{k}_{tag}": v for k, v in z.items()})
    z = perf(X[s]["2018-01-01":"2020-12-31"]); r["maxdd_2018_2020"] = z["maxdd"]; r["total_2018_2020"] = z["total"]; rows.append(r)
P = pd.DataFrame(rows); g = P[P.leg == "GER40"].iloc[0]; b7 = P[P.leg == "B7"].iloc[0]
ok = {t: bool(b7[f"sharpe_{t}"] > g[f"sharpe_{t}"] and b7[f"worst_month_{t}"] >= g[f"worst_month_{t}"]) for t in ("前の窓", "探索", "OOS")}; improved = all(ok.values())
thr = 0.05 / (cum + 7); P["cells"] = [0] + [1] * 6 + [1]
P["verdict"] = ["基準(GER40 単独)"] + [("通過" if (P.loc[i, "p_探索"] < thr and P.loc[i, "plus_前の窓"] / max(P.loc[i, "months_前の窓"], 1) >= 0.5 and P.loc[i, "total_探索"] > 0 and P.loc[i, "total_OOS"] > 0) else "棄却") for i in range(1, 7)] + ["改良 成立(口座模型での確認を次に登録する候補)" if improved else "改良 不成立(束は採らない)"]
P.to_csv("results/q369_index_breakout_basket.csv", index=False)
print(P[["leg", "trades", "total_前の窓", "total_探索", "total_OOS", "total_全部", "sharpe_前の窓", "sharpe_探索", "sharpe_OOS", "sharpe_全部", "worst_month_前の窓", "worst_month_探索", "worst_month_OOS", "maxdd_全部", "maxdd_2018_2020", "total_2018_2020"]].to_string(index=False))
print(P[["leg", "months_探索", "plus_探索", "p_探索", "months_前の窓", "plus_前の窓", "verdict"]].to_string(index=False)); print("閾値 p <", f"{thr:.2e}", "・改良系の 3 窓:", ok)
M = X[SYMS].groupby(pd.PeriodIndex(X.index, freq="M")).sum(); C = M.corr().round(2); C.to_csv("results/q369_monthly_corr.csv"); print("月次の相関:"); print(C.to_string()); print("GER40 とほかの 6 本の相関の平均:", round(float(C.loc["GER40", NEW].mean()), 2), "・7 本の全体の平均(対角を除く):", round(float((C.values.sum() - 7) / 42), 2))
Y = (X.groupby(X.index.year).sum() * 100).round(2).T; Y.to_csv("results/q369_yearly.csv"); print(Y.to_string())
print("セル 7・累積", cum, "→", cum + 7)
