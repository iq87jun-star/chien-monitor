#!/usr/bin/env python3
"""Q250: 急に大きく動いた直後に、戻る側・続く側を 1・3・5 分だけ買う形(時刻は決めない)。為替 7 通貨と BTC・ETH。登録文面(ideas.csv の Q250)どおり、計算は 1 回。
使い方: python3 -I -B q250_burst.py <q239_build_table.py の npz> <q249_crypto_table.py の npz> <出力フォルダー>"""
import sys, os, json, datetime as dt
from concurrent.futures import ProcessPoolExecutor
import numpy as np
D = dt.date; U = dt.timezone.utc; FX = ('USDJPY', 'EURJPY', 'GBPJPY', 'AUDJPY', 'NZDJPY', 'EURUSD', 'AUDUSD'); CR = ('BTC', 'ETH'); WIN = (1, 3, 5, 15); PCT = (90, 97, 99, 99.7); LEN = (1, 3, 5); SES = ('全部', '8〜15 時', '15〜21 時', '21〜4:50')
POOL = {'為替7': FX, '円の5': FX[:5], '暗号2': CR}; Z0 = D(2012, 1, 1); ND = (D(2027, 1, 1) - Z0).days
SPLIT = {'fx': (D(2012, 1, 1), D(2020, 1, 1), D(2023, 12, 22), D(2026, 12, 22)), 'cr': (D(2018, 1, 1), D(2022, 1, 1), D(2023, 12, 1), D(2026, 12, 1))}
def be(p, L): return 1 / (1.95 if p == 'USDJPY' and L == 1 else 1.90)
def load(f, p):
    """値(時刻 t に始まる足の始値、無ければ直前 10 分以内の終値、無ければ −1)・差が広い分・最初の分(UTC、2012-01-01 から)・1 桁の大きさ"""
    Z = np.load(f); o, c = Z[p + '_o'].astype(np.int64), Z[p + '_c'].astype(np.int64); has = o >= 0; idx = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, idx, -10**9)); prev = np.r_[-10**9, last[:-1]]; v = np.where(has, o, -1); m = ~has & (idx - prev <= 10); v[m] = c[prev[m]]
    if p in FX: w = Z[p + '_w'].astype(np.int64); med = float(np.median(w[(idx % 60 == 0) & (Z[p + '_s'] == 1)])) if (Z[p + '_s'] == 1).any() else 0; wide = w > 3 * med if med else np.zeros(len(o), bool)
    else: wide = np.zeros(len(o), bool)
    return v, wide, int(Z['t0']) - int(dt.datetime(2012, 1, 1, tzinfo=U).timestamp()) // 60, 2 if p in FX else 1
def eligible(p, n, off):
    """建てる分か、区切りの日(8:00 JST が入る JST の日付。2012-01-01 からの日数)、時間帯(0・1・2)"""
    t = np.arange(n) + off; m = t % 1440; ud = t // 1440; wd = (ud + 6) % 7   # 2012-01-01 = 日曜 → 6
    ok = (m >= 1380) | (m <= (1070 if p == 'NZDJPY' else 1190))
    if p in FX:
        ok &= ~((wd == 5) | ((wd == 6) & (m < 1380)) | ((wd == 4) & (m >= 1380))); jd = (t + 540) // 1440; bad = np.array([(x.month, x.day) in ((12, 24), (12, 25), (12, 31), (1, 1)) for x in (Z0 + dt.timedelta(days=int(k)) for k in range(int(jd.min()), int(jd.max()) + 1))]); ok &= ~bad[jd - jd.min()]
    return ok, (t + 60) // 1440, np.where((m >= 1380) | (m < 360), 0, np.where(m < 720, 1, 2))
def greedy(t, L):
    k = []; nx = -1
    for i, x in enumerate(t.tolist()):
        if x >= nx: k.append(i); nx = x + L
    return np.array(k, np.int64)
def one(a):
    """[窓, 点, 長さ, 時間帯 3, 日] ごとの (回数, 続く側の勝ち, 戻る側の勝ち, 1 分遅れの回数, 同 続く, 同 戻る)"""
    f, p = a; v, wide, off, u = load(f, p); n0 = len(v); v = np.r_[v, np.full(20, -1)]; wide = np.r_[wide, np.zeros(20, bool)]; ok, day, ses = eligible(p, n0, off); R = np.zeros((6, 4, 4, 3, 3, ND), np.int32); used = []
    for iw, W in enumerate(WIN):
        T = np.flatnonzero(ok); T = T[T >= W]; e, b = v[T], v[T - W]; g = (e >= 0) & (b >= 0); T, e, b = T[g], e[g], b[g]; r = np.log(e / b); ar = np.abs(r); dd = day[T]; cut = np.flatnonzero(np.r_[True, dd[1:] != dd[:-1], True]); days = dd[cut[:-1]]; q = np.flatnonzero(np.diff(cut) >= 300); thr = np.full((4, len(days)), np.inf); used.append(len(q))
        for i in range(len(days)):
            j = np.searchsorted(q, i)   # q[:j] = この日より前の、300 分以上ある日
            if j >= 20: thr[:, i] = np.percentile(np.concatenate([ar[cut[k]:cut[k + 1]] for k in q[j - 20:j]]), PCT)
        di = np.repeat(np.arange(len(days)), np.diff(cut))
        for iq in range(4):
            B = np.flatnonzero((ar >= thr[iq][di]) & (r != 0)); t0 = T[B]; s0 = np.sign(r[B]).astype(np.int64)
            for il, L in enumerate(LEN):
                h = (v[t0 + L] >= 0) & ~wide[t0] & ~wide[t0 + L]; t, s = t0[h], s0[h]; k = greedy(t, L); t, s = t[k], s[k]; dy, se = day[t], ses[t]; x = s * (v[t + L] - v[t]); a1, a2 = v[t + 1], v[t + 1 + L]; g1 = (a1 >= 0) & (a2 >= 0) & ~wide[t + 1] & ~wide[t + 1 + L]; y = s * (a2 - a1)
                for c, m in enumerate((np.ones(len(t), bool), x >= u, x <= -u, g1, g1 & (y >= u), g1 & (y <= -u))): np.add.at(R[c, iw, iq, il], (se[m], dy[m]), 1)
    return p, R, used
def cell(R, names, iw, iq, il, se, dr, sp, delay=0):
    """銘柄の組のセルの、見つける期間・答え合わせ・直近 3 年の (回数, 勝ち, 日ごとの z, 分岐)"""
    o = []; i = [(x - Z0).days for x in sp]
    for a, b in ((i[0], i[1]), (i[1], i[3]), (i[2], i[3])):
        N = W_ = 0; B = 0.0; Dn = np.zeros(b - a); Dw = np.zeros(b - a)
        for p in names:
            A = R[p][:, iw, iq, il][:, :, a:b]; A = A.sum(1) if se == 0 else A[:, se - 1]; n, w = A[3 * delay], A[3 * delay + 1 + dr]; Dn += n; Dw += w; B += n.sum() * be(p, LEN[il])
        N, W_ = int(Dn.sum()), int(Dw.sum()); d = Dw - .5 * Dn; q = float((d * d).sum()); o.append((N, W_, float(d.sum() / q ** .5) if q else float('nan'), B / N if N else float('nan')))
    return o
def main(fx, cr, out):
    R = {}
    with ProcessPoolExecutor(3) as ex:
        for p, r, used in ex.map(one, [(fx, p) for p in FX] + [(cr, p) for p in CR]): R[p] = r; print(p, '300 分以上ある日', used, '取引(窓 1・上位 10%・1 分)', int(r[0, 0, 0, 0].sum()), flush=True)
    SETS = {**{p: (p,) for p in FX + CR}, **POOL}; C = {}
    for s, names in SETS.items():
        sp = SPLIT['cr' if names[0] in CR else 'fx']
        for iw in range(4):
            for iq in range(4):
                for il in range(3):
                    for se in range(4):
                        for dr in range(2): C[(s, iw, iq, il, se, dr)] = cell(R, names, iw, iq, il, se, dr, sp)
    rt = lambda x: x[1] / x[0] if x[0] else 0.0; ge = lambda x, k: x[0] > 0 and x[1] / x[0] >= x[3] + k
    def nb(k):
        o = []
        for ax, hi in ((1, 4), (2, 4), (3, 3)):
            for d in (-1, 1):
                j = list(k); j[ax] += d
                if 0 <= j[ax] < hi: x = C[tuple(j)]; o.append(ge(x[0], 0) and ge(x[1], 0))
        return sum(o), len(o)
    f1 = [k for k, c in C.items() if c[0][0] >= 500 and ge(c[0], .02) and c[0][2] >= 4.5]; f2 = [k for k in f1 if C[k][1][0] >= 400 and ge(C[k][1], .02) and C[k][1][2] >= 3.5 and ge(C[k][2], .01)]; f3 = [k for k in f2 if nb(k)[0] * 2 >= nb(k)[1]]
    dl = {k: cell(R, SETS[k[0]], *k[1:], SPLIT['cr' if SETS[k[0]][0] in CR else 'fx'], delay=1) for k in f3}; f4 = [k for k in f3 if ge(dl[k][0], 0) and ge(dl[k][1], 0)]
    def line(k): c = C[k]; g = nb(k); return '%s 窓%d分 上位%g%% %s %d分 %s | %s | 隣 %d/%d' % (k[0], WIN[k[1]], round(100 - PCT[k[2]], 1), '戻る側' if k[5] else '続く側', LEN[k[3]], SES[k[4]], ' → '.join('%.1f%%(%d、z %.1f)' % (100 * rt(x), x[0], x[2]) for x in c), *g)
    P_ = []; pr = P_.append; pr('セル %d(500 回・400 回以上あるもの %d)' % (len(C), sum(c[0][0] >= 500 and c[1][0] >= 400 for c in C.values()))); pr('見つける期間を通過 %d → 答え合わせも通過 %d → 隣の決まり %d → 1 分遅れ %d' % (len(f1), len(f2), len(f3), len(f4)))
    for t, S_ in (('== 全部通過(別の出どころの確かめの前)', f4), ('== 隣までは通過、1 分遅れで分岐を割る', [k for k in f3 if k not in f4]), ('== 答え合わせまで通過、隣で落ちる', [k for k in f2 if k not in f3]), ('== 見つける期間だけ通過', [k for k in f1 if k not in f2])):
        pr(t + ' %d' % len(S_)); [pr('  ' + line(k) + (' | 1 分遅れ ' + ' → '.join('%.1f%%(%d)' % (100 * rt(x), x[0]) for x in dl[k]) if k in dl else '')) for k in S_[:80]]
    pr('== 並べるだけ: まとめ 3 つ(戻る側の勝率。続く側 = 100 − 戻る側 − 同値)')
    for s in POOL:
        for iw in range(4):
            for iq in range(4): pr('  %s 窓%d分 上位%g%% | ' % (s, WIN[iw], round(100 - PCT[iq], 1)) + ' | '.join('%d分 ' % LEN[il] + ' '.join('%s %s' % (SES[se][:3], '/'.join('%.1f' % (100 * rt(x)) for x in C[(s, iw, iq, il, se, 1)])) for se in range(4)) + ' (続く %s)' % '/'.join('%.1f' % (100 * rt(x)) for x in C[(s, iw, iq, il, 0, 0)]) for il in range(3)))
    t = '\n'.join(P_); print(t); os.makedirs(out, exist_ok=True); open(os.path.join(out, 'q250_out.txt'), 'w', encoding='utf-8').write(t + '\n'); json.dump({'|'.join(map(str, k)): c for k, c in C.items()}, open(os.path.join(out, 'q250_cells.json'), 'w'), ensure_ascii=False); json.dump([list(k) for k in f4], open(os.path.join(out, 'q250_passed.json'), 'w'), ensure_ascii=False); np.savez_compressed(os.path.join(out, 'q250_days.npz'), **R)
if __name__ == '__main__': main(*sys.argv[1:4])
