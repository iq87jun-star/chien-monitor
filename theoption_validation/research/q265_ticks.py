#!/usr/bin/env python3
"""Q265 の登録した確かめ(合格した後): 月末の日だけで、買うのが数秒〜1 分ずれた時の勝率を、公開のティックで数える。向きと日は Q265 と同じ(1 分の表の 15:45 → 16:02 の動きの逆、大きい半分)。
使い方: python3 -I -B q265_ticks.py <7 通貨の npz> <data/q224_london60_days.csv> <q264_fetch_ticks.py の窓の置き場> <Deriv のティックの置き場(tick_fetch2.py の jsonl)> [--months]
--months = 数えるのに要る月を「通貨:年月-年月」で、新しい順に出すだけ(q264_fetch_ticks.py に渡す。Deriv にある日の月は除く)
値 = その時刻か直前の最後のティック。HistData は買値 + 売値で 30 秒、Deriv は 5 秒より古ければ数えない。買った向きに 0.1 pip 以上動いた時だけ勝ち"""
import sys, os, csv, glob, json, collections, datetime as dt
from zoneinfo import ZoneInfo
sys.dont_write_bytecode = True
import numpy as np
D = dt.date; U = dt.timezone.utc; DAY = dt.timedelta(days=1); E0 = dt.datetime(2012, 1, 1, tzinfo=U); A0, A1 = D(2012, 1, 2), D(2026, 12, 21); B0, M1 = D(2015, 2, 16), D(2026, 11, 30); JST, LDN = ZoneInfo('Asia/Tokyo'), ZoneInfo('Europe/London'); P7 = ('EURJPY', 'GBPJPY', 'AUDJPY', 'NZDJPY', 'EURUSD', 'AUDUSD', 'USDJPY'); LIVE = {'EURUSD': -1, 'AUDUSD': -1, 'USDJPY': 1}
Z = np.load(sys.argv[1]); CSV = {D.fromisoformat(r['ldn']): int(r['post']) for r in csv.DictReader(open(sys.argv[2], encoding='utf-8'))}; DS, d = [], A0 - DAY
while d <= A1 + DAY:
    if d.weekday() < 5:
        u = dt.datetime(d.year, d.month, d.day, 16, 2, tzinfo=LDN).astimezone(U); q = u.astimezone(JST).date()
        if A0 <= u.date() <= A1 and (q.month, q.day) not in ((12, 24), (12, 25), (12, 31), (1, 1)): DS.append((d, int((u - E0).total_seconds()) // 60, int(u.timestamp())))
    d += DAY
def trades(p):
    """[(日, 16:02:00 の秒, 向き, {1・3・5 分の表の上の勝ち}, 本番の脚と逆向きか)]"""
    o, c, w, s = (Z[p + k] for k in ('_o', '_c', '_w', '_s')); has = o >= 0; idx = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, idx, -10**9)); prev = np.r_[-10**9, last[:-1]]; v = np.where(has, o, -1).astype(np.int64); m = ~has & (idx - prev <= 10); v[m] = c[prev[m]]; wide = w > 3 * float(np.median(w[(idx % 60 == 0) & (s == 1)])); H, r = [], []
    for d, t, e in DS:
        a, b = v[t - 17], v[t]
        if a < 0 or b < 0: continue
        mv = abs(float(np.log(b / a))); med = None if len(H) < 100 else np.percentile(H[-250:], 50); H.append(mv); g = 1 if b - a >= 2 else -1 if b - a <= -2 else 0
        if d in CSV and B0 <= d <= M1 and g and med is not None and mv >= med and v[t + 5] >= 0 and not wide[t] and not wide[t + 5]: r.append((d, e, -g, {k: int(-g * (v[t + k] - b) >= 2) for k in (1, 3, 5)}, p in LIVE and CSV[d] == 1 and -g != LIVE[p]))
    return r
TR = {p: trades(p) for p in P7}; DV = collections.defaultdict(list)
for p in P7:
    f = os.path.join(sys.argv[4], 'frx%s.jsonl' % p)
    for l in open(f) if os.path.exists(f) else ():
        o = json.loads(l)
        if o['times']: DV[p].append((o['times'], [round(float(x) * (1000 if p.endswith('JPY') else 100000)) for x in o['prices']]))
def deriv(p, e):
    for t, q in DV[p]:
        if t[0] <= e - 15 and t[-1] >= e + 420: return lambda s, t=np.array(t), q=q: (lambda i: q[i] if i >= 0 and s - t[i] <= 5 else None)(int(np.searchsorted(t, s, 'right')) - 1)
if '--months' in sys.argv:
    need = sorted({(d.strftime('%Y%m'), p) for p in P7 for d, e, *_ in TR[p] if not deriv(p, e) and not os.path.exists(os.path.join(sys.argv[3], '%s_%s.npz' % (p, d.strftime('%Y%m'))))}, reverse=True); print(' '.join('%s:%s-%s' % (p, m, m) for m, p in need)); sys.exit()
def hist(p, d, C={}):
    f = os.path.join(sys.argv[3], '%s_%s.npz' % (p, d.strftime('%Y%m')))
    if f not in C:
        try: z = np.load(f); C[f] = (z['t'], z['b'].astype(np.int64) + z['a'])
        except Exception: C[f] = None
    if C[f] is None: return None
    t, q = C[f]; return lambda s: (lambda i: int(q[i]) if i >= 0 and s * 1000 - t[i] <= 30000 else None)(int(np.searchsorted(t, s * 1000, 'right')) - 1)
OFF, LEN = (-10, -5, -3, 0, 3, 5, 10, 20, 30, 60), (15, 30, 60, 180, 300); W = []; AG = collections.Counter()
for p in P7:
    for d, e, g, bar, bad in TR[p]:
        src, f, one = ('Deriv', deriv(p, e), 1) if deriv(p, e) else ('HistData', hist(p, d), 2)
        if not f: AG['ティックが無い'] += 1; continue
        r = {(k, n): None if None in (f(e + k), f(e + k + n)) else int(g * (f(e + k + n) - f(e + k)) >= one) for k in OFF for n in LEN}; W.append((p, d, bad, src, r))
        for n in (60, 180, 300):
            if r[0, n] is not None: AG['足と一致 %d 分' % (n // 60)] += r[0, n] == bar[n // 60]; AG['比べた %d 分' % (n // 60)] += 1
print('月末の取引 %d 本、ティックのある %d 本(%s)' % (sum(map(len, TR.values())), len(W), ' '.join('%s %d' % x for x in sorted(collections.Counter((w[3]) for w in W).items())))); print('  ', dict(AG))
def show(nm, S):
    if not S: return
    print('\n%s: %d 本・%d 日(%s)' % (nm, len(S), len({w[1] for w in S}), ' '.join('%s %d' % x for x in sorted(collections.Counter(w[0] for w in S).items()))))
    print('  買う時刻   ' + ' '.join('%+5d秒' % k for k in OFF))
    for n in LEN: print('  %3d 秒     ' % n + ' '.join('%5.1f%%' % (100 * np.mean(x)) if x else '   —  ' for x in ([w[4][k, n] for w in S if w[4][k, n] is not None] for k in OFF)))
show('全部', W); show('両建てになる回を外す', [w for w in W if not w[2]]); show('2023-12-22〜', [w for w in W if w[1] >= D(2023, 12, 22)]); show('2021 年〜', [w for w in W if w[1] >= D(2021, 1, 1)]); show('〜2020 年', [w for w in W if w[1] < D(2021, 1, 1)])
[show(p, [w for w in W if w[0] == p]) for p in P7]
