#!/usr/bin/env python3
"""Q239・Q240 の約定の確かめ: Deriv の公開のティック(直近 1 年のゴトー日)で、買う時刻を定刻から前後に動かし、買った時から N 秒後に判定した時の勝率を数える。15・30 秒の商品は記録だけ。
値の決まり: 時刻 t の値 = t 以前の最後のティック(秒まで)。条件(9:30 から上げ・前日の株高)は Q239 と同じ FXCM の値で決める。勝ち = 最小の桁で 1 つ以上動いた時だけ。
使い方: python3 -I -B q239_ticks.py <7 通貨の npz> <gspc_daily.json> <to_live.py のある場所> <ティックのフォルダー>"""
import sys, os, json, bisect, collections, datetime as dt
sys.dont_write_bytecode = True
import numpy as np
sys.path.insert(0, sys.argv[3]); import to_live as L
D = dt.date; U = dt.timezone.utc; Z = np.load(sys.argv[1]); T0 = int(Z['t0']); P3 = ('USDJPY', 'EURJPY', 'GBPJPY'); P4 = P3 + ('AUDJPY',); END = D(2026, 12, 21); V = {}
for p in P4:
    o, c = Z[p + '_o'].astype(np.int64), Z[p + '_c'].astype(np.int64); has = o >= 0; idx = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, idx, -10**9)); prev = np.r_[-10**9, last[:-1]]; v = np.where(has, o, -1); m = ~has & (idx - prev <= 10); v[m] = c[prev[m]]; V[p] = v
j = json.load(open(sys.argv[2]))['chart']['result'][0]; spx = {dt.datetime.fromtimestamp(t, U).date(): c for t, c in zip(j['timestamp'], j['indicators']['quote'][0]['close']) if c}; sd = sorted(spx)
def spx_up(d): i = bisect.bisect_left(sd, d); return spx[sd[i - 1]] > spx[sd[i - 2]]
K = {}; nbad = 0
for p in P4:
    for l in open(os.path.join(sys.argv[4], 'frx' + p + '.jsonl')):
        o = json.loads(l); d = dt.datetime.fromtimestamp(o['a'], U).date()
        if len(o['times']) < 200: nbad += 1; continue
        K[(p, d)] = (o['times'], [round(float(x) * 1000) for x in o['prices']])
def at(p, d, sec):
    """sec = 0:00 UTC からの秒。t 以前の最後のティック(20 秒より古ければ無し)"""
    q = K.get((p, d))
    if not q: return None
    t = int(dt.datetime(d.year, d.month, d.day, tzinfo=U).timestamp()) + sec; i = bisect.bisect_right(q[0], t) - 1; return None if i < 0 or t - q[0][i] > 20 else q[1][i]
B = 55 * 60; Q = 49 * 60; days = sorted({d for _, d in K if d <= END and L.is_gotobi(d)}); print('ゴトー日', len(days), days[0], '〜', days[-1], '| 足りない窓', nbad)
def pay(p, n): return {15: 2.05 if p == 'USDJPY' else 2.0, 30: 2.0 if p == 'USDJPY' else 1.95, 60: 1.95 if p == 'USDJPY' else 1.9}.get(n, 1.9)
def cond(p, d):
    i = int(dt.datetime(d.year, d.month, d.day, tzinfo=U).timestamp()) // 60 - T0; a, b = V[p][i + 30], V[p][i + 55]; return None if a < 0 or b < 0 else int(b - a >= 2) + int(spx_up(d))
def line(S):
    n = len(S); w = sum(x[0] for x in S); ex = 100 * sum(x[0] - x[1] for x in S) / n; return '%.1f%%(%d/%d)%+.1f' % (100 * w / n, w, n, ex), ex
print('== Q239 仲値の直後の下(3 通貨、条件 1 つ以上)。+ の数字は 分岐との差(pt)'); C = {(p, d): cond(p, d) for p in P4 for d in days}; OFF = (-10, -8, -5, -3, -1, 0, 1, 3, 5, 10); res = {}
for n in (15, 30, 60, 180, 300, 'cur'):
    r = []
    for o in OFF:
        S = []
        for p in P3:
            for d in days:
                if not C[(p, d)]: continue
                e, x = at(p, d, B + o), at(p, d, 65 * 60 if n == 'cur' else B + o + n)
                if e is not None and x is not None: S.append((int(e - x >= 1), 1 / 1.85 if n == 'cur' else 1 / pay(p, n)))
        t, ex = line(S); r.append('%+d秒 %s' % (o, t)); res[(n, o)] = ex
    print('  %-14s ' % ('今の脚(10:05)' if n == 'cur' else '%d 秒後' % n) + ' | '.join(r))
for n in (60, 180, 300): print('   %d 分: −10・−5・−3 秒のどれも 分岐 + 1pt 以上 → %s' % (n // 60, all(res[(n, o)] >= 1 for o in (-10, -5, -3))))
print('  -- 通貨ごと(−5 秒)'); 
for p in P4: print('   ', p, ' | '.join('%s %s' % ('今' if n == 'cur' else n, line([(int(e - x >= 1), 1 / 1.85 if n == 'cur' else 1 / pay(p, n)) for d in days if C[(p, d)] for e, x in [(at(p, d, B - 5), at(p, d, 65 * 60 if n == 'cur' else B - 5 + n))] if e is not None and x is not None])[0]) for n in (15, 30, 60, 180, 300, 'cur')))
print('  -- 条件なしの全部のゴトー日(3 通貨、−5 秒)', ' | '.join('%s %s' % ('今' if n == 'cur' else n, line([(int(e - x >= 1), 1 / 1.85 if n == 'cur' else 1 / pay(p, n)) for p in P3 for d in days for e, x in [(at(p, d, B - 5), at(p, d, 65 * 60 if n == 'cur' else B - 5 + n))] if e is not None and x is not None])[0]) for n in (15, 30, 60, 180, 300, 'cur')))
m = {o: np.mean([at(p, d, B) - at(p, d, B + o) for p in P3 for d in days if C[(p, d)] and at(p, d, B) is not None and at(p, d, B + o) is not None]) for o in (-60, -30, -10, -5, 5, 10, 15, 30, 60, 120, 180, 300, 600)}; print('  -- 9:55:00 からの下げの平均(0.001 円)', ' '.join('%+d秒 %.1f' % (o, x) for o, x in m.items()))
print('== Q240 仲値の直前の上(3 通貨、条件なし、9:49 → 5 分)')
for n, b0 in ((300, Q), (180, 51 * 60), (60, 53 * 60)): print('  %d 分 ' % (n // 60) + ' | '.join('%+d秒 %s' % (o, line([(int(x - e >= 1), 1 / pay(p, n)) for p in P3 for d in days for e, x in [(at(p, d, b0 + o), at(p, d, b0 + o + n))] if e is not None and x is not None])[0]) for o in (-3, 0, 1, 3, 10)))
