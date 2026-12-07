"""D5 補足: N2(月曜の円クロスの横展開)を M4 に足すと良くなるか。月曜の建玉の合計を同じにして、N2 に回す割合 a を変える(国内の上限配分 = 月曜 17.5 倍・仲値 20 倍)。
前半で最良の a を後半に当てる。使い方: python3 -I n2_increment.py <data_dukascopy> <data_ext>"""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import portfolio_kelly as P
D = pd.read_csv(os.path.join(P.HERE, "results", "new_methods_daily.csv"), index_col=0, parse_dates=True)
names = ["M4 月曜の円クロス", "NK 仲値の売り"]; R, W = P.matrix("国内", names)
n2 = D["N2"].reindex(R.index.union(D.index)).fillna(0.0); R = R.reindex(n2.index).fillna(0.0); W = W.reindex(n2.index).fillna(0.0)
def series(a, mon=17.5, nk=20.0):
    m = R.iloc[:, 0] * mon * (1 - a) + n2 * mon * a
    tue = np.array([d.weekday() == 1 and (d - pd.Timedelta(days=1)) in set(R.index[R.iloc[:, 0] != 0]) for d in R.index])
    k = np.where(tue, min(nk, 20 - mon), nk)
    return m + R.iloc[:, 1] * k
h1 = R.index < P.HALF
print(" a(N2 の割合)| 年あたりの対数の伸び 全期間 / 前半 / 後半 | 月曜分だけの週次 Sharpe(年率)")
best = None
for a in np.arange(0, 1.01, 0.1):
    s = series(a); g = lambda x: float(np.mean(np.log1p(x))) * 252
    mon = (R.iloc[:, 0] * (1 - a) + n2 * a); wk = mon.groupby(mon.index.to_period("W-SUN")).sum(); wk = wk[wk != 0]
    sh = wk.mean() / wk.std() * np.sqrt(52)
    print(f"  {a:.1f} | {g(s):+.3f} / {g(s[h1]):+.3f} / {g(s[~h1]):+.3f} | {sh:.2f}")
    if best is None or g(s[h1]) > best[1]: best = (a, g(s[h1]))
a = best[0]; print(f"前半で最良の a = {a:.1f} → 後半の伸び {float(np.mean(np.log1p(series(a)[~h1])))*252:+.3f}(a = 0 なら {float(np.mean(np.log1p(series(0)[~h1])))*252:+.3f})")
