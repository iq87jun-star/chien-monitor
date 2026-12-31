#!/usr/bin/env python3
"""Q254: 暗号資産の「大きく動いた直後の戻り」(Q250)と「土日は一段強い」(Q251)を、形を変えずに、まだ見ていない値で確かめる。登録文面(ideas.csv の Q254)どおり、計算は 1 回。
使い方: python3 -I -B q254_unseen.py table <zip の置き場(月・日のファイルどちらも可。複数なら , で区切る)> <出力 npz> <記号 例 XRP,LTC>
        python3 -I -B q254_unseen.py run <表 npz> <銘柄 例 XRP,LTC> <同値の扱い loss|drop> <出力 txt> <期間 例 2022-01-01:2026-12-01,2018-01-01:2022-01-01>
値は取引所の 8 桁の小数を整数(× 1e8)で持つ。足の無い分・取引の無い分は −1。"""
import csv, datetime as dt, glob, io, os, sys, zipfile
import numpy as np
U = dt.timezone.utc; D = dt.date; Z0 = D(2017, 8, 1); T0 = int(dt.datetime(2017, 8, 1, tzinfo=U).timestamp()) // 60; T1 = int(dt.datetime(2027, 1, 1, tzinfo=U).timestamp()) // 60; N = T1 - T0; ND = N // 1440 + 2
SHAPE = {'A 窓15分・上位10%・5分': (15, 90, 5), 'B 窓15分・上位3%・5分': (15, 97, 5), 'C 窓5分・上位1%・3分': (5, 99, 3), 'D 窓15分・上位1%・5分': (15, 99, 5)}
def table(src, out, syms):
    R = {}
    for s in syms.split(','):
        o = np.full(N, -1, np.int64); c = o.copy(); nf = nb = dup = mis = 0
        for d in src.split(','):
            for f in sorted(glob.glob(os.path.join(d, s + 'USDT-1m-*.zip'))):
                z = zipfile.ZipFile(f); nf += 1; assert len(z.namelist()) == 1
                for r in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), 'ascii')):
                    if not r[0].isdigit(): continue
                    t = int(r[0]); t = t // 1000 if t > 10**14 else t; mis += t % 60000 != 0; i = t // 60000 - T0
                    if int(r[8]) == 0: continue   # 取引の無い分は、足が無いものとする
                    dup += o[i] >= 0; o[i], c[i] = round(float(r[1]) * 1e8), round(float(r[4]) * 1e8); nb += 1
        h = np.flatnonzero(o >= 0); g = np.diff(h); x = np.abs(np.diff(o[h])); tick = int(x[x > 0].min()); R[s + '_o'], R[s + '_c'] = o, c
        print(s, 'ファイル', nf, '足', nb, '重なり', dup, '分の頭からずれた足', mis, '最初', dt.datetime.fromtimestamp((h[0] + T0) * 60, U).date(), '最後', dt.datetime.fromtimestamp((h[-1] + T0) * 60, U), '足の無い分の割合 %.2f%%' % (100 * (1 - len(h) / (h[-1] - h[0] + 1))), '10 分を超える穴', int((g > 11).sum()), '最小の刻み', tick / 1e8, flush=True)
    np.savez(out, **R)
def value(o, c):
    """時刻 t の値 = t に始まる足の始値。無ければ直前 10 分以内の足の終値。無ければ −1"""
    has = o >= 0; idx = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, idx, -10**9)); prev = np.r_[-10**9, last[:-1]]; v = np.where(has, o, -1); m = ~has & (idx - prev <= 10); v[m] = c[prev[m]]; return v
def trades(v, W, pct, L, first):
    """(建てる分, 動きの向き, 建て値, 判定の値)。点 = 直前 20 日(300 分以上ある日)の |動き| の点。重なりは早い順"""
    n = len(v); t = np.arange(n); m = t % 1440; ok = ((m >= 1380) | (m <= 1190)) & (t >= first + W) & (t + L < n); T = np.flatnonzero(ok); e, b = v[T], v[T - W]; g = (e >= 0) & (b >= 0); T, e, b = T[g], e[g], b[g]
    r = np.log(e / b); ar = np.abs(r); day = (T + 60) // 1440; cut = np.flatnonzero(np.r_[True, day[1:] != day[:-1], True]); q = np.flatnonzero(np.diff(cut) >= 300); thr = np.full(len(cut) - 1, np.inf)
    for i in range(len(cut) - 1):
        j = np.searchsorted(q, i)
        if j >= 20: thr[i] = np.percentile(np.concatenate([ar[cut[k]:cut[k + 1]] for k in q[j - 20:j]]), pct)
    k = (ar >= np.repeat(thr, np.diff(cut))) & (r != 0) & (v[T + L] >= 0); T, sg = T[k], np.sign(r[k]).astype(int); keep = []; nx = -1
    for i, x in enumerate(T.tolist()):
        if x >= nx: keep.append(i); nx = x + L
    T, sg = T[keep], sg[keep]; return T, sg, v[T], v[T + L]
def ratio(n, w): return 100 * w.sum() / n.sum() if n.sum() else float('nan')
def zhalf(n, w): d = w - .5 * n; q = float((d * d).sum()); return float(d.sum() / q ** .5) if q else float('nan')
def zdiff(n1, w1, n2, w2):
    p = [w.sum() / n.sum() for n, w in ((n1, w1), (n2, w2))]; s = sum(float(((w - q * n) ** 2).sum()) / float(n.sum()) ** 2 for (n, w), q in zip(((n1, w1), (n2, w2)), p)); return 100 * (p[0] - p[1]), (p[0] - p[1]) / s ** .5
def run(tab, coins, tie, out, spans):
    Z = np.load(tab); coins = coins.split(','); P = []; pr = P.append; step = 10**6; wd = (np.arange(ND) + 1) % 7   # 2017-08-01 = 火曜 → 1(月曜 = 0)
    we = wd >= 5; res = {}; first = {}
    for c in coins:
        v = value(Z[c + '_o'], Z[c + '_c']); h = np.flatnonzero(Z[c + '_o'] >= 0)[0]; d0 = (dt.datetime.fromtimestamp((h + T0) * 60, U)).date(); nm = D(d0.year + d0.month // 12, d0.month % 12 + 1, 1); st = max(d0 if d0.day == 1 else nm, D(2018, 1, 1)) if tie == 'drop' else D(2018, 1, 1); first[c] = 0 if tie == 'loss' else (st - Z0).days * 1440
        for s, (W, p, L) in SHAPE.items():
            T, sg, e, x = trades(v, W, p, L, first[c]); y = -sg * (x - e); d = (T + 60) // 1440; win = y >= (step if tie == 'loss' else 1); eq = y == 0; use = np.ones(len(T), bool) if tie == 'loss' else ~eq
            res[(c, s)] = (np.bincount(d[use], minlength=ND), np.bincount(d[use & win], minlength=ND), np.bincount(d[eq], minlength=ND))
    for sp in spans.split(','):
        a, b = (D.fromisoformat(x) for x in sp.split(':')); i, j = (a - Z0).days, (b - Z0).days; pr('=== %s 〜 %s の前の日まで(同値は%s)' % (a, b, '負け' if tie == 'loss' else '除く'))
        for s in SHAPE:
            tot = [sum(res[(c, s)][k][i:j] for c in coins) for k in range(3)]; n, w, q = tot; W_ = we[i:j]
            pr('%s | 全部 %.2f%%(%d 本、%d 勝ち、z %.1f、同値 %.1f%%)' % (s, ratio(n, w), n.sum(), w.sum(), zhalf(n, w), 100 * q.sum() / max(1, (n.sum() + (q.sum() if tie == 'drop' else 0)))) + (' | 土日 %.2f%%(%d、%d) 平日 %.2f%%(%d、%d) 差 %+.2fpt z %.1f' % ((ratio(n[W_], w[W_]), n[W_].sum(), w[W_].sum(), ratio(n[~W_], w[~W_]), n[~W_].sum(), w[~W_].sum()) + zdiff(n[W_], w[W_], n[~W_], w[~W_])) if n[W_].sum() and n[~W_].sum() else ''))
            for c in coins:
                n, w, q = (x[i:j] for x in res[(c, s)])
                if n[W_].sum() and n[~W_].sum(): pr('    %-4s 全部 %.2f%%(%d、z %.1f) 土日 %.2f%%(%d) 平日 %.2f%%(%d) 差 %+.2fpt 同値 %.1f%%' % ((c, ratio(n, w), n.sum(), zhalf(n, w), ratio(n[W_], w[W_]), n[W_].sum(), ratio(n[~W_], w[~W_]), n[~W_].sum(), zdiff(n[W_], w[W_], n[~W_], w[~W_])[0], 100 * q.sum() / max(1, (n.sum() + (q.sum() if tie == 'drop' else 0))))))
        s = list(SHAPE)[0]; L_ = []
        for y in range(a.year, (b - dt.timedelta(days=1)).year + 1):
            u, v_ = max(i, (D(y, 1, 1) - Z0).days), min(j, (D(y + 1, 1, 1) - Z0).days); n, w = (sum(res[(c, s)][k][u:v_] for c in coins) for k in (0, 1)); m = we[u:v_]
            if n[m].sum() and n[~m].sum(): L_.append('%d 全部 %.1f 土日 %.1f 平日 %.1f' % (y, ratio(n, w), ratio(n[m], w[m]), ratio(n[~m], w[~m])))
        pr('  A の年ごと: ' + ' / '.join(L_))
    t = '\n'.join(P); print(t); open(out, 'w', encoding='utf-8').write(t + '\n')
if __name__ == '__main__': {'table': table, 'run': run}[sys.argv[1]](*sys.argv[2:])
