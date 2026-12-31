#!/usr/bin/env python3
"""Q289: シドニー 9:55 → 10:00 の豪ドル・NZ ドルの下(Q247 の形 A。買える季節だけ)は、前の晩に米国株が下げた朝のほうが、上げた朝より当たるか。新しい脚ではなく、Q252 の記録の分け方。登録 = ideas.csv の Q289。計算は 1 回。

使い方: python3 -I -B q289_sydney_spx.py <7 通貨の npz> [--count] [--walk 種]
"""
import sys, os, json, bisect, datetime as dt
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fd_common import *
COUNT = '--count' in sys.argv; WALK = np.random.default_rng(int(sys.argv[sys.argv.index('--walk') + 1])) if '--walk' in sys.argv else None
BE = 1 / 1.90; P3 = ('AUDJPY', 'AUDUSD', 'NZDJPY'); X = {p: Bars(sys.argv[1], p, WALK) for p in P3}; A0, A1, CUT = D(2012, 1, 2), D(2026, 12, 21), D(2020, 1, 1)
g = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'calendars', 'gspc_daily.json')))['chart']['result'][0]; SPX = {dt.datetime.fromtimestamp(t, NYC).date(): c for t, c in zip(g['timestamp'], g['indicators']['quote'][0]['close']) if c is not None}; KS = sorted(SPX)
def easter(y): a, b, c = y % 19, y // 100, y % 100; h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30; l = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7; m = (a + 11 * h + 22 * l) // 451; q = h + l - 7 * m + 114; return D(y, q // 31, q % 31 + 1)
def off(d): e = easter(d.year); return d in (e - 2 * DAY, e + DAY) or (d.month, d.day) == (4, 25) or (lambda j: (j.month, j.day) in ((12, 24), (12, 25), (12, 31), (1, 1)))(d)
def us(d):
    """前の晩の米国株: 直前の平日の引けが、その前の引けより下 = −1、上 = 1。直前の平日が米国の休みなら None"""
    p = d - (3 if d.weekday() == 0 else 1) * DAY; i = bisect.bisect_left(KS, p); return None if i >= len(KS) or KS[i] != p or i == 0 else (SPX[p] > SPX[KS[i - 1]]) - (SPX[p] < SPX[KS[i - 1]])
def month(d):
    i = bisect.bisect_left(KS, d) - 1; j = bisect.bisect_left(KS, d.replace(day=1)) - 1; return None if i <= j or j < 0 else (SPX[KS[i]] > SPX[KS[j]]) - (SPX[KS[i]] < SPX[KS[j]])
DAYS = [(d, us(d), dt.datetime(d.year, d.month, d.day, 9, 55, tzinfo=SYD).utcoffset() == dt.timedelta(hours=10)) for d in weekdays(A0, A1) if not off(d)]
def low(h, m, side, season=True, ps=P3, n=5, lab=us, ok=lambda d: True):
    """[(日, 勝ち)]: シドニー h:m に下を買い n 分後に判定。season = 買える季節だけ(True)・買えない季節だけ(False)・両方(None)"""
    o = []
    for d, u, s in DAYS:
        if (u if lab is us else lab(d)) != side or (season is not None and s != season) or not ok(d): continue
        for p in ps:
            b = X[p]; i = b.ix(d, h, m, SYD); x, y = b.at(i), b.at(i + n)
            if x >= 0 and y >= 0 and not b.wide[i] and not b.wide[i + n]: o.append((d, int(x - y >= b.tick)))
    return o
f = lambda R: '%d 朝・%d 回' % (len({x[0] for x in R}), len(R)) if COUNT else '%.1f%%(%d/%d、%d 朝、誤差 %.1f)' % tuple(rate(R, BE)[k] for k in ('p', 'w', 'n', 'd', 'se')) if R else 'なし'
def line(nm, **k): a, b = low(9, 55, -1, **k), low(9, 55, 1, **k); print('  %-22s 下げた朝' % nm, f(a), '| 上げた朝', f(b), '' if COUNT or not a or not b else '| 差 %+.1fpt(誤差 %.1f、z %.2f)' % gap(a, b)); return a, b
print('買える季節(シドニー 9:55 = 日本 8:55)'); A, B = line('全部'); e = line('〜2019', ok=lambda d: d < CUT); l = line('2020〜', ok=lambda d: d >= CUT)
FAKE = [(9, m) for m in range(5, 40, 5)] + [(10 + (10 + 5 * k) // 60, (10 + 5 * k) % 60) for k in range(30) if not 40 <= 10 + 5 * k <= 60]; assert len(FAKE) == 32, len(FAKE)
if COUNT: print('  にせの時刻', len(FAKE), '通り', FAKE[0], '…', FAKE[-1])
else:
    F = [gap(low(h, m, -1), low(h, m, 1))[0] for h, m in FAKE]; lim = float(np.mean(F) + 2 * np.std(F, ddof=1)); g = gap(A, B); h1, h2 = gap(*e)[0], gap(*l)[0]
    c = [('(a) 差の z が 2.5 以上', g[2] >= 2.5), ('(b) 〜2019 と 2020〜 の差がどちらもプラス', h1 > 0 and h2 > 0), ('(c) にせの時刻の「平均 + 2 × ぶれ」より大きい', g[0] > lim)]; bad = [k for k, v in c if not v]
    print('  にせの時刻 32 通りの差: 平均 %+.1fpt・ぶれ %.1f・線 %+.1fpt・いちばん大きい %+.1fpt' % (np.mean(F), np.std(F, ddof=1), lim, max(F))); print('判定:', '合格(仮)' if not bad else '惜しい' if g[2] >= 2 and not [k for k in bad if k[:3] != '(a)'] else '不合格', '| 落ちた条件', bad, '| 上げた朝が分岐', '以上 → 使うなら賭け金の強弱' if rate(B, BE)['p'] >= 100 * BE else '未満 → 使うなら上げた朝を見送る')
print('--- 並べるだけ'); line('買えない季節', season=False); line('一年中', season=None); line('月のはじめからの向き', lab=month); line('直近 36 か月', ok=lambda d: d >= D(2023, 12, 22)); [line(p, ps=(p,)) for p in P3]
if not COUNT: print('  年ごとの差(買える季節)', ' '.join('%d:%+.0f' % (y, gap(low(9, 55, -1, ok=lambda d: d.year == y), low(9, 55, 1, ok=lambda d: d.year == y))[0]) for y in range(2012, 2027)))
