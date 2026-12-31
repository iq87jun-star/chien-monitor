#!/usr/bin/env python3
"""Q288: 仲値の前の上(9:49:00 → 9:54:00、短期 5 分、1.90 倍。Q240 の形のまま)は、注文が集まる 15・20・25 日のほうが 5・10 日より当たるか。登録 = ideas.csv の Q288。計算は 1 回。

使い方: python3 -I -B q288_fix_crowd.py <7 通貨の npz> <毎秒の窓の置き場(q264_fetch_ticks.py が作る)> <to_live.py のある場所> [--count] [--walk 種]
"""
import sys, os, glob, calendar, datetime as dt
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fd_common import *
COUNT = '--count' in sys.argv; WALK = np.random.default_rng(int(sys.argv[sys.argv.index('--walk') + 1])) if '--walk' in sys.argv else None
sys.path.insert(0, sys.argv[3]); import to_live as L
BE = 1 / 1.90; P3 = ('USDJPY', 'EURJPY', 'GBPJPY'); X = {p: Bars(sys.argv[1], p, WALK) for p in P3}; A0, A1 = D(2012, 1, 2), D(2026, 12, 21)
KIND = {}                                                                                 # 前倒し後の営業日 → 元の日付(5・10・15・20・25・31 = 月末)
for y in range(2012, 2028):
    for m in range(1, 13):
        for n in (5, 10, 15, 20, 25, 31):
            d = D(y, m, min(n, calendar.monthrange(y, m)[1]))
            while not L.is_bizday(d): d -= DAY
            assert KIND.get(d, n) == n or 31 in (n, KIND[d]), (d, n, KIND[d]); KIND[d] = max(n, KIND.get(d, 0))
grp = lambda d: {5: '5・10', 10: '5・10', 15: '15・20・25', 20: '15・20・25', 25: '15・20・25', 31: '月末'}.get(KIND.get(d), 'ふだん')
def bar(d, p):
    b = X[p]; i = b.ix(d, 9, 49, JST); x, y = b.at(i), b.at(i + 5); return None if x < 0 or y < 0 else int(y - x >= b.tick)
S = [(d, p, w) for d in weekdays(A0, A1) for p in P3 for w in [bar(d, p)] if w is not None]; assert all((KIND.get(d) is not None) == L.is_gotobi(d) for d in weekdays(A0, A1))
f = lambda R: '%d 日・%d 回' % (len({x[0] for x in R}), len(R)) if COUNT else '%.1f%%(%d/%d、%d 日、誤差 %.1f、z %.2f)' % tuple(rate(R, BE)[k] for k in ('p', 'w', 'n', 'd', 'se', 'z')) if R else 'なし'
pick = lambda g, a=D(2017, 1, 1), b=A1, ps=P3: [(d, w) for d, p, w in S if a <= d <= b and (grp(d) == g if isinstance(g, str) else KIND.get(d) == g) and p in ps]
G = ('月末', '15・20・25', '5・10', 'ふだん'); print('2017-01〜2026-12'); [print('  %-9s' % g, f(pick(g))) for g in G]
A, B = pick('15・20・25'), pick('5・10'); W36 = D(2023, 12, 22)
def ticks():
    """毎秒の窓: 9:49:00 + k 秒に買い、5 分後に判定(どちらも、その時刻までの最後の値)。{k: [(日, 勝ち)]}(15・20・25 日、2020 年から)"""
    o = {k: [] for k in (0, 1, 2, 3, 5)}
    if WALK is not None: return o
    for p in P3:
        for q in sorted(glob.glob('%s/%s_20[2]*.npz' % (sys.argv[2], p))):
            Z = np.load(q); t = Z['t']; s = np.argsort(t, kind='stable'); t, v = t[s], (Z['b'].astype(np.int64) + Z['a'])[s]; bad = {(D(1970, 1, 1) + dt.timedelta(days=int(a))) for a, e in zip(Z['days'], Z['err']) if e > 1e8}
            for u in np.unique((t + 32400000) // 86400000):
                d = D(1970, 1, 1) + dt.timedelta(days=int(u))
                if d < D(2020, 1, 1) or d > A1 or grp(d) != '15・20・25' or d in bad or d - DAY in bad: continue
                e = int(dt.datetime(d.year, d.month, d.day, 9, 49, tzinfo=JST).timestamp()) * 1000
                for k in o:
                    i, j = np.searchsorted(t, e + k * 1000, 'right') - 1, np.searchsorted(t, e + 300000 + k * 1000, 'right') - 1
                    if i >= 0 and e + k * 1000 - t[i] <= 60000 and e + 300000 + k * 1000 - t[j] <= 60000: o[k].append((d, int(v[j] - v[i] >= 2)))
    return o
TK = ticks(); print('毎秒の値(15・20・25 日、2020〜2026-11)'); [print('  +%d 秒' % k, f(TK[k])) for k in TK]
print('直近 36 か月(2023-12-22〜)'); [print('  %-9s' % g, f(pick(g, W36))) for g in G]
if not COUNT:
    g = gap(A, B); L_ = 100 * BE; c = [('(a) 差の z が 2.0 以上', g[2] >= 2), ('(b) 15・20・25 日の直近 36 か月が分岐以上', rate(pick('15・20・25', W36), BE)['p'] >= L_), ('(c) 1・2・3 秒遅れても分岐以上', all(TK[k] and rate(TK[k], BE)['p'] >= L_ for k in (1, 2, 3)))]; bad = [k for k, v in c if not v]
    print('差(15・20・25 日 − 5・10 日) %+.1fpt(誤差 %.1f、z %.2f)' % g); print('判定:', '合格(仮)' if not bad else '惜しい' if g[2] >= 1.6 and not [k for k in bad if k[:3] != '(a)'] else '不合格', '| 落ちた条件', bad, '| 5・10 日が分岐', '以上 → 使うなら賭け金の強弱' if rate(B, BE)['p'] >= L_ else '未満 → 使うなら 5・10 日を見送る')
print('--- 並べるだけ'); [print('  元の日付 %2d' % n, f(pick(n))) for n in (5, 10, 15, 20, 25, 31)]
print('  2012〜2016 年(混み方に差が無い時期)', ' | '.join('%s %s' % (g, f(pick(g, A0, D(2016, 12, 31)))) for g in G)); print('  2026-07〜', ' | '.join('%s %s' % (g, f(pick(g, D(2026, 7, 1)))) for g in G))
for p in P3: print('  %s(2017〜)' % p, ' | '.join('%s %s' % (g, f(pick(g, ps=(p,)))) for g in G))
print('  年ごと 15・20・25 日 / 5・10 日', ' '.join('%d:%s' % (y, ' / '.join((lambda R: '%d 回' % len(R) if COUNT else '%.0f(%d)' % (rate(R, BE)['p'], len(R)))(pick(g, D(y, 1, 1), D(y, 12, 31))) for g in G[1:3])) for y in range(2012, 2027)))
