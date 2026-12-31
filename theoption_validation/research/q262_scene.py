#!/usr/bin/env python3
"""Q262 の「どの場面で買っているか」を読むための並べ(登録の合否には使わない)。買った回の手がかりを、買った向きから見た符号にそろえて(上へ買った回はそのまま、下へ買った回は裏返す)、全部の時刻と比べる。
使い方: python -I -B q262_scene.py <q262_table.py の出力> <q262_count.py の出力 txt の名前(.txt を除く)> <出力 txt>"""
import sys, os
sys.dont_write_bytecode = True
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from q250_burst import FX, CR
def main(tab, pre, out):
    P_ = []; pr = P_.append
    for kind, P in (('fx', FX), ('cr', CR)):
        for L in (1, 3, 5):
            f = '%s_picks_%s_%d.npz' % (pre, kind, L)
            if not os.path.exists(f): continue
            names = open(os.path.join(tab, 'names_%s.txt' % kind), encoding='utf-8').read().split(); Z = np.load(f); g = Z['kw'] == 0; t, s, w, sy = (Z[a][g] for a in ('t', 's', 'w', 'sy')); X = np.empty((len(t), len(names)), np.float32); base = []
            for i, p in enumerate(P):
                m = np.load(os.path.join(tab, p + '_m.npz'))['t']; M = np.load(os.path.join(tab, p + '_X.npy'), mmap_mode='r'); q = np.flatnonzero(sy == i); j = np.searchsorted(m, t[q]); o = np.argsort(j)
                for a in range(0, len(q), 5000): b = q[o[a:a + 5000]]; jj = j[o[a:a + 5000]]; X[b] = M[jj]
                a0 = np.searchsorted(m, t.min()); base.append(np.asarray(M[a0::37]))
            B = np.concatenate(base); c = {n: i for i, n in enumerate(names)}; pr('== %s %d 分: 買った回 %d、勝率 %.2f%%' % ('甲' if kind == 'fx' else '乙', L, len(t), 100 * w.mean())); r = []
            for n in names:
                x = X[:, c[n]].astype(float); b = B[:, c[n]].astype(float); mid = 50 if n.startswith('RSI') else .5 if n.startswith(('BB', '位置')) else 0
                if n.startswith(('動き', 'RSI', 'BB', '位置', '平均からの外れ', '2つの平均', 'もう片方', '成り行き')) or 'の動き' in n: v = s * (x - mid); k = np.isfinite(v); sd = np.nanstd(b); r.append((abs(np.nanmean(v) / sd), '%s 平均 %+.2f(ふだんのばらつきの %+.2f 倍)、向きと逆 %.0f%%' % (n, np.nanmean(v), np.nanmean(v) / sd, 100 * np.mean(v[k] < 0))))
            pr('  買った向きから見た手がかり(ずれの大きい順、マイナス = 逆へ動いた後に買う): ' + ' / '.join(x for _, x in sorted(r, reverse=True)[:14])); q = lambda n: '%s 買った回 %.2f(ふだん %.2f)' % (n, np.nanmedian(X[:, c[n]]), np.nanmedian(B[:, c[n]])); pr('  大きさ(中央値): ' + ' / '.join(q(n) for n in names if n.startswith(('ぶれ', '出来高', '値幅')))); m1, m5 = (np.abs(X[:, c[n]]) for n in ('動き1', '動き5')); pr('  |直前 1 分の動き| の中央値 %.2f(ふだん %.2f)、|直前 5 分| %.2f(%.2f)、|直前 15 分| %.2f(%.2f)' % (np.nanmedian(m1), np.nanmedian(np.abs(B[:, c['動き1']])), np.nanmedian(m5), np.nanmedian(np.abs(B[:, c['動き5']])), np.nanmedian(np.abs(X[:, c['動き15']])), np.nanmedian(np.abs(B[:, c['動き15']]))))
            mm = t % 60; pr('  毎時の分ごと 回数・勝率: ' + ' '.join('%02d分 %d・%.1f' % (a, (mm == a).sum(), 100 * w[mm == a].mean()) for a in range(0, 60, 5) if (mm == a).any())); wd = X[:, c['曜日']]; pr('  曜日ごと(区切りの日): ' + ' '.join('%s %d・%.1f' % (n, (wd == i).sum(), 100 * w[wd == i].mean()) for i, n in enumerate('月火水木金土日') if (wd == i).any()))
    x = '\n'.join(P_); print(x); open(out, 'w', encoding='utf-8').write(x + '\n')
if __name__ == '__main__': main(*sys.argv[1:4])
