#!/usr/bin/env python3
"""Q250 の「1〜10 秒の遅れ」(暗号資産): 合図は 1 分足の表(毎分ちょうどの値)で決め、買う値と判定の値を 1 秒ごとの値で読む。買ってから同じ長さで判定。
使い方: python3 -I -B q250_seconds.py <q250_passed.json> <cr2.npz> <fetch_crypto_1s.py の置き場>"""
import sys, os, json, glob, importlib.util
import numpy as np
sys.dont_write_bytecode = True; H = os.path.dirname(os.path.abspath(__file__))
def mod(n): sp = importlib.util.spec_from_file_location(n, os.path.join(H, n + '.py')); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
B = mod('q250_burst'); X = mod('q250_second'); DL = (0, 1, 2, 3, 5, 10, 20, 30, 60)
def main(passed, cr, s1):
    t0m = int(np.load(cr)['t0']); O = {}
    for p in B.CR:
        F = sorted(glob.glob(os.path.join(s1, p + 'USDT-1s-*.npz')))
        if F: z = [np.load(f) for f in F]; O[p] = (int(z[0]['t0']), np.concatenate([x['o'] for x in z])); assert all(int(b['t0']) - int(a['t0']) == len(a['o']) for a, b in zip(z, z[1:])); print(p, '1 秒ごとの値', len(O[p][1]), '欠け', int((O[p][1] < 0).sum()))
    C = {}
    for s, iw, iq, il, se, dr in [tuple(k) for k in json.load(open(passed))]:
        names = B.POOL.get(s, (s,))
        if names[0] not in B.CR or any(p not in O for p in names): continue
        N = np.zeros(len(DL), int); W = N.copy(); G = np.zeros(len(DL)); L = B.LEN[il] * 60
        for p in names:
            a0, o = O[p]
            if (p, iw, iq, il) not in C: C[(p, iw, iq, il)] = X.trades(cr, p, iw, iq, il, first=a0 // 60 - t0m)[0]
            t = [(k, x[0]) for k, x in C[(p, iw, iq, il)].items() if (se == 0 or x[3] == se - 1)]; T = np.array([(k + t0m) * 60 - a0 for k, _ in t]); sg = np.array([(-d if dr else d) for _, d in t]); g = (T >= 0) & (T + L + 70 < len(o)); T, sg = T[g], sg[g]
            for i, d in enumerate(DL): e, x = o[T + d], o[T + d + L]; ok = (e >= 0) & (x >= 0); N[i] += ok.sum(); W[i] += (ok & (sg * (x - e) >= 1)).sum(); G[i] += (sg * (x - e) / e)[ok].sum()
        print('%s 窓%d分 上位%g%% %s %d分 %s | 直近 1 年 %d 回 | %s | 平均の動き(1 万分の 1)%s' % (s, B.WIN[iw], round(100 - B.PCT[iq], 1), '戻る側' if dr else '続く側', B.LEN[il], B.SES[se], N[0], ' '.join('+%ds %.1f' % (d, 100 * w / n) for d, w, n in zip(DL, W, N)), ' '.join('%.2f' % (1e4 * g / n) for g, n in zip(G, N))), flush=True)
if __name__ == '__main__': main(*sys.argv[1:4])
