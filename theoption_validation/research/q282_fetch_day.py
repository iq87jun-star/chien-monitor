#!/usr/bin/env python3
"""Q282: HistData.com の月ごとのティックを 1 つずつ取り、1 日じゅうの「毎秒ちょうどの値」だけを残して元の zip を消す。勝ち負けは計算しない。
取り方と時計の合わせ方は q264_fetch_ticks.py と同じ(日ごとに 1 分の表と比べて「表示 + 240 分」か「+ 300 分」の近い方)。3 回つづけて取れなければ止まる。
使い方: python3 -I -B q282_fetch_day.py <zip の一時置き場> <置き場> <q239_build_table.py の npz> <間隔 秒> <通貨:年月-年月> …
出力 = 置き場/<通貨>_<年月>.npz。s = 秒(1970 年から。ちょうどの秒 s の値 = s 以前の最後のティック)、v = 買値 + 売値の整数(円は × 1000、ほかは × 100000)、t = そのティックの時刻(s より前のミリ秒数)、off・err・days は q264 と同じ"""
import sys, os, time, zipfile, importlib.util
import numpy as np, pandas as pd
sp = importlib.util.spec_from_file_location('q264', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'q264_fetch_ticks.py')); Q = importlib.util.module_from_spec(sp); sp.loader.exec_module(Q)
def reduce(path, out, p, O, T0):
    z = zipfile.ZipFile(path)
    with z.open([x for x in z.namelist() if x.endswith('.csv')][0]) as h: d = pd.read_csv(h, header=None, names=['t', 'b', 'a', 'v'], dtype={'t': str, 'b': float, 'a': float, 'v': str})
    s = d['t'].str; day = pd.to_datetime(s.slice(0, 8), format='%Y%m%d').to_numpy().astype('datetime64[D]').astype(np.int64); ms = (s.slice(9, 11).astype(int) * 3600 + s.slice(11, 13).astype(int) * 60 + s.slice(13, 15).astype(int)).to_numpy() * 1000 + s.slice(15, 18).astype(int).to_numpy(); K = 1000 if p.endswith('JPY') else 100000
    B, A = np.rint(d['b'].to_numpy() * K).astype(np.int32), np.rint(d['a'].to_numpy() * K).astype(np.int32); loc = day * 86400000 + ms; off = np.zeros(len(loc), np.int64); note = []
    for q in np.unique(day):
        g = np.flatnonzero(day == q); mi = loc[g] // 60000; fst = g[np.r_[True, mi[1:] != mi[:-1]]]; e = []
        for o in (240, 300): k = loc[fst] // 60000 + o - T0; ok = (k >= 0) & (k < len(O)); w = O[k[ok]]; h = w >= 0; e.append(np.median(np.abs(w[h] - (B[fst][ok][h] + A[fst][ok][h]))) / 20 if h.sum() >= 30 else 9e9)
        o = Q.rule(q) if min(e) > 1e9 else 240 if e[0] <= e[1] else 300; off[g] = o; note.append((o, min(e)))
    u = loc + off * 60000; k = np.argsort(u, kind='stable'); u, v = u[k], (B + A)[k]; sec = -(-u // 1000); last = np.r_[sec[1:] != sec[:-1], True]        # sec = その値が最初に使えるちょうどの秒
    np.savez_compressed(out, s=sec[last], v=v[last], t=(sec[last] * 1000 - u[last]).astype(np.int16), off=np.array([o for o, _ in note]), err=np.array([x for _, x in note]), days=np.unique(day)); return len(u), int(last.sum()), sorted({o for o, _ in note}), float(np.median([x for _, x in note])), max(x for _, x in note)
if __name__ == '__main__':
    if len(sys.argv) < 6: sys.exit(__doc__)
    tmp, out, tab, gap = sys.argv[1], sys.argv[2], np.load(sys.argv[3]), float(sys.argv[4]); T0 = int(tab['t0']); bad = 0
    for spec in sys.argv[5:]:
        p, r = spec.split(':'); a, b = r.split('-'); O = tab[p + '_o']; y, m = int(a[:4]), int(a[4:])
        while (y, m) <= (int(b[:4]), int(b[4:])):
            f, z = os.path.join(out, '%s_%d%02d.npz' % (p, y, m)), os.path.join(tmp, 'D_%s_%d%02d.zip' % (p, y, m))
            if not os.path.exists(f):
                try: msg = Q.fetch(z, p, y, m)
                except Exception as e: msg = repr(e)[:160]
                if msg != 'ok':
                    bad += 1; print(p, y, m, msg, flush=True)
                    if bad >= 3: sys.exit('3 回つづけて取れないので止める')
                    time.sleep(30); continue
                bad = 0; n, k, o, e, w = reduce(z, f, p, O, T0); os.remove(z); print(p, y, m, '本数 %d・残した秒 %d・時計 %s・1 分の表との差 %.2f pip(いちばん大きい日 %.2f)' % (n, k, o, e, w), flush=True); time.sleep(gap)
            y, m = (y + 1, 1) if m == 12 else (y, m + 1)
