# -*- coding: utf-8 -*-
"""docs/244 Q333(セル 4・2026-12-16 登録・「実行」): 月曜の円クロスに「効かない時期は休む規則」を付けた場合の 15 年。
基準 = Q331 の簡易の模型の月曜 4 銘柄(FTMO 0397 の重み × 6.0・200 日線の縮小と VIX の決済あり・SKEW なし)の週次。
型: R1 = 4 銘柄の合計の直近 52 週の紙の成績 ≤ 0 の週は休む / R2 = 26 週 / R3 = 104 週 / R4 = 銘柄ごとに 52 週。
    休んでいる間も紙の成績(建てていたら)で数える。履歴が窓より短い間は 13 週以上あればある分で判定・13 週未満は建てる。
判定: 改善 = (i) ③ の損失が基準の半分以下(または黒字)・(ii) ②・① の Sharpe が基準 − 0.10 以上・(iii) ② + ① の損益が基準の 80% 以上。
使い方: cd research && python3 -W ignore queue/q333_mon4_pause_rule_hist15.py <累積セル数>   出力: results/q333_mon4_pause_rule_hist15.csv・_ref.csv"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT)
import numpy as np, pandas as pd, importlib.util
cum = int(sys.argv[1]); sys.argv = ["x", "none"]
spec = importlib.util.spec_from_file_location("q331", os.path.join(HERE, "q331_fx_hist15.py")); q331 = importlib.util.module_from_spec(spec); spec.loader.exec_module(q331)
WF = {"GBPJPY": 0.2603, "EURJPY": 0.2663, "AUDJPY": 0.2152, "USDJPY": 0.2583}; PAIRS = list(WF)
S = {s: q331.shots(s) for s in PAIRS}; X = pd.DataFrame({s: S[s].r * S[s].fac * WF[s] * 6.0 for s in PAIRS}).sort_index().fillna(0.0)   # 紙の成績(銘柄ごと・週)
print("週の数", len(X), X.index.min().date(), "〜", X.index.max().date(), flush=True)
def flag(paper, n):
    """直近 n 週(その週を含まない)の合計 > 0 なら建てる。履歴 13 週未満は建てる。"""
    v = paper.values; out = np.ones(len(v), bool)
    for i in range(len(v)):
        k = min(i, n)
        if k >= 13: out[i] = v[i - k:i].sum() > 0
    return pd.Series(out, index=paper.index)
tot = X.sum(axis=1)
FORMS = {"基準(常に建てる)": tot, "R1 合計 52 週": tot * flag(tot, 52), "R2 合計 26 週": tot * flag(tot, 26), "R3 合計 104 週": tot * flag(tot, 104),
         "R4 銘柄ごと 52 週": sum(X[s] * flag(X[s], 52) for s in PAIRS)}
ON = {"基準(常に建てる)": pd.Series(1.0, index=tot.index), "R1 合計 52 週": flag(tot, 52).astype(float), "R2 合計 26 週": flag(tot, 26).astype(float), "R3 合計 104 週": flag(tot, 104).astype(float),
      "R4 銘柄ごと 52 週": sum(flag(X[s], 52).astype(float) for s in PAIRS) / len(PAIRS)}
W = {"W3": (pd.Timestamp("2011-01-01"), pd.Timestamp("2016-10-31")), "W2": (pd.Timestamp("2016-11-01"), pd.Timestamp("2021-07-31")), "W1": (pd.Timestamp("2021-08-01"), pd.Timestamp("2026-07-31")), "ALL": (pd.Timestamp("2011-01-01"), pd.Timestamp("2026-07-31"))}
def st(x, a, b):
    x = x[(x.index >= a) & (x.index <= b)]; c = x.cumsum(); dd = float((c - c.cummax()).min()) * 100
    return round(x.sum() * 100, 2), round(float(x.mean() / x.std(ddof=1) * np.sqrt(52)), 2) if x.std() > 0 else 0.0, round(dd, 2)
rows = []; base = None
for nm, x in FORMS.items():
    r = dict(form=nm, cells=0 if base is None else 1)
    for k, (a, b) in W.items():
        t, sh, dd = st(x, a, b); r[f"total_{k}"] = t; r[f"sharpe_{k}"] = sh; r[f"maxdd_{k}"] = dd; o = ON[nm]; r[f"on_{k}"] = round(float(o[(o.index >= a) & (o.index <= b)].mean()) * 100, 1)
    if base is None: base = r; r["verdict"] = "基準"
    else:
        c1 = (r["total_W3"] >= 0) or (base["total_W3"] < 0 and r["total_W3"] >= base["total_W3"] / 2)
        c2 = r["sharpe_W2"] >= base["sharpe_W2"] - 0.10 and r["sharpe_W1"] >= base["sharpe_W1"] - 0.10
        c3 = (r["total_W2"] + r["total_W1"]) >= 0.8 * (base["total_W2"] + base["total_W1"])
        r["c1_w3_loss_half"] = bool(c1); r["c2_sharpe"] = bool(c2); r["c3_keep80"] = bool(c3); r["verdict"] = "改善" if (c1 and c2 and c3) else "不成立"
    rows.append(r)
D = pd.DataFrame(rows); D.to_csv("results/q333_mon4_pause_rule_hist15.csv", index=False)
print(D[["form", "verdict", "total_W3", "total_W2", "total_W1", "sharpe_W3", "sharpe_W2", "sharpe_W1", "sharpe_ALL", "on_W3", "on_W2", "on_W1", "maxdd_ALL"]].to_string(index=False))
print(D[["form", "c1_w3_loss_half", "c2_sharpe", "c3_keep80"]].to_string(index=False))
imp = D[D.verdict == "改善"]; print("選び方の結論:", imp.sort_values("sharpe_ALL").iloc[-1].form if len(imp) else "休む規則は採らない")
print("セル", int(D.cells.sum()), "・累積", cum, "→", cum + int(D.cells.sum()))
# 年ごと(基準と R1)
Y = pd.DataFrame({nm: (x.groupby(x.index.year).sum() * 100).round(2) for nm, x in FORMS.items()}); print(Y.to_string())
# 参考: Instant v1.23(GBPJPY だけ × 3.222)に休む規則を当てた場合の道のり
g = S["GBPJPY"].r * S["GBPJPY"].fac * 3.222; g = g.reindex(X.index).fillna(0.0); ref = []
for nm, x in (("v1.23 そのまま", g), ("v1.23 + R1(4 銘柄の合計 52 週で判定)", g * flag(tot, 52)), ("v1.23 + GBPJPY 自身の 52 週で判定", g * flag(X["GBPJPY"], 52))):
    arr = x.values; idx = np.arange(len(x))
    for wn, (a, b) in (("③ 2011-01〜2016-10", W["W3"]), ("② 2016-11〜2021-07", W["W2"]), ("① 2021-08〜2026-07", W["W1"]), ("全部", W["ALL"])):
        cols = idx[(x.index >= a) & (x.index <= b)]; ref.append(dict(form=nm, window=wn, week_mean_pct=round(arr[cols].mean() * 100, 3), **q331.run_inst(arr, cols))); print(ref[-1], flush=True)
pd.DataFrame(ref).to_csv("results/q333_mon4_pause_rule_hist15_ref.csv", index=False)
