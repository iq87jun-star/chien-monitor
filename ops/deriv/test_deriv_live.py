import asyncio, datetime as dt, json, os
import deriv_live as D

def test_schedule(monkeypatch):
    J = D.JST; assert D.ROLL_ON is False; monkeypatch.setattr(D, "ROLL_ON", True)   # v0.4: 既定は止める。以下は仕組みの確認
    thu = dt.date(2026, 12, 10); ids = [(l["id"], l["t"].strftime("%H:%M")) for l in D.legs_on(thu)]
    assert ids == [("UJ02", "02:00"), ("AJ02", "02:00"), ("EJ02", "02:00"), ("UJ04", "04:00"), ("EJ04", "04:00"), ("GJ04", "04:00"), ("UJ0415", "04:15"), ("UJ0430", "04:30"), ("UJ0445", "04:45"), ("UJ05", "05:00"), ("UJ0515", "05:15"), ("UJ0545", "05:45"), ("ROLL", "07:05")]          # 冬: NY 水曜 17:05 = 木曜 07:05 JST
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
    J = D.JST; assert D.VERSION in ("0.7", "0.8")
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
    J = D.JST; assert D.VERSION == "0.8"
    mon = dt.date(2026, 12, 21); legs = D.legs_on(mon); assert [(l["id"], l["sym"], l["ct"], l["dur"], l["cond"], l["t"].strftime("%H:%M")) for l in legs] == [("ACM10", "frxAUDCHF", "CALL", 180, None, "10:00")]
    assert [l["id"] for l in D.due(dt.datetime(2026, 12, 21, 9, 58, tzinfo=J))] == ["ACM10"] and D.due(dt.datetime(2026, 12, 22, 9, 58, tzinfo=J)) == [] and D.due(dt.datetime(2026, 12, 21, 10, 13, tzinfo=J)) == []
    assert "ACM10" not in [l["id"] for l in D.legs_on(dt.date(2026, 12, 22))] and [l["id"] for l in D.legs_on(dt.date(2026, 12, 20))] == []   # 月曜だけ
    out = str(tmp_path); ws = WS(0.5601, 0.5601)   # 条件なし: 4 時間前の値は読まない
    row = asyncio.run(D.buy_leg(ws, legs[0], out, D.Log(out), now_fn=lambda: legs[0]["t"].astimezone(D.UTC), sleep=_nosleep)); assert row["status"] == "open" and row["leg"] == "ACM10" and not row.get("ref_spot")
