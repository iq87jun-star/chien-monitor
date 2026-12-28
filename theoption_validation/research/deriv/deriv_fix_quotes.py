"""ロンドン 16 時の値決めの時刻に、Deriv の 15 分・60 分の上がる・下がるの倍率を上下とも読んで記録する(発注しない。公開の配信だけ)。
Q191(追補372・373): 値決めの直後 15 分の逆張りが、倍率の上下の差で消えるかどうかを見る。
記録: 値決めの 60 分前の値、値決めの時刻の値、CALL・PUT の倍率(15 分・16 分・60 分)、15 分後・16 分後・60 分後の値。
2026-12-28 から(追補407 の残りの候補): 16 分の倍率と 16 分後の値(AUDNZD の逆張りを 16 分で買う案の前向きの記録)、
  EURUSD・GBPUSD・USDCHF の 60 分の倍率(月末ロンドン 16 時の脚を Deriv の 60 分に置く案の倍率の門)を足した。列は後ろに足しただけで、前の列は同じ。
使い方: python3 deriv_fix_quotes.py [--now]   (--now = 時刻を待たずに今の値で試す。記録の fix_utc は今の時刻)
"""
import asyncio, csv, datetime as dt, json, os, sys, time
import websockets
URL = "wss://api.derivws.com/trading/v1/options/ws/public"; UTC = dt.timezone.utc
SYMS = ("frxAUDNZD", "frxEURNZD", "frxAUDUSD", "frxUSDJPY"); SYMS60 = ("frxEURUSD", "frxGBPUSD", "frxUSDCHF")   # SYMS60 は 60 分の倍率だけ
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "deriv_fix_quotes.csv")
COLS = ["fix_utc", "symbol", "px_m60", "px_fix", "pre_dir", "call15", "put15", "call60", "put60", "fade_side", "fade_payout15", "px_p15", "fade_win15", "px_p60", "fade_win60", "note", "call16", "put16", "fade_payout16", "px_p16", "fade_win16"]
def london_fix_utc(day):
    ls = lambda m: max(dt.date(day.year, m, x) for x in range(25, 32) if dt.date(day.year, m, x).weekday() == 6)
    return dt.datetime(day.year, day.month, day.day, 15 if ls(3) <= day < ls(10) else 16, tzinfo=UTC)
async def call(ws, q):
    await ws.send(json.dumps(q)); return json.loads(await asyncio.wait_for(ws.recv(), 20))
async def px_at(ws, sym, t):
    """t(UTC)以前の最後の値。"""
    r = await call(ws, {"ticks_history": sym, "end": int(t.timestamp()), "count": 1, "style": "ticks"})
    try: return float(r["history"]["prices"][-1])
    except Exception: return None
async def payout(ws, sym, ct, dur):
    r = await call(ws, {"proposal": 1, "amount": 10, "basis": "stake", "contract_type": ct, "currency": "USD", "duration": dur, "duration_unit": "m", "underlying_symbol": sym})
    try: return round(float(r["proposal"]["payout"]) / 10, 4)
    except Exception: return None
async def snap(fix):
    rows = []
    async with websockets.connect(URL) as ws:
        for s in SYMS + SYMS60:
            r = {"fix_utc": fix.strftime("%Y-%m-%d %H:%M"), "symbol": s, "px_m60": await px_at(ws, s, fix - dt.timedelta(minutes=60)), "px_fix": await px_at(ws, s, fix)}
            forms = (("call15", "CALL", 15), ("put15", "PUT", 15), ("call16", "CALL", 16), ("put16", "PUT", 16), ("call60", "CALL", 60), ("put60", "PUT", 60)) if s in SYMS else (("call60", "CALL", 60), ("put60", "PUT", 60))
            for k, ct, d in forms: r[k] = await payout(ws, s, ct, d)
            if r["px_m60"] and r["px_fix"] and r["px_m60"] != r["px_fix"]:
                up = r["px_fix"] > r["px_m60"]; r.update(pre_dir="up" if up else "down", fade_side="PUT" if up else "CALL", fade_payout15=r.get("put15") if up else r.get("call15"), fade_payout16=r.get("put16") if up else r.get("call16"))
            rows.append(r)
    return rows
async def settle(rows, fix):
    async with websockets.connect(URL) as ws:
        for r in rows:
            for m in (15, 16, 60):
                if dt.datetime.now(UTC) < fix + dt.timedelta(minutes=m): continue
                p = await px_at(ws, r["symbol"], fix + dt.timedelta(minutes=m)); r[f"px_p{m}"] = p
                if p and r.get("fade_side") and r["px_fix"]: r[f"fade_win{m}"] = int(p > r["px_fix"] if r["fade_side"] == "CALL" else p < r["px_fix"])
def save(rows):
    old = list(csv.DictReader(open(OUT, encoding="utf-8"))) if os.path.exists(OUT) else []; key = {(r["fix_utc"], r["symbol"]) for r in rows}
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS); w.writeheader(); [w.writerow({k: ("" if r.get(k) is None else r.get(k, "")) for k in COLS}) for r in [o for o in old if (o["fix_utc"], o["symbol"]) not in key] + rows]
def main():
    now = dt.datetime.now(UTC); test = "--now" in sys.argv; fix = now.replace(second=0, microsecond=0) if test else london_fix_utc(now.date())
    w = (fix - dt.datetime.now(UTC)).total_seconds()
    if not test and not -30 <= w <= 600: print("値決めの時刻の前 10 分以内に動かす(今は対象外)", fix); return 1
    if w > 0: time.sleep(w + 2)
    rows = asyncio.run(snap(fix))
    for r in rows: r["note"] = "test" if test else ""
    save(rows); print(json.dumps(rows, ensure_ascii=False)[:900])
    if test: return 0
    for m in (15, 16, 60):
        time.sleep(max(0, (fix + dt.timedelta(minutes=m, seconds=5) - dt.datetime.now(UTC)).total_seconds())); asyncio.run(settle(rows, fix)); save(rows)
    print(json.dumps([{k: r.get(k) for k in ("symbol", "pre_dir", "fade_side", "fade_payout15", "fade_win15", "fade_payout16", "fade_win16", "fade_win60")} for r in rows], ensure_ascii=False)); return 0
if __name__ == "__main__": sys.exit(main())
