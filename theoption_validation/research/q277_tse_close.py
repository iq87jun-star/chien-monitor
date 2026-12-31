#!/usr/bin/env python3
"""Q277: 東証の引けが 15:00 → 15:30(大阪の日経先物の昼の引けが 15:15 → 15:45)へ動いた 2024-11-05 を境に、前の時刻にあった片寄りも 30 分うしろへ動いたか。登録の文(ideas.csv の Q277)どおり、計算は 1 回。
使い方: python3 -I -B q277_tse_close.py <7 通貨の npz> <EURGBP・EURCHF・EURAUD・EURNZD の入った npz> [--check]
--check = すでに見た数(Q241 の 15:00 のセル)だけを数えて、数え方が同じかを確かめる。表は q239_build_table.py の形"""
import sys, os, json, collections, datetime as dt
from zoneinfo import ZoneInfo
sys.dont_write_bytecode = True
import numpy as np
D = dt.date; DAY = dt.timedelta(days=1); HERE = os.path.dirname(os.path.abspath(__file__)); BER = ZoneInfo('Europe/Berlin'); CHG, A1 = D(2024, 11, 5), D(2026, 12, 30); X = {}
for f in sys.argv[1:3]:
    Z = np.load(f); T0 = int(Z['t0'])
    for p in sorted({k[:6] for k in Z.files if k.endswith('_o')}):
        o, c, w, s = Z[p + '_o'], Z[p + '_c'], Z[p + '_w'], Z[p + '_s']; has = o >= 0; i = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, i, -10**9)); prev = np.r_[-10**9, last[:-1]]; v = np.where(has, o, -1).astype(np.int64); m = ~has & (i - prev <= 10); v[m] = c[prev[m]]; X[p] = (v, w > 3 * float(np.median(w[(i % 60 == 0) & (s == 1)])), T0)
N = {D.fromisoformat(x[0]) for x in json.load(open(os.path.join(HERE, 'calendars', 'n225_daily.json')))}; WD = []; d = D(2012, 1, 2)
while d <= A1:
    if d.weekday() < 5 and (d.month, d.day) not in ((12, 24), (12, 25), (12, 31), (1, 1)): WD.append(d)
    d += DAY
opn = lambda d: d in N or d >= D(2026, 12, 22); summer = lambda d: dt.datetime(d.year, d.month, d.day, 12, tzinfo=BER).utcoffset() == dt.timedelta(hours=2)
def trades(ps, a, b, hm, hold, look=None, up=True, day=opn, buy=None):
    """[(日, 勝ち, 通貨)]。look 分前から上げた(up)/ 下げた → その逆を hold 分。look=None なら条件なしで buy の向き"""
    r = []
    for p in ps:
        v, wide, t0 = X[p]
        for d in WD:
            if not a <= d <= b or not day(d): continue
            i = (d - D(1970, 1, 1)).days * 1440 + hm[0] * 60 + hm[1] - 540 - t0; j = i + hold
            if not 0 <= i < j < len(v) or v[i] < 0 or v[j] < 0 or wide[i] or wide[j]: continue
            if look:
                if v[i - look] < 0: continue
                m = int(v[i] - v[i - look]); g = -1 if up else 1
                if not (m >= 2 if up else m <= -2): continue
            else: g = buy
            r.append((d, int(g * int(v[j] - v[i]) >= 2), p))
    return r
def st(S):
    if not S: return 0, 0, float('nan'), float('nan')
    by = collections.defaultdict(float)
    for d, w, _ in S: by[d] += w - .5
    q = sum(x * x for x in by.values()) ** .5; n, k = len(S), sum(x[1] for x in S); return k, n, 100 * k / n, sum(by.values()) / q if q else float('nan')
def show(nm, S): k, n, r, z = st(S); print('  %-46s %5.1f%% (%d/%d) z %.2f' % (nm, r, k, n, z)); return r, z
E2 = ('EURJPY', 'EURUSD'); P7 = ('USDJPY', 'EURJPY', 'GBPJPY', 'AUDJPY', 'NZDJPY', 'EURUSD', 'AUDUSD'); E4 = ('EURGBP', 'EURCHF', 'EURAUD', 'EURNZD'); every = lambda d: True; O0, O1 = D(2012, 1, 2), D(2024, 11, 4); F0 = D(2020, 1, 6)
if '--check' in sys.argv:
    for p, L in (('EURJPY', 5), ('EURUSD', 60), ('EURUSD', 5)): show('%s 15:00 直前 %d 分の上げ → 下 〜2019' % (p, L), trades((p,), O0, D(2019, 12, 31), (15, 0), 1, L, day=every)); show('   同 2020〜2026-12-21', trades((p,), D(2020, 1, 1), D(2026, 12, 21), (15, 0), 1, L, day=every)); show('   同 直近 3 年', trades((p,), D(2023, 12, 22), D(2026, 12, 21), (15, 0), 1, L, day=every))
    show('AUDJPY 15:15→15:30 2016〜2026-09', trades(('AUDJPY',), D(2016, 1, 1), D(2026, 9, 30), (15, 15), 15, buy=1, day=every)); sys.exit()
H = (CHG, D(2025, 11, 30)), (D(2025, 12, 1), A1)
print('== (甲) 15:30 に、直前 5 分に上げた EURJPY・EURUSD の下を 1 分'); S = trades(E2, CHG, A1, (15, 30), 1, 5); a, z = show('変わった後(2024-11-05〜)', S); h = [show('  %s〜%s' % x, [y for y in S if x[0] <= y[0] <= x[1]])[0] for x in H]; o, _ = show('変わる前(2020-01-06〜)', trades(E2, F0, O1, (15, 30), 1, 5)); e = [show('  ' + p, [y for y in S if y[2] == p])[0] for p in E2]
q = (a >= 55.63, z >= 2.5, min(h) >= 52.63, a - o >= 3, min(e) >= 52.63); print('  (a)%s (b)%s (c)%s (d)%s %+.1fpt (e)%s → %s' % (q[0], q[1], q[2], q[3], a - o, q[4], '合格(仮)' if all(q) else '惜しい' if q[0] and q[2] else '不合格'))
print('== (乙) 15:45 → 16:00 の AUDJPY の上'); S = trades(('AUDJPY',), CHG, A1, (15, 45), 15, buy=1, day=every); a, z = show('変わった後', S); h = [show('  %s〜%s' % x, [y for y in S if x[0] <= y[0] <= x[1]])[0] for x in H]; o, _ = show('変わる前(2016-01〜)', trades(('AUDJPY',), D(2016, 1, 4), O1, (15, 45), 15, buy=1, day=every))
q = (a >= 57.05, z >= 2.5, min(h) >= 54.05, a - o >= 3); print('  (a)%s (b)%s (c)%s (d)%s %+.1fpt → %s' % (*q, a - o, '合格(仮)' if all(q) else '惜しい' if a >= 55.5 and q[2] and q[3] else '不合格'))
print('== 並べるだけ (1) 15:00 の同じ形')
shut = lambda d: not opn(d)
for nm, ps in (('EURJPY・EURUSD', E2), ('ほかの 5 通貨', tuple(p for p in P7 if p not in E2)), ('EURGBP・EURCHF・EURAUD・EURNZD', E4)):
    show(nm + ' 前・立会日', trades(ps, O0, O1, (15, 0), 1, 5)); show('  前・東証が休みの平日', trades(ps, O0, O1, (15, 0), 1, 5, day=shut)); show('  前・立会日・夏', trades(ps, O0, O1, (15, 0), 1, 5, day=lambda d: opn(d) and summer(d))); show('  前・立会日・冬', trades(ps, O0, O1, (15, 0), 1, 5, day=lambda d: opn(d) and not summer(d))); show('  前・立会日・下げた後の上', trades(ps, O0, O1, (15, 0), 1, 5, up=False)); show('  後・立会日', trades(ps, CHG, A1, (15, 0), 1, 5)); show('  後・立会日・下げた後の上', trades(ps, CHG, A1, (15, 0), 1, 5, up=False))
for p in P7 + E4: show('%s 前・立会日' % p, trades((p,), O0, O1, (15, 0), 1, 5))
print('== 並べるだけ (2) 15:30')
for nm, ps in (('EURJPY・EURUSD', E2), ('ほかの 5 通貨', tuple(p for p in P7 if p not in E2)), ('EURGBP・EURCHF・EURAUD・EURNZD', E4)):
    for hold, look, up in ((1, 5, True), (1, 5, False), (3, 5, True), (5, 5, True), (1, 15, True), (1, 60, True)): show('%s %d 分・直前 %d 分の%s 後' % (nm, hold, look, '上げ → 下' if up else '下げ → 上'), trades(ps, CHG, A1, (15, 30), hold, look, up)); show('   同 前(2020〜)', trades(ps, F0, O1, (15, 30), hold, look, up))
print('== 並べるだけ (3) 1 分ごと(EURJPY・EURUSD、直前 5 分の上げ → 下を 1 分、立会日)')
for h0, m0 in [(14, m) for m in range(55, 60)] + [(15, m) for m in range(0, 6)] + [(15, m) for m in range(25, 36)]: x, y, w = (st(trades(E2, a, b, (h0, m0), 1, 5)) for a, b in ((O0, D(2019, 12, 30)), (F0, O1), (CHG, A1))); print('  %d:%02d  〜2019 %.1f%%(%d) 2020〜変わる前 %.1f%%(%d) 変わった後 %.1f%%(%d)' % (h0, m0, x[2], x[1], y[2], y[1], w[2], w[1]))
print('== 並べるだけ (4) 上を買う')
for hm, hold in (((15, 15), 15), ((15, 45), 1), ((15, 45), 3), ((15, 45), 5)):
    for nm, a, b in (('前(2016〜)', D(2016, 1, 4), O1), ('後', CHG, A1)): show('AUDJPY %d:%02d から %d 分 %s' % (*hm, hold, nm), trades(('AUDJPY',), a, b, hm, hold, buy=1, day=every))
for p in ('USDJPY', 'EURJPY', 'GBPJPY'):
    for hm in ((15, 15), (15, 45)):
        for nm, a, b in (('前(2016〜)', D(2016, 1, 4), O1), ('後', CHG, A1)): show('%s %d:%02d から 15 分 %s' % (p, *hm, nm), trades((p,), a, b, hm, 15, buy=1, day=every))
