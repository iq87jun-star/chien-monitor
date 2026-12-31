#!/usr/bin/env python3
"""Q258(診断): 仲値の直後の短い下(Q239 の 1 分・3 分)を、いまのザオプションの本番の脚に足した時の成績。登録文面(ideas.csv の Q258)どおり。金額(万円)は画面にだけ出す。README には比だけを書く。
使い方: python3 -I -B q258_add_to_live.py <全部の脚の 1 本ずつの csv(非公開。Q231 と同じ表)> <data/q239_rounds.csv> [経路の本数。既定 40000] [--miss 勝つ注文,負ける注文] [--harm 割合] [--pay 倍率]
  買え方「い」の中身を変える時だけ付ける(登録は --miss 0.3,0.3 --harm 0.02、倍率は 1 分の USDJPY 1.95・ほか 1.90)。本番で断られ方や倍率を測った後の数え直しに使う。
1 年の経路 = 13 週のかたまり 4 つを無作為につなぐ。勝率の下げと買えない注文のくじは、経路 100 本ごとに引き直す。6 通りを 3 つずつ同時に計算して 40 秒ほど"""
import sys, csv, datetime as dt
from concurrent.futures import ProcessPoolExecutor
import numpy as np
D = dt.date; A = D(2012, 1, 2); N = 5353; YR = N / 365.25; H0, R0 = 163200., 81600.; ARG = sys.argv[1:]   # H0・R0 = 半分にする決まりの線(q231 と同じ)
def opt(k, d): return [float(x) for x in ARG[ARG.index(k) + 1].split(',')] if k in ARG else d
MISS, HARM, PAY = opt('--miss', [.3, .3]), opt('--harm', [.02])[0], opt('--pay', [None])[0]; NP = int(ARG[2]) if len(ARG) > 2 and ARG[2].isdigit() else 40000
# 土台に値の穴がある期間(追補406)は、足す脚も数えない
HOLES = [(D(2023, 7, 3), D(2023, 7, 7)), (D(2024, 8, 26), D(2024, 8, 30)), (D(2024, 12, 16), D(2025, 1, 10)), (D(2025, 6, 23), D(2025, 6, 27)), (D(2025, 7, 14), D(2025, 7, 25)), (D(2026, 5, 4), D(2026, 8, 7))]
B = [r for r in csv.DictReader(open(ARG[0], encoding='utf-8-sig')) if r['layer'] == '1']
day = np.array([int(r['day_index']) for r in B]); st = np.array([float(r['stake_yen']) for r in B]); win = np.array([int(r['win']) for r in B]); pay = np.array([float(r['payout_minus_1']) for r in B]); nk = np.array([r['factor'] == '仲値' for r in B])
UNIT = float(np.median(st[nk])); wr, wn = win.mean(), win[nk].mean()   # UNIT = いまの仲値の基準の額(強弱の倍率が 1 の時)
def leg(col, holes=True):
    o = []
    for r in csv.DictReader(open(ARG[1], encoding='utf-8')):
        d = D.fromisoformat(r['day']); i = (d - A).days
        if 0 <= i < N and not (holes and any(a <= d <= b for a, b in HOLES)): o.append((i, int(r[col]) >= 2, PAY - 1 if PAY else .95 if col == 'm1' and r['pair'] == 'USDJPY' else .90))
    return tuple(np.array(x) for x in zip(*o))
L = {'1分': leg('m1'), '3分': leg('m3')}; CASES = [(None, 0), ('1分', 1.), ('1分', .5), ('3分', 1.), ('3分', .5)]; WORLD = {0: '検証どおり', 3: '−3pt', '3c': '−3pt でまとまる'}
def rule(X, m):
    """X = 経路 × 日 の損益(満額)。前の日までの累計で決めた半分を掛けて払う。戻り値 = 1 年の合計・最大の落ち込み"""
    cum = np.zeros(X.shape[0]); pk = cum.copy(); half = np.zeros(X.shape[0], bool); c = cum.copy(); p2 = cum.copy(); dd = cum.copy(); H, R = H0 * m, R0 * m
    for t in range(X.shape[1]):
        x = X[:, t]; c += np.where(half, .5 * x, x); p2 = np.maximum(p2, c); dd = np.maximum(dd, p2 - c); cum += x; pk = np.maximum(pk, cum); g = pk - cum; half = np.where(g > H, True, np.where(g <= R, False, half))
    return c, dd
def daily(i, s, w, p): return np.bincount(i, weights=np.where(w, s * p, -s), minlength=N)
def hist(b, leg_, k):
    x = daily(day[~nk], st[~nk], win[~nk] == 1, pay[~nk]) * b + daily(day[nk], st[nk], win[nk] == 1, pay[nk])
    if leg_: a, w, p = L[leg_]; x = x + daily(a, np.full(len(a), UNIT * k), w, p)
    return x
def sim(a):
    """1 年の経路。world = 勝率の下げ方、buy = 'あ'(全部買えた)/ 'い'(一部が買えず、いまの仲値の見込みが HARM 下がる)。戻り値 = {(大きさ, 脚, 額): (利益, 落ち込み)}、足す脚だけの利益"""
    world, buy = a; W = N // 7; G = 400; per = NP // G; out = {(b, l, k): ([], []) for b in (1., 1.664) for l, k in CASES}; only = {l: [] for l in L}; r = np.random.default_rng(258)
    for g in range(G):
        s = r.integers(0, W - 13 + 1, size=(per, 4)); ix = (s[:, :, None] * 7 + np.arange(91)[None, None, :]).reshape(per, -1)
        w = win == 1; f = r.random(len(w)); u = r.random(N); C = {}; rl = {l: (r.random(len(L[l][0])), r.random(len(L[l][0]))) for l in L}
        q0 = np.full(len(w), .03 / wr if world == 3 else 0.); q = q0 + (nk * HARM / (wn * 1.85) if buy == 'い' else 0); hit = u < .03 / wr if world == '3c' else np.zeros(N, bool)   # まとまる = 日ごとのくじ 1 つで、その日の勝ちが全部負けになる
        for l in L:
            a, z, p = L[l]; z = z & ~(rl[l][0] < (.03 / z.mean() if world == 3 else 0)) & ~hit[a]; keep = rl[l][1] >= np.where(z, *MISS) if buy == 'い' else np.ones(len(z), bool); C[l] = daily(a[keep], np.full(keep.sum(), UNIT), z[keep], p[keep]); only[l].append(C[l][ix].sum(1))
        E = {n: (daily(day[~nk], st[~nk], v[~nk], pay[~nk]), daily(day[nk], st[nk], v[nk], pay[nk])) for n, v in ((0, w & ~(f < q0) & ~hit[day]), (1, w & ~(f < q) & ~hit[day]))}
        for (b, l, k), o in out.items(): e = E[bool(l)]; c, d = rule((e[0] * b + e[1] + (k * C[l] if l else 0))[ix], b); o[0].append(c); o[1].append(d)
    return {k: tuple(np.concatenate(v) / 1e4 for v in o) for k, o in out.items()}, {l: np.concatenate(v) / 1e4 for l, v in only.items()}
if __name__ == '__main__':
    print('土台: %d 本(年 %.0f)、勝率 %.1f%%、仲値 %.1f%%(%d)' % (len(B), len(B) / YR, 100 * wr, 100 * wn, nk.sum()))
    for k in L: a, w, p = L[k]; h = leg({'1分': 'm1', '3分': 'm3'}[k], False); print('足す脚 %s: %d 本(年 %.0f、%d 日)勝率 %.1f%%、1 本あたり %+.1f%% | 穴の期間も数えると %d 本 %.1f%%' % (k, len(a), len(a) / YR, len(set(a)), 100 * w.mean(), 100 * np.where(w, p, -1).mean(), len(h[0]), 100 * h[1].mean()))
    print('\n== 過去の並びのまま(決まり込み。万円、かっこは土台との比)')
    for b in (1., 1.664):
        for l, k in CASES:
            c, d = rule(hist(b, l, k)[None], b); c, d = c[0] / YR / 1e4, d[0] / 1e4; c0, d0 = (c, d) if not l else (c0, d0); print('大きさ %.3f 足す脚 %s ×%.1f: 年 %.1f(%.3f)、最大の落ち込み %.1f(%.3f)' % (b, l, k, c, c / c0, d, d / d0))
    X = [(w, g) for g in 'あい' for w in WORLD]
    with ProcessPoolExecutor(3) as ex:
        for (world, buy), (o, only) in zip(X, ex.map(sim, X)):
            print('\n== 1 年の経路 %d 本、買え方 %s、勝率 %s(万円、かっこは土台との比)' % (NP, buy, WORLD[world]))
            for (b, l, k), (c, d) in o.items():
                m, m0, q, q0 = np.median(c), np.median(o[(b, None, 0)][0]), np.percentile(d, 95), np.percentile(o[(b, None, 0)][1], 95); print('大きさ %.3f %s ×%.1f: 利益の真ん中 %.1f(%.3f)、10%% 点 %.1f、負ける年 %.2f%% | 落ち込みの 95%% 点 %.1f(%.3f)、予算を超える割合 %.1f%% | 同じ落ち込みでの利益の比 %.3f' % (b, l, k, m, m / m0, np.percentile(c, 10), 100 * (c < 0).mean(), q, q / q0, 100 * (d > 50 + 1e-9).mean(), m / m0 * q0 / q))
            for l, v in only.items(): v = v * 1e4 / UNIT; print('  足す脚だけ %s(決まりなし。賭け金の何本ぶんか): 10%% %+.1f・真ん中 %+.1f・90%% %+.1f、負ける年 %.1f%%' % (l, *np.percentile(v, (10, 50, 90)), 100 * (v < 0).mean()))
