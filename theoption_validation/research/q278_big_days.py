#!/usr/bin/env python3
"""Q278: ロンドン 16:02 の戻り(Q245)を、月末でない日のうち、直前の動きがふだんの 3 倍以上の日だけに絞り、数秒遅れて買った時の成績。登録の文(ideas.csv の Q278)どおり、計算は 1 回。
使い方: python3 -I -B q278_big_days.py <ティックの窓の置き場(q264_fetch_ticks.py の出力)> <7 通貨の npz(q239_build_table.py)> <data/q224_london60_days.csv> [--check]
--check = すでに見た数(1 分の足で 16:02 ちょうどに買った時)だけを数えて、日と大きさの数え方が同じかを確かめる"""
import sys, os, glob, csv, collections, datetime as dt
from zoneinfo import ZoneInfo
sys.dont_write_bytecode = True
import numpy as np
D = dt.date; U = dt.timezone.utc; DAY = dt.timedelta(days=1); JST, LDN = ZoneInfo('Asia/Tokyo'), ZoneInfo('Europe/London'); B0, B1, W36, C21 = D(2015, 2, 16), D(2026, 11, 30), D(2023, 12, 22), D(2021, 1, 1)
YEN, USD = ('EURJPY', 'GBPJPY', 'AUDJPY', 'NZDJPY'), ('USDJPY', 'EURUSD', 'AUDUSD'); P7 = YEN + USD
PAY = lambda p, n: {15: 2.05, 30: 2.00, 60: 1.95}.get(n, 1.90) if p == 'USDJPY' else {15: 2.00, 30: 1.95}.get(n, 1.90)
Z = np.load(sys.argv[2]); T0 = int(Z['t0']); ME = {D.fromisoformat(r['ldn']) for r in csv.DictReader(open(sys.argv[3], encoding='utf-8-sig'))}; V, W = {}, {}
for p in P7:
    o, c, w, s = Z[p + '_o'], Z[p + '_c'], Z[p + '_w'], Z[p + '_s']; has = o >= 0; i = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, i, -10**9)); prev = np.r_[-10**9, last[:-1]]; v = np.where(has, o, -1).astype(np.int64); m = ~has & (i - prev <= 10); v[m] = c[prev[m]]; V[p] = v; W[p] = w > 3 * float(np.median(w[(i % 60 == 0) & (s == 1)]))
def base(d): return int(dt.datetime(d.year, d.month, d.day, 16, 2, tzinfo=LDN).timestamp())
E = []   # (日, 通貨, 16:02 の UTC 秒, 買う向き, 大きさ)
for p in P7:
    H = []; d = D(2012, 1, 2)
    while d <= B1:
        b = base(d); q = dt.datetime.fromtimestamp(b, U).astimezone(JST).date()
        if d.weekday() < 5 and (q.month, q.day) not in ((12, 24), (12, 25), (12, 31), (1, 1)):
            k = b // 60 - T0; x, y = int(V[p][k - 17]), int(V[p][k])
            if x >= 0 and y >= 0:
                mv = abs(float(np.log(y / x))); r = mv / float(np.median(H[-250:])) if len(H) >= 100 else None; H.append(mv)
                if d >= B0 and r is not None and abs(y - x) >= 2: E.append((d, p, b, -1 if y > x else 1, r))
        d += DAY
if '--check' in sys.argv:
    for h in (1, 5):
        for nm, lo, hi in (('2 倍未満', 1, 2), ('2〜3 倍', 2, 3), ('3 倍以上', 3, 1e9)):
            for t, f in (('月末でない日', lambda e: e[0] not in ME), ('月末', lambda e: e[0] in ME)):
                S = []
                for e in E:
                    k = e[2] // 60 - T0; v = V[e[1]]
                    if lo <= e[4] < hi and f(e) and v[k + h] >= 0 and not W[e[1]][k] and not W[e[1]][k + h]: S.append((e[0], int(e[3] * int(v[k + h] - v[k]) >= 2)))
                L = [x for x in S if x[0] >= W36]; print('%d 分 %s %s %d/%d、3 年 %d/%d' % (h, nm, t, sum(x[1] for x in S), len(S), sum(x[1] for x in L), len(L)))
    sys.exit()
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
E = [e for e in E if e[0].year * 100 + e[0].month in MON[e[1]]]
def rows(S, k, n):
    """[(日, 通貨, 勝ち, 勝ち − 分岐)]。16:02:00 の k 秒後に買い、n 秒後に判定"""
    R = []
    for d, p, b, g, r in S:
        x, y = at(p, (b + k) * 1000), at(p, (b + k + n) * 1000)
        if x is not None and y is not None: w = int(g * (y - x) >= 2); R.append((d, p, w, w - 1 / PAY(p, n)))
    return R
def st(R):
    if not R: return 0, 0, 0, float('nan'), float('nan')
    g = collections.defaultdict(list); [g[x[0]].append(x[3]) for x in R]; v = np.array([np.mean(x) for x in g.values()]); return sum(x[2] for x in R), len(R), len(v), 100 * v.mean(), v.mean() / (v.std(ddof=1) / len(v) ** .5) if len(v) > 2 else float('nan')
def show(nm, R): a = st(R); print('  %-34s %5.1f%% (%d/%d、%d 日) 日の値 %+.1fpt z %.2f' % (nm, 100 * a[0] / max(a[1], 1), *a[:3], a[3], a[4])); return a
big = [e for e in E if e[4] >= 3 and e[0] not in ME]; mid = lambda e: C21 <= e[0] < W36; new = lambda e: e[0] >= W36
print('月の数', {p: len(MON[p]) for p in P7}, '| 3 倍以上・月末でない日の場面', len(big), '通貨 × 日')
print('== 主(1 分)'); a5 = show('+5 秒 全部', rows(big, 5, 60)); a10 = show('+10 秒 全部', rows(big, 10, 60)); n5 = show('+5 秒 直近 3 年', rows([e for e in big if new(e)], 5, 60)); n10 = show('+10 秒 直近 3 年', rows([e for e in big if new(e)], 10, 60)); m5 = show('+5 秒 2021〜2023-12-21', rows([e for e in big if mid(e)], 5, 60)); y5 = show('+5 秒 円の 4 通貨', rows([e for e in big if e[1] in YEN], 5, 60)); u5 = show('+5 秒 ドルの 3 通貨', rows([e for e in big if e[1] in USD], 5, 60))
q = (a5[3] >= 3 and a5[4] >= 2, a10[3] >= 1, n5[3] >= 3 and n10[3] >= 0, m5[3] >= 0, y5[3] >= 0 and u5[3] >= 0); print('  (a)%s (b)%s (c)%s (d)%s (e)%s → %s' % (*q, '合格(仮)' if all(q) else '惜しい' if q[0] and q[2] else '不合格'))
OFF, LEN = (-5, 0, 3, 5, 10, 20, 30, 60), (15, 30, 60, 180, 300)
def grid(nm, S):
    print('  [%s] %d 場面' % (nm, len(S)))
    for n in LEN: print('    %3d 秒: ' % n + ' | '.join('%+d %.1f%%(%d)' % (k, 100 * sum(x[2] for x in R) / max(len(R), 1), len(R)) for k in OFF for R in (rows(S, k, n),)))
print('== 並べるだけ: 買う時刻(16:02:00 からの秒)× 長さ'); grid('3 倍以上・月末でない日', big); grid('  直近 3 年', [e for e in big if new(e)]); grid('  2021〜2023-12-21', [e for e in big if mid(e)]); grid('  〜2020', [e for e in big if e[0] < C21])
for nm, lo, hi in (('1〜2 倍', 1, 2), ('2〜3 倍', 2, 3), ('3〜5 倍', 3, 5), ('5 倍以上', 5, 1e9)): S = [e for e in E if lo <= e[4] < hi and e[0] not in ME]; show(nm + ' +5 秒 1 分', rows(S, 5, 60)); show('  直近 3 年', rows([e for e in S if new(e)], 5, 60)); show('  直近 3 年 +10 秒', rows([e for e in S if new(e)], 10, 60))
for nm, f in (('上げた後の下', lambda e: e[3] < 0), ('下げた後の上', lambda e: e[3] > 0)): show(nm + ' +5 秒 1 分', rows([e for e in big if f(e)], 5, 60)); show('  直近 3 年', rows([e for e in big if f(e) and new(e)], 5, 60))
for p in P7: show(p + ' +5 秒 1 分', rows([e for e in big if e[1] == p], 5, 60))
for y in range(2015, 2027): show('%d 年 +5 秒 1 分' % y, rows([e for e in big if e[0].year == y], 5, 60))
me = [e for e in E if e[4] >= 3 and e[0] in ME]; grid('3 倍以上・月末の日', me); grid('  直近 3 年', [e for e in me if new(e)]); allme = [e for e in E if e[0] in ME]; show('月末の日 大きさを問わない +5 秒 1 分', rows(allme, 5, 60)); show('  直近 3 年', rows([e for e in allme if new(e)], 5, 60))
nc = [e for e in big if not (e[1].endswith('JPY') and e[3] < 0)]; show('円の通貨の下を外す +5 秒 1 分', rows(nc, 5, 60)); show('  直近 3 年', rows([e for e in nc if new(e)], 5, 60))
full = [e for e in E if new(e) and e[1] in ('USDJPY', 'EURJPY', 'GBPJPY') and e[4] >= 3 and e[0] not in ME]; yrs = (B1 - W36).days / 365.25; print('  1 年の回数(窓が全部の月にある 3 通貨、直近 3 年): %.0f 回・%.0f 日' % (len(full) / yrs, len({e[0] for e in full}) / yrs))
def rng(p, x): t, q = TK[p]; a, b = np.searchsorted(t, (x - 5000, x), 'right'); v0 = at(p, x - 5000); s = q[a:b]; s = s if v0 is None else np.r_[v0, s]; return int(s.max() - s.min()) if len(s) else None
for nm, S in (('全部', big), ('直近 3 年', [e for e in big if new(e)])):
    for k in (0, 5, 10): v = [rng(e[1], (e[2] + k) * 1000) for e in S]; v = [x for x in v if x is not None]; print('  直前 5 秒の値幅が 0.5 pip 以上: %s、+%d 秒 %.0f%%(%d)' % (nm, k, 100 * np.mean([x >= 10 for x in v]), len(v)))
    F, G, B, n = 0, 0, 0, 0
    for d, p, b, g, r in S:
        left, n = 1.0, n + 1
        for j in range(22):
            x = (b + 5) * 1000 + 1200 * j
            if x > (b + 30) * 1000: break
            v, u, w = rng(p, x), at(p, x), at(p, x + 60000)
            if v is None or u is None or w is None: continue
            ok = left * (.19 if v >= 10 else .80); left -= ok; F += ok; G += ok * int(g * (w - u) >= 2); B += ok / PAY(p, 60)
    print('  断られ方の仮定(%s、+5 秒から 1.2 秒ごとに +30 秒まで): 買えた割合 %.0f%%、買えた分の勝率 %.1f%%(分岐 %.1f%%)' % (nm, 100 * F / n, 100 * G / F, 100 * B / F))
