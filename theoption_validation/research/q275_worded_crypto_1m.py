#!/usr/bin/env python3
"""Q275: Q274 の 5 条件(暗号資産の短い行き過ぎの戻り)を、1 分の商品(1.90 倍)で、合図の 2 秒後に買う形。登録文面(ideas.csv の Q275)どおり、計算は 1 回
使い方: python3 -I -B q275_worded_crypto_1m.py <BTC・ETH の表 npz> <6 銘柄の表 npz> <q239_build_table.py の npz> --s1 <1 秒ごとの値の置き場,…(fetch_crypto_1s.py)> [--coin 種]
合図は q274_worded_crypto.py をそのまま使う。値 = 1 秒足の始値を、業者の表示の刻み(BTC 1 ドル、ETH 0.1 ドル)に四捨五入。1 刻み以上動いた時だけ勝ち"""
import sys, os, glob, datetime as dt
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import q274_worded_crypto as q
A = sys.argv[1:]; opt = lambda k: A[A.index(k) + 1] if k in A else None; COIN = opt('--coin'); STEP = {'BTC': 100, 'ETH': 10}; U = dt.timezone.utc
E0 = int(dt.datetime(2021, 1, 1, tzinfo=U).timestamp()); E1 = int(dt.datetime(2026, 12, 1, tzinfo=U).timestamp()); BE = lambda x: 100 / x
def load(p):
    o = np.full(E1 - E0 + 86400, -1, np.int32); f = sorted({os.path.basename(x): x for d in opt('--s1').split(',') for x in glob.glob(os.path.join(d, p + 'USDT-1s-*.npz'))}.items())
    for _, x in f:
        z = np.load(x); a = int(z['t0']) - E0
        if 0 <= a < E1 - E0: o[a:a + len(z['o'])] = z['o']
    return o, len(f)
def signals(p, k=0):
    """UTC の分を 5 で割った余りが k の時刻で、5 条件を全部満たす回(時刻、買う向き)。k = 0 は Q274 と同じ"""
    if k == 0: T, s, C = q.conds(p); g = C.all(1); return T[g], s[g]
    w, v = q.P[p], q.P['ETH' if p == 'BTC' else 'BTC']; T = np.arange(k, q.N, 5); T = T[(T >= 1440) & q.OK[T]]; r = w['rsi'][T] - 50; u = np.sign(r); sg = w['sig'][q.DAY[T]]; a = q.mv(w, 1)[T]
    with np.errstate(invalid='ignore'): g = np.isfinite(r) & (w['v'][T] >= 0) & np.isfinite(sg) & (np.abs(r) >= 20) & (a * u / sg >= .5) & (q.mv(v, 1)[T] * u > 0) & (q.mv(w, 1440)[T] * u <= 0) & ~(q.am[T] * u > .5)
    return T[g], -u[g]
O = {}; NF = {}
for p in q.TWO: O[p], NF[p] = load(p)
rng = np.random.default_rng(int(COIN)) if COIN else None; TOSS = rng.choice((-1, 1), q.N) if COIN else None
SG = {(p, k): signals(p, k) for p in q.TWO for k in range(5)}
def play(d, L, k=0, c=0., rnd=True, ps=q.TWO):
    """d 秒後に買い、L 秒で判定。c = 買値だけが 1 万分の c 悪い。返り値 = 区切りの日・勝ち・銘柄・時刻・向き"""
    R = []
    for p in ps:
        T, s = SG[p, k]; s = s if TOSS is None else TOSS[T]; a = (T + q.T0) * 60 - E0; g = (a >= 0) & (a + 400 < E1 - E0 + 86400) & ((T + q.T0) * 60 < E1); T, s, a = T[g], s[g], a[g]; e, x = O[p][a + d].astype(float), O[p][a + d + L].astype(float); g = (e > 0) & (x > 0); T, s, e, x = T[g], s[g], e[g], x[g]
        e = e * (1 + s * c / 1e4); u = STEP[p] if rnd else 1; y = s * (np.floor(x / u + .5) - np.floor(e / u + .5)) if rnd else s * (x - e); R.append((q.DAY[T], y >= (1 if rnd else 1 - 1e-9), np.full(len(T), p), T, s))
    return [np.concatenate(x) for x in zip(*R)]
CUT = q.dn(2025, 12, 1)
def tx(R, g, x=1.9): d, w = R[0][g], R[1][g]; return '%d/%d = %.2f%%(%+.2fpt、z %.1f)' % (w.sum(), len(w), 100 * w.mean() if len(w) else float('nan'), (100 * w.mean() if len(w) else float('nan')) - BE(x), q.z(d, w, 1 / x))
A1 = lambda R: R[0] < CUT; A2 = lambda R: R[0] >= CUT; rt = lambda R, g: 100 * R[1][g].mean() if g.any() else float('nan')
if __name__ == '__main__':
    print('1 秒ごとの値の月数', NF, '| くじ' if COIN else ''); R5 = q.two(); print('確かめ: Q274 の 5 分', q.tx(R5))
    for p in q.TWO:
        T, s = SG[p, 0]; a = (T + q.T0) * 60 - E0; g = (a >= 0) & ((T + q.T0) * 60 < E1); v = q.P[p]['v'][T[g]]; o = O[p][a[g]].astype(np.int64); k = (v > 0) & (o > 0); print('  %s 合図 %d 回、1 秒の値がある %d 回、1 分足の始値と同じ %.2f%%' % (p, g.sum(), k.sum(), 100 * np.mean(np.abs(v[k] / 10**6 - o[k]) < .51)))
    R = play(2, 60); a, b = A1(R), A2(R); Y = q.YR[R[0]]; B = BE(1.9)
    print('\n===== 判定(1 分、2 秒後に買う)\n(ア) 2021-01〜2025-11', tx(R, a), '| 年', ' '.join('%d:%.1f(%d)' % (y, rt(R, a & (Y == y)), (a & (Y == y)).sum()) for y in range(2021, 2026)), '|', ' '.join('%s %.2f%%(%d)' % (p, rt(R, a & (R[2] == p)), (a & (R[2] == p)).sum()) for p in q.TWO)); print('(イ) 2025-12〜2026-11', tx(R, b), '|', ' '.join('%s %.2f%%(%d)' % (p, rt(R, b & (R[2] == p)), (b & (R[2] == p)).sum()) for p in q.TWO), '| 1〜6 月 %.2f%% 7〜11 月 %.2f%%' % (rt(R, b & (R[0] >= q.dn(2026, 1, 1)) & (R[0] < q.dn(2026, 7, 1))), rt(R, R[0] >= q.dn(2026, 7, 1))))
    D = {d: play(d, 60) for d in (0, 1, 3, 5, 10, 20, 30)}; W = {c: play(2, 60, c=c) for c in (.3, .5, 1.)}; za = q.z(R[0][a], R[1][a], 1 / 1.9); ra, rb = rt(R, a), rt(R, b)
    c = (ra >= B + 3 and za >= 4 and a.sum() >= 5000, rb >= B + 1, all(rt(R, a & (R[2] == p)) >= B + 2 and rt(R, b & (R[2] == p)) >= B for p in q.TWO), all(rt(R, a & (Y == y)) >= B for y in range(2021, 2026)), all(rt(D[d], A1(D[d])) >= B + 2 for d in (1, 3, 5)), rt(W[.3], A1(W[.3])) >= B + 1); near = ra >= B + 2 and za >= 3 and rb >= B
    print('  秒の遅れ(ア / イ): ' + ' '.join('+%d秒 %.1f/%.1f' % (d, rt(X, A1(X)), rt(X, A2(X))) for d, X in sorted({**D, 2: R}.items())), '\n  買値が悪い時(ア / イ): ' + ' '.join('1 万分の %.1f %.1f/%.1f' % (k, rt(X, A1(X)), rt(X, A2(X))) for k, X in W.items())); print('  (a) %s (b) %s (c) %s (d) %s (e) %s (f) %s → %s' % (*c, '合格(仮)' if all(c) else '惜しい' if near else '不合格'))
    print('  1.80 倍(分岐 55.56%%)なら (ア) %+.2fpt (イ) %+.2fpt' % (ra - BE(1.8), rb - BE(1.8)))
    print('\n===== 並べるだけ(どれも 2 秒後に買う)')
    for L, x in ((15, 1.95), (30, 1.9), (120, 1.8), (180, 1.8), (300, 1.8)): X = play(2, L); print('  %3d 秒(%.2f 倍) (ア)' % (L, x), tx(X, A1(X), x), '(イ)', tx(X, A2(X), x))
    X = play(2, 60, rnd=False); print('  刻みに丸めない (ア)', tx(X, A1(X)), '(イ)', tx(X, A2(X)))
    for k in range(1, 5): X = play(2, 60, k=k); print('  5 で割った余りが %d の分 (ア)' % k, tx(X, A1(X)), '(イ)', tx(X, A2(X)))
    w = q.WE[R[0]]; up = R[4] > 0; print('  平日 / 土日 (ア) %.2f%% / %.2f%% (イ) %.2f%% / %.2f%%' % (rt(R, a & ~w), rt(R, a & w), rt(R, b & ~w), rt(R, b & w)), '| 上を買う / 下を買う (ア) %.2f%% / %.2f%% (イ) %.2f%% / %.2f%%' % (rt(R, a & up), rt(R, a & ~up), rt(R, b & up), rt(R, b & ~up)))
    n = np.bincount(R[0], minlength=q.ND)[q.B1:q.dn(2026, 12, 1)]; print('  1 年の本数 %.0f' % (n.sum() / (len(n) / 365.25)), '| 1 年の損益(掛け金の倍)', ' '.join('%s 1.90 倍 %+.0f 1.80 倍 %+.0f' % (t, *[float(np.where(R[1][g], x - 1, -1).sum()) / yr for x in (1.9, 1.8)]) for t, g, yr in (('(ア)', a, 1795 / 365.25), ('(イ)', b, 1.))))
