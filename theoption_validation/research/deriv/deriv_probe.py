#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deriv の公開 API(鍵なし・読むだけ)から、今の脚に当たる形の提示(払い戻し)を記録する(追補292、ユーザー決定 2026-12-14「進めて」)。発注はしない。口座にも触れない。

目的: theoption の脚を Deriv にも置けるかを、実際の提示で確かめる。発注の時刻(00:00・02:00・05:00・08:00・09:55・月末の時刻)に起動し、
  その時点の Rise(CALL)/ Fall(PUT)の払い戻しを 1 行ずつ deriv_quotes.csv に足す。賭け金 10 USD に対する払い戻し ÷ 10 = 倍率。
窓口: wss://api.derivws.com/trading/v1/options/ws/public(認証なし)。制限は proposal が毎分 80 回(1 回の起動は 30 回以内)。
使い方: python deriv_probe.py            … 今の時刻に近い形だけ
        python deriv_probe.py --all      … 全部の形(確認用)
"""
import os, sys, json, csv, ssl, time, asyncio, datetime as dt

HERE = os.path.dirname(os.path.abspath(__file__))
URL = "wss://api.derivws.com/trading/v1/options/ws/public"; STAKE = 10; UTC = dt.timezone.utc
JPY5 = ("frxUSDJPY", "frxEURJPY", "frxGBPJPY")   # CHFJPY・CADJPY は Deriv に無い(12/14 の確認で InvalidInputAsset)
# (名前, 起動の時刻 UTC 時:分, 通貨, 形)。形 = ("eod",) 次の 21:00 UTC(= 06:00 JST)満期 / ("min", 分)
SPECS = [("uj00", (15, 0), ("frxUSDJPY",), ("eod",)), ("night02", (17, 0), ("frxUSDJPY", "frxAUDJPY"), ("eod",)), ("uj05", (20, 0), ("frxUSDJPY",), ("eod",)),
         # 追記295: 期間固定の形(1h/4h は直前の値動きで倍率が傾かない)が脚の時刻でも同じ倍率かを確かめる。3 つ目 = 条件判定用の前の値(分前)
         ("uj00_fix", (15, 0), ("frxUSDJPY",), ("min", 360, 240)), ("night02_fix", (17, 0), ("frxUSDJPY", "frxAUDJPY"), ("min", 240, 240)), ("uj05_fix", (20, 0), ("frxUSDJPY",), ("min", 60, 240)),
         ("ea08", (23, 0), ("frxEURAUD",), ("eod",)), ("nakane", (0, 55), JPY5, ("min", 15)),
         ("fix_pre_s", (14, 0), ("frxEURUSD", "frxGBPUSD", "frxAUDUSD", "frxUSDCHF"), ("min", 60)), ("fix_pre_w", (15, 0), ("frxEURUSD", "frxGBPUSD", "frxAUDUSD", "frxUSDCHF"), ("min", 60)),
         ("fix_post_w", (16, 0), ("frxEURUSD", "frxGBPUSD", "frxAUDUSD", "frxUSDCHF", "frxUSDJPY"), ("min", 60))]
COLS = ["t_utc", "spec", "symbol", "contract_type", "expiry_utc", "minutes_to_expiry", "stake", "payout", "ratio", "spot", "max_payout", "min_stake", "error", "ref_min_ago", "ref_spot"]   # ref = 条件の判定に使う前の値(夜の脚は 4 時間前、仲値は 25 分前 = 09:30 JST)

def next_eod(now):
    e = now.replace(hour=21, minute=0, second=0, microsecond=0)
    return e if (e - now).total_seconds() > 900 else e + dt.timedelta(days=1)

def due_specs(now, window_min=12, all_=False):   # Claude の定時の起動は数分遅れることがあるので、窓は広めに取る
    out = []
    for name, (h, m), syms, form in SPECS:
        t = now.replace(hour=h, minute=m, second=0, microsecond=0)
        if all_ or abs((now - t).total_seconds()) <= window_min * 60: out.append((name, syms, form))
    return out

def body_for(sym, ct, form, now):
    b = {"proposal": 1, "amount": STAKE, "basis": "stake", "contract_type": ct, "currency": "USD", "underlying_symbol": sym}
    if form[0] == "eod": b["date_expiry"] = int(next_eod(now).timestamp())
    else: b["duration"] = form[1]; b["duration_unit"] = "m"
    return b

def ref_minutes(form): return 240 if form[0] == "eod" else (form[2] if len(form) > 2 else (25 if form[1] == 15 else None))

def row_for(now, spec, sym, ct, resp):
    p = (resp or {}).get("proposal"); err = (resp or {}).get("error")
    if not p: return [now.strftime("%Y-%m-%d %H:%M:%S"), spec, sym, ct, "", "", STAKE, "", "", "", "", "", (json.dumps(err, ensure_ascii=False)[:160] if err else "no response")]
    exp = p.get("date_expiry"); vp = p.get("validation_params") or {}; pay = p.get("payout")
    return [now.strftime("%Y-%m-%d %H:%M:%S"), spec, sym, ct, dt.datetime.fromtimestamp(exp, UTC).strftime("%Y-%m-%d %H:%M") if exp else "",
            round((exp - now.timestamp()) / 60) if exp else "", p.get("ask_price"), pay, round(pay / p["ask_price"], 4) if pay and p.get("ask_price") else "", p.get("spot"),
            (vp.get("payout") or {}).get("max", ""), (vp.get("stake") or {}).get("min", ""), ""]

async def collect(specs, now):
    import websockets
    ca = os.environ.get("SSL_CERT_FILE"); ctx = ssl.create_default_context(cafile=ca) if ca and os.path.exists(ca) else ssl.create_default_context()
    rows = []; n = 0
    async with websockets.connect(URL, ssl=ctx, open_timeout=20) as ws:
        for spec, syms, form in specs:
            for sym in syms:
                rm = ref_minutes(form); ref = ""
                if rm:   # 条件(直前に下げたか・上げたか)を後で判定できるよう、前の値も読む(ticks_history。制限の別枠)
                    try:
                        await ws.send(json.dumps({"ticks_history": sym, "end": str(int(now.timestamp()) - rm * 60), "count": 1, "style": "ticks"}))
                        h = json.loads(await asyncio.wait_for(ws.recv(), 15)); ref = ((h.get("history") or {}).get("prices") or [""])[0]
                    except Exception: ref = ""
                for ct in ("CALL", "PUT"):
                    n += 1
                    if n > 30: break
                    try:
                        await ws.send(json.dumps(dict(body_for(sym, ct, form, now), req_id=n))); resp = json.loads(await asyncio.wait_for(ws.recv(), 15))
                    except Exception as e: resp = {"error": {"message": repr(e)[:120]}}
                    rows.append(row_for(dt.datetime.now(UTC), spec, sym, ct, resp) + [rm or "", ref])
    return rows

def out_path():
    out = os.environ.get("DERIV_OUT") or HERE   # 公開の提示だけの記録(口座・金額の情報は含まない)なので、検証のフォルダに置く
    os.makedirs(out, exist_ok=True); return os.path.join(out, "deriv_quotes.csv")

def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv; now = dt.datetime.now(UTC)
    if now.weekday() >= 5 and "--all" not in argv: return 0   # 土日は為替の商品が無い
    specs = due_specs(now, all_="--all" in argv)
    if not specs: return 0
    try: rows = asyncio.run(collect(specs, now))
    except Exception as e: rows = [[now.strftime("%Y-%m-%d %H:%M:%S"), "connect", "", "", "", "", STAKE, "", "", "", "", "", repr(e)[:160], "", ""]]
    p = out_path(); new = not os.path.exists(p)
    with open(p, "a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if new: w.writerow(COLS)
        w.writerows(rows)
    for r in rows: print(",".join(str(x) for x in r))
    return 0

if __name__ == "__main__": sys.exit(main())
