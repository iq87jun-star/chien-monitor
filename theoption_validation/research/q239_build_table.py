#!/usr/bin/env python3
"""Q239〜Q241 の値の表: FXCM の 1 分足(買値・売値)から、7 通貨の「買値 + 売値」(最小の桁の整数)の始値・終値と、始値の値幅を、UTC の分ごとの配列にまとめる(2012-01-01〜2026-12-31)。
FXCM に 1 本も無い日は Deriv の公開の 1 分足で埋める(値幅は無し = 0)。勝ち負けは計算しない。
使い方: python3 -I -B q239_build_table.py <出力 npz> <FXCM のフォルダー,…> <Deriv の足のフォルダー,…> [通貨,…]
2027 年の値も入れる時は T1_YEAR=2028 を付ける(Q253 の「直前 60 の平日の値動き」用。付けなければ、これまでと同じ表になる)"""
import sys, os, glob, gzip, csv, json, datetime as dt, numpy as np
from concurrent.futures import ProcessPoolExecutor
sys.dont_write_bytecode = True
P = tuple(sys.argv[4].split(',')) if len(sys.argv) > 4 else ('USDJPY', 'EURJPY', 'GBPJPY', 'AUDJPY', 'NZDJPY', 'EURUSD', 'AUDUSD'); U = dt.timezone.utc
T0 = int(dt.datetime(2012, 1, 1, tzinfo=U).timestamp()) // 60; T1 = int(dt.datetime(int(os.environ.get('T1_YEAR', '2027')), 1, 1, tzinfo=U).timestamp()) // 60; N = T1 - T0
def one(a):
    p, DIRS, DER = a; K = 1000 if p.endswith('JPY') else 100000; o = np.full(N, -1, np.int32); c = np.full(N, -1, np.int32); w = np.zeros(N, np.int32); src = np.zeros(N, np.uint8); done = set(); day = {}; bad = 0; off = 0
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
                    if not 0 <= i < N: continue
                    x = [float(r[j]) * K for j in (1, 4, 5, 8)]; y = [round(v) for v in x]; off += any(abs(u - v) > 1e-3 for u, v in zip(x, y)); o[i] = y[0] + y[2]; c[i] = y[1] + y[3]; w[i] = y[2] - y[0]; src[i] = 1
            except (OSError, EOFError, ValueError): bad += 1
    has = np.zeros(N // 1440 + 1, bool); has[np.flatnonzero(src) // 1440] = True; nd = 0
    for d in DER:
        for f in sorted(glob.glob(d + 'frx' + p + '/*.json.gz')):
            x = dt.date.fromisoformat(os.path.basename(f)[:10]); j = int(dt.datetime(x.year, x.month, x.day, tzinfo=U).timestamp()) // 60 - T0
            if not 0 <= j < N or has[j // 1440]: continue
            nd += 1; has[j // 1440] = True
            for k in json.load(gzip.open(f, 'rt')):
                i = k['epoch'] // 60 - T0
                if 0 <= i < N: o[i] = 2 * round(float(k['open']) * K); c[i] = 2 * round(float(k['close']) * K); src[i] = 2
    return p, o, c, w, src, len(done), bad, nd, off
if __name__ == '__main__':
    if len(sys.argv) not in (4, 5): sys.exit(__doc__)
    DIRS, DER = ([x.rstrip('/') + '/' for x in a.split(',')] for a in sys.argv[2:4]); out = {'t0': np.array(T0)}
    with ProcessPoolExecutor(4) as ex:
        for p, o, c, w, s, n, bad, nd, off in ex.map(one, [(p, DIRS, DER) for p in P]):
            out[p + '_o'] = o; out[p + '_c'] = c; out[p + '_w'] = w; out[p + '_s'] = s; print(p, 'ファイル', n, '読めない', bad, '足', int((s > 0).sum()), 'Deriv で埋めた日', nd, '桁に合わない値', off, flush=True)
    np.savez(sys.argv[1], **out); print('saved')
