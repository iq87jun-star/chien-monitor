"""Deriv の公開の配信(鍵なし・読むだけ)から、1 分足(その日の 00:00〜23:59 UTC)を日ごとに保存する。発注しない。口座に触れない。FXCM の週のファイルに無い日を、q239_build_table.py の 3 番目の引数として埋めるのに使う(取れるのは 1 年ほど前まで)。
使い方: SSL_CERT_FILE=<証明書> python3 -I -B candle_fetch.py OUTDIR START(YYYY-MM-DD) END SYMBOL [SYMBOL ...]   例: … deriv/ 2027-01-04 2027-01-08 frxUSDJPY
保存: OUTDIR/<SYMBOL>/<YYYY-MM-DD>.json.gz(candles の配列そのまま)。もうある日は飛ばすので、終わった日だけを頼む(途中の日を取ると、欠けたまま残る)。配信元が古い日を返さない時(今日の足が返る)は .none を置く。6 秒に 1 回、同時に動かすのは 1 つだけ。
"""
import asyncio, json, ssl, os, sys, gzip, datetime as dt
import websockets
URL = "wss://api.derivws.com/trading/v1/options/ws/public"; UTC = dt.timezone.utc
def quiet_wait(out):
    """OUTDIR/quiet.txt の各行 HH:MM:SS-HH:MM:SS(UTC、毎日)の間は問い合わせない(ほかの記録の読み取りと枠を取り合わないため)。今その中なら、終わりまでの秒数。"""
    try: lines = open(os.path.join(out, "quiet.txt")).read().split()
    except OSError: return 0
    now = dt.datetime.now(UTC); sec = now.hour * 3600 + now.minute * 60 + now.second; f = lambda x: int(x[0:2]) * 3600 + int(x[3:5]) * 60 + int(x[6:8])
    for ln in lines:
        try: a, b = (f(x) for x in ln.split("-"))
        except Exception: continue
        if a <= sec < b: return b - sec + 1
    return 0
async def run(out, d0, d1, syms):
    ca = os.environ.get("SSL_CERT_FILE"); ctx = ssl.create_default_context(cafile=ca) if ca else ssl.create_default_context()
    todo = []
    for s in syms:
        os.makedirs(os.path.join(out, s), exist_ok=True); d = d1
        while d >= d0:   # 新しい日から(古い日は配信元が持っていないことがある)
            p = os.path.join(out, s, "%s.json.gz" % d)
            if d.weekday() < 5 and not os.path.exists(p) and not os.path.exists(p + ".none"): todo.append((s, d, p))
            d -= dt.timedelta(days=1)
    print("todo", len(todo), flush=True); i = 0; pace = 6.0; nfail = 0
    while i < len(todo):
        try:
            async with websockets.connect(URL, ssl=ctx, open_timeout=20) as ws:
                while i < len(todo):
                    q = quiet_wait(out)
                    if q > 0: print("quiet window: sleep %d s %s" % (q, dt.datetime.now(UTC).strftime("%H:%M:%S")), flush=True); await asyncio.sleep(q); continue
                    s, d, p = todo[i]; t0 = int(dt.datetime(d.year, d.month, d.day, tzinfo=UTC).timestamp())
                    await ws.send(json.dumps({"ticks_history": s, "start": t0, "end": t0 + 86399, "style": "candles", "granularity": 60, "count": 5000}))
                    r = json.loads(await asyncio.wait_for(ws.recv(), 40)); err = r.get("error")
                    if err:
                        if err.get("code") == "RateLimit": pace = min(pace * 1.15, 20); print("ratelimit -> pace %.1f, sleep 120 %s" % (pace, dt.datetime.now(UTC).strftime("%H:%M:%S")), flush=True); await asyncio.sleep(120); continue
                        open(p + ".none", "w").write(json.dumps(err)); i += 1; await asyncio.sleep(pace); continue
                    c = r.get("candles") or []
                    inday = [x for x in c if t0 <= x["epoch"] <= t0 + 86399]
                    if not inday: open(p + ".none", "w").write("no candles in day (returned %d, first %s)" % (len(c), c[0]["epoch"] if c else None))
                    else:
                        with gzip.open(p, "wt", encoding="utf-8") as f: json.dump(inday, f)
                    i += 1; nfail = 0
                    if i % 25 == 0: print(i, len(todo), s, d, len(inday), "pace %.1f" % pace, flush=True)
                    await asyncio.sleep(pace)
        except Exception as e:
            nfail += 1; print("reconnect after", repr(e)[:120], flush=True)
            if nfail > 30: print("too many failures; stop", flush=True); return 1
            await asyncio.sleep(15)
    print("done", flush=True); return 0
if __name__ == "__main__":
    out = sys.argv[1]; d0, d1 = (dt.date.fromisoformat(x) for x in sys.argv[2:4]); sys.exit(asyncio.run(run(out, d0, d1, sys.argv[4:])))
