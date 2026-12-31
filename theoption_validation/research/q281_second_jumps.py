#!/usr/bin/env python3
"""Q281: 数秒で値が跳ねた直後(1 秒遅れ)に、続くか戻るかを 15 秒・30 秒・1 分で数える。登録 = ideas.csv の Q281。

使い方: python3 -I -B q281_second_jumps.py <HistData のティックの窓の置き場(q264_fetch_ticks.py が作る)> [--walk 種]
  --walk は試し運転: 値を、同じ細かさのでたらめな動きに置き換える(片寄りが出ないことの確かめ)。
注意: 外す時刻の最後の 1 秒ちょうど(8:56:00 など)の買いを数えている(登録の文では外す)。直しても合格は同じ 2 つ(追補435)。計算した時のまま残す。
"""
import sys, glob, math, datetime as dt
from zoneinfo import ZoneInfo
import numpy as np
W = sys.argv[1].rstrip('/') + '/'
WALK = np.random.default_rng(int(sys.argv[sys.argv.index('--walk') + 1])) if '--walk' in sys.argv else None
JST, LDN = ZoneInfo('Asia/Tokyo'), ZoneInfo('Europe/London')
WIN = {'朝': (JST, 8, 50, 720, ((240, 360), (570, 630))), '東京': (JST, 9, 40, 1800, ((780, 1020),)), 'ロンドン': (LDN, 15, 55, 1020, ((90, 660),))}   # 始まり、秒数、買わない秒
PAIRS = ('USDJPY', 'EURJPY', 'GBPJPY'); LS = (3, 10); KS = (4, 8); NS = (15, 30, 60); MAXD = 3
PAY = {15: (2.05, 2.00), 30: (2.00, 1.95), 60: (1.95, 1.90)}
def be(p, n): return 1 / PAY[n][p != 'USDJPY']
def ticks(p):
    T, Q = [], []
    for f in sorted(glob.glob(W + p + '_*.npz')):
        z = np.load(f); t = z['t']; q = z['b'].astype(np.int64) + z['a']; ok = np.ones(len(t), bool)
        for g, e in zip(z['days'], z['err']):
            if e > 1e8: s = int(g) * 86400000; ok &= ~((t >= s + 240 * 60000) & (t < s + 86400000 + 300 * 60000))
        T.append(t[ok]); Q.append(q[ok])
    t, q = np.concatenate(T), np.concatenate(Q); k = np.argsort(t, kind='stable'); return t[k], q[k]
def grid(p, w, y0):
    """(日の列, 日 × 秒の値)。値が無い所は −1"""
    t, q = TK[p]; tz, h, m, span, _ = WIN[w]; D, B = [], []; d = dt.date(y0, 1, 1)
    while d <= dt.date(2026, 11, 13):
        if d.weekday() < 5:
            u = dt.datetime(d.year, d.month, d.day, h, m, tzinfo=tz); j = u.astimezone(JST).date()
            if (j.month, j.day) not in ((12, 24), (12, 25), (12, 31), (1, 1)): D.append(d); B.append(int(u.timestamp()) * 1000)
        d += dt.timedelta(1)
    x = np.array(B)[:, None] + np.arange(span + 1)[None] * 1000; i = np.searchsorted(t, x.ravel(), 'right').reshape(x.shape) - 1; g = np.maximum(i, 0)
    v = np.where((i >= 0) & (x - t[g] <= 30000), q[g], -1); keep = (v >= 0).any(1)
    if WALK is not None:
        s = np.where((v[:, 1:] >= 0) & (v[:, :-1] >= 0), v[:, 1:] - v[:, :-1], 0); s = s * WALK.choice((-1, 1), s.shape); r = np.cumsum(np.c_[np.full(len(v), 200000), s], 1); v = np.where(v >= 0, r, -1)
    return [d for d, k in zip(D, keep) if k], v[keep]
def signals(D, v, w, L, k):
    """[(日の番号, 秒 t, 跳ねた向き)]。大きさの基準 = 直前 20 日の、1 日ごとの平均の平均"""
    span, no = WIN[w][3], WIN[w][4]; a, b = v[:, :-L], v[:, L:]; ok = (a >= 0) & (b >= 0); mv = np.where(ok, b - a, 0)      # mv[:, i] = 秒 i + L の時の、直前 L 秒の動き
    with np.errstate(invalid='ignore', divide='ignore'): day = np.where(ok.sum(1) > 0, np.abs(mv).sum(1) / ok.sum(1), np.nan)
    out = []
    for i in range(len(D)):
        h = day[max(0, i - 20):i]; h = h[np.isfinite(h)]
        if len(h) < 10: continue
        th = max(k * h.mean(), 6)                      # 0.3 pip = 6
        c = np.nonzero(np.abs(mv[i]) >= th)[0] + L; last = -10**9
        for t in c:
            if t - last < 60 or t + 61 > span: continue
            if any(x <= t + 1 < y for x, y in no): continue
            last = t; out.append((i, int(t), 1 if mv[i][t - L] > 0 else -1))
    return out
def results(p, D, v, S, n, d=1):
    """[(日, 続く側の勝ち, 戻る側の勝ち)]"""
    R = []
    for i, t, g in S:
        if t + d + n > v.shape[1] - 1: continue
        a, b = v[i, t + d], v[i, t + d + n]
        if a >= 0 and b >= 0: m = g * int(b - a); R.append((D[i], int(m >= 2), int(m <= -2)))
    return R
def stat(rows):
    """rows = [(日, 勝ち, 分岐)] -> (勝ち, 本数, 日数, 日の値の平均, z)"""
    if not rows: return 0, 0, 0, float('nan'), float('nan')
    g = {}
    for d, w, e in rows: g.setdefault(d, []).append(w - e)
    x = 100 * np.array([np.mean(y) for y in g.values()]); return sum(r[1] for r in rows), len(rows), len(x), float(x.mean()), float(x.mean() / (x.std(ddof=1) / math.sqrt(len(x)))) if len(x) > 2 else float('nan')
def show(s): return f'{s[0]}/{s[1]} = {100*s[0]/max(s[1],1):.1f}%({s[2]} 日、{s[3]:+.1f}pt、z {s[4]:.1f})'
TK = {p: ticks(p) for p in PAIRS}; V = {(p, w): grid(p, w, 2012 if p == 'USDJPY' else 2020) for p in PAIRS for w in WIN}; TK.clear()
print({f'{p} {w}': len(x[0]) for (p, w), x in V.items()})
def rows(pairs, L, k, n, side, f=lambda d: True, d=1, wins=tuple(WIN)):
    R = []
    for p in pairs:
        for w in wins:
            D, v = V[p, w]
            for r in results(p, D, v, SG[p, w, L, k], n, d):
                if f(r[0]): R.append((r[0], r[1 + side], be(p, n)))
    return R
SG = {(p, w, L, k): signals(*V[p, w], w, L, k) for p in PAIRS for w in WIN for L in LS for k in KS}
old = lambda d: d.year <= 2025; new = lambda d: d.year == 2026; best = None
print('\n== 24 のセル(USDJPY 2012〜2025 | 2012〜18 / 2019〜25 | EURJPY・GBPJPY 2020〜25 | 2026 年の 3 通貨 | 2 秒遅れ)')
for L in LS:
    for k in KS:
        for side in (0, 1):
            for n in NS:
                a = stat(rows(('USDJPY',), L, k, n, side, old)); b1 = stat(rows(('USDJPY',), L, k, n, side, lambda d: d.year <= 2018)); b2 = stat(rows(('USDJPY',), L, k, n, side, lambda d: 2019 <= d.year <= 2025))
                c = stat(rows(PAIRS[1:], L, k, n, side, old)); e = stat(rows(PAIRS, L, k, n, side, new)); g = stat(rows(('USDJPY',), L, k, n, side, old, 2))
                A = a[3] >= 3 and a[4] >= 4 and a[2] >= 300; B = b1[3] >= 0 and b2[3] >= 0; C = c[3] >= 2; E = e[3] >= 2; G = g[3] >= 1
                print(f'  {L} 秒で {k} 倍・{("同じ向き","逆")[side]}・{n} 秒: {show(a)} | {b1[3]:+.1f} / {b2[3]:+.1f} | {show(c)} | {show(e)} | {g[3]:+.1f} →', '合格(仮)' if A and B and C and E and G else '惜しい' if A and C else '不合格')
                if best is None or a[4] > best[0]: best = (a[4], L, k, side, n)
z, L, k, side, n = best; print(f'\nz がいちばん大きいセル: {L} 秒で {k} 倍・{("同じ向き","逆")[side]}・{n} 秒')
print('  遅れごと(USDJPY 〜2025):', ' | '.join(f'{d} 秒 {show(stat(rows(("USDJPY",), L, k, n, side, old, d)))}' for d in (0, 1, 2, 3)))
for w in WIN: print('  窓', w, show(stat(rows(('USDJPY',), L, k, n, side, old, 1, (w,)))), '| EUR・GBP', show(stat(rows(PAIRS[1:], L, k, n, side, old, 1, (w,)))))
print('  年ごと(USDJPY):', ' '.join(f'{y}:{s[0]}/{s[1]}={100*s[0]/max(s[1],1):.0f}' for y in range(2012, 2027) for s in [stat(rows(('USDJPY',), L, k, n, side, lambda d: d.year == y))]))
for L in LS:
    for k in KS: r = rows(('USDJPY',), L, k, 15, 0, lambda d: 2023 <= d.year <= 2025); print(f'  合図の数(USDJPY 2023〜2025): {L} 秒・{k} 倍 {len(r)} 回、{len(set(x[0] for x in r))} 日')
