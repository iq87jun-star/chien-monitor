#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通常の FX(MT5)で「夜の円の戻り」をデモ口座で回して記録する。デモ口座以外では動かない。
追補366(Q188)・ユーザー決定 2026-12-22「通常fxをデモで回したい」「進めてください」。
脚: USDJPY・EURJPY・GBPJPY・AUDJPY の買い、建て = 火〜金の 00:00 と 02:00 JST、直前 4 時間(240 本前の 1 分足の始値)より今の中値が下げている日だけ。
決済 = 05:45 JST(NY の引けの 15 分前)に成行。損切りは置かない(検証と同じ形)。1 本 0.01 ロット。
安全: (1) 設定の端末(terminal)・口座番号(login)と一致し、口座の種類がデモの時だけ発注する。 (2) 自分の印(MAGIC)の建玉だけを決済する。ほかの建玉・ほかの端末には触らない。
使い方: python fx_demo.py --check / --plan / --run / --close   設定は fx_config.json(fx_setup.ps1 が作る)。
"""
import argparse, csv, datetime as dt, json, os, sys, time
VERSION = "0.1"; JST = dt.timezone(dt.timedelta(hours=9)); UTC = dt.timezone.utc
PAIRS = ("USDJPY", "EURJPY", "GBPJPY", "AUDJPY"); ENTRIES = ((0, 0), (2, 0)); EXIT_HM = (5, 45)
LOT = 0.01; MAGIC = 26122201; WINDOW_BEFORE_S = 240; WINDOW_AFTER_S = 120; MAX_SPREAD_PIP = 3.0; PIP = 0.01; REF_MIN = 240
COLS = ["date", "leg", "symbol", "t_open_utc", "open_price", "ref_price", "mid_at_open", "spread_open_pip", "ticket", "t_close_utc", "close_price", "spread_close_pip", "pips", "profit", "status", "note"]

def legs_on(day):
    """その JST の日に建てる脚(火〜金)。id は 通貨の頭 2 文字 + J + 時刻(例 USJ00 ではなく UJ00)。"""
    if day.weekday() not in (1, 2, 3, 4): return []
    return [dict(id=f"{p[0]}J{h:02d}", pair=p, t=dt.datetime(day.year, day.month, day.day, h, m, tzinfo=JST)) for h, m in ENTRIES for p in PAIRS]
def due(now):
    return [l for d in (now.date(), now.date() + dt.timedelta(days=1)) for l in legs_on(d) if -WINDOW_AFTER_S <= (l["t"] - now).total_seconds() <= WINDOW_BEFORE_S]

def load_cfg(path=None):
    try: c = json.load(open(path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "fx_config.json"), encoding="utf-8-sig"))
    except Exception: c = {}
    return c if isinstance(c, dict) else {}

def connect(mt5, cfg):
    """設定の端末につなぎ、デモ口座で口座番号が合っている時だけ (口座の情報, None) を返す。合わなければ (None, 理由)。"""
    if not cfg.get("terminal") or not cfg.get("login"): return None, "fx_config.json に terminal と login が無い"
    if not mt5.initialize(path=cfg["terminal"]): return None, f"端末につながらない: {mt5.last_error()}"
    ai = mt5.account_info()
    if ai is None: mt5.shutdown(); return None, "口座の情報が読めない(端末でログインしているか)"
    if int(ai.login) != int(cfg["login"]): mt5.shutdown(); return None, f"口座番号が設定と違う(端末 {ai.login})。発注しない"
    if ai.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO: mt5.shutdown(); return None, "デモ口座ではない。発注しない"
    return ai, None

def resolve(mt5, pair):
    """業者ごとの銘柄名(末尾に記号が付くことがある)を探して、気配に出す。"""
    if mt5.symbol_info(pair) is None:
        c = sorted((s.name for s in (mt5.symbols_get(f"*{pair}*") or [])), key=len)
        if not c: return None
        pair = c[0]
    return pair if mt5.symbol_select(pair, True) else None
def filling(mt5, sym):
    m = getattr(mt5.symbol_info(sym), "filling_mode", 0) or 0
    return mt5.ORDER_FILLING_FOK if m & 1 else mt5.ORDER_FILLING_IOC if m & 2 else mt5.ORDER_FILLING_RETURN
def ref_price(mt5, sym):
    """240 分前の 1 分足の始値。足の時刻の差で確かめ、ちょうどの足が無ければ None(= 見送り)。"""
    r = mt5.copy_rates_from_pos(sym, mt5.TIMEFRAME_M1, 0, REF_MIN + 30)
    if r is None or len(r) < 2: return None
    last = int(r[-1]["time"])
    for x in r:
        if int(x["time"]) == last - REF_MIN * 60: return float(x["open"])
    return None

def read_rows(out):
    p = os.path.join(out, "fx_trades.csv")
    return list(csv.DictReader(open(p, encoding="utf-8-sig"))) if os.path.exists(p) else []
def write_rows(out, rows):
    os.makedirs(out, exist_ok=True); p = os.path.join(out, "fx_trades.csv"); tmp = p + ".tmp"
    with open(tmp, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=COLS); w.writeheader(); [w.writerow({k: r.get(k, "") for k in COLS}) for r in rows]
    os.replace(tmp, p)
def lock(out, day, leg):
    d = os.path.join(out, "locks"); os.makedirs(d, exist_ok=True)
    try: os.close(os.open(os.path.join(d, f"{day}_{leg}.lock"), os.O_CREAT | os.O_EXCL | os.O_WRONLY)); return True
    except FileExistsError: return False
def log(out, kind, frame):
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, f"fx_{dt.datetime.now(JST):%Y%m%d}.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"t_utc": dt.datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "kind": kind, "frame": frame}, ensure_ascii=False, default=str) + "\n")
    print(kind, json.dumps(frame, ensure_ascii=False, default=str)[:300])

def open_leg(mt5, leg, out, now_fn=lambda: dt.datetime.now(UTC)):
    day = str(leg["t"].date()); row = {"date": day, "leg": leg["id"], "symbol": leg["pair"], "status": "見送り"}
    sym = resolve(mt5, leg["pair"])
    if not sym: row["note"] = "銘柄が見つからない"; return row
    row["symbol"] = sym; ref = ref_price(mt5, sym); tk = mt5.symbol_info_tick(sym)
    if ref is None or tk is None or not tk.bid or not tk.ask: row["note"] = "値が取れない(4 時間前の足・今の気配)"; return row
    mid = (tk.bid + tk.ask) / 2; sp = round((tk.ask - tk.bid) / PIP, 2); row.update(ref_price=ref, mid_at_open=round(mid, 5), spread_open_pip=sp)
    if not mid < ref: row["note"] = "直前 4 時間に下げていない"; return row
    if sp > MAX_SPREAD_PIP: row["note"] = f"幅が広い({sp} pip)"; return row
    if not lock(out, day, leg["id"]): row["note"] = "今日は発注済み(lock)"; return row
    res = mt5.order_send({"action": mt5.TRADE_ACTION_DEAL, "symbol": sym, "volume": LOT, "type": mt5.ORDER_TYPE_BUY, "price": tk.ask, "deviation": 20, "magic": MAGIC,
                          "comment": leg["id"], "type_time": mt5.ORDER_TIME_GTC, "type_filling": filling(mt5, sym)})
    if res is None or res.retcode != mt5.TRADE_RETCODE_DONE: row.update(status="拒否", note=f"retcode {getattr(res, 'retcode', None)} {getattr(res, 'comment', '')}"[:120]); return row
    row.update(status="open", t_open_utc=now_fn().strftime("%Y-%m-%d %H:%M:%S"), open_price=res.price or tk.ask, ticket=res.order, note=""); return row

def close_all(mt5, out, now_fn=lambda: dt.datetime.now(UTC)):
    """自分の印(MAGIC)の建玉だけを成行で決済し、記録の行に値幅(pip)と損益を書く。"""
    rows = read_rows(out); n = 0
    for p in (mt5.positions_get() or []):
        if int(p.magic) != MAGIC: continue
        tk = mt5.symbol_info_tick(p.symbol)
        if tk is None: continue
        res = mt5.order_send({"action": mt5.TRADE_ACTION_DEAL, "symbol": p.symbol, "volume": p.volume, "type": mt5.ORDER_TYPE_SELL, "position": p.ticket, "price": tk.bid, "deviation": 30,
                              "magic": MAGIC, "comment": "close", "type_time": mt5.ORDER_TIME_GTC, "type_filling": filling(mt5, p.symbol)})
        ok = res is not None and res.retcode == mt5.TRADE_RETCODE_DONE; px = (res.price or tk.bid) if ok else None
        for r in rows:
            if str(r.get("ticket")) == str(p.ticket) and r.get("status") == "open":
                if ok: r.update(status="closed", t_close_utc=now_fn().strftime("%Y-%m-%d %H:%M:%S"), close_price=px, spread_close_pip=round((tk.ask - tk.bid) / PIP, 2), pips=round((px - float(r["open_price"])) / PIP, 2), profit=round(float(p.profit), 0))
                else: r["note"] = f"決済の失敗 retcode {getattr(res, 'retcode', None)}"
        n += ok; log(out, "close", {"ticket": p.ticket, "symbol": p.symbol, "ok": ok, "price": px})
    write_rows(out, rows); return n

def main(argv=None, mt5=None, sleep=time.sleep):
    ap = argparse.ArgumentParser(); [ap.add_argument(f, action="store_true") for f in ("--check", "--plan", "--run", "--close")]
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")); a = ap.parse_args(argv); now = dt.datetime.now(JST)
    if a.plan:
        for d in (now.date(), now.date() + dt.timedelta(days=1)):
            for l in legs_on(d): print(f"{l['t']:%m/%d %H:%M} {l['id']} {l['pair']} 買い {LOT} ロット 決済 {EXIT_HM[0]:02d}:{EXIT_HM[1]:02d}(デモ)")
        return 0
    legs = due(now) if a.run else []
    if a.run and not legs: log(a.out, "idle", "この時刻の脚は無い"); return 0
    if mt5 is None:
        try: import MetaTrader5 as mt5
        except Exception as e: log(a.out, "error", "MetaTrader5 が入っていない: " + repr(e)[:120]); return 2
    ai, err = connect(mt5, load_cfg())
    if err: log(a.out, "error", err); return 3
    try:
        if a.check: log(a.out, "check", {"login": ai.login, "server": ai.server, "demo": True, "balance": ai.balance, "currency": ai.currency, "symbols": {p: resolve(mt5, p) for p in PAIRS}}); return 0
        if a.close: log(a.out, "closed", {"n": close_all(mt5, a.out)}); return 0
        if a.run:
            rows = read_rows(a.out)
            for t in sorted({l["t"] for l in legs}):
                w = (t - dt.datetime.now(JST)).total_seconds()
                if w > 0: sleep(w + 1.0)
                for l in [x for x in legs if x["t"] == t]:
                    try: row = open_leg(mt5, l, a.out)
                    except Exception as e: row = {"date": str(l["t"].date()), "leg": l["id"], "symbol": l["pair"], "status": "見送り", "note": "error " + repr(e)[:100]}
                    rows.append(row); log(a.out, "open" if row["status"] == "open" else "skip", row)
            write_rows(a.out, rows); return 0
        ap.print_help(); return 0
    finally: mt5.shutdown()
if __name__ == "__main__": sys.exit(main())
