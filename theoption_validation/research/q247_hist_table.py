#!/usr/bin/env python3
"""Q247 の値の表(古い期間): HistData.com の公開の 1 分足(買値だけ)から、UTC の分ごとの始値・終値(最小の桁の整数)の配列を作る(2003-01-01〜2011-12-31)。勝ち負けは計算しない。
時計: 配布元の説明は「UTC−5、夏時間なし」だが、この期間のファイルは NY の時計(夏時間つき)で書かれている(米雇用統計の足が、夏も冬もファイルの 8:30 に出る)。NY の時計として読み、UTC に直す。
使い方: python3 -I -B q247_hist_table.py <zip の置き場> <出力 npz> [通貨,…]"""
import sys, os, io, zipfile, datetime as dt, numpy as np
from zoneinfo import ZoneInfo
sys.dont_write_bytecode = True
U = dt.timezone.utc; NY = ZoneInfo('America/New_York'); T0 = int(dt.datetime(2003, 1, 1, tzinfo=U).timestamp()) // 60; T1 = int(dt.datetime(2012, 1, 1, tzinfo=U).timestamp()) // 60; N = T1 - T0
def load(d, p):
    K = 1000 if p.endswith('JPY') else 100000; o = np.full(N, -1, np.int32); c = np.full(N, -1, np.int32); h = np.zeros(N, np.int32); day = {}; off = {}; n = dup = 0; dig = {}
    for y in range(2003, 2012):
        q = '%s/%s_%d.zip' % (d, p, y)
        if not os.path.exists(q): print(p, y, 'の年のファイルが無い(飛ばす)'); continue
        z = zipfile.ZipFile(q); f = [x for x in z.namelist() if x.lower().endswith('.csv')]; assert len(f) == 1, f; k5 = kn = 0
        for l in io.TextIOWrapper(z.open(f[0]), 'ascii'):
            a = l.strip().split(';')
            if len(a) < 5: continue
            k = a[0][:8]
            if k not in day: day[k] = int(dt.datetime(int(k[:4]), int(k[4:6]), int(k[6:]), tzinfo=U).timestamp()) // 60 - T0; y_, m_, d_ = int(k[:4]), int(k[4:6]), int(k[6:]); off[k] = [-int(dt.datetime(y_, m_, d_, hh, tzinfo=NY).utcoffset().total_seconds()) // 60 for hh in range(24)]
            hh = int(a[0][9:11]); i = day[k] + hh * 60 + int(a[0][11:13]) + off[k][hh]; n += 1
            if not 0 <= i < N: continue
            v = [round(float(x) * K) for x in a[1:5]]; dup += o[i] >= 0; o[i], c[i], h[i] = v[0], v[3], v[1] - v[2]; kn += 1; k5 += v[0] % 10 != 0
        dig[y] = k5 / max(kn, 1)
    return o, c, h, n, dup, dig
if __name__ == '__main__':
    if len(sys.argv) not in (3, 4): sys.exit(__doc__)
    out = {'t0': np.array(T0)}
    for p in (sys.argv[3].split(',') if len(sys.argv) > 3 else ('AUDUSD', 'AUDJPY', 'USDJPY', 'EURUSD', 'NZDUSD', 'EURAUD')):
        o, c, h, n, dup, dig = load(sys.argv[1], p); out[p + '_o'], out[p + '_c'], out[p + '_h'] = o, c, h
        print(p, '足', n, '重なり', dup, '細かい桁の割合', ' '.join('%d:%.0f%%' % (y, 100 * v) for y, v in dig.items()), flush=True)
    np.savez(sys.argv[2], **out); print('saved')
