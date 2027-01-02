# -*- coding: utf-8 -*-
"""docs/244 Q340(I-33・セル 2・2026-12-18 登録): FTMO 50k の本口座後の形(月曜 3.75 倍・縮小の下限 0.25・全停止 −9%)に休む規則 R4 を足す。
模型 = Q331 の簡易の週次(月曜の 4 銘柄・週の終わりで判定)・開始 0・開始週から順に 104 週・4 週ごとに開始残高を上回る分を出金して残高を開始に戻す・失格後は買い直さない。
判定: 採用候補 = 3 期間とも失格 ≤ 基準 + 1・③ の失格が 10 ポイント以上低い・②① の出金の合計 ≥ 基準の 90%。
使い方: cd research && python3 -W ignore queue/q340_ftmo50k_funded_pause_rule.py <累積セル数>   出力: results/q340_ftmo50k_funded_pause_rule.csv"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT)
import numpy as np, pandas as pd, importlib.util
cum = int(sys.argv[1]); sys.argv = ["x", "none"]
spec = importlib.util.spec_from_file_location("q331", os.path.join(HERE, "q331_fx_hist15.py")); q331 = importlib.util.module_from_spec(spec); spec.loader.exec_module(q331)
WF = {"GBPJPY": 0.2603, "EURJPY": 0.2663, "AUDJPY": 0.2152, "USDJPY": 0.2583}; PAIRS = list(WF); MULT = 3.75
def flag(paper, n=52):
    v = paper.values; out = np.ones(len(v), bool)
    for i in range(len(v)):
        k = min(i, n)
        if k >= 13: out[i] = v[i - k:i].sum() > 0
    return pd.Series(out, index=paper.index)
WINS = (("W3", pd.Timestamp("2011-01-01"), pd.Timestamp("2016-10-31")), ("W2", pd.Timestamp("2016-11-01"), pd.Timestamp("2021-07-31")), ("W1", pd.Timestamp("2021-08-01"), pd.Timestamp("2026-07-31")))
def funded(x, a, b, weeks=104, mdd=0.10, pad=0.01, smin=0.25, every=4):
    v = x.values; idx = np.where((x.index >= a) & (x.index <= b))[0]; idx = idx[idx + weeks <= len(v)]; fail = 0; pay = []; npay = []
    for i in idx:
        c = 0.0; out = 0.0; n = 0; dead = False
        for t, j in enumerate(range(i, i + weeks)):
            s = min(max((c + mdd) / mdd, smin), 1.0); c += v[j] * s
            if c <= -mdd + pad: dead = True; break
            if (t + 1) % every == 0 and c > 0: out += c; n += 1; c = 0.0
        fail += dead; pay.append(out); npay.append(n)
    n = len(idx); return dict(n=n, fail=round(fail / n * 100, 1), payout=round(float(np.mean(pay)) * 100, 2), payout_med=round(float(np.median(pay)) * 100, 2), n_pay=round(float(np.mean(npay)), 1))
rows = []
for nm, skew in (("FTMO 0397", False), ("FTMO 7058(SKEW の見送りあり)", True)):
    S = {s: q331.shots(s, skew=skew) for s in PAIRS}; X = pd.DataFrame({s: S[s].r * S[s].fac * WF[s] * MULT for s in PAIRS}).sort_index().fillna(0.0); F = pd.DataFrame({s: flag(X[s]) for s in PAIRS})
    for form, x, cells in (("基準(休まない)", X.sum(axis=1), 0), ("R4(銘柄ごとに休む)", (X * F).sum(axis=1), 1)):
        r = dict(acct=nm, form=form, cells=cells)
        for k, a, b in WINS:
            o = funded(x, a, b); r.update({f"fail_{k}": o["fail"], f"payout_{k}": o["payout"], f"paymed_{k}": o["payout_med"], f"npay_{k}": o["n_pay"], f"n_{k}": o["n"]})
        rows.append(r); print(r, flush=True)
D = pd.DataFrame(rows); V = []
for i in range(0, len(D), 2):
    b, r = D.iloc[i], D.iloc[i + 1]
    c1 = all(r[f"fail_{k}"] <= b[f"fail_{k}"] + 1.0 for k in ("W3", "W2", "W1")); c2 = r.fail_W3 <= b.fail_W3 - 10.0; c3 = (r.payout_W2 + r.payout_W1) >= 0.9 * (b.payout_W2 + b.payout_W1)
    V += ["基準", "採用候補" if (c1 and c2 and c3) else "本口座後も休む規則なし"]; print(b.acct, {"失格の悪化なし": bool(c1), "W3 の失格が 10 以上低い": bool(c2), "W2+W1 の出金 90% 以上": bool(c3), "出金の比 %": round(float((r.payout_W2 + r.payout_W1) / (b.payout_W2 + b.payout_W1)) * 100, 1)})
D["verdict"] = V; D.to_csv("results/q340_ftmo50k_funded_pause_rule.csv", index=False)
print(D[["acct", "form", "verdict", "fail_W3", "payout_W3", "fail_W2", "payout_W2", "fail_W1", "payout_W1", "npay_W1"]].to_string(index=False))
print("セル", int(D.cells.sum()), "・累積", cum, "→", cum + int(D.cells.sum()))
