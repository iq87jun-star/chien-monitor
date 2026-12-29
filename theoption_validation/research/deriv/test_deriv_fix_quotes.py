"""deriv_fix_quotes.py の確かめ(通信しない。にせの Deriv と、にせの時計だけを使う。本物の csv には書かない)。
走らせ方(このフォルダに __pycache__ や .pytest_cache を残さない形):
  PYTHONDONTWRITEBYTECODE=1 python3 -B -m pytest -p no:cacheprovider -q test_deriv_fix_quotes.py
"""
import asyncio, csv, datetime as dt, io, json, os, re, signal, subprocess, sys, time
import pytest
import deriv_fix_quotes as M

HERE = os.path.dirname(os.path.abspath(__file__)); UTC = dt.timezone.utc
def U(*a): return dt.datetime(*a, tzinfo=UTC)
def S(*a): return int(U(*a).timestamp())
D1 = (2026, 12, 29); T1 = S(*D1, 16)          # ふつうの営業日(登録の 1 日目)
ME = (2027, 1, 29); TME = S(*ME, 16)          # 月末の日(Q224 の門の 1 回目)
ALL = M.SYMS + M.SYMS60
OLD21 = "fix_utc,symbol,px_m60,px_fix,pre_dir,call15,put15,call60,put60,fade_side,fade_payout15,px_p15,fade_win15,px_p60,fade_win60,note,call16,put16,fade_payout16,px_p16,fade_win16"
OLDCSV = (OLD21 + """
2026-12-22 16:00,frxAUDNZD,1.20693,1.20776,up,1.793,1.818,1.819,1.818,PUT,1.818,1.20743,1,1.20704,1,,,,,,
2026-12-24 16:00,frxUSDJPY,161.879,161.984,up,1.818,1.727,1.819,1.818,PUT,1.727,162.022,0,161.83,1,,,,,,
2026-12-28 16:00,frxAUDNZD,1.20913,1.21,up,1.818,1.792,1.819,1.818,PUT,1.792,1.21024,0,1.21053,0,,1.818,1.818,1.818,1.21024,0
2026-12-28 16:00,frxEURUSD,1.06698,1.06755,up,,,1.819,1.818,PUT,,1.06709,1,1.0669,1,,,,,1.06734,1
""").replace("\n", "\r\n").encode()           # 21 列だった時の本物の行の写し(改行は CRLF)

# ---------- にせの Deriv ----------
BASE = {"frxAUDNZD": 1.21, "frxEURNZD": 1.985, "frxAUDUSD": .65, "frxUSDJPY": 162.5, "frxEURUSD": 1.067, "frxGBPUSD": 1.277, "frxUSDCHF": .865}
class Deriv:
    """t = Deriv の時計(本当の時刻)。手元の時計 = t + skew。1 往復 lat 秒。fault(依頼, 時刻) が故障の名前を返すと、それを起こす。sign = -1 で値の上げ下げを全部逆にする。down(時刻) = つながらない間、hang(時刻) = つなぎに行くと 6 秒黙って時間切れになる間。"""
    def __init__(s, t, skew=0.0, lat=0.1, fault=None, sign=1, lag=0, miss=(), down=None):
        s.t = float(t); s.skew = skew; s.lat = lat; s.fault = fault or (lambda q, t: None); s.sign = sign; s.lag = lag; s.miss = set(miss); s.down = down or (lambda t: False); s.hang = lambda t: False; s.log = []; s.opened = []
    def px(s, sym, e):
        """e(秒)のティックの値。秒ごとに必ず違う値になる(1 秒の取り違えも見つかるように)。"""
        k = 0.001 if "JPY" in sym else 0.00001; return round(BASE[sym] + s.sign * k * (((e * 7919 + len(sym) + ord(sym[4])) % 1999) - 999), 5)
    def ticks(s, e, count):
        e = min(int(e), int(s.t) - s.lag) if e > s.t - 86400 else int(s.t); out = []   # 1 日より古い時刻を頼むと、今のティックが黙って返る
        while len(out) < count:
            if e not in s.miss: out.append(e)
            e -= 1
        return out[::-1]
    def ratio(s, sym, ct, d):
        up = s.px(sym, int(s.t) - 1) > s.px(sym, int(s.t) - 2)       # 15 分だけ、直前の動きの逆の側が低い(本物と同じ癖)
        return 17.06 if d == 15 and (ct == "PUT") == up else {15: 18.18, 16: 18.19 if ct == "CALL" else 18.18, 60: 18.19 if ct == "CALL" else 18.18}[d]
class WS:
    def __init__(s, w): s.w = w; s.q = []; s.dead = False
    async def __aenter__(s):
        s.w.opened.append(s.w.t)
        if s.w.hang(s.w.t): s.w.t += 6; raise asyncio.TimeoutError()
        s.w.t += 0.4
        if s.w.down(s.w.t): raise OSError("にせの不通")
        return s
    async def __aexit__(s, *a): return False
    async def send(s, m):
        w = s.w; q = json.loads(m); f = w.fault(q, w.t); w.log.append((w.t, q, f))
        if s.dead or f == "drop": s.dead = True; raise ConnectionError("にせの切断")
        w.t += w.lat; r = {"req_id": q["req_id"], "echo_req": q}
        if f == "silent": s.q.append(None); return
        if f == "chatter": s.q += [{"msg_type": "ping"}, {"msg_type": "proposal", "req_id": q["req_id"] - 1, "proposal": {"payout": 99, "ask_price": 10, "date_start": 1}}, {"msg_type": "history", "history": {"prices": [9.9], "times": [1]}}]
        if "time" in q: r["time"] = int(w.t)
        elif f and f not in ("chatter",): r["error"] = {"code": f} if f == "RateLimit" else {"code": f, "message": "Minimum stake of 0.50", "details": {"field": "duration"}}
        elif "proposal" in q: r["proposal"] = {"payout": w.ratio(q["underlying_symbol"], q["contract_type"], q["duration"]), "ask_price": 10.0, "date_start": int(w.t), "spot": w.px(q["underlying_symbol"], int(w.t))}
        else: t = w.ticks(int(q["end"]), int(q["count"])); r["history"] = {"times": t, "prices": [w.px(q["ticks_history"], x) for x in t]}
        s.q.append(r)
    async def recv(s):
        r = s.q.pop(0)
        if r is None: s.w.t += 2.5; raise asyncio.TimeoutError()
        return json.dumps(r)
@pytest.fixture
def lab(tmp_path, monkeypatch, capsys):
    """にせの Deriv につないで main を動かす道具。"""
    class Lab:
        out = tmp_path / "deriv_fix_quotes.csv"
        def plug(s, w):
            M.DIFF[:] = [-9e9, 9e9, 0]; M.TOLD.clear(); monkeypatch.setattr(M, "OUT", str(s.out)); monkeypatch.setattr(M, "connect", lambda: WS(w)); monkeypatch.setattr(M, "clock", lambda: w.t + w.skew)
            async def nap(x): w.t += max(0.0, x)
            monkeypatch.setattr(M, "nap", nap); monkeypatch.setattr(M, "doze", lambda x: setattr(w, "t", w.t + max(0.0, x))); return w
        def run(s, w, *args): s.plug(w); s.rc = M.main(list(args)); s.text = capsys.readouterr(); return s.rows()
        def rows(s, fx=None): return [r for r in csv.DictReader(io.StringIO(s.out.read_text(encoding="utf-8"), newline=""))] if s.out.exists() else []
        def day(s, T): return {r["symbol"]: r for r in s.rows() if r["fix_utc"] == M.utc(T).strftime("%Y-%m-%d %H:%M")}
    return Lab()

def expect(w, r, T, note="", q=None):
    """登録の文面のとおりの値か(px_m60・px_fix・px_p16・px_e16・px_x16 と、式から出した写し)。"""
    s = r["symbol"]; f = lambda k: float(r[k]); q = int(r["q16_start"]) if r["q16_start"] else None
    assert (f("px_m60"), f("px_fix"), f("px_p15"), f("px_p16"), f("px_p60")) == tuple(w.px(s, T + x) for x in (-3600, 0, 900, 960, 3600)), s
    side = "PUT" if f("px_fix") > f("px_m60") else "CALL"; win = lambda a, b: str(int(b > a if side == "CALL" else b < a))
    assert r["fade_side"] == side and r["pre_dir"] == ("up" if side == "PUT" else "down") and r["note"] == note and [r[k] for k in ("age_m60", "age_fix", "age_p16")] == ["0"] * 3
    assert [r["fade_win%d" % m] for m in (15, 16, 60)] == [win(f("px_fix"), f("px_p%d" % m)) for m in (15, 16, 60)]
    if s in M.SYMS:
        assert (f("px_e16"), f("px_x16")) == (w.px(s, q + 1), w.px(s, q + 960)) and r["fade_win16r"] == win(f("px_e16"), f("px_x16"))
        assert (r["call16"], r["put16"]) == ("1.819", "1.818") and r["fade_payout16"] == {"CALL": "1.819", "PUT": "1.818"}[side] and r["fade_payout15"] == r[side.lower() + "15"] != ""
    else: assert q is None and r["call16"] == r["put16"] == r["call15"] == r["px_e16"] == ""
    assert (r["call60"], r["put60"]) == ("1.819", "1.818")
def is_quote(q, sym=None, ct=None, d=None): return "proposal" in q and (sym is None or q["underlying_symbol"] == sym) and (ct is None or q["contract_type"] == ct) and (d is None or q["duration"] == d)
def once(cond, what):
    """条件に合う最初の依頼 1 つだけに故障を起こす。"""
    n = []
    def f(q, t):
        if not n and cond(q, t): n.append(1); return what
    return f

# ---------- 列と時刻 ----------
def test_columns_old_21_first():
    assert M.COLS[:21] == OLD21.split(",") and M.COLS[21:] == ["q16_start", "px_e16", "px_x16", "fade_win16r", "age_m60", "age_fix", "age_p16", "err", "t_utc"] and len(set(M.COLS)) == 30
def test_london_fix_2027_switches():
    f = lambda *a: M.london_fix_utc(dt.date(*a))
    assert [f(2027, 3, d).hour for d in (15, 25, 26, 27, 28, 29, 30)] == [16, 16, 16, 16, 15, 15, 15] and [f(2027, 10, d).hour for d in (29, 30, 31)] == [15, 15, 16] and f(2027, 11, 1).hour == 16 and f(2026, 12, 29) == U(2026, 12, 29, 16)
def test_london_fix_against_zoneinfo():
    z = pytest.importorskip("zoneinfo")
    try: ldn = z.ZoneInfo("Europe/London")
    except Exception: pytest.skip("時間帯のデータが無い")
    for i in range(365 * 12): d = dt.date(2021, 1, 1) + dt.timedelta(days=i); assert M.london_fix_utc(d) == dt.datetime(d.year, d.month, d.day, 16, tzinfo=ldn), d
def test_month_end_days():
    me = [d for d in (dt.date(2026, 12, 1) + dt.timedelta(days=i) for i in range(212)) if M.month_end(d)]
    assert me == [dt.date(*x) for x in ((2026, 12, 31), (2027, 1, 29), (2027, 2, 26), (2027, 3, 31), (2027, 4, 30), (2027, 5, 31), (2027, 6, 30))]

# ---------- 返事の突き合わせとティック ----------
def ask(w, co): return asyncio.run(co(WS(w)))
def test_reply_is_matched_by_req_id(lab):
    """関係のない知らせ・前の依頼の返事(値つき)が先に来ても、自分の返事だけを使う。"""
    w = lab.plug(Deriv(T1 + 100, fault=lambda q, t: "chatter")); assert ask(w, lambda ws: M.quote(ws, "frxAUDNZD", "CALL", 16)) == (1.819, T1 + 100, "")
    assert ask(w, lambda ws: M.tick_at(ws, "frxAUDNZD", T1)) == (w.px("frxAUDNZD", T1), 0)
def test_error_without_req_id_and_rate_limit(lab):
    class One(WS):
        async def send(s, m): s.q.append(s.reply(json.loads(m)))
    def go(reply): ws = One(w); ws.reply = reply; return asyncio.run(M.call(ws, {"x": 1}))
    w = lab.plug(Deriv(T1)); assert go(lambda q: {"error": {"code": "X"}})["error"]["code"] == "X"
    with pytest.raises(M.RateLimit): go(lambda q: {"req_id": q["req_id"], "error": {"code": "RateLimit"}})
    with pytest.raises(IndexError): go(lambda q: {"error": {"code": "X"}, "echo_req": {"req_id": q["req_id"] - 1}})   # 別の依頼への断りは自分のものにしない(次を待ち、もう来ない)
def test_call_has_one_deadline(lab):
    """関係のない知らせが続いても、待つのは全部で timeout 秒まで。"""
    lab.plug(Deriv(T1))
    class Noisy:
        async def send(s, m): pass
        async def recv(s): await asyncio.sleep(gap); assert time.monotonic() - a < 1.5; return json.dumps({"msg_type": "ping"})
    for gap in (0.02, 0):                                                          # 間をあけて来る時 / 切れ目なく来る時
        a = time.monotonic()
        with pytest.raises(asyncio.TimeoutError): asyncio.run(M.call(Noisy(), {"x": 1}, 0.2))
        assert time.monotonic() - a < 1.5
def test_tick_at_rejects_a_later_tick(lab):
    w = lab.plug(Deriv(T1)); assert ask(w, lambda ws: M.tick_at(ws, "frxAUDNZD", T1 - 6 * 86400)) == (None, None)          # 1 日より古い時刻 → 今のティックが返る → 捨てる
    assert ask(w, lambda ws: M.tick_at(ws, "frxAUDNZD", T1 - 3600)) == (w.px("frxAUDNZD", T1 - 3600), 0)
    w = lab.plug(Deriv(T1 + 600, miss=[T1, T1 - 1])); assert ask(w, lambda ws: M.tick_at(ws, "frxAUDNZD", T1)) == (w.px("frxAUDNZD", T1 - 2), 2)   # その秒が無ければ前の最後のもの
def test_tick_at_waits_for_a_late_feed(lab):
    """履歴が 8 秒遅れて届く時も、T のティックが届くまで聞き直す。40 秒遅れなら空のまま(途中の値を T の値として残さない)。"""
    f = lambda: ask(w, lambda ws: M.tick_at(ws, "frxAUDNZD", T1)); w = lab.plug(Deriv(T1 + 4, lag=8)); assert f() == (w.px("frxAUDNZD", T1), 0) and w.t < T1 + 14
    w = lab.plug(Deriv(T1 + 4, lag=40)); assert f() == (None, None) and w.t < T1 + 22 and len(w.log) < 20
    w = lab.plug(Deriv(T1 + 4, lag=4, miss=[T1])); assert f() == (w.px("frxAUDNZD", T1 - 1), 1)                                       # 遅れていて、しかもその秒には無い
    w = lab.plug(Deriv(T1 + 4, lag=6, fault=lambda q, t: "WrongResponse" if t > T1 + 5 else None)); assert f() == (None, None)         # 聞き直しが断られたら、途中の値は使わない
def test_tick_at_does_not_wait_when_the_second_is_empty(lab):
    """配信は T を過ぎていて、T の秒にだけティックが無い時は、待たずに前の最後のものを取る(後の通貨の提示を遅らせない)。"""
    w = lab.plug(Deriv(T1 + 4, miss=[T1])); assert ask(w, lambda ws: M.tick_at(ws, "frxAUDNZD", T1)) == (w.px("frxAUDNZD", T1 - 1), 1) and len(w.log) == 3 and w.t < T1 + 5.5
    w = lab.plug(Deriv(T1 + 4, fault=lambda q, t: "MarketIsClosed")); assert ask(w, lambda ws: M.tick_at(ws, "frxAUDNZD", T1)) == (None, None) and len(w.log) == 1
def test_late_feed_at_the_fix_is_read_later(lab):
    """T の時に履歴が 60 秒遅れていた日: T の値は空のまま残し、15 分後の回に正しい秒の値が入る。提示は遅れない。"""
    w = Deriv(T1 - 900); real = w.ticks; w.ticks = lambda e, c: real(min(e, int(w.t) - 60) if w.t < T1 + 300 else e, c); lab.run(w); d = lab.day(T1); assert lab.rc == 0 and int(d["frxAUDNZD"]["q16_start"]) - T1 == 2
    for s in ALL: expect(w, d[s], T1)
def test_tick_after(lab):
    w = lab.plug(Deriv(T1 + 900)); q = T1 + 3; f = lambda: ask(w, lambda ws: M.tick_after(ws, "frxAUDNZD", q, q + 20)); assert f() == w.px("frxAUDNZD", q + 1)
    w.miss = {q + 1, q + 2}; assert f() == w.px("frxAUDNZD", q + 3)
    w.miss = set(range(q + 1, q + 21)); assert f() is None                      # 20 秒の間に 1 つも無い
    w.miss = set(); w.t = q + 5 * 86400; assert f() is None                     # 古い時刻 → 今のティック → 使わない
    w.t = T1 + 900; w.ticks = lambda e, c: sorted(list(range(e - 9, e + 1)) * 20)   # 1 秒に 20 個も来て、200 個では q まで届かない → 最初のものか分からないので使わない
    assert f() is None

# ---------- 1 日の流れ ----------
def test_a_normal_day(lab):
    """15 分前に起動 → 全部の欄が登録の文面どおり。最初の提示は T + 2 秒。約 60 分で終わる。"""
    w = Deriv(T1 - 900); lab.run(w); d = lab.day(T1); assert lab.rc == 0 and list(d) == list(ALL)
    for s in ALL: expect(w, d[s], T1)
    assert int(d["frxAUDNZD"]["q16_start"]) - T1 == 2 and d["frxAUDNZD"]["t_utc"] == "2026-12-29 16:00:02" and all(0 <= S(*[int(x) for x in re.split("[- :]", d[s]["t_utc"])]) - T1 <= 15 for s in ALL) and not any(d[s]["err"] for s in ALL)
    assert T1 + 3600 < w.t < T1 + 3640 and len(w.log) < 110 and not [t for t in w.opened if T1 + 30 < t < T1 + 900]
    kinds = {k for _, q, _ in w.log for k in q if k in ("time", "ticks_history", "proposal")}; assert kinds == {"time", "ticks_history", "proposal"} and all(len({"time", "ticks_history", "proposal"} & set(q)) == 1 for _, q, _ in w.log)
    for _, q, _ in w.log:                                                         # 登録の読み方: end と count(1 か、px_e16 の時だけ 200)。start は付けない
        if "ticks_history" in q: assert set(q) == {"ticks_history", "end", "count", "style", "req_id"} and q["count"] in (1, 200) and q["style"] == "ticks"
def test_registered_quotes_come_first(lab):
    """AUDNZD の 16 分(上・下)→ 値 → 保存 が、ほかの依頼より先。"""
    w = Deriv(T1 - 900); seen = []
    def f(q, t):
        if is_quote(q, "frxAUDNZD", "CALL", 15): seen.append(lab.day(T1)["frxAUDNZD"])
    w.fault = f; lab.run(w); r = seen[0]
    assert all(r[k] for k in ("px_m60", "px_fix", "call16", "put16", "q16_start", "t_utc", "fade_payout16")) and r["call15"] == r["px_p16"] == ""
    first = [q for _, q, _ in w.log if "time" not in q][:4]; assert [q.get("contract_type") for q in first] == ["CALL", "PUT", None, None] and [q.get("end") for q in first[2:]] == [T1 - 3600, T1]
@pytest.mark.parametrize("day", [(2027, 3, 26), (2027, 3, 30), (2027, 10, 29), (2027, 11, 1)])
def test_summer_time_days(lab, day):
    T = S(*day, 15 if day in ((2027, 3, 30), (2027, 10, 29)) else 16); w = Deriv(T - 900); lab.run(w); d = lab.day(T); assert list(d) == list(ALL) and lab.rc == 0
    for s in ALL: expect(w, d[s], T)
@pytest.mark.parametrize("early", [2390, 1200, 900, 61, 59, 20, 3, 0, -5])
def test_start_times_inside_the_window(lab, early):
    w = Deriv(T1 - early); lab.run(w); d = lab.day(T1); assert lab.rc == 0 and len(d) == 7
    for s in ALL: expect(w, d[s], T1)
    assert 2 <= int(d["frxAUDNZD"]["q16_start"]) - T1 <= (3 if early >= 0 else 7)
@pytest.mark.parametrize("at", [T1 - 2410, T1 + 40, S(2027, 1, 2, 15, 50), S(2027, 1, 3, 15, 50), S(2026, 12, 29, 0, 5)])
def test_outside_the_window_writes_nothing(lab, at):
    """早すぎ・遅すぎ・土日・日付の変わった後は 1 行も書かない。提示も聞かない。"""
    w = Deriv(at); lab.run(w); assert lab.rc == 1 and not lab.out.exists() and not any("proposal" in q for _, q, _ in w.log) and "対象外" in lab.text.out
def test_bank_holiday_is_recorded_like_any_day(lab):
    """英国の休業日(2027-03-29)も、配信が開いていれば行は残す(数えないのは数える側の決まり)。閉まっている日(2027-01-01)は断られた理由だけが残る。"""
    T = S(2027, 3, 29, 15); lab.run(Deriv(T - 900)); assert len(lab.day(T)) == 7
    T = S(2027, 1, 1, 16); lab.run(Deriv(T - 900, fault=lambda q, t: "ContractBuyValidationError" if "proposal" in q else None)); r = lab.day(T)["frxAUDNZD"]; assert r["call16"] == r["q16_start"] == r["t_utc"] == "" and "call16:ContractBuyValidationError/duration" in r["err"]
@pytest.mark.parametrize("skew", [-600, -90, -30, -9, -1.5, 1.5, 9, 30, 90, 600])
def test_wrong_local_clock(lab, skew):
    """手元の時計が遅れていても進んでいても、読む秒も値も変わらない。差は画面(標準エラー)に 1 行出る。"""
    w = Deriv(T1 - 900, skew=skew); lab.run(w); d = lab.day(T1); assert lab.rc == 0 and int(d["frxAUDNZD"]["q16_start"]) - T1 in (2, 3)
    for s in ALL: expect(w, d[s], T1)
    line = [x for x in lab.text.err.splitlines() if x.startswith("時計の確かめ")]; assert len(line) == 1 and ("ずれが大きい" in line[0]) == (abs(skew) > 5)
    lo, hi = [float(x) for x in re.search(r"([+-][\d.]+)〜([+-][\d.]+) 秒", line[0]).groups()]; assert lo - 0.06 <= skew <= hi + 0.06 and hi - lo < 1.3
def test_clock_corrected_while_waiting(lab):
    """待っている間に手元の時計が直された(600 秒遅れ → ぴったり)。"""
    w = lab.plug(Deriv(T1 - 900, skew=-600)); M.clock = lambda: w.t + (-600 if w.t < T1 - 500 else 0); assert M.main([]) == 0; d = lab.day(T1); assert int(d["frxAUDNZD"]["q16_start"]) - T1 in (2, 3); expect(w, d["frxAUDNZD"], T1)
def test_no_time_reply(lab):
    """time にだけ返事が無い時は手元の時計で進む。手元が 8 秒進んでいても、T より前の提示は使わず、値も正しい。"""
    for skew in (0, 8):
        if lab.out.exists(): lab.out.unlink()
        w = Deriv(T1 - 900, skew=skew, fault=lambda q, t: "silent" if "time" in q else None); lab.run(w); d = lab.day(T1); assert 0 <= int(d["frxAUDNZD"]["q16_start"]) - T1 <= 10, skew
        for k, x in (("px_m60", -3600), ("px_fix", 0)): assert float(d["frxAUDNZD"][k]) == w.px("frxAUDNZD", T1 + x)
        assert "時計の確かめ" in lab.text.err
def test_late_quotes_with_an_unknown_clock(lab):
    """time に返事が無く、手元の時計が遅れている時は、提示の時刻で狂いに気づく。90 秒の遅れ → 最初の 1 つで遅すぎると分かり、もう聞かず、行も書かない。9 秒の遅れ → 行は書き、q16_start に遅れがそのまま出る。"""
    mute = lambda q, t: "silent" if "time" in q else None
    w = Deriv(T1 - 900, skew=-90, fault=mute); lab.run(w); assert lab.rc == 2 and not lab.out.exists() and sum(is_quote(q) for _, q, _ in w.log) == 1 and re.search(r"-(89|9\d)\.\d", lab.text.err)
    w = Deriv(T1 - 900, skew=-9, fault=mute); lab.run(w); assert lab.rc == 0 and 11 <= int(lab.day(T1)["frxAUDNZD"]["q16_start"]) - T1 <= 13 and len(lab.rows()) == 7
def test_clock_check_at_start_is_retried(lab):
    """手元の時計が 5 分進んでいて、起動の時の最初の確かめが切れても、対象外と読み違えない。"""
    w = Deriv(T1 - 100, skew=300, fault=once(lambda q, t: "time" in q, "drop")); lab.run(w); assert lab.rc == 0; expect(w, lab.day(T1)["frxAUDNZD"], T1)
def test_vm_stopped_over_the_fix(lab):
    """機械が T をまたいで止まり、5 分後に動き出した時: 遅れた提示を「T の提示」として残さない。"""
    w = Deriv(T1 - 900); lab.plug(w); M.doze = lambda x: setattr(w, "t", T1 + 300 if w.t > T1 - 300 and w.t < T1 else w.t + x); assert M.main([]) == 2 and not lab.out.exists()

# ---------- 断り・遅れ・切断 ----------
def test_one_refusal_does_not_drop_the_rest(lab):
    w = Deriv(T1 - 900, fault=lambda q, t: "ContractBuyValidationError" if is_quote(q, "frxAUDNZD", "PUT", 16) or is_quote(q, "frxEURUSD", "CALL", 60) else None); lab.run(w); d = lab.day(T1)
    r = d["frxAUDNZD"]; assert r["call16"] == "1.819" and r["put16"] == "" and r["call15"] and r["put60"] and r["err"] == "put16:ContractBuyValidationError/duration" and "0.50" not in lab.out.read_text()   # 断りの文(金額が入ることがある)は残さない
    assert r["q16_start"] == ("" if r["fade_side"] == "PUT" else str(T1 + 2)) and d["frxEURUSD"]["call60"] == "" and d["frxEURUSD"]["put60"] == "1.818" and d["frxEURUSD"]["t_utc"]
    for s in ("frxEURNZD", "frxAUDUSD", "frxUSDJPY", "frxGBPUSD"): expect(w, d[s], T1)
@pytest.mark.parametrize("what", ["silent", "drop"])
@pytest.mark.parametrize("ct,dur", [("CALL", 16), ("PUT", 16), ("CALL", 15), ("PUT", 60)])
def test_first_symbol_failure_is_retried_and_kept(lab, what, ct, dur):
    """AUDNZD の途中で返事が消えた・切れた時: つなぎ直してその依頼だけ続ける。読めていた 16 分の提示は捨てず、T + 10 秒に間に合う。"""
    w = Deriv(T1 - 900, fault=once(lambda q, t: is_quote(q, "frxAUDNZD", ct, dur), what)); lab.run(w); d = lab.day(T1); assert lab.rc == 0 and len(d) == 7
    for s in ALL: expect(w, d[s], T1)
    q = [x for _, x, f in w.log if is_quote(x, "frxAUDNZD") and f is None]; assert len(q) == 6 and 2 <= int(d["frxAUDNZD"]["q16_start"]) - T1 <= 7 and (dur != 15 or int(d["frxAUDNZD"]["q16_start"]) - T1 == 2) and d["frxAUDNZD"]["err"] == ""
@pytest.mark.parametrize("T", [T1, TME])
@pytest.mark.parametrize("sym", ["frxEURNZD", "frxUSDJPY", "frxGBPUSD"])
def test_a_cut_at_a_later_symbol_loses_nothing(lab, sym, T):
    """後の通貨の途中で切れても、つなぎ直して続ける。どの通貨の行も欠けない(月末の日の門の 10 個の倍率も全部そろう)。"""
    w = Deriv(T - 900, fault=once(lambda q, t: q.get("underlying_symbol") == sym or q.get("ticks_history") == sym, "drop")); lab.run(w); d = lab.day(T); assert lab.rc == 0 and len(d) == 7
    for s in ALL: expect(w, d[s], T); assert d[s]["err"] == ""
def test_a_hanging_connection(lab):
    """つなぎに行って返事が無い(6 秒で時間切れ): T より前にそれが起きても、T + 2 秒に読む。T をまたいで 1 回起きても、T + 10 秒に間に合う。"""
    for a, b in ((T1 - 60, T1 - 15), (T1 - 46, T1 - 4)): w = Deriv(T1 - 900); w.hang = lambda t: a < t < b; lab.run(w); assert int(lab.day(T1)["frxAUDNZD"]["q16_start"]) - T1 in (2, 3); expect(w, lab.day(T1)["frxAUDNZD"], T1); lab.out.unlink()
    w = Deriv(T1 - 900, fault=once(lambda q, t: "time" in q and t > T1 - 1, "drop")); w.hang = lambda t: T1 - 1 < t < T1 + 3; lab.run(w); assert int(lab.day(T1)["frxAUDNZD"]["q16_start"]) - T1 <= 10
def test_a_dead_request_is_skipped_after_two_tries(lab):
    w = Deriv(T1 - 900, fault=lambda q, t: "silent" if is_quote(q, "frxAUDUSD", "PUT", 60) else None); lab.run(w); d = lab.day(T1); r = d["frxAUDUSD"]
    assert r["put60"] == "" and r["err"] == "put60:TimeoutError" and r["call16"] and r["put16"] and r["call60"] and float(r["px_p16"]) == w.px("frxAUDUSD", T1 + 960) and sum(f == "silent" for _, _, f in w.log) == 2
    for s in ("frxAUDNZD", "frxUSDJPY", "frxUSDCHF"): expect(w, d[s], T1)
def test_connection_lost_before_the_fix(lab):
    """T の 45 秒前につないだ後、T の前に切れた → T までにつなぎ直して、T + 2 秒に読む。"""
    w = Deriv(T1 - 900, fault=once(lambda q, t: "time" in q and t > T1 - 20, "drop")); lab.run(w); d = lab.day(T1); assert int(d["frxAUDNZD"]["q16_start"]) - T1 == 2; expect(w, d["frxAUDNZD"], T1)
def test_short_outage_over_the_fix(lab):
    w = Deriv(T1 - 900, down=lambda t: T1 - 50 < t < T1 + 3); lab.run(w); d = lab.day(T1); assert 3 <= int(d["frxAUDNZD"]["q16_start"]) - T1 <= 8 and len(d) == 7
def test_long_outage_writes_no_row(lab):
    """T + 60 秒を過ぎるまでつながらない日は行を書かない(登録の「記録なし」。「提示なし」と混ぜない)。月末の日は、門の 5 通貨だけ T + 9 分まで粘る。"""
    lab.run(Deriv(T1 - 900, down=lambda t: T1 - 50 < t < T1 + 300)); assert lab.rc == 2 and not lab.out.exists() and "行を書かなかった通貨: frxAUDNZD" in lab.text.out
    w = Deriv(TME - 900, down=lambda t: TME - 50 < t < TME + 300); lab.run(w); d = lab.day(TME); assert set(d) == set(M.GATE) and lab.rc == 2
    for r in d.values(): assert (r["call60"], r["put60"], r["call16"], r["q16_start"], r["note"]) == ("1.819", "1.818", "", "", "") and "2027-01-29 16:05:00" <= r["t_utc"] <= "2027-01-29 16:09:59" and float(r["px_fix"]) == w.px(r["symbol"], TME)
def test_only_timeouts_is_not_a_refusal(lab):
    """AUDNZD の提示に 1 つも返事が来なければ、AUDNZD の行は書かない(ほかの通貨は書く)。"""
    lab.run(Deriv(T1 - 900, fault=lambda q, t: "silent" if is_quote(q, "frxAUDNZD") else None)); d = lab.day(T1); assert "frxAUDNZD" not in d and "frxEURNZD" in d and lab.rc == 2
def test_rate_limit_backs_off(lab):
    w = Deriv(T1 - 900, fault=once(lambda q, t: is_quote(q), "RateLimit")); lab.run(w); d = lab.day(T1); assert 2 <= int(d["frxAUDNZD"]["q16_start"]) - T1 <= 7; expect(w, d["frxAUDNZD"], T1)
    lab.out.unlink(); w = Deriv(T1 - 900, fault=lambda q, t: "RateLimit" if is_quote(q) else None); lab.run(w); n = [t for t, q, f in w.log if f]; assert not lab.out.exists() and len(n) <= 7 and n[-1] - n[0] > 20   # 続けて断られたら、間をあける(連打しない)
def test_settle_outage_is_picked_up_later(lab):
    """16 分後の読み取りの時につながらない → 次の回(17 分後)に、同じ秒の値を読む。60 分後が落ちたら 62 分後に読む。"""
    w = Deriv(T1 - 900, down=lambda t: T1 + 960 < t < T1 + 1022 or T1 + 3600 < t < T1 + 3790); lab.run(w); d = lab.day(T1); assert lab.rc == 0 and T1 + 3790 < w.t < T1 + 4030 and "T + 62 分" in lab.text.out and "T + 65 分" not in lab.text.out
    for s in ALL: expect(w, d[s], T1)
def split_days(lab, **kw):
    """上下の 16 分の提示が別の秒になる遅れを探して 1 日動かす = (Deriv, 行, {CALL: 秒, PUT: 秒})。"""
    for i in range(14):
        if lab.out.exists(): lab.out.unlink()
        lat = 0.3 + 0.05 * i; w = Deriv(T1 - 900, lat=lat, fault=kw.get("fault")); w.px = kw.get("px") or w.px; lab.run(w); at = {q["contract_type"]: int(t + lat) for t, q, _ in w.log if is_quote(q, "frxAUDNZD", None, 16)}
        if at["CALL"] != at["PUT"]: yield w, lab.day(T1)["frxAUDNZD"], at
def test_price_unread_at_the_fix(lab):
    """T の時に値だけ読めなかった日: 値は次の回に読めて向きも出るが、q16_start は CALL のもののまま(登録の決まり)。px_e16 もその秒から数える。"""
    n = 0
    for w, r, at in split_days(lab, fault=lambda q, t: "MarketIsClosed" if q.get("ticks_history") == "frxAUDNZD" and t < T1 + 600 else None):
        n += 1; assert int(r["q16_start"]) == at["CALL"] and float(r["px_fix"]) == w.px("frxAUDNZD", T1) and r["fade_side"] == "PUT" and r["fade_payout16"] == "1.818" and float(r["px_e16"]) == w.px("frxAUDNZD", at["CALL"] + 1)
    assert n
def test_no_move_day_uses_the_call_quote(lab):
    n = 0
    for w, r, at in split_days(lab, px=lambda sym, e: BASE[sym]): n += 1; assert r["px_m60"] == r["px_fix"] and r["fade_side"] == r["pre_dir"] == r["fade_payout16"] == r["fade_win16"] == r["fade_win16r"] == "" and int(r["q16_start"]) == at["CALL"]
    assert n
def test_q16_start_is_the_fade_side(lab):
    """上下の提示が別の秒になった時、q16_start は逆張り側のもの。t_utc は最初の提示のもの。"""
    got = set()
    for i in range(12):
        if lab.out.exists(): lab.out.unlink()
        T = T1 + 86400 * 7 * i; lat = 0.3 + 0.05 * i; w = Deriv(T - 900, lat=lat); lab.run(w)
        r = lab.day(T)["frxAUDNZD"]; at = {q["contract_type"]: int(t + lat) for t, q, _ in w.log if is_quote(q, "frxAUDNZD", None, 16)}
        assert int(r["q16_start"]) == at[r["fade_side"]] and r["t_utc"] == M.utc(at["CALL"]).strftime("%Y-%m-%d %H:%M:%S"); got.add((r["fade_side"], at["CALL"] == at["PUT"]))
    assert ("PUT", False) in got and any(s == "CALL" for s, _ in got)
def test_ties_lose(): assert [M.judge(s, 1.21, "1.21") for s in ("CALL", "PUT")] == [0, 0] and M.judge("CALL", "1.21", 1.21001) == M.judge("PUT", 1.21, "1.20999") == 1 and M.judge("CALL", 9.5, "10.1") == 1

# ---------- 月末の門(Q224) ----------
def test_gate_day_late_start(lab):
    """月末の日は T + 9 分まで受け、門の 5 通貨の 60 分だけを読む。note は空、t_utc は窓の中。ふつうの日の遅い起動は対象外。"""
    w = Deriv(TME + 400); lab.run(w); d = lab.day(TME); assert set(d) == set(M.GATE) and lab.rc == 2 and "AUDNZD の行は無い" in lab.text.out and not any(is_quote(q, None, None, 16) or is_quote(q, None, None, 15) for _, q, _ in w.log)
    assert all(r["note"] == "" and r["call60"] and r["put60"] and "2027-01-29 16:06:40" <= r["t_utc"] <= "2027-01-29 16:07:30" for r in d.values())
    lab.out.unlink(); lab.run(Deriv(TME + 535)); assert lab.rc == 1 and not lab.out.exists()
def test_gate_day_second_start_picks_up_missing_rows(lab):
    """月末の日に AUDNZD だけ書いて止まった → 5 分後の起動が門の 5 通貨を足す。AUDNZD の行はあるので、終わりの番号は 0。"""
    lab.run(Deriv(TME - 900)); a = lab.rows()[0]
    with open(lab.out, "w", newline="", encoding="utf-8") as f: c = csv.DictWriter(f, M.COLS); c.writeheader(); c.writerow(a)
    lab.run(Deriv(TME + 300)); d = lab.day(TME); assert lab.rc == 0 and d["frxAUDNZD"] == a and set(d) == {"frxAUDNZD"} | set(M.GATE) and all(r["call60"] and r["note"] == "" for r in d.values())
def test_gate_count_is_shown(lab):
    lab.run(Deriv(TME - 900, fault=lambda q, t: "ContractBuyValidationError" if is_quote(q, "frxGBPUSD", "PUT", 60) else None)); assert "読めた倍率 9 / 10" in lab.text.out; lab.run(Deriv(T1 - 900)); assert "月末の門" not in lab.text.out
def test_gate_quotes_are_asked_again(lab):
    w = Deriv(TME - 900, fault=lambda q, t: "ContractBuyValidationError" if is_quote(q, "frxGBPUSD", "PUT", 60) and t < TME + 40 else None); lab.run(w); r = lab.day(TME)["frxGBPUSD"]; assert r["put60"] == "1.818" and r["note"] == "" and r["err"].startswith("put60:") and r["t_utc"] < "2027-01-29 16:00:30"
    lab.out.unlink(); w = Deriv(T1 - 900, fault=w.fault and (lambda q, t: "ContractBuyValidationError" if is_quote(q, "frxGBPUSD", "PUT", 60) else None)); lab.run(w); assert sum(is_quote(q, "frxGBPUSD", "PUT", 60) for _, q, _ in w.log) == 1   # ふつうの日は聞き直さない

# ---------- csv ----------
def test_migration_keeps_old_rows(lab):
    """21 列の csv に足しても、前の行の 21 の値は 1 文字も変わらず、行も減らない。後ろの 9 欄は空。"""
    lab.out.write_bytes(OLDCSV); lab.run(Deriv(T1 - 900)); new = lab.out.read_bytes(); old = OLDCSV.decode().splitlines(); got = new.decode().splitlines()
    assert got[0].split(",") == M.COLS and [x[:-9] for x in got[1:len(old)]] == old[1:] and all(x.endswith("," * 9) for x in got[1:len(old)]) and len(got) == len(old) + 7 and new.count(b"\r\n") == new.count(b"\n") == len(got)
def real_csv(): return next((p for p in (os.path.join(HERE, "deriv_fix_quotes.csv"), "/home/user/chien-monitor/theoption_validation/research/deriv/deriv_fix_quotes.csv") if os.path.exists(p)), None)
@pytest.mark.skipif(not real_csv(), reason="本物の csv が無い")
def test_migration_of_a_copy_of_the_real_file(lab):
    raw = open(real_csv(), "rb").read(); lab.out.write_bytes(raw); before = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))); T = S(2030, 1, 8, 16)
    lab.run(Deriv(T - 900)); after = lab.rows(); assert len(before) >= 19 and len(after) == len(before) + 7 and open(real_csv(), "rb").read() == raw
    for b, a in zip(before, after): assert {k: a[k] for k in b} == b
    n = len(raw.decode("utf-8-sig").splitlines()[0].split(",")); assert [",".join(x.split(",")[:n]) for x in lab.out.read_text(encoding="utf-8").splitlines()[:len(before) + 1]] == raw.decode("utf-8-sig").splitlines()
def test_second_start_does_not_overwrite(lab):
    lab.run(Deriv(T1 - 900)); a = lab.out.read_bytes(); w = Deriv(T1 + 20, sign=-1); lab.run(w); assert lab.rc == 0 and lab.out.read_bytes() == a and "記録済み" in lab.text.out and not w.log
def test_second_start_after_a_refused_day(lab):
    """AUDNZD の 16 分が断られた日も「記録済み」で、2 回目の起動はほかの通貨の行を書き換えない。"""
    lab.run(Deriv(T1 - 900, fault=lambda q, t: "ContractBuyValidationError" if is_quote(q, "frxAUDNZD", None, 16) else None)); a = lab.out.read_bytes(); w = Deriv(T1 + 25); lab.run(w); assert lab.rc == 0 and lab.out.read_bytes() == a and "記録済み" in lab.text.out and not w.log
def test_second_start_fills_in_missing_symbols(lab):
    """前の起動が AUDNZD と EURNZD だけ残して止まった → 2 回目は残りの通貨だけを読み、判定の値は全部の行に入れる。"""
    lab.run(Deriv(T1 - 900)); full = lab.rows(); keep = [dict(r, px_p15="", fade_win15="", px_p16="", fade_win16="", px_p60="", fade_win60="", px_e16="", px_x16="", fade_win16r="", age_p16="") for r in full if r["symbol"] in M.SYMS[:2]]
    with open(lab.out, "w", newline="", encoding="utf-8") as f: w = csv.DictWriter(f, M.COLS); w.writeheader(); w.writerows(keep)
    w = Deriv(T1 + 20); lab.run(w); d = lab.day(T1); assert set(d) == set(ALL) and not any(is_quote(q, "frxAUDNZD") for _, q, _ in w.log) and {k: d["frxAUDNZD"][k] for k in M.COLS} == {k: full[0][k] for k in M.COLS}
    for s in ALL: expect(w, d[s], T1)
def test_two_starts_before_the_fix(lab):
    """2 つの起動が重なり、両方とも T に読んだ: 先に書いたほうの行が残る。後のほうは、その行の q16_start に合わせて px_e16 を読む。"""
    fix = U(*D1, 16); a = lab.plug(Deriv(T1 - 30)); ra = []; asyncio.run(M.snap(fix, ALL, ra)); first = lab.out.read_bytes(); qa = int(lab.day(T1)["frxAUDNZD"]["q16_start"])
    b = lab.plug(Deriv(T1 + 5)); rb = []; asyncio.run(M.snap(fix, ALL, rb)); assert lab.out.read_bytes() == first and rb[0]["q16_start"] == str(qa) and any(is_quote(q) for _, q, _ in b.log)
    b.t = T1 + 1030; M.refill(rb); r = lab.day(T1)["frxAUDNZD"]; assert float(r["px_e16"]) == b.px("frxAUDNZD", qa + 1) and float(r["px_x16"]) == b.px("frxAUDNZD", qa + 960)
def test_filled_cells_never_change(lab):
    """値の入った欄は、違う値を渡しても変わらない(空の欄だけに入る)。同じ鍵の行が 2 つあれば、書くのは後ろの行。"""
    lab.plug(Deriv(T1)); r = {"fix_utc": "2026-12-29 16:00", "symbol": "frxAUDNZD", "note": "", "call16": 1.818, "px_fix": 1.2, "err": "put16:A"}; M.save([dict(r)])
    x = dict(r, call16=1.5, px_fix=1.3, put16=1.7, err="put16:A put60:B"); M.save([x]); o = lab.rows()[0]; assert (o["call16"], o["px_fix"], o["put16"], o["err"]) == ("1.818", "1.2", "1.7", "put16:A put60:B") and x["call16"] == "1.818"
    t = lab.out.read_text(encoding="utf-8").splitlines(); lab.out.write_text("\r\n".join(t + [t[1]]) + "\r\n", encoding="utf-8", newline=""); M.save([dict(r, px_p16=1.25)]); assert [o["px_p16"] for o in lab.rows()] == ["", "1.25"]
def test_crash_while_writing_keeps_the_file(lab, monkeypatch):
    lab.out.write_bytes(OLDCSV); w = lab.plug(Deriv(T1 - 900)); real = os.replace
    def bad(a, b):
        if str(b) == str(lab.out): raise OSError("disk")
        return real(a, b)
    monkeypatch.setattr(M.os, "replace", bad); assert M.main([]) == 2 and lab.out.read_bytes() == OLDCSV                            # 元の csv はそのまま
    assert not [x for x in os.listdir(lab.out.parent) if x.endswith(".tmp")]                                                        # 書きかけも残らない
    p = [x for x in os.listdir(lab.out.parent) if ".rescue_" in x]; assert p == ["deriv_fix_quotes.csv.rescue_202612291600.csv"]     # その回の行は別のファイルに全部残る
    d = {r["symbol"]: r for r in csv.DictReader(open(lab.out.parent / p[0], encoding="utf-8", newline=""))}; assert len(d) == 7; [expect(w, d[s], T1) for s in ALL]
@pytest.mark.parametrize("raw", [b"<<<<<<< HEAD\r\n" + OLDCSV, OLDCSV.replace(b"fade_win16\r\n", b"fade_win16,extra\r\n", 1), OLDCSV + b"2026-12-29 16:00,frxAUDNZD" + b",1" * 25 + b"\r\n"])
def test_unreadable_csv_still_records(lab, raw):
    """git の衝突の印・知らない欄・欄の多い行がある csv には触らず、その日の行は別のファイルに残す。"""
    lab.out.write_bytes(raw); lab.run(Deriv(T1 - 900)); assert lab.out.read_bytes() == raw and lab.rc == 2 and "csv に入っていない" in lab.text.out and sum(".rescue_" in x for x in lab.text.err.splitlines()) == 1
    p = str(lab.out) + ".rescue_202612291600.csv"; assert len(list(csv.DictReader(open(p, encoding="utf-8", newline="")))) == 7
def test_rescued_rows_can_be_put_back(lab):
    """説明に書いた戻し方: 直した csv に、別のファイルの行を足す。前からある行は変わらず、2 回やっても同じ。"""
    lab.out.write_bytes(b"<<<<<<< HEAD\r\n" + OLDCSV); w = Deriv(T1 - 900); lab.run(w); lab.out.write_bytes(OLDCSV)
    for _ in range(2): M.save(M.load(M.OUT + ".rescue_202612291600.csv")); r = lab.rows(); assert len(r) == 4 + 7 and [",".join(x.split(",")[:21]) for x in lab.out.read_text(encoding="utf-8").splitlines()[1:5]] == OLDCSV.decode().splitlines()[1:]; [expect(w, x, T1) for x in r[4:]]
def test_a_place_without_locks_is_not_slow(lab, monkeypatch):
    """鍵の掛けられない置き場所でも、待たずに書く(待つと、後の通貨の提示が遅れる)。"""
    if M.fcntl is None: pytest.skip("鍵の無い環境")
    def bad(*a): raise OSError(95, "not supported")
    monkeypatch.setattr(M.fcntl, "flock", bad); w = lab.plug(Deriv(T1)); a = time.monotonic(); M.save([{"fix_utc": "2026-12-29 16:00", "symbol": "frxAUDNZD", "note": "", "call16": 1.818}]); assert time.monotonic() - a < 1 and lab.rows()[0]["call16"] == "1.818"
def test_bom_empty_and_v2_format(lab):
    """BOM 付き・0 バイト・29 列(t_utc の無い直しの案の形)の csv も、そのまま続けられる。"""
    v2 = "\r\n".join([",".join(M.COLS[:29]), "2026-12-28 16:15,frxAUDNZD" + "," * 27, "2026-12-29 16:00,frxAUDNZD" + "," * 27 + "snap"]) + "\r\n"
    for raw, n in ((b"\xef\xbb\xbf" + OLDCSV, 4), (b"", 0), (v2.encode(), 1)):   # 29 列のほうは、値決めの行が 1 つある(空の欄だけ埋まる)
        lab.out.write_bytes(raw); lab.run(Deriv(T1 - 900)); assert len(lab.rows()) == n + 7 and lab.rc == 0 and not [x for x in os.listdir(lab.out.parent) if ".rescue_" in x]
WRITER = "import sys, deriv_fix_quotes as M\nM.OUT = sys.argv[1]; k = sys.argv[2]\nfor i in range(int(sys.argv[3])): M.save([{'fix_utc': '2026-12-%02d 16:%02d' % (int(k), i % 60), 'symbol': 'frxAUDNZD', 'note': '', 'call16': 1.818, 'px_fix': i}])\n"
def spawn(out, k, n): return subprocess.Popen([sys.executable, "-B", "-c", WRITER, str(out), str(k), str(n)], cwd=HERE, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"), stderr=subprocess.PIPE)
@pytest.mark.skipif(M.fcntl is None, reason="鍵の無い環境")
def test_parallel_processes_lose_no_rows(tmp_path):
    out = tmp_path / "x.csv"; out.write_bytes(OLDCSV); ps = [spawn(out, k, 25) for k in (1, 2, 3, 4)]; assert [p.wait(60) for p in ps] == [0] * 4, [p.stderr.read() for p in ps]
    r = list(csv.DictReader(open(out, encoding="utf-8", newline=""))); assert len(r) == 4 + 100 and len({(x["fix_utc"], x["symbol"]) for x in r}) == 104
def test_kill_during_writes(tmp_path):
    """書いている途中で何度も強制終了しても、csv はいつも読める形で、前の行は残る。"""
    out = tmp_path / "x.csv"; out.write_bytes(OLDCSV); old = OLDCSV.decode().splitlines()[1:]
    for i in range(6):
        p = spawn(out, i + 1, 100000); time.sleep(0.5 + 0.03 * i); p.send_signal(signal.SIGKILL); p.wait(10); t = out.read_text(encoding="utf-8").splitlines()
        assert [x[:-9] if len(x.split(",")) == 30 else x for x in t[1:5]] == old and all(len(x.split(",")) in (21, 30) for x in t) and len(t) >= 5

# ---------- --now と --fill ----------
def test_now_is_refused_in_the_fix_minute(lab):
    for at in (T1, T1 + 59): w = Deriv(at); lab.run(w, "--now"); assert lab.rc == 1 and not lab.out.exists() and not w.log
    w = Deriv(T1 + 61); lab.run(w, "--now"); r = lab.rows(); assert lab.rc == 0 and len(r) == 7 and {x["note"] for x in r} == {"test"} and {x["fix_utc"] for x in r} == {"2026-12-29 16:01"} and r[0]["q16_start"] and float(r[0]["px_fix"]) == w.px("frxAUDNZD", T1 + 60)
@pytest.mark.parametrize("sec", [0, 1, 29, 31, 45, 59])
def test_now_works_at_any_second(lab, sec):
    w = Deriv(T1 + 3600 + sec); lab.run(w, "--now"); r = lab.rows(); assert lab.rc == 0 and [x["symbol"] for x in r] == list(ALL) and all(x["call60"] and x["px_fix"] and not x["err"] for x in r) and all(x["q16_start"] for x in r[:4])
def test_now_rows_never_touch_real_rows(lab):
    lab.run(Deriv(T1 - 900)); a = lab.rows(); lab.run(Deriv(T1 + 4000), "--now"); b = lab.rows(); assert b[:7] == a and len(b) == 14
    w = Deriv(T1 + 4100); lab.run(w, "--fill"); assert lab.rows() == b                                                            # 試しの行は --fill でも埋めない
def test_a_leftover_test_row_at_the_fix(lab):
    """前の版の --now が値決めの分に残した試しの行(note = test)があっても、本物の行は別に足し、混ぜない。"""
    t = dict.fromkeys(M.COLS, ""); t.update(fix_utc="2026-12-29 16:00", symbol="frxAUDNZD", note="test", call16="9.9", px_fix="1.0")
    with open(lab.out, "w", newline="", encoding="utf-8") as f: c = csv.DictWriter(f, M.COLS); c.writeheader(); c.writerow(t)
    w = Deriv(T1 - 900); lab.run(w); r = lab.rows(); assert r[0] == t and len(r) == 8 and lab.rc == 0; expect(w, r[1], T1); assert r[1]["symbol"] == "frxAUDNZD"
def blank(lab, T, holes):
    """1 日ぶん記録してから、指定の欄を空にする。"""
    lab.run(Deriv(T - 900)); rows = lab.rows()
    for r in rows: r.update({k: "" for k in holes.get(r["symbol"], ())})
    with open(lab.out, "w", newline="", encoding="utf-8") as f: w = csv.DictWriter(f, M.COLS); w.writeheader(); w.writerows(rows)
    return rows
def test_fill_marks_only_changed_rows(lab):
    holes = {"frxAUDNZD": ("px_p16", "fade_win16", "age_p16", "px_x16", "fade_win16r"), "frxUSDJPY": ("px_p60", "fade_win60")}; full = None
    before = blank(lab, T1, holes); w = Deriv(T1 + 3700); lab.run(w, "--fill"); d = lab.day(T1); assert lab.rc == 0
    for s in ALL: expect(w, d[s], T1, note="fill" if s in holes else "")
    for b in before:
        a = d[b["symbol"]]; assert all(a[k] == b[k] for k in M.COLS if b[k]) and [a[k] for k in ("call15", "put15", "call16", "put16", "call60", "put60", "q16_start", "t_utc")] == [b[k] for k in ("call15", "put15", "call16", "put16", "call60", "put60", "q16_start", "t_utc")]
    assert not any("proposal" in q for _, q, _ in w.log); c = lab.out.read_bytes(); lab.run(Deriv(T1 + 5000), "--fill"); assert lab.out.read_bytes() == c     # 2 回目は何も変えない(fillfill にならない)
def test_fill_never_fills_quotes(lab):
    q = ("call15", "put15", "call16", "put16", "call60", "put60", "fade_payout15", "fade_payout16", "q16_start", "t_utc"); blank(lab, T1, {"frxAUDNZD": q, "frxAUDUSD": q + ("px_p16", "fade_win16")}); lab.run(Deriv(T1 + 3700), "--fill"); d = lab.day(T1)
    assert all(d[s][k] == "" for s in ("frxAUDNZD", "frxAUDUSD") for k in q) and d["frxAUDNZD"]["note"] == "" and d["frxAUDUSD"]["note"] == "fill" and d["frxAUDUSD"]["px_p16"]
def test_fill_reads_the_fix_prices_too(lab):
    """T と T − 60 分の値が空の行も、同じ秒のティックで埋める(登録の【埋め】)。向きは出るが q16_start はそのまま。"""
    b = blank(lab, T1, {"frxAUDNZD": ("px_m60", "px_fix", "age_m60", "age_fix", "pre_dir", "fade_side", "fade_payout15", "fade_payout16", "fade_win15", "fade_win16", "fade_win60", "fade_win16r")}); w = Deriv(T1 + 3700); lab.run(w, "--fill"); r = lab.day(T1)["frxAUDNZD"]; expect(w, r, T1, note="fill"); assert r["q16_start"] == b[0]["q16_start"]
def test_fill_twice_keeps_one_mark(lab):
    """前に埋めた行(note = fill)に、まだ空の欄があって 2 回目で埋まる時も、印は fill 1 つだけ。"""
    blank(lab, T1, {"frxAUDNZD": ("px_p16", "fade_win16")}); w = Deriv(T1 + 3700); lab.run(w, "--fill"); rows = lab.rows(); rows[0].update(px_x16="", fade_win16r="")
    with open(lab.out, "w", newline="", encoding="utf-8") as f: c = csv.DictWriter(f, M.COLS); c.writeheader(); c.writerows(rows)
    assert rows[0]["note"] == "fill"; lab.run(Deriv(T1 + 4500), "--fill"); expect(w, lab.day(T1)["frxAUDNZD"], T1, note="fill")
def test_fill_same_day_only(lab):
    """埋めるのは当日(UTC)の、T + 61 分より後だけ。翌日は触らない(読めるのは今のティックなので)。"""
    blank(lab, T1, {"frxAUDNZD": ("px_p16", "fade_win16")}); a = lab.out.read_bytes()
    for at in (T1 + 3500, T1 + 8 * 3600 + 5, T1 + 86400 + 3700): w = Deriv(at); lab.run(w, "--fill"); assert lab.out.read_bytes() == a and not w.log
    lab.run(Deriv(T1 + 7 * 3600), "--fill"); assert lab.day(T1)["frxAUDNZD"]["px_p16"]
def test_fill_leaves_gate_rows_on_month_end(lab):
    """月末の日の門の 5 通貨は note を空のまま残す(Q224 は note が空の行だけを読む)。AUDNZD と EURNZD は埋める。"""
    b = blank(lab, TME, {s: ("px_p60", "fade_win60") for s in ALL}); lab.run(Deriv(TME + 3700), "--fill"); d = lab.day(TME); assert all(d[s] == r for r in b for s in [r["symbol"]] if s in M.GATE) and [d[s]["note"] for s in M.SYMS[:2]] == ["fill"] * 2 and "触らない 5" in lab.text.out
def test_fill_reports_an_unwritable_csv(lab, monkeypatch):
    """--fill が書けない時は、別のファイルを作らずに 2 で終わる(印 fill の無い写しを残さないため)。"""
    blank(lab, T1, {"frxAUDNZD": ("px_p16", "fade_win16")}); a = lab.out.read_bytes()
    def bad(*x): raise OSError("disk")
    with monkeypatch.context() as m: m.setattr(M.os, "replace", bad); lab.run(Deriv(T1 + 3700), "--fill"); assert lab.rc == 2 and "書けない" in lab.text.out
    assert os.listdir(lab.out.parent) == ["deriv_fix_quotes.csv"] and lab.out.read_bytes() == a; lab.run(Deriv(T1 + 3800), "--fill"); assert lab.rc == 0 and lab.day(T1)["frxAUDNZD"]["note"] == "fill"
def test_fill_while_the_daily_run_is_alive(lab):
    """毎日の記録がまだ動いている間に --fill が同じ欄を埋めても、どちらの書いた値も消えない。"""
    lab.plug(Deriv(T1 - 30)); ra = []; asyncio.run(M.snap(U(*D1, 16), ALL, ra)); w = lab.plug(Deriv(T1 + 3700)); assert M.main(["--fill"]) == 0; a = lab.out.read_bytes(); assert M.refill(ra) == 0 and lab.out.read_bytes() == a and lab.day(T1)["frxAUDNZD"]["note"] == "fill"
def test_missing_websockets_is_told_at_once(lab, monkeypatch):
    monkeypatch.setattr(M.importlib.util, "find_spec", lambda n: None); w = Deriv(T1 - 900); lab.run(w); assert lab.rc == 2 and "pip install websockets" in lab.text.out and w.t == T1 - 900 and not w.log
def test_bad_arguments(lab):
    for a in (["--fil"], ["--now", "--fill"], ["now"]): w = Deriv(T1 - 900); lab.run(w, *a); assert lab.rc == 2 and not lab.out.exists() and not w.log

# ---------- 本物の websockets で、この機械の中だけのにせの Deriv につなぐ(外には出ない。実際の時間で動く) ----------
def local(monkeypatch, tmp_path, fault, lead, syms=("frxAUDNZD",)):
    """今から lead 秒後の時刻を値決めに見立てて snap を動かす。fault(依頼, 何番目) = "silent"(黙る)・"cut"(TCP ごと切る)・None。返すのは (行, T, かかった秒数, 依頼)。"""
    W = pytest.importorskip("websockets"); from websockets.asyncio.server import serve
    M.DIFF[:] = [-9e9, 9e9, 0]; monkeypatch.setattr(M, "OUT", str(tmp_path / "real.csv")); log = []; w = Deriv(0)
    async def h(ws):
        async for m in ws:
            q = json.loads(m); log.append((time.time(), q)); f = fault(q, len(log)); t = int(time.time()); r = {"req_id": q["req_id"]}
            if f == "silent": continue
            if f == "cut": ws.transport.abort(); return
            if "time" in q: r["time"] = t
            elif "proposal" in q: r["proposal"] = {"payout": 18.18, "ask_price": 10.0, "date_start": t}
            else: e = min(t, q["end"]); r["history"] = {"times": [e], "prices": [w.px(q["ticks_history"], e)]}
            await ws.send(json.dumps(r))
    async def go():
        async with serve(h, "127.0.0.1", 0, close_timeout=1) as sv:
            port = sv.sockets[0].getsockname()[1]; monkeypatch.setattr(M, "connect", lambda: W.connect("ws://127.0.0.1:%d" % port, open_timeout=6, close_timeout=1, proxy=None)); T = int(time.time()) + lead; rows = []; a = time.time(); await M.snap(M.utc(T), syms, rows); return rows, T, time.time() - a, log
    return asyncio.run(go()), w
@pytest.mark.parametrize("what", [None, "silent", "cut"])
def test_real_sockets_recover_within_ten_seconds(monkeypatch, tmp_path, what):
    """最初の 16 分の提示の時に、相手が黙る・切れる。本物の時間切れとつなぎ直しでも T + 10 秒に間に合い、値も正しい。"""
    n = []
    def fault(q, i):
        if what and is_quote(q, None, "CALL", 16) and not n: n.append(1); return what
    (rows, T, sec, log), w = local(monkeypatch, tmp_path, fault, 4); r = rows[0]; late = int(r["q16_start"]) - T
    assert (2 <= late <= 3 if what != "silent" else 4 <= late <= 7) and float(r["px_fix"]) == w.px("frxAUDNZD", T) and float(r["px_m60"]) == w.px("frxAUDNZD", T - 3600) and r["call15"] and r["put60"] and r["err"] == "" and sum(is_quote(q) for _, q in log) == (7 if what else 6)
def test_real_sockets_cut_before_the_fix(monkeypatch, tmp_path):
    (rows, T, sec, log), w = local(monkeypatch, tmp_path, lambda q, i: "cut" if i == 2 else None, 6); assert 2 <= int(rows[0]["q16_start"]) - T <= 3
def test_printing_failure_does_not_stop_the_record(lab, monkeypatch):
    """画面を読む側が先に終わっても(BrokenPipe)、最後まで記録する。"""
    w = lab.plug(Deriv(T1 - 900)); real = print
    def broken(*a, **k):
        if w.t > T1: raise BrokenPipeError()
        real(*a, **k)
    monkeypatch.setattr("builtins.print", broken); assert M.main([]) == 0; [expect(w, r, T1) for r in lab.rows()]; assert len(lab.rows()) == 7

# ---------- 画面に出すもの ----------
BAD = r"勝|負|fade|win|pre_dir|\bup\b|\bdown\b|上げ|下げ|逆張り"
def mirrored(at, how):
    """how = 0 そのまま / 1 値の上げ下げを全部逆(向きが逆になる) / 2 T より後の値だけを、T の値をはさんで逆(向きは同じで、勝ち負けが逆になる)。"""
    w = Deriv(at, sign=-1 if how == 1 else 1); f = w.px
    if how == 2: w.px = lambda sym, e: f(sym, e) if e <= T1 else round(2 * f(sym, T1) - f(sym, e), 5)
    return w
def test_screen_shows_no_direction_values_or_wins(lab):
    """向きだけを逆にしても、勝ち負けだけを逆にしても、画面(標準出力と標準エラー)は 1 文字も変わらない = 向き・値・勝ち負けの手がかりが無い。csv の中身は逆になっている。"""
    for args, at in (((), T1 - 900), (("--fill",), T1 + 3700), (("--now",), T1 + 300)):
        text, side, win = [], [], []
        for how in (0, 1, 2):
            if lab.out.exists(): lab.out.unlink()
            if args == ("--fill",):
                lab.run(mirrored(T1 - 900, how)); rows = lab.rows(); [r.update(px_p16="", fade_win16="") for r in rows]
                with open(lab.out, "w", newline="", encoding="utf-8") as f: c = csv.DictWriter(f, M.COLS); c.writeheader(); c.writerows(rows)
            lab.run(mirrored(at, how), *args); d = lab.rows(); t = lab.text.out + lab.text.err; text.append(t); side.append([r["fade_side"] for r in d]); win.append([r["fade_win%s" % m] for r in d for m in ("15", "16", "60", "16r") if r["fade_win%s" % m]])
            assert t and len(d) == 7 and not re.search(BAD, t) and not any(str(r[k]) in t for r in d for k in r if k.startswith("px_") and r[k]) and not re.search(r"\d\.\d{4,}", t)
        assert text[0] == text[1] == text[2]
        assert all(x != y for x, y in zip(side[0], side[1]))
        if args != ("--now",): assert side[0] == side[2] and len(win[0]) == 25 and sum(x != y for x, y in zip(win[0], win[2])) >= 21      # 16 分の現実の建て(T より後どうし)も逆になる
def test_screen_with_split_seconds(lab):
    """上下の提示が別の秒になった日も、画面からは逆張りの側が分からない(遅れは上下とも出す)。15 分の倍率も出さない。"""
    split = 0
    for i in range(8):
        text = []
        for sign in (1, -1): lab.out.exists() and lab.out.unlink(); w = Deriv(T1 - 900, lat=0.3 + 0.07 * i, sign=sign); lab.run(w); text.append(lab.text.out + lab.text.err)
        at = [int(t + w.lat) - T1 for t, q, _ in w.log if is_quote(q, "frxAUDNZD", None, 16)]; line = [x for x in text[0].splitlines() if x.startswith("frxAUDNZD")][0]; split += at[0] != at[1]
        assert text[0] == text[1] and "15 分" not in line and "T + %d・%d 秒" % tuple(at) in line and lab.day(T1)["frxAUDNZD"]["t_utc"] not in text[0]
    assert split
def test_failures_do_not_leak(lab):
    for f in ("silent", "drop", "ContractBuyValidationError", "RateLimit"):
        if lab.out.exists(): lab.out.unlink()
        w = Deriv(T1 - 900, fault=lambda q, t: f if int(t * 10) % 7 == 0 else None); lab.run(w); text = lab.text.out + lab.text.err; assert not re.search(BAD, text) and not re.search(r"\d\.\d{4,}", text) and "0.50" not in text
def test_the_source_cannot_trade():
    s = open(os.path.join(HERE, "deriv_fix_quotes.py"), encoding="utf-8").read(); code = re.sub(r'"""[\s\S]*?"""|#.*', "", s); assert not re.search(r"buy|sell|authorize|token|loginid|password|api_key", code, re.I) and s.count("wss://") == 1 and "/ws/public" in s and "eval(" not in code

# ---------- 登録の文面だけから書いた数え方で、記録を読む ----------
def classify(r, T):
    """登録【記録した取引】の (1)〜(6)。元の欄だけを使う。"""
    if r is None: return "(1)"
    n = lambda k: float(r[k]) if r[k] != "" else None
    if n("px_m60") is None or n("px_fix") is None: return "(2)"
    if n("px_m60") == n("px_fix"): return "(3)"
    side = "put16" if n("px_fix") > n("px_m60") else "call16"
    if n(side) is None: return "(4)"
    if n("q16_start") is None or not 0 <= n("q16_start") - T <= 10: return "(5)"
    return "(6)" if n("px_p16") is None else "本"
def test_registered_day_classes(lab):
    quote_off = lambda q, t: "ContractBuyValidationError" if is_quote(q, None, None, 16) else None
    cases = {"本": dict(), "(4)": dict(fault=quote_off), "(1)": dict(down=lambda t: T1 - 50 < t < T1 + 400), "(5)": dict(down=lambda t: T1 - 50 < t < T1 + 14), "(6)": dict(down=lambda t: t > T1 + 60)}
    for want, kw in cases.items():
        if lab.out.exists(): lab.out.unlink()
        lab.run(Deriv(T1 - 900, **kw)); assert classify(lab.day(T1).get("frxAUDNZD"), T1) == want, want
def test_long_series_matches_the_formula(lab):
    """40 営業日ぶんを続けて記録し(夏時間の切り替えを含む)、登録の式で出し直した向き・倍率・勝ち負けが、プログラムの写しと全部同じ。鍵の重なりも無い。"""
    day = dt.date(2027, 3, 1); n = 0; wins = 0
    while n < 40:
        if day.weekday() < 5: T = int(M.london_fix_utc(day).timestamp()); lab.run(Deriv(T - 900, lat=0.05 + 0.05 * (n % 9))); r = lab.day(T)["frxAUDNZD"]; assert classify(r, T) == "本"; expect(Deriv(T), r, T); wins += int(r["fade_win16"]); n += 1
        day += dt.timedelta(days=1)
    rows = lab.rows(); assert len(rows) == 280 == len({(r["fix_utc"], r["symbol"]) for r in rows}) and 0 < wins < 40

# ---------- 2 人目の点検で足した確かめ ----------
def reply_with(change):
    """履歴の返事だけを書き換える、にせの接続。"""
    class X(WS):
        async def recv(s):
            r = json.loads(await super().recv())
            if "history" in r: change(r["history"])
            return json.dumps(r)
    return X
def test_interleaved_and_unnumbered_replies(lab):
    """別の番号の返事(別の値・別の倍率つき)と、番号の無い返事がどの依頼の前に来ても、1 日の全部の欄が正しい。番号の無い返事しか来なければ、使わずに時間切れ。"""
    w = Deriv(T1 - 900, fault=lambda q, t: "chatter"); lab.run(w); d = lab.day(T1); assert lab.rc == 0; [expect(w, d[s], T1) for s in ALL]
    class NoId(WS):
        async def send(s, m): await super().send(m); r = s.q[-1]; r.pop("req_id"); r.pop("echo_req"); s.q.append(None)
    w = lab.plug(Deriv(T1 + 100))
    for co in (lambda ws: M.quote(ws, "frxAUDNZD", "CALL", 16), lambda ws: M.tick_at(ws, "frxAUDNZD", T1)):
        with pytest.raises(asyncio.TimeoutError): asyncio.run(co(NoId(w)))
@pytest.mark.parametrize("change", [lambda h: h["times"].append(h["times"][-1] + 1), lambda h: h["times"].insert(0, h["times"][0] - 1), lambda h: h["prices"].insert(0, 9.9), lambda h: h["prices"].append(9.9), lambda h: h["prices"].clear(), lambda h: h.pop("times")])
def test_history_lengths_differ(lab, change):
    """時刻と値の数が違う返事からは、何も取らない(1 つずれた秒の値が黙って入るのを防ぐ)。"""
    w = lab.plug(Deriv(T1 + 900)); X = reply_with(change); go = lambda co: asyncio.run(co(X(w)))
    assert go(lambda ws: M.tick_at(ws, "frxAUDNZD", T1)) == (None, None) and go(lambda ws: M.tick_after(ws, "frxAUDNZD", T1, T1 + 20)) is None
def test_bad_history_leaves_cells_empty_then_later_round_reads(lab):
    """T の時の履歴だけ数がずれていた日: 空のまま残り、次の回に正しい秒の値が入る。"""
    w = Deriv(T1 - 900); lab.plug(w)
    def bad(h):
        if w.t < T1 + 300: h["times"] = [x + 1 for x in h["times"]] + [h["times"][-1] + 2]
    M.connect = lambda: reply_with(bad)(w); assert M.main([]) == 0; [expect(w, r, T1) for r in lab.rows()]; assert len(lab.rows()) == 7
def test_tick_after_needs_ticks_back_to_the_quote(lab):
    """返った並びが提示の秒まで届いていない時(件数が少なくても)は、最初のティックか分からないので使わない。提示の秒ちょうどのティックは使わず、1 秒後のものを使う。"""
    q = T1 + 3; w = lab.plug(Deriv(T1 + 900)); X = reply_with(lambda h: h.update(times=h["times"][-15:], prices=h["prices"][-15:]))
    assert asyncio.run(M.tick_after(X(w), "frxAUDNZD", q, q + 20)) is None and ask(w, lambda ws: M.tick_after(ws, "frxAUDNZD", q, q + 20)) == w.px("frxAUDNZD", q + 1)
    X = reply_with(lambda h: h.update(times=h["times"][:-3] + h["times"][:-4:-1])); assert asyncio.run(M.tick_after(X(w), "frxAUDNZD", q, q + 20)) is None      # 時刻が順に並んでいない
def test_tick_exactly_at_and_one_second_later(lab):
    """T ちょうどのティックは T の値。T + 1 秒のティックしか無い所では、T − 1 秒のものを取り、1 秒後のものは取らない。"""
    w = lab.plug(Deriv(T1 + 900)); f = lambda: ask(w, lambda ws: M.tick_at(ws, "frxAUDNZD", T1)); assert f() == (w.px("frxAUDNZD", T1), 0); w.miss = {T1}; assert f() == (w.px("frxAUDNZD", T1 - 1), 1)
@pytest.mark.parametrize("ct", ["CALL", "PUT"])
def test_one_side_refused(lab, ct):
    """16 分の片側だけ断られた日: もう片側は残る。断られたのが逆張り側なら q16_start・px_e16・px_x16 は空((4) 提示なし)、反対側なら「本」。向きに依らず正しい。"""
    got = set()
    for sign in (1, -1):
        if lab.out.exists(): lab.out.unlink()
        w = Deriv(T1 - 900, sign=sign, fault=lambda q, t: "ContractBuyValidationError" if is_quote(q, "frxAUDNZD", ct, 16) else None); lab.run(w); r = lab.day(T1)["frxAUDNZD"]; other = {"CALL": "put16", "PUT": "call16"}[ct]
        assert r[ct.lower() + "16"] == "" and r[other]; same = r["fade_side"] == ct; got.add(same); assert classify(r, T1) == ("(4)" if same else "本") and [bool(r[k]) for k in ("q16_start", "px_e16", "px_x16", "fade_payout16", "fade_win16r")] == [not same] * 5 and float(r["px_p16"]) == w.px("frxAUDNZD", T1 + 960)
    assert got == {True, False}
def test_no_move_day_through_fill(lab):
    """px_fix = px_m60 の日: 向き・勝ち負けはどれも空のまま、--fill の後も変わらない。扱いは (3)。"""
    w = Deriv(T1 - 900); w.px = lambda sym, e: BASE[sym] if e <= T1 else BASE[sym] + 0.001; lab.run(w); a = lab.out.read_bytes(); r = lab.day(T1)["frxAUDNZD"]
    assert classify(r, T1) == "(3)" and not any(r[k] for k in r if k.startswith("fade") or k == "pre_dir") and r["px_p16"] and r["q16_start"]; w2 = Deriv(T1 + 3700); w2.px = w.px; lab.run(w2, "--fill"); assert lab.out.read_bytes() == a
def test_connection_lost_after_the_first_symbol(lab):
    """AUDNZD の後で切れて 30 秒つながらない: AUDNZD は変わらず「本」、残りの 6 通貨も読める。"""
    for T in (T1, TME):
        cut = []
        def down(t): return bool(cut) and cut[0] <= t < cut[0] + 30
        def f(q, t):
            if q.get("underlying_symbol") == "frxEURNZD" and not cut: cut.append(t); return "drop"
        w = Deriv(T - 900, fault=f, down=down); lab.run(w); d = lab.day(T); assert set(d) == set(ALL) and int(d["frxAUDNZD"]["q16_start"]) - T == 2 and int(d["frxEURNZD"]["q16_start"]) - T >= 30; [expect(w, d[s], T) for s in ALL]
def test_start_21_minutes_early_and_31_seconds_late(lab):
    w = Deriv(T1 - 1260); lab.run(w); assert lab.rc == 0 and int(lab.day(T1)["frxAUDNZD"]["q16_start"]) - T1 == 2; lab.out.unlink()
    w = Deriv(T1 + 31); lab.run(w); assert lab.rc == 1 and not lab.out.exists() and not any(is_quote(q) for _, q, _ in w.log)
    w = Deriv(T1 + 12); lab.run(w); r = lab.day(T1)["frxAUDNZD"]; assert classify(r, T1) == "(5)"; expect(w, r, T1)       # T + 12 秒の起動は残るが、登録の (5) で落ちる
def test_saturday_start(lab):
    for at in (S(2027, 1, 2, 15, 45), S(2027, 1, 2, 16), S(2027, 7, 31, 14, 45), S(2027, 1, 30, 16, 5)): w = Deriv(at); lab.run(w); assert lab.rc == 1 and not lab.out.exists() and not any(is_quote(q) for _, q, _ in w.log)
def test_old_program_rows_on_the_same_day(lab):
    """古い 21 列の版が同じ日の AUDNZD と EURUSD を先に書いていた: その値は変えず、ほかの 5 通貨を足す。q16_start は作らない(扱いは (5))。"""
    w = Deriv(T1 - 900); lab.run(w); full = lab.day(T1); old = [dict({k: full[s][k] for k in OLD21.split(",")}, px_p16="", fade_win16="", px_p60="", fade_win60="") for s in ("frxAUDNZD", "frxEURUSD")]
    with open(lab.out, "w", newline="", encoding="utf-8") as f: c = csv.DictWriter(f, OLD21.split(",")); c.writeheader(); c.writerows(old)
    w = Deriv(T1 - 900); lab.run(w); d = lab.day(T1); assert len(lab.rows()) == 7 and set(d) == set(ALL) and not any(is_quote(q, s) for _, q, _ in w.log for s in ("frxAUDNZD", "frxEURUSD"))
    for o in old: assert all(d[o["symbol"]][k] == v for k, v in o.items() if v) and d[o["symbol"]]["note"] == ""
    r = d["frxAUDNZD"]; assert r["q16_start"] == r["px_e16"] == r["t_utc"] == "" and float(r["px_p16"]) == w.px("frxAUDNZD", T1 + 960) and classify(r, T1) == "(5)"
def test_leftover_tmp_file(lab):
    """前の起動が書きかけの .tmp を残していても、読まず、混ぜず、書き終わりに消える。"""
    lab.out.write_bytes(OLDCSV); p = str(lab.out) + ".tmp"; open(p, "wb").write(b"fix_utc,symb\xff" * 5000); w = Deriv(T1 - 900); lab.run(w); assert len(lab.rows()) == 11 and not os.path.exists(p); [expect(w, r, T1) for r in lab.rows()[4:]]
def test_settle_twice(lab):
    """判定の値の読み取りを 2 回呼んでも(2 回目は別の値を返す配信でも)csv は 1 文字も変わらず、もう聞きもしない。"""
    lab.run(Deriv(T1 - 900)); a = lab.out.read_bytes(); rows = lab.rows(); w = lab.plug(Deriv(T1 + 3700, sign=-1)); assert M.refill(rows) == 0 == M.refill(rows, "fill") and lab.out.read_bytes() == a and not w.log
def test_fill_ignores_yesterday(lab):
    """昨日と今日の両方に空がある: 今日のものだけ埋め、昨日の行は 1 文字も変えない。"""
    T0 = T1 - 86400; blank(lab, T0, {"frxAUDNZD": ("px_p16", "px_fix")}); y = lab.rows(); w = Deriv(T1 - 900); lab.run(w); rows = lab.rows(); rows[7].update(px_p16="", fade_win16="", age_p16="")
    with open(lab.out, "w", newline="", encoding="utf-8") as f: c = csv.DictWriter(f, M.COLS); c.writeheader(); c.writerows(rows)
    lab.run(Deriv(T1 + 3700), "--fill"); r = lab.rows(); assert r[:7] == y and len(r) == 14; expect(w, r[7], T1, note="fill")
@pytest.mark.parametrize("day,h", [((2027, 3, 26), 16), ((2027, 3, 29), 15), ((2027, 3, 30), 15), ((2027, 10, 29), 15), ((2027, 11, 1), 16)])
def test_clock_change_days_and_the_wrong_hour(lab, day, h):
    """夏時間の前後の日: 正しい T で全部の欄が合い、1 時間ちがう時刻に起動したら何も書かない(片側は 45 分前より早い、片側は 45 分遅れ)。"""
    T = S(*day, h); w = Deriv(T - 900); lab.run(w); d = lab.day(T); assert lab.rc == 0 and set(d) == set(ALL); [expect(w, d[s], T) for s in ALL]; lab.out.unlink()
    for x in (-3600 - 900, 3600 - 900): w = Deriv(T + x); lab.run(w); assert lab.rc == 1 and not lab.out.exists() and not any(is_quote(q) for _, q, _ in w.log)
def test_gate_rows_t_utc_covers_late_retries(lab):
    """月末の日、門の 60 分を聞き直して入れた倍率も、読んだ時刻は必ず窓(16:00:00〜16:09:59)の中。t_utc も窓の中で、note は空。"""
    w = Deriv(TME - 900, lat=0.7, fault=lambda q, t: "ContractBuyValidationError" if is_quote(q, None, None, 60) and t < TME + 200 else None); lab.run(w); d = lab.day(TME)
    at = [t + w.lat for t, q, f in w.log if is_quote(q, None, None, 60) and f is None and q["underlying_symbol"] in M.GATE]; assert len(at) == 10 and max(at) < TME + 600 and all(d[s]["call60"] == "1.819" and d[s]["put60"] == "1.818" and d[s]["note"] == "" and "2027-01-29 16:00:00" <= d[s]["t_utc"] <= "2027-01-29 16:09:59" for s in M.GATE)
