"""Deriv の公開の配信(鍵なし・読むだけ)から、窓の一覧(SYMBOL start end)のティックを保存する。発注しない。口座に触れない。値は画面に出さない。
使い方: python3 -I -B tick_fetch2.py WINDOWS.txt OUTDIR PACE_SEC [QUIET.txt]
保存: OUTDIR/<SYMBOL>.jsonl(1 行 = {"s","a","b","times","prices"}。もうある窓は飛ばす。断られた窓と空だった窓は、動かし直すと取り直す)。
"""
import asyncio, json, ssl, os, sys, datetime as dt
import websockets
URL = "wss://api.derivws.com/trading/v1/options/ws/public"; UTC = dt.timezone.utc
def quiet_wait(path):
    try: lines = open(path).read().split()
    except (OSError, TypeError): return 0
    now = dt.datetime.now(UTC); sec = now.hour * 3600 + now.minute * 60 + now.second; f = lambda x: int(x[0:2]) * 3600 + int(x[3:5]) * 60 + int(x[6:8])
    for ln in lines:
        try: a, b = (f(x) for x in ln.split("-"))
        except Exception: continue
        if a <= sec < b: return b - sec + 1
    return 0
def have(out):
    """もう取れている窓。断られた窓と空だった窓は入れない(動かし直すと、もう一度取る)"""
    done = set()
    for fn in os.listdir(out):
        if fn.endswith(".jsonl"):
            for ln in open(os.path.join(out, fn)):
                try: o = json.loads(ln); o["times"] and done.add((o["s"], o["a"], o["b"]))
                except Exception: pass
    return done
async def run(wpath, out, pace, quiet):
    ctx = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE")); os.makedirs(out, exist_ok=True)
    wins = [(x.split()[0], int(x.split()[1]), int(x.split()[2])) for x in open(wpath).read().splitlines() if x.strip()]
    done = have(out)
    todo = [w for w in wins if w not in done]; print("windows", len(wins), "todo", len(todo), "pace", pace, flush=True)
    i = 0; nfail = 0; nrl = 0; short = 0
    while i < len(todo):
        try:
            async with websockets.connect(URL, ssl=ctx, open_timeout=20) as ws:
                while i < len(todo):
                    q = quiet_wait(quiet)
                    if q > 0: print("quiet window: sleep %d s" % q, flush=True); await asyncio.sleep(q); continue
                    s, a, b = todo[i]
                    await ws.send(json.dumps({"ticks_history": s, "start": a, "end": b, "style": "ticks", "count": 5000}))
                    r = json.loads(await asyncio.wait_for(ws.recv(), 40)); err = r.get("error")
                    if err and err.get("code") == "RateLimit":
                        nrl += 1; pace = min(pace * 1.25, 20); print("ratelimit #%d -> pace %.1f, sleep 120 %s" % (nrl, pace, dt.datetime.now(UTC).strftime("%H:%M:%S")), flush=True); await asyncio.sleep(120); continue
                    h = r.get("history") or {}; ts = h.get("times") or []; ps = h.get("prices") or []
                    keep = [(t, p) for t, p in zip(ts, ps) if a <= t <= b]
                    o = {"s": s, "a": a, "b": b, "times": [t for t, _ in keep], "prices": [p for _, p in keep]}
                    if err: o["error"] = err
                    if len(ts) != len(keep): o["returned"] = len(ts)
                    with open(os.path.join(out, s + ".jsonl"), "a") as f: f.write(json.dumps(o) + "\n")
                    if len(keep) < 40: short += 1
                    i += 1; nfail = 0
                    if i % 50 == 0: print(i, len(todo), s, dt.datetime.fromtimestamp(a, UTC).strftime("%Y-%m-%d %H:%M"), "ticks", len(keep), "short", short, "pace %.1f" % pace, dt.datetime.now(UTC).strftime("%H:%M:%S"), flush=True)
                    await asyncio.sleep(pace)
        except Exception as e:
            nfail += 1; print("reconnect after", repr(e)[:100], flush=True)
            if nfail > 30: print("too many failures; stop", flush=True); return 1
            await asyncio.sleep(15)
    print("done; short windows", short, flush=True); return 0
if __name__ == "__main__":
    sys.exit(asyncio.run(run(sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4] if len(sys.argv) > 4 else None)))
