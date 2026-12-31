#!/usr/bin/env python3
"""Q283: ビットコイン・イーサリアムの 15 分足(と、そのほかの 5 分足)の切り替わりの前後の秒に、15 秒・30 秒・1 分の「上」か「下」を買う形。登録 = ideas.csv の Q283。

使い方: python3 -I -B q283_candle_turn.py [--walk 種] <1 秒足の置き場(fetch_crypto_1s.py が作る)> …
  --walk = 試し運転: 1 秒ごとの動きの向きをでたらめに置き換える(片寄りが出ないことの確かめ)"""
import sys, glob, os, math, datetime as dt
import numpy as np
A = sys.argv[1:]; WALK = None
if '--walk' in A: i = A.index('--walk'); WALK = int(A[i + 1]); del A[i:i + 2]
SYM = {'BTC': ('BTCUSDT', 100), 'ETH': ('ETHUSDT', 10)}                                       # 業者の表示の刻み: BTC 1 ドル、ETH 0.1 ドル(値は 100 倍の整数)
BE = {15: 1 / 1.95, 30: 1 / 1.90, 60: 1 / 1.90}; OFF = (-5, -2, 1, 3); LEN = (15, 30, 60); U = dt.timezone.utc
day0 = dt.date(1970, 1, 1); D = lambda y, m, d: (dt.date(y, m, d) - day0).days
def load(sym, tick):
    """(始まりの秒, 刻みに丸めた値の列)。足が無い秒は −1"""
    f = {}
    for a in A:
        for p in glob.glob(os.path.join(a, sym + '-1s-*.npz')): f[os.path.basename(p)] = p
    F = [np.load(f[k]) for k in sorted(f)]; t0 = int(F[0]['t0']); at = t0
    for z in F: assert int(z['t0']) == at, '月が抜けている'; at += len(z['o'])
    v = np.concatenate([np.where(z['o'] >= 0, (z['o'] + tick // 2) // tick, -1).astype(np.int32) for z in F])
    if WALK is not None:
        g = np.random.default_rng(WALK); ok = (v[1:] >= 0) & (v[:-1] >= 0); s = np.where(ok, v[1:] - v[:-1], 0) * g.choice((-1, 1), len(v) - 1); r = np.concatenate([[10**7], 10**7 + np.cumsum(s)]); v = np.where(v >= 0, r, -1).astype(np.int32)
    return t0, v
def turns(t0, n, kind):
    """切り替わりの秒(t0 からの番号)と、区切りの日(8:00 JST が入る JST の日付 = 23:00 UTC の翌日)"""
    b = np.arange(-(-t0 // 300) * 300, t0 + n, 300); m = b // 60 % 60; s = b % 86400
    k = (m % 15 == 0) if kind == '15 分' else (m % 15 != 0); ok = k & ((s > 23 * 3600) | (s < 19 * 3600 + 50 * 60)); b = b[ok]; return b - t0, (b + 3600) // 86400
def cell(v, i, day, off, n, sgn, shift=0):
    """(勝ち 0/1, 日)"""
    a = i + off + shift; z = a + n; ok = (a >= 0) & (z < len(v)); a, z, d = a[ok], z[ok], day[ok]; x, y = v[a], v[z]; ok = (x >= 0) & (y >= 0); return ((y - x) * sgn >= 1)[ok], d[ok]
def stat(w, d, be, lo=None, hi=None):
    if lo is not None: k = (d >= lo) & (d <= hi); w, d = w[k], d[k]
    if not len(w): return 0, 0, 0, float('nan'), float('nan')
    u, j = np.unique(d, return_inverse=True); x = 100 * (np.bincount(j, w) / np.bincount(j) - be); return int(w.sum()), len(w), len(u), float(x.mean()), float(x.mean() / (x.std(ddof=1) / math.sqrt(len(x)))) if len(x) > 2 else float('nan')
show = lambda s: f'{s[0]}/{s[1]} = {100 * s[0] / max(s[1], 1):.2f}%({s[2]} 日、{s[3]:+.2f}pt、z {s[4]:.1f})'
P1, P2, PY, PA = (D(2021, 1, 1), D(2022, 8, 31)), (D(2022, 9, 1), D(2026, 11, 30)), (D(2025, 12, 1), D(2026, 11, 30)), (D(2021, 1, 1), D(2026, 11, 30))
V = {k: load(*SYM[k]) for k in SYM}; T = {(k, q): turns(V[k][0], len(V[k][1]), q) for k in SYM for q in ('15 分', '5 分')}
print({k: (len(v), int((v < 0).sum())) for k, (_, v) in V.items()}, {f'{k} {q}': len(x[0]) for (k, q), x in T.items()}); best = None
for q in ('15 分', '5 分'):
    for sgn, nm in ((1, '上'), (-1, '下')):
        for n in LEN:
            for o in OFF:
                be = BE[n]; X = {k: cell(V[k][1], *T[k, q], o, n, sgn) for k in SYM}; L = cell(V['BTC'][1], *T['BTC', q], o, n, sgn, 1)
                a, b, c = stat(*X['BTC'], be, *P1), stat(*X['BTC'], be, *P2), stat(*X['ETH'], be, *P2); y = {k: stat(*X[k], be, *PY) for k in SYM}; e = stat(*L, be, *P2)
                ok = dict(a=a[3] >= 2 and a[4] >= 4, b=b[3] >= 2 and b[4] >= 4, c=c[3] >= 2 and c[4] >= 3, d=all(x[3] >= 2 for x in y.values()), e=e[3] >= 1); near = ok['a'] and ok['b'] and sum(ok.values()) == 4
                print(f'{q}足・{nm}・{o:+d} 秒・{n} 秒: BTC 2022-08 まで {show(a)} | その後 {show(b)} | ETH その後 {show(c)} | 最後の 1 年 BTC {show(y["BTC"])}・ETH {show(y["ETH"])} | 1 秒遅れ {e[3]:+.2f}pt →', '合格(仮)' if all(ok.values()) else '惜しい' if near else '不合格')
                if best is None or a[4] > best[0]: best = (a[4], q, sgn, nm, n, o)
_, q, sgn, nm, n, o = best; be = BE[n]; print(f'\n並べるだけ(BTC の 2022-08 までの z がいちばん高いセル: {q}足・{nm}・{o:+d} 秒・{n} 秒)')
for k in SYM:
    w, d = cell(V[k][1], *T[k, q], o, n, sgn); print(' ', k, '年ごと', ' '.join(f'{y}:{s[3]:+.1f}' for y in range(2021, 2027) for s in [stat(w, d, be, D(y, 1, 1), D(y, 12, 31))]))
    i, day = T[k, q]; m = (V[k][0] + i) // 60 % 60; print('    分ごと', ' '.join(f'{x}分 {show(stat(*cell(V[k][1], i[m == x], day[m == x], o, n, sgn), be, *PA))}' for x in sorted(set(m.tolist()))))
print('\n秒ごとの平均の動き(1 万分の 1)と、1 秒前からの差: 切り替わりの −30〜+60 秒(5 秒ずつ)。にせ = 切り替わりから 2 分 30 秒後')
for k in SYM:
    t0, v = V[k]
    for q in ('15 分', '5 分'):
        i, day = T[k, q]
        for (lo, hi), nm in ((P1, '2022-08 まで'), (P2, 'その後'), (PY, '最後の 1 年')):
            for sh, tag in ((0, '本物'), (150, 'にせ')):
                j = i[(day >= lo) & (day <= hi)] + sh; out = []
                for s in range(-30, 60, 5):
                    a, z = j + s, j + s + 5; ok = (a >= 0) & (z < len(v)); a, z = v[a[ok]].astype(float), v[z[ok]].astype(float); g = (a > 0) & (z > 0); r = 1e4 * np.log(z[g] / a[g]); r = r[np.abs(r) < 200]; out.append(f'{s:+d}:{r.mean():+.3f}({r.mean() / (r.std() / math.sqrt(len(r))):+.1f})')
                print(f'  {k} {q}足 {nm} {tag}', ' '.join(out))
