#!/usr/bin/env python3
"""Q242・Q245・Q244 の約定の確かめ: Deriv の公開のティック(直近 1 年、条件に当たった回だけ)で、買う時刻を遅らせ、買った時から N 秒後に判定した時の勝率を数える。登録した遅れは 1・3・5・10 秒。ほかの遅れと 15・30 秒の商品は記録だけ。
値の決まり: 時刻 t の値 = t 以前の最後のティック(20 秒より古ければ数えない)。条件(動きの向きと大きさ)は登録どおり FXCM の値で決める。勝ち = 最小の桁で 1 つ以上動いた時だけ。NZDJPY は Deriv に足りる記録が無いので入らない。
使い方: python3 -I -B q242_ticks.py <fd7.npz> <ldn のフォルダー> <ny のフォルダー>"""
import sys, os, json, bisect, collections, datetime as dt
sys.dont_write_bytecode = True
A = sys.argv[:]; src = open(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), 'q245_window_end.py'), encoding='utf-8').read(); src = src[:src.index("def st(S, be=BE):")].replace("[load(f) for f in sys.argv[2].split(',')]; P18 = tuple(sorted(p for p in X if p not in P7)); assert len(P18) == 18", "P18 = ()")
sys.argv = ['x', A[1]]; exec(compile(src, 'defs', 'exec')); P6 = [p for p in P7 if p != 'NZDJPY']; S0 = D(2025, 12, 31); base = lambda m: int(E0.timestamp()) + 60 * m
def ticks(fold):
    K = {}
    for p in P6:
        f = os.path.join(fold, 'frx' + p + '.jsonl')
        if not os.path.exists(f): continue
        k = 1000 if p.endswith('JPY') else 100000
        for l in open(f):
            o = json.loads(l)
            if len(o['times']) >= 200: K[(p, o['a'] + 915)] = (o['times'], [round(float(x) * k) for x in o['prices']])
    return K
def at(K, p, b, sec):
    q = K.get((p, b))
    if not q: return None
    t = b + sec; i = bisect.bisect_right(q[0], t) - 1; return None if i < 0 or t - q[0][i] > 20 else q[1][i]
pay = lambda p, n: {15: 2.05 if p == 'USDJPY' else 2.0, 30: 2.0 if p == 'USDJPY' else 1.95, 60: 1.95 if p == 'USDJPY' else 1.9}.get(n, 1.9)
def f(S):
    if not S: return '-'
    n = len(S); w = sum(x[0] for x in S); return '%.1f%%(%d/%d)%+.1f' % (100 * w / n, w, n, 100 * sum(x[0] - x[1] for x in S) / n)
OFF = (0, 1, 3, 5, 10, 20, 30, 45, 60)
def table(nm, K, DS, back, start):
    """start = 窓の基準(b)から定刻までの秒(16:02 は 120)"""
    T = dict(DS); R = []; miss = 0
    for p in P6:
        v, _ = X[p]
        for t in trades(p, DS, back, 5):
            if not t[3] or t[0] < S0: continue
            i = T[t[0]]; b = base(i) - start
            if (p, b) not in K: miss += 1; continue
            R.append((p, b, 1 if v[i] - v[i - back] >= 2 else -1, t[1]))
    print('== %s: 数えた回 %d、ティックの無い回 %d' % (nm, len(R), miss))
    if not R: return
    for n in (15, 30, 60, 180, 300):
        o = []
        for q in OFF:
            S = []
            for p, b, g, w in R:
                e, x = at(K, p, b, start + q), at(K, p, b, start + q + n)
                if e is not None and x is not None: S.append((int(-g * (x - e) >= 1), 1 / pay(p, n)))
            o.append('+%d秒 %s' % (q, f(S)))
        print('  %3d 秒後 ' % n + ' | '.join(o))
    e = [(at(K, p, b, start), at(K, p, b, start + 300), g, w) for p, b, g, w in R]; e = [(int(-g * (y - x) >= 1), w) for x, y, g, w in e if x is not None and y is not None]; print('  5 分・定刻の、FXCM の足での勝ち負けとの一致 %.1f%%(%d)' % (100 * sum(a == b for a, b in e) / len(e), len(e)))
    r = [(int(-(1 if at(K, p, b, start) > at(K, p, b, start - 60 * back) else -1) * (at(K, p, b, start + 300) - at(K, p, b, start)) >= 1), 1 / 1.9) for p, b, g, w in R if None not in (at(K, p, b, start), at(K, p, b, start - 60 * back), at(K, p, b, start + 300)) and at(K, p, b, start) != at(K, p, b, start - 60 * back)]; print('  向きもティックで決めた時(5 分・定刻) %s' % f(r))
    for nm2, k in (('進む向き', 1),): print('  定刻からの平均の戻り(bp。+ = 逆へ戻る) ' + ' '.join('%+d秒 %.2f' % (q, np.mean([-g * (at(K, p, b, start + q) - at(K, p, b, start)) / at(K, p, b, start) * 1e4 for p, b, g, w in R if at(K, p, b, start + q) is not None and at(K, p, b, start) is not None])) for q in (-120, -60, -30, -10, 5, 10, 20, 30, 45, 60, 90, 120, 180, 240, 300, 420)))
    for p in P6: print('    %s 5 分・+3 秒 %s | 1 分・+3 秒 %s' % (p, *[f([(int(-g * (x - e) >= 1), 1 / pay(p, n)) for q, b, g, w in R if q == p for e, x in [(at(K, p, b, start + 3), at(K, p, b, start + 3 + n))] if e is not None and x is not None]) for n in (300, 60)]))
if os.path.isdir(A[2]):
    K = ticks(A[2]); table('Q242(M2)ロンドン 16:00', K, days('Europe/London', 16, 0), 15, 0); table('Q245 ロンドン 16:02', K, days('Europe/London', 16, 2), 17, 120)
if os.path.isdir(A[3]): K = ticks(A[3]); table('Q244(M2)NY 15:00', K, days('America/New_York', 15, 0), 5, 0)
