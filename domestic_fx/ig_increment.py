"""D7 補足: 国内の半分の配分(M4 8.75・NK 10)に I1 NAS100(月曜の指数)を w 倍足すと伸びが増えるか。前半で決めた w を後半に当てる。"""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import portfolio_kelly as P
D = pd.read_csv(os.path.join(P.HERE, "results", "ig_candidates_daily.csv"), index_col=0, parse_dates=True)
names = ["M4 月曜の円クロス", "NK 仲値の売り"]; R, W = P.matrix("国内", names)
x = D["I1_NAS100"]; idx = R.index.union(x.dropna().index); R = R.reindex(idx).fillna(0.0); W = W.reindex(idx).fillna(0.0); x = x.reindex(idx).fillna(0.0)
h1 = idx < P.HALF; g = lambda s: float(np.mean(np.log1p(s))) * 252
base = R.values @ np.array([8.75, 10.0])
print(" w | 年あたりの対数の伸び 全期間 / 前半 / 後半 | 証拠金(M4 ÷ 25 + 指数 ÷ 10)")
best = None
for w in np.arange(0, 6.01, 0.5):
    s = pd.Series(base + w * x.values, index=idx)
    print(f" {w:.1f} | {g(s):+.3f} / {g(s[h1]):+.3f} / {g(s[~h1]):+.3f} | {8.75/25 + w/10:.2f}")
    if best is None or g(s[h1]) > best[1]: best = (w, g(s[h1]))
w = best[0]; s = pd.Series(base + w * x.values, index=idx); s0 = pd.Series(base, index=idx)
print(f"前半で最良の w = {w:.1f} → 後半 {g(s[~h1]):+.3f}(足さない場合 {g(s0[~h1]):+.3f})")
wk = P.weekly(pd.DataFrame({"a": s}), pd.DataFrame({"a": np.minimum(s, 0)}), np.array([1.0]))
for lab, ww in (("足さない", 0.0), (f"NAS100 {w:.1f} 倍を足す", w)):
    s2 = pd.DataFrame({"a": base + ww * x.values}, index=idx); wk = P.weekly(s2, s2.clip(upper=0) + pd.DataFrame({"a": W.values @ np.array([8.75, 10.0])}, index=idx).clip(upper=0), np.array([1.0]))
    b1 = P.boot(wk, 52, 0.20315); b5 = P.boot(wk, 260, 0.20315)
    print(f"{lab}: 1 年の中央 {b1['med']*100:+.1f}%(悪い 5% {b1['p05']*100:+.1f}%)税引後 {b1['med_tax']*100:+.1f}% | 5 年の落ち込み 95% 点 {b5['dd_p95']*100:.1f}%")
