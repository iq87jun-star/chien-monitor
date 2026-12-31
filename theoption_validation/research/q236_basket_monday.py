#!/usr/bin/env python3
"""Q236: 月曜 10:00 JST の豪ドルを、Deriv の通貨バスケット(WLDAUD)の上で買う。登録文面(ideas.csv の Q236)どおり。
使い方: python3 -I -B q236_basket_monday.py <q236_build_usd5.py の npz> [倍率(ふつう 1.818)]"""
import os, sys; sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, datetime as dt, collections
from q236_basket_prices import *
X = Prices(sys.argv[1]); D = dt.date; A, B = D(2012, 1, 2), D(2026, 12, 21); PAY = float(sys.argv[2]) if len(sys.argv) > 2 else 1.818; BE = 100 / PAY; LINE = BE + 3
days = [A + dt.timedelta(days=k) for k in range((B - A).days + 1)]; ok_day = lambda d: (d.month, d.day) not in ((12, 25), (1, 1))
def leg(v, wd, hh, mm, dur, sign=1):
    """wd = UTC の曜日の集まり。{日: 勝ち 1/0}"""
    o = {}
    for d in days:
        if d.weekday() not in wd or not ok_day(d): continue
        i = X.i(d, hh, mm); j = i + dur
        if X.wide[i] or X.wide[j]: continue
        x = v[j] - v[i]
        if np.isnan(x): continue
        o[d] = int(sign * x > EPS)
    return o
def show(name, o):
    a = [w for d, w in o.items() if d.year < 2020]; b = [w for d, w in o.items() if d.year >= 2020]; c = [w for d, w in o.items() if d >= D(2023, 12, 22)]; f = lambda v: '%5.1f%%(%d/%d)' % (100 * np.mean(v), sum(v), len(v)) if v else '-'
    print('  %-34s 全 %s z %.2f | 〜2019 %s | 2020〜 %s | 直近3年 %s' % (name, f(a + b), z(sum(a + b), len(a + b)), f(a), f(b), f(c))); return a, b, c
W = X.bask; print('分岐 %.1f%%、合格線 %.1f%%(倍率 %.3f)' % (BE, LINE, PAY))
print('== 主と隣(月曜 10:00 JST、WLDAUD 上)'); M = {n: leg(W['WLDAUD'], {0}, 1, 0, n) for n in (30, 60, 90, 120, 180, 240, 360)}; S = {n: show('%d 分' % n, M[n]) for n in M}
print('== 1 分遅れ・火〜金'); late = leg(W['WLDAUD'], {0}, 1, 1, 120); SL = show('10:01 → 12:01', late); tf = leg(W['WLDAUD'], {1, 2, 3, 4}, 1, 0, 120); ST = show('火〜金 10:00 の 120 分', tf)
au = leg(X.cur['AUD'], {0}, 1, 0, 120); show('AUDUSD 120 分', au); both = [d for d in M[120] if d in au]; r1 = 100 * np.mean([M[120][d] for d in both]); r2 = 100 * np.mean([au[d] for d in both])
yr = collections.OrderedDict()
for d, w in M[120].items(): yr.setdefault(d.year, []).append(w)
print('== 年ごと(120 分)', ' '.join('%d %.0f%%(%d)' % (y, 100 * np.mean(v), len(v)) for y, v in yr.items())); ny = sum(100 * np.mean(v) >= BE for v in yr.values())
a, b, c = S[120]; r = lambda v: 100 * np.mean(v); al = a + b
print('== 判定'); print(' (a) %.1f / %.1f(線 %.1f)、z %.2f → %s' % (r(a), r(b), LINE, z(sum(al), len(al)), r(a) >= LINE and r(b) >= LINE and z(sum(al), len(al)) >= 2.5))
print(' (b) 隣', {n: ('%.1f/%.1f' % (r(S[n][0]), r(S[n][1])), r(S[n][0]) >= LINE - 2 and r(S[n][1]) >= LINE - 2) for n in (60, 90, 180)}); print(' (c) 分岐以上の年 %d / %d → %s' % (ny, len(yr), ny >= 10)); print(' (d) 直近 3 年 %.1f → %s' % (r(c), r(c) >= LINE - 2))
rt = r(list(tf.values())); print(' (e) 月曜 %.1f − 火〜金 %.1f = %.1f → %s' % (r(al), rt, r(al) - rt, r(al) - rt >= 5)); print(' (f) 1 分遅れ %.1f / %.1f → %s' % (r(SL[0]), r(SL[1]), r(SL[0]) >= LINE - 1 and r(SL[1]) >= LINE - 1)); print(' (g) 同じ月曜 %d 回: バスケット %.1f / AUDUSD %.1f → %s' % (len(both), r1, r2, r1 > r2))
print('== 並べるだけ'); 
for k, s in (('WLDUSD', -1), ('WLDEUR', 1), ('WLDGBP', 1)): show('%s %s 120 分' % (k, '下' if s < 0 else '上'), leg(W[k], {0}, 1, 0, 120, s))
for n in (60, 180): show('WLDUSD 下 %d 分' % n, leg(W['WLDUSD'], {0}, 1, 0, n, -1))
for k in ('EUR', 'GBP', 'CAD', 'JPY'): show('AUD%s 上 120 分' % k, leg(X.cur['AUD'] - X.cur[k], {0}, 1, 0, 120))
