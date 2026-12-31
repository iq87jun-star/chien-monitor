#!/usr/bin/env python3
"""あとから足した数え直し(登録の合否には使わない): ロンドン 16:00・16:02 と NY 15:00 の戻りの脚から、深夜の脚と反対向きに同時に持つ回(両建て)を外す。
深夜の脚(HIGH、判定 6:00 JST。火〜金 JST の建て): USDJPY・EURJPY・GBPJPY の 0・2・5 時は直前 4 時間に下げた日だけ、AUDJPY は 2 時だけ(同じ条件)。月末の 1 時間の脚は EURUSD・AUDUSD・USDJPY。
持っている間 = 建ての時刻(0・2・5 時ちょうど)から 6:00 まで。短期の脚の [t, t + 長さ] と少しでも重なり、向きが逆なら外す。
使い方: python3 -I -B q242_conflict.py <fd7.npz> <o1.npz,o2.npz> <gspc_daily.json> <出力 json>"""
import sys, json, collections, datetime as dt
sys.dont_write_bytecode = True
A = sys.argv[:]; src = open(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), 'q245_window_end.py'), encoding='utf-8').read(); src = src[:src.index("print('== Q245")]
sys.argv = ['x', A[1], A[2]]; exec(compile(src, 'defs', 'exec'))
mid = X; HOLD = 5; UTCm = lambda y: int((y - E0).total_seconds()) // 60
H = {'USDJPY': (0, 2, 5), 'EURJPY': (0, 2, 5), 'GBPJPY': (0, 2, 5), 'AUDJPY': (2,)}
def night_open(p, t):
    """分 t(UTC、2012-01-01 からの分)に短期の脚を建てる時、重なる深夜の HIGH があるか。JST の 0・2・5 時の建て、火〜金。"""
    if p not in H: return False
    now = E0 + dt.timedelta(minutes=int(t)); j = now.astimezone(JST); day = j.date() if j.hour < 12 else j.date() + DAY   # 深夜の脚の JST の日付
    if day.weekday() not in (1, 2, 3, 4): return False
    v, _ = mid[p]
    for h in H[p]:
        e = UTCm(dt.datetime(day.year, day.month, day.day, h, tzinfo=JST)); x = UTCm(dt.datetime(day.year, day.month, day.day, 6, tzinfo=JST))
        if e < t + HOLD and x > t:   # 重なる
            a, b = v[e - 240], v[e]
            if a < 0 or b < 0 or b < a: return True   # 値が無い時は「持っているかもしれない」として外す側に倒す
    return False
_j = json.load(open(A[3]))['chart']['result'][0]; G = {dt.datetime.fromtimestamp(t, U).date().isoformat(): c for t, c in zip(_j['timestamp'], _j['indicators']['quote'][0]['close']) if c}; GK = sorted(G)
def me_conflict(p, d, t, direction):
    """月末(ロンドンの最終の平日)の 1 時間の脚。直前の脚は 16:00 ちょうどに満期(重ならない)。直後の脚は 16:00 → 17:00、S&P の月間上昇 2.5% 超の月だけ: EURUSD・AUDUSD LOW、USDJPY HIGH。"""
    if p not in ('EURUSD', 'AUDUSD', 'USDJPY'): return False
    n = d + DAY
    while n.weekday() >= 5: n += DAY
    if n.month == d.month: return False
    if (E0 + dt.timedelta(minutes=int(t))).astimezone(ZoneInfo('Europe/London')).hour != 16: return False
    prev = [k for k in GK if k < d.isoformat()]; m0 = [k for k in GK if k < d.replace(day=1).isoformat()]
    if not prev or not m0: return False
    mtd = 100 * (G[prev[-1]] / G[m0[-1]] - 1); pos = 'HIGH' if p == 'USDJPY' else 'LOW'
    return mtd > 2.5 and pos != direction
def rows(tz, h, m, back, start, hold):
    DS = days(tz, h, m); T = dict(DS); r = []
    for p in P7:
        v, _ = mid[p]
        for t in trades(p, DS, back, hold):
            if not t[3] or t[0] < start: continue
            i = T[t[0]]; g = 1 if v[i] - v[i - back] >= 2 else -1; di = 'LOW' if g > 0 else 'HIGH'
            nc = di == 'LOW' and night_open(p, i); mc = me_conflict(p, t[0], i, di); r.append((t[0], t[1], p, di, nc, mc))
    return r
out = {}
W = (('全部', lambda x: True), ('〜2020', lambda x: x[0] < CUT), ('2021〜', lambda x: x[0] >= CUT), ('3 年', lambda x: x[0] >= W36), ('24 か月', lambda x: x[0] >= W24), ('12 か月', lambda x: x[0] >= W12))
f = lambda S: '%.1f%%(%d)' % (100 * sum(x[1] for x in S) / len(S), len(S)) if S else '-'
for nm, a in (('Q242 ロンドン 16:00 5分', ('Europe/London', 16, 0, 15, A0, 5)), ('Q245 ロンドン 16:02 5分', ('Europe/London', 16, 2, 17, B0, 5)), ('Q244 NY 15:00 5分', ('America/New_York', 15, 0, 5, A0, 5)),
              ('Q245 ロンドン 16:02 3分', ('Europe/London', 16, 2, 17, B0, 3)), ('Q245 ロンドン 16:02 1分', ('Europe/London', 16, 2, 17, B0, 1)), ('Q244 NY 15:00 1分', ('America/New_York', 15, 0, 5, A0, 1))):
    HOLD = a[5]; R = rows(*a); keep = [x for x in R if not (x[4] or x[5])]; drop = [x for x in R if x[4] or x[5]]
    print('== %s: 全部 %d 回、両建てになる %d 回(%.1f%%。深夜の脚 %d・月末 %d)' % (nm, len(R), len(drop), 100 * len(drop) / len(R), sum(x[4] for x in R), sum(x[5] for x in R)))
    for k, S in (('そのまま', R), ('外した後', keep), ('外した回', drop)): print('  %-8s ' % k + ' | '.join('%s %s' % (w, f([x for x in S if g(x)])) for w, g in W))
    z = st([(x[0], x[1]) for x in keep]); y = collections.defaultdict(lambda: [0, 0])
    for x in keep: y[x[0].year][0] += x[1]; y[x[0].year][1] += 1
    print('  外した後: 日で束ねた z %.2f、分岐以上の年 %d/%d、1 年あたり %d 回、日数 %d' % (z['z'], sum(a / b >= BE for a, b in y.values()), len(y), len(keep) / len(y), len({x[0] for x in keep})))
    for p in P7: print('    %s そのまま %s → 外した後 %s(3 年 %s)' % (p, f([x for x in R if x[2] == p]), f([x for x in keep if x[2] == p]), f([x for x in keep if x[2] == p and x[0] >= W36])))
    print('    買い(下げの後) %s ・ 売り(上げの後) %s' % (f([x for x in keep if x[3] == 'HIGH']), f([x for x in keep if x[3] == 'LOW'])))
    out[nm] = [[str(x[0]), x[1], .95 if HOLD == 1 and x[2] == 'USDJPY' else .9] for x in keep]
json.dump(out, open(A[4], 'w'), ensure_ascii=False)
