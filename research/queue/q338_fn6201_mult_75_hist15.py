# -*- coding: utf-8 -*-
"""docs/244 Q338(I-31・診断・セル 0・2026-12-17 登録): FN 6201 の月曜 6.0 → 7.5 倍の案(Q325)を 2011〜2016 年の相場で見る。
模型 = Q331 (c) の作り(月曜の 4 銘柄・週の終わりで判定・開始週から順に 52 週)+ 損失枠の残りに比例する縮小(下限 0.5)。開始 98,426 ドル・目標 +8%・失格 −9%。
決め方: ③ で 7.5 倍の失格が 6.0 倍より 5 ポイント以上高い、または ③ の合格が下回る → 「2011〜16 年型の相場に弱い」と知らせる。
使い方: cd research && python3 -W ignore queue/q338_fn6201_mult_75_hist15.py   出力: results/q338_fn6201_mult_75_hist15.csv"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT)
import numpy as np, pandas as pd, importlib.util
sys.argv = ["x", "none"]
spec = importlib.util.spec_from_file_location("q331", os.path.join(HERE, "q331_fx_hist15.py")); q331 = importlib.util.module_from_spec(spec); spec.loader.exec_module(q331)
WF = {"GBPJPY": 0.2603, "EURJPY": 0.2663, "AUDJPY": 0.2152, "USDJPY": 0.2583}
S = {s: q331.shots(s) for s in WF}; unit = None
for s, w in WF.items():
    x = S[s].r * S[s].fac * w; unit = x if unit is None else unit.add(x, fill_value=0.0)
unit = unit.sort_index()
WINS = (("W3", "③ 2011-01〜2016-10", pd.Timestamp("2011-01-01"), pd.Timestamp("2016-10-31")), ("W2", "② 2016-11〜2021-07", pd.Timestamp("2016-11-01"), pd.Timestamp("2021-07-31")), ("W1", "① 2021-08〜2026-07", pd.Timestamp("2021-08-01"), pd.Timestamp("2026-07-31")))
def run(mult, a, b, start=98425.53 / 1e5 - 1, target=0.08, mdd=0.10, pad=0.01, smin=0.5, n_weeks=52):
    v = unit.values * mult; idx = np.where((unit.index >= a) & (unit.index <= b))[0]; reach = fail = 0; wk = []
    for i in idx:
        c = start; res = 0
        for j in range(i, min(i + n_weeks, len(v))):
            s = min(max((c + mdd) / mdd, smin), 1.0); c += v[j] * s
            if c >= target: res = 1; wk.append(j - i + 1); break
            if c <= -mdd + pad: res = 2; break
        reach += res == 1; fail += res == 2
    n = len(idx); return dict(n=n, reach=round(reach / n * 100, 1), fail=round(fail / n * 100, 1), und=round((n - reach - fail) / n * 100, 1), weeks=int(np.median(wk)) if wk else None)
rows = []
for mult in (6.0, 7.5):
    for k, wn, a, b in WINS: rows.append(dict(mult=mult, win=k, window=wn, **run(mult, a, b))); print(rows[-1], flush=True)
D = pd.DataFrame(rows); D.to_csv("results/q338_fn6201_mult_75_hist15.csv", index=False)
g = lambda m, k, c: float(D[(D.mult == m) & (D.win == k)][c].iloc[0])
print("照合(②① で 7.5 倍の合格 ≥ 6.0 倍):", all(g(7.5, k, "reach") >= g(6.0, k, "reach") for k in ("W2", "W1")))
weak = (g(7.5, "W3", "fail") >= g(6.0, "W3", "fail") + 5.0) or (g(7.5, "W3", "reach") < g(6.0, "W3", "reach"))
print("決め方の結論:", "7.5 倍の案は 2011〜16 年型の相場に弱い(ユーザーに知らせる)" if weak else "案はそのまま")
