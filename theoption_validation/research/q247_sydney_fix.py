#!/usr/bin/env python3
"""Q247: 豪ドルは、シドニー 10:00 の値決め(2008-06-30 までは 9:45)の直前に下がるか。登録文面(ideas.csv の Q247)どおり、計算は 1 回。ティックの確かめ(A4)は q247_ticks.py。
使い方: python3 -I -B q247_sydney_fix.py <7 通貨の npz> <18 通貨の npz,…> <2003〜2011 年の npz(q247_hist_table.py)>"""
import sys, collections, datetime as dt
from zoneinfo import ZoneInfo
sys.dont_write_bytecode = True
import numpy as np
D = dt.date; U = dt.timezone.utc; DAY = dt.timedelta(days=1); SY, JST, NY = ZoneInfo('Australia/Sydney'), ZoneInfo('Asia/Tokyo'), ZoneInfo('America/New_York')
E12 = dt.datetime(2012, 1, 1, tzinfo=U); E03 = dt.datetime(2003, 1, 1, tzinfo=U); A0, A1, CUT = D(2012, 1, 2), D(2026, 12, 21), D(2020, 1, 1); W36, W24, W12 = D(2023, 12, 22), D(2024, 12, 22), D(2025, 12, 22); FIX = D(2008, 7, 1); FD, M15, DV = 1 / 1.9, 1 / 1.85, .56
X = {}; H = {}
def fill(o, c): has = o >= 0; i = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, i, -10**9)); prev = np.r_[-10**9, last[:-1]]; v = np.where(has, o, -1).astype(np.int64); m = ~has & (i - prev <= 10); v[m] = c[prev[m]]; return v, i
def load(f):
    Z = np.load(f)
    for p in sorted({k[:6] for k in Z.files if k.endswith('_o')}): v, i = fill(Z[p + '_o'], Z[p + '_c']); w = Z[p + '_w']; X[p] = (v, w > 3 * float(np.median(w[(i % 60 == 0) & (Z[p + '_s'] == 1)])))
load(sys.argv[1]); [load(f) for f in sys.argv[2].split(',')]; Z = np.load(sys.argv[3])
for p in sorted({k[:6] for k in Z.files if k.endswith('_o')}): H[p] = fill(Z[p + '_o'], Z[p + '_c'])[0]
bad = lambda q: (q.month, q.day) in ((12, 24), (12, 25), (12, 31), (1, 1))
def days(h, m, a, b, e, tz=SY):
    """シドニーの平日ごとの、その時計の h:m の分番号(e から)と、標準時(UTC+10)の季節か"""
    r = []; d = a
    while d <= b:
        if d.weekday() < 5:
            l = dt.datetime(d.year, d.month, d.day, h, m, tzinfo=tz); u = l.astimezone(U)
            if not bad(u.astimezone(JST).date()): r.append((d, int((u - e).total_seconds()) // 60, l.utcoffset() == dt.timedelta(hours=10)))
        d += DAY
    return r
def low(p, DS, hold, sg=-1):
    """FXCM: DS の時刻に sg の向きへ買い、hold 分後に判定 → (日, 勝ち, 季節)"""
    v, wide = X[p]; return [(d, int(sg * (v[t + hold] - v[t]) >= 2), s) for d, t, s in DS if t >= 0 and v[t] >= 0 and v[t + hold] >= 0 and not wide[t] and not wide[t + hold]]
def sh(v, DS, hold, unit=1, wide=None):
    """下げの割合用: (日, 1=下げ・0=上げ)。同値は除く"""
    return [(d, int(v[t + hold] - v[t] <= -unit), s) for d, t, s in DS if 0 <= t and t + hold < len(v) and v[t] >= 0 and v[t + hold] >= 0 and abs(v[t + hold] - v[t]) >= unit and (wide is None or not (wide[t] or wide[t + hold]))]
def st(S, be):
    if not S: return dict(n=0, w=0, p=float('nan'), z=float('nan'), se=float('nan'))
    n = len(S); w = sum(x[1] for x in S); by = collections.defaultdict(float); q = w / n; c = collections.defaultdict(float)
    for x in S: by[x[0]] += x[1] - be; c[x[0]] += x[1] - q
    return dict(n=n, w=w, p=100 * q, z=sum(by.values()) / (sum(v * v for v in by.values()) ** .5 or float('nan')), se=100 * sum(v * v for v in c.values()) ** .5 / n)
SEG = (('全', lambda d: True), ('〜2019', lambda d: d < CUT), ('2020〜', lambda d: d >= CUT), ('3 年', lambda d: d >= W36), ('24 か月', lambda d: d >= W24), ('12 か月', lambda d: d >= W12))
def show(nm, S, be=FD, yr=False):
    r = {k: st([x for x in S if f(x[0])], be) for k, f in SEG}; y = collections.defaultdict(lambda: [0, 0])
    for x in S: y[x[0].year][0] += x[1]; y[x[0].year][1] += 1
    ok = sum(a / b >= be for a, b in y.values()); print('  %-30s ' % nm + ' | '.join('%s %.1f%%(%d/%d)' % (k, r[k]['p'], r[k]['w'], r[k]['n']) for k in r) + ' | z %.2f(〜2019 %.2f・2020〜 %.2f) 年 %d/%d' % (r['全']['z'], r['〜2019']['z'], r['2020〜']['z'], ok, len(y)))
    if yr: print('      年ごと ' + ' '.join('%d:%.0f(%d)' % (k, 100 * v[0] / v[1], v[1]) for k, v in sorted(y.items())))
    return r, ok, len(y)
def judge(nm, R, be, l3, zz=3.0):
    r, ok, ny = R; c = [('全・〜2019・2020〜 が分岐 + 3pt 以上', min(r[k]['p'] for k in ('全', '〜2019', '2020〜')) >= 100 * be + 3 - 1e-9), ('z %.1f 以上' % zz, r['全']['z'] >= zz), ('年 11/15 以上', ok >= 11), ('直近 3 年', r['3 年']['p'] >= l3), ('直近 24・12 か月が分岐以上', min(r['24 か月']['p'], r['12 か月']['p']) >= 100 * be - 1e-9)]
    print('  → %s: %s' % (nm, 'すべて満たす' if all(x for _, x in c) else '落ちた条件: ' + '、'.join(k for k, x in c if not x))); return all(x for _, x in c)
def hol(d):
    y = d.year; a, b, c = y % 19, y // 100, y % 100; h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30; l = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7; m = (a + 11 * h + 22 * l) // 451; q = h + l - 7 * m + 114; ea = D(y, q // 31, q % 31 + 1); au = D(y, 1, 26)
    while au.weekday() > 4: au += DAY
    return d in (au, ea + DAY) or (d.month, d.day) == (4, 25) or (d.month == 6 and d.weekday() == 0 and 8 <= d.day <= 14) or (d.month == 10 and d.weekday() == 0 and d.day <= 7)
S955 = days(9, 55, D(2012, 1, 1), A1, E12); S940, S945 = days(9, 40, D(2012, 1, 1), A1, E12), days(9, 45, D(2012, 1, 1), A1, E12); S1002 = days(10, 2, D(2012, 1, 1), A1, E12); OLD = {k: days(*k, D(2003, 1, 2), D(2011, 12, 30), E03) for k in ((9, 40), (9, 45), (9, 55), (10, 2))}
A3 = ('AUDJPY', 'AUDUSD', 'NZDJPY'); pool = lambda P, f: sorted(x for p in P for x in f(p))
print('== 形 A: シドニー 9:55 → 10:00 の下')
print(' (A1) 見ていない古い期間(同値を除く下げの割合)'); a1 = {}
for nm, a, b in (('2003-01〜2008-06', D(2003, 1, 2), D(2008, 6, 30)), ('2008-07〜2011-12', FIX, D(2011, 12, 30))):
    for q in (('AUDUSD', 'AUDJPY'), ('AUDUSD',), ('AUDJPY',), ('NZDUSD',), ('EURUSD',), ('USDJPY',)):
        for w, k in (('9:40→9:45', (9, 40)), ('9:55→10:00', (9, 55))): a1[nm, q, w] = st([x for p in q for x in sh(H[p], OLD[k], 5) if a <= x[0] <= b], .5)
        print('  %-18s %-14s ' % (nm, '+'.join(q)) + ' | '.join('%s %.1f%%(%d/%d)z %.2f' % (w, r['p'], r['w'], r['n'], r['z']) for w in ('9:40→9:45', '9:55→10:00') for r in [a1[nm, q, w]]))
    r = {w: st([(d, 1 - x, s) for d, x, s in sh(H['EURAUD'], OLD[k], 5) if a <= d <= b], .5) for w, k in (('9:40→9:45', (9, 40)), ('9:55→10:00', (9, 55)))}; print('  %-18s %-14s ' % (nm, 'EURAUD(上)') + ' | '.join('%s %.1f%%(%d/%d)z %.2f' % (w, q['p'], q['w'], q['n'], q['z']) for w, q in r.items()))
g = a1['2008-07〜2011-12', ('AUDUSD', 'AUDJPY'), '9:55→10:00']; ok1 = g['p'] >= 55 and g['z'] >= 2.5; print('  → A1:', '満たす' if ok1 else '落ちた')
def diff(a, b, sg):
    by = collections.defaultdict(float)
    for p in ('AUDUSD', 'AUDJPY'):
        for k, c in (((9, 40), 1), ((9, 55), -1)):
            for d, x, _ in sh(H[p], OLD[k], 5):
                if a <= d <= b: by[d] += sg * c * (x - .5)
    v = np.array(list(by.values())); return v.sum() / (v * v).sum() ** .5
z1, z2 = diff(D(2003, 1, 2), D(2008, 6, 30), 1), diff(FIX, D(2011, 12, 30), -1); g = a1['2003-01〜2008-06', ('AUDUSD', 'AUDJPY'), '9:40→9:45']
print(' 理由 M1(9:45 の時代は 9:40→9:45 のほうが下がる): 差の z %.2f → %s' % (z1, '支持' if z1 >= 2 and g['p'] >= 53 else '支持されない')); print(' 理由 M2(10:00 の時代は 9:55→10:00 のほうが下がる): 差の z %.2f → %s' % (z2, '支持' if z2 >= 2 else '支持されない'))
new = [x for p in ('AUDUSD', 'AUDJPY') for x in sh(H[p], OLD[9, 55], 5) if x[0] >= FIX] + [x for p in ('AUDUSD', 'AUDJPY') for x in sh(X[p][0], S955, 5, 2, X[p][1])]; a, b = st([x for x in new if hol(x[0])], .5), st([x for x in new if not hol(x[0])], .5); z = (a['p'] - b['p']) / (a['se'] ** 2 + b['se'] ** 2) ** .5
print(' 理由 M3(豪州の祝日): 祝日 %.1f%%(%d/%d、%d 日)/ ふつうの日 %.1f%%(%d/%d) 差の z %.2f → %s' % (a['p'], a['w'], a['n'], len({x[0] for x in new if hol(x[0])}), b['p'], b['w'], b['n'], z, '支持' if z <= -2 else '支持されない'))
print(' (A2) 見ていない通貨'); O = (('EURAUD', 1), ('AUDCAD', -1), ('AUDCHF', -1)); r, ok, ny = show('EURAUD 上・AUDCAD/AUDCHF 下', sorted(x for p, s in O for x in low(p, S955, 5, s)), .5, True); ok2 = min(r['〜2019']['p'], r['2020〜']['p']) >= 55 and min(r['〜2019']['z'], r['2020〜']['z']) >= 2.5; print('  → A2:', '満たす' if ok2 else '落ちた'); [show('  ' + p, low(p, S955, 5, s), .5) for p, s in O]
print(' (A3) 業者で買える季節だけ(シドニー 9:55 = 8:55 JST)'); W = [x for x in S955 if x[2]]; r3 = show('3 通貨・5 分(1.90)', pool(A3, lambda p: low(p, W, 5)), FD, True); ok3 = judge('A3 短期 5 分', r3, FD, 53.63); r4 = show('AUDJPY+AUDUSD・15 分の商品(1.85)', pool(A3[:2], lambda p: low(p, W, 5)), M15); ok4 = judge('A3 15 分の商品', r4, M15, 55.05); [show('  ' + p, low(p, W, 5)) for p in A3]
print('  --- 並べる: 両方の季節・買えない季節'); show('3 通貨・両方の季節', pool(A3, lambda p: low(p, S955, 5)), FD, True); show('3 通貨・夏時間の季節(7:55 JST)', pool(A3, lambda p: low(p, [x for x in S955 if not x[2]], 5)))
print('  --- 並べる: 判定 10:00 のまま、買う時刻を替える(買える季節)')
for m in (45, 50, 52, 57, 58, 59): show('9:%d → 10:00(AUDJPY+AUDUSD)' % m, pool(A3[:2], lambda p: low(p, [x for x in days(9, m, D(2012, 1, 1), A1, E12) if x[2]], 60 - m)), M15)
print('  --- 並べる: 9:55 から 1・3 分、戻り(10:00・10:02 に上を買い 5・15・30 分後)、買える季節')
for l in (1, 3): show('9:55 から %d 分の下(3 通貨)' % l, pool(A3, lambda p: low(p, W, l)))
for m in (0, 2, 3):
    for l in (5, 15, 30): show('10:%02d から %d 分の上(3 通貨)' % (m, l), pool(A3, lambda p: low(p, [x for x in days(10, m, D(2012, 1, 1), A1, E12) if x[2]], l, 1)))
print('  --- 並べる: 曜日・月末・前の NY 17:00 からの向き・豪ドルの無い通貨(買える季節)'); base = pool(A3, lambda p: low(p, W, 5)); [show('曜日 ' + '月火水木金'[k], [x for x in base if x[0].weekday() == k]) for k in range(5)]
def last2(d):
    n = 0; q = d + DAY
    while q.month == d.month: n += q.weekday() < 5; q += DAY
    return n < 2
show('月末の 2 営業日', [x for x in base if last2(x[0])]); show('ほかの日', [x for x in base if not last2(x[0])]); up, dn = [], []
for p in A3:
    v = X[p][0]; g = {d: x for d, x, _ in low(p, W, 5)}
    for d, t, s in W:
        u = E12 + dt.timedelta(minutes=t); n = u.astimezone(NY); c = dt.datetime(n.year, n.month, n.day, 17, tzinfo=NY); c = c if c <= u else c - DAY
        while c.astimezone(NY).weekday() > 4: c -= DAY
        c = dt.datetime(c.year, c.month, c.day, 17, tzinfo=NY); k = int((c.astimezone(U) - E12).total_seconds()) // 60
        if d in g and k >= 0 and v[k] >= 0 and abs(v[t] - v[k]) >= 2: (up if v[t] > v[k] else dn).append((d, g[d], s))
show('NY 17:00 から上げていた', sorted(up)); show('NY 17:00 から下げていた', sorted(dn)); [show(p, low(p, W, 5), .5) for p in ('EURUSD', 'USDJPY', 'NZDUSD', 'AUDNZD', 'EURNZD')]
print('  --- 9:30 からの平均の動き(pip、負 = 豪ドル安)')
K = [0, 5, 10, 12, 13, 14, 15, 16, 18, 20, 23, 25, 26, 27, 28, 29, 30, 31, 32, 33, 35, 40, 45, 60]; print('    時刻           ' + ' '.join('%5s' % ('%d:%02d' % divmod(570 + k, 60)) for k in K))
for p in ('AUDUSD', 'AUDJPY'):
    for nm, v, DS, un, a, b in (('2003〜2008-06', H[p], days(9, 30, D(2003, 1, 2), D(2011, 12, 30), E03), 10, D(2003, 1, 1), D(2008, 6, 30)), ('2008-07〜2011', H[p], days(9, 30, D(2003, 1, 2), D(2011, 12, 30), E03), 10, FIX, D(2011, 12, 30)), ('2012〜2019', X[p][0], days(9, 30, D(2012, 1, 2), A1, E12), 20, A0, D(2019, 12, 31)), ('2020〜', X[p][0], days(9, 30, D(2012, 1, 2), A1, E12), 20, CUT, A1)):
        M = np.array([[v[t + k] - v[t] for k in K] for d, t, _ in DS if a <= d <= b and all(v[t + k] >= 0 for k in K)]) / un; print('    %s %-13s ' % (p, nm) + ' '.join('%+5.2f' % x for x in M.mean(0)) + ' (%d 日)' % len(M))
print('\n== 形 B: 9:45 → 10:02 の大きい動きの逆、10:02 から 5 分')
def rev(p, DS, back, hold):
    v, wide = X[p]; Q = []; r = []
    for d, t, s in DS:
        if t - back < 0 or v[t - back] < 0 or v[t] < 0: continue
        df = v[t] - v[t - back]; mv = abs(float(np.log(v[t] / v[t - back]))); md = None if len(Q) < 100 else np.median(Q[-250:]); Q.append(mv); x = v[t + hold]
        if abs(df) >= 2 and md is not None and mv >= md and x >= 0 and not wide[t] and not wide[t + hold]: r.append((d, int(-np.sign(df) * (x - v[t]) >= 2), s, df > 0))
    return r
r = show('3 通貨(1.90)', pool(A3, lambda p: rev(p, S1002, 17, 5)), FD, True); okb = judge('B (a)〜(d)', r, FD, 53.63); O9 = ('EURAUD', 'AUDCAD', 'AUDCHF', 'AUDNZD', 'NZDUSD', 'EURNZD', 'GBPNZD', 'NZDCAD', 'NZDCHF'); r, _, _ = show('ほかの 9 通貨', pool(O9, lambda p: rev(p, S1002, 17, 5)), .5); okb2 = min(r['全']['p'], r['2020〜']['p']) >= 53 and r['全']['z'] >= 4 and r['2020〜']['z'] >= 2.5; print('  → B (e):', '満たす' if okb2 else '落ちた')
for nm, f in (('上げの後の下', lambda x: x[3]), ('下げの後の上', lambda x: not x[3]), ('買える季節(9:02 JST)', lambda x: x[2]), ('夏時間の季節(8:02 JST)', lambda x: not x[2])): show('  ' + nm, [x for x in pool(A3, lambda p: rev(p, S1002, 17, 5)) if f(x)])
print('\n== 形 C: シドニー 9:45 → 10:00 の下(15 分)'); C = lambda p, f: low(p, [x for x in S945 if f(x)], 15)
r = show('Deriv(火〜金・一年中)', pool(A3[:2], lambda p: C(p, lambda x: x[0].weekday() > 0)), DV, True); okc = judge('C Deriv', r, DV, 57.0); [show('  ' + p, C(p, lambda x: x[0].weekday() > 0), DV) for p in A3[:2]]
r = show('ザオプション(買える季節・月〜金)', pool(A3[:2], lambda p: C(p, lambda x: x[2])), M15); okd = judge('C ザオプション', r, M15, 55.05)
print('\n判定(A4 のティックの前): 形 A 短期 = %s(A1 %s・A2 %s・A3 %s)/ 形 A 15 分の商品 = %s / 形 B = %s / 形 C Deriv = %s・ザオプション = %s' % (ok1 and ok2 and ok3, ok1, ok2, ok3, ok1 and ok2 and ok4, okb and okb2, okc, okd))
