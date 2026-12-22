"""Deriv: 休止(21:50〜23:00 UTC)をまたぐ形が買えるかを、公開の窓口の提示だけで確かめる(発注しない・口座に触れない)。
06:00 JST より前(20:40〜20:58 UTC = 冬の 05:40〜05:58 JST)に走らせる。21:00 UTC を過ぎると 5 時間未満の形は全部断られる(2026-12-22 の実測)。結果は deriv_span_test.csv に足す。
使い方: SSL_CERT_FILE=/root/.ccr/ca-bundle.crt python3 deriv_span_test.py
"""
import os, json, ssl, csv, asyncio, calendar, datetime as dt
URL = "wss://api.derivws.com/trading/v1/options/ws/public"
async def main():
    import websockets
    now = dt.datetime.utcnow(); d = now.date(); ep = lambda h, m, s=0, add=0: calendar.timegm((dt.datetime(d.year, d.month, d.day, h, m, s) + dt.timedelta(days=add)).timetuple())
    base = {"proposal": 1, "amount": 10, "basis": "stake", "currency": "USD"}
    tests = [("USDJPY PUT 満期 23:05 UTC(06:00 JST より前に建てて日替わりをまたぐ)", dict(underlying_symbol="frxUSDJPY", contract_type="PUT", date_expiry=ep(23, 5))),
             ("USDJPY PUT 満期 23:30 UTC", dict(underlying_symbol="frxUSDJPY", contract_type="PUT", date_expiry=ep(23, 30))),
             ("USDJPY PUT 満期 22:30 UTC(休止の中)", dict(underlying_symbol="frxUSDJPY", contract_type="PUT", date_expiry=ep(22, 30))),
             ("USDJPY PUT 長さ 3 時間", dict(underlying_symbol="frxUSDJPY", contract_type="PUT", duration=3, duration_unit="h")),
             ("USDJPY PUT 長さ 4 時間", dict(underlying_symbol="frxUSDJPY", contract_type="PUT", duration=4, duration_unit="h")),
             ("USDJPY CALL 長さ 3 時間", dict(underlying_symbol="frxUSDJPY", contract_type="CALL", duration=3, duration_unit="h")),
             ("GBPJPY PUT 満期 23:05 UTC", dict(underlying_symbol="frxGBPJPY", contract_type="PUT", date_expiry=ep(23, 5))),
             ("EURJPY CALL 長さ 4 時間(夜の脚を 04:15〜 に建てて休止をまたぐ形の代わり)", dict(underlying_symbol="frxEURJPY", contract_type="CALL", duration=4, duration_unit="h")),
             ("USDJPY CALL 満期 23:05 UTC", dict(underlying_symbol="frxUSDJPY", contract_type="CALL", date_expiry=ep(23, 5))),
             ("USDJPY CALL 長さ 4 時間", dict(underlying_symbol="frxUSDJPY", contract_type="CALL", duration=4, duration_unit="h")),
             ("USDJPY PUT 満期 00:50 UTC(翌日)", dict(underlying_symbol="frxUSDJPY", contract_type="PUT", date_expiry=ep(0, 50, 0, 1))),
             ("GBPJPY PUT 長さ 4 時間", dict(underlying_symbol="frxGBPJPY", contract_type="PUT", duration=4, duration_unit="h")),
             ("AUDJPY PUT 長さ 4 時間", dict(underlying_symbol="frxAUDJPY", contract_type="PUT", duration=4, duration_unit="h")),
             ("USDJPY PUT 長さ 45 分(比べる相手、休止の前に終わる)", dict(underlying_symbol="frxUSDJPY", contract_type="PUT", duration=45, duration_unit="m"))]
    ctx = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE") or None); rows = []
    async with websockets.connect(URL, ssl=ctx, open_timeout=20) as ws:
        for nm, kw in tests:
            await ws.send(json.dumps(dict(base, **kw))); r = json.loads(await asyncio.wait_for(ws.recv(), 20)); p = r.get("proposal") or {}; e = r.get("error") or {}
            rows.append([now.strftime("%Y-%m-%d %H:%M:%S"), nm, p.get("payout", ""), p.get("ask_price", ""), p.get("spot", ""), e.get("code", ""), e.get("message", "")]); print(rows[-1]); await asyncio.sleep(0.5)
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "deriv_span_test.csv"); new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        if new: w.writerow(["t_utc", "test", "payout", "ask", "spot", "error_code", "error"])
        w.writerows(rows)
asyncio.run(main())
