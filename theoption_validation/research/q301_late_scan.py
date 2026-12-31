#!/usr/bin/env python3
"""Q301: ザオプションの 15 分・1 時間の商品を「判定の 5〜55 分前に買う」形の総当たり(16 通貨 × 5 分きざみ × 時計 3 × 条件 17)。登録文面(ideas.csv の Q301)どおり、計算は 1 回。値・条件・時計・線は q241_fd_scan.py と同じ関数を使う。
買う時刻から判定まで = 5 分(短期の商品が無い 9 通貨だけ)・10 分(16 通貨)、と、次の正時まで 20・25・35・40・50・55 分(16 通貨)。判定が正時なら 1 時間の商品(1.90 倍)、ほかは 15 分の商品(1.85 倍、GBPAUD 1.80 倍)。
使い方: python3 -I -B q301_late_scan.py <7 通貨の npz> <18 通貨の npz,…> <to_live.py のある場所> <出力フォルダー> [--count]"""
import sys, os, json, collections
from concurrent.futures import ProcessPoolExecutor
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, q241_fd_scan as Q
FD = ('USDJPY', 'EURJPY', 'GBPJPY', 'AUDJPY', 'NZDJPY', 'EURUSD', 'AUDUSD'); NO = ('CADJPY', 'CHFJPY', 'EURAUD', 'EURGBP', 'GBPAUD', 'GBPUSD', 'NZDUSD', 'USDCAD', 'USDCHF'); LATE9 = ('EURAUD', 'GBPAUD', 'NZDJPY', 'NZDUSD'); LEN = (5, 10, 20, 25, 35, 40, 50, 55); SYN = {'CHFJPY': ('USDJPY', 'USDCHF'), 'GBPAUD': ('GBPUSD', 'AUDUSD')}; NS = Q.NS
hour = lambda s, L: (5 * (s % 12) + L) % 60 == 0
def be(p, s, L): return 1 / 1.90 if hour(s, L) else 1 / 1.80 if p == 'GBPAUD' else 1 / 1.85
class Px:
    def __init__(s, F, p):
        if p in SYN:
            a, b = (Px(F, q) for q in SYN[p]); ok = (a.v > 0) & (b.v > 0); s.v = np.where(ok, np.rint(a.v / np.where(ok, b.v, 1) * 200000), -1).astype(np.int64); s.wide = a.wide | b.wide
        else: x = Q.Px(next(f for f in F if p + '_o' in np.load(f).files), p); s.v, s.wide = x.v, x.wide
def one(a):
    F, p, SL, count = a; X = Px(F, p); res = {}; c0, c3 = (Q.CUT - Q.D(2012, 1, 1)).days, (Q.CUT3 - Q.D(2012, 1, 1)).days
    for ck, (T, S, W, UD, G) in SL.items():
        m0 = T % 1440; sale = ~((p in LATE9) & (m0 >= 1380)); e, C = Q.conditions(X.v, T, S, W, G, ck == 'JST'); H = [UD < c0, UD >= c0, UD >= c3]
        for L in LEN:
            if L == 5 and p in FD: continue
            use = sale & ((m0 >= 1380) | (m0 + L <= 1200)) & ((L <= 10) | ((T + L) % 60 == 0)); x = X.v[T + L]; ok = use & (e >= 0) & (x >= 0) & ~X.wide[T] & ~X.wide[T + L]; up, dn = ok & (x - e >= 2), ok & (x - e <= -2)
            for k, m in enumerate(C):
                n = [np.bincount(S[ok & m & h], minlength=NS) for h in H]; hit = np.flatnonzero((n[0] >= 300) & (n[1] >= 250))
                for dr, wn in (('上', up), ('下', dn)):
                    w = n if count else [np.bincount(S[wn & m & h], minlength=NS) for h in H]
                    for s in hit: res[(p, ck, int(s), L, k, dr)] = tuple(int(q[s]) for i in range(3) for q in (w[i], n[i]))
    return p, res
def known(k, off):
    """前から分かっている動きに重なるか。off = その時計の時刻を日本時間に直す足し分の候補(分。夏と冬)"""
    p, ck, s, L, c, dr = k; r = set()
    for o in off[ck]:
        a = (5 * s + o) % 1440; b = a + L; hit = lambda x, y: a < y and b > x
        if hit(580, 615): r.add('仲値')
        if hit(530, 545): r.add('シドニー')
        if hit(895, 905): r.add('15:00')
        if p.endswith('JPY') and dr == '上' and (a >= 1260 or a < 360): r.add('夜の円')
        if p in ('EURAUD', 'GBPAUD') and dr == '下' and a < 540: r.add('朝の豪ドル')
    if ck == 'ロンドン' and 5 * s < 980 and 5 * s + L > 945: r.add('ロンドンの値決め')
    elif ck != 'ロンドン' and any((5 * s + o) % 1440 < x + 20 and (5 * s + o) % 1440 + L > x - 15 for o in off[ck] for x in (0, 60, 1440)): r.add('ロンドンの値決め')
    return r
OFF = {'JST': (0,), 'ロンドン': (540, 480), 'NY': (840, 780)}
hm = Q.hm; z = Q.z; pc = Q.pc
def report(res):
    O = []; pr = O.append; pr('数えたセル %d(判定が正時 %d)' % (len(res), sum(hour(k[2], k[3]) for k in res))); B = lambda k, a: be(k[0], k[2], k[3]) + a
    f1 = [k for k, r in res.items() if r[0] / r[1] >= B(k, .03) and z(r[0], r[1]) >= 4.5]; f2 = [k for k in f1 if res[k][2] / res[k][3] >= B(k, .03) and z(res[k][2], res[k][3]) >= 3.5 and res[k][5] and res[k][4] / res[k][5] >= B(k, .01)]
    t1 = [k for k, r in res.items() if r[1] >= 1500 and r[0] / r[1] >= B(k, .015) and z(r[0], r[1]) >= 5]; t2 = [k for k in t1 if res[k][2] / res[k][3] >= B(k, .015) and z(res[k][2], res[k][3]) >= 4]
    def nb(k):
        o = []
        for ds in (-2, -1, 0, 1, 2):
            for L in LEN:
                if (ds, L) == (0, k[3]) or abs(5 * ds + L - k[3]) > 5: continue
                q = (k[0], k[1], (k[2] + ds) % NS, L) + k[4:]
                if q in res: o.append((q, res[q]))
        return o, sum(x[0] / x[1] >= B(q, 0) and x[2] / x[3] >= B(q, 0) for q, x in o)
    def line(k): r = res[k]; o, g = nb(k); return '%s %s→%s %s %s → %s(分岐 %.2f) | %.1f%%(%d) → %.1f%%(%d) 直近3年 %.1f%%(%d) | %s(隣 %d のうち %d)| %s' % (k[1], hm(k[2]), hm((k[2] + k[3] // 5) % NS), k[0], Q.CN[k[4]], k[5], 100 * B(k, 0), pc(r[0], r[1]), r[1], pc(r[2], r[3]), r[3], pc(r[4], r[5]), r[5], '台地' if g else '孤立', len(o), g, '・'.join(sorted(known(k, OFF))) or '★新しい')
    key = lambda k: (k[1], k[2], k[0], k[3], k[4]); new = lambda S: [k for k in S if not known(k, OFF)]
    pr('見つける期間を通過 %d(新しい %d)、答え合わせも通過 %d(新しい %d、うち台地 %d)/ 薄い段 %d → %d(新しい %d)' % (len(f1), len(new(f1)), len(f2), len(new(f2)), sum(nb(k)[1] > 0 for k in new(f2)), len(t1), len(t2), len(new(t2))))
    for nm, S in (('既知', [k for k in f1 if known(k, OFF)]), ('新しい', new(f1))): pr('   見つける期間を通ったもの(%s)の答え合わせの余りの平均 %+.1fpt' % (nm, 100 * np.mean([res[k][2] / res[k][3] - B(k, 0) for k in S]) if S else float('nan')))
    pr('== 答え合わせも通過 = 新しい'); [pr('  ' + line(k)) for k in sorted(new(f2), key=key)]; pr('== 答え合わせも通過 = 既知の内訳 ' + str(collections.Counter('・'.join(sorted(known(k, OFF))) for k in f2 if known(k, OFF)).most_common())); [pr('  ' + line(k)) for k in sorted(set(f2) - set(new(f2)), key=key)]
    pr('== 薄い段(両方通過、上と重ならない、新しい)'); [pr('  ' + line(k)) for k in sorted(set(new(t2)) - set(f2), key=key)]
    near = [k for k in new(f1) if k not in f2 and res[k][2] / res[k][3] >= B(k, .015) and z(res[k][2], res[k][3]) >= 2.5]; pr('== 惜しい(答え合わせ 分岐 + 1.5pt 以上・z 2.5 以上、新しい) %d' % len(near)); [pr('  ' + line(k)) for k in sorted(near, key=key)[:60]]
    return '\n'.join(O), f2, t2
if __name__ == '__main__':
    F, ops, out = [sys.argv[1]] + sys.argv[2].split(','), sys.argv[3], sys.argv[4]; count = '--count' in sys.argv; sys.path.insert(0, ops); import to_live; SL = {ck: Q.slots(tz, to_live.is_gotobi) for ck, tz in Q.CLK}; res = {}
    with ProcessPoolExecutor(3) as ex:
        for p, r in ex.map(one, [(F, p, SL, count) for p in FD + NO]): res.update(r); print(p, 'セル', len(r), flush=True)
    if count: n = collections.Counter((k[3], hour(k[2], k[3])) for k in res); print('全部のセル %d' % len(res), {('%d 分%s' % (a, '・正時' if b else '')): v for (a, b), v in sorted(n.items())}, '既知に重なるセル %d' % sum(bool(known(k, OFF)) for k in res)); sys.exit()
    t, f2, t2 = report(res); print(t); os.makedirs(out, exist_ok=True); open(os.path.join(out, 'q301_out.txt'), 'w', encoding='utf-8').write(t + '\n'); json.dump({'|'.join(map(str, k)): v for k, v in res.items()}, open(os.path.join(out, 'q301_cells.json'), 'w')); json.dump(dict(passed=[list(k) for k in f2], thin=[list(k) for k in t2]), open(os.path.join(out, 'q301_passed.json'), 'w'), ensure_ascii=False)
