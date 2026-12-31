#!/usr/bin/env python3
"""Q256: 静かな土日の暗号資産の戻り(Q250・Q251・Q254・Q255)は、業者の値と倍率でも残るか。登録文面(ideas.csv の Q256)どおり。業者の値を 1 つも見ないうちに書いた。
使い方: python3 -I -B q256_judge.py pay <記録の standby フォルダー>                                              … (ア) 倍率
        python3 -I -B q256_judge.py broker <取引所の 1 分足の zip の置き場(, で区切る)> <1 秒ごとの npz の置き場> <standby フォルダー> [--go]   … (イ) 業者の値。--go は、土日 12 日・A の取引 400 本がそろった時に 1 回だけ。付けなければ、日数と本数だけを出す
        python3 -I -B q256_judge.py forward <取引所の 1 分足の zip の置き場> [--go]                                 … (ウ) 前向き。--go は 2027-06-28 の後に 1 回だけ
業者の値 = to_short.py の「土日」の窓が残す short_min_demo_*.csv(分の頭から 0・2・5・10・30 秒の時点で最後に届いていた値。10 秒より古ければ空)。取引所の値 = fetch_crypto.py と fetch_crypto_1s.py"""
import collections, csv, datetime as dt, glob, os, statistics as st, sys, tempfile
import numpy as np
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import q254_unseen as Q; Q.T1 = int(dt.datetime(2027, 8, 1, tzinfo=Q.U).timestamp()) // 60; Q.N = Q.T1 - Q.T0; Q.ND = Q.N // 1440 + 2   # 表を 2027 年 7 月まで広げる(形・決まりは Q254 のまま)
import q255_quiet as K
COIN = {'BTC': 'XBTUSD', 'ETH': 'ETHUSD'}; OFF = ('r2', 'r0', 'r5', 'r10', 'r30'); SEC = dict(r0=0, r2=2, r5=5, r10=10, r30=30); day = lambda T: (T + 60) // 1440; D0, D1 = ((dt.date(2027, m, d) - Q.Z0).days for m, d in ((1, 2), (6, 27)))
def num(x):
    try: return float(x)
    except (TypeError, ValueError): return None
def rows(root, pat):
    for f in sorted(glob.glob(os.path.join(root, pat))):
        with open(f, encoding='utf-8-sig', errors='replace') as g: yield from csv.DictReader(g)
def pay(root):
    P = collections.defaultdict(list)
    for r in rows(root, 'short_payouts_demo_*_wk*.csv'):
        x = [v for v in (num(r.get('payout_high')), num(r.get('payout_low'))) if v]
        if r.get('type') == 'HIGHLOW' and r.get('asset') in COIN.values() and x: P[(r['asset'], r['dur'])].append((r['day'], min(x)))
    for a in COIN.values():
        x = P[(a, '5M')]; m = st.median(v for _, v in x) if x else None; print('(ア) %s 5 分の倍率: %d 日・%d 回の記録 真ん中 %s → %s | 並べるだけ: ' % (a, len({d for d, _ in x}), len(x), m, '記録なし' if m is None else '○(1.85 以上)' if m >= 1.85 else '×(この銘柄はやめる)') + ' '.join('%s %.2f' % (d, st.median(v for _, v in P[(a, d)])) for d in ('3M', '1M') if P[(a, d)]))
def signals(src):
    """取引所の 1 分足から、Q254 の決まりで A・B の土日の取引を作る。{(銘柄, 形): (分, 動きの向き, 比)} と、1 分ごとの値"""
    with tempfile.TemporaryDirectory() as t: Q.table(src, os.path.join(t, 'z.npz'), 'BTC,ETH'); Z = np.load(os.path.join(t, 'z.npz')); Z = {k: Z[k] for k in Z.files}
    R, V = {}, {}
    for c in COIN:
        v = V[c] = Q.value(Z[c + '_o'], Z[c + '_c']); r = np.zeros(len(v)); g = (v[1:] >= 0) & (v[:-1] >= 0); r[1:][g] = np.abs(np.log(v[1:][g] / v[:-1][g])); s = np.r_[0.0, np.cumsum(r)]; mean = lambda T, k: (s[T - K.BACK + 1] - s[T - K.BACK + 1 - k]) / k
        for nm, (W, p, L) in list(Q.SHAPE.items())[:2]:
            T, sg, e, x = Q.trades(v, W, p, L, 0); k = ((day(T) + 1) % 7 >= 5) & (T > K.LONG + K.BACK); T, sg, e, x = T[k], sg[k], e[k], x[k]
            with np.errstate(divide='ignore', invalid='ignore'): R[(c, nm[0])] = (T, sg, mean(T, K.DAY) / mean(T, K.LONG), -sg * (x - e) >= 10**6)   # 取引所の値の勝ち = 0.01 以上
    return R, V
def seconds(root, c):
    F = sorted(glob.glob(os.path.join(root, c + 'USDT-1s-*.npz'))); O = {}
    for f in F: z = np.load(f); O[f] = (int(z['t0']), z['o'])
    def at(t):   # 時刻 t(秒)に出ていた値 = その秒の始まりの値。無ければ 10 秒前まで
        for a, o in O.values():
            if a <= t < a + len(o):
                for j in range(int(t) - a, max(-1, int(t) - a - 11), -1):
                    if o[j] >= 0: return int(o[j])
        return None
    return at
def broker(src, s1, root, go):
    B = {}
    for r in rows(root, 'short_min_demo_*.csv'):
        try: m = int(dt.datetime.fromisoformat(r['minute_utc'] + ':00+00:00').timestamp()) // 60 - Q.T0
        except (ValueError, TypeError, KeyError): continue
        if (day(m) + 1) % 7 >= 5: B[(r['asset'], m)] = r
    R, V = signals(src); days = sorted({day(m) for _, m in B}); pt = lambda a, m, k: num((B.get((a, m)) or {}).get(k)); H = lambda x: 100 * np.mean(x) if len(x) else float('nan')
    n = sum(pt(a, m, 'r2') is not None and pt(a, m + 5, 'r2') is not None for c, a in COIN.items() for m in R[(c, 'A')][0].tolist()); print('記録のある土日 %d 日(%s)・A の取引で業者の値がそろうもの %d 本' % (len(days), ' '.join(str(Q.Z0 + dt.timedelta(days=int(d)))[5:] for d in days), n))
    if not go: print('値は出していない(--go を付けるのは、12 日・400 本がそろった時に 1 回だけ)'); return
    X = collections.defaultdict(list)   # (形, 時点, 銘柄) → (業者の勝ち, 取引所の勝ち, 静かか, 差の 5 分の間の変わり方〔1 万分のいくつか〕)
    for c, a in COIN.items():
        at = seconds(s1, c)
        for f in 'AB':
            for m, sg, q in zip(*(x.tolist() for x in R[(c, f)][:3])):
                for k in OFF:
                    e, x = pt(a, m, k), pt(a, m + 5, k)
                    if e is None or x is None: continue
                    o = [round(num(B[(a, i)].get('clock_off_s')) or 0) for i in (m, m + 5)]; u, w = (at((Q.T0 + i) * 60 + SEC[k] - z) for i, z in zip((m, m + 5), o))   # PC の時計のずれを直して、取引所の同じ秒
                    if u is None or w is None: continue
                    X[(f, k, c)].append((-sg * (x - e) > 1e-9, -sg * (w - u) >= 1, q <= K.LINE, 1e4 * ((x / w * 100 - 1) - (e / u * 100 - 1))))
    def show(nm, z): print('  %-22s %5d 本 業者 %.2f%% 取引所 %.2f%% 差 %+.2fpt 一致 %.1f%% | 静か %d 本 業者 %.2f%% 取引所 %.2f%% / 荒れ %d 本 業者 %.2f%% 取引所 %.2f%% | 差の変わり方のぶれ %.2f(1 万分の)' % (nm, len(z), H([y[0] for y in z]), H([y[1] for y in z]), H([y[0] for y in z]) - H([y[1] for y in z]), H([y[0] == y[1] for y in z]), *(v for g in (True, False) for v in (sum(y[2] == g for y in z), H([y[0] for y in z if y[2] == g]), H([y[1] for y in z if y[2] == g]))), np.std([y[3] for y in z]) if z else 0))
    A = X[('A', 'r2', 'BTC')] + X[('A', 'r2', 'ETH')]; print('(イ) A を 2 秒後の値で'); show('両方', A)
    for c in COIN: show(c, X[('A', 'r2', c)])
    print('  並べるだけ'); [show('A %s 秒後' % k[1:], X[('A', k, 'BTC')] + X[('A', k, 'ETH')]) for k in OFF[1:]]; show('B 2 秒後', X[('B', 'r2', 'BTC')] + X[('B', 'r2', 'ETH')])
    C = {}
    for lag in range(-3, 4):   # 業者の 1 分ごとの動きと、lag 分前の取引所の動き(lag が 1 以上で高ければ、業者が遅れている)
        p, q = [], []
        for c, a in COIN.items():
            for (z, m) in B:
                if z != a: continue
                e, x = pt(a, m, 'r0'), pt(a, m + 1, 'r0'); i = m - lag
                if None in (e, x) or min(V[c][i], V[c][i + 1]) < 0: continue
                p.append(np.log(x / e)); q.append(np.log(V[c][i + 1] / V[c][i]))
        C[lag] = float(np.corrcoef(p, q)[0, 1]) if len(p) > 100 else float('nan')
    print('  1 分ごとの動きの相関(業者が何分遅れているか): ' + ' '.join('%+d 分 %.3f' % x for x in C.items()))
    if len(days) < 12 or len(A) < 400: print('→ まだ足りない(12 日・400 本)。確かめられず'); return
    a, b = H([y[0] == y[1] for y in A]), H([y[0] for y in A]) - H([y[1] for y in A]); ok = (a >= 90, b >= -1.5, max(C, key=C.get) == 0); print('  (a) 一致 %.1f%% %s / (b) 差 %+.2fpt %s / (c) 同じ分で一番高い %s → %s' % (a, '○' if ok[0] else '×', b, '○' if ok[1] else '×', '○' if ok[2] else '×', '合格' if all(ok) else '不合格'))
def forward(src, go):
    R, _ = signals(src)
    for f in 'AB':
        z = [(w, q <= K.LINE) for c in COIN for T, sg, q, w in zip(*(x.tolist() for x in R[(c, f)])) if D0 <= day(T) <= D1]; x = [w for w, q in z if q]
        if not go: print('%s: 2027-01-02 からの土日 %d 本・うち静か %d 本(勝率は出していない)' % (f, len(z), len(x))); continue
        print('(ウ) %s 静か %d 本 %d 勝ち %.2f%%%s | 荒れ %d 本 %.2f%%' % (f, len(x), sum(x), 100 * np.mean(x), (' → ' + ('合格' if len(x) >= 600 and np.mean(x) >= .54 else '不合格(または本数不足)')) if f == 'A' else '(並べるだけ)', len(z) - len(x), 100 * np.mean([w for w, q in z if not q])))
if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if x != '--go']; go = '--go' in sys.argv; {'pay': lambda: pay(a[1]), 'broker': lambda: broker(a[1], a[2], a[3], go), 'forward': lambda: forward(a[1], go)}[a[0]]()
