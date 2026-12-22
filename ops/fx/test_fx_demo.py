import datetime as dt, os, types
import fx_demo as F

class Fake:
    """MetaTrader5 の代わり。"""
    ACCOUNT_TRADE_MODE_DEMO = 0; ACCOUNT_TRADE_MODE_REAL = 2; TIMEFRAME_M1 = 1; TRADE_ACTION_DEAL = 1; ORDER_TYPE_BUY = 0; ORDER_TYPE_SELL = 1; ORDER_TIME_GTC = 0
    ORDER_FILLING_FOK = 0; ORDER_FILLING_IOC = 1; ORDER_FILLING_RETURN = 2; TRADE_RETCODE_DONE = 10009
    def __init__(self, login=111, mode=0, bid=161.50, ask=161.503, ref=161.80, ok=True, suffix=""):
        self.login, self.mode, self.bid, self.ask, self.ref, self.ok, self.suffix = login, mode, bid, ask, ref, ok, suffix; self.sent = []; self.pos = []; self.init = None; self.down = 0
    def initialize(self, path=None): self.init = path; return True
    def last_error(self): return (0, "")
    def shutdown(self): self.down += 1
    def account_info(self): return types.SimpleNamespace(login=self.login, trade_mode=self.mode, server="X-Demo", balance=1000000.0, currency="JPY")
    def symbol_info(self, s): return types.SimpleNamespace(filling_mode=2) if s.endswith(self.suffix) and (self.suffix or len(s) == 6) else None
    def symbols_get(self, pat): return [types.SimpleNamespace(name=pat.strip("*") + self.suffix), types.SimpleNamespace(name=pat.strip("*") + self.suffix + "_long")]
    def symbol_select(self, s, on): return True
    def symbol_info_tick(self, s): return types.SimpleNamespace(bid=self.bid, ask=self.ask)
    def copy_rates_from_pos(self, s, tf, pos, n): return [{"time": 1000000 + 60 * i, "open": self.ref if i == n - 1 - 240 else 150.0} for i in range(n)]
    def order_send(self, req):
        self.sent.append(req)
        if not self.ok: return types.SimpleNamespace(retcode=10006, comment="rejected", price=0, order=0)
        if req["type"] == self.ORDER_TYPE_BUY: self.pos.append(types.SimpleNamespace(ticket=500 + len(self.pos), magic=req["magic"], symbol=req["symbol"], volume=req["volume"], profit=123.0))
        return types.SimpleNamespace(retcode=self.TRADE_RETCODE_DONE, comment="", price=req["price"], order=500 + len(self.pos) - 1)
    def positions_get(self): return list(self.pos)

def test_schedule():
    J = F.JST; tue = dt.date(2026, 12, 22)
    assert [(l["id"], l["pair"], l["t"].strftime("%H:%M")) for l in F.legs_on(tue)] == [("UJ00", "USDJPY", "00:00"), ("EJ00", "EURJPY", "00:00"), ("GJ00", "GBPJPY", "00:00"), ("AJ00", "AUDJPY", "00:00"), ("UJ02", "USDJPY", "02:00"), ("EJ02", "EURJPY", "02:00"), ("GJ02", "GBPJPY", "02:00"), ("AJ02", "AUDJPY", "02:00")]
    assert F.legs_on(dt.date(2026, 12, 21)) == [] and F.legs_on(dt.date(2026, 12, 26)) == [] and len(F.legs_on(dt.date(2026, 12, 25))) == 8      # 月曜・土曜は無し、金曜はある
    assert [l["id"] for l in F.due(dt.datetime(2026, 12, 21, 23, 58, tzinfo=J))] == ["UJ00", "EJ00", "GJ00", "AJ00"] and [l["id"] for l in F.due(dt.datetime(2026, 12, 22, 1, 58, tzinfo=J))] == ["UJ02", "EJ02", "GJ02", "AJ02"]
    assert F.due(dt.datetime(2026, 12, 22, 4, 58, tzinfo=J)) == [] and F.EXIT_HM == (5, 45) and F.LOT == 0.01

def test_demo_only():
    cfg = {"terminal": r"C:\\OANDA\\terminal64.exe", "login": 111}
    assert F.connect(Fake(), {})[1].startswith("fx_config.json") and F.connect(Fake(), {"terminal": "x"})[1].startswith("fx_config.json")
    m = Fake(mode=Fake.ACCOUNT_TRADE_MODE_REAL); ai, err = F.connect(m, cfg); assert ai is None and "デモ口座ではない" in err and m.down == 1                 # 本口座なら何もしないで切る
    m = Fake(login=999); ai, err = F.connect(m, cfg); assert ai is None and "口座番号が設定と違う" in err and m.down == 1                                      # 別の端末・別の口座に当たったら何もしない
    m = Fake(); ai, err = F.connect(m, cfg); assert err is None and ai.login == 111 and m.init == cfg["terminal"]                                              # 設定の端末だけにつなぐ

def test_open_skip_and_close(tmp_path):
    out = str(tmp_path); leg = F.legs_on(dt.date(2026, 12, 22))[0]; now = lambda: dt.datetime(2026, 12, 21, 15, 0, 1, tzinfo=F.UTC)
    m = Fake(); r = F.open_leg(m, leg, out, now); assert r["status"] == "open" and r["ticket"] == 500 and r["open_price"] == 161.503 and r["ref_price"] == 161.80 and r["spread_open_pip"] == 0.3
    q = m.sent[0]; assert (q["symbol"], q["volume"], q["type"], q["magic"], q["comment"], q["type_filling"]) == ("USDJPY", 0.01, Fake.ORDER_TYPE_BUY, F.MAGIC, "UJ00", Fake.ORDER_FILLING_IOC) and "sl" not in q
    assert F.open_leg(m, leg, out, now)["note"] == "今日は発注済み(lock)" and len(m.sent) == 1                                                                  # 同じ日に 2 回は買わない
    leg2 = F.legs_on(dt.date(2026, 12, 22))[1]
    assert F.open_leg(Fake(ref=161.40), leg2, out, now)["note"] == "直前 4 時間に下げていない" and F.open_leg(Fake(ask=161.56), leg2, out, now)["note"].startswith("幅が広い")
    r2 = F.open_leg(Fake(ok=False), leg2, out, now); assert r2["status"] == "拒否" and "10006" in r2["note"]
    assert F.open_leg(Fake(suffix=".oj"), F.legs_on(dt.date(2026, 12, 22))[2], out, now)["symbol"] == "GBPJPY.oj"                                              # 銘柄名に記号が付く業者
    F.write_rows(out, [r]); m.pos.append(types.SimpleNamespace(ticket=900, magic=12345, symbol="EURUSD", volume=1.0, profit=0.0)); m.bid, m.ask = 161.62, 161.624
    assert F.close_all(m, out, now) == 1 and [x.get("position") for x in m.sent[1:]] == [500]                                                                   # 自分の印の建玉だけ決済(ほかの建玉には触らない)
    row = F.read_rows(out)[0]; assert row["status"] == "closed" and float(row["close_price"]) == 161.62 and float(row["pips"]) == 11.7 and float(row["profit"]) == 123.0

def test_main_modes(tmp_path, monkeypatch, capsys):
    out = str(tmp_path); monkeypatch.setattr(F, "load_cfg", lambda path=None: {"terminal": "t", "login": 111})
    assert F.main(["--plan", "--out", out]) == 0
    m = Fake(mode=Fake.ACCOUNT_TRADE_MODE_REAL); assert F.main(["--close", "--out", out], mt5=m) == 3 and m.sent == []                                         # 本口座では決済の命令も出さない
    m = Fake(); assert F.main(["--check", "--out", out], mt5=m) == 0 and m.down == 1 and "USDJPY" in capsys.readouterr().out
    class FakeDT(dt.datetime):
        @classmethod
        def now(cls, tz=None): return dt.datetime(2026, 12, 22, 0, 0, 2, tzinfo=tz or F.JST) if tz in (None, F.JST) else dt.datetime(2026, 12, 21, 15, 0, 2, tzinfo=tz)
    monkeypatch.setattr(F.dt, "datetime", FakeDT); m = Fake()
    assert F.main(["--run", "--out", out], mt5=m, sleep=lambda s: None) == 0 and len(m.sent) == 4 and [r["leg"] for r in F.read_rows(out)] == ["UJ00", "EJ00", "GJ00", "AJ00"]
