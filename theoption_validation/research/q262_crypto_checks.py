#!/usr/bin/env python3
"""Q262 の乙の、登録に無い確かめ(合否には使わない。並べるだけ): 直近 12 か月に買った回を、(1) 1 秒ごとの値(Binance)で 0〜60 秒遅れて買った時、(2) Coinbase の公開の 1 分足で判定し直した時、で数える。買う回と向きは q262_count.py が選んだもののまま。
使い方: python -I -B q262_crypto_checks.py <q262_count.py の出力 txt の名前(.txt を除く)> <fetch_crypto_1s.py の置き場> <fetch_coinbase.py の置き場> <出力 txt>"""
import sys, os, json, glob, datetime as dt
sys.dont_write_bytecode = True
import numpy as np
E0 = int(dt.datetime(2012, 1, 1, tzinfo=dt.timezone.utc).timestamp()); CR = ('BTC', 'ETH'); DL = (0, 1, 2, 3, 5, 10, 20, 30, 60); DAY0 = (dt.date(2025, 12, 1) - dt.date(2012, 1, 1)).days
def main(pre, s1, cb, out):
    O = {}; K = {}; P_ = []; pr = P_.append
    for p in CR:
        z = [np.load(f) for f in sorted(glob.glob(os.path.join(s1, p + 'USDT-1s-*.npz')))]; assert all(int(b['t0']) - int(a['t0']) == len(a['o']) for a, b in zip(z, z[1:])); O[p] = (int(z[0]['t0']), np.concatenate([x['o'] for x in z])); o = {}
        for f in glob.glob(os.path.join(cb, p + '-USD_????-??-??*.json')):
            for r in json.load(open(f)): o[r[0] // 60] = round(r[3] * 100)
        K[p] = o; pr('%s: 1 秒ごとの値 %d(欠け %d)、Coinbase の 1 分足 %d' % (p, len(O[p][1]), int((O[p][1] < 0).sum()), len(o)))
    for L in (1, 3, 5):
        Z = np.load('%s_picks_cr_%d.npz' % (pre, L)); g = (Z['kw'] == 0) & (Z['day'] >= DAY0); t, s, sy, w, e = (Z[a][g] for a in ('t', 's', 'sy', 'w', 'e')); N = np.zeros((2, len(DL))); W = N.copy(); G = N.copy(); a = b = n = same = 0; diff = []
        for i, p in enumerate(CR):
            q = sy == i; t0, o = O[p]; T = E0 + t[q].astype(np.int64) * 60 - t0; S = s[q]; k = (T >= 0) & (T + 60 * L + 61 < len(o)); T, S = T[k], S[k]; diff.append(float((o[T] == e[q][k]).mean()))
            for j, d in enumerate(DL): x, y = o[T + d], o[T + d + 60 * L]; ok = (x >= 0) & (y >= 0); r = S * (y - x); N[i, j] += ok.sum(); W[i, j] += (ok & (r >= 1)).sum(); G[i, j] += (r / x)[ok].sum()
            for tt, ss, ww in zip((E0 // 60 + t[q].astype(np.int64)).tolist(), s[q].tolist(), w[q].tolist()):
                x, y = K[p].get(tt), K[p].get(tt + L)
                if x is None or y is None: continue
                n += 1; a += ww > 0; c = ss * (y - x) >= 1; b += c; same += c == (ww > 0)
        pr('%d 分: 直近 12 か月の買った回 %d(1 秒ごとの値で読めた %d、表の値と同じ %s)' % (L, len(t), int(N[:, 0].sum()), '・'.join('%.1f%%' % (100 * x) for x in diff)))
        for nm, i in (('2 つ', slice(0, 2)), ('BTC', slice(0, 1)), ('ETH', slice(1, 2))): u, v, x = N[i].sum(0), W[i].sum(0), G[i].sum(0); pr('   %s 遅れごとの勝率: %s | 買った向きの動き(1 万分の 1)%s' % (nm, ' '.join('+%d秒 %.1f' % (d, 100 * b_ / a_) for d, a_, b_ in zip(DL, u, v)), ' '.join('%.2f' % (1e4 * b_ / a_) for a_, b_ in zip(u, x))))
        pr('   Coinbase の 1 分足で判定し直し: %d 回、Binance %.2f%% → Coinbase %.2f%%、勝ち負けの一致 %.1f%%' % (n, 100 * a / max(1, n), 100 * b / max(1, n), 100 * same / max(1, n)))
    x = '\n'.join(P_); print(x); open(out, 'w', encoding='utf-8').write(x + '\n')
if __name__ == '__main__': main(*sys.argv[1:5])
