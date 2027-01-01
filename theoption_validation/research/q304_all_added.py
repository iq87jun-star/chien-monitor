#!/usr/bin/env python3
"""Q304(診断): ザオプションの候補を全部、いまの本番の脚に足した時の 1 年。登録文面(ideas.csv の Q304)どおり。金額(万円)は画面にだけ出す。README には比だけを書く。
足す脚 = (1) 仲値の直後の下 1 分、(2) 月末のロンドンの戻り 5 分、H ドルカナダの下、A 金曜のユーロドルの下、G ユーロドルの上。土台・経路・半分にする決まりは q258_add_to_live.py と同じ。
使い方: python3 -I -B q304_all_added.py <全部の脚の 1 本ずつの csv(非公開)> <data/q239_rounds.csv> <fd7.npz> <o2.npz> <data/q224_london60_days.csv> [経路の本数。既定 40000] [--count(回数だけ)]"""
import sys, csv, datetime as dt
from concurrent.futures import ProcessPoolExecutor
from zoneinfo import ZoneInfo
import numpy as np
D = dt.date; DAY = dt.timedelta(1); A0 = D(2012, 1, 2); N = 5353; YR = N / 365.25; H0, R0 = 163200., 81600.; ARG = [x for x in sys.argv[1:] if not x.startswith('--')]; NP = int(ARG[5]) if len(ARG) > 5 else 40000
HOLES = [(D(2023, 7, 3), D(2023, 7, 7)), (D(2024, 8, 26), D(2024, 8, 30)), (D(2024, 12, 16), D(2025, 1, 10)), (D(2025, 6, 23), D(2025, 6, 27)), (D(2025, 7, 14), D(2025, 7, 25)), (D(2026, 5, 4), D(2026, 8, 7))]
LDN, NY, JST, U = ZoneInfo('Europe/London'), ZoneInfo('America/New_York'), ZoneInfo('Asia/Tokyo'), dt.timezone.utc; E0 = dt.datetime(2012, 1, 1, tzinfo=U); WMR = D(2015, 2, 16)
P7 = ('USDJPY', 'EURJPY', 'GBPJPY', 'AUDJPY', 'NZDJPY', 'EURUSD', 'AUDUSD'); BE = 1 / 1.9
B = [r for r in csv.DictReader(open(ARG[0], encoding='utf-8-sig')) if r['layer'] == '1']
day = np.array([int(r['day_index']) for r in B]); st = np.array([float(r['stake_yen']) for r in B]); win = np.array([int(r['win']) for r in B]); pay = np.array([float(r['payout_minus_1']) for r in B]); nk = np.array([r['factor'] == '仲値' for r in B]); UNIT = float(np.median(st[nk])); wr = win.mean()
good = lambda d: 0 <= (d - A0).days < N and not any(a <= d <= b for a, b in HOLES)
ut = lambda d, z, h, m: int((dt.datetime(d.year, d.month, d.day, h, m, tzinfo=z) - E0).total_seconds()) // 60
xm = lambda t: (lambda j: (j.month, j.day) in ((12, 24), (12, 25), (12, 31), (1, 1)))((E0 + dt.timedelta(minutes=t)).astimezone(JST))
days = [d for k in range(-400, N) for d in (A0 + k * DAY,) if d.weekday() < 5 and d >= A0]
class Px:
    """1 分の値 = その分の足の始値(買値 + 売値の整数、1 pip = 20)、足が無ければ直前 10 分以内の最後の終値。wide = 値幅が、ふだんの 3 倍を超える分"""
    def __init__(s, f, p, med=None):
        Z = np.load(f); o, c, w, q = (Z[p + k] for k in ('_o', '_c', '_w', '_s')); has = o >= 0; i = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, i, -10**9)); prev = np.r_[-10**9, last[:-1]]; s.v = np.where(has, o, -1).astype(np.int64); m = ~has & (i - prev <= 10); s.v[m] = c[prev[m]]; s.wide = w > 3 * (med or float(np.median(w[(i % 60 == 0) & (q == 1)])))
def rounds1():
    o = []
    for r in csv.DictReader(open(ARG[1], encoding='utf-8')):
        d = D.fromisoformat(r['day'])
        if good(d): o.append(((d - A0).days, int(r['m1']) >= 2, .95 if r['pair'] == 'USDJPY' else .90))
    return o
def rounds2():
    """月末の戻り。前の日からの 250 回の大きさは、時刻の読み替え(16:00 / 16:02)ごとに、その時刻の毎日の回で作る"""
    C = {D.fromisoformat(r['ldn']): int(r['post']) for r in csv.DictReader(open(ARG[4], encoding='utf-8'))}; o, cut, bym = [], 0, {}
    for p in P7:
        X = Px(ARG[2], p); v = X.v
        for new in (False, True):
            H = []
            for d in days:
                f = ut(d, LDN, 16, 0); e = f + (2 if new else 0)
                if xm(e): continue
                a, b = v[f - 15], v[e]
                if a < 0 or b < 0: continue
                z = abs(float(np.log(b / a))); med = np.median(H[-250:]) if len(H) >= 100 else None; H.append(z); g = 1 if b - a >= 2 else -1 if b - a <= -2 else 0
                if d not in C or (d >= WMR) != new or not g or med is None or z < med or v[e + 5] < 0 or X.wide[e] or X.wide[e + 5] or not good(d): continue
                up, hold = -g, set()
                if p in ('USDJPY', 'EURJPY', 'GBPJPY'):                                          # 夜の円の脚を、買ってから判定までの間に持っているか
                    j = (E0 + dt.timedelta(minutes=e)).astimezone(JST); n = j.date() if j.hour < 12 else j.date() + DAY
                    if n.weekday() in (1, 2, 3, 4):
                        for h in (0, 2, 5):
                            q = ut(n, JST, h, 0)
                            if q < e + 5 and (v[q] < 0 or v[q - 240] < 0 or v[q] < v[q - 240]): hold.add(1)
                if C[d] and p in ('EURUSD', 'AUDUSD', 'USDJPY'): hold.add(1 if p == 'USDJPY' else -1)   # 月末の直後の脚
                if -up in hold: cut += 1; continue
                o.append(((d - A0).days, up * int(v[e + 5] - v[e]) >= 2, .90)); bym.setdefault(new, []).append(o[-1][1])
    return o, cut, bym
def rounds3():
    cad, eur = Px(ARG[3], 'USDCAD', 4.), Px(ARG[2], 'EURUSD', 2.); H, A, G = [], [], []; ok = lambda X, t, u: X.v[t] >= 0 and X.v[u] >= 0 and not X.wide[t] and not X.wide[u]
    for d in days:
        if not good(d): continue
        n = d + DAY
        while n.weekday() > 4: n += DAY
        t = ut(d, NY, 11, 55)
        if n.month == d.month and not xm(t) and ok(cad, t, t + 5): H.append(((d - A0).days, int(cad.v[t + 5] - cad.v[t]) <= -2, .90))
        t = ut(d, LDN, 12, 50)
        if d.weekday() == 4 and not xm(t) and ok(eur, t, t + 10): A.append(((d - A0).days, int(eur.v[t + 10] - eur.v[t]) <= -2, .90))
        t = ut(d, LDN, 12, 59)
        if d.weekday() < 4 and not xm(t) and ok(eur, t, t + 5) and any(eur.v[r] >= 0 and eur.v[t] - eur.v[r] <= -2 for r in (t - 4, t - 14)): G.append(((d - A0).days, int(eur.v[t + 5] - eur.v[t]) >= 2, .90))
    return H, A, G
arr = lambda o: (np.array([x[0] for x in o]), np.array([bool(x[1]) for x in o]), np.array([x[2] for x in o]))
R2, CUT, BYM = rounds2(); RH, RA, RG = rounds3(); L = {'1': arr(rounds1()), '2': arr(R2), 'H': arr(RH), 'A': arr(RA), 'G': arr(RG)}
NAME = {'1': '仲値の直後の下', '2': '月末のロンドンの戻り', 'H': 'ドルカナダの下', 'A': '金曜のユーロドルの下', 'G': 'ユーロドルの上'}; AMT = {'1': 1., '2': 1., 'H': .85, 'A': .85, 'G': .85}; COMBO = {'0 いまのまま': '', 'a 仲値の直後': '1', 'b 仲値の直後と月末': '12', 'c H・A・G': 'HAG', 'd 全部': '12HAG'}
WORLD = {'ア': '見込みどおり', 'イ': '3pt 低い', 'ウ': '3pt 低く、日でまとまる', 'エ': 'ア で H・A・G が分岐ちょうど', 'オ': 'イ で H・A・G が分岐ちょうど'}; HAG = {'ア': dict(H=.565, A=.58, G=.56), 'イ': dict(H=.535, A=.55, G=.53)}; HAG['ウ'] = HAG['イ']; HAG['エ'] = HAG['オ'] = dict(H=BE, A=BE, G=BE)
def rule(X, m):
    """X = 経路 × 日 の損益(満額)。前の日までの累計で決めた半分を掛けて払う。戻り値 = 1 年の合計・最大の落ち込み"""
    cum = np.zeros(X.shape[0]); pk = cum.copy(); half = np.zeros(X.shape[0], bool); c = cum.copy(); p2 = cum.copy(); dd = cum.copy(); H, R = H0 * m, R0 * m
    for t in range(X.shape[1]):
        x = X[:, t]; c += np.where(half, .5 * x, x); p2 = np.maximum(p2, c); dd = np.maximum(dd, p2 - c); cum += x; pk = np.maximum(pk, cum); g = pk - cum; half = np.where(g > H, True, np.where(g <= R, False, half))
    return c, dd
def daily(i, s, w, p): return np.bincount(i, weights=np.where(w, s * p, -s), minlength=N)
def sim(world):
    W = N // 7; G = 400; per = NP // G; out = {(b, c): ([], []) for b in (1., 1.664) for c in COMBO}; only = {l: [] for l in L}; r = np.random.default_rng(304); low = world in 'イウオ'; clu = world == 'ウ'; flip = low and not clu
    for g in range(G):
        s = r.integers(0, W - 13 + 1, size=(per, 4)); ix = (s[:, :, None] * 7 + np.arange(91)[None, None, :]).reshape(per, -1); hit = (r.random(N) < .03 / wr) if clu else np.zeros(N, bool); w = (win == 1) & ~(r.random(len(win)) < (.03 / wr if flip else 0)) & ~hit[day]; C = {}
        for l, (a, z, p) in L.items():
            if l == '1': z = z & ~(r.random(len(z)) < (.03 / z.mean() if flip else 0)) & ~hit[a]; keep = r.random(len(z)) >= .25
            elif l == '2': z = z & ~(r.random(len(z)) < 1 - (.57 if flip else .60) / z.mean()) & ~hit[a]; keep = r.random(len(z)) >= .25
            else: z = r.random(len(z)) < HAG[world][l]; keep = np.ones(len(z), bool)
            C[l] = daily(a[keep], np.full(keep.sum(), UNIT * AMT[l]), z[keep], p[keep]); only[l].append(C[l][ix].sum(1))
        e0, e1 = daily(day[~nk], st[~nk], w[~nk], pay[~nk]), daily(day[nk], st[nk], w[nk], pay[nk])
        for (b, c), o in out.items(): x, y = rule((e0 * b + e1 + sum((C[l] for l in COMBO[c]), np.zeros(N)))[ix], b); o[0].append(x); o[1].append(y)
    return {k: tuple(np.concatenate(v) / 1e4 for v in o) for k, o in out.items()}, {l: np.concatenate(v) / UNIT for l, v in only.items()}
if __name__ == '__main__':
    print('土台: %d 本(年 %.0f)、勝率 %.1f%%' % (len(B), len(B) / YR, 100 * wr))
    for l, (a, z, p) in L.items(): print('足す脚 %s %s: %d 本(年 %.0f)・%d 日(年 %.0f)、過去の勝率 %.1f%%' % (l, NAME[l], len(a), len(a) / YR, len(set(a.tolist())), len(set(a.tolist())) / YR, 100 * z.mean()))
    print('月末の戻り: 反対向きで外した回 %d、16:00 の読み替え %d 本 %.1f%%・16:02 から %d 本 %.1f%%' % (CUT, len(BYM[False]), 100 * np.mean(BYM[False]), len(BYM[True]), 100 * np.mean(BYM[True])))
    if '--count' in sys.argv: sys.exit()
    with ProcessPoolExecutor(3) as ex:
        for world, (o, only) in zip(WORLD, ex.map(sim, WORLD)):
            print('\n== %s %s、1 年の経路 %d 本(かっこは、いまのままとの比)' % (world, WORLD[world], NP))
            for (b, c), (x, y) in o.items():
                m, m0, q, q0 = np.median(x), np.median(o[(b, '0 いまのまま')][0]), np.percentile(y, 95), np.percentile(o[(b, '0 いまのまま')][1], 95); print('大きさ %.3f %-12s: 利益の真ん中 %.1f(%.3f)、10%% 点 %.1f、負ける年 %.2f%% | 落ち込み 真ん中 %.1f・95%% 点 %.1f(%.3f) | 同じ落ち込みでの利益の比 %.3f' % (b, c, m, m / m0, np.percentile(x, 10), 100 * (x < 0).mean(), np.median(y), q, q / q0, m / m0 * q0 / q))
            for l, v in only.items(): print('  足す脚だけ %s %s(決まりなし、何本ぶんか): 10%% %+.1f・真ん中 %+.1f・90%% %+.1f、負ける年 %.1f%%' % (l, NAME[l], *np.percentile(v, (10, 50, 90)), 100 * (v < 0).mean()))
