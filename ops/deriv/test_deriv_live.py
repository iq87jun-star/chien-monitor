import asyncio, datetime as dt, json, os
import deriv_live as D
import pytest
@pytest.fixture(autouse=True)
def _reset_gate():
    D.ROLL4H_OK = D.ROLL4H_MORE_OK = None; yield; D.ROLL4H_OK = D.ROLL4H_MORE_OK = None   # v0.12: main が入れる判定をテストの間で持ち越さない

def test_schedule(monkeypatch):
    J = D.JST; assert D.ROLL_ON is False; monkeypatch.setattr(D, "ROLL_ON", True)   # v0.4: 既定は止める。以下は仕組みの確認
    thu = dt.date(2026, 12, 10); ids = [(l["id"], l["t"].strftime("%H:%M")) for l in D.legs_on(thu)]
    assert ids == [("UJ02", "02:00"), ("AJ02", "02:00"), ("EJ02", "02:00"), ("UJ04", "04:00"), ("EJ04", "04:00"), ("GJ04", "04:00"), ("UJ0415", "04:15"), ("UJ0430", "04:30"), ("UJ0445", "04:45"), ("UJ05", "05:00"), ("UJ0515", "05:15"), ("UJ0545", "05:45"), ("ROLL4H", "05:50"), ("ROLL4H_GJ", "05:50"), ("ROLL4H_AJ", "05:50"), ("ROLL4H_UC", "05:50"), ("ROLL4H_GC", "05:50"), ("ROLL", "07:05")]          # 冬: NY 水曜 17:05 = 木曜 07:05 JST
    assert [l["id"] for l in D.legs_on(dt.date(2026, 12, 14))] == ["ACM10"] and [l["id"] for l in D.legs_on(dt.date(2026, 12, 19))] == []   # 月曜・土曜は無し
    assert "ROLL" not in [l["id"] for l in D.legs_on(dt.date(2026, 12, 17))] and D.boj_week(dt.date(2026, 12, 14)) and not D.boj_week(dt.date(2026, 12, 21))   # v0.3: 日銀の週は見送り
    assert D.roll_time(dt.date(2026, 7, 16)).strftime("%H:%M") == "06:05" and D.roll_time(dt.date(2026, 12, 16)) is None           # 夏は 06:05
    assert [l["id"] for l in D.due(dt.datetime(2026, 12, 10, 1, 58, tzinfo=J))] == ["UJ02", "AJ02", "EJ02"] and D.due(dt.datetime(2026, 12, 10, 3, 0, tzinfo=J)) == [] and [l["id"] for l in D.due(dt.datetime(2026, 12, 10, 3, 58, tzinfo=J))] == ["UJ04", "EJ04", "GJ04"]
    assert [l["id"] for l in D.due(dt.datetime(2026, 12, 10, 7, 3, tzinfo=J))] == ["ROLL"]

def test_demo_only():
    accs = [{"account_id": "R1", "account_type": "real", "status": "active"}, {"account_id": "D1", "account_type": "demo", "status": "active"}]
    assert D.pick_demo(accs)["account_id"] == "D1" and D.pick_demo(accs[:1]) is None
    calls = []
    def rest(m, p, pat, app, body=None, timeout=20):
        calls.append((m, p))
        return (200, {"data": accs}) if m == "GET" else (200, {"data": {"url": "wss://x/trading/v1/options/ws/real?otp=1"}})
    url, acc, err = D.ws_url("t", "1", rest); assert url is None and err and calls[1][1].endswith("/D1/otp")          # 本口座の接続先は使わない
    url, acc, err = D.ws_url("t", "1", lambda m, p, pat, app, body=None, timeout=20: (200, {"data": accs[:1]})); assert url is None and "デモ口座" in err

class WS:
    def __init__(self, spot, ref, ratio=1.819, buy_ok=True): self.spot, self.ref, self.ratio, self.buy_ok, self.sent, self.q = spot, ref, ratio, buy_ok, [], []
    async def send(self, s):
        b = json.loads(s); self.sent.append(b)
        if "ticks_history" in b: self.q.append({"candles": [{"epoch": b["start"] + 60, "open": self.ref, "close": self.ref}]})
        elif "proposal" in b: self.q.append({"proposal": {"id": "p1", "ask_price": b["amount"], "payout": round(b["amount"] * self.ratio, 2), "spot": self.spot}})
        elif "buy" in b: self.q.append({"buy": {"contract_id": 77, "payout": 90.95}} if self.buy_ok else {"error": {"message": "no"}})
        elif "proposal_open_contract" in b: self.q.append({"proposal_open_contract": {"status": "won", "profit": "40.95"}})
        elif "balance" in b: self.q.append({"balance": {"balance": 10040.95}})
    async def recv(self): return json.dumps(self.q.pop(0))

def _leg(i=0): l = D.NIGHT[i]; return dict(l, t=dt.datetime(2026, 12, 17, *l["hm"], tzinfo=D.JST))
def _run(ws, leg, out):
    async def nosleep(s): pass
    return asyncio.run(D.buy_leg(ws, leg, str(out), D.Log(str(out)), now_fn=lambda: leg["t"].astimezone(D.UTC), sleep=nosleep))

def test_buy_and_skips(tmp_path):
    r = _run(WS(161.80, 161.95), _leg(), tmp_path); assert r["status"] == "open" and r["contract_id"] == 77 and r["ratio"] == 1.819      # 下げた日 → 買う
    r = _run(WS(161.80, 161.95), _leg(), tmp_path); assert r["status"] == "見送り" and "lock" in r["note"]                               # 同じ日に 2 回買わない
    r = _run(WS(162.00, 161.95), _leg(2), tmp_path); assert r["status"] == "見送り" and "下げていない" in r["note"]                      # 上げた日は見送り
    r = _run(WS(161.80, 161.95, ratio=1.70), _leg(1), tmp_path); assert r["status"] == "見送り" and "倍率" in r["note"]                  # 倍率が低い
    r = _run(WS(161.80, 161.95, buy_ok=False), _leg(1), tmp_path); assert r["status"] == "拒否"
    roll = dict(id="ROLL", sym="frxUSDJPY", ct="PUT", dur=60, cond=None, t=dt.datetime(2026, 12, 17, 7, 5, tzinfo=D.JST)); ws = WS(161.80, 0)
    r = _run(ws, roll, tmp_path); assert r["status"] == "open" and not any("ticks_history" in b for b in ws.sent) and ws.sent[0]["contract_type"] == "PUT"

def test_settle_and_rows(tmp_path):
    out = str(tmp_path); D.write_rows(out, [{"date": "2026-12-17", "leg": "UJ02", "status": "open", "contract_id": "77"}, {"date": "2026-12-17", "leg": "UJ05", "status": "見送り"}])
    class CM:
        def __init__(self, *a, **k): self.ws = WS(1, 1)
        async def __aenter__(self): return self.ws
        async def __aexit__(self, *a): return False
    assert asyncio.run(D.run_settle("wss://x", out, D.Log(out), connect=CM)) == 0
    rows = D.read_rows(out); assert rows[0]["status"] == "won" and rows[0]["profit"] == "40.95" and rows[1]["status"] == "見送り"

def test_main_without_keys(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("DERIV_PAT", raising=False); monkeypatch.delenv("DERIV_APP_ID", raising=False)
    assert D.main(["--run", "--out", str(tmp_path)]) == 2 and D.main(["--plan"]) == 0


def test_v06_repeat(tmp_path, monkeypatch):
    out = str(tmp_path); ws = WS(161.80, 161.95); leg = _leg()
    class CM:
        def __init__(self, *a, **k): pass
        async def __aenter__(self): return ws
        async def __aexit__(self, *a): return False
    async def fake_buy(w, lg, o, log, **k): return await D.buy_leg(w, lg, o, log, now_fn=lambda: lg["t"].astimezone(D.UTC), sleep=_nosleep)
    assert D.REPEAT == 3 and asyncio.run(D.run_entries("wss://x", [leg], out, D.Log(out), connect=CM)) == 0
    rows = D.read_rows(out); assert [r["leg"] for r in rows] == ["UJ02", "UJ02#2", "UJ02#3"] and all(r["status"] == "open" for r in rows)   # 3 本とも別の行
    assert asyncio.run(D.run_entries("wss://x", [leg], out, D.Log(out), connect=CM)) == 0 and len(D.read_rows(out)) == 4                   # 同じ日にもう一度走っても 1 本目の lock で止まる(見送りの行が 1 つ)
    out2 = str(tmp_path / "b"); ws2 = WS(161.80, 161.95, buy_ok=False)
    class CM2(CM):
        async def __aenter__(self): return ws2
    assert asyncio.run(D.run_entries("wss://x", [_leg(1)], out2, D.Log(out2), connect=CM2)) == 0 and [r["status"] for r in D.read_rows(out2)] == ["拒否"]   # 断られたら続きは買わない
async def _nosleep(s): pass

def test_v07_quarter_hour_legs(tmp_path):
    J = D.JST; assert D.VERSION in ("0.7", "0.8", "0.9", "0.10", "0.11", "0.12", "0.13", "0.14", "0.15", "0.16")
    assert [l["id"] for l in D.due(dt.datetime(2026, 12, 22, 4, 13, tzinfo=J))] == ["UJ0415"] and [l["id"] for l in D.due(dt.datetime(2026, 12, 22, 4, 28, tzinfo=J))] == ["UJ0430"]
    assert [l["id"] for l in D.due(dt.datetime(2026, 12, 22, 4, 43, tzinfo=J))] == ["UJ0445"] and [l["id"] for l in D.due(dt.datetime(2026, 12, 22, 3, 58, tzinfo=J))] == ["UJ04", "EJ04", "GJ04"]
    assert [l["id"] for l in D.due(dt.datetime(2026, 12, 22, 5, 13, tzinfo=J))] == ["UJ0515"] and [l["id"] for l in D.due(dt.datetime(2026, 12, 22, 5, 43, tzinfo=J))] == ["UJ0545"]
    assert [l["id"] for l in D.due(dt.datetime(2026, 12, 22, 4, 58, tzinfo=J))] == ["UJ05"]
    summer = [l["id"] for l in D.legs_on(dt.date(2027, 7, 6))]; assert "UJ0445" in summer and "UJ0515" not in summer and "UJ0545" not in summer   # 05:15・05:45 は冬だけ
    assert "UJ0515" in [l["id"] for l in D.legs_on(dt.date(2027, 3, 12))] and "UJ0515" not in [l["id"] for l in D.legs_on(dt.date(2027, 3, 16))]      # 切り替わりは米国の夏時間
    out = str(tmp_path); ws = WS(161.80, 161.95); leg = [l for l in D.legs_on(dt.date(2026, 12, 22)) if l["id"] == "UJ0430"][0]
    class CM:
        def __init__(self, *a, **k): pass
        async def __aenter__(self): return ws
        async def __aexit__(self, *a): return False
    real = D.buy_leg
    async def fb(w, lg, o, log, **k): return await real(w, lg, o, log, now_fn=lambda: lg["t"].astimezone(D.UTC), sleep=_nosleep)
    D.buy_leg = fb
    try: assert asyncio.run(D.run_entries("wss://x", [leg], out, D.Log(out), connect=CM)) == 0
    finally: D.buy_leg = real
    assert [r["leg"] for r in D.read_rows(out)] == ["UJ0430"]   # この 5 本は 1 本ずつ

def test_v08_monday_audchf(tmp_path):
    J = D.JST; assert D.VERSION in ("0.8", "0.9", "0.10", "0.11", "0.12", "0.13", "0.14", "0.15", "0.16")
    mon = dt.date(2026, 12, 21); legs = D.legs_on(mon); assert [(l["id"], l["sym"], l["ct"], l["dur"], l["cond"], l["t"].strftime("%H:%M")) for l in legs] == [("ACM10", "frxAUDCHF", "CALL", 180, None, "10:00")]
    assert [l["id"] for l in D.due(dt.datetime(2026, 12, 21, 9, 58, tzinfo=J))] == ["ACM10"] and D.due(dt.datetime(2026, 12, 22, 9, 58, tzinfo=J)) == [] and D.due(dt.datetime(2026, 12, 21, 10, 13, tzinfo=J)) == []
    assert "ACM10" not in [l["id"] for l in D.legs_on(dt.date(2026, 12, 22))] and [l["id"] for l in D.legs_on(dt.date(2026, 12, 20))] == []   # 月曜だけ
    out = str(tmp_path); ws = WS(0.5601, 0.5601)   # 条件なし: 4 時間前の値は読まない
    row = asyncio.run(D.buy_leg(ws, legs[0], out, D.Log(out), now_fn=lambda: legs[0]["t"].astimezone(D.UTC), sleep=_nosleep)); assert row["status"] == "open" and row["leg"] == "ACM10" and not row.get("ref_spot")

def test_v09_real_mode_is_opt_in(tmp_path, monkeypatch, capsys):
    """v0.9(追補365): 既定はデモ。本口座は deriv_config.json に 3 つ(account・real_confirm・start)がそろい、開始日を過ぎた時だけ。"""
    assert D.VERSION in ("0.13", "0.14", "0.15", "0.16"); ok = {"account": "real", "real_confirm": D.REAL_CONFIRM, "stake": 12, "max_dd": 900, "start": "2027-01-04"}; day = dt.date(2027, 1, 4)
    assert D.real_mode({}, day) is None and D.real_mode(dict(ok, real_confirm="yes"), day) is None and D.real_mode(dict(ok, account="demo"), day) is None
    assert D.real_mode(ok, dt.date(2027, 1, 3)) is None and D.real_mode(ok, day) == {"stake": 12.0, "max_dd": 900.0}                      # 開始日の前はデモ
    assert D.real_mode(dict(ok, stake=56), day) is None and D.real_mode(dict(ok, stake=0.1), day) is None and D.real_mode(dict(ok, max_dd=0), day) is None and D.real_mode(dict(ok, start="x"), day) is None
    assert D.load_cfg(str(tmp_path / "none.json")) == {}
    accs = [{"account_id": "D1", "account_type": "demo", "currency": "USD"}, {"account_id": "E1", "account_type": "real", "currency": "EUR"}, {"account_id": "R1", "account_type": "real", "currency": "USD", "balance": 1000}]
    assert D.pick_real(accs)["account_id"] == "R1" and D.pick_real(accs[:2]) is None and D.pick_demo(accs)["account_id"] == "D1"            # 本口座は米ドル建てだけ
    def fake_rest(url):
        def f(method, path, pat, app, body=None, timeout=20): return (200, {"data": accs}) if method == "GET" else (200, {"data": {"url": url}})
        return f
    assert D.ws_url_real("p", "a", rest=fake_rest("wss://x/ws/real?otp=1"))[0] == "wss://x/ws/real?otp=1"
    u, acc, err = D.ws_url_real("p", "a", rest=fake_rest("wss://x/ws/demo?otp=1")); assert u is None and "本口座の接続先" in err                 # デモの接続先は本口座として使わない
    u, acc, err = D.ws_url("p", "a", rest=fake_rest("wss://x/ws/real?otp=1")); assert u is None and "デモ用の接続先" in err                      # 逆も使わない
    rows = [{"date": "2027-01-05", "t_buy_utc": "a", "status": "won", "profit": "9.8"}, {"date": "2027-01-05", "t_buy_utc": "b", "status": "lost", "profit": "-12"}, {"date": "2027-01-06", "t_buy_utc": "a", "status": "lost", "profit": "-12"}, {"date": "2027-01-06", "t_buy_utc": "b", "status": "open", "profit": ""}]
    assert D.dd_state(rows) == {"cum": -14.2, "peak": 9.8, "dd": 24.0} and D.dd_state([]) == {"cum": 0.0, "peak": 0.0, "dd": 0.0}
    out = str(tmp_path / "o"); ws = WS(161.80, 161.95); leg = dict(_leg(), stake=12.0, rep=1)
    row = asyncio.run(D.buy_leg(ws, leg, out, D.Log(out), now_fn=lambda: leg["t"].astimezone(D.UTC), sleep=_nosleep)); assert row["status"] == "open" and row["stake"] == 12.0   # 本口座の額で買う
    sent = [m for m in ws.sent if m.get("proposal")]; assert sent and sent[-1]["amount"] == 12.0
    # main: 本口座の設定があっても、落ち込みが上限を超えていれば発注しない。記録の場所は _real
    monkeypatch.setattr(D, "load_cfg", lambda path=None: dict(ok, max_dd=20)); monkeypatch.setenv("DERIV_PAT", "p"); monkeypatch.setenv("DERIV_APP_ID", "a")
    class FakeDT(dt.datetime):
        @classmethod
        def now(cls, tz=None): return dt.datetime(2027, 1, 5, 1, 58, tzinfo=D.JST)
    monkeypatch.setattr(D.dt, "datetime", FakeDT); base = str(tmp_path / "rec")
    os.makedirs(base + "_real"); D.write_rows(base + "_real", rows); called = []
    monkeypatch.setattr(D, "ws_url_real", lambda pat, app: called.append("real") or (None, None, "x")); monkeypatch.setattr(D, "ws_url", lambda pat, app: called.append("demo") or (None, None, "x"))
    assert D.main(["--run", "--out", base]) == 4 and called == []                                                                              # 落ち込み 24 ≥ 20 → 止まる(接続もしない)
    monkeypatch.setattr(D, "load_cfg", lambda path=None: dict(ok, max_dd=900)); assert D.main(["--run", "--out", base]) == 3 and called == ["real"]   # 上限内なら本口座の接続へ
    monkeypatch.setattr(D, "load_cfg", lambda path=None: {}); called.clear(); assert D.main(["--run", "--out", base]) == 3 and called == ["demo"]      # 設定が無ければデモ


def test_v010_real_account_buys_only_seven_legs():
    """v0.10(追補392): 本口座で買うのは 7 本だけ。デモの脚の一覧は変えない。"""
    ids = {l["id"] for l in D.NIGHT + D.MONDAY}; assert D.REAL_LEGS <= ids and len(D.REAL_LEGS) == 7 and len(ids) == 13
    assert not D.REAL_LEGS & {"UJ02", "UJ04", "UJ0415", "GJ04", "AJ02", "ACM10"}
    src = open(D.__file__, encoding="utf-8").read(); assert 'for l in legs if l["id"] in REAL_LEGS]' in src and "[double]$Stake = 28, [double]$MaxDD = 930" in open(D.__file__.replace("deriv_live.py", "deriv_real.ps1"), encoding="utf-8-sig").read()
    day = dt.date(2027, 1, 6); real = [l["id"] for l in D.legs_on(day) if l["id"] in D.REAL_LEGS]; assert sorted(real) == sorted(D.REAL_LEGS)   # 冬の水曜は 7 本とも対象

def test_v011_roll4h_demo_leg(tmp_path, monkeypatch):
    """v0.11(追補395): 木曜の日替わりをまたぐ USDJPY の下(4 時間)をデモで 1 本。本口座では買わない。逆向きが開いている朝は見送る。"""
    J = D.JST; assert D.VERSION in ("0.11", "0.12", "0.13", "0.14", "0.15", "0.16") and "ROLL4H" not in D.REAL_LEGS and D.RATE_GAP >= D.ROLL4H_MIN_GAP
    assert D.roll4h_time(dt.date(2026, 12, 31)).strftime("%a %H:%M") == "Thu 05:50" and D.roll4h_time(dt.date(2027, 7, 15)).strftime("%a %H:%M") == "Thu 04:50"   # 冬 05:50・夏 04:50(木曜の朝)
    assert all(D.roll4h_time(dt.date(2026, 12, 28) + dt.timedelta(days=i)) is None for i in (0, 1, 2, 4, 5, 6))                                               # 木曜だけ
    l = [x for x in D.legs_on(dt.date(2026, 12, 31)) if x["id"] == "ROLL4H"][0]; assert (l["ct"], l["dur"], l["rep"], l["cond"]) == ("PUT", 240, 1, None)
    assert [x["id"] for x in D.due(dt.datetime(2026, 12, 31, 5, 43, tzinfo=J))] == ["UJ0545", "ROLL4H", "ROLL4H_GJ", "ROLL4H_AJ", "ROLL4H_UC", "ROLL4H_GC"]                                                       # 冬: 05:43 のタスクが拾う
    assert [x["id"] for x in D.due(dt.datetime(2027, 7, 15, 4, 43, tzinfo=J))] == ["UJ0445", "ROLL4H", "ROLL4H_GJ", "ROLL4H_AJ", "ROLL4H_UC", "ROLL4H_GC"] and "ROLL4H" not in [x["id"] for x in D.due(dt.datetime(2027, 7, 15, 4, 58, tzinfo=J))]   # 夏: 04:43。04:58 では拾わない
    assert "ROLL4H" not in [x["id"] for x in D.due(dt.datetime(2026, 12, 31, 5, 13, tzinfo=J))]
    monkeypatch.setattr(D, "RATE_GAP", 1.75); assert "ROLL4H" not in [x["id"] for x in D.legs_on(dt.date(2026, 12, 31))]; monkeypatch.setattr(D, "RATE_GAP", 2.75)   # 金利差が縮んだら出ない
    # 逆向きの判定: 本口座の脚の USDJPY の上が 05:50 にまだ開いていれば見送り。本口座に無い脚(UJ02)・ほかの通貨・終わった契約は数えない
    row = lambda leg, sym, t, dur, cid=1: {"leg": leg, "symbol": sym, "contract_type": "CALL", "duration_min": str(dur), "t_buy_utc": t, "contract_id": cid}
    assert D.opposite_open([row("UJ0545", "frxUSDJPY", "2026-12-30 20:45:01", 60)], l) == "UJ0545" and D.opposite_open([row("UJ05#2", "frxUSDJPY", "2026-12-30 20:00:03", 60)], l) == "UJ05#2"
    assert D.opposite_open([row("UJ02", "frxUSDJPY", "2026-12-30 17:00:01", 240), row("EJ04", "frxEURJPY", "2026-12-30 19:00:01", 120), row("UJ0445", "frxUSDJPY", "2026-12-30 19:45:01", 60), row("UJ0545", "frxUSDJPY", "", 60, cid="")], l) is None
    # 通しの動き: 開いていなければ PUT を 1 本買う / 開いていれば見送りの行を残す
    class CM:
        def __init__(self, *a, **k): pass
        async def __aenter__(self): return ws
        async def __aexit__(self, *a): return False
    async def fake(w, lg, o, log, **k): return await real_buy(w, lg, o, log, now_fn=lambda: lg["t"].astimezone(D.UTC), sleep=_nosleep)
    real_buy = D.buy_leg; monkeypatch.setattr(D, "buy_leg", fake)
    out = str(tmp_path / "a"); ws = WS(161.80, 0, ratio=1.785); assert asyncio.run(D.run_entries("wss://x", [l], out, D.Log(out), connect=CM)) == 0
    r = D.read_rows(out); assert len(r) == 1 and r[0]["status"] == "open" and r[0]["contract_type"] == "PUT" and r[0]["duration_min"] == "240" and not any("ticks_history" in b for b in ws.sent)
    out = str(tmp_path / "b"); os.makedirs(out); D.write_rows(out, [dict(row("UJ0545", "frxUSDJPY", "2026-12-30 20:45:01", 60), date="2026-12-31", status="open")]); ws = WS(161.80, 0)
    assert asyncio.run(D.run_entries("wss://x", [l], out, D.Log(out), connect=CM)) == 0; r = D.read_rows(out); assert r[-1]["leg"] == "ROLL4H" and r[-1]["status"] == "見送り" and "UJ0545" in r[-1]["note"] and not ws.sent
    out = str(tmp_path / "c"); ws = WS(161.80, 0, ratio=1.55); assert asyncio.run(D.run_entries("wss://x", [l], out, D.Log(out), connect=CM)) == 0 and "倍率" in D.read_rows(out)[0]["note"]   # 倍率が 1.60 未満なら見送り

OECD = """DATAFLOW,REF_AREA,FREQ,MEASURE,UNIT_MEASURE,ACTIVITY,ADJUSTMENT,TRANSFORMATION,TIME_PERIOD,OBS_VALUE,OBS_STATUS,UNIT_MULT,DECIMALS,BASE_PER
X,JPN,M,IRSTCI,PA,_Z,_Z,_Z,2026-11,%s,A,0,1,
X,JPN,M,IRSTCI,PA,_Z,_Z,_Z,2026-10,1.227,A,0,1,
X,USA,M,IRSTCI,PA,_Z,_Z,_Z,2026-10,3.88,A,0,1,
X,USA,M,IRSTCI,PA,_Z,_Z,_Z,2026-11,%s,A,0,1,
"""
def test_v012_rate_gap_is_read_automatically(tmp_path, monkeypatch):
    """v0.12(追補397): 金利差を OECD の統計から読み、ROLL4H を出すかを決める。読めない時は手で書いた値で今までどおり。"""
    assert D.VERSION in ("0.12", "0.13", "0.14", "0.15", "0.16"); out = str(tmp_path); log = D.Log(out); day = dt.date(2026, 12, 26); thu = dt.date(2026, 12, 31); has = lambda: "ROLL4H" in [l["id"] for l in D.legs_on(thu)]
    r = D.parse_oecd(OECD % ("1.228", "3.8803"), day); assert r["gap"] == 2.652 and r["period"] == "2026-11" and r["usd"] == 3.88 and r["jpy"] == 1.228   # 順番がばらばらでも最新の月を取る
    assert D.parse_oecd("", day) is None and D.parse_oecd("<html>503</html>", day) is None and D.parse_oecd(OECD % ("99", "3.88"), day) is None   # 空・HTML・範囲外
    r = D.parse_oecd(OECD % ("abc", "3.5"), day); assert r["period"] == "2026-10" and r["gap"] == 2.653                                      # 片方の最新の月が読めなければ、両方そろう月(混ぜない)
    assert D.parse_oecd(OECD % ("1.228", "3.88"), dt.date(2027, 6, 1)) is None and D.parse_oecd(OECD.replace("USA", "DEU") % ("1.2", "3.8"), day) is None   # 4 か月より古い・片方が無い
    assert D.parse_oecd(OECD.replace(",M,IRSTCI,PA,_Z,_Z,_Z,", ",M,IRSTCI,PA,_Z,_Z,G1,") % ("1.2", "3.8"), day) is None and D.parse_oecd(OECD.replace("2026-11", "2026-Q4").replace("2026-10", "2026-Q3") % ("1.2", "3.8"), day) is None   # 別の系列・四半期は採らない
    assert ".M.IRSTCI.PA._Z._Z._Z?" in D.OECD_URL and D.ROLL4H_MIN_GAP - D.RATE_GAP_ON_ADJ == 1.7
    # ファイルが無い間は手で書いた RATE_GAP で判定(今までと同じ)
    assert D.read_rate_gap(out) is None and D.roll4h_gate(out, day) is True and has()
    # 読めたら書く。同じ日は 2 回読まない
    n = []; g = lambda v: (lambda: (n.append(1), OECD % v)[1])
    d = D.update_rate_gap(out, log, day, get=g(("1.228", "3.88"))); assert d["gap"] == 2.652 and D.read_rate_gap(out)["fetched"] == "2026-12-26" and len(n) == 1
    D.update_rate_gap(out, log, day, get=g(("1.228", "3.88"))); assert len(n) == 1 and D.roll4h_gate(out, day) is True
    # 失敗・おかしな値・大きすぎる動きでは前のファイルを残す
    def boom(): raise OSError("net")
    nxt = day + dt.timedelta(days=1); assert D.update_rate_gap(out, log, nxt, get=boom)["gap"] == 2.652 and D.update_rate_gap(out, log, nxt, get=lambda: "junk")["gap"] == 2.652
    assert D.update_rate_gap(out, log, nxt, get=g(("3.9", "3.88")))["gap"] == 2.652 and D.read_rate_gap(out)["fetched"] == "2026-12-26"
    # 金利差が縮んだら(翌日物で 1.70 未満)ROLL4H は出ない。手で書いた値が 2.75 のままでも止まる
    d = D.update_rate_gap(out, log, nxt, get=g(("2.25", "3.88"))); assert d["gap"] == 1.63 and D.roll4h_gate(out, nxt) is False
    monkeypatch.setattr(D, "ROLL4H_OK", D.roll4h_gate(out, nxt)); assert not has(); monkeypatch.setattr(D, "ROLL4H_OK", True); assert has()
    d2 = nxt + dt.timedelta(days=1); d = D.update_rate_gap(out, log, d2, get=g(("2.17", "3.88"))); assert d["gap"] == 1.71 and D.roll4h_gate(out, d2) is True   # 線は 1.70
    # 手で書いた値が線を割っていれば、読めた値が大きくても出さない(金利が動いた直後は統計が遅れるので、手で止められる)
    monkeypatch.setattr(D, "RATE_GAP", 1.75); assert D.roll4h_gate(out, d2) is False; monkeypatch.setattr(D, "RATE_GAP", 2.75)
    # ファイルが 45 日より古くなったら、手で書いた値だけに戻る。古い値とは急な動きを比べない(固まらない)
    old = d2 + dt.timedelta(days=60); open(os.path.join(out, D.RATE_GAP_FILE), "w").write(json.dumps({"gap": 0.37, "fetched": d2.isoformat()})); assert D.roll4h_gate(out, d2) is False and D.roll4h_gate(out, old) is True
    assert D.update_rate_gap(out, log, d2 + dt.timedelta(days=1), get=g(("1.228", "3.88")))["gap"] == 0.37 and D.update_rate_gap(out, log, old, get=lambda: OECD.replace("2026-11", "2027-01").replace("2026-10", "2026-12") % ("1.228", "3.88"))["gap"] == 2.652
    # 壊れたファイル・おかしな値は「無い」と同じ。main は何があっても落ちない
    for bad in ("{broken", '{"gap": NaN, "fetched": "2026-12-26"}', '{"gap": Infinity, "fetched": "2026-12-26"}', '{"gap": true, "fetched": "2026-12-26"}', '{"gap": 1' + "0" * 400 + ', "fetched": "2026-12-26"}', "[" * 100000, '{"gap": "2.6", "fetched": "2026-12-26"}', '{"gap": 2.6, "fetched": 5}'):
        open(os.path.join(out, D.RATE_GAP_FILE), "w").write(bad); assert D.read_rate_gap(out) is None and D.roll4h_gate(out, day) is True
    assert D.main(["--plan", "--out", out]) == 0 and D.ROLL4H_OK is True
    monkeypatch.setattr(D, "roll4h_gate", lambda *a: 1 / 0); assert D.main(["--plan", "--out", out]) == 0 and D.ROLL4H_OK is None
    src = open(D.__file__, encoding="utf-8").read(); assert src.index("rc = asyncio.run(run_settle") < src.index("update_rate_gap(a.out, log, now.date())") and "update_rate_gap" not in src.split("async def buy_leg")[1].split("async def run_settle")[0]   # 読むのは決済の後だけ。発注の道筋では読まない

OECD5 = OECD + """X,GBR,M,IRSTCI,PA,_Z,_Z,_Z,2026-11,%s,A,0,1,
X,AUS,M,IRSTCI,PA,_Z,_Z,_Z,2026-11,4.83,A,0,1,
X,EA20,M,IRSTCI,PA,_Z,_Z,_Z,2026-11,2.442,A,0,1,
X,AUS,M,IRSTCI,PA,_Z,_Z,_Z,2026-12,9.9,A,0,1,
"""
def test_v013_roll4h_other_pairs_demo(tmp_path, monkeypatch):
    """v0.13(追補399): 金利差 2.0 以上のほかの通貨にも同じ形(デモだけ)。今は GBPJPY・AUDJPY。EURJPY・EURUSD は金利差が足りず出ない。"""
    assert D.VERSION in ("0.13", "0.14", "0.15", "0.16"); out = str(tmp_path); log = D.Log(out); day = dt.date(2026, 12, 26); thu = dt.date(2026, 12, 31); wed = dt.date(2026, 12, 30)
    ids = lambda d=thu: [l["id"] for l in D.legs_on(d) if l["id"].startswith("ROLL4H")]
    assert ids() == ["ROLL4H", "ROLL4H_GJ", "ROLL4H_AJ", "ROLL4H_UC", "ROLL4H_GC"] and ids(wed) == [] and not (set(i for i, *_ in D.ROLL4H_MORE) | {"ROLL4H"}) & D.REAL_LEGS   # 本口座では買わない
    L = {l["id"]: l for l in D.legs_on(thu)}; g = L["ROLL4H_GJ"]; assert (g["sym"], g["ct"], g["dur"], g["rep"], g["no_opposite"], g["min_ratio"], g["t"]) == ("frxGBPJPY", "PUT", 240, 1, True, 1.60, L["ROLL4H"]["t"]) and L["ROLL4H_AJ"]["sym"] == "frxAUDJPY"
    assert [x[1:] for x in D.ROLL4H_MORE if x[0] == "ROLL4H_EU"] == [("frxEURUSD", "CALL", "USD", "EUR")] and all(s in D.SYMBOLS for _, s, *_ in D.ROLL4H_MORE) if hasattr(D, "SYMBOLS") else True
    # 手で書いた政策金利が動けば、出る通貨が変わる
    monkeypatch.setitem(D.POLICY, "EUR", 3.6); assert ids() == ["ROLL4H", "ROLL4H_GJ", "ROLL4H_AJ", "ROLL4H_EJ", "ROLL4H_UC", "ROLL4H_GC"]; monkeypatch.setitem(D.POLICY, "EUR", 1.9); assert ids() == ["ROLL4H", "ROLL4H_GJ", "ROLL4H_AJ", "ROLL4H_EU", "ROLL4H_UC", "ROLL4H_GC"]
    monkeypatch.setitem(D.POLICY, "EUR", 2.75); monkeypatch.setitem(D.POLICY, "GBP", 3.2); assert ids() == ["ROLL4H", "ROLL4H_AJ", "ROLL4H_UC", "ROLL4H_GC"]; monkeypatch.setitem(D.POLICY, "GBP", 4.0)
    # 読めた翌日物: 5 つの通貨を同じ月でそろえる(先の月だけある値は使わない)
    r = D.parse_oecd(OECD5 % ("1.228", "3.88", "3.949"), day); assert r["rates"] == {"JPY": 1.228, "USD": 3.88, "GBP": 3.949, "AUD": 4.83, "EUR": 2.442} and r["gap"] == 2.652 and r["period"] == "2026-11"
    assert D.parse_oecd(OECD % ("1.228", "3.88"), day)["rates"] == {"JPY": 1.228, "USD": 3.88} and all(a in D.OECD_URL for a in D.OECD_AREAS)
    gates = lambda d: {i: D.pair_gate(out, d, hi, lo, D.ROLL4H_ADJ[i]) for i, _, _, hi, lo in D.ROLL4H_MORE}
    assert gates(day) == {"ROLL4H_GJ": True, "ROLL4H_AJ": True, "ROLL4H_EJ": False, "ROLL4H_EU": False, "ROLL4H_UC": True, "ROLL4H_GC": True}   # ファイルなし = 手で書いた値
    D.update_rate_gap(out, log, day, get=lambda: OECD5 % ("1.228", "3.88", "3.949")); assert gates(day)["ROLL4H_GJ"] is True and gates(day)["ROLL4H_AJ"] is True and D.roll4h_gate(out, day) is True
    d2 = day + dt.timedelta(days=1); D.update_rate_gap(out, log, d2, get=lambda: OECD5 % ("1.228", "3.88", "3.04")); assert gates(d2)["ROLL4H_GJ"] is False and gates(d2)["ROLL4H_AJ"] is True and D.roll4h_gate(out, d2) is True   # GBP の翌日物の差 1.812 は線 1.82 未満(USDJPY の 1.70 より厳しい)
    monkeypatch.setattr(D, "ROLL4H_MORE_OK", gates(d2)); assert ids() == ["ROLL4H", "ROLL4H_AJ", "ROLL4H_UC", "ROLL4H_GC"]; monkeypatch.setattr(D, "ROLL4H_MORE_OK", None)
    assert gates(d2 + dt.timedelta(days=60))["ROLL4H_GJ"] is True   # ファイルが古い → 手で書いた値だけ
    # rates が無い・壊れている古い形のファイルでも落ちない(その通貨は手で書いた値だけ)
    for bad in ('{"gap": 2.65, "fetched": "2026-12-27"}', '{"gap": 2.65, "fetched": "2026-12-27", "rates": 5}', '{"gap": 2.65, "fetched": "2026-12-27", "rates": {"GBP": "x", "JPY": NaN, "AUD": true}}'):
        open(os.path.join(out, D.RATE_GAP_FILE), "w").write(bad); assert gates(d2) == {"ROLL4H_GJ": True, "ROLL4H_AJ": True, "ROLL4H_EJ": False, "ROLL4H_EU": False, "ROLL4H_UC": True, "ROLL4H_GC": True}
    assert D.main(["--plan", "--out", out]) == 0 and D.ROLL4H_MORE_OK is not None
    monkeypatch.setattr(D, "pair_gate", lambda *a: 1 / 0); assert D.main(["--plan", "--out", out]) == 0 and D.ROLL4H_MORE_OK is None and D.ROLL4H_OK is None
    # 同じ通貨で向きが逆の本口座の脚が開いている朝は見送る(EURJPY の上 = EJ04 など)
    rows = [{"leg": "EJ04", "symbol": "frxEURJPY", "contract_type": "CALL", "contract_id": "1", "t_buy_utc": "2026-12-30 19:00:00", "duration_min": "240"}]
    t = dt.datetime(2026, 12, 31, 5, 50, tzinfo=D.JST); assert D.opposite_open(rows, dict(sym="frxEURJPY", ct="PUT", t=t)) == "EJ04" and D.opposite_open(rows, dict(sym="frxGBPJPY", ct="PUT", t=t)) is None
    # 点検の指摘: POLICY の書きまちがいでも例外を出さず、本口座の 7 本はそのまま出る。境目の小数の誤差で落とさない
    for bad in ({"USD": 4.0, "JPY": 1.25}, {"USD": 4.0, "JPY": 1.25, "GBP": "4.0", "AUD": None, "EUR": float("nan")}, None):
        monkeypatch.setattr(D, "POLICY", bad); monkeypatch.setattr(D, "ROLL4H_MORE_OK", None); got = [l["id"] for l in D.legs_on(thu)]
        assert "UJ0545" in got and "EJ04" in got and "ROLL4H" in got and not [i for i in got if i.startswith("ROLL4H_")]
    monkeypatch.setattr(D, "POLICY", {"USD": 4.0, "JPY": 2.35, "GBP": 4.0, "AUD": 4.35, "EUR": 2.5, "CHF": 0.0}); assert D.manual_gap("AUD", "JPY") == 2.0 and "ROLL4H_AJ" in ids()
    monkeypatch.setattr(D, "ROLL4H_MORE_OK", {"ROLL4H_GJ": "yes", "ROLL4H_AJ": 1}); assert not [i for i in ids() if i != "ROLL4H"]   # True 以外は出さない
def test_v014_chf_pairs_demo(tmp_path, monkeypatch):
    """v0.14(追補400・Q208): USDCHF 下・GBPCHF 下 をデモに。スイスは手で書いた政策金利だけで判定(OECD の値は使わない)。"""
    assert D.VERSION in ("0.14", "0.15", "0.16"); thu = dt.date(2026, 12, 31); L = {l["id"]: l for l in D.legs_on(thu)}; out = str(tmp_path)
    assert (L["ROLL4H_UC"]["sym"], L["ROLL4H_UC"]["ct"], L["ROLL4H_GC"]["sym"], L["ROLL4H_GC"]["ct"]) == ("frxUSDCHF", "PUT", "frxGBPCHF", "PUT") and L["ROLL4H_UC"]["dur"] == 240 and L["ROLL4H_UC"]["t"] == L["ROLL4H"]["t"]
    assert not {"ROLL4H_UC", "ROLL4H_GC"} & D.REAL_LEGS and "CHF" not in D.OECD_AREAS.values() and set(D.ROLL4H_ADJ) == {x[0] for x in D.ROLL4H_MORE}
    open(os.path.join(out, D.RATE_GAP_FILE), "w").write(json.dumps({"gap": 2.65, "fetched": "2026-12-30", "rates": {"USD": 3.88, "JPY": 1.23, "GBP": 3.95, "CHF": 3.0}}))   # ファイルに CHF があっても、線は手で書いた値で決まる形にはしない = 読めた値があれば使う
    assert D.pair_gate(out, thu, "USD", "CHF", 0.30) is False   # 読めた値があるなら従う(今は読まないので、実際には手で書いた値だけ)
    open(os.path.join(out, D.RATE_GAP_FILE), "w").write(json.dumps({"gap": 2.65, "fetched": "2026-12-30", "rates": {"USD": 3.88, "JPY": 1.23, "GBP": 3.95}})); assert D.pair_gate(out, thu, "USD", "CHF", 0.30) is True and D.pair_gate(out, thu, "GBP", "CHF", 0.30) is True
    monkeypatch.setitem(D.POLICY, "CHF", 2.5); ids = [l["id"] for l in D.legs_on(thu)]; assert "ROLL4H_UC" not in ids and "ROLL4H_GC" not in ids and "UJ0545" in ids


def test_v015_policy_dec2026():
    """v0.15(追補406): 手で書いた政策金利を 2026-12 の決定に合わせた。USDJPY の差は 2.75 のまま、出る脚は v0.14 と同じ。"""
    assert D.VERSION in ("0.15", "0.16") and D.POLICY == {"USD": 4.25, "JPY": 1.5, "GBP": 4.0, "AUD": 4.85, "EUR": 2.75, "CHF": 0.0}
    assert D.RATE_GAP == round(D.POLICY["USD"] - D.POLICY["JPY"], 3) == 2.75 and D.manual_gap("USD", "JPY") == 2.75
    assert [D.manual_gap(h, l) for _, _, _, h, l in D.ROLL4H_MORE] == [2.5, 3.35, 1.25, 1.5, 4.25, 4.0]
    thu = dt.date(2026, 12, 31); assert [l["id"] for l in D.legs_on(thu) if l["id"].startswith("ROLL4H")] == ["ROLL4H", "ROLL4H_GJ", "ROLL4H_AJ", "ROLL4H_UC", "ROLL4H_GC"]


class _CMOf:
    def __init__(self, ws): self.ws = ws
    def __call__(self, *a, **k): return self
    async def __aenter__(self): return self.ws
    async def __aexit__(self, *a): return False
def _lines(out, kind):
    return [json.loads(ln)["frame"] for fn in sorted(os.listdir(out)) if fn.endswith(".jsonl") for ln in open(os.path.join(out, fn), encoding="utf-8") if json.loads(ln)["kind"] == kind]
class SpotWS(WS):
    """建て値・判定値の欄つきの応答。fail_after 回目より後の契約の問い合わせで err を返す(例外なら投げる)。"""
    def __init__(self, fail_after=10**9, err=None): super().__init__(1, 1); self.n = 0; self.fail_after, self.err = fail_after, err
    async def send(self, s):
        b = json.loads(s)
        if "proposal_open_contract" not in b: return await super().send(s)
        self.sent.append(b); self.n += 1
        if self.n > self.fail_after:
            if isinstance(self.err, Exception): raise self.err
            self.q.append({"error": self.err}); return
        self.q.append({"proposal_open_contract": {"status": "won", "profit": "40.95", "buy_price": 50, "payout": 90.95, "bid_price": 90.95, "is_expired": True, "entry_spot": "162.181", "entry_spot_time": 1766000003, "exit_spot": 162.2, "exit_spot_time": 1766014402, "date_start": 1766000002, "date_expiry": 1766014402, "purchase_time": 1766000002, "tick_stream": [1], "contract_type": "CALL"}})

def test_v016_contract_spots(tmp_path):
    assert D.VERSION in ("0.16",)
    out = str(tmp_path); D.write_rows(out, [{"date": "2026-12-16", "leg": "UJ05", "status": "lost", "contract_id": "70"}, {"date": "2026-12-17", "leg": "UJ02", "status": "open", "contract_id": "77"}, {"date": "2026-12-17", "leg": "UJ05", "status": "見送り"}])
    ws = SpotWS(); assert asyncio.run(D.run_settle("wss://x", out, D.Log(out), connect=_CMOf(ws))) == 0
    c = _lines(out, "contract"); assert [x["contract_id"] for x in c] == ["77", "70"]                       # 新しい順。見送りの行は読まない
    assert c[0]["entry_spot"] == "162.181" and c[0]["exit_spot_time"] == 1766014402 and c[0]["date_start"] == 1766000002 and c[0]["leg"] == "UJ02"
    assert not {"profit", "buy_price", "payout", "bid_price", "tick_stream", "is_expired", "status"} & set(c[0])       # 金額の欄・入れ子の欄は残さない
    n = ws.n; assert asyncio.run(D.run_settle("wss://x", out, D.Log(out), connect=_CMOf(ws))) == 0 and ws.n == n and len(_lines(out, "contract")) == 2   # 2 回目は読まない
    assert D.read_rows(out)[1]["status"] == "won" and D.read_rows(out)[0]["profit"] == ""                             # 決済ずみの行は書き換えない

def test_v016_limit_and_failures(tmp_path, monkeypatch):
    rows = [{"date": "2026-12-17", "leg": "UJ02", "status": "won", "contract_id": str(100 + i), "profit": "1"} for i in range(5)] + [{"date": "2026-12-18", "leg": "UJ05", "status": "open", "contract_id": "200"}]
    a = str(tmp_path / "a"); D.Log(a); D.write_rows(a, rows); monkeypatch.setattr(D, "SPOT_BACKFILL", 3)
    asyncio.run(D.run_settle("wss://x", a, D.Log(a), connect=_CMOf(SpotWS()))); assert [x["contract_id"] for x in _lines(a, "contract")] == ["200", "104", "103"]     # 1 回の上限
    b = str(tmp_path / "b"); D.Log(b); D.write_rows(b, rows)
    assert asyncio.run(D.run_settle("wss://x", b, D.Log(b), connect=_CMOf(SpotWS(1, OSError("cut"))))) == 0                                                   # 読み取りの途中で切れても
    assert D.read_rows(b)[-1]["status"] == "won" and _lines(b, "contract") == [] and _lines(b, "contract_error") and _lines(b, "settle")[-1]["new"] == 1       # 決済の結果は書けている
    c = str(tmp_path / "c"); D.Log(c); D.write_rows(c, rows)
    asyncio.run(D.run_settle("wss://x", c, D.Log(c), connect=_CMOf(SpotWS(2, {"code": "RateLimit"})))); assert [x["contract_id"] for x in _lines(c, "contract")] == ["200"]   # 混んでいる時は印を付けずに止める
    d = str(tmp_path / "d"); D.Log(d); D.write_rows(d, rows)
    asyncio.run(D.run_settle("wss://x", d, D.Log(d), connect=_CMOf(SpotWS(1, {"code": "InvalidContract"})))); assert [x.get("error") for x in _lines(d, "contract")] == ["InvalidContract"] * 3   # 読めない契約は印を付けて次から読まない
    src = open(D.__file__, encoding="utf-8").read(); assert "record_spots" not in src.split("async def buy_leg")[1].split("async def run_settle")[0].split("# v0.16")[0]   # 発注の道筋では読まない

def test_v016_does_not_overwrite_rows_added_meanwhile(tmp_path):
    out = str(tmp_path); D.write_rows(out, [{"date": "2026-12-17", "leg": "UJ02", "status": "open", "contract_id": "77"}])
    class Late(SpotWS):   # 記録の読み取り(2 回目の問い合わせ)の間に、別の処理が 1 行足す
        async def send(self, s):
            if "proposal_open_contract" in json.loads(s) and self.n == 1: D.write_rows(out, D.read_rows(out) + [{"date": "2026-12-18", "leg": "UJ05", "status": "open", "contract_id": "88"}])
            return await super().send(s)
    assert asyncio.run(D.run_settle("wss://x", out, D.Log(out), connect=_CMOf(Late()))) == 0
    assert [(r["contract_id"], r["status"]) for r in D.read_rows(out)] == [("77", "won"), ("88", "open")]
