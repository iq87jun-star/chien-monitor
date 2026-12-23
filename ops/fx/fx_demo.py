#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通常の FX(MT5)で「夜の円の戻り」をデモ口座で回して記録する。デモ口座以外では動かない。
追補366(Q188)・ユーザー決定 2026-12-22「通常fxをデモで回したい」「進めてください」。
脚(v0.1): USDJPY・EURJPY・GBPJPY・AUDJPY の買い、建て = 火〜金の 00:00 と 02:00 JST、直前 4 時間(240 本前の 1 分足の始値)より今の中値が下げている日だけ。決済 = 05:45 JST。
脚(v0.2、追補368・369・ユーザー決定 2026-12-22「進めて」): (1) 仲値の売り = ゴトー日の 09:55 → 10:05、USDJPY・EURJPY・GBPJPY・CHFJPY・CADJPY。条件は theoption の本番と同じ 2 つ
  (25 分前より上げている / 前の米国の取引日に S&P500 が上げた)のどちらか 1 つ以上。 (2) 月末の値決め(ロンドン 16:00)の直前 1 時間 = S&P500 が月間プラスなら EURUSD・GBPUSD・AUDUSD の買い、
  USDCHF はプラスなら売り・マイナスなら買い。直後 1 時間 = 月間 +2.5% 超の月だけ EURUSD・GBPUSD・AUDUSD の売り、USDCHF・USDJPY の買い。 (3) USDJPY 11:45 の買い(月〜金、直前 4 時間に上げた日だけ)→ 翌 05:45 決済。
損切りは置かない(検証と同じ形)。1 本 0.01 ロット。決済は脚ごとの時刻に成行。
安全: (1) 設定の端末(terminal)・口座番号(login)と一致し、口座の種類がデモの時だけ発注する。 (2) 自分の印(MAGIC)の建玉だけを決済する。ほかの建玉・ほかの端末には触らない。
使い方: python fx_demo.py --check / --plan / --run / --close   設定は fx_config.json(fx_setup.ps1 が作る)。
"""
import argparse, csv, datetime as dt, json, os, sys, time
VERSION = "0.2"; JST = dt.timezone(dt.timedelta(hours=9)); UTC = dt.timezone.utc
PAIRS = ("USDJPY", "EURJPY", "GBPJPY", "AUDJPY"); ENTRIES = ((0, 0), (2, 0)); EXIT_HM = (5, 45)
LOT = 0.01; MAGIC = 26122201; WINDOW_BEFORE_S = 240; WINDOW_AFTER_S = 120; MAX_SPREAD_PIP = 3.0; REF_MIN = 240; NK_REF_MIN = 25
def pip_of(sym): return 0.01 if "JPY" in sym.upper() else 0.0001
COLS = ["date", "leg", "symbol", "side", "t_exit_jst", "t_open_utc", "open_price", "ref_price", "mid_at_open", "spread_open_pip", "ticket", "t_close_utc", "close_price", "spread_close_pip", "pips", "profit", "status", "note"]

try:
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "theoption")); import to_live as L   # ゴトー日・ロンドンの月末・S&P500 の読み方は本番と同じものを使う
except Exception: L = None
NK_PAIRS = ("USDJPY", "EURJPY", "GBPJPY", "CHFJPY", "CADJPY"); ME_PRE = ("EURUSD", "GBPUSD", "AUDUSD"); ME_BIG_PCT = 2.5
def _t(day, h, m=0): return dt.datetime(day.year, day.month, day.day, h, m, tzinfo=JST)
def legs_on(day):
    """その JST の日に建てる脚。t = 建てる時刻、exit = 決済の時刻、side = buy / sell / auto(条件で決まる)。"""
    out = []; nxt = day + dt.timedelta(days=1)
    if day.weekday() in (1, 2, 3, 4):
        out += [dict(id=f"{p[0]}J{h:02d}", pair=p, side="buy", cond="down4h", t=_t(day, h, m), exit=_t(day, *EXIT_HM)) for h, m in ENTRIES for p in PAIRS]
    if day.weekday() < 5: out.append(dict(id="UJ1145", pair="USDJPY", side="buy", cond="up4h", t=_t(day, 11, 45), exit=_t(nxt, *EXIT_HM)))
    if L is not None:
        if day.weekday() < 5 and L.is_gotobi(day): out += [dict(id=p[:3] + "NK", pair=p, side="sell", cond="nakane", t=_t(day, 9, 55), exit=_t(day, 10, 5)) for p in NK_PAIRS]
        prev = day - dt.timedelta(days=1); pre = None
        if L.london_bst(day) and day == L.london_last_bizday(day.year, day.month): pre = (_t(day, 23), _t(nxt, 0), day)                # 夏: 同じ日の 23:00 → 翌 00:00
        if not L.london_bst(prev) and prev == L.london_last_bizday(prev.year, prev.month): pre = (_t(day, 0), _t(day, 1), prev)       # 冬: 翌日の 00:00 → 01:00
        if pre:
            out += [dict(id=p[:3] + "ME", pair=p, side="buy", cond="me_up", t=pre[0], exit=pre[1], ldn=pre[2]) for p in ME_PRE]
            out.append(dict(id="CHFME", pair="USDCHF", side="auto", cond="me_chf", t=pre[0], exit=pre[1], ldn=pre[2]))
        if prev == L.london_last_bizday(prev.year, prev.month):
            h = 0 if L.london_bst(prev) else 1
            out += [dict(id=p[:3] + "MP", pair=p, side="sell", cond="me_big", t=_t(day, h), exit=_t(day, h + 1), ldn=prev) for p in ME_PRE]
            out += [dict(id=i, pair=p, side="buy", cond="me_big", t=_t(day, h), exit=_t(day, h + 1), ldn=prev) for i, p in (("CHFMP", "USDCHF"), ("UJMP", "USDJPY"))]
    return sorted(out, key=lambda l: l["t"])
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
def ref_price(mt5, sym, minutes=REF_MIN):
    """minutes 分前の 1 分足の始値。足の時刻の差で確かめ、ちょうどの足が無ければ None(= 見送り)。"""
    r = mt5.copy_rates_from_pos(sym, mt5.TIMEFRAME_M1, 0, minutes + 30)
    if r is None or len(r) < 2: return None
    last = int(r[-1]["time"])
    for x in r:
        if int(x["time"]) == last - minutes * 60: return float(x["open"])
    return None
class Ctx:
    """1 回の起動の中で S&P500 の日足を 1 度だけ読む。"""
    def __init__(self, fetch=None): self._f = fetch or (lambda: L.fetch_spx_daily(timeout=8)); self._b = None
    def bars(self):
        if self._b is None: self._b = self._f()
        return self._b
def decide(mt5, leg, sym, mid, ctx):
    """条件を読んで (買う向き または None, 4 時間前などの基準の値, 記録の文字) を返す。読めない時は None(= 見送り)。"""
    c = leg["cond"]
    if c in ("down4h", "up4h"):
        ref = ref_price(mt5, sym)
        if ref is None: return None, None, "値が取れない(4 時間前の足)"
        ok = mid < ref if c == "down4h" else mid > ref
        return (leg["side"] if ok else None), ref, "" if ok else ("直前 4 時間に下げていない" if c == "down4h" else "直前 4 時間に上げていない")
    if c == "nakane":
        ref = ref_price(mt5, sym, NK_REF_MIN); a = int(ref is not None and mid > ref)
        try: b = int(bool(L.spx_prev_state(ctx.bars(), leg["t"].date())["up"])); bs = str(b)
        except Exception: b = 0; bs = "na"
        note = f"runup={a if ref is not None else 'na'} spx={bs}"
        return ("sell" if a + b >= 1 else None), ref, note if a + b >= 1 else note + " 条件なし"
    try: st = L.spx_mtd_state(ctx.bars(), leg["ldn"]); x = float(st["mtd_pct"])
    except Exception as e: return None, None, "S&P500 が読めない " + repr(e)[:60]
    note = f"spx_mtd={x}"
    if c == "me_up": return ("buy" if x > 0 else None), None, note if x > 0 else note + " 月間プラスでない"
    if c == "me_chf": return ("sell" if x > 0 else "buy" if x < 0 else None), None, note
    if c == "me_big": return (leg["side"] if x > ME_BIG_PCT else None), None, note if x > ME_BIG_PCT else note + " 2.5% 以下"
    return None, None, "条件が分からない"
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

def open_leg(mt5, leg, out, ctx=None, now_fn=lambda: dt.datetime.now(UTC)):
    day = str(leg["t"].date()); row = {"date": day, "leg": leg["id"], "symbol": leg["pair"], "side": leg["side"], "t_exit_jst": leg["exit"].strftime("%Y-%m-%d %H:%M"), "status": "見送り"}
    sym = resolve(mt5, leg["pair"])
    if not sym: row["note"] = "銘柄が見つからない"; return row
    row["symbol"] = sym; tk = mt5.symbol_info_tick(sym); pip = pip_of(sym)
    if tk is None or not tk.bid or not tk.ask: row["note"] = "値が取れない(今の気配)"; return row
    mid = (tk.bid + tk.ask) / 2; sp = round((tk.ask - tk.bid) / pip, 2); row.update(mid_at_open=round(mid, 5), spread_open_pip=sp)
    side, ref, note = decide(mt5, leg, sym, mid, ctx or Ctx()); row.update(ref_price=ref if ref is not None else "", note=note)
    if side is None: return row
    row["side"] = side
    if sp > MAX_SPREAD_PIP: row["note"] = (note + f" 幅が広い({sp} pip)").strip(); return row
    if not lock(out, day, leg["id"]): row["note"] = "今日は発注済み(lock)"; return row
    buy = side == "buy"
    res = mt5.order_send({"action": mt5.TRADE_ACTION_DEAL, "symbol": sym, "volume": LOT, "type": mt5.ORDER_TYPE_BUY if buy else mt5.ORDER_TYPE_SELL, "price": tk.ask if buy else tk.bid, "deviation": 20, "magic": MAGIC,
                          "comment": leg["id"], "type_time": mt5.ORDER_TIME_GTC, "type_filling": filling(mt5, sym)})
    if res is None or res.retcode != mt5.TRADE_RETCODE_DONE: row.update(status="拒否", note=f"retcode {getattr(res, 'retcode', None)} {getattr(res, 'comment', '')}"[:120]); return row
    row.update(status="open", t_open_utc=now_fn().strftime("%Y-%m-%d %H:%M:%S"), open_price=res.price or (tk.ask if buy else tk.bid), ticket=res.order); return row

def close_due(mt5, out, now=None, now_fn=lambda: dt.datetime.now(UTC)):
    """自分の印(MAGIC)の建玉のうち、決済の時刻を過ぎたもの(と、記録に無いもの)だけを成行で決済し、値幅(pip)と損益を書く。"""
    rows = read_rows(out); n = 0; now = now or dt.datetime.now(JST); by = {str(r.get("ticket")): r for r in rows if r.get("status") == "open"}
    for p in (mt5.positions_get() or []):
        if int(p.magic) != MAGIC: continue
        r = by.get(str(p.ticket))
        if r is not None:
            try: ex = dt.datetime.strptime(r["t_exit_jst"], "%Y-%m-%d %H:%M").replace(tzinfo=JST)
            except Exception: ex = now
            if (ex - now).total_seconds() > 10: continue                    # まだ決済の時刻でない
        tk = mt5.symbol_info_tick(p.symbol)
        if tk is None: continue
        long_ = int(getattr(p, "type", 0)) == mt5.ORDER_TYPE_BUY; pip = pip_of(p.symbol)
        res = mt5.order_send({"action": mt5.TRADE_ACTION_DEAL, "symbol": p.symbol, "volume": p.volume, "type": mt5.ORDER_TYPE_SELL if long_ else mt5.ORDER_TYPE_BUY, "position": p.ticket,
                              "price": tk.bid if long_ else tk.ask, "deviation": 30, "magic": MAGIC, "comment": "close", "type_time": mt5.ORDER_TIME_GTC, "type_filling": filling(mt5, p.symbol)})
        ok = res is not None and res.retcode == mt5.TRADE_RETCODE_DONE; px = (res.price or (tk.bid if long_ else tk.ask)) if ok else None
        if r is not None:
            if ok: r.update(status="closed", t_close_utc=now_fn().strftime("%Y-%m-%d %H:%M:%S"), close_price=px, spread_close_pip=round((tk.ask - tk.bid) / pip, 2), pips=round((px - float(r["open_price"])) / pip * (1 if long_ else -1), 2), profit=round(float(p.profit), 0))
            else: r["note"] = f"決済の失敗 retcode {getattr(res, 'retcode', None)}"
        n += ok; log(out, "close", {"ticket": p.ticket, "symbol": p.symbol, "ok": ok, "price": px, "orphan": r is None})
    write_rows(out, rows); return n
close_all = close_due

def main(argv=None, mt5=None, sleep=time.sleep):
    ap = argparse.ArgumentParser(); [ap.add_argument(f, action="store_true") for f in ("--check", "--plan", "--run", "--close")]
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")); a = ap.parse_args(argv); now = dt.datetime.now(JST)
    if a.plan:
        for d in (now.date(), now.date() + dt.timedelta(days=1)):
            for l in legs_on(d): print(f"{l['t']:%m/%d %H:%M} {l['id']} {l['pair']} {l['side']} 条件={l['cond']} {LOT} ロット 決済 {l['exit']:%m/%d %H:%M}(デモ)")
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
        if a.close: log(a.out, "closed", {"n": close_due(mt5, a.out)}); return 0
        if a.run:
            ctx = Ctx()
            for t in sorted({l["t"] for l in legs}):
                w = (t - dt.datetime.now(JST)).total_seconds()
                if w > 0: sleep(w + 1.0)
                close_due(mt5, a.out); rows = read_rows(a.out)              # 同じ時刻に決済の来る建玉(月末の直前 → 直後)を先に閉じる
                for l in [x for x in legs if x["t"] == t]:
                    try: row = open_leg(mt5, l, a.out, ctx)
                    except Exception as e: row = {"date": str(l["t"].date()), "leg": l["id"], "symbol": l["pair"], "status": "見送り", "note": "error " + repr(e)[:100]}
                    rows.append(row); log(a.out, "open" if row["status"] == "open" else "skip", row)
                write_rows(a.out, rows)
            return 0
        ap.print_help(); return 0
    finally: mt5.shutdown()
if __name__ == "__main__": sys.exit(main())
