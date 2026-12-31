#!/usr/bin/env python3
"""Q298: ビットコインの直前 4 時間の向きで、いまの本番の脚(夜の円・仲値・EURAUD 8:00)の当たりやすさが分かれるか。Q297(金)と同じ数え方で、目印だけを替える。2022 年からで見つけ(1 段目)、2017-08〜2021 年で 1 回だけ確かめる(2 段目)。登録文 = ideas.csv の Q298。賭けは増やさない。発注・設定には触らない。
使い方: python3 -I -B q298_btc_condition.py <2003〜2011 年の表 npz,…> <fd7.npz> <o2.npz> <French の zip> <to_live.py のある場所> <暗号資産の表 cr2.npz> --null 種の始め 回数 / --find / --check 組,… 向き,…(+1 か −1)"""
import sys, os, collections, datetime as dt
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, q297_gold_condition as Q
D = dt.date; A0, CUT, A1, B0, B1 = D(2022, 1, 3), D(2024, 5, 1), Q.F1, D(2017, 8, 18), D(2021, 12, 30)
def value(src, y0, y1):
    """その時刻の直前の値(その分の始まりより前の、10 分以内の最後の終値)。y0〜y1 年の外は値なしにする"""
    Z = np.load(src); T0 = int(Z['t0']); c = Z['BTC_c'].astype(np.int64); i = np.arange(len(c)); d = (i + T0) // 1440; a, b = (D(y0, 1, 1).toordinal() - 719163, D(y1 + 1, 1, 1).toordinal() - 719163); c[(d < a) | (d >= b)] = -1
    last = np.maximum.accumulate(np.where(c >= 0, i, -10**9)); prev = np.r_[-10**9, last[:-1]]
    def f(t): j = np.asarray(t) - T0; g = (j >= 0) & (j < len(c)); k = prev[np.clip(j, 0, len(c) - 1)]; return np.where(g & (j - k <= 10), c[np.maximum(k, 0)], -1)
    return f
def rows(find):
    out = []; a, b = (A0, A1) if find else (B0, B1)
    for g, d, p, s, w, x in Q.M.legs(Q.M.Prices(True, None), a, b, '元'):
        for k, q in Q.GR.items():
            if g in q: out.append((k, d, float(s > 0) - Q.M.be(g), Q.when(g, d, x)))
    return out
if __name__ == '__main__':
    src, mode = sys.argv[6:8]; find = mode != '--check'; Q.CUT = CUT; R = rows(find); f = value(src, 2021 if find else 2017, 2026 if find else 2021)
    if mode == '--null':
        a, k = int(sys.argv[8]), int(sys.argv[9]); T = collections.Counter(); Z = collections.defaultdict(list)
        for s in range(a, a + k):
            u = int(np.random.default_rng(s).integers(30, 401)) // 7 * 7
            for g in Q.GR: ok, z, _ = Q.passed(*Q.arrays(R, g, f, -u)); T[g] += ok; Z[g].append(z[1])
        for g in Q.GR: print('  %s: %d 回のうち線を通った %d 回、z の標準偏差 %.2f' % (g, k, T[g], np.nanstd(Z[g])))
        sys.exit()
    for g in Q.GR:
        if not find and g not in sys.argv[8].split(','): continue
        x, day, s, ds = Q.arrays(R, g, f); ok, z, h = Q.passed(x, day, s, ds); line = '  %s: BTC が上げ %d 本 余り %+.1fpt / 下げ %d 本 余り %+.1fpt、差 %+.1fpt(z %.2f)' % (g, z[2], z[4], z[3], z[5], z[0], z[1])
        if find: print(line + '、〜2024-04 の差 %+.1f・2024-05〜 %+.1f | BTC の向きが無い %d 本 → %s' % (h[0], h[1], (s == 0).sum(), '2 段目へ' if ok else '不合格'))
        else: w = np.sign(float(sys.argv[9].split(',')[sys.argv[8].split(',').index(g)])); print(line + ' | BTC の向きが無い %d 本 → %s' % ((s == 0).sum(), '合格(仮)' if w * z[0] >= 2 and w * z[1] >= 1.64 else '惜しい' if w * z[0] >= 2 and w * z[1] >= 1.28 else '不合格'))
