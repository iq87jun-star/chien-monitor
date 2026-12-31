#!/usr/bin/env python3
"""Q264: 仲値(9:55 JST)の直後の下と、ロンドンの値決めの窓の終わり(16:02)の戻りを、ザオプションの 15 秒・30 秒の商品で数える(2012〜2025 年の公開のティック)。登録文面(ideas.csv の Q264)どおり、計算は 1 回。
使い方: python3 -I -B q264_short_seconds.py <ティックの窓の置き場(q264_fetch_ticks.py の出力)> <q239_build_table.py の npz> <gspc_daily.json> <to_live.py のある場所>
値 = その時刻か直前の最後のティックの(買値 + 売値)の整数。30 秒より古ければ数えない。買った向きに 0.1 pip(2)以上動いた時だけ勝ち"""
import sys, os, glob, json, bisect, collections, datetime as dt
from zoneinfo import ZoneInfo
sys.dont_write_bytecode = True
import numpy as np
sys.path.insert(0, sys.argv[4]); import to_live as L
D = dt.date; U = dt.timezone.utc; DAY = dt.timedelta(days=1); JST, LDN = ZoneInfo('Asia/Tokyo'), ZoneInfo('Europe/London'); Z = np.load(sys.argv[2]); T0 = int(Z['t0']); PAIRS = ('USDJPY', 'EURJPY', 'GBPJPY'); LEN = (15, 30, 60); A0, A1 = D(2012, 1, 1), D(2025, 12, 31)
PAY = lambda p, n: {15: 2.05, 30: 2.00, 60: 1.95}[n] if p == 'USDJPY' else {15: 2.00, 30: 1.95, 60: 1.90}[n]; BE = lambda p, n: 1 / PAY(p, n)
V, W, TK = {}, {}, {}
for p in PAIRS:
    o, c, w, s = (Z[p + k] for k in ('_o', '_c', '_w', '_s')); has = o >= 0; i = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, i, -10**9)); prev = np.r_[-10**9, last[:-1]]; v = np.where(has, o, -1).astype(np.int64); m = ~has & (i - prev <= 10); v[m] = c[prev[m]]; V[p] = v; W[p] = w > 3 * float(np.median(w[(i % 60 == 0) & (s == 1)]))
    F = [np.load(f) for f in sorted(glob.glob(os.path.join(sys.argv[1], p + '_*.npz')))]
    if F: t = np.concatenate([f['t'] for f in F]); q = np.concatenate([f['b'].astype(np.int64) + f['a'] for f in F]); k = np.argsort(t, kind='stable'); TK[p] = (t[k], q[k]); print(p, 'ティックの月', len(F), '本数', len(t))
def at(p, ms):
    t, q = TK[p]; i = int(np.searchsorted(t, ms, 'right')) - 1; return int(q[i]) if i >= 0 and ms - t[i] <= 30000 else None
ix = lambda u: int(u.timestamp()) // 60 - T0; ms = lambda u: int(u.timestamp()) * 1000
j = json.load(open(sys.argv[3]))['chart']['result'][0]; spx = {dt.datetime.fromtimestamp(t, U).date(): c for t, c in zip(j['timestamp'], j['indicators']['quote'][0]['close']) if c}; sd = sorted(spx)
def spx_up(d): i = bisect.bisect_left(sd, d); return None if i < 2 or (d - sd[i - 1]).days > 10 else spx[sd[i - 1]] > spx[sd[i - 2]]
def weekdays(tz, h, m):
    d = A0
    while d <= A1:
        if d.weekday() < 5: yield d, dt.datetime(d.year, d.month, d.day, h, m, tzinfo=tz).astimezone(U)
        d += DAY
def fixing(p):
    """[(日, 9:55:00, 下 = −1, ゴトー日か, 条件の数)]"""
    r = []
    for d, u in weekdays(JST, 9, 55):
        a, b, s = V[p][ix(u) - 25], V[p][ix(u)], spx_up(d)
        if a >= 0 and b >= 0 and s is not None: r.append((d, ms(u), -1, L.is_gotobi(d), int(b - a >= 2) + int(s)))
    return r
def london(p):
    """Q245 の日と向き(大きい半分だけ)"""
    H, r = [], []; v, wide = V[p], W[p]
    for d, u in weekdays(LDN, 16, 2):
        q = u.astimezone(JST).date(); t = ix(u)
        if d < D(2012, 1, 2) or (q.month, q.day) in ((12, 24), (12, 25), (12, 31), (1, 1)): continue
        a, b = v[t - 17], v[t]
        if a < 0 or b < 0: continue
        mv = abs(float(np.log(b / a))); med = None if len(H) < 100 else np.percentile(H[-250:], 50); H.append(mv); g = 1 if b - a >= 2 else -1 if b - a <= -2 else 0
        if g and med is not None and mv >= med and v[t + 5] >= 0 and not wide[t] and not wide[t + 5] and d >= D(2015, 2, 16): r.append((d, ms(u), -g, True, 1))
    return r
def rows(p, S, offs, n):
    """{日: [買う時刻ごとの 勝ち(1・0)か None]}"""
    o = {}
    for d, z, s, _, _ in S:
        x = []
        for k in offs: e, f = at(p, z + k * 1000), at(p, z + (k + n) * 1000); x.append(None if e is None or f is None else int(s * (f - e) >= 2))
        o[d] = x
    return o
def stat(p, R, n, ok=lambda d: True):
    v = np.array([np.mean([y - BE(p, n) for y in x if y is not None]) for d, x in R.items() if ok(d) and any(y is not None for y in x)]); return (len(v), 100 * v.mean(), v.mean() / (v.std(ddof=1) / len(v) ** .5)) if len(v) > 2 else (len(v), float('nan'), float('nan'))
def rate(R, i=None, ok=lambda d: True): q = [y for d, x in R.items() if ok(d) for k, y in enumerate(x) if y is not None and (i is None or k == i)]; return (sum(q), len(q), 100 * sum(q) / len(q)) if q else (0, 0, float('nan'))
def report(nm, p, S, offs, cut, main):
    X = {n: rows(p, S, offs, n) for n in LEN}; print('\n== %s %s: 条件に合う日 %d・値のある日 %d' % (nm, p, len(S), sum(any(y is not None for y in x) for x in X[15].values())))
    for n in LEN:
        R = X[n]; y = {k: stat(p, R, n, lambda d, k=k: d.year == k)[1] for k in sorted({d.year for d in R})}; y = {k: v for k, v in y.items() if v == v}; good = sum(v >= 0 for v in y.values()); a = [stat(p, R, n), stat(p, R, n, lambda d: d < cut), stat(p, R, n, lambda d: d >= cut)]; l3 = stat(p, R, n, lambda d: d.year >= 2023); each = [rate(R, i) for i in range(len(offs))]; w = rate(R)
        print('  %2d 秒(%.2f 倍、分岐 %.2f%%) 勝率 %.1f%%(%d/%d)| 日の値の平均 全部 %+.1fpt(%d 日、z %.2f)・前半 %+.1f(%d、z %.2f)・後半 %+.1f(%d、z %.2f)・直近 3 年 %+.1f(%d)| 分岐以上の年 %d/%d | 1 本の期待値 %+.3f' % (n, PAY(p, n), 100 * BE(p, n), w[2], w[0], w[1], a[0][1], a[0][0], a[0][2], a[1][1], a[1][0], a[1][2], a[2][1], a[2][0], a[2][2], l3[1], l3[0], good, len(y), w[0] / w[1] * PAY(p, n) - 1 if w[1] else float('nan')))
        print('      買う時刻ごと: ' + ' '.join('%+d秒 %.1f%%' % (k, e[2]) for k, e in zip(offs, each)) + ' | 年ごと(分岐との差): ' + ' '.join('%d %+.0f' % (k % 100, v) for k, v in y.items()))
        if main and n < 60:
            q = (all(z[1] >= 3 for z in a), a[0][2] >= 3, all(e[2] >= 100 * BE(p, n) for e in each), l3[1] >= 0, good >= .7 * len(y)); near = all(z[1] >= 2 for z in a) and a[0][2] >= 2.5; print('      (a) %s (b) %s (c) %s (d) %s (e) %s → %s' % (*q, '合格(仮)' if all(q) else '惜しい' if near else '不合格'))
    pr = [(x15, x30, x60) for d in X[60] for x15, x30, x60 in zip(X[15][d], X[30][d], X[60][d]) if None not in (x15, x30, x60)]
    if len(pr) > 2: c = np.corrcoef(np.array(pr, float).T); print('  勝ち負けの相関(同じ時刻に買った時): 15 秒と 1 分 %.2f・30 秒と 1 分 %.2f・15 秒と 30 秒 %.2f' % (c[0, 2], c[1, 2], c[0, 1]))
    return X
def check(p):
    """毎分ちょうどの値と、1 分の形の勝ち負けを、1 分足の表と比べる"""
    G, M = collections.defaultdict(list), collections.defaultdict(list)
    for d, u in weekdays(JST, 9, 50):
        for k in range(16):
            a, b = at(p, ms(u) + k * 60000), V[p][ix(u) + k]
            if a is not None and b >= 0: G[d.year].append(abs(a - b) / 20)
        z = ms(u) + 300000; e, f, g, h = at(p, z), at(p, z + 60000), V[p][ix(u) + 5], V[p][ix(u) + 6]
        if None not in (e, f) and min(g, h) >= 0: M[d.year].append((e - f >= 2) == (g - h >= 2))
    print('  %s 値の確かめ(年: 毎分の値の差の真ん中 pip・1 分の勝ち負けの一致): ' % p + ' / '.join('%d %.2f・%.0f%%' % (y, np.median(G[y]), 100 * np.mean(M[y])) for y in sorted(G))); return {y for y in G if np.median(G[y]) > .5 or np.mean(M[y]) < .85}
OA, OB = (-10, -8, -5, -3, 0, 3, 5, 10), (0, 3, 5, 10, 20, 30)
for p in PAIRS:
    if p not in TK: continue
    y0 = 2012 if p == 'USDJPY' else 2020; bad = check(p); print('  外す年:', sorted(bad) or 'なし'); FX = [x for x in fixing(p) if x[0].year >= y0 and x[0].year not in bad]; LD = [x for x in london(p) if x[0].year >= y0 and x[0].year not in bad]; main = p == 'USDJPY'; hot = [x for x in FX if x[3] and x[4]]
    report('(A) 仲値の直後の下' + ('' if main else '(並べるだけ)'), p, hot, OA, D(2020, 1, 1), main); report('(B) ロンドン 16:02 の戻り' + ('' if main else '(並べるだけ)'), p, LD, OB, D(2021, 1, 1), main)
    for nm, S, offs in (('いまの仲値の注文の前(−20〜−8 秒)', hot, (-20, -18, -16, -14, -12, -10, -8)), ('仲値の後(+15〜+60 秒)', hot, (15, 20, 30, 45, 60)), ('条件の無いゴトー日', [x for x in FX if x[3] and not x[4]], OA), ('ゴトー日以外・条件 1 つ以上', [x for x in FX if not x[3] and x[4]], OA)): report('並べるだけ: ' + nm, p, S, offs, D(2020, 1, 1), False)
