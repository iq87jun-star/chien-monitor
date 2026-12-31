#!/usr/bin/env python3
"""Q245: WM/R の値決めの窓の終わり(ロンドン 16:02)に合わせた戻りを、ザオプションの 5 分の商品で数える。登録文面(ideas.csv の Q245)どおり、計算は 1 回。Q242・Q244 の動きの大きさの 4 等分ごとも並べる。
使い方: python3 -I -B q245_window_end.py <7 通貨の npz> <18 通貨の npz,…>"""
import sys, collections, datetime as dt
from zoneinfo import ZoneInfo
sys.dont_write_bytecode = True
import numpy as np
D = dt.date; U = dt.timezone.utc; DAY = dt.timedelta(days=1); E0 = dt.datetime(2012, 1, 1, tzinfo=U); A0, A1 = D(2012, 1, 2), D(2026, 12, 21); B0, CUT = D(2015, 2, 16), D(2021, 1, 1); W36, W24, W12 = D(2023, 12, 22), D(2024, 12, 22), D(2025, 12, 22); JST = ZoneInfo('Asia/Tokyo'); BE = 1 / 1.9
P7 = ('USDJPY', 'EURJPY', 'GBPJPY', 'AUDJPY', 'NZDJPY', 'EURUSD', 'AUDUSD'); X = {}
def load(f):
    Z = np.load(f)
    for p in sorted({k[:6] for k in Z.files if k.endswith('_o')}):
        o, c, w, s = Z[p + '_o'], Z[p + '_c'], Z[p + '_w'], Z[p + '_s']; has = o >= 0; idx = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, idx, -10**9)); prev = np.r_[-10**9, last[:-1]]; v = np.where(has, o, -1).astype(np.int64); m = ~has & (idx - prev <= 10); v[m] = c[prev[m]]; X[p] = (v, w > 3 * float(np.median(w[(idx % 60 == 0) & (s == 1)])))
load(sys.argv[1]); [load(f) for f in sys.argv[2].split(',')]; P18 = tuple(sorted(p for p in X if p not in P7)); assert len(P18) == 18
def days(tz, h, m):
    Z = ZoneInfo(tz); d = A0 - DAY; r = []
    while d <= A1 + DAY:
        if d.weekday() < 5:
            u = dt.datetime(d.year, d.month, d.day, h, m, tzinfo=Z).astimezone(U); q = u.astimezone(JST).date()
            if A0 <= u.date() <= A1 and (q.month, q.day) not in ((12, 24), (12, 25), (12, 31), (1, 1)): r.append((d, int((u - E0).total_seconds()) // 60))
        d += DAY
    return r
def trades(p, DS, back, hold):
    v, wide = X[p]; H = []; r = []
    for d, t in DS:
        a, b = v[t - back], v[t]
        if a < 0 or b < 0: continue
        mv = abs(float(np.log(b / a))); q = None if len(H) < 100 else np.percentile(H[-250:], (25, 50, 75)); H.append(mv); g = 1 if b - a >= 2 else -1 if b - a <= -2 else 0; x = v[t + hold]
        if g and x >= 0 and not wide[t] and not wide[t + hold] and q is not None: r.append((d, int(-g * (x - b) >= 2), int(sum(mv >= z for z in q)), mv >= q[1]))
    return r
def st(S, be=BE):
    if not S: return dict(n=0, w=0, p=float('nan'), z=float('nan'))
    n = len(S); w = sum(x[1] for x in S); by = collections.defaultdict(float)
    for x in S: by[x[0]] += x[1] - be
    q = sum(v * v for v in by.values()) ** .5; return dict(n=n, w=w, p=100 * w / n, z=sum(by.values()) / q)
SEG = (('全', lambda d: True), ('前半', lambda d: d < CUT), ('後半', lambda d: d >= CUT), ('3 年', lambda d: d >= W36), ('24 か月', lambda d: d >= W24), ('12 か月', lambda d: d >= W12))
def show(nm, S, be=BE):
    r = {k: st([x for x in S if f(x[0])], be) for k, f in SEG}; y = collections.defaultdict(lambda: [0, 0])
    for x in S: y[x[0].year][0] += x[1]; y[x[0].year][1] += 1
    ok = sum(a / b >= be for a, b in y.values()); print('  %-34s ' % nm + ' | '.join('%s %.1f%%(%d/%d)' % (k, r[k]['p'], r[k]['w'], r[k]['n']) for k in r) + ' | z %.2f(後半 %.2f) 年 %d/%d' % (r['全']['z'], r['後半']['z'], ok, len(y))); return r, ok, y
al = lambda ps, DS, back, hold, f: [t for p in ps for t in trades(p, DS, back, hold) if t[0] >= B0 and f(t)]
L2, L0, NY = days('Europe/London', 16, 2), days('Europe/London', 16, 0), days('America/New_York', 15, 0); big = lambda t: t[3]
print('== Q245 ロンドン 16:02 → 5 分、15:45 → 16:02 の逆、大きい半分(2015-02-16〜)'); r, ok, y = show('主 7 通貨', al(P7, L2, 17, 5, big)); print('      年ごと ' + ' '.join('%d:%.0f' % (k, 100 * a / b) for k, (a, b) in sorted(y.items()))); q, _, _ = show('18 通貨(z は 50% に対して)', al(P18, L2, 17, 5, big), .5); m2, _, _ = show('Q242(M2)同じ期間', al(P7, L0, 15, 5, big))
a = all(r[k]['p'] >= 55.63 for k in ('全', '前半', '後半')); b = r['全']['z'] >= 3; c = ok >= 9; d = r['3 年']['p'] >= 53.63 and r['24 か月']['p'] >= 100 * BE and r['12 か月']['p'] >= 100 * BE; e = q['全']['p'] >= 53 and q['後半']['p'] >= 53 and q['全']['z'] >= 4 and q['後半']['z'] >= 2.5
print('      (a) %s (b) %s (c) %s (d) %s (e) %s → %s | 後半の差 Q245 − Q242(M2) = %+.1fpt → 使う案は %s' % (a, b, c, d, e, '合格(仮)' if a and b and c and d and e else '不合格', r['後半']['p'] - m2['後半']['p'], 'Q245' if r['後半']['p'] - m2['後半']['p'] >= 1 else 'Q242(M2)'))
print('  -- 並べるだけ'); [show('%d 分' % h, al(P7, L2, 17, h, big)) for h in (3, 1)]; show('動きを 15:57 → 16:02 で測る', al(P7, L2, 5, 5, big)); show('小さい半分', al(P7, L2, 17, 5, lambda t: not t[3])); [show('  通貨 ' + p, al((p,), L2, 17, 5, big)) for p in P7]
for nm, DS, back in (('Q242 16:00', L0, 15), ('Q245 16:02', L2, 17), ('Q244 NY 15:00', NY, 5)): [show('%s 大きさの %d/4' % (nm, k + 1), al(P7, DS, back, 5, lambda t: t[2] == k)) for k in range(4)]
