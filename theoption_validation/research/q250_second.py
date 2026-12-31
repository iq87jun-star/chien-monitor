#!/usr/bin/env python3
"""Q250 の「別の出どころ」: 通ったセルを、別の出どころの 1 分足だけで条件も点も勝ち負けも数え直し、同じ分に買った取引の勝ち負けの一致も見る。
使い方: python3 -I -B q250_second.py <q250_passed.json> <fd7.npz> <deriv7.npz> <cr2.npz> [<fetch_coinbase.py の置き場>]"""
import sys, os, json, glob, collections, datetime as dt, importlib.util
import numpy as np
sys.dont_write_bytecode = True; sp = importlib.util.spec_from_file_location('b', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'q250_burst.py')); B = importlib.util.module_from_spec(sp); sp.loader.exec_module(B)
def coinbase(folder, like, out):
    Z = np.load(like); t0 = int(Z['t0']); n = len(Z['BTC_o']); R = {'t0': np.array(t0)}
    for s in B.CR:
        o = np.full(n, -1, np.int64); c = o.copy()
        for f in glob.glob(os.path.join(folder, s + '-USD_????-??-??.json')):
            for t, lo, hi, op, cl, vol in json.load(open(f)):
                i = t // 60 - t0
                if 0 <= i < n: o[i], c[i] = round(op * 100), round(cl * 100)
        R[s + '_o'], R[s + '_c'] = o, c; print('Coinbase', s, '足', int((o >= 0).sum()))
    np.savez(out, **R); return out
def trades(f, p, iw, iq, il, first=None):
    """1 つのセルの取引: 分(その表の最初から)→ (急な動きの向き, 判定までの動き, 区切りの日, 時間帯)"""
    v, wide, off, u = B.load(f, p); n0 = len(v); lo = 0
    if first is not None: lo = max(0, first - 3000); v = v[lo:]; wide = wide[lo:]; off += lo; n0 = len(v)
    v = np.r_[v, np.full(20, -1)]; wide = np.r_[wide, np.zeros(20, bool)]; ok, day, ses = B.eligible(p, n0, off); W, L = B.WIN[iw], B.LEN[il]
    T = np.flatnonzero(ok); T = T[T >= W]; e, b = v[T], v[T - W]; g = (e >= 0) & (b >= 0); T, e, b = T[g], e[g], b[g]; r = np.log(e / b); ar = np.abs(r); dd = day[T]; cut = np.flatnonzero(np.r_[True, dd[1:] != dd[:-1], True]); days = dd[cut[:-1]]; q = np.flatnonzero(np.diff(cut) >= 300); thr = np.full(len(days), np.inf)
    for i in range(len(days)):
        j = np.searchsorted(q, i)
        if j >= 20: thr[i] = np.percentile(np.concatenate([ar[cut[k]:cut[k + 1]] for k in q[j - 20:j]]), B.PCT[iq])
    m = np.flatnonzero((ar >= np.repeat(thr, np.diff(cut))) & (r != 0)); t0, s0 = T[m], np.sign(r[m]).astype(int); h = (v[t0 + L] >= 0) & ~wide[t0] & ~wide[t0 + L]; t, s = t0[h], s0[h]; k = B.greedy(t, L); t, s = t[k], s[k]
    return {int(a) + lo: (int(x), int(v[a + L] - v[a]), int(day[a]), int(ses[a])) for a, x in zip(t, s)}, u
def main(passed, fd, dv, cr, cb=None):
    P = [tuple(k) for k in json.load(open(passed))]; cbf = coinbase(cb, cr, os.path.join(cb, 'cb2.npz')) if cb else None; C = {}
    dz = np.load(dv); firsts = {p: (int(np.flatnonzero(dz[p + '_o'] >= 0)[0]) if (dz[p + '_o'] >= 0).any() else None) for p in B.FX}
    if cbf: cz = np.load(cbf); firsts.update({p: (int(np.flatnonzero(cz[p + '_o'] >= 0)[0]) if (cz[p + '_o'] >= 0).any() else None) for p in B.CR})
    def tr(src, p, *a):
        k = (src, p) + a
        if k not in C: C[k] = trades(src, p, *a, first=firsts[p])
        return C[k]
    for s, iw, iq, il, se, dr in P:
        names = B.POOL.get(s, (s,)); crypto = names[0] in B.CR
        if crypto and not cbf: continue
        A = N = both = same = n1 = w1 = 0; BEs = 0.0; miss = []; first_day = None; Dn = collections.Counter(); Dw = collections.Counter()
        for p in names:
            if firsts[p] is None: miss.append(p); continue
            a, u = tr(cbf if crypto else dv, p, iw, iq, il); m, _ = tr(cr if crypto else fd, p, iw, iq, il)
            win = lambda x: (-x[0] if dr else x[0]) * x[1] >= u
            a = {t: x for t, x in a.items() if se == 0 or x[3] == se - 1}
            if not a: continue
            f0, f1 = min(a), max(a); m = {t: x for t, x in m.items() if f0 <= t <= f1 and (se == 0 or x[3] == se - 1)}; N += len(a); A += sum(map(win, a.values())); BEs += len(a) * B.be(p, B.LEN[il]); c = set(a) & set(m); both += len(c); same += sum(win(a[t]) == win(m[t]) for t in c); n1 += len(m); w1 += sum(map(win, m.values()))
            for t, x in a.items(): Dn[x[2]] += 1; Dw[x[2]] += win(x)
        lab = '%s 窓%d分 上位%g%% %s %d分 %s' % (s, B.WIN[iw], round(100 - B.PCT[iq], 1), '戻る側' if dr else '続く側', B.LEN[il], B.SES[se])
        if not N: print(lab, '| 足なし(確かめ待ち)'); continue
        d = np.array([Dw[k] - .5 * Dn[k] for k in Dn]); z = d.sum() / (d * d).sum() ** .5; ok = A / N >= BEs / N and both and same / both >= .8
        print('%s | 別の出どころ %.1f%%(%d、z %.1f) | 同じ期間の元の表 %.1f%%(%d) | 同じ分の取引 %d、勝ち負けの一致 %.0f%% | %s%s' % (lab, 100 * A / N, N, z, 100 * w1 / n1 if n1 else float('nan'), n1, both, 100 * same / both if both else float('nan'), '合格' if ok else '不合格', ' 足なし: ' + '・'.join(miss) if miss else ''), flush=True)
if __name__ == '__main__': main(*sys.argv[1:6])
