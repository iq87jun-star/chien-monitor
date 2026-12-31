#!/usr/bin/env python3
"""Q249・Q250 の値の表(暗号資産): Binance の公開の 1 分足(現物)の月ごとの zip から、UTC の分ごとの始値・終値(× 100 の整数、足の無い分は −1)の表を作る。勝ち負けは計算しない。
使い方: python3 -I -B q249_crypto_table.py <zip の置き場> <出力 npz>   (zip は fetch_crypto.py で取る。2025 年からの時刻はマイクロ秒なので直す)"""
import csv, datetime as dt, glob, io, os, sys, zipfile
import numpy as np
U = dt.timezone.utc; T0 = int(dt.datetime(2017, 8, 1, tzinfo=U).timestamp()) // 60; T1 = int(dt.datetime(2026, 12, 1, tzinfo=U).timestamp()) // 60; N = T1 - T0
def main(src, out):
    R = {'t0': np.array(T0)}
    for s in ('BTC', 'ETH'):
        o = np.full(N, -1, np.int64); c = np.full(N, -1, np.int64); nf = nb = dup = off = mis = 0
        for f in sorted(glob.glob(os.path.join(src, s + 'USDT-1m-*.zip'))):
            z = zipfile.ZipFile(f); nf += 1; assert len(z.namelist()) == 1
            for r in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), 'ascii')):
                if not r[0].isdigit(): continue
                t = int(r[0]); t = t // 1000 if t > 10**14 else t; mis += t % 60000 != 0; i = t // 60000 - T0; a, b = float(r[1]) * 100, float(r[4]) * 100; off += abs(a - round(a)) > 1e-3 or abs(b - round(b)) > 1e-3; dup += o[i] >= 0
                if int(r[8]) == 0: continue   # 取引の無い分(値は前の終値の写し)は、足が無いものとする
                o[i], c[i] = round(a), round(b); nb += 1
        R[s + '_o'], R[s + '_c'] = o, c; h = np.flatnonzero(o >= 0); g = np.diff(h); print(s, 'ファイル', nf, '足', nb, '重なり', dup, '分の頭からずれた足(切り捨てて使う)', mis, '桁に合わない値', off, '最初', dt.datetime.fromtimestamp((h[0] + T0) * 60, U), '最後', dt.datetime.fromtimestamp((h[-1] + T0) * 60, U), '10 分を超える穴', int((g > 11).sum()), '穴の合計(分)', int((g[g > 11] - 1).sum()), flush=True)
    np.savez(out, **R)
if __name__ == '__main__': main(*sys.argv[1:3])
