#!/usr/bin/env python3
"""Q236・Q237 の値の表: FXCM の 1 分足(買値・売値)から、5 つのドルの組の中値(始値・終値)と値幅を、UTC の分ごとの配列にまとめる(2012-01-01〜2026-12-31)。
FXCM に 1 本も無い日は Deriv の公開の 1 分足で埋める(値幅は無し)。勝ち負けは計算しない。
使い方: python3 -I -B q236_build_usd5.py <出力 npz> <FXCM のフォルダー,…> <Deriv の足のフォルダー,…>"""
import sys, os, glob, gzip, csv, json, datetime as dt, numpy as np
from concurrent.futures import ProcessPoolExecutor
sys.dont_write_bytecode = True
if len(sys.argv) != 4: sys.exit(__doc__)
OUT = sys.argv[1]; DIRS, DER = ([x.rstrip('/') + '/' for x in a.split(',')] for a in sys.argv[2:4])
P = ('EURUSD', 'GBPUSD', 'USDJPY', 'AUDUSD', 'USDCAD'); U = dt.timezone.utc
T0 = int(dt.datetime(2012, 1, 1, tzinfo=U).timestamp()) // 60; T1 = int(dt.datetime(2027, 1, 1, tzinfo=U).timestamp()) // 60; N = T1 - T0
def one(p):
    o = np.full(N, np.nan); c = np.full(N, np.nan); src = np.zeros(N, np.uint8); w = np.full(N, np.nan, np.float32); done = set(); day = {}; bad = 0
    for d in DIRS:
        for f in sorted(glob.glob(d + p + '_*.csv.gz')):
            b = os.path.basename(f)
            if b in done: continue
            done.add(b)
            try:
                for r in csv.reader(gzip.open(f, 'rt')):
                    if not r or r[0][2:3] != '/': continue
                    k = r[0][:10]
                    if k not in day: day[k] = int(dt.datetime(int(k[6:]), int(k[:2]), int(k[3:5]), tzinfo=U).timestamp()) // 60 - T0
                    i = day[k] + int(r[0][11:13]) * 60 + int(r[0][14:16])
                    if 0 <= i < N: o[i] = (float(r[1]) + float(r[5])) / 2; c[i] = (float(r[4]) + float(r[8])) / 2; w[i] = float(r[5]) - float(r[1]); src[i] = 1
            except (OSError, EOFError, ValueError) as e: bad += 1
    has = np.zeros(N // 1440 + 1, bool); has[np.flatnonzero(src) // 1440] = True; nd = 0
    for d in DER:
        for f in sorted(glob.glob(d + 'frx' + p + '/*.json.gz')):
            x = dt.date.fromisoformat(os.path.basename(f)[:10]); j = int(dt.datetime(x.year, x.month, x.day, tzinfo=U).timestamp()) // 60 - T0
            if not 0 <= j < N or has[j // 1440]: continue
            nd += 1; has[j // 1440] = True
            for k in json.load(gzip.open(f, 'rt')):
                i = k['epoch'] // 60 - T0
                if 0 <= i < N: o[i] = float(k['open']); c[i] = float(k['close']); src[i] = 2
    return p, o, c, src, w, len(done), bad, nd
if __name__ == '__main__':
    with ProcessPoolExecutor(5) as ex: R = list(ex.map(one, P))
    out = {'t0': np.array(T0)}
    for p, o, c, s, w, n, bad, nd in R:
        out[p + '_o'] = o; out[p + '_c'] = c; out[p + '_s'] = s; out[p + '_w'] = w; print(p, 'ファイル', n, '読めない', bad, '足', int((s > 0).sum()), 'Deriv で埋めた日', nd, flush=True)
    np.savez(OUT, **out); print('saved')
