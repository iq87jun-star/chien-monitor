"""deriv_probe.py の確かめ(通信しない。にせの接続と、にせの時計だけを使う)。
走らせ方(このフォルダに __pycache__ や .pytest_cache を残さない形):
  PYTHONDONTWRITEBYTECODE=1 python3 -B -m pytest -p no:cacheprovider -q test_deriv_probe.py
"""
import asyncio, csv, datetime as dt, json, os, sys, time
import pytest
import deriv_probe as D

def U(*a): return dt.datetime(*a, tzinfo=D.UTC)
def names(now, **kw): return [d.name for d in D.due_specs(now, **kw)]
ROLL = ["roll240", "roll330", "roll360", "roll480"]; NAKANE = ["nakane16", "nakane", "nakane20"]

# ---------- 今までの確かめ(名前と形は同じ) ----------
def test_next_eod_and_due():
    n = U(2026, 12, 15, 17, 0, 5)
    assert D.next_eod(n) == U(2026, 12, 15, 21, 0)
    assert D.next_eod(U(2026, 12, 15, 20, 50)).day == 16          # 満期まで 15 分を切ったら翌日
    assert D.next_eod(U(2026, 12, 15, 23, 0)) == U(2026, 12, 16, 21, 0)
    assert [s[0] for s in D.due_specs(n)] == ["night02", "night02_fix"] and D.due_specs(U(2026, 12, 15, 12, 0)) == []
    assert [s[0] for s in D.due_specs(U(2026, 12, 15, 0, 54))] == NAKANE and len(D.due_specs(n, all_=True)) == len(D.SPECS)
    assert [(d.name, d.syms, d.form) for d in D.due_specs(n)] == [("night02", ("frxUSDJPY", "frxAUDJPY"), ("eod",)), ("night02_fix", ("frxUSDJPY", "frxAUDJPY"), ("min", 240, 240))]

def b_exp(n): return int(U(2026, 12, 15, 21, 0).timestamp())

def test_body_and_row():
    n = U(2026, 12, 15, 17, 0)
    b = D.body_for("frxUSDJPY", "CALL", ("eod",), n); assert b["date_expiry"] == int(U(2026, 12, 15, 21, 0).timestamp()) and "duration" not in b
    b = D.body_for("frxUSDJPY", "PUT", ("min", 15), n); assert b["duration"] == 15 and b["duration_unit"] == "m" and "date_expiry" not in b
    r = D.row_for(n, "night02", "frxUSDJPY", "CALL", {"proposal": {"ask_price": 10.0, "payout": 17.85, "spot": 161.4, "date_expiry": b_exp(n), "validation_params": {"payout": {"max": "100.00"}, "stake": {"min": "0.50"}}}})
    assert r[8] == 1.785 and r[5] == 240 and r[10] == "100.00" and r[-1] == "" and len(r) == 13
    assert r[:5] == ["2026-12-15 17:00:00", "night02", "frxUSDJPY", "CALL", "2026-12-15 21:00"] and r[6:8] == [10.0, 17.85] and r[9] == 161.4 and r[11] == "0.50"
    assert "nope" in D.row_for(n, "x", "s", "CALL", {"error": {"message": "nope"}})[-1] and D.row_for(n, "x", "s", "CALL", None)[-1] == "no response"
    assert D.row_for(n, "x", "s", "CALL", {"proposal": {"ask_price": "10.00", "payout": "18.19"}})[8] == 1.819      # 文字で返ってきても倍率を出す

def test_ref_minutes():
    assert D.ref_minutes(("eod",)) == 240 and D.ref_minutes(("min", 15)) == 25 and D.ref_minutes(("min", 60)) is None and len(D.COLS) == 15
def test_fix_ref():
    assert D.ref_minutes(("min", 60, 240)) == 240 and D.ref_minutes(("min", 15)) == 25 and D.ref_minutes(("min", 60)) is None
    assert D.body_for("frxUSDJPY", "CALL", ("min", 360, 240), U(2026, 12, 15, 15, 0))["duration"] == 360

# ---------- 依頼の中身(16 分・330 分・USDMXN) ----------
def test_new_bodies():
    n = U(2026, 12, 30, 0, 55)
    assert D.body_for("frxUSDJPY", "PUT", ("min", 16, 25), n) == {"proposal": 1, "amount": 10, "basis": "stake", "contract_type": "PUT", "currency": "USD", "underlying_symbol": "frxUSDJPY", "duration": 16, "duration_unit": "m"}
    assert D.body_for("frxUSDMXN", "CALL", ("min", 330, 240), n) == {"proposal": 1, "amount": 10, "basis": "stake", "contract_type": "CALL", "currency": "USD", "underlying_symbol": "frxUSDMXN", "duration": 330, "duration_unit": "m"}
    sp = {s.name: s for s in D.SPECS}
    assert [sp[k].form for k in ROLL] == [("min", 240, 240), ("min", 330, 240), ("min", 360, 240), ("min", 480, 240)]
    assert all(sp[k].syms == ("frxUSDJPY", "frxEURJPY", "frxGBPJPY", "frxAUDJPY", "frxUSDCHF", "frxGBPCHF", "frxUSDMXN", "frxEURUSD") and sp[k].days == (0, 1, 2, 3) for k in ROLL)
    assert [sp[k].form[1] for k in NAKANE] == [16, 15, 20] and all(sp[k].syms == D.JPY4 and sp[k].put_first and sp[k].offset == 0 and D.ref_minutes(sp[k].form) == 25 for k in NAKANE)
    assert sp["long330"].form == ("min", 330, 240) and sp["long360"].form == ("min", 360, 240) and sp["long330"].syms == D.JPY4 and sp["long330"].when == (7, 0)
    assert sp["fix_pre_s"].form == sp["fix_pre_w"].form == ("min", 60) and sp["fix_pre_s"].syms == sp["fix_pre_w"].syms == ("frxEURUSD", "frxGBPUSD", "frxAUDUSD", "frxUSDCHF")
    assert len({s.name for s in D.SPECS}) == len(D.SPECS) == 20
    assert D.ref_minutes(("min", 16, 25)) == 25 and D.ref_minutes(("min", 330, 240)) == 240

# ---------- 夏時間 ----------
def test_dst_edges():
    d = dt.date
    assert [D.us_dst(x) for x in (d(2026, 3, 7), d(2026, 3, 8), d(2026, 10, 31), d(2026, 11, 1), d(2027, 3, 13), d(2027, 3, 14), d(2027, 11, 6), d(2027, 11, 7))] == [False, True, True, False, False, True, True, False]
    assert [D.uk_dst(x) for x in (d(2026, 10, 24), d(2026, 10, 25), d(2027, 3, 27), d(2027, 3, 28), d(2027, 10, 30), d(2027, 10, 31))] == [True, False, False, True, True, False]
    assert D.roll_hm(d(2026, 12, 28)) == (20, 50) and D.roll_hm(d(2027, 6, 14)) == (19, 50) and D.roll_hm(d(2027, 3, 15)) == (19, 50) and D.roll_hm(d(2027, 11, 8)) == (20, 50)

def test_dst_against_zoneinfo():
    """定刻の UTC の時刻を、時間帯のデータ(あれば)と 2012〜2032 年の全部の日で突き合わせる。"""
    zoneinfo = pytest.importorskip("zoneinfo")
    try: ny = zoneinfo.ZoneInfo("America/New_York"); ldn = zoneinfo.ZoneInfo("Europe/London")
    except Exception: pytest.skip("時間帯のデータが無い")
    sp = {s.name: s for s in D.SPECS}; day = dt.date(2012, 1, 1); n = 0
    while day <= dt.date(2032, 12, 31):
        if day.weekday() < 4:      # NY の月〜木: NY 17:00 の 70 分前
            want = (dt.datetime(day.year, day.month, day.day, 17, 0, tzinfo=ny) - dt.timedelta(minutes=70)).astimezone(D.UTC)
            assert D.target_of(sp["roll240"], day) == want == D.target_of(sp["roll480"], day), day
            assert want.date() == day      # UTC の日付と NY の日付は同じ
        else: assert D.target_of(sp["roll240"], day) is None
        if day.weekday() < 5:      # ロンドン 15:00
            want = dt.datetime(day.year, day.month, day.day, 15, 0, tzinfo=ldn).astimezone(D.UTC)
            got = [D.target_of(sp[k], day) for k in ("fix_pre_s", "fix_pre_w")]
            assert got == ([want, None] if want.hour == 14 else [None, want]), day
        n += 1; day += dt.timedelta(days=1)
    assert n == 7671

# ---------- どの時刻・どの曜日に、どの形が出るか ----------
def test_roll_due_winter():
    mon = U(2026, 12, 28, 20, 50)      # 月曜(米国は冬時間)→ 20:50 UTC
    assert mon.weekday() == 0 and names(mon) == ROLL
    assert names(mon - dt.timedelta(minutes=12)) == ROLL and names(mon - dt.timedelta(minutes=12, seconds=1)) == []      # 前は 12 分まで
    assert names(mon + dt.timedelta(minutes=8)) == ROLL and names(mon + dt.timedelta(minutes=8, seconds=1)) == []        # 後は 8 分まで
    assert names(U(2026, 12, 28, 19, 50)) == ["uj05", "uj05_fix"]       # 冬の 19:50 はロールの時刻ではない(20:00 の形の 10 分前)
    assert [names(U(2026, 12, 28 + i, 20, 50)) == ROLL for i in range(4)] == [True] * 4                                  # 月〜木(12/28〜12/31)
    assert names(U(2027, 1, 1, 20, 50)) == [] and names(U(2027, 1, 2, 20, 50)) == [] and names(U(2027, 1, 3, 20, 50)) == []   # 金・土・日は出ない

def test_roll_due_summer():
    mon = U(2027, 6, 14, 19, 50)       # 月曜(米国は夏時間)→ 19:50 UTC
    assert mon.weekday() == 0 and names(mon - dt.timedelta(minutes=10)) == ROLL
    assert names(mon) == ["uj05", "uj05_fix"] + ROLL                    # 夏は 20:00 の形の 10 分前にも当たる(今までどおり 12 分前から読む)
    assert names(U(2027, 6, 14, 20, 0)) == ["uj05", "uj05_fix"]         # 20:00 の起動はロールを拾わない(10 分後 > 8 分)
    assert names(U(2027, 6, 14, 20, 50)) == []                          # 夏の 20:50 には出ない
    assert [bool(set(ROLL) & set(names(U(2027, 6, 14 + i, 19, 45)))) for i in range(7)] == [True, True, True, True, False, False, False]
    # 米国だけ夏時間の週(2027-03-15〜、英国は 03-28 から)と、英国だけ冬時間に戻った週(2027-11-01〜、米国は 11-07 まで夏時間)
    assert names(U(2027, 3, 15, 19, 45)) == ROLL and names(U(2027, 3, 15, 15, 0)) == ["uj00", "uj00_fix", "fix_pre_w"] and names(U(2027, 3, 15, 14, 0)) == []
    assert names(U(2027, 11, 1, 19, 45)) == ROLL and names(U(2027, 11, 1, 15, 0)) == ["uj00", "uj00_fix", "fix_pre_w"] and names(U(2027, 11, 8, 20, 45)) == ROLL

def test_fix_pre_auto():
    assert names(U(2026, 12, 29, 15, 0)) == ["uj00", "uj00_fix", "fix_pre_w"] and names(U(2026, 12, 29, 14, 0)) == []      # 冬: 15:00 に fix_pre_w だけ
    assert names(U(2027, 6, 15, 14, 0)) == ["fix_pre_s"] and names(U(2027, 6, 15, 15, 0)) == ["uj00", "uj00_fix"]         # 夏: 14:00 に fix_pre_s だけ
    assert names(U(2027, 1, 29, 15, 5)) == ["uj00", "uj00_fix", "fix_pre_w"] and names(U(2027, 3, 31, 13, 50)) == ["fix_pre_s"]   # 月末の例(1 月は冬、3 月は夏)
    assert names(U(2026, 12, 29, 16, 0)) == ["fix_post_w"] == names(U(2027, 6, 15, 16, 0))                               # fix_post_w は今までどおり 16:00 固定
    assert names(U(2027, 1, 30, 15, 0)) == [] and names(U(2027, 6, 13, 14, 0)) == []                                     # 土日

def test_tokyo_long_and_old_times():
    for day in range(28, 32): assert names(U(2026, 12, day, 0, 55)) == NAKANE                    # 月〜木
    assert names(U(2027, 1, 1, 0, 55)) == NAKANE and names(U(2027, 1, 2, 0, 55)) == [] and names(U(2027, 1, 3, 0, 55)) == []   # 金は出る、土日は出ない
    assert names(U(2026, 12, 30, 0, 43)) == NAKANE and names(U(2026, 12, 30, 0, 42, 59)) == [] and names(U(2026, 12, 30, 1, 7)) == NAKANE and names(U(2026, 12, 30, 1, 7, 1)) == []
    assert names(U(2026, 12, 30, 7, 0)) == ["long330", "long360"] == names(U(2027, 6, 16, 7, 10)) and names(U(2026, 12, 30, 7, 13)) == [] and names(U(2027, 1, 2, 7, 0)) == []
    old = {(15, 0): ["uj00", "uj00_fix", "fix_pre_w"], (17, 0): ["night02", "night02_fix"], (20, 0): ["uj05", "uj05_fix"], (23, 0): ["ea08"], (16, 0): ["fix_post_w"]}
    for (h, m), want in old.items(): assert names(U(2026, 12, 29, h, m)) == want and names(U(2026, 12, 29, h, m + 4)) == want     # 数分遅れの起動でも同じ

# ---------- 聞く順・待つ時刻・上限 ----------
def test_plan_tokyo_order():
    now = U(2026, 12, 30, 0, 55, 1); g = D.plan(now)
    assert len(g) == 1 and g[0][0] == now and len(g[0][1]) == 24 and D.n_requests(g) == 24
    it = g[0][1]
    assert [(i.spec, i.sym, i.ct, i.form[1]) for i in it[:4]] == [("nakane16", s, "PUT", 16) for s in D.JPY4]           # 16 分の PUT が 4 通貨ぶん最初
    assert [(i.spec, i.sym, i.ct) for i in it[4:8]] == [("nakane16", s, "CALL") for s in D.JPY4]
    assert [(i.spec, i.ct) for i in it[8:16]] == [("nakane", "PUT")] * 4 + [("nakane", "CALL")] * 4 and [(i.spec, i.ct) for i in it[16:]] == [("nakane20", "PUT")] * 4 + [("nakane20", "CALL")] * 4
    assert {D.ref_key(i) for i in it} == {(s, int(U(2026, 12, 30, 0, 30).timestamp())) for s in D.JPY4}                  # 前の値は 00:30:00(定刻の 25 分前)。起動が遅れても同じ
    assert {D.ref_key(i)[1] for i in D.plan(U(2026, 12, 30, 0, 47), wait=True)[0][1]} == {int(U(2026, 12, 30, 0, 30).timestamp())}
    assert len({D.req_key(i) for i in it}) == 24                                                                         # 15 分(今までの nakane)を 2 度聞かない

def test_plan_roll_order():
    now = U(2026, 12, 28, 20, 50, 3); g = D.plan(now); it = g[0][1]
    assert len(g) == 1 and len(it) == 64 == D.n_requests(g) <= D.MAX_PROPOSALS
    for j, name in enumerate(ROLL):      # 240 分 → 330 分 → 360 分 → 480 分。それぞれ 8 通貨を CALL・PUT の順
        assert [(i.spec, i.sym, i.ct) for i in it[16 * j:16 * j + 16]] == [(name, s, c) for s in D.ROLL8 for c in ("CALL", "PUT")]
    assert {D.ref_key(i) for i in it} == {(s, int(U(2026, 12, 28, 16, 50).timestamp())) for s in D.ROLL8}                # 前の値は定刻の 240 分前。通貨ごとに 1 つ

def test_wait_times():
    t = U(2026, 12, 30, 0, 55)
    assert [x for x, _ in D.plan(U(2026, 12, 30, 0, 45, 10), wait=True)] == [t]                                         # 仲値: 00:55:00 ちょうど
    assert [x for x, _ in D.plan(U(2026, 12, 30, 0, 43), wait=True)] == [t] and D.plan(U(2026, 12, 30, 0, 42, 59), wait=True) == []   # 12 分より前は対象外
    assert [x for x, _ in D.plan(U(2026, 12, 30, 0, 45, 10))] == [U(2026, 12, 30, 0, 45, 10)]                          # --wait なし: 今すぐ(今までと同じ)
    assert [x for x, _ in D.plan(U(2026, 12, 30, 0, 55, 3), wait=True)] == [U(2026, 12, 30, 0, 55, 3)]                 # 定刻を過ぎていたら今すぐ
    assert [x for x, _ in D.plan(U(2026, 12, 28, 20, 40), wait=True)] == [U(2026, 12, 28, 20, 50, 2)]                  # ロール: 定刻 + 2 秒
    assert [x for x, _ in D.plan(U(2026, 12, 28, 20, 50, 1), wait=True)] == [U(2026, 12, 28, 20, 50, 2)]
    assert [x for x, _ in D.plan(U(2026, 12, 28, 20, 50, 2), wait=True)] == [U(2026, 12, 28, 20, 50, 2)] and [x for x, _ in D.plan(U(2026, 12, 28, 20, 51), wait=True)] == [U(2026, 12, 28, 20, 51)]
    assert [x for x, _ in D.plan(U(2027, 1, 29, 14, 52), wait=True, only=["fix_pre_s", "fix_pre_w"])] == [U(2027, 1, 29, 15, 0, 2)]
    assert [x for x, _ in D.plan(U(2026, 12, 30, 0, 45), wait=True, all_=True)] == [U(2026, 12, 30, 0, 45)]            # --all は待たない
    sp = {s.name: s for s in D.SPECS}; d = D.Due("nakane16", D.JPY4, ("min", 16, 25), t, sp["nakane16"])
    assert D.read_time(d, U(2026, 12, 30, 0, 50), True) == t and D.read_time(d, U(2026, 12, 30, 0, 50), False) == U(2026, 12, 30, 0, 50) and D.read_time(d, t, True) == t
    assert D.read_time(D.Due("x", (), ("eod",), None, sp["uj00"]), t, True) == t

def test_wait_summer_two_groups():
    g = D.plan(U(2027, 6, 14, 19, 49), wait=True)      # 夏: ロール(19:50:02)の後に 20:00 の形(20:00:02)
    assert [x for x, _ in g] == [U(2027, 6, 14, 19, 50, 2), U(2027, 6, 14, 20, 0, 2)]
    assert [len(i) for _, i in g] == [64, 4] and D.n_requests(g) == 68 and {i.spec for i in g[1][1]} == {"uj05", "uj05_fix"}
    assert [x for x, _ in D.plan(U(2027, 6, 14, 19, 49), wait=True, only=ROLL)] == [U(2027, 6, 14, 19, 50, 2)]
    assert [x for x, _ in D.plan(U(2027, 6, 14, 19, 42), wait=True)] == [U(2027, 6, 14, 19, 50, 2)]                    # 8 分前の起動ならロールだけ

def test_pace_wait():
    assert D.pace_wait([], 100.0) == 0.0 and D.pace_wait(list(range(69)), 69.0) == 0.0
    assert D.pace_wait([0.0] * 70, 30.0) == 30.0 and D.pace_wait([0.0] * 70, 60.0) == 0.0                               # 60 秒に 70 回まで
    assert D.pace_wait([float(i) for i in range(70)], 69.5) == 0.0 and D.pace_wait([i / 2 for i in range(70)], 35.0) == 25.0
    assert D.pace_wait([0.0, 1.0, 2.0], 2.5, per_min=2, span=10.0) == 8.5 and D.PER_MIN <= 70 < 80 and D.MAX_PROPOSALS == 70

def test_clock_note():
    assert "+0.2〜+0.9 秒(3 本)" in D.clock_note([0.2, 0.5, 0.9]) and "ずれ" not in D.clock_note([0.2, 0.9]) and "ずれが大きい" in D.clock_note([0.2, 12.0]) and "ずれが大きい" in D.clock_note([-7.5])

def test_cap_only_sym_and_duplicates():
    now = U(2026, 12, 29, 12, 0); full = D.plan(now, all_=True, cap=10 ** 9); g = D.plan(now, all_=True)
    assert len(full) == 1 and len(full[0][1]) == sum(2 * len(s.syms) for s in D.SPECS) and D.n_requests(g) == D.MAX_PROPOSALS < D.n_requests(full)
    keys = [D.req_key(i) for i in full[0][1]]; assert len(set(keys)) < len(keys)                                        # --all では同じ依頼が重なる(USDJPY の eod など)→ 1 度だけ出す
    assert D.n_requests(D.plan(now, all_=True, cap=12)) == 12 and D.plan(now, all_=True, cap=0) == []
    g = D.plan(now, all_=True, only=["nakane16", "roll240", "roll330"], syms=["frxUSDJPY", "frxUSDMXN"])
    assert [(i.spec, i.sym, i.ct) for i in g[0][1]] == [("nakane16", "frxUSDJPY", "PUT"), ("nakane16", "frxUSDJPY", "CALL")] + [(n, s, c) for n in ("roll240", "roll330") for s in ("frxUSDJPY", "frxUSDMXN") for c in ("CALL", "PUT")]
    g = D.plan(now, all_=True, only=["uj00", "night02", "uj05"])      # 同じ依頼(USDJPY の eod)は 1 回、行は形ごとに残す
    assert len(g[0][1]) == 8 and D.n_requests(g) == 4 and {D.ref_key(i)[1] for i in g[0][1]} == {int(now.timestamp()) - 240 * 60}

def test_week_scan_no_duplicates_and_under_cap():
    """4 つの週(冬・夏・米国だけ夏・英国だけ冬)の全部の分で: 上限以内、同じ依頼なし、前の値は過去、読む時刻は起動の 12 分 2 秒後まで。"""
    seen = set()
    for start in (U(2026, 12, 28), U(2027, 6, 14), U(2027, 3, 15), U(2027, 11, 1)):
        for m in range(7 * 1440):
            now = start + dt.timedelta(minutes=m, seconds=m % 60)
            for wait in (False, True):
                g = D.plan(now, wait=wait)
                if not g: continue
                keys = [D.req_key(i) for _, items in g for i in items]
                assert len(keys) == len(set(keys)) and len(keys) <= D.MAX_PROPOSALS, now
                for t, items in g:
                    assert now <= t <= now + dt.timedelta(minutes=12, seconds=2) and (wait or t == now), now
                    for i in items:
                        seen.add(i.spec); rk = D.ref_key(i)
                        assert rk is None or rk[1] < now.timestamp() - 10 * 60, now
                assert now.weekday() < 5, now
    assert seen == {s.name for s in D.SPECS} - set(D.OPT_IN)      # どの形も、どこかの週で出る(fix_pre_s は夏、fix_pre_w は冬)。OPT_IN の形は、名前を挙げないと出ない

def test_after330_only_when_named():
    """仲値の直後の 330 分(Q290)は、名前を挙げた時だけ 00:55:05 に 8 本。名前を挙げない起動と、門の読み取りの起動には混ざらない。"""
    t = U(2027, 1, 4, 0, 47); assert D.OPT_IN == ("after330",)
    g = D.plan(t, wait=True, only=["after330"]); assert [x for x, _ in g] == [U(2027, 1, 4, 0, 55, 5)] and D.n_requests(g) == 8
    assert [(i.sym, i.ct, i.form) for i in g[0][1]] == [(s, c, ("min", 330)) for c in ("PUT", "CALL") for s in D.JPY4] and all(D.ref_key(i) is None for i in g[0][1])
    for kw in ({}, {"only": NAKANE}): assert {i.spec for _, items in D.plan(t, wait=True, **kw) for i in items} == set(NAKANE)
    assert D.plan(U(2027, 1, 2, 0, 50), wait=True, only=["after330"]) == [] and D.plan(U(2027, 1, 4, 0, 42), wait=True, only=["after330"]) == []      # 土曜・早すぎる起動

# ---------- 通信のにせもの(時計も作りもの)で、聞く順・時刻・行を確かめる ----------
class Clock:
    def __init__(self, t): self.t = t; self.slept = []
    def now(self): return self.t
    async def sleep(self, s): self.slept.append(s); self.t += dt.timedelta(seconds=s)

class FakeWS:
    def __init__(self, clock, lag=0.2, rule=None, die_after=None): self.c = clock; self.lag = lag; self.rule = rule; self.log = []; self.pending = []; self.closed = False; self.born = clock.t; self.die_after = die_after
    async def send(self, s):
        if self.closed or (self.die_after is not None and len(self.log) >= self.die_after): raise ConnectionError("closed")
        b = json.loads(s); self.log.append((self.c.t, b)); self.pending.append(b)
    async def recv(self):
        if not self.pending: raise asyncio.TimeoutError()
        b = self.pending.pop(0); self.c.t += dt.timedelta(seconds=self.lag)
        r = self.rule(b) if self.rule else None
        if isinstance(r, Exception): raise r
        return json.dumps(r if r is not None else reply(b, self.c.t))
    async def close(self): self.closed = True

def reply(b, t):
    if "ticks_history" in b: return {"req_id": b["req_id"], "msg_type": "history", "history": {"prices": [100.0 + len(b["ticks_history"])], "times": [int(b["end"])]}}
    exp = b.get("date_expiry") or int(t.timestamp()) + b["duration"] * 60
    return {"req_id": b["req_id"], "msg_type": "proposal", "proposal": {"ask_price": 10.0, "payout": 18.18 if b["contract_type"] == "PUT" else 18.19, "spot": 161.9, "date_expiry": exp, "date_start": int(t.timestamp()), "spot_time": int(t.timestamp()),
                                                                     "validation_params": {"payout": {"max": "100.00"}, "stake": {"min": "0.50"}}}}

def run_group(now, read_plan, lag=0.2, rule=None, fail_connect=0, die_after=None):
    c = Clock(now); made = []; state = {"rid": 0, "sent": [], "refs": {}}; out = []
    async def connect():
        if len(made) < fail_connect: made.append(None); raise OSError("refused")
        made.append(FakeWS(c, lag, rule, die_after if not [w for w in made if w] else None)); return made[-1]      # die_after = 最初の接続だけ、その数の依頼の後に切れる
    for read_at, items in read_plan:
        rows = []; asyncio.run(D.read_group(read_at, items, rows, state, connect, now_fn=c.now, sleep=c.sleep)); out.append(rows)
    return c, [w for w in made if w], out, state

def test_read_group_tokyo_wait():
    start = U(2026, 12, 30, 0, 47, 10); T = U(2026, 12, 30, 0, 55); g = D.plan(start, wait=True)
    c, wss, (rows,), state = run_group(start, g); log = wss[0].log
    assert len(wss) == 1 and wss[0].closed and wss[0].born == T - dt.timedelta(seconds=D.PRECONNECT_S) == U(2026, 12, 30, 0, 54, 30)      # 30 秒前に接続
    hist = [(t, b) for t, b in log if "ticks_history" in b]; prop = [(t, b) for t, b in log if "proposal" in b]
    assert len(hist) == 4 and len(prop) == 24 and log[:4] == hist                                                       # 前の値 4 つは定刻より前に聞き終える
    at = [round((t - T).total_seconds(), 2) for t, _ in hist]; assert at == [-25.0, -19.87, -14.83, -10.0]             # 残りの時間に均して聞く(最後は 10 秒前。返事を 4 秒待っても 6 秒前には終わり、つなぎ直す時間が残る)
    quiet = [round(b - a, 2) for a, b in zip([-30.0] + at, at + [0.0])]; assert max(quiet) <= 10.0, quiet             # 何も聞かない間は 10 秒以内(接続を黙らせない)
    assert [(b["ticks_history"], b["end"], b["count"], b["style"]) for _, b in hist] == [(s, str(int(U(2026, 12, 30, 0, 30).timestamp())), 1, "ticks") for s in D.JPY4] and all("start" not in b for _, b in hist)
    assert prop[0][0] == T                                                                                              # 最初の提示は 00:55:00 ちょうどに出す
    assert [(b["underlying_symbol"], b["contract_type"], b["duration"], b["duration_unit"]) for _, b in prop[:4]] == [(s, "PUT", 16, "m") for s in D.JPY4]
    assert len({json.dumps({k: v for k, v in b.items() if k != "req_id"}, sort_keys=True) for _, b in log}) == len(log) == 28     # 同じ依頼は 1 つも無い
    assert [b["req_id"] for _, b in log] == list(range(1, 29))
    assert len(rows) == 24 and all(len(r) == 15 for r in rows)
    first = rows[:4]      # Q223 の門を CSV だけで判定できること: 16 分 PUT の 4 行が窓の中、倍率、前の値(00:30)と今の値
    assert [(r[1], r[2], r[3], r[5]) for r in first] == [("nakane16", s, "PUT", 16) for s in D.JPY4]
    assert all("2026-12-30 00:54:50" <= r[0] <= "2026-12-30 00:55:10" for r in rows) and first[0][0] == "2026-12-30 00:55:00"
    assert all(r[8] == 1.818 and r[9] == 161.9 and r[12] == "" and r[13] == 25 and r[14] == 109.0 for r in first)
    assert [r[4] for r in first] == ["2026-12-30 01:11"] * 4 and {r[1] for r in rows} == set(NAKANE) and all(r[13] == 25 and r[14] != "" for r in rows)

def test_read_group_immediate_order_and_refs_once():
    now = U(2026, 12, 29, 17, 4, 6); g = D.plan(now)                    # 今までどおりの起動(4 分遅れ): すぐ読む
    c, wss, (rows,), state = run_group(now, g); log = wss[0].log
    kinds = ["p" if "proposal" in b else "h" for _, b in log]
    assert kinds == ["p"] * 8 + ["h"] * 2 and log[0][0] == now          # 提示が先、前の値は後。USDJPY・AUDJPY の前の値は 1 回ずつ(今までは形ごとに 2 回)
    assert [b["end"] for _, b in log[8:]] == [str(int(U(2026, 12, 29, 13, 0).timestamp()))] * 2                        # 定刻 17:00 の 4 時間前
    assert [(r[1], r[2], r[3]) for r in rows] == [(n, s, ct) for n in ("night02", "night02_fix") for s in ("frxUSDJPY", "frxAUDJPY") for ct in ("CALL", "PUT")]
    assert all(r[13] == 240 and r[14] == 109.0 and len(r) == 15 for r in rows) and [r[5] for r in rows] == [236] * 4 + [240] * 4
    assert rows[0][0] == "2026-12-29 17:04:06" and rows[-1][0] == "2026-12-29 17:04:07" and "date_expiry" in log[0][1] and log[4][1]["duration"] == 240

def test_read_group_roll_and_two_groups():
    start = U(2027, 6, 14, 19, 49); g = D.plan(start, wait=True); c, wss, out, state = run_group(start, g)
    assert len(wss) == 2 and [len(r) for r in out] == [64, 4]
    p0 = [(t, b) for t, b in wss[0].log if "proposal" in b]; h0 = [b for _, b in wss[0].log if "ticks_history" in b]
    assert p0[0][0] == U(2027, 6, 14, 19, 50, 2) and len(p0) == 64 and len(h0) == 8 and [b["duration"] for _, b in p0[:16]] == [240] * 16 and [b["duration"] for _, b in p0[16:32]] == [330] * 16
    assert [b["end"] for b in h0] == [str(int(U(2027, 6, 14, 15, 50).timestamp()))] * 8 and [b["ticks_history"] for b in h0] == list(D.ROLL8)
    p1 = [(t, b) for t, b in wss[1].log if "proposal" in b]; assert p1[0][0] == U(2027, 6, 14, 20, 0, 2) and len(p1) == 4
    assert [b["end"] for _, b in wss[1].log if "ticks_history" in b] == [str(int(U(2027, 6, 14, 16, 0).timestamp()))]  # uj05 と uj05_fix で 1 回
    assert wss[0].born == U(2027, 6, 14, 19, 49, 32) and wss[1].born == U(2027, 6, 14, 19, 59, 32) and wss[0].log[7][0] == U(2027, 6, 14, 19, 49, 52) and wss[1].log[0][0] == U(2027, 6, 14, 19, 59, 52)
    assert len(state["sent"]) == 68 and out[0][0][0] == "2027-06-14 19:50:02" and out[1][0][0] == "2027-06-14 20:00:02"
    assert len(state["gaps"]) == 68 and all(0 <= x < 1 for x in state["gaps"])                                           # 時計の確かめ: 受け取った時刻 − 提示の時刻

def test_read_group_duplicates_share_one_request():
    now = U(2026, 12, 29, 12, 0); g = D.plan(now, all_=True, only=["uj00", "night02", "uj05", "night02_fix", "roll240"], syms=["frxUSDJPY"])
    c, wss, (rows,), state = run_group(now, g); log = wss[0].log
    assert [("eod" if "date_expiry" in b else b.get("duration"), b.get("contract_type")) for _, b in log if "proposal" in b] == [("eod", "CALL"), ("eod", "PUT"), (240, "CALL"), (240, "PUT")]
    assert len([b for _, b in log if "ticks_history" in b]) == 1 and len(rows) == 10 and [r[1] for r in rows] == ["uj00"] * 2 + ["night02"] * 2 + ["uj05"] * 2 + ["night02_fix"] * 2 + ["roll240"] * 2
    assert rows[0][0] == rows[2][0] == rows[4][0] and rows[0][3:] == rows[2][3:] == rows[4][3:] and rows[6][3:] == rows[8][3:]      # 写しは同じ返事・同じ時刻

def test_read_group_errors_and_giving_up():
    now = U(2026, 12, 25, 0, 55, 2); closed = {"error": {"code": "ContractBuyValidationError", "message": "This market is presently closed."}}
    c, wss, (rows,), _ = run_group(now, D.plan(now), rule=lambda b: dict(closed, req_id=b["req_id"]) if "proposal" in b else None)
    assert len(rows) == 24 and all("presently closed" in r[12] and r[7] == "" and r[8] == "" and r[14] == 109.0 for r in rows)      # Deriv が売っていない朝: 行ごとに理由が残る
    n = {"i": 0}
    def dead(b):
        n["i"] += 1; return asyncio.TimeoutError() if n["i"] > 2 else None
    c, wss, (rows,), state = run_group(now, D.plan(now), rule=dead)
    assert len(wss[0].log) == 5 and len(rows) == 24 and [r[12] == "" for r in rows[:3]] == [True, True, False]           # 返事が 3 回続けて来なければ、残りは聞かない
    assert all("TimeoutError" in r[12] for r in rows[2:5]) and all("skipped" in r[12] for r in rows[5:]) and all(r[14] == "" and r[13] == 25 for r in rows)

def test_rate_limit_backoff():
    now = U(2026, 12, 28, 20, 50, 3); n = {"i": 0}
    def rule(b):      # 2・3・4・5 番目の提示が回数の制限で断られる
        if "proposal" in b:
            n["i"] += 1
            if 2 <= n["i"] <= 5: return {"req_id": b["req_id"], "error": {"code": "RateLimit", "message": "You have reached the rate limit for proposal."}}
    c, wss, (rows,), state = run_group(now, D.plan(now, only=["roll240"]), rule=rule); t = [x for x, b in wss[0].log if "proposal" in b]
    gap = [round((t[i + 1] - t[i]).total_seconds(), 1) for i in range(6)]
    assert gap == [0.2, 20.2, 20.2, 20.2, 0.2, 0.2] and state["backoffs"] == D.MAX_BACKOFFS == 3                          # 断られたら 20 秒待つ。待つのは 3 回まで
    assert len(t) == 16 and ["RateLimit" in r[12] for r in rows[:6]] == [False, True, True, True, True, False] and len(rows) == 16      # 断られた依頼は出し直さない

def test_call_drops_late_reply_and_connect_retry():
    seq = iter([{"req_id": 6, "history": {"prices": [1]}}, {"req_id": 7, "proposal": {"payout": 18.0}}])
    class WS:
        async def send(self, s): self.sent = json.loads(s)
        async def recv(self): return json.dumps(next(seq))
    w = WS(); r = asyncio.run(D.call(w, {"proposal": 1}, 7)); assert r["proposal"]["payout"] == 18.0 and w.sent == {"proposal": 1, "req_id": 7}      # 前の依頼の遅れた返事は捨てる
    now = U(2026, 12, 30, 0, 55, 1); c, wss, (rows,), _ = run_group(now, D.plan(now), fail_connect=1)
    assert len(rows) == 24 and rows[0][8] == 1.818 and rows[0][0] == "2026-12-30 00:55:03" and c.slept[0] == 2.0        # すぐ読む時: 接続のやり直しは 1 回(2 秒おいて)
    with pytest.raises(OSError): run_group(now, D.plan(now), fail_connect=2)
    start = U(2026, 12, 30, 0, 47); g = D.plan(start, wait=True); c, wss, (rows,), _ = run_group(start, g, fail_connect=5)      # 待つ時: 読む時刻までは、やり直しを続ける
    assert len(rows) == 24 and rows[0][0] == "2026-12-30 00:55:00" and wss[0].born == U(2026, 12, 30, 0, 54, 40) and all(r[14] == 109.0 for r in rows)
    with pytest.raises(OSError): run_group(start, g, fail_connect=99)

def test_reconnect_once_when_the_line_drops():
    start = U(2026, 12, 30, 0, 47); T = U(2026, 12, 30, 0, 55); g = D.plan(start, wait=True)
    c, wss, (rows,), state = run_group(start, g, die_after=4)           # 前の値 4 つの後、定刻までの間に切れた: つなぎ直して同じ依頼を出し直す
    assert len(wss) == 2 and len(wss[0].log) == 4 and len(wss[1].log) == 24 and wss[1].log[0][0] == T
    assert len(rows) == 24 and all(r[12] == "" and r[8] in (1.818, 1.819) and r[14] == 109.0 for r in rows) and rows[0][0] == "2026-12-30 00:55:00"
    assert [(b["underlying_symbol"], b["contract_type"], b["duration"]) for _, b in wss[1].log[:4]] == [(s, "PUT", 16) for s in D.JPY4]
    c, wss, (rows,), state = run_group(start, g, die_after=2)           # 前の値を聞いている途中で切れた: 定刻の前につなぎ直し、残りの 2 つは新しい接続で定刻の前に聞く
    assert len(wss) == 2 and ["h" if "ticks_history" in b else "p" for _, b in wss[1].log] == ["h"] * 2 + ["p"] * 24 and wss[1].log[2][0] == T
    assert [b["ticks_history"] for _, b in wss[0].log] == list(D.JPY4[:2]) and [b["ticks_history"] for _, b in wss[1].log[:2]] == [D.JPY4[3], D.JPY4[2]]
    assert all(r[14] == 109.0 and r[12] == "" for r in rows) and wss[1].log[1][0] == T - dt.timedelta(seconds=10) and rows[0][0] == "2026-12-30 00:55:00"
    assert round((wss[1].born - T).total_seconds(), 2) == -14.83 and wss[0].closed and "closing" not in state           # 3 つ目を出そうとした時(約 15 秒前)に切れていた: その場で乗り換え、古い接続は後ろで閉じる
    now = U(2026, 12, 30, 0, 55, 1); n = {"i": 0}
    class Flaky(FakeWS):                                                # 何度つないでも送れない: つなぎ直しは 1 回だけ。3 回続けて失敗したら残りは聞かない
        async def send(self, s): n["i"] += 1; raise ConnectionError("gone")
    cl = Clock(now); made = []; rows = []
    async def connect(): made.append(Flaky(cl)); return made[-1]
    asyncio.run(D.read_group(now, D.plan(now)[0][1], rows, {"rid": 0, "sent": [], "refs": {}}, connect, now_fn=cl.now, sleep=cl.sleep))
    assert len(made) == 2 and n["i"] == 4 and len(rows) == 24 and all("ConnectionError" in r[12] for r in rows[:3]) and all("skipped" in r[12] for r in rows[3:])

def test_silent_line_before_the_fixed_time():
    start = U(2026, 12, 30, 0, 47); T = U(2026, 12, 30, 0, 55); g = D.plan(start, wait=True)
    def hang(first_n):      # 定刻より前の前の値のうち、最初の first_n 個は返事が来ない(4 秒待って時間切れ)
        n = {"i": 0}
        def rule(b):
            if "ticks_history" in b and cl["c"].t < T:
                n["i"] += 1
                if n["i"] <= first_n: cl["c"].t += dt.timedelta(seconds=D.PREFETCH_TIMEOUT_S); return asyncio.TimeoutError()
        return rule
    def go(first_n):
        c = Clock(start); cl["c"] = c; made = []; rows = []; rule = hang(first_n)
        async def connect(): made.append(FakeWS(c, 0.2, rule)); return made[-1]
        asyncio.run(D.read_group(g[0][0], g[0][1], rows, {"rid": 0, "sent": [], "refs": {}}, connect, now_fn=c.now, sleep=c.sleep)); return made, rows
    cl = {}
    made, rows = go(1)      # 1 つ目の返事が来ない: 4 秒でつなぎ直し、新しい接続で 4 つとも定刻の前に聞く(来なかった 1 つは最後に)
    assert len(made) == 2 and len(made[0].log) == 1 and made[0].log[0][0] == T - dt.timedelta(seconds=25) and made[1].born == T - dt.timedelta(seconds=20.8)      # にせの返事の遅れ 0.2 秒 + 待ち 4 秒
    assert [b.get("ticks_history") for _, b in made[1].log[:4]] == [D.JPY4[1], D.JPY4[2], D.JPY4[3], D.JPY4[0]] and made[1].log[3][0] == T - dt.timedelta(seconds=10)
    assert made[1].log[4][0] == T and len(made[1].log) == 28 and all(r[14] == 109.0 and r[12] == "" for r in rows) and rows[0][0] == "2026-12-30 00:55:00"
    made, rows = go(2)      # つなぎ直した後も返事が来ない: つなぎ直しは 1 回だけ。提示は定刻に出し、残りの前の値は後で聞く(2 回目に来なかった 1 つは空のまま)
    assert len(made) == 2 and len(made[0].log) == 1 and ["h" if "ticks_history" in b else "p" for _, b in made[1].log] == ["h"] + ["p"] * 24 + ["h"] * 3
    assert made[1].log[1][0] == T and [(r[2], r[14]) for r in rows[:4]] == [("frxUSDJPY", 109.0), ("frxEURJPY", ""), ("frxGBPJPY", 109.0), ("frxAUDJPY", 109.0)]
    assert all(r[12] == "" and r[8] in (1.818, 1.819) for r in rows) and [b["ticks_history"] for _, b in made[1].log[25:]] == [D.JPY4[2], D.JPY4[3], D.JPY4[0]]

def test_no_ref_group_connects_late():
    start = U(2027, 1, 29, 14, 52); g = D.plan(start, wait=True, only=["fix_pre_s", "fix_pre_w"]); c, wss, (rows,), _ = run_group(start, g)
    assert wss[0].born == U(2027, 1, 29, 14, 59, 57) and [t for t, _ in wss[0].log][0] == U(2027, 1, 29, 15, 0, 2) and len(wss[0].log) == 8      # 前の値が要らない形: 5 秒前に接続、定刻 + 2 秒から
    assert [(r[1], r[2], r[3], r[5], r[13], r[14]) for r in rows[:2]] == [("fix_pre_w", "frxEURUSD", "CALL", 60, "", ""), ("fix_pre_w", "frxEURUSD", "PUT", 60, "", "")] and rows[0][0] == "2027-01-29 15:00:02"

def test_prefetch_gives_way_to_the_fixed_time():
    start = U(2026, 12, 30, 0, 54, 50); T = U(2026, 12, 30, 0, 55); cl = Clock(start); made = []; state = {"rid": 0, "sent": [], "refs": {}}; rows = []
    def slow(b):      # 前の値の返事が遅い時(定刻より前は 1 つ 4 秒かかる)
        if "ticks_history" in b and cl.t < T: cl.t += dt.timedelta(seconds=4)
    async def connect(): made.append(FakeWS(cl, 0.0, slow)); return made[-1]
    g = D.plan(start, wait=True); asyncio.run(D.read_group(g[0][0], g[0][1], rows, state, connect, now_fn=cl.now, sleep=cl.sleep))
    log = made[0].log; kinds = "".join("p" if "proposal" in b else "h" for _, b in log)
    assert kinds == "h" + "p" * 24 + "hhh"                              # 10 秒前の起動: 1 つ聞いたところ(返事に 4 秒 → 6 秒前)で切り上げ、残りの 3 つは提示の後
    assert log[0][0] == start and log[1][0] == T and rows[0][0] == "2026-12-30 00:55:00" and all(r[14] == 109.0 for r in rows)      # 提示は定刻ちょうどから
    cl2 = Clock(start + dt.timedelta(seconds=0.5)); made2 = []; rows2 = []      # 9.5 秒前の起動: 返事待ちが 6 秒前までに終わらないので、定刻の前には 1 つも聞かない
    async def connect2(): made2.append(FakeWS(cl2, 0.0)); return made2[-1]
    asyncio.run(D.read_group(T, g[0][1], rows2, {"rid": 0, "sent": [], "refs": {}}, connect2, now_fn=cl2.now, sleep=cl2.sleep))
    assert "".join("p" if "proposal" in b else "h" for _, b in made2[0].log) == "p" * 24 + "hhhh" and made2[0].log[0][0] == T and all(r[14] == 109.0 for r in rows2)

# ---------- 点検で足した確かめ(黙った接続・乗り換えの期限・時計の差し替え) ----------
class Stuck(FakeWS):
    """黙った接続: 何を聞いても返事が来ない。close も返ってこない(本物の websockets は、相手の返事を close_timeout 秒待つ。既定は 10 秒)。"""
    started_close = False
    async def recv(self): self.pending.pop(0); self.c.t += dt.timedelta(seconds=D.PREFETCH_TIMEOUT_S); raise asyncio.TimeoutError()
    async def close(self): self.started_close = True; await asyncio.sleep(3600)

def stuck_run(start, plan_, wait_s=0.05, first=Stuck, connect_ok=lambda n: True):
    c = Clock(start); made = []; tries = []; rows = []; state = {"rid": 0, "sent": [], "refs": {}}; old = D.CLOSE_WAIT_S; D.CLOSE_WAIT_S = wait_s
    async def connect():
        tries.append(c.t)
        if not connect_ok(len(tries)): raise OSError("refused")
        made.append((first if not made else FakeWS)(c, 0.2)); return made[-1]
    async def go(): await asyncio.wait_for(D.read_group(plan_[0][0], plan_[0][1], rows, state, connect, now_fn=c.now, sleep=c.sleep), 30)
    t0 = time.monotonic()
    try: asyncio.run(go())
    finally: D.CLOSE_WAIT_S = old
    return c, made, tries, rows, state, time.monotonic() - t0

def test_silent_line_is_dropped_without_waiting_for_its_close():
    """定刻の前に接続が黙った時、古い接続を閉じ終わるのを待たずに乗り換える(待つと、10 秒かかって定刻の窓 00:54:50〜00:55:10 を外しかねない)。"""
    start = U(2026, 12, 30, 0, 47); T = U(2026, 12, 30, 0, 55); g = D.plan(start, wait=True)
    c, made, tries, rows, state, took = stuck_run(start, g)
    assert took < 10 and len(made) == 2 and made[0].started_close and "closing" not in state      # 本物の時間で止まらない(直す前は close を待って止まった)
    assert made[1].born == T - dt.timedelta(seconds=21) and len(made[0].log) == 1 and made[1].log[4][0] == T          # 1 つ目(25 秒前)の返事を 4 秒待って、その場で乗り換え。提示は定刻
    assert [r[0] for r in rows[:4]] == ["2026-12-30 00:55:00"] * 4 and all(r[12] == "" and r[14] == 109.0 for r in rows) and len(rows) == 24
    assert [b["ticks_history"] for _, b in made[1].log[:4]] == [D.JPY4[1], D.JPY4[2], D.JPY4[3], D.JPY4[0]]              # 返事が来なかった 1 つは、新しい接続で最後にもう 1 回だけ

def test_swap_keeps_the_old_line_when_no_new_line_opens_in_time():
    """定刻の前のつなぎ直しで新しい接続が開かない時: 定刻の 1 秒前であきらめ、今の接続のまま定刻に提示を出す(乗り換えを待って定刻を過ぎない)。"""
    start = U(2026, 12, 30, 0, 47); T = U(2026, 12, 30, 0, 55); g = D.plan(start, wait=True); n = {"i": 0}
    class OneMiss(FakeWS):      # 2 つ目の前の値だけ返事が来ない。接続そのものは生きている
        async def recv(self):
            if "ticks_history" in self.pending[0]:
                n["i"] += 1
                if n["i"] == 2: self.pending.pop(0); self.c.t += dt.timedelta(seconds=D.PREFETCH_TIMEOUT_S); raise asyncio.TimeoutError()
            return await FakeWS.recv(self)
    c, made, tries, rows, state, took = stuck_run(start, g, first=OneMiss, connect_ok=lambda k: k == 1)
    assert len(made) == 1 and len(tries) > 5 and max(tries) < T - dt.timedelta(seconds=D.SWAP_MARGIN_S) and took < 10    # やり直しは定刻の 1 秒前まで。それより後は試さない
    log = made[0].log; kinds = "".join("h" if "ticks_history" in b else "p" for _, b in log)
    assert kinds == "hh" + "p" * 24 + "hhh" and log[2][0] == T and [r[0] for r in rows[:4]] == ["2026-12-30 00:55:00"] * 4   # 提示は、今の接続で定刻ちょうどに出る
    assert [b["ticks_history"] for _, b in log[26:]] == [D.JPY4[2], D.JPY4[3], D.JPY4[1]] and all(r[14] == 109.0 and r[12] == "" for r in rows)      # 残りの前の値は提示の後(来なかった 1 つは最後にもう 1 回)
    n["i"] = 0; c, made, tries, rows, state, took = stuck_run(start, g, first=OneMiss, connect_ok=lambda k: k not in (2, 3))        # 2 回失敗して 3 回目に開く: 定刻の前なら乗り換える
    assert len(made) == 2 and len(tries) == 4 and tries[3] - tries[1] == dt.timedelta(seconds=2) and made[1].log[-24][0] == T and all(r[14] == 109.0 and r[12] == "" for r in rows) and "closing" not in state

def test_dropped_line_during_quotes_is_not_waited_for():
    """提示の途中で切れた時も、古い接続を閉じ終わるのを待たずにつなぎ直す。"""
    now = U(2026, 12, 30, 0, 55, 1); c = Clock(now); made = []; rows = []; state = {"rid": 0, "sent": [], "refs": {}}; old = D.CLOSE_WAIT_S; D.CLOSE_WAIT_S = 0.05
    class Gone(FakeWS):
        async def send(self, s): raise ConnectionError("gone")
        async def close(self): await asyncio.sleep(3600)
    async def connect(): made.append((Gone if not made else FakeWS)(c, 0.2)); return made[-1]
    async def go(): await asyncio.wait_for(D.read_group(now, D.plan(now)[0][1], rows, state, connect, now_fn=c.now, sleep=c.sleep), 30)
    t0 = time.monotonic()
    try: asyncio.run(go())
    finally: D.CLOSE_WAIT_S = old
    assert time.monotonic() - t0 < 10 and len(made) == 2 and len(rows) == 24 and all(r[12] == "" for r in rows) and rows[0][0] == "2026-12-30 00:55:01" and len(made[1].log) == 28

def test_main_with_a_shifted_clock(tmp_path, monkeypatch, capsys):
    """確かめ用の時計(clock)を渡すと、予定・待ち・行の時刻がその時計で進む(実地の確かめを、定刻を待たずにするため。コマンドからは渡せない)。"""
    monkeypatch.setenv("DERIV_OUT", str(tmp_path)); shift = U(2026, 12, 30, 0, 55, 1) - dt.datetime.now(D.UTC); clock = lambda: dt.datetime.now(D.UTC) + shift
    sent = []
    class WS(FakeWS):
        async def send(self, s): sent.append(json.loads(s)); await FakeWS.send(self, s)
    async def connect(): return WS(Clock(clock()), 0.0, lambda b: reply(b, clock()))
    assert D.main(["--wait", "--only", "nakane16,nakane,nakane20"], connect=connect, clock=clock) == 0
    rows = list(csv.reader((tmp_path / "deriv_quotes.csv").open(encoding="utf-8", newline="")))
    assert len(rows) == 25 and all(r[0].startswith("2026-12-30 00:55:0") for r in rows[1:]) and [(r[1], r[2], r[3]) for r in rows[1:5]] == [("nakane16", s, "PUT") for s in D.JPY4]
    assert {b["end"] for b in sent if "ticks_history" in b} == {str(int(U(2026, 12, 30, 0, 30).timestamp()))} and len([b for b in sent if "proposal" in b]) == 24
    assert "時計の確かめ" in capsys.readouterr().err
    with pytest.raises(SystemExit): D.main(["--clock", "x"], connect=connect)      # コマンドの引数には無い

def test_connector_timeouts():
    """本物の接続の作り方: 開くのは OPEN_TIMEOUT_S 秒まで、閉じるのは CLOSE_TIMEOUT_S 秒まで(既定の 10 秒のままにしない)。認証の見出しは付けない。"""
    websockets = pytest.importorskip("websockets"); seen = {}
    def fake_connect(url, **kw): seen.update(kw, url=url); return "conn"
    orig = websockets.connect; websockets.connect = fake_connect
    try: assert D.connector()() == "conn"
    finally: websockets.connect = orig
    assert seen["url"] == D.URL == "wss://api.derivws.com/trading/v1/options/ws/public" and seen["open_timeout"] == D.OPEN_TIMEOUT_S == 10 and seen["close_timeout"] == D.CLOSE_TIMEOUT_S == 3
    assert set(seen) == {"url", "ssl", "open_timeout", "close_timeout"} and D.CLOSE_WAIT_S >= D.CLOSE_TIMEOUT_S and D.REF_MARGIN_S - D.SWAP_MARGIN_S >= 4      # つなぎ直しに使える時間が残る

# ---------- 起動から CSV まで ----------
def fake_connect(clock=None):
    c = clock or Clock(dt.datetime.now(D.UTC))
    async def connect(): return FakeWS(c, 0.0, lambda b: reply(b, dt.datetime.now(D.UTC)))
    return connect

def test_main_appends_same_columns(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("DERIV_OUT", str(tmp_path)); p = tmp_path / "deriv_quotes.csv"
    assert D.main(["--all", "--only", "nakane16,roll330", "--sym", "frxUSDJPY,frxUSDMXN"], connect=fake_connect()) == 0
    assert D.main(["--all", "--only", "nakane16", "--sym", "frxUSDJPY", "--max", "1"], connect=fake_connect()) == 0
    raw = p.read_bytes(); rows = list(csv.reader(p.open(encoding="utf-8", newline="")))
    assert raw.count(b"\r\n") == len(rows) == 1 + 6 + 1 and rows[0] == D.COLS and all(len(r) == 15 for r in rows) and raw.count(b"t_utc") == 1
    assert [(r[1], r[2], r[3], r[5], r[13]) for r in rows[1:]] == [("nakane16", "frxUSDJPY", "PUT", "16", "25"), ("nakane16", "frxUSDJPY", "CALL", "16", "25"), ("roll330", "frxUSDJPY", "CALL", "330", "240"),
                                                                   ("roll330", "frxUSDJPY", "PUT", "330", "240"), ("roll330", "frxUSDMXN", "CALL", "330", "240"), ("roll330", "frxUSDMXN", "PUT", "330", "240"), ("nakane16", "frxUSDJPY", "PUT", "16", "25")]
    out = capsys.readouterr(); assert len(out.out.strip().splitlines()) == 7 and "上限 1 回" in out.err and out.err.count("時計の確かめ") == 2 and "ずれが大きい" not in out.err
    assert "読んだ行 6(提示あり 6・断りや返事なし 0)" in out.err and "読んだ行 1(提示あり 1・断りや返事なし 0)" in out.err

def test_main_connect_error_row_and_quiet_times(tmp_path, monkeypatch):
    monkeypatch.setenv("DERIV_OUT", str(tmp_path)); p = tmp_path / "deriv_quotes.csv"
    async def bad(): raise OSError("no route")
    assert D.main(["--all", "--only", "long330"], connect=bad) == 0
    rows = list(csv.reader(p.open(encoding="utf-8", newline=""))); assert len(rows) == 2 and rows[1][1] == "connect" and "no route" in rows[1][12] and len(rows[1]) == 15
    monkeypatch.setattr(D, "open_ws", lambda *a, **k: (_ for _ in ()).throw(AssertionError("接続しないはず")))
    sat = U(2027, 1, 2, 0, 55); assert D.main([], connect=bad, now=sat) == 0 and D.main(["--wait"], connect=bad, now=sat) == 0      # 土曜: 何もしない(接続もしない)
    assert D.main([], connect=bad, now=U(2026, 12, 30, 12, 0)) == 0                                                    # 定刻の外: 何もしない
    assert len(list(csv.reader(p.open(encoding="utf-8", newline="")))) == 2

STOP_CHILD = """
import asyncio, json, sys
sys.dont_write_bytecode = True
import deriv_probe as D
class WS:
    def __init__(self): self.q = []; self.n = 0
    async def send(self, s): self.q.append(json.loads(s))
    async def recv(self):
        b = self.q.pop(0); self.n += 1
        if self.n == 3: print("READY", file=sys.stderr, flush=True); await asyncio.sleep(3600)      # 3 つ目の返事が来ないまま
        return json.dumps({"req_id": b["req_id"], "proposal": {"ask_price": 10.0, "payout": 18.18, "spot": 161.9, "date_expiry": 2000000000}})
    async def close(self): pass
async def connect(): return WS()
D.keep_rows_on_stop(); sys.exit(D.main(["--all", "--only", "nakane16"], connect=connect))
"""

def test_rows_survive_a_stop_signal(tmp_path):
    import signal, subprocess
    if not hasattr(signal, "SIGTERM") or os.name != "posix": pytest.skip("POSIX だけ")
    env = dict(os.environ, DERIV_OUT=str(tmp_path), PYTHONDONTWRITEBYTECODE="1")
    ch = subprocess.Popen([sys.executable, "-B", "-c", STOP_CHILD], cwd=os.path.dirname(os.path.abspath(D.__file__)), env=env, stderr=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        for line in ch.stderr:
            if "READY" in line: break
        ch.send_signal(signal.SIGTERM); out, err = ch.communicate(timeout=30)
    finally:
        if ch.poll() is None: ch.kill()
    rows = list(csv.reader((tmp_path / "deriv_quotes.csv").open(encoding="utf-8", newline="")))
    assert ch.returncode == 128 + signal.SIGTERM and rows[0] == D.COLS and len(rows) == 3 and all(len(r) == 15 for r in rows)      # 止められる前に読めた 2 行は残る
    assert [(r[1], r[2], r[3], r[8]) for r in rows[1:]] == [("nakane16", "frxUSDJPY", "PUT", "1.818"), ("nakane16", "frxEURJPY", "PUT", "1.818")] and len(out.strip().splitlines()) == 2

def test_plan_option_and_bad_args(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("DERIV_OUT", str(tmp_path))
    async def never(): raise AssertionError("--plan は接続しない")
    assert D.main(["--plan", "--wait", "--at", "2026-12-30 00:47"], connect=never) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0] == "2026-12-30 00:55:00 nakane16 frxUSDJPY PUT 16m ref=2026-12-30 00:30:00" and len(out) == 25 and "proposal 24 回" in out[-1] and not os.listdir(tmp_path)
    assert D.main(["--plan", "--wait", "--at", "2027-03-15 19:42:30", "--only", ",".join(ROLL)], connect=never) == 0
    out = capsys.readouterr().out.splitlines(); assert out[0] == "2027-03-15 19:50:02 roll240 frxUSDJPY CALL 240m ref=2027-03-15 15:50:00" and len(out) == 65
    assert D.main(["--plan", "--at", "2027-01-02 00:55"], connect=never) == 0 and "読む形は無い" in capsys.readouterr().out
    for bad in (["--only", "nope"], ["--at", "2026-12-30 00:47"], ["--plan", "--at", "12/30"]):
        with pytest.raises(SystemExit) as e: D.main(bad, connect=never)
        assert e.value.code == 2

def test_header_same_as_recorded_file():
    p = os.path.join(os.path.dirname(os.path.abspath(D.__file__)), "deriv_quotes.csv")
    if not os.path.exists(p): pytest.skip("記録のファイルが隣に無い")
    with open(p, encoding="utf-8", newline="") as f: assert next(csv.reader(f)) == D.COLS

def test_ref_price_checks_the_time_of_the_returned_tick():
    end = int(U(2026, 12, 30, 0, 30).timestamp()); H = lambda p, t: {"history": {"prices": p, "times": t}}
    assert D.ref_price(H([162.5], [end]), end) == (162.5, "")                                                          # 聞いた秒の値
    assert D.ref_price(H([162.5], [end - 3]), end) == (162.5, "") and D.ref_price(H([162.5], [str(end - 3)]), end) == (162.5, "")      # 少し前の値(その秒に値が無かった)
    v, note = D.ref_price(H([162.5], [end - 3600]), end); assert v == 162.5 and "3600 秒前" in note                     # 古い値は使うが、画面に知らせる
    v, note = D.ref_price(H([162.9], [end + 1500]), end); assert v == "" and "1500 秒後" in note                        # 聞いた時刻より後の値(今の値)は使わない(2026-12-28 に実地で起きた)
    assert D.ref_price(H([162.9], []), end)[0] == "" and D.ref_price({"history": {"prices": [162.9]}}, end)[0] == "" and D.ref_price(H([162.9], ["x"]), end)[0] == ""      # 時刻を確かめられない値は使わない
    assert D.ref_price({"error": {"code": "RateLimit", "message": "x"}}, end) == ("", "断り RateLimit") and D.ref_price({}, end) == ("", "") and D.ref_price(None, end) == ("", "")
    assert D.ref_price(H([1.0, 2.0], [end - 1, end]), end) == (2.0, "")                                                 # 複数あれば最後(聞いた時刻に最も近い)の値

def test_a_tick_later_than_the_asked_time_is_not_stored(capsys):
    start = U(2026, 12, 30, 0, 54, 20); T = U(2026, 12, 30, 0, 55)
    def rule(b):   # EURJPY だけ、聞いた時刻(00:30:00)の値ではなく「今の値」が返る
        if b.get("ticks_history") == "frxEURJPY": return {"req_id": b["req_id"], "msg_type": "history", "history": {"prices": [999.0], "times": [int(T.timestamp()) - 20]}}
    c, wss, (rows,), state = run_group(start, D.plan(start, wait=True), rule=rule)
    assert len(rows) == 24 and all(r[14] == "" for r in rows if r[2] == "frxEURJPY") and all(r[14] == 109.0 for r in rows if r[2] != "frxEURJPY")      # その通貨の ref_spot は空。ほかはそのまま
    assert all(r[8] in (1.818, 1.819) and r[12] == "" and r[13] == 25 for r in rows)                                    # 提示の行はふつうに残る
    assert len([b for _, b in wss[0].log if "ticks_history" in b]) == 4 and len(wss) == 1                              # 聞き直さない・つなぎ直さない
    err = capsys.readouterr().err; assert "frxEURJPY" in err and "後の値" in err and "frxUSDJPY" not in err
