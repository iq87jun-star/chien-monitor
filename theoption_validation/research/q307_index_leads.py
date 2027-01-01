#!/usr/bin/env python3
"""Q307: 株価指数(S&P500・日経平均)が先に動いた時、通貨は遅れて付いてくるか(甲)/指数が動いていないのに通貨だけが大きく動いた時は戻るか(乙)。登録文面(ideas.csv の Q307)どおり、計算は 1 回。
使い方: python3 -I -B q307_index_leads.py <q239_build_table.py の npz> <q238_build_table.py の置き場(SPXUSD.npz・JPXJPY.npz)> <出力フォルダー> [指数をずらす日数(作り物の確かめ用)]"""
import sys, os, json, datetime as dt, importlib.util
from concurrent.futures import ProcessPoolExecutor
import numpy as np
sys.dont_write_bytecode = True; sp = importlib.util.spec_from_file_location('b250', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'q250_burst.py')); B = importlib.util.module_from_spec(sp); sp.loader.exec_module(B)
D = dt.date; U = dt.timezone.utc; FX = B.FX; Z0, ND = B.Z0, B.ND; IDX = ('SPXUSD', 'JPXJPY'); WIN = (1, 5, 15, 60); PCT = (97, 99); LEN = (1, 3, 5, 15); SES = B.SES; RHO, LAG = .3, .25; IT0 = int(dt.datetime(2011, 1, 1, tzinfo=U).timestamp()) // 60 - int(dt.datetime(2012, 1, 1, tzinfo=U).timestamp()) // 60
SETS = {**{p: (p,) for p in FX}, '円の5': FX[:5], '為替7': FX}; SP = (D(2012, 1, 1), D(2020, 1, 1), D(2023, 11, 13), D(2026, 11, 13)); FORM = ('甲', '乙', '乙の残り')
def be(p, L): return 1 / (1.95 if p == 'USDJPY' and L == 1 else 1.85 if L == 15 else 1.90)
def before(o, c, near):
    """その分より前に始まった最後の足の終値(near 分以内。無ければ −1)"""
    has = o >= 0; i = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, i, -10**9)); prev = np.r_[-10**9, last[:-1]]; return np.where(i - prev <= near, c[np.maximum(prev, 0)], -1)
def index(folder, x, n, off, shift=0):
    """指数の (直前の値〔2 分以内〕, 直前の値〔10 分以内〕)を、為替の表の分(最初の分 off、n 個)にそろえて返す"""
    Z = np.load(os.path.join(folder, x + '.npz')); o, c = Z['o'].astype(np.int64), Z['c'].astype(np.int64); a, b = before(o, c, 2), before(o, c, 10); k = np.arange(n) + off - IT0 - shift * 1440; g = (k >= 0) & (k < len(o)); k = np.clip(k, 0, len(o) - 1); return np.where(g, a[k], -1), np.where(g, b[k], -1)
def known(t):
    """知っている形の時刻(買わない): 日本 8:50〜9:06・9:45〜10:06、ロンドン 15:40〜16:10"""
    m = (t + 540) % 1440; k = ((m >= 530) & (m <= 546)) | ((m >= 585) & (m <= 606)); u = t // 1440; d = np.arange(int(u.min()), int(u.max()) + 1); bst = np.array([(x := Z0 + dt.timedelta(days=int(i))) and B_bst(x) for i in d]); l = (t + 60 * bst[u - d[0]]) % 1440; return k | ((l >= 940) & (l <= 970))
def B_bst(d):
    f = lambda m: (lambda x: x - dt.timedelta(days=(x.weekday() + 1) % 7))(D(d.year, m, 31)); return f(3) <= d < f(10)
def one(a):
    """[指数, 形(甲・乙・乙の残り), 窓, 点, 長さ, 時間帯 3, 日] ごとの (回数, 付いていく側の勝ち, 逆の側の勝ち, 1 分遅れの回数, 同 付いていく, 同 逆)"""
    f, folder, p, shift = a; v, wide, off, u = B.load(f, p); n0 = len(v); Z = np.load(f); pb = before(Z[p + '_o'].astype(np.int64), Z[p + '_c'].astype(np.int64), 10); ok, day, ses = B.eligible(p, n0, off); v = np.r_[v, np.full(40, -1)]; wide = np.r_[wide, np.zeros(40, bool)]; R = np.zeros((6, 2, 3, 4, 2, 4, 3, ND), np.int32); kn = known(np.arange(n0) + off); used = {}
    for ix, x in enumerate(IDX):
        near, far = index(folder, x, n0, off, shift)
        for iw, W in enumerate(WIN):
            T = np.flatnonzero(ok); T = T[T >= W]; g = (near[T] > 0) & (far[T - W] > 0) & (pb[T] > 0) & (pb[T - W] > 0); T = T[g]; rx, rp = np.log(near[T] / far[T - W]), np.log(pb[T] / pb[T - W]); dd = day[T]; cut = np.flatnonzero(np.r_[True, dd[1:] != dd[:-1], True]); nd = len(cut) - 1; q = np.flatnonzero(np.diff(cut) >= 300)
            add = lambda z: np.add.reduceat(z, cut[:-1]); sxy, sxx, syy = add(rx * rp), add(rx * rx), add(rp * rp); be_, ro = np.zeros(nd), np.zeros(nd); tx, tp = np.full((2, nd), np.inf), np.full((2, nd), np.inf); ax, ap = np.abs(rx), np.abs(rp)
            for i in range(nd):
                j = np.searchsorted(q, i)   # q[:j] = この日より前の、300 分以上ある日
                if j < 20: continue
                k = q[j - 20:j]; X, P, Y = sxx[k].sum(), syy[k].sum(), sxy[k].sum(); m = np.concatenate([np.arange(cut[e], cut[e + 1]) for e in k])
                if X > 0 and P > 0: be_[i], ro[i] = Y / X, Y / (X * P) ** .5
                tx[:, i] = np.percentile(ax[m], PCT); tp[:, i] = np.percentile(ap[m], PCT)
            di = np.repeat(np.arange(nd), np.diff(cut)); m = be_[di] * rx; tie = np.abs(ro[di]) >= RHO; used[(x, W)] = (int((np.abs(ro) >= RHO).sum()), nd)
            for iq in range(2):
                A = tie & (ax >= tx[iq][di]) & (m != 0) & (np.sign(m) * rp <= LAG * np.abs(m)); big = tie & (ap >= tp[iq][di]) & (rp != 0); alone = np.sign(rp) * m <= LAG * ap
                for ifo, (pick, s_) in enumerate(((A, m), (big & alone, rp), (big & ~alone, rp))):
                    k0 = np.flatnonzero(pick); t0 = T[k0]; s0 = np.sign(s_[k0]).astype(np.int64); g0 = ~kn[t0]; t0, s0 = t0[g0], s0[g0]
                    for il, L in enumerate(LEN):
                        h = (v[t0] >= 0) & (v[t0 + L] >= 0) & ~wide[t0] & ~wide[t0 + L] & (((t0 + off) % 5 == 0) | (L != 15)); t, s = t0[h], s0[h]; k = B.greedy(t, L); t, s = t[k], s[k]
                        if not len(t): continue
                        dy, se = day[t], ses[t]; y = s * (v[t + L] - v[t]); a1, a2 = v[t + 1], v[t + 1 + L]; g1 = (a1 >= 0) & (a2 >= 0) & ~wide[t + 1] & ~wide[t + 1 + L]; z = s * (a2 - a1)
                        for c, w in enumerate((np.ones(len(t), bool), y >= u, y <= -u, g1, g1 & (z >= u), g1 & (z <= -u))): np.add.at(R[c, ix, ifo, iw, iq, il], (se[w], dy[w]), 1)
    return p, R, used
def cell(R, names, ix, ifo, iw, iq, il, dr, delay=0, se=None):
    """銘柄の組のセルの、見つける期間・答え合わせ・直近 3 年の (回数, 勝ち, 日ごとの z, 分岐, 勝率の誤差)"""
    o = []; i = [(x - Z0).days for x in SP]
    for a, b in ((i[0], i[1]), (i[1], i[3]), (i[2], i[3])):
        Dn = np.zeros(b - a); Dw = np.zeros(b - a); E = 0.0
        for p in names: A = R[p][:, ix, ifo, iw, iq, il][:, :, a:b]; A = A.sum(1) if se is None else A[:, se]; n, w = A[3 * delay], A[3 * delay + 1 + dr]; Dn += n; Dw += w; E += n.sum() * be(p, LEN[il])
        N, W_ = int(Dn.sum()), int(Dw.sum()); d = Dw - .5 * Dn; q = float((d * d).sum()); e = Dw - (W_ / N if N else 0) * Dn; o.append((N, W_, float(d.sum() / q ** .5) if q else float('nan'), E / N if N else float('nan'), float((e * e).sum()) ** .5 / N if N else float('nan')))
    return o
def main(fx, folder, out, shift=0):
    R = {}
    with ProcessPoolExecutor(3) as ex:
        for p, r, used in ex.map(one, [(fx, folder, p, shift) for p in FX]): R[p] = r; print(p, '相関 0.3 以上の日 / 全部の日:', {'%s %d分' % k: '%d/%d' % x for k, x in used.items()}, flush=True)
    C = {(s, ix, ifo, iw, iq, il, dr): cell(R, names, ix, ifo, iw, iq, il, dr) for s, names in SETS.items() for ix in range(2) for ifo in range(3) for iw in range(4) for iq in range(2) for il in range(4) for dr in range(2)}
    rt = lambda x: x[1] / x[0] if x[0] else 0.0; ge = lambda x, k: x[0] > 0 and x[1] / x[0] >= x[3] + k
    def nb(k):
        o = []
        for ax, hi in ((3, 4), (4, 2), (5, 4)):
            for d in (-1, 1):
                j = list(k); j[ax] += d
                if 0 <= j[ax] < hi: x = C[tuple(j)]; o.append(ge(x[0], 0) and ge(x[1], 0))
        return sum(o), len(o)
    def gap(k, i):
        """乙の「残り」との差(pt)と z"""
        a, b = C[k][i], C[k[:2] + (2,) + k[3:]][i]; d = rt(a) - rt(b); s = (a[4] ** 2 + b[4] ** 2) ** .5; return 100 * d, d / s if s else float('nan')
    main_ = [k for k in C if k[2] < 2]; f1 = [k for k in main_ if C[k][0][0] >= 500 and ge(C[k][0], .02) and C[k][0][2] >= 4.5 and (k[2] == 0 or (gap(k, 0)[0] >= 1.5 and gap(k, 0)[1] >= 3))]
    f2 = [k for k in f1 if C[k][1][0] >= 400 and ge(C[k][1], .02) and C[k][1][2] >= 3.5 and ge(C[k][2], .01) and (k[2] == 0 or (gap(k, 1)[0] >= 1 and gap(k, 1)[1] >= 2))]; f3 = [k for k in f2 if nb(k)[0] * 2 >= nb(k)[1]]; dl = {k: cell(R, SETS[k[0]], *k[1:], delay=1) for k in f3}; f4 = [k for k in f3 if ge(dl[k][0], 0) and ge(dl[k][1], 0)]
    def line(k): c = C[k]; g = nb(k); return '%s %s %s 窓%d分 上位%g%% %s %d分 | %s%s | 隣 %d/%d' % (k[0], IDX[k[1]], FORM[k[2]], WIN[k[3]], 100 - PCT[k[4]], '逆' if k[6] else '付いていく', LEN[k[5]], ' → '.join('%.1f%%(%d、z %.1f)' % (100 * rt(x), x[0], x[2]) for x in c), ' | 残りとの差 ' + '・'.join('%+.1f(z %.1f)' % gap(k, i) for i in (0, 1)) if k[2] == 1 else '', *g)
    P_ = []; pr = P_.append; pr('セル %d(見つける期間 500 回・答え合わせ 400 回以上あるもの %d)' % (len(main_), sum(C[k][0][0] >= 500 and C[k][1][0] >= 400 for k in main_))); pr('見つける期間を通過 %d → 答え合わせも通過 %d → 隣 %d → 1 分遅れ %d' % (len(f1), len(f2), len(f3), len(f4)))
    for t, S_ in (('== 全部通過', f4), ('== 隣までは通過、1 分遅れで分岐を割る', [k for k in f3 if k not in f4]), ('== 答え合わせまで通過、隣で落ちる', [k for k in f2 if k not in f3]), ('== 見つける期間だけ通過', [k for k in f1 if k not in f2])):
        pr(t + ' %d' % len(S_)); [pr('  ' + line(k) + (' | 1 分遅れ ' + ' → '.join('%.1f%%(%d)' % (100 * rt(x), x[0]) for x in dl[k]) if k in dl else '') + (' | 時間帯 ' + ' '.join('%s %s' % (SES[i + 1], '/'.join('%.1f' % (100 * rt(x)) for x in cell(R, SETS[k[0]], *k[1:], se=i))) for i in range(3)) if k in f4 else '')) for k in S_[:60]]
    pr('== 並べるだけ: まとめ 2 つ(付いていく側の勝率 / 逆の側の勝率、見つける期間・答え合わせ・直近 3 年。かっこは答え合わせの回数)')
    for s in ('円の5', '為替7'):
        for ix in range(2):
            for ifo in range(3):
                for iw in range(4):
                    for iq in range(2): pr('  %s %s %s 窓%d分 上位%g%% | ' % (s, IDX[ix], FORM[ifo], WIN[iw], 100 - PCT[iq]) + ' | '.join('%d分 %s / %s(%d)' % (LEN[il], '・'.join('%.1f' % (100 * rt(x)) for x in C[(s, ix, ifo, iw, iq, il, 0)]), '・'.join('%.1f' % (100 * rt(x)) for x in C[(s, ix, ifo, iw, iq, il, 1)]), C[(s, ix, ifo, iw, iq, il, 0)][1][0]) for il in range(4)))
    t = '\n'.join(P_); print(t); os.makedirs(out, exist_ok=True); open(os.path.join(out, 'q307_out.txt'), 'w', encoding='utf-8').write(t + '\n'); json.dump({'|'.join(map(str, k)): c for k, c in C.items()}, open(os.path.join(out, 'q307_cells.json'), 'w'), ensure_ascii=False); json.dump([list(k) for k in f4], open(os.path.join(out, 'q307_passed.json'), 'w'), ensure_ascii=False)
if __name__ == '__main__': main(*sys.argv[1:4], int(sys.argv[4]) if len(sys.argv) > 4 else 0)
