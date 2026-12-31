#!/usr/bin/env python3
"""Q299 の登録した確かめ(合格した後の (1)): 月末のロンドン 16:02 に直前の動きの逆を 15 分の商品で買う形を、公開のティックで、0・+3・+5・+10・+30 秒遅く買った時の勝率に直す。日・向き・大きさは Q299 と同じ(1 分の表)。判定は 16:05:00 と 16:10:00 のまま動かさない。
使い方: python3 -I -B q299_ticks.py <7 通貨の npz> <18 通貨の npz,…> <data/q224_london60_days.csv> <q264_fetch_ticks.py の窓の置き場> <Deriv のティックの置き場(tick_fetch2.py の jsonl)>
値 = その時刻か直前の最後のティック。HistData は買値 + 売値で 30 秒、Deriv は 5 秒より古ければ数えない。買った向きに 0.1 pip 以上動いた時だけ勝ち"""
import sys, os
sys.dont_write_bytecode = True
A = sys.argv[:]; F0 = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'q299_month_end_long.py'); src = open(F0, encoding='utf-8').read(); sys.argv = ['x', A[1], A[2], A[3]]; exec(compile(src[:src.index("if '--count' in sys.argv")], F0, 'exec'))
import json
HW, DW = A[4], A[5]; OFF = (0, 3, 5, 10, 30); END = (('16:05', 180), ('16:10', 480)); Y0 = D(2021, 1, 1); FX = dict(DS); DV = collections.defaultdict(list)
for p in NIGHT:
    f = os.path.join(DW, 'frx%s.jsonl' % p)
    for l in open(f) if os.path.exists(f) else ():
        o = json.loads(l)
        if o['times']: DV[p].append((np.array(o['times']), [round(float(x) * (1000 if p.endswith('JPY') else 100000)) for x in o['prices']]))
def deriv(p, e):
    for t, q in DV[p]:
        if t[0] <= e - 15 and t[-1] >= e + 480: return lambda s, t=t, q=q: (lambda i: q[i] if i >= 0 and s - t[i] <= 5 else None)(int(np.searchsorted(t, s, 'right')) - 1)
def hist(p, d, H={}):
    f = os.path.join(HW, '%s_%s.npz' % (p, d.strftime('%Y%m')))
    if f not in H:
        try: z = np.load(f); H[f] = (z['t'], z['b'].astype(np.int64) + z['a'])
        except FileNotFoundError: H[f] = None
    if H[f] is None: return None
    t, q = H[f]; return lambda s: (lambda i: int(q[i]) if i >= 0 and s * 1000 - t[i] <= 30000 else None)(int(np.searchsorted(t, s * 1000, 'right')) - 1)
W, miss, AG = [], collections.Counter(), collections.Counter()
for p in NIGHT:
    bars = {n: {x[0]: x[1] for x in T('A', p, end=n // 60 + 2) if me(x)} for _, n in END}
    for x in T('A', p):
        if not me(x) or x[0] < Y0: continue
        d, g, bad = x[0], x[3], x[4]; e = int((E0 + dt.timedelta(minutes=FX[d] + 2)).timestamp()); s, f, one = ('Deriv', deriv(p, e), 1) if deriv(p, e) else ('HistData', hist(p, d), 2)
        if not f: miss[p] += 1; continue
        r = {}
        for k in OFF:
            for nm, n in END: a, b = f(e + k), f(e + n); r[k, nm] = None if a is None or b is None else int(g * (b - a) >= one)
        for nm, n in END:
            if r[0, nm] is not None and d in bars[n]: AG['比べた ' + nm] += 1; AG['1 分の表と一致 ' + nm] += r[0, nm] == bars[n][d]
        W.append((p, d, bad, s, r))
print('2021 年からの月末の取引 %d 本のうち、ティックのある %d 本(%s)。無い: %s' % (len(W) + sum(miss.values()), len(W), ' '.join('%s %d' % x for x in sorted(collections.Counter(w[3] for w in W).items())), dict(miss))); print('  ', dict(AG))
def show(nm, S):
    print('%s: %d 本・%d 日' % (nm, len(S), len({w[1] for w in S}))); print('  買う時刻      ' + ' '.join('%12s' % ('+%d 秒' % k) for k in OFF))
    for e, _ in END: print('  判定 %s   ' % e + ' '.join('%5.1f%%(%3d)' % (100 * np.mean(v), len(v)) if v else '     —      ' for v in ([w[4][k, e] for w in S if w[4][k, e] is not None] for k in OFF)))
show('全部', W); show('本番と反対の回を外す', [w for w in W if not w[2]]); show('直近 3 年(2023-12-22〜)', [w for w in W if w[1] >= W36]); [show(p, [w for w in W if w[0] == p]) for p in NIGHT]
