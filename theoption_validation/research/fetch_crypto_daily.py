#!/usr/bin/env python3
"""暗号資産の 1 分足を、取引所(Binance)の公開の保管庫 data.binance.vision から 1 日ごとに取る(月のファイルがまだ無い月に使う)。1 本ずつ、間を 0.5 秒空ける。付いてくる指紋(CHECKSUM)と合わなければ捨てる。
使い方: python3 -I -B fetch_crypto_daily.py <置き場> <記号 例 BTCUSDT> <始め 2026-12-01> <終わり 2026-12-29>
"""
import datetime as dt, hashlib, os, sys, time, urllib.request, urllib.error
BASE = "https://data.binance.vision/data/spot/daily/klines/%s/1m/%s"
def get(url):
    with urllib.request.urlopen(url, timeout=60) as r: return r.read()
def main(out, sym, a, b):
    d, e, bad = dt.date.fromisoformat(a), dt.date.fromisoformat(b), 0
    while d <= e:
        n = "%s-1m-%s.zip" % (sym, d); p = os.path.join(out, n)
        if not os.path.exists(p):
            try:
                want = get(BASE % (sym, n + ".CHECKSUM")).split()[0].decode(); time.sleep(0.2); body = get(BASE % (sym, n)); got = hashlib.sha256(body).hexdigest()
                if got != want: print("指紋が合わない", n); bad += 1
                else: open(p + ".tmp", "wb").write(body); os.replace(p + ".tmp", p); print("ok", n, len(body), flush=True)
            except urllib.error.HTTPError as x: print("取れない", n, x.code, flush=True); bad += 1
            if bad >= 5: sys.exit("失敗が 5 回 → 止める")
            time.sleep(0.5)
        d += dt.timedelta(days=1)
if __name__ == "__main__": main(*sys.argv[1:5])
