#!/usr/bin/env python3
"""Q282: 10 秒で値がふだんの 8 倍以上跳ねた直後の戻り(15 秒)を、1 日じゅうの時間で数える。登録 = ideas.csv の Q282。

使い方: python3 -I -B q282_all_hours.py <毎秒の値の置き場(q282_fetch_day.py が作る)> [--walk 種] [--pick 出力] [--deriv ティックの置き場]
  --walk  = 試し運転: 値を、同じ細かさのでたらめな動きに置き換える(片寄りが出ないことの確かめ)
  --pick  = 乙が合格した時だけ、Deriv で確かめる 300 回の一覧を書く(通貨、買う秒)
  --deriv = その 300 回を、Deriv のティック(毎秒 1 本)で数える
"""
import sys, glob, json, math, datetime as dt
from zoneinfo import ZoneInfo
import numpy as np
opt = lambda k: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else None
W = sys.argv[1].rstrip('/') + '/'; WALK = np.random.default_rng(int(opt('--walk'))) if opt('--walk') else None
JST, LDN = ZoneInfo('Asia/Tokyo'), ZoneInfo('Europe/London'); PAIRS = ('USDJPY', 'EURJPY', 'GBPJPY', 'EURUSD'); END = 75000; FIRST, LAST = dt.date(2025, 1, 1), dt.date(2026, 11, 13)   # 8:00:00〜翌 4:50:00 = 75,000 秒
PAY = {15: (2.05, 2.00), 30: (2.00, 1.95), 60: (1.95, 1.90)}
def be(p, n): return 1 / PAY[n][p != 'USDJPY']
def ep(d, h, m, tz): return int(dt.datetime(d.year, d.month, d.day, h, m, tzinfo=tz).timestamp())
DAYS = [d for d in (FIRST + dt.timedelta(i) for i in range((LAST - FIRST).days + 1)) if d.weekday() < 5 and not ((d.month == 12 and d.day >= 24) or (d.month, d.day) == (1, 1))]
def load(p):
    """日 × 秒(0 = 8:00:00)の値。値が無い所(30 秒より古い)は −1"""
    S, V, U = [], [], []
    for f in sorted(glob.glob(W + p + '_*.npz')):
        z = np.load(f); u = z['s'] * 1000 - z['t']; ok = np.ones(len(u), bool)
        for g, e in zip(z['days'], z['err']):
            if e > 1e8: s = int(g) * 86400000; ok &= ~((u >= s + 240 * 60000) & (u < s + 86400000 + 300 * 60000))
        U.append(u[ok]); V.append(z['v'][ok].astype(np.int64))
    u, v = np.concatenate(U), np.concatenate(V); k = np.argsort(u, kind='stable'); u, v = u[k], v[k]; O = np.full((len(DAYS), END + 1), -1, np.int32)
    for i, d in enumerate(DAYS):
        x = (ep(d, 8, 0, JST) + np.arange(END + 1)) * 1000; j = np.searchsorted(u, x, 'right') - 1; g = np.maximum(j, 0); O[i] = np.where((j >= 0) & (x - u[g] <= 30000), v[g], -1)
    if WALK is not None:
        a, b = O[:, :-1], O[:, 1:]; s = np.where((a >= 0) & (b >= 0), b - a, 0) * WALK.choice((-1, 1), a.shape); r = np.cumsum(np.c_[np.full(len(O), 300000), s], 1); O = np.where(O >= 0, r, -1).astype(np.int32)
    return O
def signals(v):
    """[(日の番号, 秒 t, 跳ねた向き, 倍率)]"""
    n = len(DAYS); H = np.full((n, 21), np.nan); M = np.zeros((n, END + 1), np.int32); ok = np.zeros((n, END + 1), bool)
    ok[:, 10:] = (v[:, 10:] >= 0) & (v[:, :-10] >= 0); M[:, 10:] = np.where(ok[:, 10:], v[:, 10:] - v[:, :-10], 0)
    for h in range(21): c = ok[:, h * 3600:(h + 1) * 3600].sum(1); H[:, h] = np.where(c > 0, np.abs(M[:, h * 3600:(h + 1) * 3600]).sum(1) / np.maximum(c, 1), np.nan)
    out = []
    for i, d in enumerate(DAYS):
        b0 = ep(d, 8, 0, JST); no = [(ep(d, *a, JST) - b0, ep(d, *b, JST) - b0) for a, b in (((8, 50), (9, 2)), ((9, 40), (10, 10)))] + [(ep(d, 15, 55, LDN) - b0, ep(d, 16, 12, LDN) - b0)]; last = -10**9; T = np.full(21, np.inf); m = np.full(21, np.nan)
        for h in range(21):
            z = H[:i, h]; z = z[np.isfinite(z)][-20:]
            if len(z) >= 10: m[h] = z.mean(); T[h] = max(8 * m[h], 6)                     # 0.3 pip = 6
        c = np.abs(M[i]); hr = np.arange(END + 1) // 3600
        for t in np.nonzero(ok[i] & (c >= T[hr]))[0]:
            t = int(t)
            if t - last < 60 or t + 16 > END or any(x <= t + 1 <= y for x, y in no): continue
            last = t; out.append((i, t, 1 if M[i, t] > 0 else -1, float(c[t] / m[hr[t]])))
    return out
def quiet(v, i, t):
    """乙: t + 1〜t + 20 で、直前 5 秒の幅が 0.5 pip 未満になった最初の秒"""
    for x in range(t + 1, min(t + 20, END) + 1):
        z = v[i, max(x - 5, 0):x + 1]
        if len(z) == 6 and z.min() >= 0 and z.max() - z.min() < 10: return x
    return None
T = {k: [] for k in ('甲', '乙')}; seen = {}; info = []
for p in PAIRS:
    v = load(p); S = signals(v); seen[p] = (len(S), int((v >= 0).any(1).sum()))
    for i, t, g, k in S:
        w = v[i, max(t - 4, 0):t + 2]; hot = w.min() >= 0 and w.max() - w.min() >= 10; q = quiet(v, i, t); info.append((hot, None if q is None else q - t))
        for nm, x in (('甲', t + 1), ('乙', None if q is None else q + 1)):
            if x is None: continue
            r = {}
            for d in (-1, 0, 1, 2, 4, 9, 14, 19, 29):
                for n in (15, 30, 60):
                    if x + d + n <= END and v[i, x + d] >= 0 and v[i, x + d + n] >= 0: r[d, n] = -g * int(v[i, x + d + n] - v[i, x + d])
            T[nm].append((DAYS[i], p, t // 3600, k, ep(DAYS[i], 8, 0, JST) + x, -g, r))
    del v
def stat(R, n=15, d=0, worse=0):
    """[(日, 通貨, …)] -> (勝ち, 本数, 日数, 日の値の平均, z)"""
    G = {}; w = c = 0
    for r in R:
        if (d, n) in r[6]: x = r[6][d, n] >= 2 + worse; G.setdefault(r[0], []).append(x - be(r[1], n)); w += x; c += 1
    x = 100 * np.array([np.mean(y) for y in G.values()]) if G else np.array([np.nan]); return w, c, len(G), float(x.mean()), float(x.mean() / (x.std(ddof=1) / math.sqrt(len(x)))) if len(x) > 2 else float('nan')
def show(s): return f'{s[0]}/{s[1]} = {100*s[0]/max(s[1],1):.1f}%({s[2]} 日、{s[3]:+.1f}pt、z {s[4]:.1f})'
YEAR = dt.date(2025, 11, 14); PASS = {}
print('合図の数と、値のある日:', {p: x for p, x in seen.items()}, '| 直前 5 秒の幅が 0.5 pip 以上の合図 %.0f%%' % (100 * np.mean([h for h, _ in info])), '| 20 秒の間に静かになった合図 %.0f%%、待った秒の真ん中 %s' % (100 * np.mean([q is not None for _, q in info]), np.median([q for _, q in info if q is not None]) if any(q is not None for _, q in info) else '—'))
for nm, R in T.items():
    a = stat(R); b = stat([r for r in R if r[0] >= YEAR]); c = {p: stat([r for r in R if r[1] == p]) for p in PAIRS}; d = stat(R, worse=2); e = stat(R, d=2)
    ok = dict(a=a[3] >= 3 and a[4] >= 4 and a[2] >= 300, b=b[3] >= 3 and b[4] >= 2, c=all(x[3] >= 0 for x in c.values()) and sum(x[3] >= 2 for x in c.values()) >= 3, d=d[3] >= 1, e=e[3] >= 1); PASS[nm] = all(ok.values())
    print(f'\n== {nm}: (a) {show(a)}\n  (b) 最後の 1 年 {show(b)}\n  (c)', ' | '.join(f'{p} {show(x)}' for p, x in c.items()), f'\n  (d) 0.1 pip 悪い {show(d)}\n  (e) さらに 2 秒遅れ {show(e)}\n  {ok} →', '合格(仮)' if PASS[nm] else '惜しい' if ok['a'] and sum(ok.values()) == 4 else '不合格')
    print('  買う秒をずらす(15 秒):', ' | '.join(f'{x:+d} 秒 {show(stat(R, d=x))}' for x in (-1, 0, 1, 2, 4, 9, 14, 19, 29))); print('  長さ:', ' | '.join(f'{n} 秒 {show(stat(R, n))}' for n in (15, 30, 60)))
    print('  時間帯(日本):', ' | '.join(f'{(8 + h) % 24} 時台 {show(stat([r for r in R if r[2] == h]))}' for h in range(21))); print('  月:', ' '.join(f'{y}-{m:02d} {s[0]}/{s[1]}={s[3]:+.1f}' for y in (2025, 2026) for m in range(1, 13) for s in [stat([r for r in R if (r[0].year, r[0].month) == (y, m)])] if s[1]))
    print('  跳ねの大きさ:', ' | '.join(f'{x}〜{y} 倍 {show(stat([r for r in R if x <= r[3] < y]))}' for x, y in ((8, 10), (10, 15), (15, 1e9))), f'| 1 日の本数 {a[1] / max(a[2], 1):.1f}')
if opt('--pick') and WALK is None:
    R = sorted((r for r in T['乙'] if r[0] >= dt.date(2026, 1, 5) and (0, 15) in r[6]), key=lambda r: (r[0], r[4], r[1])); k = range(len(R)) if len(R) <= 300 else [int(i * len(R) / 300) for i in range(300)]
    if PASS['乙']: json.dump([[str(R[i][0]), R[i][1], R[i][4], R[i][5], R[i][6][0, 15]] for i in k], open(opt('--pick'), 'w')); print('\nDeriv で確かめる回:', len(k), 'を書いた(全部で', len(R), '回から)')
    else: print('\n乙が合格していないので、Deriv の確かめはしない')
if opt('--deriv') and WALK is None:
    K = {}
    for f in glob.glob(opt('--deriv').rstrip('/') + '/*.jsonl'):
        for l in open(f):
            j = json.loads(l)
            for s, v in zip(j['times'], j['prices']): K[j['s'][3:], int(s)] = float(v)
    G, H = {}, {}; w = c = 0
    for d, p, x, g, mv in json.load(open(opt('--pick'))):
        at = lambda s: next((K[p, s - i] for i in range(31) if (p, s - i) in K), None); a, b = at(x), at(x + 15)
        if None in (a, b): continue
        z = round(g * (b - a) / (.01 if p.endswith('JPY') else .0001), 4) >= .1 - 1e-9; G.setdefault(d, []).append(z - be(p, 15)); H.setdefault(d, []).append((mv >= 2) - be(p, 15)); w += z; c += 1
    m = [100 * np.mean([x for y in Z.values() for x in y]) for Z in (G, H)]; print(f'\nDeriv: {w}/{c} = {100*w/max(c,1):.1f}%、勝ち − 分岐の平均 {m[0]:+.1f}pt、同じ回の HistData {m[1]:+.1f}pt、差 {m[0]-m[1]:+.1f}pt →', '合格' if m[0] >= 2 and m[0] - m[1] >= -3 else '不合格')
