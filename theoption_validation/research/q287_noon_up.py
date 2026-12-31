#!/usr/bin/env python3
"""Q287: 7:45 から上げている日の 11:45 に、ドル円の上を翌朝 6:00 の判定(23 時間の型、1.95 倍)で買う。Q174・Q189 の「惜しい」1 本の答え合わせを、Q174 が数えていない日だけでする。登録 = ideas.csv の Q287。計算は 1 回。

使い方: python3 -I -B q287_noon_up.py <7 通貨の npz> <2003〜2011 年の npz> [--count] [--walk 種] [--seen]
  --count = 日数だけ。--walk = 値の向きをでたらめに置き換えた試し運転。--seen = Q174 が数えた日だけで、もう見えている数字と合うかを確かめる(合否には使わない)
"""
import sys, os, datetime as dt
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fd_common import *
COUNT, SEEN = '--count' in sys.argv, '--seen' in sys.argv; WALK = np.random.default_rng(int(sys.argv[sys.argv.index('--walk') + 1])) if '--walk' in sys.argv else None
BE = 1 / 1.95; N, H = Bars(sys.argv[1], 'USDJPY', WALK), Bars(sys.argv[2], 'USDJPY', WALK); SKIP = {(12, 24), (12, 25), (12, 26), (12, 31), (1, 1)}
def day(d, h=11, m=45, r=(7, 45)):
    """(組, 上げたか, 勝ち, 動き pip) か None。組 = 'seen'(Q174 が数えた日)・'甲'(2012 年からで、Q174 が数えていない日)・'乙'(2003〜2011 年)"""
    if d.weekday() > 4 or (d.month, d.day) in SKIP: return None
    b = H if d.year < 2012 else N; q = b.before if d.year < 2012 else b.at; i, k, j = b.ix(d, h, m, JST), b.ix(d, *r, JST), b.ix(d + DAY, 6, 0, JST); x, y, z = q(i), q(k), q(j)
    if min(x, y, z) < 0 or b.wide[i]: return None
    i0, k0, j0 = b.ix(d, 11, 45, JST), b.ix(d, 7, 45, JST), b.ix(d + DAY, 6, 0, JST); full = b.n > j0 and b.src[i0] == 1 and b.src[k0] == 1 and not b.wide[k0]
    return '乙' if d.year < 2012 else 'seen' if full else '甲', x - y >= b.tick, int(z - x >= b.tick), (z - x) / b.tick / 10
def table(h=11, m=45, r=(7, 45)): return [(d, *o) for d in weekdays(D(2003, 1, 2), D(2026, 12, 21)) for o in [day(d, h, m, r)] if o]
f = lambda S: '%d 日' % len(S) if COUNT else '%.1f%%(%d/%d、誤差 %.1f、z %.2f、平均 %+.1f pip)' % (*(rate([(x[0], x[3]) for x in S], BE)[k] for k in ('p', 'w', 'n', 'se', 'z')), np.mean([x[4] for x in S])) if S else 'なし'
T = table()
if SEEN: S = [x for x in T if x[1] == 'seen' and x[2]]; print('Q174 が数えた日の、上げた日', f(S), '| 〜2019', f([x for x in S if x[0].year < 2020]), '| 2020〜', f([x for x in S if x[0].year >= 2020])); sys.exit()
NEW = [x for x in T if x[1] != 'seen']; UP, NO = [x for x in NEW if x[2]], [x for x in NEW if not x[2]]; summer = lambda d: bool(dt.datetime(d.year, d.month, d.day, 12, tzinfo=NYC).dst())
print('上げた日'); [print('  %-4s' % k, f([x for x in UP if k in ('全部', x[1])]), '| 夏', f([x for x in UP if k in ('全部', x[1]) and summer(x[0])]), '| 冬', f([x for x in UP if k in ('全部', x[1]) and not summer(x[0])])) for k in ('全部', '甲', '乙')]
print('上げていない日'); [print('  %-4s' % k, f([x for x in NO if k in ('全部', x[1])])) for k in ('全部', '甲', '乙')]
T8 = [x for x in table(r=(8, 15)) if x[1] != 'seen' and x[2]]; print('前の時刻を 8:15 にした時の、上げた日'); [print('  %-4s' % k, f([x for x in T8 if k in ('全部', x[1])])) for k in ('全部', '甲', '乙')]
if not COUNT:
    R = lambda S: rate([(x[0], x[3]) for x in S], BE); a, ka, ot = R(UP), R([x for x in UP if x[1] == '甲']), R([x for x in UP if x[1] == '乙']); g = gap([(x[0], x[3]) for x in UP], [(x[0], x[3]) for x in NO]); L = 100 * BE
    c = [('(a) 勝率 54.28% 以上で z 2.5 以上', a['p'] >= L + 3 and a['z'] >= 2.5), ('(b) 甲だけで分岐以上', ka['p'] >= L), ('(c) 乙だけで 52.5% 以上', ot['p'] >= 52.5), ('(d) 上げていない日との差が +3pt 以上', g[0] >= 3), ('(e) 前の時刻 8:15 でも分岐以上', R(T8)['p'] >= L)]; bad = [k for k, v in c if not v]
    print('差 %+.1fpt(誤差 %.1f、z %.2f)' % g); print('判定:', '合格(仮)' if not bad else '惜しい' if a['z'] >= 2 and len(bad) == 1 else '不合格', '| 落ちた条件', bad)
print('--- 並べるだけ')
for h, m in ((11, 15), (11, 30), (12, 0), (12, 15), (12, 45)): k = dt.datetime(2000, 1, 2, h, m) - dt.timedelta(hours=4); print('  %d:%02d(4 時間前から上げた日)' % (h, m), f([x for x in table(h, m, (k.hour, k.minute)) if x[1] != 'seen' and x[2]]))
print('  曜日', ' '.join('%s %s' % ('月火水木金'[w], f([x for x in UP if x[0].weekday() == w])) for w in range(5))); print('  年ごと', ' '.join('%d:%s' % (y, (lambda S: '%d' % len(S) if COUNT else '%.0f(%d)' % (100 * np.mean([x[3] for x in S]), len(S)) if S else '-')([x for x in UP if x[0].year == y])) for y in range(2003, 2027)))
