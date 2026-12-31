#!/usr/bin/env python3
"""Q279: 東京の仲値(9:55 JST)でも、ゴトー日でない日に、直前 15 分の動きがふだんの 3 倍以上だった時だけ、その逆を 1 分(数秒遅れて買う)。登録の文(ideas.csv の Q279)どおり、計算は 1 回。
使い方: python3 -I -B q279_tokyo_big.py <ティックの窓の置き場(q264_fetch_ticks.py の出力)> <7 通貨の npz(q239_build_table.py)> <to_live.py のある場所>"""
import sys, os, glob, collections, datetime as dt
from zoneinfo import ZoneInfo
sys.dont_write_bytecode = True
import numpy as np
sys.path.insert(0, sys.argv[3]); import to_live as L
D = dt.date; U = dt.timezone.utc; DAY = dt.timedelta(days=1); JST, NY = ZoneInfo('Asia/Tokyo'), ZoneInfo('America/New_York'); B1, W36, C21 = D(2026, 11, 30), D(2023, 12, 22), D(2021, 1, 1)
YEN = ('USDJPY', 'EURJPY', 'GBPJPY', 'AUDJPY', 'NZDJPY'); P7 = YEN + ('EURUSD', 'AUDUSD'); PAY = lambda p, n: {15: 2.05, 30: 2.00, 60: 1.95}.get(n, 1.90) if p == 'USDJPY' else {15: 2.00, 30: 1.95}.get(n, 1.90)
Z = np.load(sys.argv[2]); T0 = int(Z['t0']); V, W = {}, {}
for p in P7:
    o, c, w, s = Z[p + '_o'], Z[p + '_c'], Z[p + '_w'], Z[p + '_s']; has = o >= 0; i = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, i, -10**9)); prev = np.r_[-10**9, last[:-1]]; v = np.where(has, o, -1).astype(np.int64); m = ~has & (i - prev <= 10); v[m] = c[prev[m]]; V[p] = v; W[p] = w > 3 * float(np.median(w[(i % 60 == 0) & (s == 1)]))
def scenes(p, z, h, mi, back):
    """[(日, 通貨, 買う時刻の UTC 秒, 買う向き, 大きさ)]。日 = その時計の日付"""
    H, r, d = [], [], D(2012, 1, 2)
    while d <= B1:
        u = dt.datetime(d.year, d.month, d.day, h, mi, tzinfo=z); q = u.astimezone(JST).date()
        if d.weekday() < 5 and (q.month, q.day) not in ((12, 24), (12, 25), (12, 31), (1, 1)):
            b = int(u.timestamp()); k = b // 60 - T0; x, y = int(V[p][k - back]), int(V[p][k])
            if x >= 0 and y >= 0:
                mv = abs(float(np.log(y / x))); g = mv / float(np.median(H[-250:])) if len(H) >= 100 else None; H.append(mv)
                if g is not None and abs(y - x) >= 2: r.append((d, p, b, -1 if y > x else 1, g))
        d += DAY
    return r
TK, MON = {}, {}
for p in P7:
    T, Q = [], []; MON[p] = set()
    for f in sorted(glob.glob(os.path.join(sys.argv[1], p + '_*.npz'))):
        z = np.load(f); t = z['t']; q = z['b'].astype(np.int64) + z['a']; ok = np.ones(len(t), bool); MON[p].add(int(f[-10:-4]))
        for g, e in zip(z['days'], z['err']):
            if e > 1e8: s = int(g) * 86400000; ok &= ~((t >= s + 240 * 60000) & (t < s + 86400000 + 300 * 60000))
        T.append(t[ok]); Q.append(q[ok])
    t, q = np.concatenate(T), np.concatenate(Q); k = np.argsort(t, kind='stable'); TK[p] = (t[k], q[k])
def at(p, x): t, q = TK[p]; i = int(np.searchsorted(t, x, 'right')) - 1; return int(q[i]) if i >= 0 and x - t[i] <= 30000 else None
def rows(S, k, n):
    R = []
    for d, p, b, g, r in S:
        x, y = at(p, (b + k) * 1000), at(p, (b + k + n) * 1000)
        if x is not None and y is not None: w = int(g * (y - x) >= 2); R.append((d, p, w, w - 1 / PAY(p, n)))
    return R
def bars(S, k, h=1):
    """1 分の足だけで: k 分遅れて買い、h 分後に判定(値幅の広い足は除く)"""
    R = []
    for d, p, b, g, r in S:
        i = b // 60 - T0 + k; v = V[p]
        if v[i] >= 0 and v[i + h] >= 0 and not W[p][i] and not W[p][i + h]: w = int(g * int(v[i + h] - v[i]) >= 2); R.append((d, p, w, w - 1 / PAY(p, 60 * h)))
    return R
def st(R):
    if not R: return 0, 0, 0, float('nan'), float('nan')
    g = collections.defaultdict(list); [g[x[0]].append(x[3]) for x in R]; v = np.array([np.mean(x) for x in g.values()]); return sum(x[2] for x in R), len(R), len(v), 100 * v.mean(), v.mean() / (v.std(ddof=1) / len(v) ** .5) if len(v) > 2 else float('nan')
def show(nm, R): a = st(R); print('  %-36s %5.1f%% (%d/%d、%d 日) 日の値 %+.1fpt z %.2f' % (nm, 100 * a[0] / max(a[1], 1), *a[:3], a[3], a[4])); return a
ALL = [e for p in P7 for e in scenes(p, JST, 9, 55, 15)]; plain = lambda d: L.is_bizday(d) and not L.is_gotobi(d); tick = lambda e: e[0].year * 100 + e[0].month in MON[e[1]]; new = lambda e: e[0] >= W36; mid = lambda e: C21 <= e[0] < W36
A = [e for e in ALL if e[4] >= 3 and plain(e[0])]; big = [e for e in A if e[1] in YEN and tick(e)]; print('場面', len(big), '直近 3 年', sum(map(new, big)))
print('== 主(1 分、円の 5 通貨、ゴトー日でない日本の銀行の営業日)'); a5 = show('+5 秒 全部', rows(big, 5, 60)); a10 = show('+10 秒 全部', rows(big, 10, 60)); n5 = show('+5 秒 直近 3 年', rows([e for e in big if new(e)], 5, 60)); n10 = show('+10 秒 直近 3 年', rows([e for e in big if new(e)], 10, 60)); o5 = show('+5 秒 〜2020', rows([e for e in big if e[0] < C21], 5, 60)); m5 = show('+5 秒 2021〜2023-12-21', rows([e for e in big if mid(e)], 5, 60)); u5 = show('+5 秒 上げた後の下', rows([e for e in big if e[3] < 0], 5, 60)); d5 = show('+5 秒 下げた後の上', rows([e for e in big if e[3] > 0], 5, 60))
q = (a5[3] >= 3 and a5[4] >= 2, a10[3] >= 1, n5[3] >= 3 and n10[3] >= 0, o5[3] >= 0 and m5[3] >= 0, u5[3] >= 0 and d5[3] >= 0); print('  (a)%s (b)%s (c)%s (d)%s (e)%s → %s' % (*q, '合格(仮)' if all(q) else '惜しい' if q[0] and q[2] else '不合格'))
OFF, LEN = (-5, 0, 3, 5, 10, 20, 30, 60), (15, 30, 60, 180, 300)
def grid(nm, S):
    print('  [%s] %d 場面' % (nm, len(S)))
    for n in LEN: print('    %3d 秒: ' % n + ' | '.join('%+d %.1f%%(%d)' % (k, 100 * sum(x[2] for x in R) / max(len(R), 1), len(R)) for k in OFF for R in (rows(S, k, n),)))
print('== 並べるだけ: 買う時刻(9:55:00 からの秒)× 長さ'); grid('ゴトー日でない日', big); grid('  直近 3 年', [e for e in big if new(e)])
for nm, lo, hi in (('1〜2 倍', 1, 2), ('2〜3 倍', 2, 3), ('3〜5 倍', 3, 5), ('5 倍以上', 5, 1e9)): S = [e for e in ALL if lo <= e[4] < hi and plain(e[0]) and e[1] in YEN and tick(e)]; show(nm + ' +5 秒 1 分', rows(S, 5, 60)); show('  直近 3 年', rows([e for e in S if new(e)], 5, 60))
for p in P7: show(p + ' +5 秒 1 分', rows([e for e in A if e[1] == p and tick(e)], 5, 60))
for y in range(2012, 2027): show('%d 年 +5 秒 1 分' % y, rows([e for e in big if e[0].year == y], 5, 60))
G = [e for e in ALL if e[4] >= 3 and L.is_gotobi(e[0]) and e[1] in YEN and tick(e)]; show('ゴトー日 +5 秒 1 分', rows(G, 5, 60)); show('  直近 3 年', rows([e for e in G if new(e)], 5, 60)); show('  上げた後の下', rows([e for e in G if e[3] < 0], 5, 60)); show('  下げた後の上', rows([e for e in G if e[3] > 0], 5, 60))
Y = [e for e in A if e[1] in YEN]
for nm, S in (('1 分の足・全部の月', Y), ('  直近 3 年', [e for e in Y if new(e)])): show(nm + ' 0 分', bars(S, 0)); show(nm + ' 1 分遅れ', bars(S, 1))
N = [e for p in P7 for e in scenes(p, NY, 15, 0, 5) if e[4] >= 3 and dt.datetime.fromtimestamp(e[2], U).astimezone(NY).dst()]
for nm, S in (('NY 15:00 の夏・1 分の足', N), ('  直近 3 年', [e for e in N if new(e)])): show(nm + ' 0 分', bars(S, 0)); show(nm + ' 1 分遅れ', bars(S, 1))
r0, r1 = [], []
for h in range(24):
    for mi in (0, 15, 30, 45):
        S = [e for p in YEN for e in scenes(p, JST, h, mi, 15) if e[4] >= 3 and (h, mi) != (9, 55)]; r0.append(st(bars(S, 0))); r1.append(st(bars(S, 1)))
f = lambda R: ' '.join('%.1f' % np.percentile([100 * a[0] / a[1] for a in R if a[1] >= 50], q) for q in (0, 10, 25, 50, 75, 90, 100)); s0, s1 = st(bars(Y, 0)), st(bars(Y, 1)); print('  置き換え: 15 分ごとの 96 の時刻(50 回以上あるもの %d)の勝率の 最小・10・25・50・75・90・最大 = 0 分 %s | 1 分遅れ %s' % (sum(a[1] >= 50 for a in r0), f(r0), f(r1))); print('  9:55 は 0 分 %.1f%%(上から %d 番目)・1 分遅れ %.1f%%(%d 番目)' % (100 * s0[0] / s0[1], 1 + sum(a[1] >= 50 and a[0] / a[1] > s0[0] / s0[1] for a in r0), 100 * s1[0] / s1[1], 1 + sum(a[1] >= 50 and a[0] / a[1] > s1[0] / s1[1] for a in r1)))
