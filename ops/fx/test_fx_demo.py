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
    def copy_rates_from_pos(self, s, tf, pos, n): return [{"time": 1000000 + 60 * i, "open": self.ref if i == n - 1 - (n - 30) else 150.0} for i in range(n)]
    def order_send(self, req):
        self.sent.append(req)
        if not self.ok: return types.SimpleNamespace(retcode=10006, comment="rejected", price=0, order=0)
        if "position" not in req: self.pos.append(types.SimpleNamespace(ticket=500 + len(self.pos), magic=req["magic"], symbol=req["symbol"], volume=req["volume"], profit=123.0, type=req["type"]))
        return types.SimpleNamespace(retcode=self.TRADE_RETCODE_DONE, comment="", price=req["price"], order=500 + len(self.pos) - 1)
    def positions_get(self): return list(self.pos)

NIGHT = lambda d: [l for l in F.legs_on(d) if l["cond"] == "down4h"]
BARS_UP = [(dt.date(2026, 11, 30), 100.0), (dt.date(2026, 12, 23), 103.0), (dt.date(2026, 12, 24), 104.0), (dt.date(2026, 12, 30), 103.5)]
def test_schedule():
    J = F.JST; tue = dt.date(2026, 12, 22)
    assert [(l["id"], l["pair"], l["t"].strftime("%H:%M"), l["exit"].strftime("%d %H:%M")) for l in NIGHT(tue)] == [(i, p, h, "22 05:45") for h, sfx in (("00:00", "00"), ("02:00", "02")) for i, p in (("UJ" + sfx, "USDJPY"), ("EJ" + sfx, "EURJPY"), ("GJ" + sfx, "GBPJPY"), ("AJ" + sfx, "AUDJPY"))]
    assert NIGHT(dt.date(2026, 12, 21)) == [] and NIGHT(dt.date(2026, 12, 26)) == [] and len(NIGHT(dt.date(2026, 12, 25))) == 8
    assert [l["id"] for l in F.due(dt.datetime(2026, 12, 21, 23, 58, tzinfo=J))] == ["UJ00", "EJ00", "GJ00", "AJ00"] and [l["id"] for l in F.due(dt.datetime(2026, 12, 22, 1, 58, tzinfo=J))] == ["UJ02", "EJ02", "GJ02", "AJ02"]
    assert F.due(dt.datetime(2026, 12, 22, 4, 58, tzinfo=J)) == [] and F.EXIT_HM == (5, 45) and F.LOT == 0.01

def test_v02_schedule():
    J = F.JST; g = lambda d, sfx: [(l["id"], l["pair"], l["side"], l["t"].strftime("%d %H:%M"), l["exit"].strftime("%d %H:%M")) for l in F.legs_on(d) if l["id"].endswith(sfx)]
    assert g(dt.date(2026, 12, 25), "NK") == [(p[:3] + "NK", p, "sell", "25 09:55", "25 10:05") for p in ("USDJPY", "EURJPY", "GBPJPY", "CHFJPY", "CADJPY")] and g(dt.date(2026, 12, 24), "NK") == []     # ゴトー日だけ
    assert g(dt.date(2026, 12, 25), "1145") == [("UJ1145", "USDJPY", "buy", "25 11:45", "26 05:45")] and g(dt.date(2026, 12, 26), "1145") == [] and g(dt.date(2026, 12, 21), "1145") != []
    # 冬: ロンドンの最終営業日 12/31 → 直前は 1/1 00:00 → 01:00、直後は 01:00 → 02:00
    assert g(dt.date(2027, 1, 1), "ME") == [("EURME", "EURUSD", "buy", "01 00:00", "01 01:00"), ("GBPME", "GBPUSD", "buy", "01 00:00", "01 01:00"), ("AUDME", "AUDUSD", "buy", "01 00:00", "01 01:00"), ("CHFME", "USDCHF", "auto", "01 00:00", "01 01:00")]
    assert g(dt.date(2027, 1, 1), "MP") == [("EURMP", "EURUSD", "sell", "01 01:00", "01 02:00"), ("GBPMP", "GBPUSD", "sell", "01 01:00", "01 02:00"), ("AUDMP", "AUDUSD", "sell", "01 01:00", "01 02:00"), ("CHFMP", "USDCHF", "buy", "01 01:00", "01 02:00"), ("UJMP", "USDJPY", "buy", "01 01:00", "01 02:00")]
    assert g(dt.date(2026, 12, 31), "ME") == [] and all(l["ldn"] == dt.date(2026, 12, 31) for l in F.legs_on(dt.date(2027, 1, 1)) if "ldn" in l)
    # 夏: 最終営業日 7/30 の 23:00 → 翌 00:00、直後は 7/31 00:00 → 01:00
    assert [x[3:] for x in g(dt.date(2027, 7, 30), "ME")] == [("30 23:00", "31 00:00")] * 4 and [x[3:] for x in g(dt.date(2027, 7, 31), "MP")] == [("31 00:00", "31 01:00")] * 5
    assert [l["id"] for l in F.due(dt.datetime(2026, 12, 25, 9, 53, tzinfo=J))] == ["USDNK", "EURNK", "GBPNK", "CHFNK", "CADNK"] and [l["id"] for l in F.due(dt.datetime(2026, 12, 25, 11, 43, tzinfo=J))] == ["UJ1145"]

def test_v02_conditions(tmp_path):
    out = str(tmp_path); now = lambda: dt.datetime(2026, 12, 25, 0, 55, 1, tzinfo=F.UTC); L25 = {l["id"]: l for l in F.legs_on(dt.date(2026, 12, 25))}; up = F.Ctx(lambda: BARS_UP); dn = F.Ctx(lambda: BARS_UP[:2] + [(dt.date(2026, 12, 24), 102.0)]); bad = F.Ctx(lambda: [])
    # 仲値: 25 分前より上げている または S&P500 が上げた → 売り。どちらも無ければ見送り。S&P500 が読めなくても、上げていれば売る
    m = Fake(ref=161.40); r = F.open_leg(m, L25["USDNK"], out, dn, now); assert r["status"] == "open" and r["side"] == "sell" and r["note"] == "runup=1 spx=0" and m.sent[0]["type"] == Fake.ORDER_TYPE_SELL and m.sent[0]["price"] == 161.50
    r = F.open_leg(Fake(ref=161.80), L25["EURNK"], out, up, now); assert r["status"] == "open" and r["note"] == "runup=0 spx=1"
    r = F.open_leg(Fake(ref=161.80), L25["GBPNK"], out, dn, now); assert r["status"] == "見送り" and r["note"] == "runup=0 spx=0 条件なし"
    r = F.open_leg(Fake(ref=161.40), L25["CHFNK"], out, bad, now); assert r["status"] == "open" and r["note"] == "runup=1 spx=na"
    r = F.open_leg(Fake(ref=161.80), L25["CADNK"], out, bad, now); assert r["status"] == "見送り"
    # 11:45: 直前 4 時間に上げた日だけ買い
    assert F.open_leg(Fake(ref=161.40), L25["UJ1145"], out, up, now)["status"] == "open" and F.open_leg(Fake(ref=161.80), dict(L25["UJ1145"], id="x"), out, up, now)["note"] == "直前 4 時間に上げていない"
    # 月末: 月間 +3.5%(12/30 の終値 ÷ 11/30 の終値)→ 直前は買い、USDCHF は売り、直後は建てる。対ドルの通貨は 1 pip = 0.0001
    J1 = {l["id"]: l for l in F.legs_on(dt.date(2027, 1, 1))}; fx = lambda: Fake(bid=1.0850, ask=1.08506)
    m = fx(); r = F.open_leg(m, J1["EURME"], out, up, now); assert r["status"] == "open" and r["side"] == "buy" and r["note"] == "spx_mtd=3.5" and r["spread_open_pip"] == 0.6
    m = fx(); r = F.open_leg(m, J1["CHFME"], out, up, now); assert r["side"] == "sell" and m.sent[0]["type"] == Fake.ORDER_TYPE_SELL
    m = fx(); r = F.open_leg(m, J1["EURMP"], out, up, now); assert r["status"] == "open" and r["side"] == "sell"
    low = F.Ctx(lambda: BARS_UP[:3] + [(dt.date(2026, 12, 30), 101.0)]); neg = F.Ctx(lambda: BARS_UP[:3] + [(dt.date(2026, 12, 30), 99.0)])
    assert F.open_leg(fx(), J1["GBPMP"], out, low, now)["note"] == "spx_mtd=1.0 2.5% 以下" and F.open_leg(fx(), J1["GBPME"], out, low, now)["status"] == "open"
    assert F.open_leg(fx(), J1["AUDME"], out, neg, now)["status"] == "見送り" and F.open_leg(fx(), dict(J1["CHFME"], id="y"), out, neg, now)["side"] == "buy" and F.open_leg(fx(), J1["UJMP"], out, bad, now)["note"].startswith("S&P500 が読めない")

def test_v02_close_only_due(tmp_path):
    out = str(tmp_path); now = lambda: dt.datetime(2026, 12, 25, 1, 5, 2, tzinfo=F.UTC); L25 = {l["id"]: l for l in F.legs_on(dt.date(2026, 12, 25))}; m = Fake(ref=161.40)
    a = F.open_leg(m, L25["USDNK"], out, F.Ctx(lambda: BARS_UP), now); b = F.open_leg(m, L25["UJ1145"], out, F.Ctx(lambda: BARS_UP), now); F.write_rows(out, [a, b]); m.bid, m.ask = 161.42, 161.424
    assert F.close_due(m, out, dt.datetime(2026, 12, 25, 10, 5, 3, tzinfo=F.JST), now) == 1                                                                    # 10:05 は仲値だけ決済。11:45 の脚(翌 05:45 決済)は残す
    q = m.sent[-1]; assert (q["position"], q["type"], q["price"]) == (500, Fake.ORDER_TYPE_BUY, 161.424)                                                         # 売りの建玉は買い戻す(売値で)
    rows = F.read_rows(out); assert rows[0]["status"] == "closed" and float(rows[0]["pips"]) == 7.6 and rows[1]["status"] == "open"                              # 161.50 で売り → 161.424 で買い戻し = +7.6 pip

def test_demo_only():
    cfg = {"terminal": r"C:\\OANDA\\terminal64.exe", "login": 111}
    assert F.connect(Fake(), {})[1].startswith("fx_config.json") and F.connect(Fake(), {"terminal": "x"})[1].startswith("fx_config.json")
    m = Fake(mode=Fake.ACCOUNT_TRADE_MODE_REAL); ai, err = F.connect(m, cfg); assert ai is None and "デモ口座ではない" in err and m.down == 1                 # 本口座なら何もしないで切る
    m = Fake(login=999); ai, err = F.connect(m, cfg); assert ai is None and "口座番号が設定と違う" in err and m.down == 1                                      # 別の端末・別の口座に当たったら何もしない
    m = Fake(); ai, err = F.connect(m, cfg); assert err is None and ai.login == 111 and m.init == cfg["terminal"]                                              # 設定の端末だけにつなぐ

def test_open_skip_and_close(tmp_path):
    out = str(tmp_path); leg = NIGHT(dt.date(2026, 12, 22))[0]; now = lambda: dt.datetime(2026, 12, 21, 15, 0, 1, tzinfo=F.UTC)
    m = Fake(); r = F.open_leg(m, leg, out, None, now); assert r["status"] == "open" and r["ticket"] == 500 and r["open_price"] == 161.503 and r["ref_price"] == 161.80 and r["spread_open_pip"] == 0.3
    q = m.sent[0]; assert (q["symbol"], q["volume"], q["type"], q["magic"], q["comment"], q["type_filling"]) == ("USDJPY", 0.01, Fake.ORDER_TYPE_BUY, F.MAGIC, "UJ00", Fake.ORDER_FILLING_IOC) and "sl" not in q
    assert F.open_leg(m, leg, out, None, now)["note"] == "今日は発注済み(lock)" and len(m.sent) == 1                                                                  # 同じ日に 2 回は買わない
    leg2 = NIGHT(dt.date(2026, 12, 22))[1]
    assert F.open_leg(Fake(ref=161.40), leg2, out, None, now)["note"] == "直前 4 時間に下げていない" and F.open_leg(Fake(ask=161.56), leg2, out, None, now)["note"].startswith("幅が広い")
    r2 = F.open_leg(Fake(ok=False), leg2, out, None, now); assert r2["status"] == "拒否" and "10006" in r2["note"]
    assert F.open_leg(Fake(suffix=".oj"), NIGHT(dt.date(2026, 12, 22))[2], out, None, now)["symbol"] == "GBPJPY.oj"                                              # 銘柄名に記号が付く業者
    F.write_rows(out, [r]); m.pos.append(types.SimpleNamespace(ticket=900, magic=12345, symbol="EURUSD", volume=1.0, profit=0.0, type=0)); m.bid, m.ask = 161.62, 161.624
    assert F.close_due(m, out, dt.datetime(2026, 12, 22, 5, 44, tzinfo=F.JST), now) == 0 and F.close_due(m, out, dt.datetime(2026, 12, 22, 5, 45, 2, tzinfo=F.JST), now) == 1 and [x.get("position") for x in m.sent[1:]] == [500]                                                                   # 自分の印の建玉だけ決済(ほかの建玉には触らない)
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
