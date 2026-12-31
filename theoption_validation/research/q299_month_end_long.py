#!/usr/bin/env python3
"""Q299・Q300: 月末のロンドンの値決めのまわりの 2 つの形を、本番で使っている 15 分・1 時間の商品の「遅い買い」で数える。登録文面(ideas.csv の Q299・Q300)どおり、計算は 1 回。
Q299 = 16:02 に、15:45 → 16:02 の動きの逆(大きい半分。Q265 と同じ形)を 15 分の商品で買い、16:10 に判定(16:05・16:15 は並べるだけ)。Q300 = 15:57 に、15:42 → 15:57 と同じ向きを 1 時間の商品で買い、16:00 に判定。
使い方: python3 -I -B q299_month_end_long.py <7 通貨の npz> <18 通貨の npz,…> <data/q224_london60_days.csv> --count | --null <回数> | --go
--count = 日数と本数だけ(勝ち負けは出さない)。--null = 日ごとに向きをくじで決めて(同じ日の通貨は一緒に裏返す)線を通る割合を見る。--go = 本番の 1 回"""
import sys, csv, collections, datetime as dt
from zoneinfo import ZoneInfo
sys.dont_write_bytecode = True
import numpy as np
D = dt.date; U = dt.timezone.utc; DAY = dt.timedelta(days=1); E0 = dt.datetime(2012, 1, 1, tzinfo=U); A0, A1 = D(2012, 1, 2), D(2026, 12, 21); B0, M1, CUT, W36 = D(2015, 2, 16), D(2026, 11, 30), D(2021, 1, 1), D(2023, 12, 22); JST, LDN = ZoneInfo('Asia/Tokyo'), ZoneInfo('Europe/London')
NIGHT = ('AUDJPY', 'AUDUSD', 'EURJPY', 'EURUSD', 'GBPJPY', 'USDJPY'); NOSHORT = ('CADJPY', 'CHFJPY', 'EURAUD', 'EURGBP', 'GBPAUD', 'GBPUSD', 'NZDUSD', 'USDCAD', 'USDCHF'); SHORT = NIGHT + ('NZDJPY',); ALL = SHORT + NOSHORT; X = {}
def load(f):
    Z = np.load(f)
    for p in sorted({k[:6] for k in Z.files if k.endswith('_o')}):
        if p not in ALL: continue
        o, c, w, s = Z[p + '_o'], Z[p + '_c'], Z[p + '_w'], Z[p + '_s']; has = o >= 0; idx = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, idx, -10**9)); prev = np.r_[-10**9, last[:-1]]; v = np.where(has, o, -1).astype(np.int64); m = ~has & (idx - prev <= 10); v[m] = c[prev[m]]; X[p] = (v, w > 3 * float(np.median(w[(idx % 60 == 0) & (s == 1)])))
load(sys.argv[1]); [load(f) for f in sys.argv[2].split(',')]
def ratio(a, b):
    """2 つの真ん中の値の割り算(1 pip = 20 の整数)。どちらかが無ければ無し、どちらかの値幅が広ければ広い"""
    (u, x), (v, y) = X[a], X[b]; ok = (u > 0) & (v > 0); return np.where(ok, np.rint(u / np.where(ok, v, 1) * 200000), -1).astype(np.int64), x | y
X['CHFJPY'] = ratio('USDJPY', 'USDCHF'); X['GBPAUD'] = ratio('GBPUSD', 'AUDUSD'); assert set(ALL) <= set(X), sorted(set(ALL) - set(X))
ut = lambda y: int((y - E0).total_seconds()) // 60; DS, d = [], A0 - DAY
while d <= A1 + DAY:
    if d.weekday() < 5:
        u = dt.datetime(d.year, d.month, d.day, 16, 0, tzinfo=LDN).astimezone(U); q = (u + dt.timedelta(minutes=2)).astimezone(JST).date()
        if A0 <= u.date() <= A1 and (q.month, q.day) not in ((12, 24), (12, 25), (12, 31), (1, 1)): DS.append((d, ut(u)))
    d += DAY
CSV = {D.fromisoformat(r['ldn']): (int(r['up']), int(r['post'])) for r in csv.DictReader(open(sys.argv[3], encoding='utf-8'))}; ME = {d for d in CSV if B0 <= d <= M1}
be15, be60 = (lambda p: 1 / 1.80 if p == 'GBPAUD' else 1 / 1.85), (lambda p: 1 / 1.90)
def held(p, d, t0, t1):
    """本番の脚が、買ってから判定までの間(t0〜t1、分)に持っている向きの集まり。値が無くて決められない時は、持っているとみなす"""
    r = set(); v = X[p][0]
    if p in ('USDJPY', 'EURJPY', 'GBPJPY'):                                                       # 夜の円(火〜金の日本時間 0・2・5 時、直前 4 時間に下げた時だけ上。6:00 に判定)
        j = (E0 + dt.timedelta(minutes=t0)).astimezone(JST); n = j.date() if j.hour < 12 else j.date() + DAY
        if n.weekday() in (1, 2, 3, 4):
            for h in (0, 2, 5):
                e, x = (ut(dt.datetime(n.year, n.month, n.day, k, tzinfo=JST)) for k in (h, 6))
                if e < t1 and x > t0 and (v[e] < 0 or v[e - 240] < 0 or v[e] < v[e - 240]): r.add(1)
    if p == 'EURAUD':                                                                             # 8:00 JST に買い翌 6:00 まで持つ下(火〜木。4 時間に EURAUD が上げ、AUDUSD が下げた時だけ)
        g = (E0 + dt.timedelta(minutes=t0)).date(); e = ut(dt.datetime(g.year, g.month, g.day, 8, tzinfo=JST)); a = X['AUDUSD'][0]
        if g.weekday() in (1, 2, 3) and (min(v[e], v[e - 240], a[e], a[e - 240]) < 0 or (v[e] > v[e - 240] and a[e] < a[e - 240])): r.add(-1)
    f = ut(dt.datetime(d.year, d.month, d.day, 16, 0, tzinfo=LDN).astimezone(U))
    if d in CSV:
        up, post = CSV[d]; usd = {'EURUSD': 1, 'GBPUSD': 1, 'AUDUSD': 1, 'USDCHF': -1}
        if t0 < f and p in usd and (up or p == 'USDCHF'): r.add(usd[p] if up else -usd[p])          # 月末の直前(15:00 → 16:00)
        if t1 > f and post and p in ('EURUSD', 'GBPUSD', 'AUDUSD', 'USDCHF', 'USDJPY'): r.add(-1 if p in ('EURUSD', 'GBPUSD', 'AUDUSD') else 1)   # 月末の直後(16:02 半ごろ → 17:00)
    return r
def fade(p, end=10, late=0, half=True):
    """Q299。[(日, 勝ち, 分岐, 向き, 本番の脚と反対向きか)]"""
    v, wide = X[p]; H, r = [], []
    for d, f in DS:
        a, b = v[f - 15], v[f + 2]
        if a < 0 or b < 0: continue
        mv = abs(float(np.log(b / a))); med = None if len(H) < 100 else np.percentile(H[-250:], 50); H.append(mv); g = 1 if b - a >= 2 else -1 if b - a <= -2 else 0; i, j = f + 2 + late, f + end
        if d >= B0 and g and med is not None and (mv >= med) == half and v[i] >= 0 and v[j] >= 0 and not wide[i] and not wide[j]: r.append((d, int(-g * int(v[j] - v[i]) >= 2), be15(p), -g, g in held(p, d, i, j)))
    return r
def push(p, late=0):
    """Q300。大きさの線は無し"""
    v, wide = X[p]; r = []
    for d, f in DS:
        a, b, i, j = v[f - 18], v[f - 3], f - 3 + late, f
        if d < B0 or a < 0 or b < 0: continue
        g = 1 if b - a >= 2 else -1 if b - a <= -2 else 0
        if g and v[i] >= 0 and v[j] >= 0 and not wide[i] and not wide[j]: r.append((d, int(g * int(v[j] - v[i]) >= 2), be60(p), g, -g in held(p, d, i, j)))
    return r
def st(S):
    """本数、勝ち、勝率、余りの平均(pt)、日ごとの z、日数"""
    if not S: return 0, 0, float('nan'), float('nan'), float('nan'), 0
    by = collections.defaultdict(float)
    for x in S: by[x[0]] += x[1] - x[2]
    q = sum(v * v for v in by.values()) ** .5; n = len(S); return n, sum(x[1] for x in S), 100 * sum(x[1] for x in S) / n, 100 * sum(by.values()) / n, sum(by.values()) / q if q else float('nan'), len(by)
C = {}
def T(k, p, **o):
    q = (k, p, tuple(sorted(o.items())))
    if q not in C: C[q] = (fade if k == 'A' else push)(p, **o)
    return C[q]
me, no, free = (lambda x: x[0] in ME), (lambda x: x[0] not in ME), (lambda x: x[0] in ME and not x[4])
al = lambda k, ps, f, **o: [x for p in ps for x in T(k, p, **o) if f(x)]
PER = (('全', lambda d: True), ('〜2020', lambda d: d < CUT), ('2021〜', lambda d: d >= CUT), ('3 年', lambda d: d >= W36))
def line(nm, S):
    r = {k: st([x for x in S if f(x[0])]) for k, f in PER}; print('  %-34s ' % nm + ' | '.join('%s %.1f%%(%d/%d、%+.1f)' % (k, v[2], v[1], v[0], v[3]) for k, v in r.items()) + ' | z %.2f・%d 日' % (r['全'][4], r['全'][5])); return r
def judgeA(S, L, F):
    """S = 主、L = 1 分遅い、F = 本番と反対の回を外した。5 つの条件"""
    g = {k: st([x for x in S if f(x[0])]) for k, f in PER}; return (g['全'][3] >= 3 and g['全'][4] >= 2.5, g['〜2020'][3] >= 3 and g['2021〜'][3] >= 3, g['3 年'][3] >= 3, st(L)[3] >= 0, st(F)[3] >= 3)
def judgeB(S, Y, N, L, F):
    """S = 16 通貨、Y = 9 通貨、N = 月末でない日、L = 1 分遅い、F = 反対の回を外した。7 つの条件"""
    g = {k: st([x for x in S if f(x[0])]) for k, f in PER}; y = st(Y); return (g['全'][3] >= 3 and g['全'][4] >= 2.5, g['〜2020'][3] >= 1.5 and g['2021〜'][3] >= 1.5, g['3 年'][3] >= 1.5, y[3] >= 3 and y[4] >= 2, g['全'][3] - st(N)[3] >= 3, st(L)[3] >= 0, st(F)[3] >= 3)
def word(q, miss=1): return '合格(仮)' if all(q) else '惜しい' if q[0] and sum(not a for a in q) <= miss else '不合格'
if '--count' in sys.argv:
    print('月末の日 %d、うち数えられる日 %d' % (len(ME), len(ME & {d for d, _ in DS})))
    for nm, k, ps in (('Q299 甲(6 通貨)', 'A', NIGHT), ('Q299 乙(9 通貨)', 'A', NOSHORT), ('Q300 16 通貨', 'B', ALL), ('Q300 乙(9 通貨)', 'B', NOSHORT)):
        S = al(k, ps, me); print('  %s: %s 本、%d 日、本番と反対向き %d、1 年 %.0f 本' % (nm, ' / '.join('%s %d' % (a, sum(f(x[0]) for x in S)) for a, f in PER), len({x[0] for x in S}), sum(x[4] for x in S), len(S) / ((M1 - B0).days / 365.25)))
    print('  通貨ごと Q299: ' + ' '.join('%s %d' % (p, len(al('A', (p,), me))) for p in ALL)); print('  通貨ごと Q300: ' + ' '.join('%s %d' % (p, len(al('B', (p,), me))) for p in ALL)); sys.exit()
if '--null' in sys.argv:
    R = np.random.default_rng(299); n = int(sys.argv[sys.argv.index('--null') + 1]); hit = collections.Counter(); M = collections.defaultdict(list)
    def both(k, p, **o):
        """T の 1 本ずつに、逆の向きを買っていた時の勝ちを足す"""
        v, _ = X[p]; r = []; F = dict(DS)
        for x in T(k, p, **o):
            f = F[x[0]]; i, j = (f + 2 + o.get('late', 0), f + o.get('end', 10)) if k == 'A' else (f - 3 + o.get('late', 0), f); m = x[3] * int(v[j] - v[i]); r.append((x[0], x[1], x[2], x[3], x[4], int(-m >= 2)))
        return r
    G = {q: [x for p in ps for x in both(k, p, **o) if f(x)] for q, k, ps, f, o in (('a', 'A', NIGHT, me, {}), ('al', 'A', NIGHT, me, dict(late=1)), ('b', 'A', NOSHORT, me, {}), ('bl', 'A', NOSHORT, me, dict(late=1)), ('c', 'B', ALL, me, {}), ('y', 'B', NOSHORT, me, {}), ('cl', 'B', ALL, me, dict(late=1)), ('n', 'B', ALL, no, {}))}
    for _ in range(n):
        s = {d: bool(R.integers(2)) for d, _ in DS}; Q = {k: [(x[0], x[5] if s[x[0]] else x[1], x[2], x[3], x[4]) for x in S] for k, S in G.items()}; fr = lambda S: [x for x in S if not x[4]]
        for nm, q in (('Q299 甲', judgeA(Q['a'], Q['al'], fr(Q['a']))), ('Q299 乙', judgeA(Q['b'], Q['bl'], fr(Q['b']))), ('Q300', judgeB(Q['c'], Q['y'], Q['n'], Q['cl'], fr(Q['c'])))): hit[nm, word(q)] += 1
        for k in 'abc': M[k].append(st(Q[k])[2:5])
    print('向きをくじで決めた %d 回: %s' % (n, dict(sorted(hit.items())))); [print('  %s 勝率の平均 %.1f%%(ぶれ %.1f)・余り %+.1fpt・z のぶれ %.2f' % (k, *(lambda a: (a[:, 0].mean(), a[:, 0].std(), a[:, 1].mean(), a[:, 2].std()))(np.array(M[k])))) for k in 'abc']; sys.exit()
assert '--go' in sys.argv, __doc__
print('== Q299 16:02 に直前の動きの逆(大きい半分)、15 分の商品、判定 16:10(分岐 54.05%、GBPAUD 55.56%)')
for nm, ps in (('甲 夜に買える 6 通貨', NIGHT), ('乙 短期の商品が無い 9 通貨', NOSHORT)):
    S = al('A', ps, me); line(nm, S); L = al('A', ps, me, late=1); line('  1 分遅く買う', L); F = al('A', ps, free); line('  本番と反対の回を外す', F); q = judgeA(S, L, F); print('    (a) %s (b) %s (c) %s (d) %s (e) %s → %s' % (*q, word(q)))
print('  -- 並べるだけ')
for nm, ps in (('甲', NIGHT), ('乙', NOSHORT), ('NZDJPY', ('NZDJPY',)), ('16 通貨', ALL)):
    for e in (5, 10, 15): line('%s 判定 16:%02d' % (nm, e), al('A', ps, me, end=e))
    line('%s 月末でない日 16:10' % nm, al('A', ps, no)); line('%s 小さい半分 16:10' % nm, al('A', ps, me, half=False))
[line('  ' + p, al('A', (p,), me)) for p in ALL]
print('== Q300 15:57 に直前 15 分と同じ向き、1 時間の商品、判定 16:00(分岐 52.63%)')
S, Y, N, L, F = al('B', ALL, me), al('B', NOSHORT, me), al('B', ALL, no), al('B', ALL, me, late=1), al('B', ALL, free); line('16 通貨', S); line('乙 9 通貨', Y); line('16 通貨、月末でない日', N); line('  1 分遅く買う', L); line('  本番と反対の回を外す', F); q = judgeB(S, Y, N, L, F); print('    (a) %s (b) %s (c) %s (d) %s (e) %s (f) %s (g) %s → %s' % (*q, word(q)))
print('  -- 並べるだけ'); line('甲 短期の商品がある 7 通貨', al('B', SHORT, me)); [line('  ' + p, al('B', (p,), me)) for p in ALL]
for nm, k in (('Q299 16 通貨', 'A'), ('Q300 16 通貨', 'B')):
    S = al(k, ALL, me); print('  年ごと %s: ' % nm + ' '.join('%d %.0f%%(%d)' % (y, st(Z)[2], len(Z)) for y in range(2015, 2027) for Z in [[x for x in S if x[0].year == y]] if Z)); R = al(k, ALL, free); print('    両建てを外した後 1 年 %.0f 本・%.1f 日' % (len(R) / ((M1 - B0).days / 365.25), len({x[0] for x in R}) / ((M1 - B0).days / 365.25)))
