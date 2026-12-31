#!/usr/bin/env python3
"""Q285: その国の市場が休みで値の薄い日の、その国の時間に、直前 15 分の動きの逆を 5 分買う形(為替 7 通貨)。登録 = ideas.csv の Q285。

使い方: python3 -I -B q285_holiday_thin.py <q239_build_table.py の npz> <毎秒の値の置き場(q282_fetch_day.py が作る)> [--count] [--walk 種]
  --count = 日数と回数だけを出す(勝ち負けは数えない)
  --walk  = 試し運転: 1 分ごとの動きの向きをでたらめに置き換える(片寄りが出ないことの確かめ。毎秒の値は使わない)
"""
import sys, glob, json, os, datetime as dt
from zoneinfo import ZoneInfo
import numpy as np
D = dt.date; U0 = dt.datetime(2012, 1, 1, tzinfo=dt.timezone.utc); JST, LDN, NYC = ZoneInfo('Asia/Tokyo'), ZoneInfo('Europe/London'), ZoneInfo('America/New_York')
P7 = ('USDJPY', 'EURJPY', 'GBPJPY', 'AUDJPY', 'NZDJPY', 'EURUSD', 'AUDUSD'); SEC = ('USDJPY', 'EURJPY', 'GBPJPY', 'EURUSD'); A0, A1 = D(2012, 1, 2), D(2026, 12, 21)
COUNT = '--count' in sys.argv; WALK = np.random.default_rng(int(sys.argv[sys.argv.index('--walk') + 1])) if '--walk' in sys.argv else None
CAL = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'calendars', '')
def be(p, n): return 1 / (1.95 if p == 'USDJPY' and n == 1 else 1.90)
# ---- 休みの日(月〜金)。日本・米国 = 株価指数の日足が無い平日(祝日でない 5 日は除く)、英国 = イングランドの銀行休業日
def closed(have, skip): return {d for d in (D(2012, 1, 1) + dt.timedelta(i) for i in range((max(have) - D(2012, 1, 1)).days + 1)) if d.weekday() < 5 and d not in have and d not in skip}
g = json.load(open(CAL + 'gspc_daily.json'))['chart']['result'][0]; spx = {dt.datetime.fromtimestamp(t, NYC).date() for t in g['timestamp']}
n225 = {D.fromisoformat(x[0]) for x in json.load(open(CAL + 'n225_daily.json'))}
UK = {D(int(y), int(x.split('/')[0]), int(x.split('/')[1])) for y, s in (l.split(':') for l in '''2012:4/6 4/9 5/7 6/4 6/5 8/27
2013:3/29 4/1 5/6 5/27 8/26
2014:4/18 4/21 5/5 5/26 8/25
2015:4/3 4/6 5/4 5/25 8/31
2016:3/25 3/28 5/2 5/30 8/29
2017:4/14 4/17 5/1 5/29 8/28
2018:3/30 4/2 5/7 5/28 8/27
2019:4/19 4/22 5/6 5/27 8/26
2020:4/10 4/13 5/8 5/25 8/31
2021:4/2 4/5 5/3 5/31 8/30
2022:4/15 4/18 5/2 6/2 6/3 8/29 9/19
2023:4/7 4/10 5/1 5/8 5/29 8/28
2024:3/29 4/1 5/6 5/27 8/26
2025:4/18 4/21 5/5 5/26 8/25
2026:4/3 4/6 5/4 5/25 8/31'''.split('\n')) for x in s.split()}
HOL = {'日本': closed(n225, {D(2020, 10, 1)}), '英国': UK, '米国': closed(spx, {D(2012, 10, 29), D(2012, 10, 30), D(2018, 12, 5), D(2025, 1, 9)})}; ANY = set().union(*HOL.values())
CLOCK = {'日本': (JST, 9 * 60 + 15, 14 * 60 + 50), '英国': (LDN, 8 * 60 + 15, 15 * 60 + 40), '米国': (NYC, 9 * 60 + 45, 15 * 60 + 45)}
def grid(c):
    """(日付の一覧, 日 × 時刻 の「分」〔2012-01-01 UTC から。数えない所は −1〕, 日本の時計で 0:00〜2:45 より後か)"""
    tz, a, b = CLOCK[c]; ds = [d for d in (A0 + dt.timedelta(i) for i in range((A1 - A0).days + 1)) if d.weekday() < 5]; ms = range(a, b + 1, 5); G = np.full((len(ds), len(ms)), -1, np.int64); late = np.zeros(G.shape, bool)
    for i, d in enumerate(ds):
        for k, m in enumerate(ms):
            x = dt.datetime(d.year, d.month, d.day, m // 60, m % 60, tzinfo=tz); u = x.astimezone(dt.timezone.utc); j = x.astimezone(JST); jm = j.hour * 60 + j.minute; l = x.astimezone(LDN); lm = l.hour * 60 + l.minute
            if (j.month, j.day) >= (12, 24) or (j.month, j.day) <= (1, 3): continue
            if c == '日本' and 590 <= m <= 600: continue                                                  # 9:50〜10:00
            if c == '米国' and (285 < jm < 480 or 945 <= lm <= 975 or 895 <= m <= 910): continue            # 4:45 より後、ロンドン 15:45〜16:15、NY 14:55〜15:10
            G[i, k] = int((u - U0).total_seconds()) // 60; late[i, k] = 165 < jm < 480                    # NZDJPY は 2:45 まで
    return ds, G, late
GRID = {c: grid(c) for c in HOL}
def load(p):
    """値(その分に始まる足の始値、無ければ直前 10 分以内の終値、無ければ −1)と、値幅が毎正時の中央値の 3 倍を超える分(Q241 と同じ)"""
    Z = np.load(sys.argv[1]); o, c, w, s = (Z[p + k].astype(np.int64) for k in ('_o', '_c', '_w', '_s')); off = int(Z['t0']) - int(U0.timestamp()) // 60; assert off == 0
    has = o >= 0; idx = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, idx, -10**9)); prev = np.r_[-10**9, last[:-1]]; v = np.where(has, o, -1); m = ~has & (idx - prev <= 10); v[m] = c[prev[m]]; wide = w > 3 * float(np.median(w[(idx % 60 == 0) & (s == 1)]))
    if WALK is not None:
        q = np.maximum.accumulate(np.where(v >= 0, idx, 0)); f = np.where(v[q] >= 0, v[q], v[v >= 0][0]); x = np.diff(f, prepend=f[0]) * WALK.choice((-1, 1), len(f)); n = 43200; r = np.concatenate([f[k] + np.cumsum(x[k:k + n]) - x[k] for k in range(0, len(f), n)]); v = np.where(v >= 0, r, -1)
    return v, wide
def median_before(x):
    """列ごとに、その日より前の、読めた 250 回までの中央値(100 回に満たなければ inf)"""
    M = np.full(x.shape, np.inf)
    for k in range(x.shape[1]):
        i = np.flatnonzero(np.isfinite(x[:, k])); y = x[i, k]
        for a in range(100, min(250, len(y))): M[i[a], k] = np.median(y[:a])
        if len(y) > 250: M[i[250:], k] = np.median(np.lib.stride_tricks.sliding_window_view(y, 250)[:-1], axis=1)
    return M
def trades(p, v, wide, back=15):
    """[国, 日付の番号, 分, 直前の向き, 中央値の何倍か] を、休みの日と休みでない日のそれぞれで。勝ち負けは後で決める"""
    R = []; skip = [0, 0]
    for ci, c in enumerate(HOL):
        ds, G, late = GRID[c]; t = np.where(late, -1, G) if p == 'NZDJPY' else G; ok = t >= 0; b, a = np.where(ok, v[t], -1), np.where(ok, v[t - back], -1); r = (a > 0) & (b > 0); mv = np.full(t.shape, np.nan); mv[r] = np.abs(np.log(b[r] / a[r])); M = median_before(mv)
        hol = np.array([d in HOL[c] for d in ds]); plain = np.array([d not in ANY for d in ds]); s = r & (mv >= M) & (np.abs(b - a) >= 2); w = s & (wide[t] | wide[t + 5]); skip[0] += int(w[hol].sum()); skip[1] += int(s[hol].sum())
        for i, k in zip(*np.nonzero(s & (hol | plain)[:, None])): R.append((ci, i, int(t[i, k]), 1 if b[i, k] > a[i, k] else -1, float(mv[i, k] / M[i, k]) if M[i, k] > 0 else np.inf, bool(hol[i])))
    return R, skip
def score(p, v, wide, R, n=5, d=0):
    """T + d 分に逆を買い、n 分後に判定。返り = 読めた取引の (国, 日, 分, 勝ち − 分岐, 勝ち, 倍, 休みか)"""
    c, i, t, g, k, h = (np.array(x) for x in zip(*R)); a, b = v[t + d], v[t + d + n]; ok = (a >= 0) & (b >= 0) & ~wide[t + d] & ~wide[t + d + n]; w = -g * (b - a) >= 2
    return [(int(c[q]), int((t[q] + 60) // 1440), int(t[q]), w[q] - be(p, n), bool(w[q]), k[q], bool(h[q]), p) for q in np.flatnonzero(ok)]
def st(S):
    """日の値の平均・z・日数と、回数・勝ち"""
    if not S: return dict(n=0, w=0, d=0, m=float('nan'), z=float('nan'))
    d = np.array([x[1] for x in S]); q = np.array([x[3] for x in S]); u, i = np.unique(d, return_inverse=True); y = np.bincount(i, q) / np.bincount(i); e = y.std(ddof=1) / len(y) ** .5 if len(y) > 1 else float('nan')
    return dict(n=len(S), w=sum(x[4] for x in S), d=len(u), m=100 * y.mean(), z=y.mean() / e if e else float('nan'))
def show(S):
    r = st(S); return '%d 回・%d 日' % (r['n'], r['d']) if COUNT else '%d/%d = %.1f%%(%d 日、%+.1fpt、z %.1f)' % (r['w'], r['n'], 100 * r['w'] / max(r['n'], 1), r['d'], r['m'], r['z'])
def once(S):
    """英国と米国が両方休みの日の、同じ通貨・同じ分は 1 回だけ"""
    seen = set(); o = []
    for x in sorted(S, key=lambda x: (x[7], x[2], x[0])):
        if (x[7], x[2]) not in seen: seen.add((x[7], x[2])); o.append(x)
    return o
X = {p: load(p) for p in P7}; T, W5, E1, L1, L3 = [], [], [], [], []; sk = np.zeros(2, int); RAW = {}
for p in P7:
    v, wide = X[p]; R, s = trades(p, v, wide); RAW[p] = R; sk += s; T += score(p, v, wide, R); E1 += score(p, v, wide, R, 5, 1); L1 += score(p, v, wide, R, 1); L3 += score(p, v, wide, R, 3); W5 += score(p, v, wide, trades(p, v, wide, 5)[0])
hol = lambda S: [x for x in S if x[6]]; day = lambda d: (d - D(2012, 1, 1)).days; C = list(HOL); H = once(hol(T)); y = lambda d: (D(2012, 1, 1) + dt.timedelta(d)).year
print('休みの日(12/24〜1/3 を除く前):', {c: len(HOL[c]) for c in C}, '| 値幅が広くて除いた割合 %.1f%%' % (100 * sk[0] / sk[1]))
print('== 主: 15 分の動きの逆を 5 分 |', show(H)); per = [[x for x in hol(T) if x[0] == i] for i in range(3)]; [print('  %s %s' % (C[i], show(per[i]))) for i in range(3)]
half = [[x for x in H if (x[1] < day(D(2019, 1, 1))) == f] for f in (True, False)]; last = [x for x in H if x[1] >= day(D(2023, 12, 22))]; print('  2012〜2018 年 %s | 2019〜2026 年 %s | 直近 3 年 %s' % (show(half[0]), show(half[1]), show(last))); e1 = once(hol(E1)); print('  1 分遅れ', show(e1))
plain = [[x for x in T if not x[6] and x[0] == i] for i in range(3)]; print('  比べる相手(休みでない日の同じ時刻): ' + ' | '.join(C[i] + ' ' + show(plain[i]) for i in range(3)))
sec = []
if WALK is None:
    for p in SEC:                                                                       # 毎秒の値(HistData)で、同じ回を 2 秒遅れて買う
        S, V = [], []
        for f in sorted(glob.glob(sys.argv[2].rstrip('/') + '/' + p + '_*.npz')):
            z = np.load(f); u = z['s'] * 1000 - z['t']; ok = np.ones(len(u), bool)
            for q, e in zip(z['days'], z['err']):
                if e > 1e8: s = int(q) * 86400000; ok &= ~((u >= s + 240 * 60000) & (u < s + 86400000 + 300 * 60000))
            S.append(u[ok]); V.append(z['v'][ok].astype(np.int64))
        u, v = np.concatenate(S), np.concatenate(V); k = np.argsort(u, kind='stable'); u, v = u[k], v[k]; R = {(x[2], x[7]): x for x in H if x[7] == p}; base = int(U0.timestamp())
        for x in R.values():
            t = base + x[2] * 60; q = dt.datetime.fromtimestamp(t, dt.timezone.utc).date()
            if not D(2025, 1, 1) <= q <= D(2026, 11, 13): continue
            j = np.searchsorted(u, np.array([(t + 2) * 1000, (t + 302) * 1000]), 'right') - 1
            if j[0] < 0 or (t + 2) * 1000 - u[j[0]] > 30000 or (t + 302) * 1000 - u[j[1]] > 30000: continue
            g = next(r[3] for r in RAW[p] if r[2] == x[2] and r[5]); w = -g * (v[j[1]] - v[j[0]]) >= 2; sec.append((x[0], x[1], x[2], w - be(p, 5), bool(w), x[5], True, p, x[4]))
    print('  別の出どころ(HistData の毎秒の値、2 秒遅れ、2025-01〜2026-11-13 の 4 通貨)', show(sec), '' if COUNT else '| 同じ回の FXCM %s | 勝ち負けの一致 %.0f%%' % (show([x for x in H if (x[2], x[7]) in {(s[2], s[7]) for s in sec}]), 100 * np.mean([s[4] == s[8] for s in sec])))
if not COUNT:
    a, b1, b2, l3, late, q = st(H), st(half[0]), st(half[1]), st(last), st(e1), st(sec); pc = [st(x)['m'] for x in per]; nd = np.array([st(x)['d'] for x in per]); base = float(np.sum(nd * np.array([st(x)['m'] for x in plain])) / nd.sum()); own = float(np.sum(nd * np.array(pc)) / nd.sum())
    each = 100 * np.mean([x[3] for x in H]); V = dict(a=a['m'] >= 3 and a['z'] >= 4 and each >= 2, b=b1['m'] >= 2 and b2['m'] >= 2, c=min(pc) >= 0 and sum(x >= 2 for x in pc) >= 2, d=l3['m'] >= 2, e=late['m'] >= 1, f=own - base >= 2, g=q['m'] >= 1 if q['n'] else None)
    print('  (f) 休みの日 %+.1fpt − 休みでない日 %+.1fpt = %+.1fpt | 1 回ずつ数えた「勝ち − 分岐」 %+.1fpt' % (own, base, own - base, each)); bad = [k for k, x in V.items() if not x]; print('  ', V, '→', '合格(仮)' if not bad else '惜しい' if V['a'] and V['b'] and len(bad) == 1 else '不合格')
print('-- 並べるだけ'); print('  1 分 %s | 3 分 %s | 直前 5 分の動きの逆を 5 分 %s' % (show(once(hol(L1))), show(once(hol(L3))), show(once(hol(W5))))); print('  1 日の回数 %.0f' % (len(H) / max(st(H)['d'], 1)))
print('  通貨 ' + ' | '.join(p + ' ' + show([x for x in H if x[7] == p]) for p in P7)); print('  大きさ ' + ' | '.join('%g〜%g 倍 ' % (a, b) + show([x for x in H if a <= x[5] < b]) for a, b in ((1, 1.5), (1.5, 2), (2, 3), (3, 5), (5, 1e9))))
if not COUNT: print('  年 ' + ' '.join('%d:%+.1f' % (z, st([x for x in H if y(x[1]) == z])['m']) for z in range(2012, 2027)))
us = [x for x in per[2]]; ny = {x[2]: dt.datetime.fromtimestamp(int(U0.timestamp()) + x[2] * 60, NYC).hour for x in us}; print('  米国の休み: NY 13:00 より前 %s | 13:00 から %s' % (show([x for x in us if ny[x[2]] < 13]), show([x for x in us if ny[x[2]] >= 13])))
