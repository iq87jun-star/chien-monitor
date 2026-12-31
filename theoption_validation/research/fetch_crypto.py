#!/usr/bin/env python3
"""暗号資産の 1 分足を、取引所(Binance)の公開の保管庫 data.binance.vision から月ごとに取る。1 本ずつ、間を 1 秒空ける。付いてくる指紋(CHECKSUM)と合わなければ捨てる。
使い方: python3 -I -B fetch_crypto.py <置き場> <記号 例 BTCUSDT> <始め 2017-08> <終わり 2026-11>
"""
import hashlib, os, sys, time, urllib.request, urllib.error
BASE = "https://data.binance.vision/data/spot/monthly/klines/%s/1m/%s"
def get(url):
    with urllib.request.urlopen(url, timeout=60) as r: return r.read()
def main(out, sym, a, b):
    y, m = map(int, a.split("-")); y1, m1 = map(int, b.split("-")); bad = 0
    while (y, m) <= (y1, m1):
        n = "%s-1m-%04d-%02d.zip" % (sym, y, m); p = os.path.join(out, n)
        if not os.path.exists(p):
            try:
                want = get(BASE % (sym, n + ".CHECKSUM")).split()[0].decode(); time.sleep(0.3); body = get(BASE % (sym, n)); got = hashlib.sha256(body).hexdigest()
                if got != want: print("指紋が合わない", n); bad += 1
                else: open(p + ".tmp", "wb").write(body); os.replace(p + ".tmp", p); print("ok", n, len(body), flush=True)
            except urllib.error.HTTPError as e: print("取れない", n, e.code, flush=True); bad += 1
            if bad >= 5: sys.exit("失敗が 5 回 → 止める")
            time.sleep(1)
        m += 1
        if m == 13: y, m = y + 1, 1
if __name__ == "__main__": main(*sys.argv[1:5])
