#!/usr/bin/env python3
"""Coinbase の公開の 1 分足(BTC-USD・ETH-USD)を、1 秒に 1 回ずつ取って、1 日 1 ファイルで置く(ある日は取らない)。Q249・Q250 の「別の出どころ」の確かめ用。
使い方: python3 -I -B fetch_coinbase.py <出力> <BTC-USD など> <最初の日> <最後の日> [HH:MM(UTC、その前後 30 分だけ) | LON08:30(ロンドン時刻)]"""
import sys, os, json, time, ssl, urllib.request, datetime as dt
from zoneinfo import ZoneInfo
U = dt.timezone.utc
def get(p, a, b, ctx):
    u = 'https://api.exchange.coinbase.com/products/%s/candles?granularity=60&start=%s&end=%s' % (p, a.strftime('%Y-%m-%dT%H:%M:%SZ'), b.strftime('%Y-%m-%dT%H:%M:%SZ'))
    with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'python-urllib'}), timeout=30, context=ctx) as r: return json.load(r)
def main(out, p, d0, d1, at=None):
    os.makedirs(out, exist_ok=True); ctx = ssl.create_default_context(cafile=os.environ.get('SSL_CERT_FILE')); d, e = dt.date.fromisoformat(d0), dt.date.fromisoformat(d1); bad = 0
    while d <= e:
        f = os.path.join(out, '%s_%s%s.json' % (p, d, '_w' if at else ''))
        if not os.path.exists(f):
            z = dt.datetime(d.year, d.month, d.day, tzinfo=U); L = [(z + dt.timedelta(minutes=300 * i), z + dt.timedelta(minutes=min(1440, 300 * i + 300) - 1)) for i in range(5)]
            if at: h, m = map(int, at[-5:].split(':')); c = dt.datetime(d.year, d.month, d.day, h, m, tzinfo=ZoneInfo('Europe/London') if at.startswith('LON') else U).astimezone(U); L = [(c - dt.timedelta(minutes=30), c + dt.timedelta(minutes=30))]
            rows = []; ok = True
            for a, b in L:
                try: r = get(p, a, b, ctx); assert isinstance(r, list); rows += r; bad = 0
                except Exception as x: ok = False; bad += 1; print('失敗', p, a, repr(x)[:120], flush=True); time.sleep(10)
                if bad >= 5: print('失敗が続いたのでやめる'); sys.exit(1)
                time.sleep(1.0)
            if ok: json.dump(sorted(rows), open(f + '.part', 'w')); os.replace(f + '.part', f); print('ok', os.path.basename(f), len(rows), flush=True)
        d += dt.timedelta(days=1)
if __name__ == '__main__': main(*sys.argv[1:6])
