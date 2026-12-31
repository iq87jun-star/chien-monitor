#!/usr/bin/env python3
"""Q255: 土日の「大きく動いた直後の戻り」(Q254 の A)は、直前の 1 日が荒れていない週末にだけ強いか。登録文面(ideas.csv の Q255)どおり、計算は 1 回。
使い方: python3 -I -B q255_quiet.py <q254_unseen.py の表 npz> <銘柄 例 XRP,LTC> <同値の扱い loss|drop> <出力 txt> <期間 例 2022-01-01:2026-12-01,2018-01-01:2022-01-01>
比 = 直前 24 時間(t−15 分まで)の 1 分ごとの動きの平均 ÷ 直前 28 日の同じ平均。静か = 比 ≤ 線(1.25)。ぶれは週ごとにまとめる。"""
import datetime as dt, os, sys
import numpy as np
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from q254_unseen import SHAPE, T0, U, Z0, D, value, trades
LINE = 1.25; DAY, LONG, BACK = 1440, 40320, 15
def table(Z, coins, tie):
    """銘柄・形ごとに、土日の取引の (区切りの日, 勝ち, 比)。同値を除く時は落とす"""
    R = {}
    for c in coins:
        v = value(Z[c + '_o'], Z[c + '_c']); h = int(np.flatnonzero(Z[c + '_o'] >= 0)[0]); d0 = dt.datetime.fromtimestamp((h + T0) * 60, U).date(); nm = D(d0.year + d0.month // 12, d0.month % 12 + 1, 1); st = max(d0 if d0.day == 1 else nm, D(2018, 1, 1)) if tie == 'drop' else D(2018, 1, 1); first = 0 if tie == 'loss' else (st - Z0).days * 1440
        r = np.zeros(len(v)); g = (v[1:] >= 0) & (v[:-1] >= 0); r[1:][g] = np.abs(np.log(v[1:][g] / v[:-1][g])); s = np.r_[0.0, np.cumsum(r)]; mean = lambda t, k: (s[t - BACK + 1] - s[t - BACK + 1 - k]) / k
        for name, (W, p, L) in list(SHAPE.items())[:3]:
            T, sg, e, x = trades(v, W, p, L, first); y = -sg * (x - e); d = (T + 60) // 1440; k = ((d + 1) % 7 >= 5) & (T - BACK - LONG >= h); k &= (y != 0) if tie == 'drop' else True
            T, y, d = T[k], y[k], d[k]; R[(c, name)] = (d, y >= (10**6 if tie == 'loss' else 1), mean(T, DAY) / mean(T, LONG))
    return R
def diff(d, w, q):
    """静か − 荒れ(ポイント)と、週ごとにまとめた z"""
    n1, n2 = q.sum(), (~q).sum()
    if not n1 or not n2: return float('nan'), float('nan')
    p1, p2 = w[q].mean(), w[~q].mean(); k = (d + 1) // 7; k = k - k.min(); i = np.where(q, (w - p1) / n1, -(w - p2) / n2); s = float((np.bincount(k, i) ** 2).sum()) ** .5; return 100 * (p1 - p2), (p1 - p2) / s
def main(tab, coins, tie, out, spans):
    Z = np.load(tab); coins = coins.split(','); R = table(Z, coins, tie); P = []; pr = P.append
    for sp in spans.split(','):
        a, b = ((D.fromisoformat(x) - Z0).days for x in sp.split(':')); pr('=== %s(土日だけ、同値は%s)' % (sp.replace(':', ' 〜 ') + ' の前の日まで', '負け' if tie == 'loss' else '除く'))
        for name in list(SHAPE)[:3]:
            X = {c: tuple(z[(R[(c, name)][0] >= a) & (R[(c, name)][0] < b)] for z in R[(c, name)]) for c in coins}; d, w, x = (np.concatenate([X[c][i] for c in coins]) for i in range(3))
            if not len(d): continue
            for ln in ((LINE, 1.0, 1.5) if name.startswith('A') else (LINE,)):
                q = x <= ln; e = diff(d, w, q); pr('%s 線 %.2f | 静か %.2f%%(%d、%d 勝ち) 荒れ %.2f%%(%d、%d) 差 %+.2fpt z %.1f | 静かの割合 %.0f%%' % (name, ln, 100 * w[q].mean() if q.any() else float('nan'), q.sum(), w[q].sum(), 100 * w[~q].mean() if (~q).any() else float('nan'), (~q).sum(), w[~q].sum(), *e, 100 * q.mean()))
            L_ = []
            for c in coins:
                dd, ww, xx = X[c]; q = xx <= LINE
                if q.any() and (~q).any(): L_.append('%s 静か %.1f(%d) 荒れ %.1f(%d) %+.1f' % (c, 100 * ww[q].mean(), q.sum(), 100 * ww[~q].mean(), (~q).sum(), diff(dd, ww, q)[0]))
            pr('    ' + ' / '.join(L_))
            if name.startswith('A'):
                L_ = []
                for y in range(2018, 2027):
                    m = (d >= (D(y, 1, 1) - Z0).days) & (d < (D(y + 1, 1, 1) - Z0).days); q = x[m] <= LINE
                    if q.any() and (~q).any(): L_.append('%d 静か %.1f(%d) 荒れ %.1f(%d)' % (y, 100 * w[m][q].mean(), q.sum(), 100 * w[m][~q].mean(), (~q).sum()))
                pr('    年ごと: ' + ' / '.join(L_))
    t = '\n'.join(P); print(t); open(out, 'w', encoding='utf-8').write(t + '\n')
if __name__ == '__main__': main(*sys.argv[1:6])
