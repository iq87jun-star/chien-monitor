#!/usr/bin/env python3
"""Q302: 2020 年より後に生まれた動きの総当たり。これまでの総当たり(Q163〜Q180・Q189・Q191・Q237・Q241・Q301)は「2012〜2019 年に出ていること」を入口にしていたので、その後に始まった動きは必ず落ちる作りだった。見つける期間を 2020〜2023 年、答え合わせを 2024 年からに替えて、同じ商品・時計・条件を 1 回だけ数える。登録文面(ideas.csv の Q302)どおり。
値・条件・時計は q241_fd_scan.py、通貨・買える時間は q301_late_scan.py と同じ関数を使う。
使い方: python3 -I -B q302_new_born.py <7 通貨の npz> <18 通貨の npz,…> <to_live.py のある場所> <出力フォルダー> [--count] [--null 種]"""
import sys, os, json, collections
from concurrent.futures import ProcessPoolExecutor
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, q241_fd_scan as Q, q301_late_scan as L1
FD, NO, LATE9, NS = L1.FD, L1.NO, L1.LATE9, Q.NS; hour = L1.hour
FDL = (1, 3, 5); FEL = (5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60)
D = Q.D; C0, C1, C2, C3 = [(d - D(2012, 1, 1)).days for d in (D(2020, 1, 1), D(2024, 1, 1), D(2025, 12, 22), D(2026, 12, 22))]
def be(p, s, L, k): return (1 / 1.95 if p == 'USDJPY' and L == 1 else 1 / 1.90) if k == 'FD' else L1.be(p, s, L)
def one(a):
    F, p, SL, count, seed = a; X = L1.Px(F, p); res = {}; v = X.v
    for ck, (T, S, W, UD, G) in SL.items():
        m0 = T % 1440; e, C = Q.conditions(v, T, S, W, G, ck == 'JST'); H = [(UD >= C0) & (UD < C1), (UD >= C1) & (UD < C3), (UD >= C2) & (UD < C3), UD < C0]
        flip = np.random.default_rng(seed).choice([-1, 1], size=C3 + 5)[UD] if seed is not None else 1
        for kd, LL in (('FD', FDL if p in FD else ()), ('FE', FEL)):
            for L in LL:
                if kd == 'FD': use = ~((p == 'NZDJPY') & (m0 > 1070) & (m0 < 1380))
                elif L == 5 and p in FD: continue
                else: use = ~((p in LATE9) & (m0 >= 1380)) & ((m0 >= 1380) | (m0 + L <= 1200)) & ((L <= 15) | ((T + L) % 60 == 0))
                x = v[T + L]; ok = use & (e >= 0) & (x >= 0) & ~X.wide[T] & ~X.wide[T + L]; mv = (x - e) * flip; up, dn = ok & (mv >= 2), ok & (mv <= -2)
                for k, m in enumerate(C):
                    n = [np.bincount(S[ok & m & h], minlength=NS) for h in H]; hit = np.flatnonzero((n[0] >= 200) & (n[1] >= 140))
                    for dr, wn in (('上', up), ('下', dn)):
                        w = n if count else [np.bincount(S[wn & m & h], minlength=NS) for h in H]
                        for s in hit: res[(p, ck, int(s), kd, L, k, dr)] = tuple(int(q[s]) for i in range(4) for q in (w[i], n[i]))
    return p, res
def known(k):
    """前から分かっている動き。最後の 1 つは Q301 で見つけた形"""
    p, ck, s, kd, L, c, dr = k; r = L1.known((p, ck, s, L, c, dr), L1.OFF)
    if p in ('EURUSD', 'EURAUD') and dr == '下':
        for o in ((0,) if ck == 'ロンドン' else (-300, -240) if ck == 'NY' else (-540, -480)):
            a = (5 * s - o if ck == 'NY' else 5 * s + o) % 1440
            if a < 780 and a + L > 740: r.add('13:00 の前(Q301)')
    return r
hm, z, pc = Q.hm, Q.z, Q.pc
def report(res):
    O = []; pr = O.append; B = lambda k, a: be(k[0], k[2], k[4], k[3]) + a; pr('数えたセル %d(短期 %d、時刻固定 %d)' % (len(res), sum(k[3] == 'FD' for k in res), sum(k[3] == 'FE' for k in res)))
    f1 = [k for k, r in res.items() if r[0] / r[1] >= B(k, .03) and z(r[0], r[1]) >= 4.5]; f2 = [k for k in f1 if res[k][2] / res[k][3] >= B(k, .03) and z(res[k][2], res[k][3]) >= 3.0 and res[k][5] and res[k][4] / res[k][5] >= B(k, 0)]
    def nb(k):
        o = []
        for ds in (-2, -1, 0, 1, 2):
            for kd, LL in (('FD', FDL), ('FE', FEL)):
                for L in LL:
                    if (ds, kd, L) == (0, k[3], k[4]) or abs(5 * ds + L - k[4]) > 5 or (ds == 0 and L == k[4]): continue
                    q = (k[0], k[1], (k[2] + ds) % NS, kd, L) + k[5:]
                    if q in res: o.append((q, res[q]))
        return o, sum(x[0] / x[1] >= B(q, 0) and x[2] / x[3] >= B(q, 0) for q, x in o)
    def line(k): r = res[k]; o, g = nb(k); return '%s %s %+d分 %s %s %s → %s(分岐 %.2f) | 2020〜23 %.1f%%(%d) → 2024〜 %.1f%%(%d) 直近1年 %.1f%%(%d) | 2012〜19 %.1f%%(%d) | %s(隣 %d のうち %d)| %s' % (k[1], hm(k[2]), k[4], '短期' if k[3] == 'FD' else '固定', k[0], Q.CN[k[5]], k[6], 100 * B(k, 0), pc(r[0], r[1]), r[1], pc(r[2], r[3]), r[3], pc(r[4], r[5]), r[5], pc(r[6], r[7]), r[7], '台地' if g else '孤立', len(o), g, '・'.join(sorted(known(k))) or '★新しい')
    key = lambda k: (k[1], k[2], k[0], k[3], k[4], k[5]); new = lambda A: [k for k in A if not known(k)]
    pr('見つける期間を通過 %d(新しい %d)、答え合わせも通過 %d(新しい %d、うち台地 %d)' % (len(f1), len(new(f1)), len(f2), len(new(f2)), sum(nb(k)[1] > 0 for k in new(f2))))
    for nm, A in (('既知', [k for k in f1 if known(k)]), ('新しい', new(f1))): pr('   見つける期間を通ったもの(%s)の答え合わせの余りの平均 %+.1fpt' % (nm, 100 * np.mean([res[k][2] / res[k][3] - B(k, 0) for k in A]) if A else float('nan')))
    pr('== 答え合わせも通過 = 新しい'); [pr('  ' + line(k)) for k in sorted(new(f2), key=key)]
    pr('== 答え合わせも通過 = 既知の内訳 ' + str(collections.Counter('・'.join(sorted(known(k))) for k in f2 if known(k)).most_common())); [pr('  ' + line(k)) for k in sorted(set(f2) - set(new(f2)), key=key)]
    near = [k for k in new(f1) if k not in f2 and res[k][2] / res[k][3] >= B(k, .015) and z(res[k][2], res[k][3]) >= 2.0]; pr('== 惜しい(答え合わせ 分岐 + 1.5pt 以上・z 2.0 以上、新しい) %d' % len(near)); [pr('  ' + line(k)) for k in sorted(near, key=key)[:80]]
    return '\n'.join(O), f2
if __name__ == '__main__':
    F, ops, out = [sys.argv[1]] + sys.argv[2].split(','), sys.argv[3], sys.argv[4]; count = '--count' in sys.argv; seed = int(sys.argv[sys.argv.index('--null') + 1]) if '--null' in sys.argv else None; sys.path.insert(0, ops); import to_live; SL = {ck: Q.slots(tz, to_live.is_gotobi) for ck, tz in Q.CLK}; res = {}
    with ProcessPoolExecutor(3) as ex:
        for p, r in ex.map(one, [(F, p, SL, count, seed) for p in FD + NO]): res.update(r); print(p, 'セル', len(r), flush=True)
    if count: print('全部のセル %d' % len(res), sorted(collections.Counter((k[3], k[4]) for k in res).items()), '既知に重なるセル %d' % sum(bool(known(k)) for k in res)); sys.exit()
    t, f2 = report(res); print(t)
    if seed is None: os.makedirs(out, exist_ok=True); open(os.path.join(out, 'q302_out.txt'), 'w', encoding='utf-8').write(t + '\n'); json.dump({'|'.join(map(str, k)): v for k, v in res.items()}, open(os.path.join(out, 'q302_cells.json'), 'w')); json.dump(dict(passed=[list(k) for k in f2]), open(os.path.join(out, 'q302_passed.json'), 'w'), ensure_ascii=False)
