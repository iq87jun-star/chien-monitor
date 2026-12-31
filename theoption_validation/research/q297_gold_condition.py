#!/usr/bin/env python3
"""Q297: 金(XAUUSD)の直前 4 時間の向きで、いまの本番の脚(夜の円・仲値・EURAUD 8:00)の当たりやすさが分かれるか。2016 年からで見つけ(1 段目)、2009-03〜2015 年で 1 回だけ確かめる(2 段目)。登録文 = ideas.csv の Q297。賭けは増やさない。発注・設定には触らない。
本番の脚の作り方と値は q292_old_years(2012 年から FXCM の真ん中、2011 年までは HistData の買値)。金は q295_fetch_gold.py の 1 分ごとの真ん中(毎日 1 時間の休みがあるので、90 分以内の最後の気配を使う)。
使い方: python3 -I -B q297_gold_condition.py <2003〜2011 年の表 npz,…> <fd7.npz> <o2.npz> <French の zip> <to_live.py のある場所> <金の置き場> --null 種の始め 回数 … 金の向きだけを 30〜400 日ずらして、わけの無い時に何回通るか
        同 --find … 1 段目(2015 年までの向き別の数字は出さない)      同 --check 組,… … 2 段目(1 段目を通った組だけ)"""
import sys, os, collections, datetime as dt
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, q293_old_candidates as C, q295_gold as G
M = C.M; D = dt.date; F0, CUT, F1, H0, H1, OLD1 = D(2016, 1, 4), D(2021, 1, 1), C.N9, D(2009, 3, 16), D(2015, 12, 30), D(2011, 12, 30)
GR = {'夜の円': M.LIVE[1:4], '仲値': M.LIVE[:1], 'EURAUD 8:00': M.LIVE[4:5]}
def when(g, d, x):
    """買う時刻(1970 年からの UTC の分)"""
    b = (d.toordinal() - 719163) * 1440; return b + 55 if g == '仲値' else b - 60 if g.startswith('EURAUD') else b + 60 * (17 if g.startswith('AUDJPY') else x)
def rows(find):
    """(組、日、余り = 勝ち − 分岐、買う時刻)。2 段目の 2009〜2011 年は、これまでと同じく動きなしを半分の勝ちとする"""
    out = []; parts = [(True, F0, F1, '元', 0.)] if find else [(False, H0, OLD1, '直前', .5), (True, C.N0, H1, '元', 0.)]
    for new, a, b, how, tie in parts:
        for g, d, p, s, w, x in M.legs(M.Prices(new, None), a, b, how):
            for k, q in GR.items():
                if g in q: out.append((k, d, (1. if s > 0 else tie if s == 0 else 0.) - M.be(g), when(g, d, x)))
    return out
def value(src, y0, y1):
    c, T0 = G.gold(src, y0, y1); i = np.arange(len(c)); last = np.maximum.accumulate(np.where(c >= 0, i, -10**9)); prev = np.r_[-10**9, last[:-1]]
    def f(t): j = np.asarray(t) - T0; k = prev[np.clip(j, 0, len(c) - 1)]; return np.where((j >= 0) & (j < len(c)) & (j - k <= 90), c[np.maximum(k, 0)], -1)
    return f
def diff(x, day, s):
    """金が上げた時の余り − 下げた時の余り(pt)と、日でまとめた z"""
    a, b = s > 0, s < 0; n, m = a.sum(), b.sum()
    if min(n, m) < 30: return float('nan'), float('nan'), n, m, 0., 0.
    p, q = x[a].mean(), x[b].mean(); e = np.where(a, (x - p) / n, np.where(b, -(x - q) / m, 0.)); y = np.bincount(day, e); return 100 * (p - q), (p - q) / (y ** 2).sum() ** .5, n, m, 100 * p, 100 * q
def arrays(R, k, f, shift=0):
    q = [r for r in R if r[0] == k]; t = np.array([r[3] for r in q]) + shift * 1440; ds = np.array([r[1].toordinal() for r in q]); return np.array([r[2] for r in q]), np.unique(ds, return_inverse=True)[1], G.sg(f(t - 240), f(t), 1), ds
def passed(x, day, s, ds):
    z = diff(x, day, s); h = [diff(x[g], day[g], s[g])[0] for g in (ds < CUT.toordinal(), ds >= CUT.toordinal())]; return abs(z[0]) >= 3 and abs(z[1]) >= 2 and all(np.sign(v) == np.sign(z[0]) for v in h), z, h
if __name__ == '__main__':
    src, mode = sys.argv[6:8]; find = mode != '--check'; R = rows(find); f = value(src, 2015 if find else 2009, 2026 if find else 2015)
    if mode == '--null':
        a, k = int(sys.argv[8]), int(sys.argv[9]); T = collections.Counter(); Z = collections.defaultdict(list)
        for s in range(a, a + k):
            u = int(np.random.default_rng(s).integers(30, 401)) // 7 * 7
            for g in GR: ok, z, _ = passed(*arrays(R, g, f, -u)); T[g] += ok; Z[g].append(z[1])
        for g in GR: print('  %s: %d 回のうち線を通った %d 回、z の標準偏差 %.2f' % (g, k, T[g], np.nanstd(Z[g])))
        sys.exit()
    for g in GR:
        if not find and g not in sys.argv[8].split(','): continue
        x, day, s, ds = arrays(R, g, f); ok, z, h = passed(x, day, s, ds); line = '  %s: 金が上げ %d 本 余り %+.1fpt / 下げ %d 本 余り %+.1fpt、差 %+.1fpt(z %.2f)' % (g, z[2], z[4], z[3], z[5], z[0], z[1])
        if find: print(line + '、〜2020 年の差 %+.1f・2021 年〜 %+.1f | 金の向きが無い %d 本 → %s' % (h[0], h[1], (s == 0).sum(), '2 段目へ' if ok else '不合格'))
        else: w = np.sign(float(sys.argv[9].split(',')[sys.argv[8].split(',').index(g)])); print(line + ' | 金の向きが無い %d 本 → %s' % ((s == 0).sum(), '合格(仮)' if w * z[0] >= 2 and w * z[1] >= 1.64 else '惜しい' if w * z[0] >= 2 and w * z[1] >= 1.28 else '不合格'))
