# -*- coding: utf-8 -*-
"""to_mid.py のテスト。時計・REST・配信はすべて偽物で、外へは決してつながない(接続先を最初に差し替え、名前引きも止める)。暦・機械の役割・脚の表は本物の to_live.py を使う"""
import asyncio, base64, csv, datetime as dt, importlib.util, json, os, re, socket, sys, types
import pytest
HERE = os.path.dirname(os.path.abspath(__file__)); J = dt.timezone(dt.timedelta(hours=9)); U = dt.timezone.utc; T = lambda *a: dt.datetime(*a, tzinfo=J); D = dt.date; S1 = lambda x: dt.timedelta(seconds=x)
def tok(iss): return "x." + base64.urlsafe_b64encode(json.dumps({"iss": iss}).encode()).decode().rstrip("=") + ".y"
class Clock:
    """偽の時計。fire = 進むたびに呼ばれるもの(値を届ける)"""
    def __init__(s, *a): s.t = T(*a); s.fire = lambda a, b: None
    def now(s): return s.t
    def sleep(s, x): a = s.t; s.t += dt.timedelta(seconds=max(x, 0.001)); s.fire(a, s.t)
@pytest.fixture(autouse=True)
def no_outside(monkeypatch):
    real = socket.getaddrinfo
    def g(host, *a, **k): assert str(host) in ("127.0.0.1", "localhost", "::1"), "外へつなごうとした: " + str(host); return real(host, *a, **k)
    monkeypatch.setattr(socket, "getaddrinfo", g)
def load(name): spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py")); m = importlib.util.module_from_spec(spec); sys.modules[name] = m; spec.loader.exec_module(m); return m
def home(d, role="standby", demo=True): os.makedirs(d / "o" / "standby" / "_diag" / "locks", exist_ok=True); json.dump({"role": role, "demo_on_standby": demo, "out": str(d / "o")}, open(d / "to_config.json", "w", encoding="utf-8-sig"))
@pytest.fixture
def M(tmp_path, monkeypatch):
    sys.dont_write_bytecode = True; sys.path.insert(0, HERE); import to_live
    sh = load("to_short"); m = load("to_mid"); assert m.sh is sh; sh.BASE, sh.WSS = "http://127.0.0.1:9/v1", "ws://127.0.0.1:9"; sh.HERE = m.HERE = str(tmp_path); sh.live = lambda: to_live; monkeypatch.setattr(to_live, "install_dns_fallback", lambda out: None); sh.rest = lambda *a, **k: pytest.fail("偽物を入れ忘れた: %s" % (a[:1],))
    monkeypatch.setenv("THEOPTION_API_KEY", tok("TheOptionDemo")); monkeypatch.delenv("THEOPTION_OUT", raising=False); home(tmp_path); yield m
    sys.modules.pop("to_mid", None); sys.modules.pop("to_short", None)
Z = lambda t: t.astimezone(U).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
def frame(name, rate, at, exp="", pay="1.9", status="Open", cut=None, strike=None):
    return {"type": "update", "stream": "contract_data", "key": name + "|k", "values": {"contract": json.dumps({"name": name, "status": status, "payout_multiplier": pay, "open_time": "a", "cutoff_time": cut, "expiration_time": exp}), "asset": json.dumps({"rate": str(rate), "timestamp": Z(at)}), "barrier_strikes": json.dumps([{"id": 1, "strike": str(strike if strike is not None else rate)}])}}
def offer(n, exp, p="1.9", status="Open"): return {"type": "update", "stream": "contracts", "key": n, "values": {"contract": json.dumps({"name": n, "status": status, "payout_multiplier": p, "open_time": "a", "cutoff_time": "b", "expiration_time": exp})}}
def ok(i): return 200, {"status": "success", "data": {"trade": 100 + i, "order_properties": {"strike": "1.38000"}, "trading_time": "t", "close_time": "c", "payout_multiplier": "1.9"}}
def no(c): return 200, {"status": "fail", "errors": [{"errorCode": c}]}
CAD, EUR, E5 = "USDCAD|FE|1H|HIGHLOW|LOW", "EURUSD|FE|1H|HIGHLOW|LOW", "EURUSD|FD|5M|HIGHLOW|HIGH"
def table(p): return list(csv.DictReader(open(p, encoding="utf-8"))) if os.path.exists(p) else []
def go(M, d, win, day, start, rest=lambda i, b: ok(i), off=0.0, price=lambda t: 1.38, pay="1.9", status="Open", exps=None, quiet=None, ans=0.2, leg=None, feed=True, offers=(), back=(), cut=None, stamp=None, hook=None):
    """1 日ぶんの買いを、偽の時計で動かす。clk は業者の正しい時刻、off = PC の時計の進み(秒。関数なら、正しい時刻から)。price(業者の時刻) → 値。値は 0.5 秒ごとに届き、届くまで 0.1 秒かかる。quiet(業者の時刻) が真の間は届かない。back = 線がつながり直す業者の時刻。stamp(業者の時刻) = 値に付いてくる時刻(ふつうは同じ)。hook(q, 業者の時刻) は毎回呼ぶ。戻り値 = (記録, 送った [(業者の時刻, 本文)], Book)"""
    o = d / "o" / "standby"; ahead = off if callable(off) else lambda t: off or 0; clk = Clock(*start); M.now = M.sh.now = lambda: clk.t + S1(ahead(clk.t)); M.mono = lambda: clk.t.timestamp(); q = M.Book(win, M.sh.Log(str(d / "l.jsonl")), str(o), start and D(*start[:3]), main=None); q.ready = True; leg = leg or M.leg_of(win, day); name = {"H": CAD, "A": EUR, "G": E5}[leg]; L = M.LEG[leg]
    if exps is None: exps = [Z(M.local(win, day, *L["judge"]))] if L["judge"] else ["2027-01-12T20:00:00.000Z"]
    def fire(a, b):
        k = int((a.timestamp() - 0.1) * 2) + 1
        while k / 2 + 0.1 <= b.timestamp():
            br = dt.datetime.fromtimestamp(k / 2, J); k += 1; keep = clk.t; clk.t = br + S1(0.1)
            if any(br - S1(0.5) < x <= br for x in back): q.ready = True
            hook and hook(q, br); sb = stamp(br) if stamp else br
            if feed and not (quiet and quiet(br)):
                for e in (exps(br) if callable(exps) else exps): q.on(frame(name, price(sb), sb, e, pay(br) if callable(pay) else pay, status(br) if callable(status) else status, cut and cut(br)), M.now())
            clk.t = keep
    clk.fire = fire; [q.on_offer(x) for x in offers]; sent = []
    def r(p, k, b=None, timeout=10): sent.append((clk.t, b)); clk.sleep(ans); return rest(len(sent), b)
    M.sh.rest = r; res = M.buy("k", q, q.log, str(o), win, day, leg, M.now().date(), sleep=clk.sleep); return res, sent, q
trades = lambda d: table(d / "o" / "standby" / "mid_trades_demo.csv")
# ---- どの機械・どの鍵・いつ動くか
def test_wrong_key_or_machine_does_nothing(M, tmp_path, monkeypatch):
    M.sh.watch = lambda *a, **k: pytest.fail("つないだ"); M.now = Clock(2027, 1, 13, 1, 43).now; M.time = types.SimpleNamespace(sleep=lambda x: pytest.fail("始まりを待った"))
    monkeypatch.setenv("THEOPTION_API_KEY", tok("TheOption")); assert M.main(["--window", "nyn"]) == 3; monkeypatch.setenv("THEOPTION_API_KEY", ""); assert M.main(["--window", "nyn"]) == 2; monkeypatch.setenv("THEOPTION_API_KEY", tok("TheOptionDemo"))
    for r, x in (("primary", True), ("standby", False), ("", True)): home(tmp_path, r, x); assert M.main(["--window", "nyn"]) == 6 and M.main(["--check"]) == 6
    os.remove(tmp_path / "to_config.json"); assert M.main(["--window", "l13"]) == 6; home(tmp_path); keep, M.sh.live = M.sh.live, lambda: None; assert M.main(["--window", "nyn"]) == 10; M.sh.live = keep
    M.sh, x = None, M.sh; assert M.main(["--window", "nyn"]) == 11; M.sh = x; assert not [f for f in os.listdir(tmp_path / "o" / "standby") if f.startswith("mid_")]
def test_no_host_name_of_its_own():
    s = open(os.path.join(HERE, "to_mid.py"), encoding="utf-8").read(); assert "theoption.com" not in s and "API_KEY_REAL" not in s and "https://" not in s and s.rstrip().endswith("# end")
def test_windows_follow_each_citys_summer_time(M):
    w = lambda k, *a: M.window(k, T(*a)); assert w("nyn", 2027, 1, 13, 1, 42) == (T(2027, 1, 13, 1, 44), T(2027, 1, 13, 2, 5), D(2027, 1, 12)); assert w("nyn", 2027, 3, 16, 0, 42) == (T(2027, 3, 16, 0, 44), T(2027, 3, 16, 1, 5), D(2027, 3, 15))
    assert w("nyn", 2027, 3, 13, 1, 42)[:2] == (T(2027, 3, 13, 1, 44), T(2027, 3, 13, 2, 5)); assert w("l13", 2027, 1, 12, 21, 42) == (T(2027, 1, 12, 21, 44), T(2027, 1, 12, 22, 11), D(2027, 1, 12)); assert w("l13", 2027, 3, 26, 21, 42)[0] == T(2027, 3, 26, 21, 44) and w("l13", 2027, 3, 29, 20, 42)[0] == T(2027, 3, 29, 20, 44)
    assert w("l13", 2027, 3, 16, 21, 50)[0] == T(2027, 3, 16, 21, 44)   # 米国だけ夏の 2 週間も、ロンドンは冬のまま
    assert w("nyn", 2027, 1, 13, 2, 4)[0] == T(2027, 1, 13, 1, 44) and w("nyn", 2027, 1, 13, 2, 5)[0] == T(2027, 1, 14, 1, 44); assert [w("list", 2027, 1, 12, h, m)[0] for h, m in ((23, 59), (0, 2), (0, 3), (1, 1))] == [T(2027, 1, 13, 0, 0, 20), T(2027, 1, 12, 0, 0, 20), T(2027, 1, 12, 1, 0, 20), T(2027, 1, 12, 1, 0, 20)]
    assert [M.ny_summer(D(2027, *x)) for x in ((3, 13), (3, 14), (11, 6), (11, 7))] == [False, True, True, False] and [M.ny_summer(D(2026, *x)) for x in ((3, 7), (3, 8), (10, 31), (11, 1))] == [False, True, True, False]
    try: from zoneinfo import ZoneInfo; ny, ld = ZoneInfo("America/New_York"), ZoneInfo("Europe/London")
    except Exception: return
    d = D(2026, 1, 1)
    while d < D(2030, 1, 1): assert M.local("nyn", d, 11, 55) == dt.datetime(d.year, d.month, d.day, 11, 55, tzinfo=ny) and M.local("l13", d, 12, 59) == dt.datetime(d.year, d.month, d.day, 12, 59, tzinfo=ld); d += dt.timedelta(1)
def test_which_leg_on_which_day(M):
    assert [M.leg_of("nyn", D(2027, 1, x)) for x in (11, 15, 16, 17, 28, 29)] == ["H", "H", None, None, "H", None]   # 1/29(金)= 1 月の最後の平日
    assert [M.last_weekday(D(2027, m, 3)) for m in (1, 2, 5, 12)] == [D(2027, 1, 29), D(2027, 2, 26), D(2027, 5, 31), D(2027, 12, 31)]; assert [M.leg_of("l13", D(2027, 1, x)) for x in range(11, 18)] == ["G"] * 4 + ["A", None, None]
def test_only_the_right_start_goes_on(M, capsys):
    M.sh.watch = lambda *a, **k: pytest.fail("つないだ"); M.time = types.SimpleNamespace(sleep=lambda x: pytest.fail("待った"))
    for w, a in (("nyn", (2027, 1, 13, 0, 42)), ("nyn", (2027, 1, 13, 2, 6)), ("nyn", (2027, 4, 13, 1, 42)), ("l13", (2027, 1, 13, 20, 42)), ("l13", (2027, 4, 13, 21, 42)), ("nyn", (2027, 1, 17, 1, 42)), ("nyn", (2027, 1, 18, 1, 42)), ("l13", (2027, 1, 16, 21, 42)), ("list", (2027, 1, 17, 0, 0)), ("list", (2027, 1, 18, 0, 59)), ("list", (2027, 1, 12, 23, 0))): M.now = Clock(*a).now; assert M.main(["--window", w]) == 12, (w, a)
    for w, a in (("nyn", (2027, 6, 2, 0, 43)), ("l13", (2027, 6, 1, 20, 43)), ("list", (2027, 2, 28, 0, 0))): M.now = Clock(*a).now; assert M.main(["--window", w]) == 7, (w, a)
# ---- 買う
def test_cad_is_bought_once_at_the_minute(M, tmp_path):
    for k, (day, start, hour) in enumerate(((D(2027, 1, 12), (2027, 1, 13, 1, 44), 17), (D(2027, 3, 15), (2027, 3, 16, 0, 44), 16))):
        r, s, q = go(M, tmp_path, "nyn", day, start, off=1.3 if k else -0.8); assert len(s) == 1 and r[-1]["ok"] and len(r) == 1; t, b = s[0]; at = M.local("nyn", day, 11, 55); assert S1(0.1) <= t - at <= S1(0.6)
        assert b == {"contract": CAD, "amount": 1000, "order_type": "market", "order_properties": {"expiration_time": f"{day}T{hour}:00:00.000Z"}}
    x = trades(tmp_path); assert len(x) == 2 and [y["ok"] for y in x] == ["1", "1"] and x[0]["judge_utc"] == "2027-01-12T17:00:00Z" and x[0]["day"] == "2027-01-13" and x[0]["local_day"] == "2027-01-12" and x[0]["payout_seen"] == "1.9" and x[0]["strike"] == "1.38000" and x[0]["clock_off_s"] == "-0.8" and x[1]["clock_off_s"] == "1.3"
    r, s, q = go(M, tmp_path, "nyn", D(2027, 1, 12), (2027, 1, 13, 1, 54)); assert not s and not r   # 同じ日に 2 回目が動いても買わない
def test_refusals_are_retried_until_the_limit(M, tmp_path):
    r, s, _ = go(M, tmp_path, "nyn", D(2027, 1, 12), (2027, 1, 13, 1, 54), rest=lambda i, b: no(213) if i < 4 else ok(i)); assert len(s) == 4 and r[-1]["ok"]; g = [(b[0] - a[0]).total_seconds() for a, b in zip(s, s[1:])]; assert min(g) >= 0.6 and max(g) <= 1.6; assert [x["codes"] for x in trades(tmp_path)] == ["213", "213", "213", ""]
    r, s, _ = go(M, tmp_path, "nyn", D(2027, 1, 13), (2027, 1, 14, 1, 54), rest=lambda i, b: no(213)); assert not any(x["ok"] for x in r) and s[-1][0] < M.local("nyn", D(2027, 1, 13), 11, 57, 20) and 30 <= len(s) <= 40 and r[-1]["note"] == "時間切れ"; g = [(b[0] - a[0]).total_seconds() for a, b in zip(s, s[1:])]; assert max(g[:8]) <= 1.6 and 4.9 <= min(g[10:]) and max(g[10:]) <= 5.6   # 最初の 10 回は 1.2 秒おき、その後は 5 秒おき
    for d, (c, n) in enumerate(((210, 1), (209, 1), (13, 1), (227, 5), (103, 1))): r, s, _ = go(M, tmp_path, "nyn", D(2027, 1, 14) + dt.timedelta([0, 1, 4, 5, 6][d]), (2027, 1, 15 + [0, 1, 4, 5, 6][d], 1, 54), rest=lambda i, b: no(c)); assert len(s) == n, c
def test_no_answer_is_never_sent_again(M, tmp_path):
    for d, a in enumerate(((None, {"error": "timeout('timed out')"}), (502, {}), (500, {"errors": [{"errorCode": 213}]}), (200, {}), (200, None))): r, s, _ = go(M, tmp_path, "nyn", D(2027, 1, 11 + d), (2027, 1, 12 + d, 1, 54), rest=lambda i, b: a); assert len(s) == 1 and not r[-1]["ok"] and "返事なし" in r[-1]["note"], a
    r, s, _ = go(M, tmp_path, "nyn", D(2027, 1, 18), (2027, 1, 19, 1, 54), rest=lambda i, b: (None, {"error": "URLError(gaierror(11001))"}) if i < 3 else ok(i)); assert len(s) == 3 and r[-1]["ok"]   # 業者に届いていない時だけ、出し直す
def test_unknown_number_is_treated_like_no_answer(M, tmp_path):
    """意味の分からない番号(999 など)で断られた注文は、実は買えているかもしれない。出し直さず、履歴で見る"""
    for d, c in zip((11, 12, 13), (999, 555, 201)): r, s, q = go(M, tmp_path, "nyn", D(2027, 1, d), (2027, 1, d + 1, 1, 54), rest=lambda i, b: no(c)); assert len(s) == 1 and r[-1]["note"].startswith(f"返事なし(番号 {c}") and trades(tmp_path)[-1]["codes"] == str(c)
    clk = Clock(2027, 1, 14, 2, 5); M.now = M.sh.now = clk.now; M.sh.rest = lambda p, k, b=None, timeout=10: (200, {"data": {"results": [{"trade_action_id": 7, "contract": CAD, "status": "Closed", "start_time": "2027-01-13T16:55:01Z"}]}}); assert M.results("k", q.log, str(tmp_path / "o" / "standby"), r, "nyn", D(2027, 1, 13), sleep=clk.sleep) == (1, 0)
def test_stuck_values_are_not_traded(M, tmp_path):
    """知らせは届き続けるが、値とその時刻だけが止まっている(2026-11-02 の朝に実物で起きた形)。10 秒より新しい値が無い間は、最初の 1 回も、出し直しも送らない"""
    def f(d, a, b, **k): lo, hi = M.local("nyn", D(2027, 1, d), 11, *a), M.local("nyn", D(2027, 1, d), 11, *b); return (*go(M, tmp_path, "nyn", D(2027, 1, d), (2027, 1, d + 1, 1, 50), stamp=lambda t: lo if lo < t < hi else t, **k), lo, hi)
    r, s, _, lo, hi = f(12, (54, 20), (59, 0)); assert not s and r[0]["note"].startswith("値が"); r, s, _, lo, hi = f(13, (56, 0), (59, 0), status=lambda t: "Open" if t > M.local("nyn", D(2027, 1, 13), 11, 56, 20) else "Closed"); assert not s and r[0]["note"] == "値が途切れている"   # 受付が開いても、値が古い
    r, s, _, lo, hi = f(14, (54, 20), (56, 30)); assert len(s) == 1 and hi <= s[0][0] <= hi + S1(2); r, s, _, lo, hi = f(18, (55, 5), (56, 30), rest=lambda i, b: no(213)); assert [x for x, _ in s if x < lo] and [x for x, _ in s if x > hi] and not [x for x, _ in s if lo + S1(10.6) < x < hi]
def test_values_stamped_ahead_do_not_make_it_early(M, tmp_path):
    """先の時刻の付いた値が少しだけ混じっても、注文は早くならない"""
    for d, (x, n, w) in zip((12, 13, 14, 18, 19), ((2.5, 1, 50), (5, 1, 50), (2.5, 3, 50), (2.5, 1, 2), (3600, 0.5, 60))): t0 = M.local("nyn", D(2027, 1, d), 11, 55); z = t0 - S1(w); r, s, _ = go(M, tmp_path, "nyn", D(2027, 1, d), (2027, 1, d + 1, 1, 50), stamp=lambda t: t + S1(x) if z < t <= z + S1(n) else t); assert len(s) == 1 and S1(0.1) <= s[0][0] - t0 <= S1(0.7), (x, n, w, s and s[0][0] - t0)
def test_trouble_while_resending(M, tmp_path):
    """出し直しの途中で、受付が閉じる・倍率が読めなくなる・線が切れる・PC の時計が大きくずれる"""
    at = lambda d, x: M.local("nyn", D(2027, 1, d), 11, 55) + S1(x); f = lambda d, **k: go(M, tmp_path, "nyn", D(2027, 1, d), (2027, 1, d + 1, 1, 52), **{"rest": lambda i, b: no(213), **k})
    r, s, _ = f(12, status=lambda t: "Open" if t < at(12, 3) else "Cut Off"); assert 2 <= len(s) <= 4 and r[-1]["note"] == "受付が Cut Off" and s[-1][0] < at(12, 3.5); r, s, _ = f(13, pay=lambda t: "1.9" if t < at(13, 3) else None); assert 2 <= len(s) <= 4 and "読めない" in r[-1]["note"]
    r, s, _ = f(14, status=lambda t: "Cut Off" if at(14, 3) < t < at(14, 30) else "Open", rest=lambda i, b: no(213) if i < 6 else ok(i)); assert r[-1]["ok"] and s[-1][0] > at(14, 30) and not [x for x, _ in s if at(14, 3.5) < x < at(14, 30)]
    r, s, _ = f(18, quiet=lambda t: t > at(18, 3), back=[at(18, 5)]); assert len(s) <= 5 and r[-1]["note"] == "時間切れ"; r, s, q = f(20, quiet=lambda t: at(20, 3) < t < at(20, 110) or t > at(20, 110) and t.second % 5); assert r[-1]["note"] == "時間切れ" and [x for x, _ in s if x > at(20, 110)] and q.hush == 0   # 90 秒より長く途切れて戻った直後(値がまだ 1 つ)でも、つまずかない
    r, s, _ = f(19, off=lambda t: 0 if t < at(19, 20) else -5); assert s[-1][0] < at(19, 21) and r[-1]["note"].startswith("業者の時計との差")
def test_payout_or_status_changes_while_values_are_stuck(M, tmp_path):
    """断られた後に値が止まり、戻った最初の知らせで、倍率が下がっている・受付が閉じている・倍率が読めない → 送る前に見直す"""
    at = lambda d, x: M.local("nyn", D(2027, 1, d), 11, 55) + S1(x); f = lambda d, **k: go(M, tmp_path, "nyn", D(2027, 1, d), (2027, 1, d + 1, 1, 52), rest=lambda i, b: no(213), quiet=lambda t: at(d, 1) < t < at(d, 30), **k)
    r, s, _ = f(12, pay=lambda t: "1.9" if t < at(12, 5) else "1.85"); assert s and s[-1][0] < at(12, 13) and r[-1]["note"] == "倍率が 1.85"; r, s, _ = f(13, status=lambda t: "Open" if t < at(13, 5) else "Closed"); assert s and s[-1][0] < at(13, 13) and r[-1]["note"] == "受付が Closed"
    r, s, _ = f(14, pay=lambda t: "1.9" if t < at(14, 5) or t > at(14, 40) else "1,9"); assert not [x for x, _ in s if at(14, 13) < x < at(14, 40)] and [x for x, _ in s if x > at(14, 40)] and r[-1]["note"] == "時間切れ"
def test_the_newest_message_decides(M, tmp_path):
    """値の配信が次の回(13:00 判定)へ移った後、12:00 判定の倍率が一覧でだけ 1.80 に下がる"""
    a, b = "2027-01-12T17:00:00.000Z", "2027-01-12T18:00:00.000Z"; m = T(2027, 1, 13, 1, 50); n = []; hook = lambda q, t: t > m + S1(60) and not n and (n.append(1), q.on_offer(offer(CAD, a, "1.8"))); r, s, _ = go(M, tmp_path, "nyn", D(2027, 1, 12), (2027, 1, 13, 1, 45), exps=lambda t: [a if t < m else b], hook=hook); assert not s and r[0]["note"] == "倍率が 1.8"
def test_two_notices_in_the_same_moment(M, tmp_path):
    """Windows の時計は 15 ミリ秒きざみなので、続けて届いた 2 つの知らせは同じ時刻になりうる。後から届いたほうで決める"""
    M.mono = lambda: 5.0; q = M.Book("nyn", M.sh.Log(str(tmp_path / "l.jsonl"))); q.ready = True; e, t = "2027-01-12T17:00:00.000Z", T(2027, 1, 13, 1, 50); f = lambda: M.product(q, "H", "nyn", D(2027, 1, 12), t)[5]
    q.on(frame(CAD, 1.38, t, e), t); q.on_offer(offer(CAD, e, status="Cut Off")); assert f() == "受付が Cut Off"; q.on(frame(CAD, 1.38, t, e), t); assert f() == ""
def test_product_taken_off_the_list(M, tmp_path):
    """商品が一覧から消えた知らせ(実物の形: 中身は空で、名前と判定の時刻は key にだけある。短い商品の key に時刻は無い)。消えている間は買わず、また並べば買える"""
    gone = lambda k: {"type": "update", "stream": "contracts", "command": "DELETE", "key": k, "snapshot": False, "values": {"timestamp": None, "contract": None}}; a, b, t, no_ = "2027-01-12T17:00:00.000Z", "2027-01-12T18:00:00.000Z", T(2027, 1, 13, 1, 50), "受付が なし(一覧から消えた)"
    q = M.Book("nyn", M.sh.Log(str(tmp_path / "l.jsonl"))); q.ready = True; f = lambda: M.product(q, "H", "nyn", D(2027, 1, 12), t)[5]; q.on_offer(offer(CAD, a)); q.on(frame(CAD, 1.38, t, a), t); assert f() == ""; q.on_offer(gone(CAD + "|2027_01_12_18_00_00")); assert f() == ""   # 次の回が消えただけ
    for k in ("", None, 5, "a|b", CAD + "|x"): assert q.on_offer(gone(k))
    assert f() == ""; q.on_offer(gone(CAD + "|2027_01_12_17_00_00")); assert f() == no_ and q.change[-1][1:5] == [CAD, a, "1.9", "なし(一覧から消えた)"]; q.on_offer(offer(CAD, a)); assert f() == ""
    g = lambda: M.product(q, "G", "l13", D(2027, 1, 12), t)[5]; q.on_offer(offer(E5, "2027-01-12T20:00:00.000Z")); q.on(frame(E5, 1.1, t, "2027-01-12T12:59:30Z"), t); assert g() == ""; q.on_offer(gone(E5)); assert g() == no_; q.on(frame(E5, 1.1, t, "2027-01-12T12:59:31Z"), t); assert g() == ""
    n = []; hook = lambda q, x: x > T(2027, 1, 13, 1, 52) and not n and (n.append(1), q.on_offer(gone(CAD + "|2027_01_12_17_00_00"))); r, s, _ = go(M, tmp_path, "nyn", D(2027, 1, 12), (2027, 1, 13, 1, 45), exps=[b], offers=[offer(CAD, a)], hook=hook); assert not s and r[0]["note"] == no_
def test_gone_is_remembered_over_a_cut(M, tmp_path):
    """商品が一覧から消えた後に線が切れて戻っても、消えたことは忘れない(= 業者の側の理由)。切れる前の一覧のほかの中身は使わない。また並べば買える"""
    gone = lambda k: {"type": "update", "stream": "contracts", "command": "DELETE", "key": k, "snapshot": False, "values": {"timestamp": None, "contract": None}}; a, t, no_ = "2027-01-12T17:00:00.000Z", T(2027, 1, 13, 1, 50), "受付が なし(一覧から消えた)"
    q = M.Book("nyn", M.sh.Log(str(tmp_path / "l.jsonl"))); q.ready = True; f = lambda: M.product(q, "H", "nyn", D(2027, 1, 12), t)[5]; q.on_offer(offer(CAD, a)); assert f() == ""; q.ready = True; assert f().startswith("つなぎ直した後")
    q.on_offer(gone(CAD + "|2027_01_12_17_00_00")); assert f() == no_; q.ready = True; assert f() == no_; q.on(frame(CAD, 1.38, t, a), t); assert f() == ""
    for d, back, buys in ((12, 0, 0), (13, 15, 1)):   # 5 分前に消え、値も止まり、2 分前につなぎ直す。2 回目は、買う時刻の 15 秒後にまた並ぶ
        t0 = M.local("nyn", D(2027, 1, d), 11, 55); z = t0 + S1(back) if back else t0 + S1(9999); n = []; hook = lambda q, x: x > t0 - S1(300) and not n and (n.append(1), q.on_offer(gone(CAD + f"|2027_01_{d}_17_00_00")))
        r, s, _ = go(M, tmp_path, "nyn", D(2027, 1, d), (2027, 1, d + 1, 1, 46), offers=[offer(CAD, f"2027-01-{d}T17:00:00.000Z")], hook=hook, quiet=lambda x: t0 - S1(300) < x < z, back=[t0 - S1(120)]); assert len(s) == buys and len(r) == 1 and (r[0]["ok"] if buys else r[0]["note"] == no_), (d, r, len(s))
def test_clock_is_looked_at_before_the_product(M, tmp_path):
    """受付が開くのを待つ間に、PC の時計が 3 秒より大きくずれた日は、業者の側の理由にしない"""
    for d, x in ((12, -5), (13, 3.4), (14, 60), (18, -60)): t0 = M.local("nyn", D(2027, 1, d), 11, 55); r, s, _ = go(M, tmp_path, "nyn", D(2027, 1, d), (2027, 1, d + 1, 1, 52), status="Cut Off", off=lambda t: 0 if t < t0 + S1(20) else x); assert not s and len(r) == 1 and re.match(rf"業者の時計との差が {x}(\.\d+)? 秒", r[0]["note"]), (x, r[0]["note"])
    t0 = M.local("nyn", D(2027, 1, 19), 11, 55); r, s, _ = go(M, tmp_path, "nyn", D(2027, 1, 19), (2027, 1, 20, 1, 52), rest=lambda i, b: no(213), off=lambda t: 0 if t < t0 + S1(5) else 60); assert 4 <= len(s) <= 6 and s[-1][0] < t0 + S1(6) and r[-1]["note"].startswith("業者の時計との差が 6")
def test_values_an_hour_old_all_day(M, tmp_path):
    """値は動いているが、付いている時刻がいつも 1 時間古い(2026-11-02 の朝に近い形)。窓が閉じる前に、理由を残して終わる"""
    for d, (x, w) in zip((12, 13, 14), ((3600, "業者の時計との差が 3600"), (45, "業者の時計との差が 45"), (-3600, "業者の時計との差が -3600"))): r, s, _ = go(M, tmp_path, "nyn", D(2027, 1, d), (2027, 1, d + 1, 1, 52), stamp=lambda t: t - S1(x)); assert not s and len(r) == 1 and r[0]["note"].startswith(w) and M.now() < M.local("nyn", D(2027, 1, d), 12, 2, 25), (x, r[0]["note"], M.now())
def test_clock_far_ahead_until_just_before_the_time(M, tmp_path):
    """PC の時計が何分も進んでいて、買う時刻の直前に直された日は、あきらめずに買う"""
    for win, d, x in (("nyn", D(2027, 1, 19), 250), ("l13", D(2027, 1, 22), 250), ("l13", D(2027, 1, 18), 100)):
        L = M.LEG[M.leg_of(win, d)]; t0 = M.local(win, d, *L["at"]); z = t0 - S1(300); r, s, _ = go(M, tmp_path, win, d, (z.year, z.month, z.day, z.hour, z.minute, z.second), off=lambda t: x if t < t0 - S1(5) else 0, price=lambda t: 1.10 if t < t0 - S1(60) else 1.09); assert len(s) == 1 and r[0]["ok"] and S1(0) <= s[0][0] - t0 <= S1(5), (win, d, r, s and s[0][0] - t0)
def test_one_more_look_after_the_mark(M, tmp_path):
    """印のファイルを作るのに手間取った間に、倍率が下がった・止めるファイルが置かれた → 送らない"""
    real, box = M.take, {}; a = "2027-01-12T17:00:00.000Z"; M.take = lambda *x: (box["q"].on(frame(CAD, 1.38, M.now(), a, "1.85"), M.now()), real(*x))[1]; hook = lambda q, t: box.update(q=q)
    r, s, _ = go(M, tmp_path, "nyn", D(2027, 1, 12), (2027, 1, 13, 1, 54), hook=hook); assert not s and [x["note"] for x in r] == ["倍率が 1.85"] and os.path.exists(M.mark(str(tmp_path / "o" / "standby"), D(2027, 1, 12), "H"))
    M.take = lambda *x: (open(tmp_path / "mid_off.txt", "w").close(), real(*x))[1]; r, s, _ = go(M, tmp_path, "nyn", D(2027, 1, 13), (2027, 1, 14, 1, 54)); assert not s and [x["note"] for x in r] == ["off のファイルがある"]
def test_success_without_a_number(M, tmp_path):
    """成功の返事に取引の番号が無い。買えているはずなので出し直さず、履歴で見つける"""
    for d, x in ((11, {}), (12, {"order_properties": {"strike": "1.38"}, "trade": None})): r, s, q = go(M, tmp_path, "nyn", D(2027, 1, d), (2027, 1, d + 1, 1, 54), rest=lambda i, b: (200, {"status": "success", "data": x})); assert len(s) == 1 and not r[-1]["ok"] and r[-1]["note"].startswith("返事なし(成功の返事に") and trades(tmp_path)[-1]["trade_id"] == ""
    clk = Clock(2027, 1, 13, 2, 5); M.now = M.sh.now = clk.now; M.sh.rest = lambda p, k, b=None, timeout=10: (200, {"data": {"results": [{"trade_action_id": 8, "contract": CAD, "status": "Closed", "start_time": "2027-01-12T16:55:01Z"}]}}); assert M.results("k", q.log, str(tmp_path / "o" / "standby"), r, "nyn", D(2027, 1, 12), sleep=clk.sleep) == (1, 0)
def test_numbers_that_are_not_numbers(M, tmp_path):
    f = lambda d, **k: go(M, tmp_path, "nyn", D(2027, 1, d), (2027, 1, d + 1, 1, 54), **k); r, s, _ = f(12, pay="NaN"); assert not s and "読めない" in r[0]["note"]; r, s, q = f(13, price=lambda t: float("nan") if t.second % 2 else 1.38); assert len(s) == 1 and all(x[1] == 1.38 for x in q.hist["USDCAD"])
    r, s, _ = f(14, rest=lambda i, b: (200, {"status": "success", "data": {"trade": 9, "order_properties": json.dumps({"strike": "1.381"})}})); assert r[-1]["ok"] and trades(tmp_path)[-1]["strike"] == "1.381"; r, s, _ = f(18, rest=lambda i, b: (200, {"status": "success", "data": {"trade": 9, "order_properties": [1]}})); assert r[-1]["ok"] and trades(tmp_path)[-1]["trade_id"] == "9"
def test_power_cut_after_sending(M, tmp_path):
    """注文を送った後、行を書く前に止まった。次に動いた時、履歴に取引があれば、注文の表に行を足す。無ければ何も足さない"""
    o = tmp_path / "o" / "standby"; d = D(2027, 1, 12); boom = lambda i, b: (_ for _ in ()).throw(RuntimeError("電源が切れた")); log = M.sh.Log(str(tmp_path / "l.jsonl")); H = lambda i, t: {"trade_action_id": i, "contract": CAD, "status": "Closed", "start_time": t, "expiration_time": "2027-01-12T17:00:00.000Z"}
    for x in (d, D(2027, 1, 13)):
        with pytest.raises(RuntimeError): go(M, tmp_path, "nyn", x, (2027, 1, x.day + 1, 1, 54), rest=boom)
    assert not trades(tmp_path); r, s, _ = go(M, tmp_path, "nyn", d, (2027, 1, 13, 1, 54)); assert not s and not r; clk = Clock(2027, 1, 14, 2, 5); M.now = M.sh.now = clk.now; M.sh.rest = lambda p, k, b=None, timeout=10: (200, {"data": {"results": [H(31, "2027-01-12T16:55:01.500Z"), H(32, "2027-01-12T16:59:30Z")]}})
    assert M.results("k", log, str(o), [], "nyn", D(2027, 1, 13), sleep=clk.sleep) == (1, 0); x = trades(tmp_path); assert len(x) == 1 and (x[0]["leg"], x[0]["local_day"], x[0]["day"], x[0]["ok"], x[0]["send_jst"]) == ("H", "2027-01-12", "2027-01-13", "0", "01:55:01.500") and x[0]["note"].startswith("返事なし(注文の表に無い取引が"); assert [y["trade_action_id"] for y in table(o / "mid_results_demo.csv")] == ["31"]
    assert M.results("k", log, str(o), [], "nyn", D(2027, 1, 13), sleep=clk.sleep) == (0, 0) and len(trades(tmp_path)) == 1
def test_stopped_between_two_tries(M, tmp_path):
    """断られて出し直している途中で止まった。表には断りの行だけが残るが、最後の 1 回が買えていれば、次の回が履歴で見つけて行を足す。全部断られただけの日には、何も足さない"""
    o = tmp_path / "o" / "standby"; n = []; log = M.sh.Log(str(tmp_path / "l.jsonl")); H = lambda i, t: {"trade_action_id": i, "contract": CAD, "status": "Closed", "start_time": t, "expiration_time": "2027-01-12T17:00:00.000Z"}
    def cut(i, b):
        if i < 3: return no(213)
        raise RuntimeError("電源が切れた")
    with pytest.raises(RuntimeError): go(M, tmp_path, "nyn", D(2027, 1, 12), (2027, 1, 13, 1, 54), rest=cut)
    go(M, tmp_path, "nyn", D(2027, 1, 13), (2027, 1, 14, 1, 54), rest=lambda i, b: no(210)); assert [x["codes"] for x in trades(tmp_path)] == ["213", "213", "210"]; clk = Clock(2027, 1, 14, 2, 5); M.now = M.sh.now = clk.now; M.sh.rest = lambda p, k, b=None, timeout=10: n.append(1) or (200, {"data": {"results": [H(41, "2027-01-12T16:55:03Z")]}})
    assert M.results("k", log, str(o), [], "nyn", D(2027, 1, 13), sleep=clk.sleep) == (1, 0) and len(n) == 1; x = trades(tmp_path); assert len(x) == 4 and x[-1]["local_day"] == "2027-01-12" and x[-1]["note"].startswith("返事なし(注文の表に無い") and M.results("k", log, str(o), [], "nyn", D(2027, 1, 13), sleep=clk.sleep) == (0, 0) and len(trades(tmp_path)) == 4
def test_tables_locked_while_buying(M, tmp_path):
    """注文の表も控えも書けない間に買えた。判定の後に書けるようになっていれば、履歴から行を足す。結果の表に先に書けていた時も同じ"""
    o = tmp_path / "o" / "standby"; real = M.sh.add_csv; H = lambda i, d: {"trade_action_id": i, "contract": CAD, "status": "Closed", "start_time": f"2027-01-{d}T16:55:01Z", "expiration_time": f"2027-01-{d}T17:00:00.000Z"}
    def add(p, h, rows):
        if "mid_trades_demo" in p: raise PermissionError(13, "Permission denied")
        return real(p, h, rows)
    for d, again in ((12, False), (13, True)):
        M.sh.add_csv = add; r, s, q = go(M, tmp_path, "nyn", D(2027, 1, d), (2027, 1, d + 1, 1, 54), rest=lambda i, b: ok(d)); assert r[-1]["ok"] and len(trades(tmp_path)) == d - 12; clk = Clock(2027, 1, d + 1, 2, 5); M.now = M.sh.now = clk.now; M.sh.rest = lambda p, k, b=None, timeout=10: (200, {"data": {"results": [H(100 + d, d)]}})
        if again: assert M.results("k", q.log, str(o), r, "nyn", D(2027, 1, d), sleep=clk.sleep) == (1, 0) and len(trades(tmp_path)) == 1
        M.sh.add_csv = real; assert M.results("k", q.log, str(o), [] if again else r, "nyn", D(2027, 1, d), sleep=clk.sleep)[1] == 0; x = trades(tmp_path); assert len(x) == d - 11 and x[-1]["local_day"] == f"2027-01-{d}" and x[-1]["note"].startswith("返事なし(注文の表に無い")
    assert [x["trade_action_id"] for x in table(o / "mid_results_demo.csv")] == ["112", "113"]
def test_history_that_fails_with_http_200(M, tmp_path):
    """履歴の答えが http 200 でも、中身が失敗なら、読めなかったのと同じ。決まりの回数だけ聞き、記録に残す"""
    o = tmp_path / "o" / "standby"; r, s, q = go(M, tmp_path, "nyn", D(2027, 1, 12), (2027, 1, 13, 1, 54), rest=lambda i, b: (502, {}))
    for k, bad in enumerate(({"status": "fail", "errors": [{"errorCode": 1}], "data": None}, None, [], {"data": {"results": "x"}}), 1): n = []; clk = Clock(2027, 1, 13, 2, 5); M.now = M.sh.now = clk.now; M.sh.rest = lambda p, kk, b=None, timeout=10: n.append(1) or (200, bad); assert M.results("k", q.log, str(o), r, "nyn", D(2027, 1, 12), sleep=clk.sleep) == (0, 0) and len(n) == 4 and sum('"history_http"' in x for x in open(tmp_path / "l.jsonl", encoding="utf-8")) == 4 * k, bad
def test_thursday_evening_is_still_found_on_monday(M, tmp_path):
    t0 = M.local("l13", D(2027, 1, 14), 12, 59); go(M, tmp_path, "l13", D(2027, 1, 14), (2027, 1, 14, 21, 44), price=lambda t: 1.06 if t < t0 - S1(200) else 1.0599, rest=lambda i, b: (502, {})); clk = Clock(2027, 1, 18, 22, 12); M.now = M.sh.now = clk.now; x = {"trade_action_id": 8, "contract": "EURUSD|FD|300S|HIGHLOW|HIGH", "status": "Closed", "start_time": "2027-01-14T12:59:01Z", "expiration_time": "2027-01-14T13:04:01Z"}
    M.sh.rest = lambda p, k, b=None, timeout=10: (200, {"data": {"results": [x] if M.when(x["start_time"]) >= M.when(b["reportFromTime"]) else []}}); assert M.results("k", M.sh.Log(str(tmp_path / "l.jsonl")), str(tmp_path / "o" / "standby"), [], "l13", D(2027, 1, 18), sleep=clk.sleep) == (1, 0)
FULL = {"type": "snapshot_complete", "stream": "contracts"}
def test_missing_or_closed_product_is_the_brokers_side(M, tmp_path):
    """商品が並んでいない・受付が閉じている日は、値が 1 件も来なくても、業者の側の理由で残す。一覧が途中まで・線が切れた後・値だけが来ない・時計がずれている日は、こちらの側のまま"""
    e = lambda d: f"2027-01-{d}T17:00:00.000Z"; at = lambda d, x: M.local("nyn", D(2027, 1, d), 11, 55) + S1(x); NO, GONE = "値が届かず、業者の時計との差が分からない", "判定の時刻が合う商品が無い"
    def f(d, **k): r, s, _ = go(M, tmp_path, "nyn", D(2027, 1, d), (2027, 1, d + 1, 1, 54), **k); assert not s and len(r) == 1; return r[0]["note"]
    once = lambda d, **k: (lambda n: lambda q, t: n or (n.append(1), q.on(frame(CAD, 1.38, T(2027, 1, 9, 6, 59), e(d), **k))))([])   # 休みの日に 1 件だけ来る、古い値
    assert f(12, feed=False, offers=[offer(EUR, e(12)), FULL]) == GONE and f(13, feed=False, offers=[offer(CAD, e(13), status="Unknown"), FULL]) == "受付が Unknown" and f(14, feed=False, hook=once(14, status="Unknown")) == "受付が Unknown" and f(18, feed=False, hook=once(18, pay="1.85")) == "倍率が 1.85" and f(19, feed=False, offers=[FULL]) == GONE
    assert f(20, feed=False, offers=[offer(EUR, e(20))]) == NO and f(21, feed=False, offers=[offer(EUR, e(21)), FULL], back=[at(21, -5)]) == NO and f(25, feed=False, offers=[offer(CAD, e(25)), FULL]) == NO and f(26, feed=False) == NO
    assert f(27, feed=False, offers=[offer(EUR, e(27)), FULL], back=[at(27, 60)]) == GONE   # 無いと分かった後に線が切れても、その理由のまま
    n = []; assert f(28, feed=False, offers=[offer(CAD, e(28), status="Cut Off"), FULL], hook=lambda q, t: t > at(28, 60) and not n and (n.append(1), q.on_offer(offer(CAD, e(28))))) == NO   # 途中で開いたのに、値が来ない
    assert f(11, off=4.0, status="Unknown").startswith("業者の時計との差")
    x = [y for y in trades(tmp_path) if y["local_day"] == "2027-01-13"][0]; assert (x["status_seen"], x["payout_seen"], x["try"], x["send_jst"]) == ("Unknown", "1.9", "0", "")
def test_reason_seen_before_a_cut_is_kept(M, tmp_path):
    """閉じているのを待つ間に線が切れて、時間までに戻らない。断られた後に閉じて、値も止まる"""
    at = lambda d, x: M.local("nyn", D(2027, 1, d), 11, 55) + S1(x); f = lambda d, **k: go(M, tmp_path, "nyn", D(2027, 1, d), (2027, 1, d + 1, 1, 54), **k)
    for d, k, w in ((12, dict(status="Cut Off"), "受付が Cut Off"), (13, dict(pay=None), "倍率が読めない(None)"), (14, dict(cut=lambda t: "2027-01-14T16:54:00Z"), "締め切りの後"), (18, dict(exps=["2027-01-18T18:00:00.000Z"]), "判定の時刻が合う商品が無い")): r, s, q = f(d, quiet=lambda t: t > at(d, 60), back=[at(d, 75)], **k); assert q.cuts == 1 and not s and [x["note"] for x in r] == [w]
    r, s, q = f(25, offers=[offer(CAD, "2027-01-25T17:00:00.000Z", status="Cut Off"), FULL], quiet=lambda t: t < at(25, 20), back=[at(25, 10)], exps=["2027-01-25T18:00:00.000Z"]); assert not s and [x["note"] for x in r] == ["受付が Cut Off"]   # 閉じていると分かった後に切れて、戻った後は、別の判定時刻の商品だけが届く
    r, s, _ = f(19, status=lambda t: "Open" if t < at(19, 3) else "Cut Off", quiet=lambda t: t > at(19, 4), rest=lambda i, b: no(213)); assert 2 <= len(s) <= 5 and r[-1]["note"] == "受付が Cut Off"
    r, s, _ = f(20, status=lambda t: "Cut Off" if t < at(20, 5) else "Open", quiet=lambda t: t > at(20, 9), rest=lambda i, b: no(213)); assert s and r[-1]["note"] == "時間切れ"   # 開いて 1 度は送れた。その後は値が来ないだけ = 断られた日
def test_euro_up_on_a_closed_day(M, tmp_path):
    """G は、比べる値が無ければ、受付が閉じていても「条件が分からない日」。条件に合う日に閉じれば、業者の側の理由"""
    f = lambda d, **k: go(M, tmp_path, "l13", D(2027, 1, d), (2027, 1, d, 21, 44), **k); t0 = lambda d: M.local("l13", D(2027, 1, d), 12, 59); r, s, _ = f(12, feed=False, offers=[offer(E5, "", status="Unknown"), FULL]); assert not s and r[0]["note"] == "比べる値が無い" and trades(tmp_path)[-1]["status_seen"] == "Unknown"
    for d, lo, w in ((13, 1.0599, "受付が Suspended"), (14, 1.0601, "条件に合わない日(直前に下げていない)")): r, s, _ = f(d, price=lambda t: 1.06 if t < t0(d) - S1(200) else lo, status=lambda t: "Open" if t < t0(d) - S1(1) else "Suspended", quiet=lambda t: t > t0(d)); assert not s and [x["note"] for x in r] == [w]
def test_off_file_comes_before_the_payout(M, tmp_path):
    """止めている間は、倍率が低くても、商品が無くても、止めた日として残す(良い日だけが数えられない、という偏りを作らない)"""
    p = tmp_path / "mid_off.txt"; p.write_text(""); f = lambda d, **k: go(M, tmp_path, "nyn", D(2027, 1, d), (2027, 1, d + 1, 1, 54), **k); assert [f(d, **k)[0][-1]["note"] for d, k in ((12, {}), (13, dict(pay="1.85")), (14, dict(status="Closed")), (18, dict(feed=False, offers=[FULL])))] == ["off のファイルがある"] * 4; os.remove(p)
    t0 = M.local("nyn", D(2027, 1, 19), 11, 55); r, s, _ = f(19, rest=lambda i, b: no(213), pay=lambda t: "1.9" if t < t0 + S1(5) else "1.85", hook=lambda q, t: t >= t0 + S1(5) and p.write_text("")); assert s and r[-1]["note"] == "off のファイルがある"
def test_low_payout_or_missing_product(M, tmp_path):
    f = lambda d, **k: go(M, tmp_path, "nyn", D(2027, 1, d), (2027, 1, d + 1, 1, 54), **k); r, s, _ = f(11, pay="1.85"); assert not s and "倍率が 1.85" in r[0]["note"]; r, s, _ = f(12, exps=["2027-01-12T18:00:00.000Z"]); assert not s and "判定の時刻" in r[0]["note"]; r, s, _ = f(13, status="Closed"); assert not s and "受付" in r[0]["note"]
    lim = M.local("nyn", D(2027, 1, 14), 11, 56); r, s, _ = f(14, status=lambda t: "Open" if t >= lim else "Suspended"); assert len(s) == 1 and lim <= s[0][0] <= lim + S1(2)   # 受付が開くまで待つ
    r, s, _ = f(15, pay=lambda t: "1.9" if t < M.local("nyn", D(2027, 1, 15), 11, 55, 3) else "1.8", rest=lambda i, b: no(213)); assert 1 <= len(s) <= 5 and "倍率が 1.8" in r[-1]["note"]   # 出し直す間に下がったら止める
    r, s, _ = f(18, pay=None); assert not s and "読めない" in r[0]["note"]; r, s, _ = f(19, exps=[], offers=[offer(CAD, "2027-01-19T17:00:00.000Z")], feed=True); assert not s   # 値が届かなければ、時計も分からないので買わない
    assert [x["local_day"][-2:] for x in trades(tmp_path) if x["try"] == "0"] == ["11", "12", "13", "18", "19"]   # 1 回も出さなかった日も、理由が 1 行残る
def test_clock_and_late_start(M, tmp_path):
    f = lambda d, *a, **k: go(M, tmp_path, "nyn", D(2027, 1, d), (2027, 1, d + 1) + a, **k); r, s, _ = f(11, 1, 54, off=4.0); assert not s and "3" not in r[0]["note"][:3] and "時計" in r[0]["note"]; r, s, _ = f(12, 1, 54, feed=False); assert not s and "値が届かず" in r[0]["note"]
    r, s, _ = f(13, 1, 56, 30); assert len(s) == 1 and s[0][0] - T(2027, 1, 14, 1, 56, 30) >= S1(2)   # 遅れて動いても、値を 2 秒見てから買う
    r, s, _ = f(14, 1, 57, 30); assert not s and [x["note"] for x in r] == ["時間を過ぎている"]; n = len(trades(tmp_path)); r, s, _ = f(13, 1, 59, 0); assert not s and not r and len(trades(tmp_path)) == n   # もう買った日に、遅れて 2 回目が動いても、行は増えない
    lim = M.local("nyn", D(2027, 1, 15), 11, 56, 30); r, s, _ = f(15, 1, 54, quiet=lambda t: M.local("nyn", D(2027, 1, 15), 11, 53, 0) < t < lim); assert len(s) == 1 and s[0][0] >= lim   # 切れていたら、値が戻るまで待つ
    t55 = M.local("nyn", D(2027, 1, 18), 11, 55); r, s, _ = f(18, 1, 54, quiet=lambda t: t55 - S1(20) < t < t55 + S1(40)); assert len(s) == 1 and t55 + S1(40) <= s[0][0] <= t55 + S1(43); r, s, _ = f(19, 1, 54, quiet=lambda t: t > M.local("nyn", D(2027, 1, 19), 11, 54, 40)); assert not s and "値が届かず" in r[0]["note"]   # 20 秒前に途切れた時も同じ。戻らなければ買わない
def days_from(d):
    while True:
        if d.weekday() < 5 and d.month == (d + dt.timedelta(8)).month: yield d
        d += dt.timedelta(1)
def test_pc_clock_corrected_around_the_minute(M, tmp_path):
    """PC の時計が、買う時刻の前後で急に(または、ゆっくり)直されても、早く出さない・2 本出さない"""
    it = days_from(D(2027, 1, 12)); at = lambda d: M.local("nyn", d, 11, 55)
    for a, b in ((-2.5, 0), (-1.5, 0), (-0.9, 0), (2.5, 0), (5.0, 0), (0, 2.5), (0, -2.5)):
        for x in (80, 30, 10, 3.5, 2, 0.5, -0.2):
            d = next(it); t0 = at(d); z = (t0 - S1(100)); r, s, _ = go(M, tmp_path, "nyn", d, (z.year, z.month, z.day, z.hour, z.minute, z.second), off=lambda t: a if t < t0 - S1(x) else b); assert len(s) == 1 and S1(0) <= s[0][0] - t0 <= S1(4.6), (a, b, x, s and s[0][0] - t0)
    for v in (-0.9, 0.9): d = next(it); t0 = at(d); z = t0 - S1(100); r, s, _ = go(M, tmp_path, "nyn", d, (z.year, z.month, z.day, z.hour, z.minute, z.second), off=lambda t: v * max(0, min(1, (t0 + S1(5) - t).total_seconds() / 60))); assert len(s) == 1 and S1(0) <= s[0][0] - t0 <= S1(1.2)   # 1 分かけて、少しずつ直される
def test_euro_up_looks_at_the_last_second(M, tmp_path):
    """12:58:58 に下げが終わる日(買わない日)に、時計が直されても、終わる前の値で買わない。値がまばらな時も、12:59:00 までの最後の値で決める"""
    px = lambda t: 1.0599 if M.local("l13", t.date(), 12, 57) < t < M.local("l13", t.date(), 12, 58, 58) else 1.06
    for d, off in zip((D(2027, 1, 12), D(2027, 1, 13), D(2027, 1, 14)), (0, lambda t: -2.5 if t < M.local("l13", t.date(), 12, 58, 55) else 0, lambda t: -2.5 if t < M.local("l13", t.date(), 12, 58, 57) else 0)): r, s, _ = go(M, tmp_path, "l13", d, (2027, 1, d.day, 21, 44), price=px, off=off); assert not s and "条件に合わない" in r[0]["note"], d
    d = D(2027, 1, 18); t0 = M.local("l13", d, 12, 59); r, s, _ = go(M, tmp_path, "l13", d, (2027, 1, 18, 21, 44), price=lambda t: 1.0599 if t > t0 - S1(200) else 1.06, quiet=lambda t: t0 - S1(1) < t < t0 + S1(8)); assert len(s) == 1 and S1(2.9) <= s[0][0] - t0 <= S1(3.3) and "12:59=1.0599" in trades(tmp_path)[-1]["cond"]   # 新しい値がしばらく届かない時は、3 秒待って、手元の最後の値で決める
    e = lambda t: 1.0605 if t < M.local("l13", t.date(), 12, 50) else 1.06; f = lambda t: M.local("l13", t.date(), 12, 44, 30) < t < M.local("l13", t.date(), 12, 45, 10); r, s, _ = go(M, tmp_path, "l13", D(2027, 1, 19), (2027, 1, 19, 21, 44), price=e, quiet=f); assert not s and r[0]["note"] == "比べる値が無い" and "12:45=-" in trades(tmp_path)[-1]["cond"]   # 12:45 の値が無く、12:55 とは同じ → 下げたかどうか分からない
def test_short_cut_forgets_the_old_payout(M, tmp_path):
    """18 秒だけ切れて、その間に倍率が下がり(受付が止まり)、つないだ直後の 1 件だけは古い中身"""
    for d, k in ((D(2027, 1, 12), dict(pay=1)), (D(2027, 1, 13), dict(status=1))):
        t0 = M.local("nyn", d, 11, 55); b = t0 + S1(2); g = lambda x, y: lambda t: x if t < b + S1(0.4) else y; r, s, _ = go(M, tmp_path, "nyn", d, (2027, 1, d.day + 1, 1, 50), quiet=lambda t: t0 - S1(18) < t < b, back=[b], **({"pay": g("1.9", "1.85")} if "pay" in k else {"status": g("Open", "Suspended")})); assert not s and ("倍率が 1.85" if "pay" in k else "受付が Suspended") in r[-1]["note"]
    d = D(2027, 1, 14); b = M.local("nyn", d, 11, 54, 50); want, other = "2027-01-14T17:00:00.000Z", "2027-01-14T18:00:00.000Z"; f = lambda d, **k: go(M, tmp_path, "nyn", d, (2027, 1, d.day + 1, 1, 50), quiet=lambda t: b - S1(5) < t < b, back=[b], **k)
    r, s, q = f(d, exps=lambda t: [want, other] if t < b else [other], offers=[offer(CAD, want)]); assert q.cuts == 1 and not s and r[-1]["note"] == "つなぎ直した後、この商品の知らせがまだ届かない"   # 戻った後は、別の判定時刻の商品だけが届く。切れる前の知らせでも、切れる前の一覧でも決めない
    d = D(2027, 1, 18); b = M.local("nyn", d, 11, 54, 50); r, s, q = f(d, exps=["2027-01-18T18:00:00.000Z"], offers=[offer(CAD, "2027-01-18T18:00:00.000Z")]); assert not s and r[-1]["note"] == "判定の時刻が合う商品が無い"   # 一覧にも無かった日は、業者の側の理由
def test_line_cut_while_resending(M, tmp_path):
    """出し直しの途中で線が切れ、戻った時には倍率が下がっている・受付が止まっている。切れる前に見た商品のまま送らない(H・A・G とも)"""
    lost = (None, {"error": "URLError(timed out)"})
    for win, d, k, lo, why in (("nyn", D(2027, 1, 12), "pay", ("1.9", "1.85"), "倍率が 1.85"), ("nyn", D(2027, 1, 13), "status", ("Open", "Suspended"), "受付が Suspended"), ("l13", D(2027, 1, 15), "pay", ("1.9", "1.85"), "倍率が 1.85"), ("l13", D(2027, 1, 12), "status", ("Open", "Suspended"), "受付が Suspended")):
        t0 = M.local(win, d, *M.LEG[M.leg_of(win, d)]["at"]); b = t0 + S1(14); z = (t0 - S1(900)).astimezone(J); px = (lambda t: 1.06 if t < t0 - S1(200) else 1.0599) if win == "l13" else (lambda t: 1.38)
        r, s, _ = go(M, tmp_path, win, d, (z.year, z.month, z.day, z.hour, z.minute, z.second), price=px, rest=lambda i, x: lost if M.now() < b else ok(i), quiet=lambda t: t0 - S1(0.3) < t < b, back=[b], **{k: lambda t: lo[0] if t < b - S1(1) else lo[1]}); assert s and s[-1][0] < b and not any(x["ok"] for x in r) and r[-1]["note"] == why, (win, k, r[-1]["note"])
def test_too_many_requests_with_a_number(M, tmp_path):
    """混みすぎ(429)は、受け付けていない。番号が付いていても出し直す。ただし、量の上限などの番号なら止める"""
    r, s, _ = go(M, tmp_path, "nyn", D(2027, 1, 12), (2027, 1, 13, 1, 54), rest=lambda i, b: (429, {"status": "fail", "errors": [{"errorCode": 429}]}) if i < 3 else ok(i)); assert len(s) == 3 and r[-1]["ok"] and [x["note"] for x in trades(tmp_path)] == ["", "", ""]
    r, s, _ = go(M, tmp_path, "nyn", D(2027, 1, 13), (2027, 1, 14, 1, 54), rest=lambda i, b: (429, {"errors": [{"errorCode": 210}]})); assert len(s) == 1
def test_answer_time_when_the_pc_clock_is_corrected(M, tmp_path):
    """返事を待つ間に PC の時計が直されても、返事までの時間と、出し直しの間隔は狂わない"""
    for d, v in ((D(2027, 1, 12), -2.9), (D(2027, 1, 13), 2.9)):
        t0 = M.local("nyn", d, 11, 55); r, s, _ = go(M, tmp_path, "nyn", d, (2027, 1, d.day + 1, 1, 50), rest=lambda i, b: no(213) if i < 3 else ok(i), off=lambda t: 0 if t < t0 + S1(0.25) else v); g = [(b[0] - a[0]).total_seconds() for a, b in zip(s, s[1:])]; x = [int(y["resp_ms"]) for y in trades(tmp_path)][-3:]; assert len(s) == 3 and all(190 <= y <= 210 for y in x) and all(1.1 <= y <= 1.5 for y in g), (v, x, g)
def test_reason_is_kept_while_the_table_is_locked(M, tmp_path):
    real = M.sh.add_csv; bad = []
    def add(p, h, rows):
        if p.endswith("mid_trades_demo.csv"): bad.append(p); raise PermissionError(13, "Permission denied")
        return real(p, h, rows)
    M.sh.add_csv = add; go(M, tmp_path, "nyn", D(2027, 1, 12), (2027, 1, 13, 1, 54), pay="1.85"); go(M, tmp_path, "nyn", D(2027, 1, 13), (2027, 1, 14, 1, 54)); M.sh.add_csv = real; assert bad and not trades(tmp_path); x = table(tmp_path / "o" / "standby" / "mid_trades_demo_b.csv"); assert [(y["note"], y["ok"]) for y in x] == [("倍率が 1.85", "0"), ("", "1")]
def test_friday_euro_is_the_hour_product(M, tmp_path):
    d = D(2027, 1, 15); r, s, _ = go(M, tmp_path, "l13", d, (2027, 1, 15, 21, 44), price=lambda t: 1.06); assert len(s) == 1 and s[0][1]["contract"] == EUR and s[0][1]["order_properties"]["expiration_time"] == "2027-01-15T13:00:00.000Z" and S1(0.1) <= s[0][0] - T(2027, 1, 15, 21, 50) <= S1(0.6)
    r, s, _ = go(M, tmp_path, "l13", D(2027, 4, 2), (2027, 4, 2, 20, 44), price=lambda t: 1.06); assert s[0][1]["order_properties"]["expiration_time"] == "2027-04-02T12:00:00.000Z"
def test_euro_up_only_after_a_fall(M, tmp_path):
    d0 = [D(2027, 1, x) for x in (11, 12, 13, 14, 18, 19, 20)]; at = lambda d, h, m: M.local("l13", d, h, m)
    def px(a, b, c): return lambda t: c if t > at(t.date(), 12, 58) else b if t > at(t.date(), 12, 54) else a   # 12:45 / 12:55 / 12:59 の値
    for d, (x, n) in zip(d0, (((1.06, 1.06, 1.05999), 1), ((1.06, 1.05998, 1.05999), 1), ((1.05998, 1.06, 1.05999), 1), ((1.06, 1.06, 1.06), 0), ((1.05998, 1.05997, 1.05999), 0), ((1.06, 1.06, 1.059996), 0))):
        r, s, _ = go(M, tmp_path, "l13", d, (d.year, d.month, d.day, 21, 44), price=px(*x)); assert len(s) == n, (x, r)
        if n: assert s[0][1] == {"contract": E5, "amount": 1000, "order_type": "market"} and S1(0.1) <= s[0][0] - at(d, 12, 59) <= S1(0.6)
        else: assert "条件に合わない" in r[0]["note"]
    x = trades(tmp_path); assert x[0]["cond"] == "12:59=1.05999 12:55=1.06 12:45=1.06" and x[0]["leg"] == "G"
    r, s, _ = go(M, tmp_path, "l13", d0[6], (2027, 1, 20, 21, 56), price=px(1.06, 1.06, 1.05)); assert not s and "比べる値が無い" in r[0]["note"]   # 12:55 より後に動き出した日
    a, b, c = at(D(2027, 1, 21), 12, 58), at(D(2027, 1, 21), 12, 59), at(D(2027, 1, 25), 12, 56); r, s, _ = go(M, tmp_path, "l13", D(2027, 1, 21), (2027, 1, 21, 21, 44), price=px(1.06, 1.06, 1.05), quiet=lambda t: a + S1(40) < t < b + S1(5)); assert not s and "比べる値が無い" in r[0]["note"] and "12:59=-" in trades(tmp_path)[-1]["cond"]   # 12:59 の時に 20 秒前の値しか無い → 古い値で決めない
    r, s, _ = go(M, tmp_path, "l13", D(2027, 1, 25), (2027, 1, 25, 21, 44), price=px(1.06, 1.06, 1.05), quiet=lambda t: c - S1(90) < t < c); assert len(s) == 1 and "12:55=-" in trades(tmp_path)[-1]["cond"]   # 片方の値だけが無い日は、もう片方で決める
    e = at(D(2027, 1, 26), 12, 58); r, s, _ = go(M, tmp_path, "l13", D(2027, 1, 26), (2027, 1, 26, 21, 44), price=px(1.06, 1.06, 1.05), quiet=lambda t: t > e + S1(45)); assert not s and "途切れて" in r[0]["note"]   # 15 秒前に途切れて、買ってよい時間のうちに戻らなかった日
def test_five_minute_product_whose_times_move_with_every_message(M, tmp_path):
    k = dict(price=lambda t: 1.06 if t < T(2027, 1, 12, 21, 58) else 1.0595, exps=lambda t: [Z(t + S1(300))], cut=lambda t: Z(t + S1(60))); a = (M, tmp_path, "l13", D(2027, 1, 12), (2027, 1, 12, 21, 54, 30)); res, sent, q = go(*a, **k); assert len(sent) == 1 and res[-1]["ok"] and [x[0] for x in q.state] == [E5] and len(q.change) == 1
    d = tmp_path / "b"; d.mkdir(); home(d); res, sent, q = go(M, d, *a[2:], **k, pay=lambda t: "1.9" if t < T(2027, 1, 12, 21, 58, 30) else "1.85"); assert not sent and res[-1]["note"] == "倍率が 1.85" and [x[3] for x in q.change] == ["1.9", "1.85"]   # 一番新しい知らせの倍率で決める
def test_five_minute_field_is_added_only_when_asked(M, tmp_path):
    r, s, _ = go(M, tmp_path, "l13", D(2027, 1, 12), (2027, 1, 12, 21, 44), price=lambda t: 1.06 if t < M.local("l13", D(2027, 1, 12), 12, 57) else 1.05, rest=lambda i, b: no(103) if "order_properties" not in b else ok(i)); assert len(s) == 2 and r[-1]["ok"]; e = M.when(s[1][1]["order_properties"]["expiration_time"]); assert abs((e - s[1][0]).total_seconds() - 300) <= 1
def test_opposite_leg_or_broken_table(M, tmp_path):
    import to_live
    d = D(2027, 1, 12); keep = to_live.DEMO_LEGS; to_live.DEMO_LEGS = keep + [dict(id="X", pair="USDCAD", sel="HIGH", entry="23:00", judge="06:00", next=True, stake=0, wds=[1], months=None, kind="23H")]
    try: r, s, _ = go(M, tmp_path, "nyn", d, (2027, 1, 13, 1, 54)); assert not s and "反対向き" in r[0]["note"] and "X" in r[0]["note"]; to_live.DEMO_LEGS = None; r, s, _ = go(M, tmp_path, "nyn", d, (2027, 1, 13, 1, 54)); assert not s and "確かめができない" in r[0]["note"]
    finally: to_live.DEMO_LEGS = keep
    x = D(2027, 1, 11)
    while x <= D(2027, 5, 31):   # 本物の表では、どの日も当たらない
        for w in ("nyn", "l13"):
            g = M.leg_of(w, x)
            if g: L = M.LEG[g]; t0 = M.local(w, x, *L["at"]); assert M.held(g, t0, t0 + dt.timedelta(minutes=10)) == [], (x, g)
        x += dt.timedelta(1)
def test_off_file_stops(M, tmp_path):
    open(tmp_path / "MID_OFF.txt.txt", "w").close(); r, s, _ = go(M, tmp_path, "nyn", D(2027, 1, 12), (2027, 1, 13, 1, 54)); assert not s and "off" in r[-1]["note"]; os.remove(tmp_path / "MID_OFF.txt.txt"); assert not M.stopped(str(tmp_path)); open(tmp_path / "short_off", "w").close(); assert M.stopped(None, str(tmp_path)); os.remove(tmp_path / "short_off")
    open(tmp_path / "o" / "standby" / "mid_off.txt", "w").close(); r, s, _ = go(M, tmp_path, "nyn", D(2027, 1, 13), (2027, 1, 14, 1, 54)); assert len(s) == 1   # 記録の置き場の印は見ない(同期で戻ってきて、止まったままになるため)
# ---- 記録
def test_book_keeps_seconds_changes_and_quick_rows(M, tmp_path):
    t = T(2027, 1, 13, 1, 55); clk = Clock(2027, 1, 13, 1, 55); M.now = clk.now; M.sh.now = clk.now; M.mono = lambda: clk.t.timestamp(); q = M.Book("nyn", M.sh.Log(str(tmp_path / "l.jsonl")), str(tmp_path), D(2027, 1, 13), [(t, t + S1(10))], CAD); E = "2027-01-12T17:00:00.000Z"
    for k in range(40): clk.t = t + S1(k * 0.5); q.on(frame(CAD, 1.38 + k * 1e-5, clk.t - S1(0.1), E, "1.9" if k < 30 else "1.8")); q.on(frame(CAD.replace("LOW", "HIGH"), 1.38 + k * 1e-5, clk.t - S1(0.1), E))
    q.flush(True); r = table(tmp_path / "mid_ticks_demo_20270113_nyn.csv"); assert len(r) == 20 and {x["n"] for x in r} == {"2"} and r[0]["rate_at"] == "2027-01-12T16:55:00.400Z" and list(r[0]) == "recv_utc,asset,rate,rate_at,n".split(",")
    f = table(tmp_path / "mid_fast_demo_20270113_nyn.csv"); assert len(f) == 20 and {x["contract"] for x in f} == {CAD}; c = table(tmp_path / "mid_change_demo_20270113_nyn.csv"); assert [(x["contract"][-3:], x["payout"]) for x in c] == [("LOW", "1.9"), ("IGH", "1.9"), ("LOW", "1.8")]
    assert q.value("USDCAD", t + S1(3))[1] == pytest.approx(1.38006) and q.value("USDCAD", t - S1(1)) is None and q.value("USDCAD", t + S1(200)) is None and q.clock() == 0.0
    for bad in (None, [], {}, {"stream": "contract_data", "type": "update"}, {"stream": "contract_data", "type": "update", "values": "x"}, frame(CAD, "abc", t, E), {"stream": "contract_data", "type": "update", "values": {"contract": "[]", "asset": "null"}}): q.on(bad); q.on_offer(bad)
def test_results_take_only_our_trades(M, tmp_path):
    o = tmp_path / "o" / "standby"; d = D(2027, 1, 12); r, s, q = go(M, tmp_path, "nyn", d, (2027, 1, 13, 1, 54)); clk = Clock(2027, 1, 13, 2, 5); M.now = M.sh.now = clk.now; n = []
    H = lambda i, c, st, t="2027-01-12T16:55:00Z": {"trade_action_id": i, "contract": c, "amount": 1000, "payout_multiplier": 1.9, "strike": 1.38, "expiration_strike": 1.379, "income": 1900, "status": st, "state": "x", "start_time": t, "expiration_time": "2027-01-12T17:00:00.000Z"}
    def rest(p, k, b=None, timeout=10): n.append(b); return 200, {"data": {"results": [H(101, CAD, "closed" if len(n) > 1 else "open"), H(55, "USDJPY|FD|1M|HIGHLOW|LOW", "closed"), H(77, EUR, "closed")]}}
    M.sh.rest = rest; assert M.results("k", q.log, str(o), r, "nyn", d, sleep=clk.sleep) == (1, 0) and len(n) == 2; x = table(o / "mid_results_demo.csv"); assert [y["trade_action_id"] for y in x] == ["101"]; assert M.results("k", q.log, str(o), [], "nyn", d, sleep=clk.sleep) == (0, 0) and len(n) == 2   # もう書いてある
    assert M.results("k", q.log, str(o), [dict(ok=False, trade="", send=clk.t, end=clk.t, note="返事なし(買えたか不明)")], "nyn", d, sleep=clk.sleep) == (0, 0)   # 返事が無かった注文。履歴にも無ければ、何も足さない
def test_unanswered_and_late_results_are_picked_up_for_four_days(M, tmp_path):
    o = tmp_path / "o" / "standby"; n = []; H = lambda i, c, t, st="Closed": {"trade_action_id": i, "contract": c, "status": st, "start_time": t, "expiration_time": t}; span = lambda b: round((M.when(b["reportToTime"]) - M.when(b["reportFromTime"])).total_seconds() / 3600)
    go(M, tmp_path, "nyn", D(2027, 1, 12), (2027, 1, 13, 1, 54), rest=lambda i, b: (502, {}))   # 火曜: 返事なし(実は買えていた)
    go(M, tmp_path, "nyn", D(2027, 1, 15), (2027, 1, 16, 1, 54), rest=lambda i, b: ok(5))   # 金曜: 買えたが、履歴が取れない
    clk = Clock(2027, 1, 16, 2, 5); M.now = M.sh.now = clk.now; log = M.sh.Log(str(tmp_path / "l.jsonl")); M.sh.rest = lambda p, k, b=None, timeout=10: n.append(b) or (502, {"odd": 1}); assert M.results("k", log, str(o), [], "nyn", D(2027, 1, 15), sleep=clk.sleep) == (0, 1) and [span(b) for b in n] == [98, 72, 98, 72] and not table(o / "mid_results_demo.csv"); raw = [x for x in map(json.loads, open(tmp_path / "l.jsonl", encoding="utf-8")) if x["kind"] == "history_raw"]; assert len(raw) == 1 and raw[0]["frame"] == {"want": ["105"], "http": 502, "body": {"odd": 1}}   # 見つからなかった時の返事は、そのまま 1 回だけ残る
    day = [H(900, CAD, "2027-01-12T16:54:49Z"), H(901, CAD, "2027-01-12T16:59:01Z"), H(902, CAD.replace("LOW", "HIGH"), "2027-01-12T16:55:01Z"), H(903, EUR, "2027-01-12T16:55:01Z"), H(904, CAD, "2027-01-12T16:55:02Z", "Open"), H(905, CAD, "2027-01-12T16:55:03Z"), H(106, CAD, "2027-01-15T16:55:01Z")]   # 905 = 火曜の分、106 = 金曜の分。ほかは、時刻・向き・銘柄・状態が違う
    day[-1]["trade_action_id"] = 105; clk = Clock(2027, 1, 16, 21, 0); M.now = M.sh.now = clk.now; n.clear(); M.sh.rest = lambda p, k, b=None, timeout=10: n.append(b) or ((400, {}) if span(b) > 72 else (200, {"data": {"results": [x for x in day if M.when(x["start_time"]) >= M.when(b["reportFromTime"])]}}))
    assert M.results("k", log, str(o), [], "l13", D(2027, 1, 16), sleep=clk.sleep) == (1, 0) and [x["trade_action_id"] for x in table(o / "mid_results_demo.csv")] == ["105"]   # 98 時間が断られても、72 時間で金曜の分は取れる
    M.sh.rest = lambda p, k, b=None, timeout=10: (200, {"data": {"results": day}}); assert M.results("k", log, str(o), [], "l13", D(2027, 1, 16), sleep=clk.sleep) == (1, 0) and [x["trade_action_id"] for x in table(o / "mid_results_demo.csv")] == ["105", "905"]
    clk = Clock(2027, 1, 18, 21, 44); M.now = M.sh.now = clk.now; M.sh.rest = lambda *a, **k: pytest.fail("もう聞かなくてよい"); assert M.results("k", log, str(o), [], "l13", D(2027, 1, 18), sleep=clk.sleep) == (0, 0)   # 4 日より前の分と、もう書いた分は聞かない
# ---- 通し(本物の to_short.watch と、この中だけの偽の業者)
class Broker:
    """127.0.0.1 の偽の業者。names に値を流す。drop = つないで何件送ったら切るか"""
    def __init__(s, exps, drop=(), status="Open", late=0, still=False, hush=(), half=()): s.exps, s.drop, s.status, s.late, s.still, s.hush, s.half, s.seen, s.conns = exps, list(drop), status, late, still, list(hush), list(half), [], 0   # late = 値に付く時刻を何秒古くするか、still = 値を流さない、hush = つないで何件送ったら黙るか(線はつながったまま)、half = 一覧を何件送ったら切るか
    async def h(s, ws):
        s.conns += 1; cut = s.drop.pop(0) if s.drop else None; mute = s.hush.pop(0) if s.hush else None; half = s.half.pop(0) if s.half else None; await ws.send(json.dumps({"type": "ready"})); names = []; k = 0
        async def feed():
            nonlocal k
            while not s.still:
                for n in list(names) if not (mute and k >= mute) else []:
                    k += 1; await ws.send(json.dumps(frame(n, 1.38 + k % 5 * 1e-5, dt.datetime.now(U) - S1(s.late), s.exps.get(n.split("|")[2], "2027-06-01T20:00:00.000Z"))))
                    if cut and k >= cut: await ws.close(); return
                await asyncio.sleep(0.05)
        t = asyncio.create_task(feed())
        try:
            async for m in ws:
                b = json.loads(m); s.seen.append(b)
                if b.get("contract"): names.append(b["contract"])
                elif half: [await ws.send(json.dumps(offer(n, s.exps.get(n.split("|")[2], ""), status=s.status))) for n in (CAD, EUR, E5, "USDJPY|FD|1M|TOUCH|HIGH")[:half]]; await ws.close()
                else: [await ws.send(json.dumps(offer(n, s.exps.get(n.split("|")[2], ""), status=s.status))) for n in (CAD, EUR, E5, "USDJPY|FD|1M|TOUCH|HIGH")]; await ws.send(json.dumps({"type": "snapshot_complete", "stream": "contracts"}))
        except Exception: pass
        finally: t.cancel()
def serve(M, B, fn):
    import websockets, threading
    box = {}; ready = threading.Event(); stop = threading.Event()
    async def run():
        async with websockets.serve(B.h, "127.0.0.1", 0) as w:
            box["p"] = w.sockets[0].getsockname()[1]; ready.set()
            while not stop.is_set(): await asyncio.sleep(0.05)
    th = threading.Thread(target=lambda: asyncio.run(run()), daemon=True); th.start(); ready.wait(5); M.sh.WSS = f"ws://127.0.0.1:{box['p']}"
    try: return fn()
    finally: stop.set(); th.join(5)
def test_whole_window_with_a_real_socket(M, tmp_path, capsys):
    """窓を 9 秒に縮めて、main を最初から最後まで。途中で 1 回切れても、買うのは 1 本(つなぎ直して 2 秒見てから)"""
    t = dt.datetime.now(J); base = t.replace(microsecond=0) + S1(3); U0 = base.astimezone(U); exp = Z(base + S1(7)); M.local = lambda win, d, h, m, s=0: {(11, 44, 0): base - S1(1), (12, 5, 0): base + S1(8), (11, 55, 0): base + S1(2), (11, 57, 20): base + S1(6), (12, 0, 0): base + S1(7)}[(h, m, s)]
    M.window = lambda win, t: (base - S1(1), base + S1(8), D(2027, 1, 12)); M.held = lambda *a: []; n = []
    def rest(p, k, b=None, timeout=10): n.append((p, b)); return ok(1) if p.endswith("buy") else (200, {"data": {"results": [{"trade_action_id": 101, "contract": CAD, "status": "closed", "expiration_time": "2027-01-12T17:00:00.000Z"}]}})
    M.sh.rest = rest; M.AFTER = 0; B = Broker({"1H": exp}, drop=[20]); assert serve(M, B, lambda: M.main(["--window", "nyn"])) == 0; o = capsys.readouterr().out; assert B.conns == 2 and [p for p, _ in n].count("/trading/buy") == 1 and "買えた 1 本・結果 1 行" in o
    s = tmp_path / "o" / "standby"; f = sorted(x for x in os.listdir(s) if x.startswith("mid_")); y = f"{base - S1(1):%Y%m%d}"; assert f == sorted([f"mid_change_demo_{y}_nyn.csv", f"mid_demo_{y}.jsonl", f"mid_fast_demo_{y}_nyn.csv", f"mid_list_demo_{y}.csv", "mid_results_demo.csv", f"mid_ticks_demo_{y}_nyn.csv", "mid_trades_demo.csv"]); assert {x["asset"] for x in table(s / f"mid_list_demo_{y}.csv")} == {"USDCAD"}
def test_list_and_check(M, tmp_path, capsys):
    a = dt.datetime.now(J); M.window = lambda win, t: (a, a + S1(1.5), D(2027, 1, 13)); B = Broker({"1H": "2027-01-12T17:00:00.000Z"}); assert serve(M, B, lambda: M.main(["--window", "list"])) == 0; r = table(tmp_path / "o" / "standby" / f"mid_list_demo_{a:%Y%m%d}.csv"); assert {x["asset"] for x in r} == {"USDCAD", "EURUSD", "USDJPY"} and [b.get("stream") for b in B.seen] == ["contracts"] and r[0]["window"] == "list"
    real = M.sh.watch; M.sh.watch = lambda k, q, log, until, names: real(k, q, log, M.now() + S1(1.5), names); B = Broker({"1H": "2027-01-12T17:00:00.000Z"}); assert serve(M, B, lambda: M.main(["--check"])) == 0; o = capsys.readouterr().out; assert "USDCAD  1H 判定 01/13 02:00" in o and "EURUSD  5M 買ってから 5 分" in o and not (tmp_path / "o" / "standby" / "mid_trades_demo.csv").exists()
def test_silent_line_is_opened_again(M, tmp_path):
    """線がつながったまま値だけ止まる。つなぎ直して、残りの値を取る。休みの日(古い値が 1 回来るだけ)は、つなぎ直しを続けない"""
    M.HUSH = 0.4; kinds = lambda: [x["frame"] for x in (json.loads(l) for f in os.listdir(tmp_path / "o" / "standby") if f.endswith(".jsonl") for l in open(tmp_path / "o" / "standby" / f, encoding="utf-8")) if x["kind"] == "error"]; M.LEG = {k: dict(v, at=(0, 0, 0)) for k, v in M.LEG.items()}; M.FIRST_BUY = D(2030, 1, 1)
    def run(sec, **k): a = dt.datetime.now(J); M.window = lambda win, t: (a, a + S1(sec), D(2027, 1, 12)); B = Broker({"1H": "2027-01-12T17:00:00.000Z"}, **k); real = M.sh.asyncio.sleep; c = serve(M, B, lambda: M.main(["--window", "nyn"])); return c, B.conns
    assert run(9, hush=[8]) == (0, 2) and len(kinds()) == 1 and "新しい値が届かない" in kinds()[0]; r = table(tmp_path / "o" / "standby" / f"mid_ticks_demo_{dt.datetime.now(J):%Y%m%d}_nyn.csv"); assert (M.when(r[-1]["recv_utc"]) - M.when(r[0]["recv_utc"])).total_seconds() > 6   # 黙った後にも、値が残っている
    assert run(3, hush=[4], late=40000) == (0, 1) and len(kinds()) == 1
def test_list_cut_in_the_middle(M, tmp_path):
    def run(sec, half): a = dt.datetime.now(J); M.window = lambda win, t: (a, a + S1(sec), D(2027, 1, 13)); B = Broker({"1H": "2027-01-12T17:00:00.000Z"}, half=half); return serve(M, B, lambda: M.main(["--window", "list"])), B.conns, a
    c, n, a = run(4.5, [2]); p = tmp_path / "o" / "standby" / f"mid_list_demo_{a:%Y%m%d}.csv"; assert (c, n) == (0, 2) and len(table(p)) == 4; os.remove(p); c, n, a = run(1.5, [2, 2]); assert (c, n) == (13, 1) and len(table(p)) == 2   # 途中までしか届かなかった時は、番号で分かる
def test_check_while_the_market_is_closed(M, tmp_path, capsys):
    real = M.sh.watch; M.sh.watch = lambda k, q, log, until, names: real(k, q, log, M.now() + S1(1), names); E = {"1H": "2027-01-12T17:00:00.000Z"}
    for kw, code, warn in ((dict(status="Unknown", still=True), 4, False), (dict(status="Unknown", late=59482), 4, False), (dict(late=5), 14, True), (dict(late=-5), 14, True), (dict(late=1), 0, False), (dict(still=True), 8, False)): B = Broker(E, **kw); assert serve(M, B, lambda: M.main(["--check"])) == code, kw; assert ("時刻を同期" in capsys.readouterr().out) == warn, kw
def test_off_file_from_before_the_window_still_leaves_a_reason(M, tmp_path):
    t = dt.datetime.now(J); base = t.replace(microsecond=0) + S1(3); M.local = lambda win, d, h, m, s=0: {(11, 55, 0): base, (11, 57, 20): base + S1(3), (12, 0, 0): base + S1(3)}[(h, m, s)]; M.window = lambda win, t: (base - S1(3), base + S1(3), D(2027, 1, 12)); M.held = lambda *a: []; open(tmp_path / "short_off.txt", "w").close()
    M.AFTER = 0; B = Broker({"1H": Z(base + S1(3))}); assert serve(M, B, lambda: M.main(["--window", "nyn"])) == 0; x = trades(tmp_path); assert [y["note"] for y in x] == ["off のファイルがある"] and x[0]["send_jst"] == ""
def test_a_stumble_leaves_a_reason(M, tmp_path):
    """買う所でつまずいた(思わぬ失敗)。値の記録は続き、理由の行が 1 つ残る。送った後なら、履歴で見つけて行を足す"""
    def run(day, rest):
        base = dt.datetime.now(J).replace(microsecond=0) + S1(3); M.local = lambda win, d, h, m, s=0: {(11, 55, 0): base, (11, 57, 20): base + S1(2), (12, 0, 0): base + S1(2)}[(h, m, s)]; M.window = lambda win, t: (base - S1(3), base + S1(2), day); M.held = lambda *a: []; M.AFTER = 0; M.sh.rest = lambda p, k, b=None, timeout=10: rest(p, base)
        n = len(trades(tmp_path)); assert serve(M, Broker({"1H": Z(base + S1(2))}), lambda: M.main(["--window", "nyn"])) == 0; return trades(tmp_path)[n:]
    real = M.condition; M.condition = lambda *a: 1 / 0; x = run(D(2027, 1, 12), lambda p, b: pytest.fail("送った")); assert [y["note"] for y in x] == ["つまずいた(ZeroDivisionError('division by zero'))"] and (x[0]["leg"], x[0]["send_jst"], x[0]["try"], x[0]["ok"]) == ("H", "", "0", "0"); M.condition = real
    def rest(p, b):
        if p.endswith("buy"): raise RuntimeError("a,b")
        return 200, {"data": {"results": [{"trade_action_id": 9, "contract": CAD, "status": "Closed", "start_time": Z(b + S1(0.5)), "expiration_time": Z(b + S1(2))}]}}
    x = run(D(2027, 1, 13), rest); assert len(x) == 2 and x[0]["note"] == "つまずいた(RuntimeError('a b'))" and x[1]["note"].startswith("返事なし(注文の表に無い") and x[1]["send_jst"]
def test_the_installer_says_the_first_day(M):
    s = open(os.path.join(HERE, "m.ps1"), encoding="utf-8").read(); assert f"買うのは {M.FIRST_BUY.month}/{M.FIRST_BUY.day} の夜から {M.LAST_BUY.month}/{M.LAST_BUY.day} まで" in s and s.rstrip().endswith("# end") and not s.startswith("\ufeff"); w = open(os.path.join(HERE, "to_mid.ps1"), encoding="utf-8").read(); assert w.startswith("\ufeff") and "@('to_short.py','to_mid.py','to_mid.ps1')" in w and all(x.count("Move-Item") == x.count("Move-Item -Force -ErrorAction Stop") == 1 for x in (s, w))
    days = [M.FIRST_BUY + dt.timedelta(days=i) for i in range((M.LAST_BUY - M.FIRST_BUY).days + 1)]; jst = lambda win, d, *t: M.local(win, d, *t)   # 画面に書いた「買わない朝」と「夏の時刻に変わる日」が、プログラムの決まりと同じか
    rest = [jst("nyn", d, 11, 55) for d in days if d.weekday() < 5 and M.leg_of("nyn", d) is None and d < M.LAST_BUY]; assert f"月末の {'・'.join(f'{x.month}/{x.day}' for x in rest)} の朝は買いません" in s
    a = next(x for d in days if d.weekday() < 5 for x in [jst("nyn", d, 11, 55)] if x.hour == 0); b = next(x for d in days if d.weekday() < 5 for x in [jst("l13", d, 12, 59)] if x.hour == 20); assert f"ドルカナダが {a.month}/{a.day} から {a:%-H:%M}、ユーロドルが {b.month}/{b.day} から {jst('l13', D(2027, 4, 2), 12, 50):%-H:%M}(金曜)と {b:%-H:%M}(月〜木)" in s
    codes = re.search(r"if \(@\(([\d, ]+)\) -notcontains \$code\)", s)[1]; assert codes == "0, 4, 7, 14" and "$code -eq 14" in s and "$code -eq 7" in s
def test_closed_or_unreachable(M, tmp_path):
    a = dt.datetime.now(J); M.window = lambda win, t: (a, a + S1(0.6), D(2027, 1, 9)); M.FIRST_BUY = D(2030, 1, 1); assert M.main(["--window", "nyn"]) in (5, 12)
    M.window = lambda win, t: (dt.datetime.now(J), dt.datetime.now(J) + S1(0.6), D(2027, 1, 12)); assert M.main(["--window", "nyn"]) == 5; B = Broker({}); B.h = quiet_broker; assert serve(M, B, lambda: M.main(["--window", "nyn"])) == 4
async def quiet_broker(ws):
    await ws.send(json.dumps({"type": "ready"}))
    try:
        async for _ in ws: pass
    except Exception: pass
# end
