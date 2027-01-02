# -*- coding: utf-8 -*-
"""to_short.py のテスト。時計・REST・配信はすべて偽物で、外へは決してつながない(接続先を最初に差し替え、名前引きも止める)。暦・機械の役割・脚の表は本物の to_live.py を使う"""
import asyncio, base64, csv, datetime as dt, importlib.util, io, json, os, socket, sys, types, urllib.error
import pytest
HERE = os.path.dirname(os.path.abspath(__file__)); J = dt.timezone(dt.timedelta(hours=9)); U = dt.timezone.utc; T = lambda *a: dt.datetime(*a, tzinfo=J); D = dt.date(2027, 1, 8)
def tok(iss): return "x." + base64.urlsafe_b64encode(json.dumps({"iss": iss}).encode()).decode().rstrip("=") + ".y"
class Clock:
    def __init__(s, *a): s.t = T(*a)
    def now(s): return s.t
    def sleep(s, x): s.t += dt.timedelta(seconds=max(x, 0.001))
@pytest.fixture(autouse=True)
def no_outside(monkeypatch):
    real = socket.getaddrinfo
    def g(host, *a, **k): assert str(host) in ("127.0.0.1", "localhost", "::1"), "外へつなごうとした: " + str(host); return real(host, *a, **k)
    monkeypatch.setattr(socket, "getaddrinfo", g)
@pytest.fixture
def S(tmp_path, monkeypatch):
    sys.dont_write_bytecode = True; sys.path.insert(0, HERE); import to_live
    spec = importlib.util.spec_from_file_location("to_short", os.path.join(HERE, "to_short.py")); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    m.BASE, m.WSS = "http://127.0.0.1:9/v1", "ws://127.0.0.1:9"; m.HERE = str(tmp_path); m.live = lambda: to_live; monkeypatch.setattr(to_live, "install_dns_fallback", lambda out: None); m.rest = lambda *a, **k: pytest.fail("偽物を入れ忘れた: %s" % (a[:1],))
    monkeypatch.setenv("THEOPTION_API_KEY", tok("TheOptionDemo")); monkeypatch.delenv("THEOPTION_OUT", raising=False); home(tmp_path); return m
def home(d, role="standby", demo=True): os.makedirs(d / "o" / "standby" / "_diag" / "locks", exist_ok=True); json.dump({"role": role, "demo_on_standby": demo, "out": str(d / "o")}, open(d / "to_config.json", "w", encoding="utf-8-sig"))
def nkd(d, day=D): json.dump({str(day): {"AUDJPY_NKD": {"trade": "9"}}}, open(d / "o" / "standby" / "_diag" / "live_demo_extra.json", "w"))
def frame(name, rate, strike, pay="2.2", at="2027-01-08T00:55:00.000Z", **bar):
    v = {"contract": json.dumps({"name": name, "status": "Open", "payout_multiplier": pay}), "asset": json.dumps({"rate": str(rate), "timestamp": at})}
    if strike is not None: v["barrier_strikes"] = json.dumps([{"id": 1, "strike": str(strike)}])
    return {"type": "update", "stream": "contract_data", "key": name + "|2027_01_08", "values": dict(v, **bar)}
def offer(n, p): return {"type": "update", "stream": "contracts", "key": n, "values": {"contract": json.dumps({"name": n, "status": "Open", "payout_multiplier": p, "open_time": "a", "cutoff_time": "b"})}}
def ok(i): return 200, {"status": "success", "data": {"trade": 100 + i, "order_properties": {"strike": "150.000"}, "trading_time": "t", "close_time": "c"}}
def no(c): return 200, {"status": "fail", "errors": [{"errorCode": c}]}
def buy(S, d, clk, rest, off=0.0, kind="fix", day=D, ready=True, ans=0.2):
    """off = この PC の時計が業者より進んでいる秒。rest(何回目か, 本文) → 返事。戻り値 = 記録と、送った (業者の時計での時刻, 契約, 本文)"""
    o = d / "o" / "standby"; ready and nkd(d, day); sent = []; S.now = clk.now; q = S.Quotes(kind, S.Log(str(d / "l.jsonl"))); q.clock = lambda: off
    def r(p, k, b=None, timeout=10): sent.append((clk.t - dt.timedelta(seconds=off or 0), b["contract"], b)); clk.t += dt.timedelta(seconds=ans); return rest(len(sent), b)
    S.rest = r; return S.buy_all("k", q, q.log, str(o), day, sleep=clk.sleep, kind=kind), sent
def table(p): return list(csv.DictReader(open(p, encoding="utf-8")))
ALL = [f"{p}|FD|{d}|HIGHLOW|LOW" for d in ("60S", "3M") for p in ("USDJPY", "EURJPY", "GBPJPY")]
# ---- どの機械・どの鍵・いつ動くか
def test_wrong_key_or_machine_does_nothing(S, tmp_path, monkeypatch, capsys):
    S.watch = lambda *a, **k: pytest.fail("つないだ"); S.now = Clock(2027, 1, 8, 9, 44).now; S.time = types.SimpleNamespace(sleep=lambda x: pytest.fail("始まりを待った"))
    monkeypatch.setenv("THEOPTION_API_KEY", tok("TheOption")); assert S.main(["--window", "fix"]) == 3; monkeypatch.setenv("THEOPTION_API_KEY", ""); assert S.main(["--window", "fix"]) == 2; monkeypatch.setenv("THEOPTION_API_KEY", tok("TheOptionDemo"))
    for r, x in (("primary", True), ("standby", False), ("", True)): home(tmp_path, r, x); assert S.main(["--window", "fix"]) == 6 and S.main(["--check"]) == 6
    os.remove(tmp_path / "to_config.json"); assert S.main(["--window", "fix"]) == 6; home(tmp_path); os.makedirs(tmp_path / "o" / "_diag"); json.dump({"demo": True}, open(tmp_path / "o" / "_diag" / "heartbeat_primary.json", "w")); assert S.main(["--window", "fix"]) == 6   # 本番の機械がお試しも動かしている
    os.remove(tmp_path / "o" / "_diag" / "heartbeat_primary.json"); keep, S.live = S.live, lambda: None; assert S.main(["--window", "fix"]) == 10 and S.main(["--check"]) == 10 and "役割が読めない" in capsys.readouterr().out; S.live = keep   # to_live.py が壊れている
    assert not [f for f in os.listdir(tmp_path / "o" / "standby") if f.startswith("short_")]
def test_demo_hosts_only():
    s = open(os.path.join(HERE, "to_short.py"), encoding="utf-8").read(); assert '"https://apidemo.theoption.com/v1"' in s and '"wss://gatewaydemo.theoption.com/v1/ws"' in s and s.count("theoption.com") == 2 and "API_KEY_REAL" not in s
def test_address_is_looked_up_once(S, monkeypatch, capsys):
    n = []; clk = [100.0]; bad = []; answer = [(2, 1, 6, "", ("127.0.0.1", 9))]
    def f(h, p=None, *a, **k):
        n.append((h, p))
        if bad: raise socket.gaierror(11001, "x")
        return answer
    monkeypatch.setattr(socket, "getaddrinfo", f); S.BASE, S.WSS = "https://a.test/v1", "wss://b.test/v1/ws"; S.keep_address(tick=lambda: clk[0]); assert n == [("a.test", 443), ("b.test", 443)]
    g = lambda h="a.test": socket.getaddrinfo(h, 443, 0, socket.SOCK_STREAM); assert g() is answer and g("b.test") is answer and socket.getaddrinfo("b.test", 443, family=0, type=socket.SOCK_STREAM, proto=0, flags=0) is answer and len(n) == 2   # 注文(同じ形)と配信(名前つきの形)のどちらも引き直さない
    g("c.test"); g("c.test"); assert len(n) == 4; clk[0] += 1199; g(); assert len(n) == 4; clk[0] += 2; g(); g(); assert len(n) == 5   # ほかの名前はそのまま。20 分で引き直す
    S.ADDR.clear(); bad.append(1)
    for _ in range(2): pytest.raises(OSError, g)   # 失敗は覚えない
    assert len(n) == 7; bad.clear(); g(); g(); assert len(n) == 8
    bad.append(1); S.ADDR.clear(); monkeypatch.setattr(socket, "getaddrinfo", f); S.keep_address(); assert "名前が引けない" in capsys.readouterr().out   # 引けなくても落ちない
def test_only_the_address_that_failed_is_forgotten(S, tmp_path):
    A, B = ("a.test", 443, 1), ("127.0.0.1", 1, 1); full = {A: 1, B: 2}; seen = []; S.ADDR.update(full); S.BASE, S.WSS = "https://a.test/v1", "ws://127.0.0.1:1/v1/ws"
    def f(i, b): seen.append(dict(S.ADDR)); return (None, {"error": "URLError(TimeoutError())"}) if i == 1 else ok(i)
    r, s = buy(S, tmp_path, Clock(2027, 1, 8, 9, 55, 0), f); assert seen[0] == full and seen[1] == {B: 2} and sum(x["ok"] for x in r) == 6   # 注文が届かなかった → 注文の側だけ引き直す
    S.ADDR.update(full); S.now = lambda: dt.datetime.now(J); q = S.Quotes("fix", S.Log(str(tmp_path / "l.jsonl"))); asyncio.run(S.watch("k", q, q.log, S.now() + dt.timedelta(seconds=0.4), S.NAMES["fix"])); assert S.ADDR == {A: 1} and not q.ready   # 値の接続が切れた → 注文の側は覚えたまま
def test_periods_end(S, tmp_path, capsys):
    S.watch = lambda *a, **k: pytest.fail("つないだ")
    for w, a in (("fix", (2027, 2, 27, 9, 44)), ("noon", (2027, 2, 27, 12, 19)), ("ldn", (2027, 2, 28, 0, 56)), ("crypto", (2027, 2, 1, 19, 58)), ("wk", (2027, 4, 3, 7, 58))): S.now = Clock(*a).now; assert S.main(["--window", w]) == 7
def test_windows(S):
    assert S.window("fix", T(2027, 1, 8, 9, 43)) == (T(2027, 1, 8, 9, 45), T(2027, 1, 8, 9, 59, 30)) and S.window("fix", T(2027, 1, 8, 10, 0)) is None
    assert S.window("ldn", T(2027, 1, 8, 0, 55)) == (T(2027, 1, 8, 0, 57), T(2027, 1, 8, 1, 8)); assert S.window("ldn", T(2027, 7, 8, 23, 55)) == (T(2027, 7, 8, 23, 57), T(2027, 7, 9, 0, 8)); assert S.window("ldn", T(2027, 7, 9, 0, 1)) == (T(2027, 7, 8, 23, 57), T(2027, 7, 9, 0, 8))
    assert S.uk_summer(dt.date(2027, 3, 28)) and not S.uk_summer(dt.date(2027, 3, 27)) and S.uk_summer(dt.date(2027, 10, 30)) and not S.uk_summer(dt.date(2027, 10, 31))
    assert S.window("wk", T(2027, 1, 9, 7, 58)) == (T(2027, 1, 9, 8, 0), T(2027, 1, 10, 4, 50)) == S.window("wk", T(2027, 1, 10, 3, 0)) and S.window("wk", T(2027, 1, 10, 4, 55)) is None
def test_buy_days_and_opposite_side_with_the_real_calendar(S):
    d, B = dt.date(2027, 1, 4), []
    while d <= dt.date(2027, 2, 26): B += [d] if d >= S.FIRST_BUY and S.is_fix_day(d) and d.weekday() not in (0, 2) else []; d += dt.timedelta(days=1)
    assert [(x.month, x.day) for x in B] == [(1, 8), (1, 15), (1, 29), (2, 5), (2, 19), (2, 25), (2, 26)] and all(S.held_high(x) == set() for x in B)
    assert S.held_high(dt.date(2027, 1, 20)) >= set(S.YEN) and "EURJPY" in S.held_high(dt.date(2027, 1, 25))   # 水曜・月曜は朝の「上」を持っている
# ---- 買う
def test_six_orders(S, tmp_path):
    r, sent = buy(S, tmp_path, Clock(2027, 1, 8, 9, 54, 30), lambda i, b: ok(i)); assert len(r) == 6 and all(x["ok"] for x in r) and [c for _, c, _ in sent] == ALL; assert T(2027, 1, 8, 9, 55, 8) <= sent[0][0] < T(2027, 1, 8, 9, 55, 9, 500000) and sent[-1][0] < T(2027, 1, 8, 9, 55, 17); g = [(b[0] - a[0]).total_seconds() for a, b in zip(sent, sent[1:])]; assert min(g) >= 1.19
    assert all(b["amount"] == 1000 and b["order_type"] == "market" and "order_properties" not in b for _, _, b in sent); t = table(tmp_path / "o" / "standby" / "short_trades_demo.csv"); assert [x["trade_id"] for x in t] == [str(100 + i) for i in range(1, 7)] and all(x["ok"] == "1" and len(x) == len(S.THDR) for x in t)
def test_pc_clock_that_runs_ahead_or_behind(S, tmp_path):
    for k, off in enumerate((2.1, -2.5)): d = tmp_path / str(k); d.mkdir(); home(d); r, sent = buy(S, d, Clock(2027, 1, 8, 9, 54, 30), lambda i, b: ok(i), off=off); assert len(sent) == 6 and T(2027, 1, 8, 9, 55, 8) <= sent[0][0] < T(2027, 1, 8, 9, 55, 9, 500000)
    for k, off in enumerate((None, 3.5, -4)): d = tmp_path / ("n%d" % k); d.mkdir(); home(d); assert buy(S, d, Clock(2027, 1, 8, 9, 54, 30), lambda i, b: ok(i), off=off) == ([], [])   # 差が分からない・大きい
def test_late_start_waits_for_the_first_quote(S, tmp_path):
    clk = Clock(2027, 1, 9, 20, 5, 3); S.now = clk.now; q = S.Quotes("crypto", S.Log(str(tmp_path / "l.jsonl"))); q.clock = lambda: 0.4 if clk.t >= T(2027, 1, 9, 20, 5, 9) else 6.2 if clk.t >= T(2027, 1, 9, 20, 5, 6) else None; sent = []; S.rest = lambda p, k, b=None, timeout=10: (sent.append(clk.t), ok(len(sent)))[1]
    r = S.buy_all("k", q, q.log, str(tmp_path / "o" / "standby"), dt.date(2027, 1, 9), sleep=clk.sleep, kind="crypto"); assert len(r) == 2 and T(2027, 1, 9, 20, 5, 9) <= sent[0] < T(2027, 1, 9, 20, 5, 10) and all(x["ok"] for x in r)
def test_old_first_quote_does_not_decide_the_clock(S, tmp_path):
    for k, (first, gone) in enumerate(((2.5, False), (4.0, False), (2.5, True))):   # つないだ直後の 1 件だけが 2.5 秒・4 秒古い。gone = 5 分前に届いていた値が、長く切れた後
        d = tmp_path / str(k); d.mkdir(); home(d); clk = Clock(2027, 1, 9, 20, 5, 3); S.now = clk.now; q = S.Quotes("crypto", S.Log(str(d / "l.jsonl"))); feed_at = [T(2027, 1, 9, 20, 5, 4), T(2027, 1, 9, 20, 5, 5, 100000), T(2027, 1, 9, 20, 5, 5, 900000)]; late = [first, 0.2, 0.15]; sent = []
        put = lambda t, x: q.on(frame("XBTUSD|FD|5M|HIGHLOW|LOW", 100, 100, at=(t - dt.timedelta(seconds=x)).astimezone(U).isoformat()), t); gone and put(T(2027, 1, 9, 20, 0, 5), 0.1)
        def go(x, clk=clk, a=feed_at, late=late, put=put):
            clk.sleep(x)
            while a and clk.t >= a[0]: put(a.pop(0), late.pop(0))
        S.rest = lambda p, key, b=None, timeout=10: (sent.append(clk.t), ok(len(sent)))[1]; r = S.buy_all("k", q, q.log, str(d / "o" / "standby"), dt.date(2027, 1, 9), sleep=go, kind="crypto"); z = table(d / "o" / "standby" / "short_trades_demo.csv"); assert len(r) == 2 and T(2027, 1, 9, 20, 5, 5, 900000) <= sent[0] < T(2027, 1, 9, 20, 5, 7) and all(abs(float(x["clock_off_s"])) <= 0.1 for x in z), (k, z)
def test_clock_gets_better_while_buying(S, tmp_path):
    clk = Clock(2027, 1, 9, 20, 5, 3); S.now = clk.now; q = S.Quotes("crypto", S.Log(str(tmp_path / "l.jsonl"))); a = [(4, 2.5), (5, 2.45), (6.9, 0.1)]   # 2 秒たっても古い値しか無く、1 本目を送った後に新しい値が届く
    def go(x):
        clk.sleep(x)
        while a and clk.t >= T(2027, 1, 9, 20, 5) + dt.timedelta(seconds=a[0][0]): s, late = a.pop(0); t = T(2027, 1, 9, 20, 5) + dt.timedelta(seconds=s); q.on(frame("XBTUSD|FD|5M|HIGHLOW|LOW", 100, 100, at=(t - dt.timedelta(seconds=late)).astimezone(U).isoformat()), t)
    S.rest = lambda p, key, b=None, timeout=10: ok(1); S.buy_all("k", q, q.log, str(tmp_path / "o" / "standby"), dt.date(2027, 1, 9), sleep=go, kind="crypto"); assert [round(float(x["clock_off_s"]), 1) for x in table(tmp_path / "o" / "standby" / "short_trades_demo.csv")] == [2.4, 0.0]
def test_waits_for_the_other_demo_leg(S, tmp_path):
    clk = Clock(2027, 1, 8, 9, 54, 30); r, sent = buy(S, tmp_path, clk, lambda i, b: ok(i), ready=False); assert (r, sent) == ([], []) and T(2027, 1, 8, 9, 56, 5) <= clk.t < T(2027, 1, 8, 9, 56, 6) and not os.listdir(tmp_path / "o" / "standby" / "_diag" / "locks")   # 済まない → 買わない(印も残さない)
    for k, (at, off) in enumerate((((9, 55, 10, 194000), 0.0), ((9, 55, 19, 834000), 0.0), ((9, 55, 19, 834000), 1.5), ((9, 55, 23, 200000), 0.0), ((9, 55, 44, 600000), 0.0), ((9, 56, 4, 700000), 0.0))):   # 実際に記録された時刻に済んだ日と、名前を引くのが遅い日
        d = tmp_path / str(k); d.mkdir(); home(d); clk = Clock(2027, 1, 8, 9, 54, 30); real = S.nkd_done; fin = T(2027, 1, 8, *at) + dt.timedelta(seconds=off); S.nkd_done = lambda o, x: clk.t >= fin
        r, sent = buy(S, d, clk, lambda i, b: ok(i), off=off, ready=False); S.nkd_done = real; assert len(sent) == 6 and 0.6 <= (sent[0][0] - T(2027, 1, 8, *at)).total_seconds() < 0.9 and sent[-1][0] < T(2027, 1, 8, 9, 56, 15)
    m = S.live(); d = tmp_path / "z"; d.mkdir(); home(d); keep = m.DEMO_LEGS; m.DEMO_LEGS = [x for x in keep if x["id"] != "AUDJPY_NKD"]
    try: r, sent = buy(S, d, Clock(2027, 1, 8, 9, 54, 30), lambda i, b: ok(i), ready=False); assert len(sent) == 6 and sent[0][0] < T(2027, 1, 8, 9, 55, 9)   # 予定そのものが無い日は、待たない
    finally: m.DEMO_LEGS = keep
def test_the_other_leg_is_seen_in_its_log_too(S, tmp_path):
    o = tmp_path / "o" / "standby"; f = o / "live_demo_20270108.jsonl"; w = lambda k, x: f.write_text("x\n" + json.dumps({"recv_utc": "t", "kind": k, "frame": x}, ensure_ascii=False) + "\n", encoding="utf-8")
    w("error", "demo_extra scan AUDJPY_NKD"); assert not S.nkd_done(str(o), D); w("demo_extra", {"leg": "USDJPY_NPD"}); assert not S.nkd_done(str(o), D); w("demo_extra", {"leg": "AUDJPY_NKD", "skip": "契約なし"}); assert S.nkd_done(str(o), D) and not S.nkd_done(str(o), dt.date(2027, 1, 15))
    r, s = buy(S, tmp_path, Clock(2027, 1, 8, 9, 55, 0), lambda i, b: ok(i), ready=False); assert len(s) == 6 and all(x["ok"] for x in r)   # 表が書けず、印のファイルまで進めなかった日でも買える
def test_no_double_and_no_late_start(S, tmp_path):
    a = buy(S, tmp_path, Clock(2027, 1, 8, 9, 55, 0), lambda i, b: ok(i))[1]; assert len(a) == 6 and buy(S, tmp_path, Clock(2027, 1, 8, 9, 55, 9), lambda i, b: ok(i))[1] == []; d = tmp_path / "x"; d.mkdir(); home(d); assert buy(S, d, Clock(2027, 1, 8, 9, 56, 16), lambda i, b: ok(i)) == ([], [])
def test_clock_that_is_corrected_on_the_way(S, tmp_path):
    for k, (when, j) in enumerate(((0, 2.8), (0, -2.8), (2, 2.8), (2, -2.8), (5, -2.8))):   # when 本目を送っている間(0 = 待っている間)に、PC の時刻合わせが入る
        d = tmp_path / str(k); d.mkdir(); home(d); nkd(d); clk = Clock(2027, 1, 8, 9, 55, 0); real = [clk.t]; sent = []; S.now = clk.now; q = S.Quotes("fix", S.Log(str(d / "l.jsonl"))); q.clock = lambda: 0.0
        def go(x, clk=clk, real=real, sent=sent, when=when, j=j):
            x = max(x, 0.001); clk.t += dt.timedelta(seconds=x); real[0] += dt.timedelta(seconds=x)
            if when == 0 and not sent and real[0] >= T(2027, 1, 8, 9, 55, 5) and len(real) == 1: real.append(1); clk.t += dt.timedelta(seconds=j)
        def rest(p, key, b=None, timeout=10): sent.append(real[0]); go(0.2); clk.t += dt.timedelta(seconds=j if len(sent) == when else 0); return ok(len(sent))
        S.rest = rest; r = S.buy_all("k", q, q.log, str(d / "o" / "standby"), D, sleep=go); assert len(r) == len(sent) == 6 and sent[0] >= T(2027, 1, 8, 9, 55, 5) and min((b - a).total_seconds() for a, b in zip(sent, sent[1:])) >= 0.8, (when, j)
def test_two_copies_at_once(S, tmp_path):
    import concurrent.futures as cf
    d = str(tmp_path / "o" / "standby" / "_diag" / "locks")
    with cf.ThreadPoolExecutor(16) as e: assert sum(e.map(lambda i: S.take(d, D, "USDJPY", "1M"), range(200))) == 1
    q = S.Quotes("fix", S.Log(str(tmp_path / "l.jsonl"))); q.clock = lambda: 0.0; other = []; d = tmp_path / "x"; d.mkdir(); home(d)   # 1 本目を送っている間に、もう 1 つが始まる
    def f(i, b): i == 1 and other.append(S.buy_all("k", q, q.log, str(d / "o" / "standby"), D, sleep=lambda x: None)); return ok(i)
    r, s = buy(S, d, Clock(2027, 1, 8, 9, 55, 9), f); assert other == [[]] and len(s) == 6 and len(r) == 6
def test_refusals(S, tmp_path):
    clk0 = [None]
    def go(name, f, **k): d = tmp_path / name; d.mkdir(); home(d); clk0[0] = Clock(2027, 1, 8, 9, 55, 0); return buy(S, d, clk0[0], f, **k)
    r, s = go("213", lambda i, b: no(213)); assert {c for _, c, _ in s[:6]} == set(ALL) and all(t < T(2027, 1, 8, 9, 56, 15) for t, _, _ in s) and sum(x["note"] == "時間切れ" for x in r) == 6 and not any(x["ok"] for x in r)   # 列の後ろへ回し、時間で終わる
    r, s = go("210", lambda i, b: no(210)); assert len(s) == 6 and all(x["codes"] == [210] for x in r)
    r, s = go("none", lambda i, b: (None, {"error": "TimeoutError()"}) if i == 1 else ok(i)); assert len(s) == 6 and [c for _, c, _ in s].count(ALL[0]) == 1 and "返事なし" in r[0]["note"]   # 買えたか分からない注文は出し直さない
    r, s = go("url", lambda i, b: (None, {"error": "URLError(gaierror(11001))"}) if i <= 3 else ok(i)); assert sum(x["ok"] for x in r) == 6 and len(s) == 9 and r[0]["note"] == "送れなかった"
    r, s = go("429", lambda i, b: (429, {"raw": "x"}) if i == 1 else ok(i)); assert sum(x["ok"] for x in r) == 6 and "http 429" in r[0]["note"]; r, s = go("403", lambda i, b: (403, {"raw": "x"})); assert len(s) == 6 and not any(x["ok"] for x in r)
    r, s = go("500", lambda i, b: (500, {"error": "IncompleteRead(3 bytes read)"}) if i == 2 else ok(i)); assert len(s) == 6 and "返事なし" in r[1]["note"] and sum(x["ok"] for x in r) == 5
    for h in (500, 502, 503, 504): r, s = go("5xx%d" % h, lambda i, b: (h, no(227 if i % 2 else 216)[1])); assert len(s) == len({c for _, c, _ in s}) == 6 and all("返事なし" in x["note"] and x["codes"] == [] for x in r)   # 番号が付いていても、5xx は買えたか分からない
    m1 = [c.replace("60S", "1M") for c in ALL]; r, s = go("5xxname", lambda i, b: (500, no(105)[1]) if "|60S|" in b["contract"] else ok(i)); assert [c for _, c, _ in s] == ALL[:1] + m1[1:] and sum(x["ok"] for x in r) == 5   # 名前違いに 5xx で答えられても、だめになるのは最初の 1 本だけ
    r, s = go("lost1", lambda i, b: (None, {"error": "TimeoutError()"}) if i == 1 else no(105) if "|1M|" in b["contract"] else ok(i)); assert [c for _, c, _ in s] == [ALL[0], m1[1]] + ALL[1:] and sum(x["ok"] for x in r) == 5   # 正しい名前で返事だけが来なかった時も、次の通貨から元の名前に戻る
    r, s = go("429ok", lambda i, b: (429, ok(i)[1])); assert len(s) == 6 and sum(x["ok"] for x in r) == 6
    r, s = go("name", lambda i, b: no(105) if "|60S|" in b["contract"] else ok(i)); assert [c for _, c, _ in s][:4] == [ALL[0]] + [c.replace("60S", "1M") for c in ALL[:3]] and len(s) == 7 and sum(x["ok"] for x in r) == 6
    r, s = go("201", lambda i, b: no(201) if i == 1 else no(105) if "|1M|" in b["contract"] else ok(i)); assert [c for _, c, _ in s] == [ALL[0], ALL[0].replace("60S", "1M")] + ALL[1:] + [ALL[0]] and sum(x["ok"] for x in r) == 6   # 1 回だけの断りで、正しい名前を捨てない
    r, s = go("201b", lambda i, b: no(201) if i == 5 else ok(i)); assert [c for _, c, _ in s] == ALL + [ALL[4]] and sum(x["ok"] for x in r) == 6; r, s = go("105", lambda i, b: no(105)); C = __import__("collections").Counter; G = lambda s: [(b[0] - a[0]).total_seconds() for a, b in zip(s, s[1:])]
    assert set(C(c for _, c, _ in s[:18]).values()) == {2} and 24 <= len(s) <= 40 and s[-1][0] < T(2027, 1, 8, 9, 56, 15) and min(G(s)) >= 1.19 and not any(x["ok"] for x in r) and sum(x["note"] == "時間切れ" for x in r) == 6   # ずっと断られる時は、名前ごとに 2 回続けて試した後、15 秒おきに 1 回ずつ
    for sec in (15, 25, 40, 60):   # 20 秒より長く「取引できない」と言われても、済めば買える(名前が 60S でも 1M でも)
        for right in ("60S", "1M"):
            r, s = go("227_%d_%s" % (sec, right), lambda i, b: no(227) if clk0[0].t < T(2027, 1, 8, 9, 55, 8) + dt.timedelta(seconds=sec) or b["contract"].split("|")[2] in {"60S", "1M"} - {right} else ok(i)); good = [c for (_, c, _), x in zip(s, r) if x["ok"]]; assert len(good) == len(set(good)) == sum(x["ok"] for x in r) and (len(good) == 6 or sec == 60) and s[-1][0] < T(2027, 1, 8, 9, 56, 15) and min(G(s)) >= 1.19, (sec, right, len(good))
    r, s = buy(S, tmp_path, Clock(2027, 1, 9, 20, 4, 50), lambda i, b: no(227), kind="crypto", day=dt.date(2027, 1, 9)); assert 5 <= len(s) <= 10 and s[-1][0] < T(2027, 1, 9, 20, 5, 30)
    r, s = go("13", lambda i, b: no(13)); assert len(s) == 6
    r, s = go("227", lambda i, b: no(227)); assert 24 <= len(s) <= 40 and [c.split("|FD|")[0] + c.split("|")[2] for _, c, _ in s][:9] == ["USDJPY60S", "USDJPY1M", "EURJPY60S", "EURJPY1M", "GBPJPY60S", "GBPJPY1M", "USDJPY3M", "EURJPY3M", "GBPJPY3M"]   # まだ試していない名前は、すぐ試す
    r, s = go("227b", lambda i, b: no(227) if "|60S|" in b["contract"] else ok(i)); assert sum(x["ok"] for x in r) == 6 and len(s) == 7
    r, s = go("216", lambda i, b: no(216) if "|60S|" in b["contract"] else ok(i)); assert sum(x["ok"] for x in r) == 6 and len(s) == 9 and s[-1][0] < T(2027, 1, 8, 9, 55, 30)   # 名前違いが 216 で返る場合: 2 回り目はもう 1 つの名前で
    r, s = go("216b", lambda i, b: no(216) if i <= 6 else no(105) if "|1M|" in b["contract"] else ok(i)); assert sum(x["ok"] for x in r) == 6 and all("|1M|" not in c for (_, c, _), x in zip(s, r) if x["ok"])   # 名前は合っていて、一時だけ 216 の場合
    r, s = go("103", lambda i, b: ok(i) if "order_properties" in b else no(103)); assert len(s) == 7 and sum(x["ok"] for x in r) == 6 and s[1][2]["order_properties"]["expiration_time"] == "2027-01-08T00:56:09Z" and s[1][1] == ALL[0]
    r, s = go("slow", lambda i, b: ok(i), ans=5); assert len(s) >= 4 and min((b[0] - a[0]).total_seconds() for a, b in zip(s, s[1:])) >= 5.5
def test_every_mix_of_a_wrong_name_and_a_short_trouble(S, tmp_path):
    k = 0; short = []   # 名前違いの断り方が何であっても、一時の断りが済めば 6 本とも買える。同じ注文が 2 本通ることは無い
    for right in ("60S", "1M"):
        for wrong in (227, 105, 201, 103, 216):
            for code in (213, 214, 216, 224, 999, 429, "unsent", 201, 219, 227):
                for n in (1, 2, 3, 4, 6, 9) if code not in (201, 219, 227) else (1, 2, 3):
                    k += 1; d = tmp_path / str(k); d.mkdir(); home(d); good = []
                    def f(i, b):
                        du = b["contract"].split("|")[2]
                        if i <= n: return (429, {"message": "x"}) if code == 429 else (None, {"error": "URLError(gaierror(11001))"}) if code == "unsent" else no(code)
                        if du in ("60S", "1M") and du != right: return no(wrong)
                        good.append((b["contract"].split("|")[0], du)); return ok(i)
                    r, s = buy(S, d, Clock(2027, 1, 8, 9, 55, 0), f); assert len(good) == len(set(good)) <= 6 and sum(x["ok"] for x in r) == len(good), (right, wrong, code, n); short.append((right, wrong, code, n, len(good))) if len(good) < 6 else None
    assert not short, short
def test_off_file_stops_at_once(S, tmp_path):
    for k, where in enumerate(("", "o", "o/standby")):   # プログラムのフォルダーでも、記録のフォルダーでも
        d = tmp_path / str(k); d.mkdir(); home(d); S.HERE = str(d) if not where else str(tmp_path); r, s = buy(S, d, Clock(2027, 1, 8, 9, 55, 0), lambda i, b: (i == 2 and open(d / where / "Short_OFF.txt.txt", "w").close(), ok(i))[1]); assert len(s) == 2 and sum(x["note"] == "止めた" for x in r) == 4, where
def test_off_file_and_end_time_while_everything_rests(S, tmp_path):
    n = []; clk = Clock(2027, 1, 8, 9, 55, 0); real = S.stopped   # 断られ続けて、残り全部が 15 秒の間をおいている所(18 回出した後)で止める
    def look(*a):
        if len(n) == 18: open(tmp_path / "short_off.txt", "w").close()
        return real(*a)
    S.stopped = look; r, s = buy(S, tmp_path, clk, lambda i, b: (n.append(clk.t), no(227))[1]); assert len(s) == 18 and (clk.t - n[-1]).total_seconds() < 2 and sum(x["note"] == "止めた" for x in r) == 6
    S.stopped = lambda *a: False
    for sec in (40, 72, 73, 74):   # 休んでいる間に時計の差が変わっても(この PC が 2.5 秒遅れていると分かっても)、終わりの時刻は新しいほうで見る
        d = tmp_path / str(sec); d.mkdir(); home(d); nkd(d); clk = Clock(2027, 1, 8, 9, 55, 0); S.now = clk.now; q = S.Quotes("fix", S.Log(str(d / "l.jsonl"))); at = []; new = T(2027, 1, 8, 9, 55) + dt.timedelta(seconds=sec); q.clock = lambda: 0.0 if clk.t < new else -2.5; S.rest = lambda p, k, b=None, timeout=10: (at.append(clk.t), no(227))[1]
        S.buy_all("k", q, q.log, str(d / "o" / "standby"), D, sleep=clk.sleep); assert len(at) > 18 and max(at) + dt.timedelta(seconds=2.5 * (max(at) >= new)) < T(2027, 1, 8, 9, 56, 15), sec
def test_outlier_of_the_clock_is_ignored_while_buying(S, tmp_path):
    for k, x in enumerate((600.0, -600.0)):
        d = tmp_path / str(k); d.mkdir(); home(d); nkd(d); clk = Clock(2027, 1, 8, 9, 55, 0); S.now = clk.now; q = S.Quotes("fix", S.Log(str(d / "l.jsonl"))); at = []; q.clock = lambda: 0.0 if clk.t < T(2027, 1, 8, 9, 55, 20) else x; S.rest = lambda p, k, b=None, timeout=10: (at.append(clk.t), no(213))[1]
        S.buy_all("k", q, q.log, str(d / "o" / "standby"), D, sleep=clk.sleep); assert T(2027, 1, 8, 9, 56, 12) < max(at) < T(2027, 1, 8, 9, 56, 15), x
def test_opposite_leg_in_the_table_is_skipped(S, tmp_path, monkeypatch):
    m = S.live(); leg = dict(id="X", pair="EURJPY", sel="HIGH", entry="07:00", judge="06:00", next=True, stake=0, wds=[4], months=None, kind="23H", demo_only=True); monkeypatch.setattr(m, "DEMO_LEGS", m.DEMO_LEGS + [leg]); r, s = buy(S, tmp_path, Clock(2027, 1, 8, 9, 55, 0), lambda i, b: ok(i)); assert len(s) == 4 and not any("EURJPY" in c for _, c, _ in s)
    S.live = lambda: None; d = tmp_path / "x"; d.mkdir(); home(d); assert buy(S, d, Clock(2027, 1, 8, 9, 55, 0), lambda i, b: ok(i)) == ([], [])   # 脚の表が読めない → 買わない
def test_table_open_in_excel(S, tmp_path, monkeypatch):
    real = S.add_csv; monkeypatch.setattr(S, "add_csv", lambda p, h, r: (_ for _ in ()).throw(PermissionError(13, "x")) if p.endswith("trades_demo.csv") else real(p, h, r)); r, s = buy(S, tmp_path, Clock(2027, 1, 8, 9, 55, 0), lambda i, b: ok(i)); assert len(s) == 6 and len(table(tmp_path / "o" / "standby" / "short_trades_demo_b.csv")) == 6
# ---- 結果
def test_results_keep_unanswered_orders_too(S, tmp_path):
    clk = Clock(2027, 1, 8, 9, 55, 0); r, s = buy(S, tmp_path, clk, lambda i, b: (None, {"error": "TimeoutError()"}) if i == 3 else ok(i)); h = lambda i, c, st="Closed": {"trade_action_id": i, "contract": c, "status": st, "amount": 1000, "strike": 150.0, "expiration_strike": 149.99, "income": 1950, "expiration_time": "2027-01-08T00:56:09.000Z"}
    H = [h(101, ALL[0]), h(102, ALL[1], "Open"), h(103, ALL[2]), h(77, "USDJPY|FE|15M|HIGHLOW|HIGH"), h(104, ALL[3]), h(105, ALL[4]), h(106, ALL[5])]; n = []; S.rest = lambda p, k, b=None, timeout=10: (n.append(b), (200, {"data": {"results": H}}))[1]; o = str(tmp_path / "o" / "standby")
    assert S.results("k", S.Log(str(tmp_path / "l.jsonl")), o, r, sleep=clk.sleep) == (5, 1) and len(n) == 4 and clk.t >= T(2027, 1, 8, 9, 58, 40); H[1]["status"] = "Closed"; assert S.results("k", S.Log(str(tmp_path / "l.jsonl")), o, r, sleep=clk.sleep) == (1, 0); t = table(o + "/short_results_demo.csv"); assert [x["trade_action_id"] for x in t] == ["101", "103", "104", "105", "106", "102"]
def test_noon_picks_up_what_was_late(S, tmp_path):
    n = []; S.rest = lambda p, k, b=None, timeout=10: (n.append((p, b)), (200, {"data": {"results": [{"trade_action_id": 9, "contract": ALL[3], "status": "Closed", "expiration_time": "2027-01-08T00:58:12.000Z"}]}}))[1]; o = tmp_path / "o" / "standby"
    async def w(key, q, log, until, names): q.n = 1; clk.t = until
    for a, k in (((2027, 1, 6, 12, 18), 0), ((2027, 1, 8, 12, 18), 1), ((2027, 1, 11, 12, 18), 2)): clk = Clock(*a); run(S, clk, w); assert S.main(["--window", "noon"]) == 0 and len(n) == k and clk.t < T(*a[:3], 12, 25)
    assert [p for p, _ in n] == ["/history/trades"] * 2 and n[0][1] == {"reportFromTime": "2027-01-07T01:24:00Z", "reportToTime": "2027-01-08T03:24:00Z"} and [x["trade_action_id"] for x in table(o / "short_results_demo.csv")] == ["9"]
    k = [0]; S.rest = lambda *a, **q: (k.__setitem__(0, k[0] + 1), (None, {"error": "URLError(x)"}) if k[0] < 3 else (200, {"data": {"results": [{"trade_action_id": 12, "contract": ALL[0], "status": "Closed"}]}}))[1]; clk = Clock(2027, 2, 5, 12, 18); run(S, clk, w); f = S.results; S.results = lambda *a: f(*a, sleep=clk.sleep); assert S.main(["--window", "noon"]) == 0 and k[0] == 3 and table(o / "short_results_demo.csv")[-1]["trade_action_id"] == "12" and '"history_http"' in open(o / "short_demo_20270205.jsonl", encoding="utf-8").read()   # 1 回目がつながらなくても、もう 1 回きく。つながらなかったことは記録に残る
def test_results_table_saved_again_in_excel(S, tmp_path):
    p = tmp_path / "r.csv"; assert S.seen_ids(str(p)) == set()
    full = "7,USDJPY|FD|60S|HIGHLOW|LOW,1000,1.9,150.0,149.9,1900,Closed,x,2027-01-08T00:55:09.000Z,2027-01-08T00:56:09.000Z"; quoted = ",".join('"%s"' % x for x in full.split(",")); H = ",".join(S.RHDR)
    for b in (b"\xef\xbb\xbf" + (H + "\r\n" + full + "\r\n").encode(), ("メモ," + H + "\r\n" + full + "\r\n").encode("cp932"), (H + "\n" + quoted + "\n").encode(), (H + "\n" + full + "\n\x00\x00\x00").encode()): p.write_bytes(b); assert S.seen_ids(str(p)) == {"7"}, b
    for k in (1, 30, 60, len(full) - 6): p.write_text(H + "\n" + full[:k] + "\n", encoding="utf-8"); assert S.seen_ids(str(p)) == set(), k   # 書きかけで切れた行は「まだ無い」→ もう 1 回書く
    clk = Clock(2027, 1, 8, 12, 24); S.now = clk.now; o = tmp_path / "o" / "standby"; (o / "short_results_demo.csv").write_text(H + "\n" + full[:40], encoding="utf-8"); row = dict(zip(S.RHDR, full.split(","))); S.rest = lambda *a, **k: (200, {"data": {"results": [row]}}); assert S.results("k", S.Log(str(tmp_path / "l.jsonl")), str(o), [], sleep=clk.sleep)[0] == 1 and table(o / "short_results_demo.csv")[-1] == row
    for b, want in ((None, b"h,i\n1,2\n"), (b"", b"h,i\n1,2\n"), (b"h,i\n9,9\n", b"h,i\n9,9\n1,2\n"), (b"h,i\n9,", b"h,i\n9,\n1,2\n")):   # 無い・空(満杯のディスクの後)・普通・書きかけ
        p.unlink(missing_ok=True); b is None or p.write_bytes(b); S.add_csv(str(p), ["h", "i"], [[1, 2]]); assert p.read_bytes() == want, b
# ---- 読む
def test_distance_buckets_and_missing_line(S, tmp_path):
    q = S.Quotes("fix", S.Log(str(tmp_path / "l.jsonl"))); t = T(2027, 1, 8, 9, 55, 3); s = dt.timedelta(seconds=1); H, L = "USDJPY|FD|1M|SPREAD|HIGH", "USDJPY|FD|1M|SPREAD|LOW"
    q.on(frame(H, 150.000, 150.003), t); q.on(frame(H, 150.000, 150.005), t + 2 * s); q.on(frame(L, 150.000, 149.996), t + 9 * s); q.on(frame("EURUSD|FD|1M|SPREAD|LOW", 1.10000, 1.09990), t); r = {(x[2], x[3]): x for x in q.rows()}; a = r[("09:55:00", H)]; assert a[4] == 2 and a[6:9] == [0.4, 0.3, 0.5] and a[9] is None and a[11] == "2.2" and r[("09:55:10", L)][6] == 0.4 and r[("09:55:00", "EURUSD|FD|1M|SPREAD|LOW")][6] == 1.0 and "USDJPY" not in q.last and not q.ticks
    q.on(frame("USDJPY|FD|1M|HIGHLOW|LOW", 150.001, None), t + 20 * s); assert q.last["USDJPY"][0] == 150.001 and len(q.ticks) == 1 and q.noline == 0 and q.rows()[0][6] == 0   # 線の無い素の上下でも、値は残す
    q.on(frame(H, 150.000, None), t + 21 * s); q.on(frame(H, 150.0, None, barrier_strikes="[]"), t + 22 * s); assert q.noline == 2 and q.rows() == [] and not q.on({"type": "error"}) and not q.on([1]) and not q.on({"type": "update", "stream": "contract_data", "values": {}})
    F = "USDJPY|FD|5M|SPREAD|"; q.on(frame(F + "HIGH", 150.000, 150.050), t); q.on(frame(F + "LOW", 150.010, 149.950), t + s); r = {x[3]: x for x in q.rows()}; assert r[F + "LOW"][6] == 6.0 and r[F + "LOW"][9] == 5.0   # 値だけ先に動いても、間隔の半分は 5.0
def test_every_quote_is_kept_around_buying_and_judging(S, tmp_path):
    g = lambda q, h, m, x, names: [q.on(frame(n, 150, 150), T(2027, 1, 8, h, m, x)) for n in names] and len(q.fast); q = S.Quotes("crypto", S.Log(str(tmp_path / "l.jsonl")), fast=True); N = ["XBTUSD|FD|5M|HIGHLOW|LOW", "XBTUSD|FD|1M|HIGHLOW|HIGH", "XBTUSD|FD|5M|SPREAD|LOW"]
    assert [g(q, 20, m, x, N) for m, x in ((4, 49), (4, 50), (5, 39), (5, 40), (9, 49), (9, 50), (10, 44), (10, 45))] == [0, 1, 2, 2, 2, 3, 4, 4]; q = S.Quotes("fix", q.log, fast=True); assert [g(q, 9, m, x, S.NAMES["fix"]) for m, x in ((54, 29), (54, 30), (57, 19), (57, 20), (59, 27), (59, 28))] == [0, 14, 28, 31, 34, 34]
    q = S.Quotes("fix", q.log); assert g(q, 9, 55, 0, S.NAMES["fix"]) == 0 and g(S.Quotes("ldn", q.log, fast=True), 9, 55, 0, S.NAMES["ldn"]) == 0
def test_quotes_in_other_shapes(S, tmp_path):
    f = frame("USDJPY|FD|1M|HIGHLOW|LOW", 150.0, 150.0); v = f["values"]; j = json.loads
    for k, x in enumerate((v, json.dumps(v), dict(v, contract=j(v["contract"]), asset=j(v["asset"]), barrier_strikes=j(v["barrier_strikes"])), dict(v, asset=[j(v["asset"])]), dict(v, contract=json.dumps([j(v["contract"])])), [v])): q = S.Quotes("fix", S.Log(str(tmp_path / "l.jsonl"))); m = S.Minutes("wk", q.log, str(tmp_path), D); g = dict(f, values=x); assert q.on(g, T(2027, 1, 8, 9, 55)) and q.last["USDJPY"][0] == 150.0 and m.on(g, T(2027, 1, 8, 9, 55)), k
    for x in (None, "x", [], 5, {"contract": 5, "asset": "x"}, {"asset": {"rate": None}}, {"contract": json.dumps({"name": 7}), "asset": json.dumps({"rate": "1"})}): q = S.Quotes("fix", S.Log(str(tmp_path / "l.jsonl"))); m = S.Minutes("wk", q.log, str(tmp_path), D); g = dict(f, key="", values=x); assert not q.on(g) and not m.on(g) and q.on_offer(dict(g, stream="contracts")) and not q.offer
def test_clock_uses_the_quickest_frame(S, tmp_path):
    q = S.Quotes("fix", S.Log(str(tmp_path / "l.jsonl"))); clk = Clock(2027, 1, 8, 9, 55, 0); S.now = clk.now; assert q.clock() is None
    for k, late in enumerate((3.0, 1.4, 6.0, 1.3, 2.2)): t = clk.t - dt.timedelta(seconds=30 - k); q.on(frame("USDJPY|FD|1M|HIGHLOW|LOW", 150, 150, at=(t - dt.timedelta(seconds=late)).astimezone(U).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"), t)
    assert q.clock() == 1.2; clk.t += dt.timedelta(seconds=120); assert q.clock() is None   # 90 秒より古い値では決めない
def test_flush_writes_on_the_way(S, tmp_path):
    o = tmp_path / "o" / "standby"; clk = Clock(2027, 1, 8, 9, 54, 49); S.now = clk.now; q = S.Quotes("fix", S.Log(str(tmp_path / "l.jsonl")), str(o), D, fast=True); q.done = clk.t
    for k in range(60): clk.t += dt.timedelta(seconds=1); q.on(frame("USDJPY|FD|3M|SPREAD|HIGH", 150, 150.03), clk.t); q.on(frame("USDJPY|FD|1M|HIGHLOW|LOW", 150, 150), clk.t); q.flush()
    n = {k: len(table(o / f"short_{k}_demo_20270108_fix.csv")) for k in ("quotes", "ticks", "fast")}; assert n["ticks"] >= 55 and n["quotes"] >= 8 and n["fast"] >= 118; q.flush(True); assert len(table(o / "short_ticks_demo_20270108_fix.csv")) == 60 and len(table(o / "short_fast_demo_20270108_fix.csv")) == 120; z = table(o / "short_quotes_demo_20270108_fix.csv"); assert sum(int(x["n"]) for x in z) == 120 and {x["contract"] for x in z if x["dist_med"] == "3.0"} == {"USDJPY|FD|3M|SPREAD|HIGH"}
def test_offer_table(S, tmp_path, capsys):
    q = S.Quotes("fix", S.Log(str(tmp_path / "l.jsonl")))
    for n, p in (("USDJPY|FD|1M|HIGHLOW|HIGH", "1.95"), ("USDJPY|FD|1M|HIGHLOW|LOW", "1.95"), ("XBTUSD|FD|5M|HIGHLOW|HIGH", "1.8"), ("XBTUSD|FD|5M|HIGHLOW|LOW", "1.9"), ("USDJPY|FD|5M|SPREAD|LOW", "5.0"), ("USDJPY|FE|15M|HIGHLOW|LOW|2027", "1.85")): assert q.on_offer(offer(n, p))
    r = q.offer_rows(D, "09:45"); assert [x[3:8] for x in r] == [["USDJPY", "1M", "HIGHLOW", "1.95", "1.95"], ["USDJPY", "5M", "SPREAD", None, "5.0"], ["XBTUSD", "5M", "HIGHLOW", "1.8", "1.9"]] and all(len(x) == len(S.OHDR) for x in r); S.pay_table(r); o = capsys.readouterr().out; assert "1.95" in o and "1.8/1.9" in o and "スプレッド型" in o
def test_minutes_keep_what_was_on_screen(S, tmp_path):
    q = S.Minutes("wk", S.Log(str(tmp_path / "l.jsonl")), str(tmp_path), dt.date(2027, 1, 9)); t0 = T(2027, 1, 9, 8, 0); at = lambda x: t0 + dt.timedelta(seconds=x); f = lambda r, x, a="XBTUSD": q.on(frame(a + "|FD|5M|HIGHLOW|HIGH", r, r, at=(at(x) - dt.timedelta(seconds=0.6)).astimezone(U).isoformat()), at(x)); S.now = lambda: at(100)
    for x, r in ((58.0, 100), (59.6, 101), (60.4, 102), (61.9, 103), (62.1, 104), (64.9, 105), (69.0, 106), (70.5, 107), (89.0, 108), (91.0, 109), (100.0, 110)): assert f(r, x)
    assert not q.on(frame("XBTUSD|FD|5M|SPREAD|HIGH", 999, 999), at(100.1)) and not q.on(frame("XBTUSD|FE|22H|HIGHLOW|HIGH", 999, 999), at(100.2)); r = list(csv.reader(open(tmp_path / "~short_min_demo_20270109.csv", encoding="utf-8"))); assert r == [S.Minutes.MHDR, ["2027-01-08T23:01", "XBTUSD", "101", "103", "105", "106", "108", "400", "2", "0.5"]]
    [f(r, x) for x, r in ((125.0, 120), (126.0, 121), (600.0, 122), (659.0, 123), (691.0, 124))]; q.finish(); assert not os.path.exists(tmp_path / "~short_min_demo_20270109.csv"); r = table(tmp_path / "short_min_demo_20270109.csv"); assert [x["minute_utc"] for x in r] == ["2027-01-08T23:01", "2027-01-08T23:02", "2027-01-08T23:11"] and [r[1][k] for k in ("r0", "r2", "r5", "r10", "r30")] == ["", "", "120", "121", ""]   # 10 秒より長く届いていない時点は空欄、長く切れた間は書かない
    q = S.Minutes("wk", q.log, str(tmp_path), dt.date(2027, 1, 9)); [q.on(frame("ETHUSD|FD|5M|HIGHLOW|HIGH", 131, 131), at(900 + 5 * k)) for k in range(30)]; q.finish(); r = table(tmp_path / "short_min_demo_20270109.csv"); assert r[-1]["asset"] == "ETHUSD" and sum(x["asset"] == "asset" for x in r) == 0
    full = ",".join(S.Minutes.MHDR) + "\n2027-01-09T01:00,XBTUSD,1,2,3,4,5,6,7,0.1\n"; (tmp_path / "~short_min_demo_20270109_b.csv").write_text(full, encoding="utf-8"); q.finish(); assert not [x for x in os.listdir(tmp_path) if x.startswith("~")] and (tmp_path / "short_min_demo_20270109_b.csv").read_text(encoding="utf-8") == full   # 別の名前で残した分も、送ってよい名前に
def test_weekend_file_that_is_open_elsewhere(S, tmp_path, monkeypatch):
    real = S.add_csv; lock = [True]; monkeypatch.setattr(S, "add_csv", lambda p, h, r: (_ for _ in ()).throw(PermissionError(13, "x")) if lock[0] and "_b." not in p else real(p, h, r)); day = dt.date(2027, 1, 9); at = lambda k: T(2027, 1, 9, 9, 0) + dt.timedelta(seconds=5 * k)
    def some(q, a): [q.on(frame("ETHUSD|FD|5M|HIGHLOW|HIGH", 131, 131), at(k)) for k in range(a, a + 40)]
    q = S.Minutes("wk", S.Log(str(tmp_path / "l.jsonl")), str(tmp_path), day); some(q, 0); q.finish(); f = lambda: sorted(x for x in os.listdir(tmp_path) if "short_min" in x); assert f() == ["short_min_demo_20270109_b.csv"] and len(table(tmp_path / f()[0])) == 2
    lock[0] = False; q = S.Minutes("wk", q.log, str(tmp_path), day); some(q, 100); q = S.Minutes("wk", q.log, str(tmp_path), day); q.finish(); some(q, 200); q.finish(); t = table(tmp_path / "short_min_demo_20270109.csv"); assert f() == ["short_min_demo_20270109.csv", "short_min_demo_20270109_b.csv"] and [x["minute_utc"][-5:] for x in t] == ["00:09", "00:10", "00:11", "00:17", "00:18", "00:19"]   # 途中で落ちて起動し直しても、続きに足す(見出しは 1 回)
def test_weekend_file_left_by_a_power_cut(S, tmp_path):
    day = dt.date(2027, 1, 9); a, b = tmp_path / "~short_min_demo_20270109.csv", tmp_path / "short_min_demo_20270109.csv"; H = ",".join(S.Minutes.MHDR); R = [f"2027-01-09T00:0{k},XBTUSD,1,2,3,4,5,100,9,0.1" for k in range(6)]; q = S.Minutes("wk", S.Log(str(tmp_path / "l.jsonl")), str(tmp_path), day)
    a.write_bytes(b""); q.finish(); assert not a.exists() and not b.exists()   # 空の残り
    a.write_bytes((H + "\n" + R[0] + "\n" + R[1][:20]).encode()); q.finish(); a.write_text(H + "\n" + R[2] + "\n", encoding="utf-8"); q.finish(); assert [x["minute_utc"] for x in table(b) if None not in x.values()] == ["2027-01-09T00:00", "2027-01-09T00:02"] and not a.exists()   # 書きかけの行に、次の行がくっつかない
    for k, x in enumerate((b"\x00" * 60, H[:25].encode(), (H + "\n").encode()[:-1], b"\x00" * 40 + ("\n" + R[4] + "\n" + R[5]).encode(), (R[4] + "\n" + R[5] + "\n").encode(), (H + "\n" + R[4] + "\n" + R[5] + "\n").encode() + b"\x00" * 9, (H + "\n" + R[4] + "\n" + R[5] + "\n2027-01-09T00:09,XBTUSD,65").encode())):   # 見出しが無い・書きかけの残りでも、その日の後の行まで読めなくならない
        d = tmp_path / str(k); d.mkdir(); (d / a.name).write_bytes(x); z = S.Minutes("wk", q.log, str(d), day); z.finish(); z.file.add([R[0].split(","), R[1].split(",")]); z.finish(); t = table(d / b.name); assert [y["minute_utc"][-2:] for y in t] == (["04", "05"] if k >= 3 else []) + ["00", "01"] and all(len(y) == 10 and None not in y.values() for y in t) and os.listdir(d) == [b.name], k
    a.write_bytes((H + "\n" + R[3] + "\n").encode() + b"\xff\xfe\x00\x00" + b"\n" + (R[2] + "\n" + R[4] + "\n").encode()); q.finish(); assert [x["minute_utc"][-2:] for x in table(b) if None not in x.values()] == ["00", "02", "03", "04"] and not a.exists()   # 読めない文字があっても止まらず、もうある行は足さない
    d = tmp_path / "glue"; d.mkdir(); (d / a.name).write_bytes((H + "\n2027-01-09T00:07,XBTUSD,1,2,3").encode() + b"\x00" * 50 + ("7,4,5,100,9,0.1\n" + R[4] + "\n").encode()); S.Minutes("wk", q.log, str(d), day).finish(); assert [y["minute_utc"][-2:] for y in table(d / b.name)] == ["04"]   # NUL の塊の前後がくっついて、無かった値(37)の行にならない
# ---- 全体の流れ
def run(S, clk, w):
    S.now = clk.now; S.time = types.SimpleNamespace(sleep=clk.sleep); S.watch = w
async def feed(q, clk, until, names, step=1.0):
    while clk.t < until: [q.on(frame(n, 150, 150, at=(clk.t - dt.timedelta(seconds=0.1)).astimezone(U).isoformat()), clk.t) for n in names]; q.flush(); clk.t += dt.timedelta(seconds=step); await asyncio.sleep(0.0005)
def test_main_buys_only_on_the_right_days(S, tmp_path):
    B = []; S.buy_all = lambda key, q, log, out, day, kind, res: B.append((day, kind)); S.results = lambda *a: (0, 0); o = tmp_path / "o" / "standby"
    async def w(key, q, log, until, names): await feed(q, clk, until, names, 60); q.on_offer(offer("USDJPY|FD|1M|HIGHLOW|LOW", "1.9"))
    for a in ((2027, 1, 5, 9, 44), (2027, 1, 7, 9, 44), (2027, 1, 8, 9, 44), (2027, 1, 9, 9, 44), (2027, 1, 20, 9, 44), (2027, 1, 25, 9, 44), (2027, 2, 26, 9, 44)): clk = Clock(*a); run(S, clk, w); assert S.main(["--window", "fix"]) == 0
    assert B == [(D, "fix"), (dt.date(2027, 2, 26), "fix")]; f = set(os.listdir(o)); assert "short_quotes_demo_20270107_fix.csv" in f and "short_ticks_demo_20270107_fix.csv" not in f and "short_ticks_demo_20270108_fix.csv" in f and "short_payouts_demo_20270108_fix.csv" in f and "short_quotes_demo_20270109_fix.csv" not in f
    B.clear(); open(tmp_path / "o" / "short_off", "w").close(); clk = Clock(2027, 1, 15, 9, 44); run(S, clk, w); assert S.main(["--window", "fix"]) == 0 and not B; clk = Clock(2027, 1, 15, 19, 58); run(S, clk, w); assert S.main(["--window", "crypto"]) == 0 and not B; os.remove(tmp_path / "o" / "short_off")
    for a, k in (((2027, 1, 12, 12, 18), "noon"), ((2027, 1, 12, 0, 55), "ldn")): clk = Clock(*a); run(S, clk, w); assert S.main(["--window", k]) == 0 and not B
    f = set(os.listdir(o)); assert "short_ticks_demo_20270112_ldn.csv" in f and "short_ticks_demo_20270112_noon.csv" not in f   # ロンドンは 7 通貨の値を毎秒残す
    x = [l.split(",") for l in open(o / "short_ticks_demo_20270112_ldn.csv", encoding="utf-8-sig").read().splitlines()[1:]]; P = {"USDJPY", "EURJPY", "GBPJPY", "AUDJPY", "NZDJPY", "EURUSD", "AUDUSD"}; assert {r[1] for r in x} == P and len(x) == 7 * len({r[0][:19] for r in x}) == 77 and all(n.split("|")[2:] in (["1M", "HIGHLOW", "LOW"], ["5M", "HIGHLOW", "LOW"]) for n in S.NAMES["ldn"]) and len(S.NAMES["ldn"]) == 14
def test_fix_morning_from_start_to_end(S, tmp_path):
    nkd(tmp_path); clk = Clock(2027, 1, 8, 9, 53, 0); P = []; f1, f2 = S.buy_all, S.results; o = tmp_path / "o" / "standby"
    def rest(p, k, b=None, timeout=10): P.append((clk.t, p, b)); return ok(len(P)) if p == "/trading/buy" else (200, {"data": {"results": [{"trade_action_id": 100 + i, "contract": ALL[i - 1], "status": "Closed", "income": 0} for i in range(1, 7)]}})
    async def w(key, q, log, until, names): assert names == S.NAMES["fix"]; await feed(q, clk, until, names, 0.1)
    slow = lambda x: __import__("time").sleep(0.0004); run(S, clk, w); S.rest = rest; S.buy_all = lambda *a, **k: f1(*a, sleep=slow, **k); S.results = lambda *a: f2(*a, sleep=clk.sleep); assert S.main(["--window", "fix"]) == 0
    b = [x for x in P if x[1] == "/trading/buy"]; assert len(b) == 6 and b[0][0] >= T(2027, 1, 8, 9, 55, 8) and b[-1][0] < T(2027, 1, 8, 9, 55, 31); t = table(o / "short_trades_demo.csv"); assert len(t) == 6 and all(x["seen_rate"] == "150.0" and x["payout_seen"] == "2.2" and abs(float(x["clock_off_s"])) < 0.2 for x in t); assert len(table(o / "short_results_demo.csv")) == 6 and len(table(o / "short_fast_demo_20270108_fix.csv")) > 5000
def test_crypto_and_weekend(S, tmp_path):
    clk = Clock(2027, 1, 9, 19, 58); P = []; f1, f2 = S.buy_all, S.results; o = tmp_path / "o" / "standby"; C = ["XBTUSD|FD|5M|HIGHLOW|LOW", "ETHUSD|FD|5M|HIGHLOW|LOW"]
    def rest(p, k, b=None, timeout=10): P.append((clk.t, p, b)); return ok(len(P)) if p == "/trading/buy" else (200, {"data": {"results": [{"trade_action_id": 101, "contract": C[0], "status": "Closed"}, {"trade_action_id": 102, "contract": C[1], "status": "Closed"}]}})
    async def w(key, q, log, until, names): assert len(names) == 10; await feed(q, clk, until, names, 0.25)
    slow = lambda x: __import__("time").sleep(0.0004); run(S, clk, w); S.rest = rest; S.buy_all = lambda *a, **k: f1(*a, sleep=slow, **k); S.results = lambda *a: f2(*a, sleep=clk.sleep); assert S.main(["--window", "crypto"]) == 0; b = [x for x in P if x[1] == "/trading/buy"]; assert [x[2]["contract"] for x in b] == C and T(2027, 1, 9, 20, 5) <= b[0][0] <= b[1][0] < T(2027, 1, 9, 20, 5, 31) and len(table(o / "short_results_demo.csv")) == 2 and len(table(o / "short_ticks_demo_20270109_crypto.csv")) == 1800
    S.rest = lambda *a, **k: pytest.fail("注文した"); clk = Clock(2027, 1, 10, 7, 58)
    async def w2(key, q, log, until, names): assert names == ["XBTUSD|FD|5M|HIGHLOW|HIGH", "ETHUSD|FD|5M|HIGHLOW|HIGH"] and until == T(2027, 1, 11, 4, 50); [q.on(frame(names[0], 100 + k, 1), clk.t + dt.timedelta(seconds=5 * k)) for k in range(40)]; q.on_offer(offer(names[0], "1.8"))
    run(S, clk, w2); assert S.main(["--window", "wk"]) == 0 and os.path.exists(o / "short_min_demo_20270110.csv") and table(o / "short_payouts_demo_20270110_wk.csv")[0]["payout_high"] == "1.8"
    async def w3(key, q, log, until, names):   # 途中で電源が切れても、始まりの 2 分後の一覧は残る
        [q.on_offer(offer(n.rsplit("|", 1)[0] + "|" + x, "1.9")) for n in names for x in ("HIGH", "LOW")]; q.flush(); assert not os.path.exists(p); clk.t += dt.timedelta(seconds=125); q.flush(); q.flush(); assert len(table(p)) == 2; q.on_offer(offer(names[0], "1.8")); clk.t = until
    p = o / "short_payouts_demo_20270116_wk.csv"; clk = Clock(2027, 1, 16, 7, 58); run(S, clk, w3); S.main(["--window", "wk"]); assert [(x["t_jst"], x["payout_high"]) for x in table(p) if x["asset"] == "XBTUSD"] == [("08:02", "1.9"), ("04:50", "1.8")]
    clk = Clock(2027, 1, 8, 7, 58); run(S, clk, lambda *a: pytest.fail("つないだ")); assert S.main(["--window", "wk"]) == 0   # 平日は動かない
def test_check_warns_about_the_clock(S, tmp_path, capsys):
    async def w(key, q, log, until, names): q.n = 1; q.clock = lambda: X[0]; clk.t = until
    for x, warn in ((3.5, True), (-9.0, True), (2.9, False), (None, False)): X = [x]; clk = Clock(2027, 1, 5, 12, 0); run(S, clk, w); assert S.main(["--check"]) == 0 and ("ずれています" in capsys.readouterr().out) == warn
def test_exit_codes(S, tmp_path):
    S.results = lambda *a: (0, 0)
    async def w(key, q, log, until, names): q.ready, q.odd, q.n = R[:3]; R[3] and q.on_offer(offer("USDJPY|FD|1M|HIGHLOW|LOW", "1.9")); clk.t = until
    for R, a, b in (((True, 0, 0, 0), 4, 4), ((False, 0, 0, 0), 5, 5), ((True, 3, 0, 1), 8, 8), ((True, 3, 9, 1), 0, 0), ((True, 0, 0, 1), 8, 8), ((True, 0, 5, 0), 0, 0)): clk = Clock(2027, 1, 12, 12, 18); run(S, clk, w); assert (S.main(["--window", "noon"]), S.main(["--check"])) == (a, b), R
def test_installer_agrees_with_the_program(S):
    import re, to_sync
    rd = lambda f: open(os.path.join(HERE, f), "rb").read(); a, b = rd("s.ps1"), rd("to_short.ps1"); assert not a.startswith(b"\xef\xbb\xbf") and b.startswith(b"\xef\xbb\xbf"); a, b = a.decode("utf-8"), b.decode("utf-8-sig"); assert all(x.rstrip().endswith("# end") for x in (a, b, rd("to_short.py").decode("utf-8")))
    assert "@(0, 4) -notcontains $code" in a and '$cfg.role -ne "standby"' in a and '$cfg.demo_on_standby -ne $true' in a and "IgnoreNew" in a and "THEOPTION_API_KEY_REAL" not in a + b and "live_real" not in a + b
    R = re.findall(r'^    Reg "(\w+)" (.+?) "(\w+)" (\d+) "(\d{4}-\d\d-\d\d)T(\d\d):00:00"', a, re.M); assert [x[2] for x in R] == ["fix", "noon", "ldn", "crypto", "wk"]
    for name, when, win, hours, day, h in R:
        last, end = S.LAST[win], dt.datetime.combine(dt.date.fromisoformat(day), dt.time(int(h)), J); assert end == T(last.year, last.month, last.day) + dt.timedelta(hours={"ldn": 12, "wk": 6}.get(win, 24)), win   # 登録の終わりと、プログラムの終わりが同じ
        t = [dt.time.fromisoformat(x) for x in re.findall(r'"(\d\d:\d\d)"', when)]; d = dt.date(2027, 1, 9) if win == "wk" else D; w = S.window(win, dt.datetime.combine(d, t[0], J)); lead = (w[0] - dt.datetime.combine(d, t[0], J)).total_seconds(); assert 120 <= lead <= 1800 and (w[1] - w[0]).total_seconds() < int(hours) * 3600 and ("Saturday,Sunday" in when) == (win == "wk")   # 始まりの 2 分以上前に起き、上限の時間に収まる
        if win in S.PLAN: assert all(dt.datetime.combine(D, x, J) + dt.timedelta(minutes=2) <= T(2027, 1, 8, *S.PLAN[win][1]) for x in t)
    assert "if ((Get-Date) -ge [datetime]$end) { Unregister-ScheduledTask" in a and "$cnt -ne $made.Count -or $cnt -eq 0" in a and a.index("登録でつまずきました") < a.index("if ($ng) {   # 一部だけが動く形を残さない") < a.index("| Unregister-ScheduledTask -Confirm:$false -ErrorAction SilentlyContinue\n") < a.index("$left = @(") and "サインイン" in a
    assert re.search(r'-Window (\$win)', a) and all(x in b for x in ('"--window", $Window', "to_sync.py", "short_runs.csv")) and "-ne 6" in b
    for f in ("short_runs.csv", "short_trades_demo.csv", "short_results_demo.csv", "short_demo_20270108.jsonl", "short_min_demo_20270109.csv", "short_min_demo_20270109_b.csv") + tuple(f"short_{k}_demo_20270108_{w}.csv" for k in ("quotes", "ticks", "fast", "payouts") for w in S.LAST): assert to_sync.name_ok("standby/" + f)
    assert not to_sync.name_ok("standby/~short_min_demo_20270109.csv") and not to_sync.name_ok("standby/_diag/locks/short_2027-01-08_USDJPY_1M.lock")
# ---- 本物の通信路(この機械の中だけ)
def test_one_strange_message_does_not_break_the_line(S, tmp_path):
    import websockets
    con = []; G = frame("USDJPY|FD|1M|HIGHLOW|LOW", 150, 150)
    async def go():
        async def h(ws):
            con.append(1); await ws.send(json.dumps({"type": "ready"}))
            for x in ([{"type": "heartbeat"}] * 60 + [{"type": "error", "code": 9}] + [dict(G, values="x"), dict(G, values=5)] * 4 + [G, dict(G, stream="contracts", values=5), dict(G, values={"asset": 3, "contract": []}), G]): await ws.send(json.dumps(x))
            await asyncio.sleep(5)
        async with websockets.serve(h, "127.0.0.1", 0) as srv: S.WSS = "ws://127.0.0.1:%d" % srv.sockets[0].getsockname()[1]; q = S.Quotes("fix", S.Log(str(tmp_path / "l.jsonl"))); q.boom = q.on; q.on = lambda f, t=None: 1 / 0 if f["values"] == 5 else q.boom(f, t); await S.watch("k", q, q.log, S.now() + dt.timedelta(seconds=1), S.NAMES["fix"]); return q
    q = asyncio.run(go()); L = [json.loads(x) for x in open(tmp_path / "l.jsonl", encoding="utf-8")]; assert len(con) == 1 and q.n == 2 and q.odd == 9 and [x["frame"]["type"] for x in L if x["kind"] == "ws_other"] == ["heartbeat"] * 20 + ["error"] and sum(x["kind"] == "odd" for x in L) == 5 and not any(x["kind"] == "error" for x in L)
def test_watch_with_real_socket_and_reconnect(S, tmp_path):
    import websockets
    got = []; con = []
    async def go():
        async def h(ws):
            con.append(1); await ws.send(json.dumps({"type": "ready"}))
            for _ in range(15 if len(con) == 1 else 14): got.append(json.loads(await ws.recv()))
            await ws.send(json.dumps(offer("USDJPY|FD|1M|HIGHLOW|LOW", "1.95"))); await ws.send("こわれた"); await ws.send(json.dumps({"type": "error", "code": "x"})); await ws.send(json.dumps(frame("USDJPY|FD|1M|SPREAD|HIGH", 150, 150.003))); await asyncio.sleep(0.1); ws.transport.abort()
        async with websockets.serve(h, "127.0.0.1", 0) as srv: S.WSS = "ws://127.0.0.1:%d" % srv.sockets[0].getsockname()[1]; q = S.Quotes("fix", S.Log(str(tmp_path / "l.jsonl"))); await S.watch("k", q, q.log, S.now() + dt.timedelta(seconds=3.8), S.NAMES["fix"]); return q
    q = asyncio.run(go()); assert len(con) == 2 and [g["stream"] for g in got] == ["contract_data"] * 14 + ["contracts"] + ["contract_data"] * 14 and [g["contract"] for g in got[:14]] == S.NAMES["fix"] and q.n == 2 and q.ready and q.offer["USDJPY|FD|1M|HIGHLOW|LOW"][0] == "1.95" and "ws_other" in open(tmp_path / "l.jsonl", encoding="utf-8").read()
@pytest.mark.parametrize("win,ask,first", [("wk", 0, True), ("wk", 600, True), ("wk", 600, False), ("noon", 600, False)])
def test_asks_for_the_payouts_again_after_a_reconnect(S, tmp_path, win, ask, first):
    """つなぎ直した後の回線でも一覧を頼む(土日は、前に頼んでから ASK 秒たっていれば)。土日は、頼むたびに切られても(1 件も届かないうちに切られても)、つなぎ直しを繰り返さない。短い窓は、1 件も届いていなければ、つなぎ直すたびに頼む"""
    import websockets
    got = []; con = []; N = S.NAMES[win]; S.ASK = ask; again = ask == 0 or win != "wk"
    async def go():
        async def h(ws):
            con.append(1); await ws.send(json.dumps({"type": "ready"}))
            async for x in ws:
                got.append(json.loads(x))
                if got[-1]["stream"] == "contracts": first and await ws.send(json.dumps(offer(N[0], "1.9" if len(con) == 1 else "1.8"))); await asyncio.sleep(0.1); ws.transport.abort()
        async with websockets.serve(h, "127.0.0.1", 0) as srv: S.WSS = "ws://127.0.0.1:%d" % srv.sockets[0].getsockname()[1]; q = (S.Minutes if win == "wk" else S.Quotes)(win, S.Log(str(tmp_path / "l.jsonl")), str(tmp_path / "o" / "standby"), D); await S.watch("k", q, q.log, S.now() + dt.timedelta(seconds=3.8), N); return q
    q = asyncio.run(go()); assert len(con) == 2 and [g["stream"] for g in got] == ["contract_data"] * len(N) + ["contracts"] + ["contract_data"] * len(N) + ["contracts"] * again and (q.offer[N[0]][0] == ("1.8" if ask == 0 else "1.9") if first else q.offer == {})
def test_early_weekend_list_waits_for_the_whole_list(S, tmp_path):
    clk = Clock(2027, 1, 9, 8, 0, 0); S.now = clk.now; o = tmp_path / "o" / "standby"; q = S.Minutes("wk", S.Log(str(tmp_path / "l.jsonl")), str(o), dt.date(2027, 1, 9)); f = lambda: [x for x in os.listdir(o) if x.startswith("short_payouts")]; N = [f"{p}|FD|5M|HIGHLOW|{x}" for p in ("AUDJPY", "ETHUSD", "XBTUSD") for x in ("HIGH", "LOW")]
    for _ in range(30): clk.sleep(10); q.flush()   # 5 分つながらない
    q.on_offer(offer(N[0], "1.9")); q.flush(); assert f() == []   # 最初の 1 件だけの一覧は書かない
    for n in N[1:]: q.on_offer(offer(n, "1.9"))
    clk.sleep(110); q.flush(); assert f() == []; clk.sleep(11); q.flush(); q.on_offer(offer(N[-1], "1.8")); clk.sleep(300); q.flush(); assert [(r["asset"], r["payout_high"], r["payout_low"]) for r in table(o / f()[0])] == [("AUDJPY", "1.9", "1.9"), ("ETHUSD", "1.9", "1.9"), ("XBTUSD", "1.9", "1.9")]   # 書くのは 1 回だけ
    q = S.Minutes("wk", S.Log(str(tmp_path / "l.jsonl")), str(o), dt.date(2027, 1, 10)); f = lambda: [x for x in os.listdir(o) if x.startswith("short_payouts") and "20270110" in x]; q.on_offer(offer(N[0], "1.9")); clk.sleep(300); q.flush(); assert f() == []   # 一覧の途中で切れた時は、頼み直しを待つ
    for n in N[2:]: q.on_offer(offer(n, "1.9"))
    q.flush(); assert len(table(o / f()[0])) == 3; os.remove(o / f()[0]); q = S.Minutes("wk", q.log, str(o), dt.date(2027, 1, 10)); q.on_offer(offer(N[0], "1.9")); clk.sleep(770); q.flush(); assert f() == []; clk.sleep(20); q.flush(); assert len(table(o / f()[0])) == 1   # 13 分たっても無ければ、ある分だけ書く
def test_real_request_function_does_not_follow_redirects(S):
    import http.server, threading
    hit = []
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(s, *a): pass
        def do_POST(s): hit.append(s.path); s.rfile.read(int(s.headers["Content-Length"])); s.send_response(302); s.send_header("Location", "/else"); s.send_header("Content-Length", "0"); s.end_headers()
        do_GET = do_POST
    v = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=v.serve_forever, daemon=True).start(); st, r = S.live().rest("http://127.0.0.1:%d" % v.server_address[1], "/trading/buy", "k", {}, 5); v.shutdown(); assert hit == ["/trading/buy"] and (st is None or st >= 300)
