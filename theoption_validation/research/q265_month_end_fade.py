#!/usr/bin/env python3
"""Q265: ロンドンの値決めの窓が終わる 16:02 に、直前の動きの逆を 5 分(Q245 と同じ形)を、月末の営業日だけで数える。登録文面(ideas.csv の Q265)どおり、計算は 1 回。
使い方: python3 -I -B q265_month_end_fade.py <7 通貨の npz> <18 通貨の npz,…> <data/q224_london60_days.csv> [--check]
--check = すでに見た数(Q245 の全部と、Q263 で見たドルの 3 通貨の月末)だけを出して、数え方が同じかを確かめる。Q263 の並べるだけは、買う向きがドル買いの回だけの数(株高 41/48・それ以外 81/106)。ドル売りの回(同じ表の「動きと同じ向き」の裏 = 20/53・52/72)を足した数と比べる"""
import sys, csv, collections, datetime as dt
from zoneinfo import ZoneInfo
sys.dont_write_bytecode = True
import numpy as np
D = dt.date; U = dt.timezone.utc; DAY = dt.timedelta(days=1); E0 = dt.datetime(2012, 1, 1, tzinfo=U); A0, A1 = D(2012, 1, 2), D(2026, 12, 21); B0, M1, CUT, W36 = D(2015, 2, 16), D(2026, 11, 30), D(2021, 1, 1), D(2023, 12, 22); JST, LDN = ZoneInfo('Asia/Tokyo'), ZoneInfo('Europe/London'); BE = 1 / 1.9
YEN, USD = ('EURJPY', 'GBPJPY', 'AUDJPY', 'NZDJPY'), ('EURUSD', 'AUDUSD', 'USDJPY'); P7 = YEN + USD; X = {}
def load(f):
    Z = np.load(f)
    for p in sorted({k[:6] for k in Z.files if k.endswith('_o')}):
        o, c, w, s = Z[p + '_o'], Z[p + '_c'], Z[p + '_w'], Z[p + '_s']; has = o >= 0; idx = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, idx, -10**9)); prev = np.r_[-10**9, last[:-1]]; v = np.where(has, o, -1).astype(np.int64); m = ~has & (idx - prev <= 10); v[m] = c[prev[m]]; X[p] = (v.astype(np.int32), w > 3 * float(np.median(w[(idx % 60 == 0) & (s == 1)])))
CHECK = '--check' in sys.argv; load(sys.argv[1]); [load(f) for f in (() if CHECK else sys.argv[2].split(','))]; P18 = tuple(sorted(p for p in X if p not in P7)); assert CHECK or len(P18) == 18
WD, DS = [], []; d = A0 - DAY
while d <= A1 + DAY:
    if d.weekday() < 5:
        u = dt.datetime(d.year, d.month, d.day, 16, 2, tzinfo=LDN).astimezone(U); q = u.astimezone(JST).date(); WD.append(d)
        if A0 <= u.date() <= A1 and (q.month, q.day) not in ((12, 24), (12, 25), (12, 31), (1, 1)): DS.append((d, int((u - E0).total_seconds()) // 60))
    d += DAY
CSV = {D.fromisoformat(r['ldn']): int(r['post']) for r in csv.DictReader(open(sys.argv[3], encoding='utf-8'))}; ME = {d for d in CSV if B0 <= d <= M1}; pos = {d: i for i, d in enumerate(WD)}; near = lambda k: {WD[pos[d] + k] for d in ME if 0 <= pos[d] + k < len(WD)}
def trades(p, hold=5, shift=0, half=True):
    """[(日, 勝ち, 向き)]。向きと大きさは 15:45 → 16:02、買うのは 16:02 + shift 分"""
    v, wide = X[p]; H, r = [], []
    for d, t in DS:
        a, b = v[t - 17], v[t]
        if a < 0 or b < 0: continue
        mv = abs(float(np.log(b / a))); med = None if len(H) < 100 else np.percentile(H[-250:], 50); H.append(mv); g = 1 if b - a >= 2 else -1 if b - a <= -2 else 0; i, j = t + shift, t + shift + hold
        if d >= B0 and g and med is not None and (mv >= med) == half and v[i] >= 0 and v[j] >= 0 and not wide[i] and not wide[j]: r.append((d, int(-g * (int(v[j]) - int(v[i])) >= 2), -g))
    return r
def st(S, be=BE):
    if not S: return 0, 0, float('nan'), float('nan'), 0
    n, w = len(S), sum(x[1] for x in S); by = collections.defaultdict(float)
    for x in S: by[x[0]] += x[1] - be
    q = sum(v * v for v in by.values()) ** .5; return w, n, 100 * w / n, sum(by.values()) / q if q else float('nan'), len(by)
def gap(S, T):
    """勝率の差と、日ごとの z"""
    def f(S):
        p = sum(x[1] for x in S) / len(S); by = collections.defaultdict(float)
        for x in S: by[x[0]] += x[1] - p
        return p, sum(v * v for v in by.values()) / len(S) ** 2
    (p, a), (q, b) = f(S), f(T); return 100 * (p - q), (p - q) / (a + b) ** .5
def line(nm, S, be=BE):
    r = {k: st([x for x in S if f(x[0])], be) for k, f in (('全', lambda d: True), ('前半', lambda d: d < CUT), ('後半', lambda d: d >= CUT), ('3 年', lambda d: d >= W36))}
    print('  %-30s ' % nm + ' | '.join('%s %.1f%%(%d/%d)' % (k, v[2], v[0], v[1]) for k, v in r.items()) + ' | z %.2f(後半 %.2f)・%d 日' % (r['全'][3], r['後半'][3], r['全'][4])); return r
al = lambda ps, f=lambda x: True, **k: [x for p in ps for x in T(p, **k) if f(x)]; C = {}
def T(p, **k):
    q = (p, tuple(sorted(k.items())))
    if q not in C: C[q] = trades(p, **k)
    return C[q]
me = lambda x: x[0] in ME; no = lambda x: x[0] not in ME
if CHECK:
    print('Q245 の全部(6355/10283 のはず):', st(al(P7))[:2]); print('ドルの 3 通貨: 株高の月末(61/101 のはず)', st(al(USD, lambda x: me(x) and CSV[x[0]] == 1))[:2], 'それ以外の月末(133/178 のはず)', st(al(USD, lambda x: me(x) and CSV[x[0]] == 0))[:2]); sys.exit()
print('月末の日 %d(株高 %d)、うち買える日 %d' % (len(ME), sum(CSV[d] for d in ME), len(ME & {d for d, _ in DS})))
print('== 主'); y = line('円の 4 通貨', al(YEN, me)); o = line('18 通貨(z は 50% に対して)', al(P18, me), .5); a7 = line('7 通貨', al(P7, me)); n7 = line('7 通貨、月末でない日', al(P7, no)); g, gz = gap(al(P7, me), al(P7, no)); e1, l1 = (st(al(P7, me, shift=k)) for k in (-1, 1)); print('  月末 − 月末でない日 %+.1fpt(z %.2f)| 1 分早い %.1f%%(%d/%d)・1 分遅い %.1f%%(%d/%d)' % (g, gz, e1[2], e1[0], e1[1], l1[2], l1[0], l1[1]))
q = (y['全'][2] >= 57.63 and y['全'][3] >= 2.5, o['全'][2] >= 57.63 and o['全'][3] >= 3, a7['前半'][2] >= 55.63 and a7['後半'][2] >= 55.63, a7['3 年'][2] >= 55.63, g >= 5 and gz >= 2, min(e1[2], l1[2]) >= 100 * BE); near_ok = y['全'][2] >= 55.63 and y['全'][3] >= 2 and q[2] and g >= 3; print('  (a) %s (b) %s (c) %s (d) %s (e) %s (f) %s → %s' % (*q, '合格(仮)' if all(q) else '惜しい' if near_ok else '不合格'))
print('== 並べるだけ'); [line('7 通貨 %d 分' % h, al(P7, me, hold=h)) for h in (1, 3)]; [line('18 通貨 %d 分(z は 50%%)' % h, al(P18, me, hold=h), .5) for h in (1, 3)]
for nm, ps in (('7 通貨', P7), ('円の 4 通貨', YEN), ('ドルの 3 通貨', USD), ('18 通貨(z は 50%)', P18)):
    be = .5 if ps is P18 else BE; line(nm + '、株高の月末', al(ps, lambda x: me(x) and CSV[x[0]] == 1), be); line(nm + '、それ以外の月末', al(ps, lambda x: me(x) and CSV[x[0]] == 0), be); line(nm + '、四半期末', al(ps, lambda x: me(x) and x[0].month % 3 == 0), be); line(nm + '、四半期末でない月末', al(ps, lambda x: me(x) and x[0].month % 3), be); line(nm + '、小さい半分の月末', al(ps, me, half=False), be)
for k in (-2, -1, 1): z = near(k); line('7 通貨、月末の %s' % {-2: '2 営業日前', -1: '1 営業日前', 1: '次の営業日(月初)'}[k], al(P7, lambda x: x[0] in z))
[line('  ' + p, al((p,), me)) for p in P7]; S = al(P7, me); Y = sorted({x[0].year for x in S}); print('  年ごと(7 通貨): ' + ' '.join('%d %.0f%%(%d/%d)' % (k, *(lambda v: (v[2], v[0], v[1]))(st([x for x in S if x[0].year == k]))) for k in Y))
B = {'EURUSD': -1, 'AUDUSD': -1, 'USDJPY': 1}; keep = [x for p in P7 for x in T(p) if me(x) and not (p in B and CSV[x[0]] == 1 and x[2] != B[p])]; line('両建てになる回を外した 7 通貨', keep); print('  外した回 %d、うち勝ち %d' % (len(S) - len(keep), sum(x[1] for x in S) - sum(x[1] for x in keep)))
n = collections.Counter(x[0] for x in keep); print('  両建てを外した後に買う日 %d(1 年に %.1f 日・%.1f 本)' % (len(n), len(n) / ((M1 - B0).days / 365.25), len(keep) / ((M1 - B0).days / 365.25)))
