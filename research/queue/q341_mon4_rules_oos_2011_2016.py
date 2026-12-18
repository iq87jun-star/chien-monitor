# -*- coding: utf-8 -*-
"""docs/244 Q341(I-34・セル 3・2026-12-19 登録): 月曜の円クロスの 3 つの決まり(T1 200 日線の縮小・T2 VIX による決済の切り替え・T3 SKEW の見送り)を、
作るときに使っていない 2011-01〜2016-10 のデータで、あり / なし で比べる。模型 = Q331 の簡易の月曜 4 銘柄(FTMO 0397 の重み × 6.0・週次)。
判定: 成立 = ③ で「あり」の Sharpe が「なし」より高く、③ の最悪月が「なし」より悪くない。②① は照合。
使い方: cd research && python3 -W ignore queue/q341_mon4_rules_oos_2011_2016.py <累積セル数>   出力: results/q341_mon4_rules_oos_2011_2016.csv"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT)
import numpy as np, pandas as pd, importlib.util
cum = int(sys.argv[1]); sys.argv = ["x", "none"]
spec = importlib.util.spec_from_file_location("q331", os.path.join(HERE, "q331_fx_hist15.py")); q331 = importlib.util.module_from_spec(spec); spec.loader.exec_module(q331)
WF = {"GBPJPY": 0.2603, "EURJPY": 0.2663, "AUDJPY": 0.2152, "USDJPY": 0.2583}; MULT = 6.0
def basket(e1=True, skew=False, tilt=True):
    z = None
    for s, w in WF.items():
        S = q331.shots(s, e1=e1, skew=skew); x = S.r * (S.fac if tilt else 1.0) * w * MULT; z = x if z is None else z.add(x, fill_value=0.0)
    return z.sort_index()
WINS = (("W3", pd.Timestamp("2011-01-01"), pd.Timestamp("2016-10-31")), ("W2", pd.Timestamp("2016-11-01"), pd.Timestamp("2021-07-31")), ("W1", pd.Timestamp("2021-08-01"), pd.Timestamp("2026-07-31")))
def st(x, a, b):
    x = x[(x.index >= a) & (x.index <= b)]; m = x.groupby(x.index.to_period("M")).sum() * 100
    return round(float(x.sum()) * 100, 2), round(float(x.mean() / x.std(ddof=1) * np.sqrt(52)), 2), round(float(m.min()), 2), len(x)
BASE = basket(); b3 = st(BASE, *WINS[0][1:]); b2 = st(BASE, *WINS[1][1:]); b1 = st(BASE, *WINS[2][1:])
assert (b3[0], b2[0], b1[0]) == (-47.17, 47.85, 85.11), (b3, b2, b1); print("照合 OK(Q333 の基準の合計)", flush=True)
TESTS = (("T1 200 日線の縮小", BASE, basket(tilt=False)), ("T2 VIX による決済の切り替え", BASE, basket(e1=False)), ("T3 SKEW の見送り", basket(skew=True), BASE))
rows = []
for nm, on, off in TESTS:
    r = dict(rule=nm, cells=1)
    for k, a, b in WINS:
        t1, s1, w1, n1 = st(on, a, b); t0, s0, w0, n0 = st(off, a, b); r.update({f"total_on_{k}": t1, f"total_off_{k}": t0, f"sharpe_on_{k}": s1, f"sharpe_off_{k}": s0, f"worst_on_{k}": w1, f"worst_off_{k}": w0, f"weeks_on_{k}": n1, f"weeks_off_{k}": n0})
    r["verdict"] = "成立" if (r["sharpe_on_W3"] > r["sharpe_off_W3"] and r["worst_on_W3"] >= r["worst_off_W3"]) else "③ では成立しない"
    r["same_dir_W2W1"] = bool(r["sharpe_on_W2"] > r["sharpe_off_W2"] and r["sharpe_on_W1"] > r["sharpe_off_W1"]); rows.append(r); print(r, flush=True)
D = pd.DataFrame(rows); D.to_csv("results/q341_mon4_rules_oos_2011_2016.csv", index=False)
for k in ("W3", "W2", "W1"): print(k, D[["rule", f"total_on_{k}", f"total_off_{k}", f"sharpe_on_{k}", f"sharpe_off_{k}", f"worst_on_{k}", f"worst_off_{k}", f"weeks_on_{k}", f"weeks_off_{k}"]].to_string(index=False))
print(D[["rule", "verdict", "same_dir_W2W1"]].to_string(index=False)); print("セル", int(D.cells.sum()), "・累積", cum, "→", cum + int(D.cells.sum()))
# 参考(判定に使わない): ③ の年ごとの あり − なし
for nm, on, off in TESTS:
    dlt = (on.reindex(on.index.union(off.index)).fillna(0) - off.reindex(on.index.union(off.index)).fillna(0)); y = (dlt.groupby(dlt.index.year).sum() * 100).round(2); print(nm, "あり − なし 年ごと %:", {k: v for k, v in y.items() if 2011 <= k <= 2016})
