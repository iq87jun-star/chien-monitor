#!/usr/bin/env python3
"""Q274: 暗号資産の短い行き過ぎの戻りを、言葉の条件 5 つで買う形(Q262 の型が買う場面を言い換えたもの)。登録文面(ideas.csv の Q274)どおり、計算は 1 回
使い方: python3 -I -B q274_worded_crypto.py <BTC・ETH の表 npz(q254_unseen.py table)> <6 銘柄の表 npz> <q239_build_table.py の npz> [--s1 1 秒ごとの値の置き場] [--picks Q262 の買った回 npz] [--flip 種]
値 = その分に始まる足の始値(無ければ直前 10 分以内の終値)。時刻は 5 分ごと。勝ちは BTC・ETH = 0.01 ドル以上(同値は負け)、6 銘柄 = 同値を除く"""
import sys, os, glob, datetime as dt
sys.dont_write_bytecode = True
import numpy as np
A = sys.argv[1:]; opt = lambda k: A[A.index(k) + 1] if k in A else None; FLIP = opt('--flip'); D = dt.date; U = dt.timezone.utc
Z0 = D(2017, 8, 1); T0 = int(dt.datetime(2017, 8, 1, tzinfo=U).timestamp()) // 60; SIX = ('XRP', 'LTC', 'BNB', 'ADA', 'DOGE', 'SOL'); TWO = ('BTC', 'ETH'); Z = {**{k: v for k, v in np.load(A[0]).items()}, **{k: v for k, v in np.load(A[1]).items()}}
N = len(Z['BTC_o']); ND = N // 1440 + 3; dn = lambda *a: (D(*a) - Z0).days
def value(o, c):
    has = o >= 0; i = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, i, -10**9)); prev = np.r_[-10**9, last[:-1]]; v = np.where(has, o, -1); m = ~has & (i - prev <= 10); v[m] = c[prev[m]]; return v
def past20(x, ok, day):
    """区切りの日ごとに、直前 20 日分(読めた分が 300 以上ある日。その日は含まない)の平均"""
    g = ok & np.isfinite(x); n = np.bincount(day[g], minlength=ND); s = np.bincount(day[g], x[g], minlength=ND); q = np.flatnonzero(n >= 300); r = np.full(ND, np.nan)
    cs, cn = np.r_[0, np.cumsum(s[q])], np.r_[0, np.cumsum(n[q])]; j = np.searchsorted(q, np.arange(ND)); k = j >= 20; r[k] = (cs[j[k]] - cs[j[k] - 20]) / (cn[j[k]] - cn[j[k] - 20]); return r
def rsi(x):
    """ワイルダーの RSI(14)。x = 値の列(足の無い所は詰める)"""
    d = np.diff(x, prepend=x[0]).astype(float).tolist(); a = b = 0.0; r = [float('nan')] * len(d); f = 13 / 14; h = 1 / 14
    for i, y in enumerate(d):
        a *= f; b *= f
        if y > 0: a += y * h
        else: b -= y * h
        if i >= 14 and a + b > 1e-12: r[i] = 100 * a / (a + b)
    return np.array(r)
TT = np.arange(N); M = TT % 1440; OK = (M >= 1380) | (M <= 1190); DAY = (TT + 60) // 1440; WE = ((np.arange(ND) + 1) % 7) >= 5; HR = ((TT + 540) % 1440) // 60; YR = np.array([(Z0 + dt.timedelta(days=int(i))).year for i in range(ND)])
SGN = None if FLIP is None else np.random.default_rng(int(FLIP)).choice((-1, 1), N)
def prep(p):
    v = value(Z[p + '_o'], Z[p + '_c'])
    if SGN is not None:   # 作り物: 1 分ごとの動きの向きをくじで決め直す(どの銘柄も同じくじ)
        g = np.flatnonzero(v > 0); x = np.log(v[g]); y = x[0] + np.r_[0, np.cumsum(np.diff(x) * SGN[g[1:]])]; v = v.copy(); v[g] = np.round(np.exp(y))
    lv = np.log(np.where(v > 0, v, np.nan)); a1 = np.abs(np.diff(lv, prepend=np.nan)); sig = past20(a1, OK, DAY); g = np.flatnonzero(v >= 0); r = np.full(N, np.nan); r[g] = rsi(v[g]); return dict(v=v, lv=lv, sig=sig, rsi=r, a1=a1)
def mv(s, k):
    if k not in s: r = np.full(N, np.nan); r[k:] = s['lv'][k:] - s['lv'][:-k]; s[k] = r
    return s[k]
P = {p: prep(p) for p in TWO + SIX}
F = np.load(A[2]); f0 = int(F['t0']); ao, ac = F['AUDUSD_o'].astype(np.int64), F['AUDUSD_c'].astype(np.int64); av = value(ao, ac); off = T0 - f0; av = np.r_[av, np.full(max(0, off + N - len(av)), -1)][off:off + N]; al = np.log(np.where(av > 0, av, np.nan))
wd = (TT // 1440 + 1) % 7; jd = (TT + 540) // 1440; hol = np.array([(x.month, x.day) in ((12, 24), (12, 25), (12, 31), (1, 1)) for x in (Z0 + dt.timedelta(days=int(k)) for k in range(int(jd.max()) + 1))]); aok = OK & ~((wd == 5) | ((wd == 6) & (M < 1380)) | ((wd == 4) & (M >= 1380))) & ~hol[jd]
asig = past20(np.abs(np.diff(al, prepend=np.nan)), aok, DAY); am = np.full(N, np.nan); am[15:] = (al[15:] - al[:-15]); am = am / (asig[DAY] * 15 ** .5)
def conds(p, line=20):
    """5 分ごとの時刻で、(1)〜(5) を満たすか(列)と、買う向き"""
    s, q = P[p], P['ETH' if p == 'BTC' else 'BTC']; T = np.arange(0, N, 5); T = T[(T >= 1440) & OK[T]]; r = s['rsi'][T] - 50; u = np.sign(r); g = np.isfinite(r) & (s['v'][T] >= 0) & np.isfinite(s['sig'][DAY[T]]) & np.isfinite(mv(s, 1440)[T]) & np.isfinite(mv(s, 1)[T]) & np.isfinite(mv(q, 1)[T]); T, r, u = T[g], r[g], u[g]
    C = np.stack([np.abs(r) >= line, mv(s, 1)[T] * u / s['sig'][DAY[T]] >= .5, mv(q, 1)[T] * u > 0, mv(s, 1440)[T] * u <= 0, ~(am[T] * u > .5)], 1); return T, -u, C
def play(p, T, s, L=5, late=0):
    """(区切りの日, 勝ち, 残すか, 時刻, 向き)。6 銘柄は同値を除く"""
    v = P[p]['v']; g = (T + L + late < N); T, s = T[g], s[g]; e, x = v[T + late], v[T + L + late]; g = (e >= 0) & (x >= 0); T, s, e, x = T[g], s[g], e[g], x[g]; y = s * (x - e); k = np.ones(len(T), bool) if p in TWO else y != 0; w = y >= (10**6 if p in TWO else 1); return DAY[T[k]], w[k], T[k], s[k]
def coll(ps, sel, L=5, late=0, line=20, a=None, b=None, every=None):
    """選び方 sel(条件の表 → 真偽)で買った全部。返り値 = 日・勝ち・銘柄・時刻・向き"""
    O = []
    for p in ps:
        T, s, C = conds(p, line); k = sel(C); d, w, t, q = play(p, T[k], s[k], L, late); g = (d >= a) & (d < b); O.append((d[g], w[g], np.full(g.sum(), p), t[g], q[g]))
    return [np.concatenate(x) for x in zip(*O)]
def z(d, w, m): n = np.bincount(d, minlength=ND); h = np.bincount(d, w, minlength=ND); r = h - m * n; q = float((r * r).sum()); return float(r.sum() / q ** .5) if q else float('nan')
def tx(R, m=1 / 1.9): d, w = R[0], R[1]; return '%d/%d = %.2f%%(z %.1f)' % (w.sum(), len(w), 100 * w.mean() if len(w) else float('nan'), z(d, w, m))
rt = lambda R, g=None: 100 * (R[1] if g is None else R[1][g]).mean() if (len(R[1]) if g is None else g.sum()) else float('nan'); al5 = lambda C: C.all(1); B1, B2 = dn(2021, 1, 1), dn(2026, 12, 30); E6 = dn(2026, 12, 1); L3 = dn(2023, 12, 1); BE = 100 / 1.9
yrs = lambda R: ' '.join('%d:%.1f(%d)' % (y, rt(R, YR[R[0]] == y), (YR[R[0]] == y).sum()) for y in sorted(set(YR[R[0]].tolist())))
two = lambda sel=al5, **k: coll(TWO, sel, a=k.pop('a', B1), b=k.pop('b', B2), **k); six = lambda sel=al5, **k: coll(SIX, sel, a=k.pop('a', B1), b=k.pop('b', E6), **k)
if __name__ == '__main__':
    R = two(); X = two(late=1); S = six(); g26 = YR[R[0]] == 2026; print('===== 判定\nBTC・ETH 2021-01-01〜2026-12-29:', tx(R), '| 年', yrs(R)); print('  1.80 倍の分岐 55.56%% との差 %+.2fpt | 1 分遅れ' % (rt(R) - 100 / 1.8), tx(X), '| 2026 年 %.2f%%(%d)' % (rt(R, g26), g26.sum()), '| 直近 3 年 %.2f%%(%d)' % (rt(R, R[0] >= L3), (R[0] >= L3).sum()), '直近 12 か月 %.2f%%(%d)' % (rt(R, R[0] >= dn(2025, 12, 30)), (R[0] >= dn(2025, 12, 30)).sum()))
    pc = {p: rt(S, S[2] == p) for p in SIX}; print('6 銘柄 2021-01〜2026-11(同値は除く):', tx(S, .5), '|', ' '.join('%s %.2f%%(%d)' % (p, pc[p], (S[2] == p).sum()) for p in SIX), '| 直近 3 年 %.2f%%(%d)' % (rt(S, S[0] >= L3), (S[0] >= L3).sum()), '| 年', yrs(S))
    Q = six(lambda C: C[:, 0] & ~C.all(1)); pa, pb = rt(S) / 100, rt(Q) / 100; var = lambda R, m: float(((np.bincount(R[0], R[1], minlength=ND) - m * np.bincount(R[0], minlength=ND)) ** 2).sum()) / len(R[1]) ** 2; df, zd = 100 * (pa - pb), (pa - pb) / (var(S, pa) + var(Q, pb)) ** .5; print('  (1) だけの時', tx(Q, .5), '差 %+.2fpt z %.1f' % (df, zd))
    c = (rt(R) >= BE + 3 and z(R[0], R[1], 1 / 1.9) >= 4 and len(R[1]) >= 5000, rt(R, g26) >= BE + 1, rt(S) >= 54 and z(S[0], S[1], .5) >= 6 and sum(x >= 52.6 for x in pc.values()) >= 5 and rt(S, S[0] >= L3) >= 53, df >= 1.5 and zd >= 3, rt(X) >= BE + 1); near = rt(R) >= BE + 2 and rt(S) >= 54 and z(S[0], S[1], .5) >= 6
    print('  (a) %s (b) %s (c) %s (d) %s (e) %s → %s' % (*c, '合格(仮)' if all(c) else '惜しい' if near else '不合格'))
    print('\n===== 並べるだけ(BTC・ETH、6 銘柄は同値を除く)'); print('  銘柄', ' '.join('%s %.2f%%(%d)' % (p, rt(R, R[2] == p), (R[2] == p).sum()) for p in TWO), '| 平日 %.2f%%(%d) 土日 %.2f%%(%d)' % (rt(R, ~WE[R[0]]), (~WE[R[0]]).sum(), rt(R, WE[R[0]]), WE[R[0]].sum()), '| 6 銘柄 平日 %.2f 土日 %.2f' % (rt(S, ~WE[S[0]]), rt(S, WE[S[0]])), '| 上 %.2f%%(%d) 下 %.2f%%(%d)' % (rt(R, R[4] > 0), (R[4] > 0).sum(), rt(R, R[4] < 0), (R[4] < 0).sum()))
    n = np.bincount(R[0], minlength=ND)[B1:B2]; dy = np.bincount(R[0], np.where(R[1], .9, -1), minlength=ND)[B1:B2]; d8 = np.bincount(R[0], np.where(R[1], .8, -1), minlength=ND)[B1:B2]; dd = lambda x: float((np.maximum.accumulate(np.r_[0, np.cumsum(x)]) - np.r_[0, np.cumsum(x)]).max()); print('  1 日の本数 真ん中 %d・最大 %d・0 本の日 %.0f%% | 1 年の損益(掛け金の倍) 1.90 倍 %+.0f 1.80 倍 %+.0f | いちばん深い落ち込み %.0f / %.0f' % (np.median(n), n.max(), 100 * (n == 0).mean(), dy.sum() / (len(n) / 365.25), d8.sum() / (len(n) / 365.25), dd(dy), dd(d8)))
    print('  時間帯(日本)', ' '.join('%d時 %.0f(%d)' % (h, rt(R, HR[R[3]] == h), (HR[R[3]] == h).sum()) for h in range(24) if (HR[R[3]] == h).any()))
    for L in (1, 3): print('  %d 分' % L, tx(two(L=L)), '1 分遅れ', tx(two(L=L, late=1)), '6 銘柄', tx(six(L=L), .5))
    nm = ('RSI', '最後の 1 分', 'もう片方', '24 時間は逆', '豪ドル')
    for i in range(5): sel = lambda C, i=i: np.delete(C, i, 1).all(1); print('  条件を外す: %s →' % nm[i], tx(two(sel)), '2026 年 %.2f%%' % (lambda r: rt(r, YR[r[0]] == 2026))(two(sel)), '6 銘柄', tx(six(sel), .5))
    for l in (15, 25): print('  RSI の線 %d/%d' % (50 + l, 50 - l), tx(two(line=l)), '2026 年 %.2f%%' % (lambda r: rt(r, YR[r[0]] == 2026))(two(line=l)), '6 銘柄', tx(six(line=l), .5))
    print('  RSI だけ(ほかの条件は問わない)', tx(two(lambda C: C[:, 0])), '6 銘柄', tx(six(lambda C: C[:, 0]), .5)); print('  RSI は満たし、残りのどれかを満たさない', tx(two(lambda C: C[:, 0] & ~C.all(1))))
    a1 = {p: np.r_[0, np.cumsum(np.nan_to_num(P[p]['a1']))] for p in TWO}; q = np.array([((a1[p][t - 14] - a1[p][t - 14 - 1440]) / 1440) / ((a1[p][t - 14] - a1[p][t - 14 - 40320]) / 40320) for p, t in zip(R[2], R[3])]); print('  静か(比 ≤ 1.25) %.2f%%(%d) 荒れ %.2f%%(%d) | 静かな土日 %.2f%%(%d)' % (rt(R, q <= 1.25), (q <= 1.25).sum(), rt(R, q > 1.25), (q > 1.25).sum(), rt(R, (q <= 1.25) & WE[R[0]]), ((q <= 1.25) & WE[R[0]]).sum()))
    if opt('--picks'):
        z_ = np.load(opt('--picks')); o12 = T0 - int(dt.datetime(2012, 1, 1, tzinfo=U).timestamp()) // 60; K = {(TWO[int(y)], int(t) - o12): int(s) for t, s, y in zip(z_['t'], z_['s'], z_['sy'])}; hit = np.array([K.get((p, int(t))) == int(s) for p, t, s in zip(R[2], R[3], R[4])]); print('  Q262 の型も買った回 %.2f%%(%d) 買わなかった回 %.2f%%(%d) | 型の回のうち、この形も買った割合 %.1f%%' % (rt(R, hit), hit.sum(), rt(R, ~hit), (~hit).sum(), 100 * hit.sum() / len(K)))
    if opt('--s1'):
        for p in TWO:
            f = [np.load(x) for x in sorted(glob.glob(os.path.join(opt('--s1'), p + 'USDT-1s-*.npz')))]; t0 = int(f[0]['t0']); o = np.concatenate([x['o'] for x in f]); g = R[2] == p; T = (R[3][g] + T0) * 60 - t0; s = R[4][g]; k = (T >= 0) & (T + 400 < len(o)); T, s = T[k], s[k]
            print('  1 秒ごとの値 %s(%d 回)' % (p, len(T)), ' '.join('+%d秒 %.1f' % (j, 100 * np.mean([(s * (o[T + j + 300] - o[T + j]) >= 1)[(o[T + j] >= 0) & (o[T + j + 300] >= 0)].mean()])) for j in (0, 1, 2, 3, 5, 10, 30, 60)))
