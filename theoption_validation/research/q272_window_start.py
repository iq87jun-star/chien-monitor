#!/usr/bin/env python3
"""Q272・Q273: 値決めの窓が始まる所で、直前 15 分と同じ向きに買う 15 秒。Q272 = ロンドンの月末の営業日、Q273 = シドニーの 9:57:30(日本の 8:57:30、4〜9 月)の豪ドル・NZ ドルの通貨。登録文面(ideas.csv)どおり、計算は 1 回
使い方: python3 -I -B q272_window_start.py <ティックの窓の置き場(q264_fetch_ticks.py の出力)> <q239_build_table.py の npz> <q224_london60_days.csv> [--flip 種]
値と勝ちの決まりは q270_unseen.py と同じ(直前の最後のティック、30 秒より古ければ数えない、0.1 pip 以上で勝ち、時計を合わせられなかった日は数えない)"""
import sys, os, glob, csv, collections, datetime as dt
from zoneinfo import ZoneInfo
sys.dont_write_bytecode = True
import numpy as np
A = sys.argv[1:]; FLIP = np.random.default_rng(int(A[A.index('--flip') + 1])) if '--flip' in A else None
D = dt.date; U = dt.timezone.utc; DAY = dt.timedelta(days=1); JST, LDN = ZoneInfo('Asia/Tokyo'), ZoneInfo('Europe/London'); Z = np.load(A[1]); T0 = int(Z['t0']); ALL = ('USDJPY', 'EURJPY', 'GBPJPY', 'EURUSD', 'AUDUSD', 'AUDJPY', 'NZDJPY')
PAY = lambda p, n: {15: 2.05, 30: 2.00}[n] if p == 'USDJPY' else {15: 2.00, 30: 1.95}[n]
RW = list(csv.DictReader(open(A[2], encoding='utf-8-sig'))); ME = sorted(D.fromisoformat(r['ldn']) for r in RW); MS = set(ME)
V, TK, MON = {}, {}, {}
for p in ALL:
    o, c = Z[p + '_o'], Z[p + '_c']; has = o >= 0; i = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, i, -10**9)); prev = np.r_[-10**9, last[:-1]]; v = np.where(has, o, -1).astype(np.int64); m = ~has & (i - prev <= 10); v[m] = c[prev[m]]; V[p] = v; T, Q = [], []; MON[p] = set()
    for f in sorted(glob.glob(os.path.join(A[0], p + '_*.npz'))):
        z = np.load(f); t = z['t']; q = z['b'].astype(np.int64) + z['a']; ok = np.ones(len(t), bool); MON[p].add(int(f[-10:-4]))
        for g, e in zip(z['days'], z['err']):
            if e > 1e8: s = int(g) * 86400000; ok &= ~((t >= s + 240 * 60000) & (t < s + 86400000 + 300 * 60000))
        T.append(t[ok]); Q.append(q[ok])
    if T: t, q = np.concatenate(T), np.concatenate(Q); k = np.argsort(t, kind='stable'); TK[p] = (t[k], q[k])
print('月の数', {p: len(MON[p]) for p in ALL})
def at(p, x): t, q = TK[p]; i = int(np.searchsorted(t, x, 'right')) - 1; return int(q[i]) if i >= 0 and x - t[i] <= 30000 else None
def pre(p, s): m = s // 60 - T0; a, b = int(V[p][m - 15]), int(V[p][m]); return 0 if a < 0 or b < 0 or abs(b - a) < 2 else 1 if b > a else -1
def base(w, d): return int((dt.datetime(d.year, d.month, d.day, 16, 0, tzinfo=LDN) if w == 'L' else dt.datetime(d.year, d.month, d.day, 9, 0, tzinfo=JST)).timestamp())
def okday(w, d): k = dt.datetime.fromtimestamp(base(w, d), U).astimezone(JST).date(); return d.weekday() < 5 and (k.month, k.day) not in ((12, 24), (12, 25), (12, 31), (1, 1))
def span(a, b):
    while a <= b: yield a; a += DAY
SG = {}
def rows(w, X, offs, n, side='s'):
    """X = [(日, 通貨)]。(日, 通貨, 買う時刻, 勝ち, 勝ち − 分岐)"""
    R = []
    for d, p in X:
        if p not in TK or d.year * 100 + d.month not in MON[p] or not okday(w, d): continue
        for k in offs:
            s = base(w, d) + k; g = {'s': 1, 'o': -1}[side] * pre(p, s) if side in ('s', 'o') else side
            if not g: continue
            e, f = at(p, s * 1000), at(p, (s + n) * 1000)
            if e is None or f is None: continue
            x = (f - e) * g * (1 if FLIP is None else SG.setdefault((d, w), FLIP.choice((-1, 1)))); R.append((d, p, k, int(x >= 2), int(x >= 2) - 1 / PAY(p, n)))
    return R
def st(R):
    g = collections.defaultdict(list); [g[r[0]].append(r[4]) for r in R]; v = np.array([np.mean(x) for x in g.values()]); return (sum(r[3] for r in R), len(R), len(v), 100 * v.mean(), v.mean() / (v.std(ddof=1) / len(v) ** .5) if len(v) > 2 else float('nan')) if len(v) else (0, 0, 0, float('nan'), float('nan'))
tx = lambda a: '%d/%d = %.1f%%(%d 日、%+.1fpt、z %.2f)' % (a[0], a[1], 100 * a[0] / max(a[1], 1), a[2], a[3], a[4]); m100 = lambda R: 100 * np.mean([r[4] for r in R]) if R else float('nan'); yr = lambda R: {y: st([r for r in R if r[0].year == y]) for y in sorted({r[0].year for r in R})}
def show(nm, R):
    if not R: print(nm, '値なし'); return
    print(nm, tx(st(R)), '| ' + ' '.join('%+d秒 %.1f%%' % (k, 100 * np.mean([r[3] for r in R if r[2] == k])) for k in sorted({r[2] for r in R})), '| ' + ' '.join('%s %d/%d(%+.1f)' % (p, sum(r[3] for r in R if r[1] == p), sum(r[1] == p for r in R), m100([r for r in R if r[1] == p])) for p in dict.fromkeys(r[1] for r in R)), '| 年 ' + ' '.join('%d %+.1f' % (y, a[3]) for y, a in yr(R).items()))
E3 = D(2026, 11, 30); OFF = (-160, -155, -150)
print('\n===== Q272 ロンドンの月末・15:57:20〜30・同じ向き・15 秒')
P1 = [('USDJPY', D(2015, 2, 15), D(2025, 12, 31)), ('EURJPY', D(2020, 1, 1), D(2025, 12, 31)), ('GBPJPY', D(2020, 1, 1), D(2025, 12, 31))]; P2 = [(p, D(2021, 1, 1), E3) for p in ALL[3:]]
pick = lambda P, f: [(d, p) for p, a, b in P for d in span(a, b) if f(d)]; me = lambda d: d in MS; no = lambda d: d not in MS
R1, R2 = rows('L', pick(P1, me), OFF, 15), rows('L', pick(P2, me), OFF, 15); R = R1 + R2; show('  (ア)', R1); show('  (イ)', R2); show('  (ア) と (イ)', R); N = rows('L', pick(P1, no), OFF, 15) + rows('L', pick(P2, no), OFF, 15); show('  同じ通貨・同じ期間の月末でない日', N)
a, a1, a2, b = st(R), st(R1), st(R2), st(N); y = yr(R); q = (a[3] >= 5, a[4] >= 3, a1[3] >= 2 and a2[3] >= 2, all(m100([r for r in R if r[2] == k]) >= 0 for k in OFF), sum(x[3] >= 0 for x in y.values()) >= .7 * len(y), a[3] - b[3] >= 3)
print('  (a) %s (b) %s (c) %s (d) %s (e) %s(%d/%d 年) (f) %s(差 %+.1fpt) → %s' % (*q[:5], sum(x[3] >= 0 for x in y.values()), len(y), q[5], a[3] - b[3], '合格(仮)' if all(q) else '月末もほかの日と同じ' if all(q[:5]) else '惜しい' if a[3] >= 3 and a[4] >= 2 else '不合格'))
print('  並べるだけ'); show('  2026 年の 3 通貨の月末', rows('L', [(d, p) for p in ALL[:3] for d in span(D(2026, 1, 1), E3) if me(d)], OFF, 15)); show('  30 秒(15:57:15・20・25)', rows('L', pick(P1 + P2, me), (-165, -160, -155), 30))
bd = [d for d in span(D(2012, 1, 1), E3) if d.weekday() < 5]; ib = {d: i for i, d in enumerate(bd)}
for k in (2, 1, -1): s = {bd[ib[m] - k] for m in ME if m in ib and 0 <= ib[m] - k < len(bd)}; show('  月末の %d 営業日%s' % (abs(k), '前' if k > 0 else '後'), rows('L', pick(P1 + P2, lambda d: d in s), OFF, 15))
show('  四半期末', [r for r in R if r[0].month % 3 == 0]); show('  四半期末でない月末', [r for r in R if r[0].month % 3])
O = [('USDJPY', D(2012, 1, 1), D(2015, 2, 14))]; show('  窓が 1 分だった時(2012-01〜2015-02)の月末 15:57:20〜30', rows('L', pick(O, me), OFF, 15)); show('  同 15:59:20〜30', rows('L', pick(O, me), (-40, -35, -30), 15))
W = pick(P1 + P2, me); print('  5 秒ごと(15 秒、同じ / 逆): ' + ' '.join('%s:%.0f/%.0f' % ((lambda x: '%02d:%02d' % (x // 60, x % 60))(3600 + k), 100 * np.mean([r[3] for r in rows('L', W, (k,), 15)]), 100 * np.mean([r[3] for r in rows('L', W, (k,), 15, 'o')])) for k in range(-210, -89, 5)))
print('\n===== Q273 シドニーの窓の始まり(日本の 8:57:20〜30)・同じ向き・15 秒')
def sun(y, m): d = D(y, m, 1); return d + dt.timedelta(days=(6 - d.weekday()) % 7)
su = lambda d: sun(d.year, 4) <= d < sun(d.year, 10); AU = ('AUDJPY', 'AUDUSD', 'NZDJPY'); X = lambda f, ps: [(d, p) for p in ps for d in span(D(2021, 1, 1), E3) if f(d)]; win = lambda d: not su(d)
R = rows('S', X(su, AU), OFF, 15); show('  全部', R); N = rows('S', X(win, AU), OFF, 15); show('  10〜3 月の同じ日本時間', N); a, b, y = st(R), st(N), yr(R)
q = (a[3] >= 3, a[4] >= 3, all(m100([r for r in R if r[2] == k]) >= 0 for k in OFF) and all(m100([r for r in R if r[1] == p]) >= 0 for p in AU), sum(x[3] >= 0 for x in y.values()) >= .7 * len(y), a[3] - b[3] >= 3)
print('  (a) %s (b) %s (c) %s (d) %s (e) %s(差 %+.1fpt) → %s' % (*q, a[3] - b[3], '合格(仮)' if all(q) else '惜しい' if a[3] >= 2 and a[4] >= 2 else '不合格')); print('  並べるだけ')
for nm, s in (('逆', 'o'), ('上', 1), ('下', -1)): show('  ' + nm, rows('S', X(su, AU), OFF, 15, s))
show('  30 秒(8:57:15・20・25)', rows('S', X(su, AU), (-165, -160, -155), 30)); show('  EURUSD・USDJPY', rows('S', X(su, ('EURUSD', 'USDJPY')), OFF, 15))
for nm, s in (('同じ', 's'), ('逆', 'o'), ('下', -1)): print('  5 秒ごと(%s): ' % nm + ' '.join('%s:%.0f' % ((lambda x: '%02d:%02d' % (x // 60, x % 60))(3600 + k), 100 * np.mean([r[3] for r in rows('S', X(su, AU), (k,), 15, s)])) for k in range(-210, -29, 5)))
