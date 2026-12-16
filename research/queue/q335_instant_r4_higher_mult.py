# -*- coding: utf-8 -*-
"""docs/244 Q335(セル 3・2026-12-16 登録して実行): Instant(GBPJPY だけ)に休む規則 R4 を付けたうえで、倍率を 4 → 5 / 6 / 8 倍に上げた場合。
模型 = Q334 の A(簡易・並びを保つ・104 週)。休む印 = GBPJPY 自身の直近 52 週の紙の成績 ≤ 0 なら休む。
判定: 出せる倍率 = 3 期間とも「止まる」がいまの形(休まない × 4 倍)+ 2 ポイント以下の最大の倍率。
使い方: cd research && python3 -W ignore queue/q335_instant_r4_higher_mult.py <累積セル数>   出力: results/q335_instant_r4_higher_mult.csv"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT)
import numpy as np, pandas as pd, importlib.util
cum = int(sys.argv[1]); sys.argv = ["x", "none"]
spec = importlib.util.spec_from_file_location("q331", os.path.join(HERE, "q331_fx_hist15.py")); q331 = importlib.util.module_from_spec(spec); spec.loader.exec_module(q331)
S = q331.shots("GBPJPY"); unit = (S.r * S.fac).sort_index()                     # 1 倍あたりの週次(200 日線の縮小込み)
def flag(paper, n=52):
    v = paper.values; out = np.ones(len(v), bool)
    for i in range(len(v)):
        k = min(i, n)
        if k >= 13: out[i] = v[i - k:i].sum() > 0
    return pd.Series(out, index=paper.index)
FG = flag(unit)                                                                   # 符号だけで決まるので大きさに依らない
WINS = (("W3", "③ 2011-01〜2016-10", pd.Timestamp("2011-01-01"), pd.Timestamp("2016-10-31")), ("W2", "② 2016-11〜2021-07", pd.Timestamp("2016-11-01"), pd.Timestamp("2021-07-31")), ("W1", "① 2021-08〜2026-07", pd.Timestamp("2021-08-01"), pd.Timestamp("2026-07-31")))
def inst(x, a, b, weeks=104, start=20042.68 / 2e4 - 1, hwm0=20338.37 / 2e4 - 1, mdd=0.06, arm=0.02, tgt=0.10):
    v = x.values; idx = np.where((x.index >= a) & (x.index <= b))[0]; idx = idx[idx + weeks <= len(v)]; reach = dead = 0; wk = []
    for i in idx:
        c = start; hwm = max(hwm0, start); res = 0
        for j in range(i, i + weeks):
            floor = min(hwm - mdd, 0.0); s = min(max((c - floor) / mdd, 0.5), 1.0); c += v[j] * s
            if c <= floor + arm: res = 2; break
            hwm = max(hwm, c)
            if c >= tgt: res = 1; wk.append(j - i + 1); break
        reach += res == 1; dead += res == 2
    n = len(idx); return dict(n=n, reach=round(reach / n * 100, 1), stop=round(dead / n * 100, 1), undecided=round((n - reach - dead) / n * 100, 1), median_weeks=int(np.median(wk)) if wk else None)
rows = []
for F in (4, 5, 6, 8):
    for pz in (False, True):
        x = unit * 0.8055 * F * (FG if pz else 1.0); r = dict(mult=F, setting=round(0.8055 * F, 3), pause="R4 つき" if pz else "休まない", cells=1 if (pz and F > 4) else 0)
        for k, wn, a, b in WINS:
            o = inst(x, a, b); r.update({f"stop_{k}": o["stop"], f"reach_{k}": o["reach"], f"und_{k}": o["undecided"], f"weeks_{k}": o["median_weeks"]})
        rows.append(r); print(r, flush=True)
D = pd.DataFrame(rows); base = D[(D.mult == 4) & (D.pause == "休まない")].iloc[0]; r4 = D[(D.mult == 4) & (D.pause == "R4 つき")].iloc[0]
assert (base.stop_W3, base.stop_W2, base.stop_W1, base.reach_W3, base.reach_W2, base.reach_W1) == (83.0, 72.8, 4.9, 4.6, 26.4, 95.1), base.to_dict()
assert (r4.stop_W3, r4.stop_W2, r4.stop_W1, r4.reach_W3, r4.reach_W2, r4.reach_W1) == (43.0, 55.3, 3.1, 5.2, 43.5, 96.9), r4.to_dict(); print("照合 OK(Q334 の A の Instant の行)")
D["fits"] = [(r.pause == "R4 つき") and all(r[f"stop_{k}"] <= base[f"stop_{k}"] + 2.0 for k in ("W3", "W2", "W1")) for _, r in D.iterrows()]
D.to_csv("results/q335_instant_r4_higher_mult.csv", index=False)
print(D[["mult", "setting", "pause", "stop_W3", "reach_W3", "stop_W2", "reach_W2", "stop_W1", "reach_W1", "weeks_W1", "fits"]].to_string(index=False))
ok = D[D.fits]; print("出せる倍率:", int(ok.mult.max()) if len(ok) else "なし", "・セル", int(D.cells.sum()), "・累積", cum, "→", cum + int(D.cells.sum()))
