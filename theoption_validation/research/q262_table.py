#!/usr/bin/env python3
"""Q262 の 1 段目: 手がかりの表を銘柄ごとに作る(float32)。登録文面(ideas.csv の Q262)どおり。行 = 買うかを決める時刻 = UTC の分が 5 の倍数で、買える時間・値がある・買う分の幅が広くない。
手がかりは時刻 t までの値だけ(t の値 = t に始まる足の始値。出来高と成り行きの偏りは t−1 に始まる足まで。5 分足は t で終わる足まで)。買える時間・除く日・区切りの日は q250_burst.py の eligible をそのまま使う。
使い方: python -I -B q262_table.py <fx|cr> <q239_build_table.py の npz> <q251_flow.py table の npz> <to_live.py のある場所> <出力フォルダー> [くじの種 この年から]
くじの種を付けると、1 分ごとの動きの向きをくじで決め直した作り物の値(幅・足の有無・出来高はそのまま。成り行きの偏りは動きと一緒に裏返す。どの銘柄も同じくじ)で同じ表を作る。先の値を見ていないかの確かめ用"""
import sys, os, datetime as dt
from zoneinfo import ZoneInfo
sys.dont_write_bytecode = True
import numpy as np
from scipy.signal import lfilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from q250_burst import eligible, FX, CR, Z0
D = dt.date; U = dt.timezone.utc; N = (D(2027, 1, 1) - Z0).days * 1440; ND = N // 1440 + 2; OFF = {'fx': 0, 'cr': (D(2017, 8, 1) - Z0).days * 1440}   # 分は全部 2012-01-01 00:00 UTC から
MV = (1, 2, 3, 5, 10, 15, 30, 60, 120, 240, 480, 1440); VO = (5, 15, 60, 240, 1440); HL = (15, 60, 240, 1440); OT = (1, 5, 15, 60); QV = (5, 15, 60); LEN = (1, 3, 5)
def value(o, c):
    """時刻 t の値 = t に始まる足の始値。無ければ直前 10 分以内の最後の終値。無ければ −1(Q250 と同じ)"""
    has = o >= 0; idx = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, idx, -10**9)); prev = np.r_[-10**9, last[:-1]]; v = np.where(has, o, -1); m = ~has & (idx - prev <= 10); v[m] = c[prev[m]]; return v
def flip(o, c, S):
    """作り物の値: 値の列の 1 分ごとの動き(対数)に、1 つずつくじの向きを掛けて積み直す。次の分に足が無い所は、始値 → 終値と、終値 → 次の足の始値を、別のくじにする(1 つのくじだと、足の無い所だけ元の値の癖が残る)。全体の高さは、いちばん低い所を 30 万(最小の桁)にそろえる(低くなりすぎると、丸めだけで戻りやすい値になる)"""
    h = np.flatnonzero(o >= 0); a, b, s = np.log(o[h]), np.log(c[h]), S[h]; near = np.diff(h) == 1; x = np.r_[0, np.cumsum(np.where(near, s[:-1] * np.diff(a), s[:-1] * (b - a)[:-1] + S[h[1:] - 1] * (a[1:] - b[:-1])))]; x += np.log(3e5) - x.min(); O = np.full(len(o), -1, np.int64); C = O.copy(); O[h] = np.rint(np.exp(x)); C[h] = np.maximum(1, np.rint(np.exp(x + s * (b - a)))); return O, C
def past20(x, ok, day):
    """区切りの日ごとに、直前の 20 日分(読めた分が 300 以上ある日。その日は含まない)の x の平均。そろわない日は nan"""
    g = ok & np.isfinite(x); n = np.bincount(day[g], minlength=ND); s = np.bincount(day[g], x[g], minlength=ND); q = np.flatnonzero(n >= 300); cs, cn = np.r_[0, np.cumsum(s[q])], np.r_[0, np.cumsum(n[q])]; j = np.searchsorted(q, np.arange(ND)); r = np.full(ND, np.nan); k = j >= 20; r[k] = (cs[j[k]] - cs[j[k] - 20]) / (cn[j[k]] - cn[j[k] - 20]); return r
def point20(x, ok, day, pct):
    """同じ 20 日分の x の点(Q250・Q254 の「大きい動き」の線)"""
    T = np.flatnonzero(ok & np.isfinite(x)); a, d = x[T], day[T]; cut = np.flatnonzero(np.r_[True, d[1:] != d[:-1], True]); q = np.flatnonzero(np.diff(cut) >= 300); r = np.full(ND, np.inf)
    for i, y in enumerate(d[cut[:-1]]):
        j = np.searchsorted(q, i)
        if j >= 20: r[y] = np.percentile(np.concatenate([a[cut[k]:cut[k + 1]] for k in q[j - 20:j]]), pct)
    return r
class Ser:
    def __init__(s, Z, p, kind, S=None):
        o, c = Z[p + '_o'].astype(np.int64), Z[p + '_c'].astype(np.int64); s.p, s.off, n = p, OFF[kind], len(o); s.u = 2 if kind == 'fx' else 1; g = None if S is None else S[s.off:s.off + n]
        if g is not None: o, c = flip(o, c, g)
        s.n, s.v = n, value(o, c); s.ok, s.day, _ = eligible(p, n, s.off); s.wide = np.zeros(n, bool); s.src = np.where(o >= 0, 1, 0).astype(np.int8)
        if kind == 'fx': w, s.src = Z[p + '_w'].astype(float), Z[p + '_s'].astype(np.int8); med = float(np.median(w[(np.arange(n) % 60 == 0) & (s.src == 1)])); s.wide = w > 3 * med; s.sp = np.where(s.src == 1, w / med, np.where(s.src == 2, 1.0, np.nan))   # 幅の無い日(Deriv の足)は「ふつう」= 1、足の無い分は空
        else: s.q, b = Z[p + '_q'], Z[p + '_b']; s.b = b if g is None else np.where(g < 0, s.q - b, b)
        s.lv = np.log(np.where(s.v > 0, s.v, np.nan)); s.a1 = np.abs(np.r_[np.nan, np.diff(s.lv)]); s.sig = past20(s.a1, s.ok, s.day)
    def move(s, T, k):
        """直前 k 分の動き ÷(ふだんのぶれ × √k)。T はこの銘柄の配列での分"""
        g = (T >= k) & (T < s.n); a = np.where(g, T, k); r = (s.lv[a] - s.lv[a - k]) / (s.sig[s.day[a]] * k ** .5); r[~g] = np.nan; return r
def ext(x, m, f):
    """直前 m 個(自分を含む)の最小・最大"""
    r = x.copy(); w = 1
    while 2 * w <= m: r[w:] = f(r[w:], r[:-w]); w *= 2
    if m > w: r[m - w:] = f(r[m - w:], r[:-(m - w)])
    return r
def rsi_bb(x):
    """終値の列(古い順、足の無い所は詰める)の RSI(14、ワイルダーのならし)とボリンジャー %B(20、±2σ)。Q031・Q033 と同じ定義"""
    d = np.r_[0, np.diff(x)].astype(float); a = [1, -13 / 14]; g, l = lfilter([1 / 14], a, np.maximum(d, 0)), lfilter([1 / 14], a, np.maximum(-d, 0)); s = g + l; rsi = np.full(len(x), np.nan); k = s > 1e-12; rsi[k] = 100 * g[k] / s[k]; rsi[:14] = np.nan
    c1, c2 = np.r_[0, np.cumsum(x)], np.r_[0, np.cumsum(x * x)]; m, q = c1[20:] - c1[:-20], c2[20:] - c2[:-20]; sd = np.sqrt(np.maximum(20 * q - m * m, 0)) / 20; bb = np.full(len(x), np.nan); k = sd > 0; bb[19:][k] = (x[19:] - m / 20 + 2 * sd)[k] / (4 * sd[k]); return rsi, bb   # 整数のまま積むので、桁あふれしても差は正しい
def clock(tz):
    """UTC の 1 時間ごとの、その時計のずれ(分)"""
    z = ZoneInfo(tz); e = dt.datetime(2012, 1, 1, tzinfo=U); return np.array([int((e + dt.timedelta(hours=h)).astimezone(z).utcoffset().total_seconds()) // 60 for h in range(N // 60 + 48)])
def others(ZF, S):
    """5 分の格子での、通貨の直前 1・5・15・60 分の動き(USDJPY・EURUSD・AUDUSD・円の 5 通貨の平均)"""
    G = np.arange(0, N, 5); M = {}
    for p in FX: s = Ser(ZF, p, 'fx', S); M[p] = [s.move(G, k) for k in OT]
    o = {}
    for i, k in enumerate(OT):
        Y = np.stack([M[p][i] for p in FX if p.endswith('JPY')]); c = np.isfinite(Y).sum(0); o[('円5', k)] = np.where(c > 0, np.where(np.isfinite(Y), Y, 0).sum(0) / np.maximum(c, 1), np.nan)
        for p in ('USDJPY', 'EURUSD', 'AUDUSD'): o[(p, k)] = M[p][i]
    return o
def main(kind, fx, cr, ops, out, seed=None, y0=None):
    sys.path.insert(0, ops); import to_live
    S = None if seed is None else (np.random.default_rng(int(seed)).integers(0, 2, N) * 2 - 1); ZF, ZC = np.load(fx), np.load(cr); O = others(ZF, S); LD, NY = clock('Europe/London'), clock('America/New_York'); dl = [Z0 + dt.timedelta(days=i) for i in range(ND)]; gt = np.array([to_live.is_gotobi(d) for d in dl]); me = np.array([to_live.gotobi_kind(d) == 'eom' for d in dl]); os.makedirs(out, exist_ok=True)
    P = FX if kind == 'fx' else CR; Z = ZF if kind == 'fx' else ZC; twin = {}
    if kind == 'cr': twin = {CR[1 - i]: [s.move(np.arange(0, s.n, 5), k) for k in OT] for i, s in enumerate(Ser(Z, p, kind, S) for p in CR)}   # もう片方の動き(5 分の格子)
    for ip, p in enumerate(P):
        s = Ser(Z, p, kind, S); v, n = s.v, s.n; T = np.arange(0, n, 5); T = T[s.ok[T] & (v[T] >= 0) & ~s.wide[T] & np.isfinite(s.sig[s.day[T]]) & (T >= 1440)]
        if y0: T = T[s.day[T] >= (D(int(y0), 1, 1) - Z0).days]
        A = T + s.off; sg = s.sig[s.day[T]]; e = v[T]; F = {}
        for k in MV: F['動き%d' % k] = s.move(T, k)
        cs, cn = np.cumsum(np.where(np.isfinite(s.a1), s.a1, 0)), np.cumsum(np.isfinite(s.a1))
        for k in VO: c = cn[T] - cn[T - k]; F['ぶれ%d' % k] = np.where(c > 0, (cs[T] - cs[T - k]) / np.maximum(c, 1), np.nan) / sg
        B = v[:n // 5 * 5].reshape(-1, 5); lo, hi = np.where(B >= 0, B, 1 << 60).min(1), B.max(1)
        for k in HL: a, b = np.minimum(ext(lo, k // 5, np.minimum)[T // 5 - 1], e), np.maximum(ext(hi, k // 5, np.maximum)[T // 5 - 1], e); F['位置%d' % k] = np.where(b > a, (e - a) / np.maximum(b - a, 1), np.nan)
        for nm, st in (('1分足', 1), ('5分足', 5)): I = np.arange(0, n, st); I = I[v[I] >= 0]; r, b = rsi_bb(v[I]); j = np.searchsorted(I, T); F['RSI' + nm], F['BB' + nm] = r[j], b[j]
        for nm, w, c in ((('区切り50pip', 1000, 20),) if kind == 'fx' else (('区切り1000ドル', 10**5, 100), ('区切り100ドル', 10**4, 100))): d = (e + w // 2) % w - w // 2; F[nm + 'の向きつき'], F[nm + 'の距離'] = d / c, np.abs(d) / c   # プラス = 区切りの上にいる
        jm, lm, nm_ = (A + 540) % 1440, (A + LD[A // 60]) % 1440, (A + NY[A // 60]) % 1440; F['時計JST'], F['時計ロンドン'], F['時計NY'] = jm, lm, nm_; dy = s.day[T]; F['曜日'], F['ゴトー日'], F['月末'] = (dy + 6) % 7, gt[dy], me[dy]
        if kind == 'fx': F['値幅'] = s.sp[T]
        for q in ('USDJPY', 'EURUSD', 'AUDUSD', '円5'):
            for k in OT: F['%sの動き%d' % (q, k)] = O[(q, k)][A // 5]
        if kind == 'fx':
            for k in OT: F['平均からの外れ%d' % k] = s.move(T, k) - O[('円5', k)][A // 5]
        else:
            Q, W = np.r_[0, np.cumsum(s.q)], np.r_[0, np.cumsum(s.b)]; mq = past20(s.q, s.ok, s.day)[dy]   # Q[t] = t−1 に始まる足までの合計
            for k in QV: F['出来高%d' % k] = (Q[T] - Q[T - k]) / k / mq
            for k in OT: a = Q[T] - Q[T - k]; F['成り行き%d' % k] = np.where(a > 1e-6, 2 * (W[T] - W[T - k]) / np.maximum(a, 1e-6) - 1, np.nan)
            for i, k in enumerate(OT): x = twin[p][i][T // 5]; F['もう片方の動き%d' % k] = x; F['2つの平均からの外れ%d' % k] = (s.move(T, k) - x) / 2
        F['銘柄'] = np.full(len(T), ip); X = np.stack([np.asarray(x, np.float32) for x in F.values()], 1); assert X.dtype == np.float32 and len(X) == len(T)
        r15 = np.where(np.arange(n) >= 15, s.lv - np.r_[np.full(15, np.nan), s.lv[:-15]], np.nan); th = point20(np.abs(r15), s.ok, s.day, 90)[dy]; x = r15[T]; big = np.isfinite(x) & (np.abs(np.where(np.isfinite(x), x, 0)) >= th) & (x != 0)   # Q254 の A(直前 15 分・上位 10%)の戻る側
        kw = np.where((jm >= 585) & (jm <= 606), 1, np.where((jm >= 530) & (jm <= 546), 2, np.where((lm >= 940) & (lm <= 970), 3, 0))); vv, ww = np.r_[v, np.full(20, -1)], np.r_[s.wide, np.zeros(20, bool)]
        np.save(os.path.join(out, p + '_X.npy'), X); np.savez(os.path.join(out, p + '_m.npz'), t=A.astype(np.int32), day=dy.astype(np.int16), e=e.astype(np.int32), **{'x%d' % L: vv[T + L].astype(np.int32) for L in LEN}, d0=vv[T + 1].astype(np.int32), **{'d%d' % L: vv[T + 1 + L].astype(np.int32) for L in LEN}, w1=ww[T + 1], kw=kw.astype(np.int8), A=np.where(big, -np.sign(np.where(big, x, 0)), 0).astype(np.int8), src=s.src[T], jm=jm.astype(np.int16), u=np.array(s.u)); open(os.path.join(out, 'names_%s.txt' % kind), 'w', encoding='utf-8').write('\n'.join(F) + '\n')
        print(p, '行', len(T), '手がかり', X.shape[1], '最初', dl[dy[0]], '最後', dl[dy[-1]], '空の割合が 1%% を超える手がかり: %s' % ' '.join('%s %.0f%%' % (k, 100 * q) for k, q in zip(F, np.isnan(X).mean(0)) if q > .01), flush=True)
if __name__ == '__main__': main(*sys.argv[1:8])
