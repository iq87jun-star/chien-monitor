#!/usr/bin/env python3
"""Deriv の倍率が何で決まるかを調べるための一回分の測定(公開 API・読むだけ)。通貨 × 期間ごとに Rise / Fall の倍率と、直前の値動き(1 分足 24 時間分)を取る。
出力: deriv_model.csv(t_utc, symbol, form, minutes, r_call, r_put, p_up(手数料を除いた上の確率), over(2 つの確率の合計), ret5, ret15, ret60, ret240, ret1440(bp), vol60(bp/分))
使い方: SSL_CERT_FILE=... python3 deriv_model_probe.py [出力先のフォルダ]
"""
import os, sys, json, csv, ssl, time, asyncio, math, datetime as dt
URL = "wss://api.derivws.com/trading/v1/options/ws/public"; UTC = dt.timezone.utc
SYMS = ["frxUSDJPY", "frxEURJPY", "frxGBPJPY", "frxAUDJPY", "frxEURUSD", "frxGBPUSD", "frxAUDUSD", "frxUSDCHF", "frxEURAUD", "frxEURGBP", "frxUSDCAD", "frxEURCHF"]
FORMS = [("m15", {"duration": 15, "duration_unit": "m"}), ("h1", {"duration": 1, "duration_unit": "h"}), ("h4", {"duration": 4, "duration_unit": "h"}), ("eod", None)]
COLS = ["t_utc", "symbol", "form", "minutes", "r_call", "r_put", "p_up", "over", "ret5", "ret15", "ret60", "ret240", "ret1440", "vol60", "spot"]
def next_eod(now):
    e = now.replace(hour=21, minute=0, second=0, microsecond=0); return e if (e - now).total_seconds() > 900 else e + dt.timedelta(days=1)
async def main(out_dir):
    ca = os.environ.get("SSL_CERT_FILE"); ctx = ssl.create_default_context(cafile=ca) if ca and os.path.exists(ca) else ssl.create_default_context(); rows = []
    async with websockets.connect(URL, ssl=ctx, open_timeout=20, max_size=None) as ws:
        async def q(o):
            await ws.send(json.dumps(o)); return json.loads(await asyncio.wait_for(ws.recv(), 20))
        for sym in SYMS:
            now = dt.datetime.now(UTC)
            h = await q({"ticks_history": sym, "end": "latest", "count": 1441, "style": "candles", "granularity": 60}); c = [x["close"] for x in (h.get("candles") or [])]
            if len(c) < 300: print(sym, "no history", json.dumps(h.get("error"))[:120]); continue
            ret = lambda n: round(1e4 * math.log(c[-1] / c[-1 - n]), 2) if len(c) > n else ""
            d = [1e4 * math.log(c[i] / c[i - 1]) for i in range(len(c) - 60, len(c))]; vol = round(math.sqrt(sum(x * x for x in d) / len(d)), 3)
            for name, body in FORMS:
                b = dict(body) if body else {"date_expiry": int(next_eod(now).timestamp())}; r = {}
                for ct in ("CALL", "PUT"):
                    p = (await q(dict({"proposal": 1, "amount": 10, "basis": "stake", "contract_type": ct, "currency": "USD", "underlying_symbol": sym}, **b))).get("proposal") or {}
                    r[ct] = (p.get("payout") or 0) / 10; exp = p.get("date_expiry"); await asyncio.sleep(0.8)
                if r["CALL"] and r["PUT"]:
                    ic, ip = 1 / r["CALL"], 1 / r["PUT"]
                    rows.append([now.strftime("%Y-%m-%d %H:%M:%S"), sym, name, round((exp - now.timestamp()) / 60) if exp else "", r["CALL"], r["PUT"], round(ic / (ic + ip), 4), round(ic + ip, 4), ret(5), ret(15), ret(60), ret(240), ret(1440), vol, c[-1]])
    p = os.path.join(out_dir, "deriv_model.csv"); new = not os.path.exists(p)
    with open(p, "a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if new: w.writerow(COLS)
        w.writerows(rows)
    print(len(rows), "rows")
if __name__ == "__main__":
    import websockets
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))))
