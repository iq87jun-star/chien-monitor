#!/usr/bin/env python3
"""暗号資産の 1 秒足(Binance の公開の保管庫)を月ごとに取り、指紋を確かめてから、秒ごとの始値(× 100 の整数)だけの npz にして置く(zip は残さない)。Q250 の「1〜10 秒の遅れ」の確かめ用。
使い方: python3 -I -B fetch_crypto_1s.py <置き場> <BTCUSDT など> <始め 2025-12> <終わり 2026-11>"""
import csv, datetime as dt, hashlib, io, os, sys, time, urllib.request, zipfile
import numpy as np
BASE = 'https://data.binance.vision/data/spot/monthly/klines/%s/1s/%s'; U = dt.timezone.utc
def get(u):
    with urllib.request.urlopen(u, timeout=300) as r: return r.read()
def main(out, sym, a, b):
    os.makedirs(out, exist_ok=True); y, m = map(int, a.split('-')); y1, m1 = map(int, b.split('-')); bad = 0
    while (y, m) <= (y1, m1):
        n = '%s-1s-%04d-%02d.zip' % (sym, y, m); p = os.path.join(out, n[:-4] + '.npz')
        if not os.path.exists(p):
            try:
                want = get(BASE % (sym, n + '.CHECKSUM')).split()[0].decode(); time.sleep(.5); body = get(BASE % (sym, n)); assert hashlib.sha256(body).hexdigest() == want, '指紋が合わない'; t0 = int(dt.datetime(y, m, 1, tzinfo=U).timestamp()); t1 = int(dt.datetime(y + (m == 12), m % 12 + 1, 1, tzinfo=U).timestamp()); o = np.full(t1 - t0, -1, np.int64); z = zipfile.ZipFile(io.BytesIO(body)); k = 0
                for r in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), 'ascii')):
                    if not r[0].isdigit(): continue
                    t = int(r[0]); t = t // 1000 if t > 10**14 else t; o[t // 1000 - t0] = round(float(r[1]) * 100); k += 1
                np.savez_compressed(p + '.part.npz', t0=np.array(t0), o=o, sha=np.array(want)); os.replace(p + '.part.npz', p); print('ok', n, len(body), '秒', k, '欠け', int((o < 0).sum()), flush=True)
            except Exception as e: print('取れない', n, repr(e)[:160], flush=True); bad += 1; time.sleep(10)
            if bad >= 5: sys.exit('失敗が 5 回 → 止める')
            time.sleep(1)
        m += 1
        if m == 13: y, m = y + 1, 1
if __name__ == '__main__': main(*sys.argv[1:5])
