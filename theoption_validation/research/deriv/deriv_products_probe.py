"""Deriv: 為替の Rise/Fall 以外の商品(株価指数・金の数日〜1 年の Rise/Fall)の倍率を、公開の窓口の提示で読む(発注しない・口座に触れない)。
米国の株式の取引時間(14:30〜21:00 UTC)に走らせる。結果は deriv_products.csv に足す。同じ銘柄で断りが 2 回続いたら、その銘柄は飛ばす。
使い方: SSL_CERT_FILE=/root/.ccr/ca-bundle.crt python3 deriv_products_probe.py
"""
import os, json, ssl, csv, asyncio, datetime as dt
URL = "wss://api.derivws.com/trading/v1/options/ws/public"
SYMS = ("OTC_SPC", "OTC_NDX", "OTC_DJI", "OTC_N225", "OTC_GDAXI", "frxXAUUSD", "frxUSDJPY")
FORMS = ((15, "m"), (1, "h"), (7, "d"), (30, "d"), (90, "d"), (365, "d"))
async def main():
    import websockets
    now = dt.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"); rows = []
    ctx = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE") or None)
    async with websockets.connect(URL, ssl=ctx, open_timeout=20, max_size=None) as ws:
        for sym in SYMS:
            bad = 0
            for du, un in FORMS:
                for ct in ("CALL", "PUT"):
                    if bad >= 2: continue
                    await ws.send(json.dumps({"proposal": 1, "amount": 10, "basis": "stake", "currency": "USD", "underlying_symbol": sym, "contract_type": ct, "duration": du, "duration_unit": un}))
                    r = json.loads(await asyncio.wait_for(ws.recv(), 25)); p = r.get("proposal") or {}; e = r.get("error") or {}
                    ratio = round(float(p["payout"]) / float(p["ask_price"]), 4) if p.get("payout") and p.get("ask_price") else ""
                    bad = 0 if p else bad + (0 if "duration" in (e.get("message") or "") else 1)
                    rows.append([now, sym, ct, f"{du}{un}", p.get("payout", ""), ratio, p.get("spot", ""), e.get("message", "")]); print(rows[-1]); await asyncio.sleep(0.8)
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "deriv_products.csv"); new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        if new: w.writerow(["t_utc", "symbol", "contract_type", "duration", "payout", "ratio", "spot", "error"])
        w.writerows(rows)
asyncio.run(main())
