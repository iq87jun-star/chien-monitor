#!/usr/bin/env python3
"""Q284: 15 分足の切り替わりの 2 秒前に、「前の切り替わりの最初の 10 秒の動き」の合計と同じ向きを、15 秒・30 秒・1 分で買う形(BTC・ETH)。登録 = ideas.csv の Q284。

使い方: python3 -I -B q284_same_phase.py [--walk 種] <1 秒足の置き場(fetch_crypto_1s.py が作る)> …
  --walk = 試し運転: 1 秒ごとの動きの向きをでたらめに置き換える(片寄りが出ないことの確かめ)"""
import sys, glob, os, math, datetime as dt
import numpy as np
A = sys.argv[1:]; WALK = None
if '--walk' in A: i = A.index('--walk'); WALK = int(A[i + 1]); del A[i:i + 2]
SYM = {'BTC': ('BTCUSDT', 100), 'ETH': ('ETHUSDT', 10)}                                       # 業者の表示の刻み: BTC 1 ドル、ETH 0.1 ドル(値は 100 倍の整数)
BE = {15: 1 / 1.95, 30: 1 / 1.90, 60: 1 / 1.90}; NS = (4, 12, 96); Q = 900
day0 = dt.date(1970, 1, 1); D = lambda y, m, d: (dt.date(y, m, d) - day0).days
P1, P2, PY = (D(2021, 2, 1), D(2024, 10, 31)), (D(2024, 11, 1), D(2026, 11, 30)), (D(2025, 12, 1), D(2026, 11, 30))
def load(sym):
    f = {}
    for a in A:
        for p in glob.glob(os.path.join(a, sym + '-1s-*.npz')): f[os.path.basename(p)] = p
    F = [np.load(f[k]) for k in sorted(f)]; t0 = at = int(F[0]['t0'])
    for z in F: assert int(z['t0']) == at, '月が抜けている'; at += len(z['o'])
    v = np.concatenate([z['o'].astype(np.int32) for z in F])
    if WALK is not None:
        g = np.random.default_rng(WALK); ok = (v[1:] >= 0) & (v[:-1] >= 0); s = np.where(ok, v[1:] - v[:-1], 0) * g.choice((-1, 1), len(v) - 1); r = np.concatenate([[10**8], 10**8 + np.cumsum(s)]); v = np.where(v >= 0, r, -1).astype(np.int32)
    return t0, v
def at(v, i):
    """番号 i の値(外と、足の無い秒は nan)"""
    ok = (i >= 0) & (i < len(v)); x = np.full(len(i), np.nan); x[ok] = v[i[ok]]; x[x < 0] = np.nan; return x
def marks(t0, v, shift=0):
    """切り替わりの全部(24 時間): 番号、売っている時間か、日、最初の動き r"""
    b = np.arange(-(-t0 // Q) * Q, t0 + len(v), Q); s = b % 86400; i = b - t0 + shift
    with np.errstate(invalid='ignore'): r = np.log(at(v, i + 10)) - np.log(at(v, i - 2))
    return i, (s > 23 * 3600) | (s < 19 * 3600 + 50 * 60), (b + 3600) // 86400, r
def signal(r, n):
    """前の n 回の r の合計(1 つでも欠けたら nan)"""
    x = np.where(np.isnan(r), 0, r); c = np.concatenate([[0], np.cumsum(x)]); m = np.concatenate([[0], np.cumsum(np.isnan(r))]); S = np.full(len(r), np.nan); k = np.arange(n, len(r)); S[k] = np.where(m[k] - m[k - n] == 0, c[k] - c[k - n], np.nan); S[np.abs(S) < 1e-12] = 0; return S
def strong(S, sell, day):
    """|S| が、前の 20 日の |S| の下から 3 分の 2 の点以上か"""
    a = np.abs(S); ok = sell & ~np.isnan(a); d, x = day[ok], a[ok]; out = np.zeros(len(S), bool); u = np.unique(day[sell]); lo, hi = np.searchsorted(d, u - 20), np.searchsorted(d, u)
    for q, l, h in zip(u, lo, hi):
        if h - l >= 1000: j = slice(*np.searchsorted(day, [q, q + 1])); out[j] = a[j] >= np.quantile(x[l:h], 2 / 3)
    return out & ok
def trades(v, tick, i, S, use, off, n):
    """(勝ち 0/1, 使った切り替わりの番号)"""
    k = np.flatnonzero(use & ~np.isnan(S) & (S != 0)); a, z = at(v, i[k] + off), at(v, i[k] + off + n); ok = ~np.isnan(a) & ~np.isnan(z); k, a, z = k[ok], a[ok], z[ok]; w = lambda x: np.floor((x + tick / 2) / tick); return (w(z) - w(a)) * np.sign(S[k]) >= 1, k
def stat(w, d, be, lo, hi):
    k = (d >= lo) & (d <= hi); w, d = w[k], d[k]
    if not len(w): return 0, 0, 0, float('nan'), float('nan')
    u, j = np.unique(d, return_inverse=True); x = 100 * (np.bincount(j, w) / np.bincount(j) - be); return int(w.sum()), len(w), len(u), float(x.mean()), float(x.mean() / (x.std(ddof=1) / math.sqrt(len(x)))) if len(x) > 2 else float('nan')
show = lambda s: f'{s[0]}/{s[1]} = {100 * s[0] / max(s[1], 1):.2f}%({s[2]} 日、{s[3]:+.2f}pt、z {s[4]:.1f})'
if __name__ == '__main__':
    V = {k: load(SYM[k][0]) for k in SYM}; M = {(k, sh): marks(*V[k], sh) for k in SYM for sh in (0, 450)}; G = {}
    for (k, sh), (i, sell, day, r) in M.items():
        for n in NS: S = signal(r, n); G[k, sh, n] = S, {'全部': sell, '強い時': strong(S, sell, day)}
    print({k: (len(v), int((v < 0).sum())) for k, (_, v) in V.items()}, {k: int(M[k, 0][1].sum()) for k in SYM}); best = None
    def go(k, n, how, L, off=-2, sh=0): i, _, day, _ = M[k, sh]; S, U = G[k, sh, n]; w, j = trades(V[k][1], SYM[k][1], i, S, U[how], off, L); return w, day[j], j
    for n in NS:
        for how in ('全部', '強い時'):
            for L in BE:
                be = BE[L]; X = {k: go(k, n, how, L)[:2] for k in SYM}; Y = {k: go(k, n, how, L, -1)[:2] for k in SYM}
                a, b = stat(*X['BTC'], be, *P1), stat(*X['BTC'], be, *P2); c = [stat(*X['ETH'], be, *p) for p in (P1, P2)]; y = [stat(*X[k], be, *PY) for k in SYM]; e = [stat(*Y[k], be, *P2) for k in SYM]; f = [stat(*go(k, n, how, L, -2, 450)[:2], be, *p) for k in SYM for p in (P1, P2)]
                ok = dict(a=a[3] >= 2 and a[4] >= 4, b=b[3] >= 2 and b[4] >= 3, c=all(x[3] >= 2 and x[4] >= 3 for x in c), d=all(x[3] >= 1.5 for x in y), e=all(x[3] >= 1 for x in e)); near = ok['a'] and ok['b'] and sum(ok.values()) == 4
                print(f'前の {n} 回・{how}・{L} 秒: BTC 2024-10 まで {show(a)} | その後 {show(b)} | ETH {show(c[0])} | その後 {show(c[1])} | 最後の 1 年 BTC {show(y[0])}・ETH {show(y[1])} | 1 秒遅れ(その後)BTC {e[0][3]:+.2f}・ETH {e[1][3]:+.2f}pt →', '合格(仮)' if all(ok.values()) else '惜しい' if near else '不合格', ''.join(q for q in ok if not ok[q]), '| にせの切り替わり', ' '.join(f'{x[3]:+.2f}' for x in f))
                if best is None or a[4] > best[0]: best = a[4], n, how, L
    _, n, how, L = best; be = BE[L]; PA = (P1[0], P2[1]); print(f'\n並べるだけ(BTC の 2024-10 までの z がいちばん高いセル: 前の {n} 回・{how}・{L} 秒)')
    for k in SYM:
        print(' ', k, '買う秒(その後の期間)', ' | '.join(f'{o:+d} 秒 {show(stat(*go(k, n, how, L, o)[:2], be, *P2))}' for o in (-5, -2, -1, 0, 1, 3))); w, d, j = go(k, n, how, L); t = V[k][0] + M[k, 0][0][j]
        print('    年ごと', ' '.join(f'{y}:{s[3]:+.2f}({s[1]})' for y in range(2021, 2027) for s in [stat(w, d, be, D(y, 1, 1), D(y, 12, 31))])); m = t // 60 % 60; h = (t // 3600 + 9) % 24; e = (d + 3) % 7 >= 5
        for p, nm in ((P1, '2024-10 まで'), (P2, 'その後')):
            print('   ', nm, '分ごと', ' | '.join(f'{x} 分 {show(stat(w[m == x], d[m == x], be, *p))}' for x in (0, 15, 30, 45))); print('      時間帯(日本)', ' '.join(f'{x}時:{stat(w[h == x], d[h == x], be, *p)[3]:+.1f}' for x in [*range(8, 24), *range(5)])); print('      平日', show(stat(w[~e], d[~e], be, *p)), '| 土日', show(stat(w[e], d[e], be, *p)))
