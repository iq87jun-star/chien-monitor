# -*- coding: utf-8 -*-
"""to_live の安全装置と契約選択のテスト(ネットワーク不要): python -m pytest -q test_to_live.py"""
import base64, json, datetime as dt, os, tempfile
import pytest
import to_live as L

@pytest.fixture(autouse=True)
def _no_network_skew(monkeypatch):   # v1.11: テストは CBOE へ取りに行かない(取得失敗 = 記録に error、発注は続く)
    def boom(timeout=12): raise OSError("offline")
    monkeypatch.setattr(L, "fetch_skew_csv", boom)
    monkeypatch.setattr(L, "MON_MULT", 1.0); monkeypatch.setattr(L, "NK_MULT", 1.0); monkeypatch.setattr(L, "UJG_MULT", 1.0); monkeypatch.setattr(L, "GRP_MULT", {})
    monkeypatch.setattr(L, "BALANCE_RETRY_SECS", 0); monkeypatch.setattr(L, "NET_DIAG", False)   # v1.50: 通信の診断は専用のテストで
    monkeypatch.setattr(L, "DNS_FALLBACK", False); monkeypatch.setattr(L, "ENV_TASK", False)   # v1.50: 名前の回避と測定のタスク登録も専用のテストで
    monkeypatch.setattr(L, "DD_RULE", False); monkeypatch.setattr(L, "DEMO_V147", False)   # v1.49: 落ち込みの決まりと、お試し口座の v1.47 の額は専用のテストで
    monkeypatch.setattr(L, "DEMO_LEGS_FORCED", ()); monkeypatch.setattr(L, "AJ_MULT_OTHER", 0.75); monkeypatch.setattr(L, "AJ_MULT_ERR", 1.0)   # v1.48: 既存のテストは v1.47 までの形(全脚が実口座、AUDJPY 02:00 は強弱だけ)で確かめる
    monkeypatch.setattr(L, "MENU", [l for l in L.MENU if l["id"] not in L.XJ_IDS]); monkeypatch.setattr(L, "PREP_LEGS", {"USDJPY_05"})   # v1.61: 既存のテストは夜の EURJPY・GBPJPY を入れる前の形で確かめる(専用のテストで確認)
    monkeypatch.setattr(L, "NK_SCALE", None)   # v1.63: テストの間で持ち越さない
    monkeypatch.setattr(L, "V50_ON", False)   # v1.62: 既存のテストは日時による切り替えを動かさない(専用のテストで確認)
    monkeypatch.setattr(L, "REJECT_PROBE", False)   # v1.43: 拒否の時のお試し口座での確認も、専用のテストだけで動かす
    monkeypatch.setattr(L, "NET_WAIT_SECS", 0)   # v1.44: 既存のテストでは通信の待ちを動かさない
    monkeypatch.setattr(L, "DEMO_EXTRA", False)   # v1.42: main() を呼ぶ既存のテストでは、お試し口座だけの脚を動かさない(専用のテストで確認)   # v1.33: 既存のテストは配分 1.0 の金額で確かめる(v1.33 の配分は専用のテストで)
    monkeypatch.setattr(L, "snap_rates_sync", lambda wss, key, pairs, secs: {})   # v1.12: レート記録もネットワーク無し
    def boom2(pair, timeout=12): raise OSError("offline")
    monkeypatch.setattr(L, "fetch_hourly", boom2)   # v1.17: 金曜の騰落の記録もネットワーク無し
    monkeypatch.setattr(L, "STAKE_SCALE", 1.0)        # v1.18: 既存のテストは基準額(倍率 1.0)で確かめる。倍率は test_v118_* で確認
    def boom3(timeout=12): raise OSError("offline")
    monkeypatch.setattr(L, "fetch_spx_daily", boom3)  # v1.18: S&P500 もネットワーク無し(取得失敗 = 月末脚は見送り)

def jwt(payload):
    e = lambda b: base64.urlsafe_b64encode(b).decode().rstrip("=")
    return e(b'{"alg":"HS256"}') + "." + e(json.dumps(payload).encode()) + ".sig"

DEMO = jwt({"iss": "TheOptionDemo"}); REAL = jwt({"iss": "TheOption"})
MON = dt.date(2026, 10, 26)

def test_menu_matches_readme_addendum31_and_34():
    assert len(L.MENU) == 14 and sum(l["stake"] for l in L.MENU) == 152500   # v1.26: USDJPY_02、v1.29: USDJPY_00・USDJPY_05(各 5,000)を追加
    assert sum(l["stake"] for l in L.MENU if l["entry"] == "07:00") == 62700          # 月曜 07:00 の 23H × 3(DD40万換算)
    mon = sum(l["stake"] for l in L.MENU if 0 in l["wds"] and not l.get("gotobi")); assert mon == 72700 and mon * L.BOOST_MULT <= L.DAILY_STAKE_CAP
    nk = [l for l in L.MENU if l.get("gotobi")]
    assert [l["pair"] for l in nk] == ["USDJPY", "EURJPY", "GBPJPY", "CHFJPY", "CADJPY"] and all(l["kind"] == "15M" and l["sel"] == "LOW" and l["entry"] == "09:55" and l["judge"] == "10:05" and not l["next"] and l["stake"] == 7000 for l in nk)
    assert mon + sum(l["stake"] for l in nk) == 107700 <= L.DAILY_STAKE_CAP           # 月曜がゴトー日でも日次上限内(v1.8: 72,700 + 35,000)
    assert all(l["kind"] == "23H" and l["judge"] == "06:00" for l in L.MENU if not l.get("gotobi"))
    assert all((not l["next"]) == (l["entry"] < "06:00") for l in L.MENU if not l.get("gotobi"))      # 深夜建て(02:00)だけ同日判定
    assert all(l["stake"] <= L.MAX_STAKE for l in L.MENU) and len({l["id"] for l in L.MENU}) == 14

def test_jp_bank_holidays_and_gotobi():
    H = L.jp_bank_holidays(2026)
    assert dt.date(2026, 1, 12) in H and dt.date(2026, 7, 20) in H and dt.date(2026, 9, 21) in H and dt.date(2026, 10, 12) in H   # ハッピーマンデー
    assert dt.date(2026, 3, 20) in H and dt.date(2026, 9, 23) in H                                   # 春分・秋分
    assert dt.date(2026, 5, 6) in H and dt.date(2026, 11, 23) in H and dt.date(2026, 12, 31) in H    # 振替(5/3 日曜→5/6)・勤労感謝・大晦日
    assert dt.date(2026, 9, 22) in H                                                                 # 国民の休日(敬老 9/21 と秋分 9/23 の間)
    assert dt.date(2021, 7, 22) in L.jp_bank_holidays(2021) and dt.date(2021, 7, 19) not in L.jp_bank_holidays(2021)   # 五輪特例
    g = L.gotobi_days(2026)
    assert dt.date(2026, 11, 5) in g and dt.date(2026, 11, 10) in g and dt.date(2026, 11, 13) in g and dt.date(2026, 11, 15) not in g   # 11/15 日曜→11/13 金曜
    assert dt.date(2026, 11, 20) in g and dt.date(2026, 11, 25) in g and dt.date(2026, 11, 30) in g
    assert dt.date(2026, 5, 1) in g and dt.date(2026, 5, 5) not in g                 # 5/5 祝日・5/4 祝日・5/3 日曜・5/2 土曜 → 5/1 金曜
    assert dt.date(2026, 12, 30) in g and dt.date(2026, 12, 31) not in g             # 大晦日は銀行休業 → 12/30
    assert dt.date(2027, 1, 5) in L.gotobi_days(2027) and L.is_gotobi(dt.date(2026, 11, 5)) and not L.is_gotobi(dt.date(2026, 11, 4))
    assert dt.date(2026, 11, 2) not in g                                              # 11/2(月)はゴトー日ではない

def test_due_legs_by_weekday_and_month():
    assert [l["id"] for l in L.MENU if L.is_due_today(l, MON)] == ["EURJPY_N6", "AUDJPY_N6", "NZDJPY_N6", "EURGBP_N6L"]   # 10 月の月曜(10/26 はゴトー日でない)
    tue = dt.date(2026, 10, 27); assert [l["id"] for l in L.MENU if L.is_due_today(l, tue)] == ["EURGBP_N6L", "AUDJPY_02", "USDJPY_02", "USDJPY_00", "USDJPY_05", "EURAUD_08"]
    wed = dt.date(2026, 10, 28); assert [l["id"] for l in L.MENU if L.is_due_today(l, wed)] == ["EURGBP_N6L", "AUDJPY_02", "USDJPY_02", "USDJPY_00", "USDJPY_05", "EURAUD_08"]
    thu = dt.date(2026, 10, 29); assert [l["id"] for l in L.MENU if L.is_due_today(l, thu)] == ["AUDJPY_02", "USDJPY_02", "USDJPY_00", "USDJPY_05", "EURAUD_08"]
    fri = dt.date(2026, 10, 30); assert [l["id"] for l in L.MENU if L.is_due_today(l, fri)] == ["EURGBP_N6L", "AUDJPY_02", "USDJPY_02", "USDJPY_00", "USDJPY_05", "USDJPY_NK", "EURJPY_NK", "GBPJPY_NK", "CHFJPY_NK", "CADJPY_NK"]   # 10/30 = 月末(ゴトー日)
    nov5 = dt.date(2026, 11, 5); assert [l["id"] for l in L.MENU if L.is_due_today(l, nov5)] == ["AUDJPY_02", "USDJPY_02", "USDJPY_00", "USDJPY_05", "EURAUD_08", "USDJPY_NK", "EURJPY_NK", "GBPJPY_NK", "CHFJPY_NK", "CADJPY_NK"]
    nov10 = dt.date(2026, 11, 10); assert [l["id"] for l in L.MENU if L.is_due_today(l, nov10)] == ["EURGBP_N6L", "AUDJPY_02", "USDJPY_02", "USDJPY_00", "USDJPY_05", "EURAUD_08", "USDJPY_NK", "EURJPY_NK", "GBPJPY_NK", "CHFJPY_NK", "CADJPY_NK"]
    jun_mon = dt.date(2026, 6, 1); assert "EURGBP_N6L" not in [l["id"] for l in L.MENU if L.is_due_today(l, jun_mon)]

def test_slot_selection_around_entry_time():
    now = dt.datetime(2026, 10, 26, 6, 58, tzinfo=L.JST)
    assert {l["entry"] for l in L.legs_for_slot(now)} == {"07:00"} and len(L.legs_for_slot(now)) == 3
    now = dt.datetime(2026, 10, 26, 9, 58, tzinfo=L.JST); assert L.legs_for_slot(now) == []           # v1.4: 月曜 10:00 以降の分割脚は無い(タスクは空振りで無害)
    now = dt.datetime(2026, 10, 26, 9, 54, tzinfo=L.JST); assert L.legs_for_slot(now) == []           # 10/26 はゴトー日でない → 09:54 起動は空振り
    now = dt.datetime(2026, 11, 5, 9, 54, tzinfo=L.JST); legs = L.legs_for_slot(now)                  # 11/5(木)ゴトー日 → 仲値 5 本(v1.8)
    assert [l["id"] for l in legs] == ["USDJPY_NK", "EURJPY_NK", "GBPJPY_NK", "CHFJPY_NK", "CADJPY_NK"] and all(l["_day"] == dt.date(2026, 11, 5) for l in legs)
    assert L.judge_utc(legs[0], legs[0]["_day"]) == dt.datetime(2026, 11, 5, 1, 5, tzinfo=L.UTC)   # v1.9: 09:50 枠(判定 10:05)
    now = dt.datetime(2026, 10, 26, 22, 58, tzinfo=L.JST); assert [l["id"] for l in L.legs_for_slot(now)] == ["EURGBP_N6L"]
    now = dt.datetime(2026, 10, 29, 22, 58, tzinfo=L.JST); assert L.legs_for_slot(now) == []          # 木曜 23:00 は EURGBP 対象外
    assert all(l["_day"] == MON for l in L.legs_for_slot(dt.datetime(2026, 10, 26, 6, 58, tzinfo=L.JST)))

def test_slot_crossing_midnight_uses_next_day():
    now = dt.datetime(2026, 10, 26, 23, 58, tzinfo=L.JST)   # 月 23:58 起動 → 火 00:00 の USDJPY_00(v1.29)。建てる日は火曜
    s00 = L.legs_for_slot(now); assert [l["id"] for l in s00] == ["USDJPY_00"] and s00[0]["_day"] == dt.date(2026, 10, 27)
    assert L.legs_for_slot(dt.datetime(2026, 10, 25, 23, 58, tzinfo=L.JST)) == [] and L.legs_for_slot(dt.datetime(2026, 10, 26, 4, 58, tzinfo=L.JST)) == []   # 月曜の 00:00・05:00 には脚が無い
    s05 = L.legs_for_slot(dt.datetime(2026, 10, 27, 4, 58, tzinfo=L.JST)); assert [l["id"] for l in s05] == ["USDJPY_05"] and s05[0]["_day"] == dt.date(2026, 10, 27)
    for d in (27, 28, 29, 30):   # 火〜金 01:58 起動 → 02:00 建ての AUDJPY_02、建てる日はその日
        legs = L.legs_for_slot(dt.datetime(2026, 10, d, 1, 58, tzinfo=L.JST))
        assert [l["id"] for l in legs] == ["AUDJPY_02", "USDJPY_02"] and legs[0]["_day"] == dt.date(2026, 10, d)
    legs = L.legs_for_slot(dt.datetime(2026, 10, 27, 1, 58, tzinfo=L.JST))
    assert L.judge_utc(legs[0], legs[0]["_day"]) == dt.datetime(2026, 10, 26, 21, 0, tzinfo=L.UTC)   # 火 06:00 JST
    assert L.legs_for_slot(dt.datetime(2026, 10, 26, 1, 58, tzinfo=L.JST)) == []   # 月 02:00 には無い(日曜セッションは無い)
    assert L.legs_for_slot(dt.datetime(2026, 10, 31, 1, 58, tzinfo=L.JST)) == []   # 土 02:00 には無い

def test_judge_time_utc():
    leg = next(l for l in L.MENU if l["id"] == "EURJPY_N6"); assert L.judge_utc(leg, MON) == dt.datetime(2026, 10, 26, 21, 0, tzinfo=L.UTC)   # 月 07:00 建て→火 06:00
    leg = next(l for l in L.MENU if l["id"] == "AUDJPY_02"); assert L.judge_utc(leg, dt.date(2026, 10, 27)) == dt.datetime(2026, 10, 26, 21, 0, tzinfo=L.UTC)   # 火 02:00 建て→火 06:00(同日)

def upd(name, exp, payout="1.95", status="Open"):
    return {"type": "update", "key": name + "|x", "values": {"contract": json.dumps({"name": name, "status": status, "expiration_time": exp, "payout_multiplier": payout})}}

def test_pick_contract_by_pair_selection_and_judge_time():
    frames = [upd("EURJPY|FE|23H|HIGHLOW|HIGH", "2026-10-26T21:00:00.000Z"),
              upd("EURJPY|FE|23H|HIGHLOW|LOW",  "2026-10-26T21:00:00.000Z"),
              upd("EURJPY|FE|22H|HIGHLOW|HIGH", "2026-10-26T20:00:00.000Z"),
              upd("EURJPY|FE|23H|SPREAD|HIGH",  "2026-10-26T21:00:00.000Z", "2.0"),
              upd("GBPJPY|FE|1H|HIGHLOW|HIGH",  "2026-10-25T23:00:00.000Z", "1.9"),
              upd("GBPJPY|FE|7H|HIGHLOW|HIGH",  "2026-10-26T05:00:00.000Z", "1.95")]   # 期間ラベルが未知でも判定時刻で拾う
    leg = next(l for l in L.MENU if l["id"] == "EURJPY_N6"); c = L.pick_contract(frames, leg, MON)
    assert c["name"] == "EURJPY|FE|23H|HIGHLOW|HIGH" and c["payout"] == "1.95"
    leg14 = dict(id="GBPJPY_14", pair="GBPJPY", sel="HIGH", entry="07:00", judge="14:00", next=False, stake=1000, wds=[0], months=None, kind="23H")
    assert L.pick_contract(frames, leg14, MON)["name"] == "GBPJPY|FE|7H|HIGHLOW|HIGH"   # 期間ラベルが未知でも判定時刻で拾う
    leg = next(l for l in L.MENU if l["id"] == "AUDJPY_N6"); assert L.pick_contract(frames, leg, MON) is None   # 無い脚は None → 見送り

def test_pick_15m_contract_allows_prescan_status():
    nk = next(l for l in L.MENU if l["id"] == "USDJPY_NK"); day = dt.date(2026, 11, 5)
    frames = [upd("USDJPY|FE|15M|HIGHLOW|LOW", "2026-11-05T01:05:00.000Z", "1.85", status="Unknown"),
              upd("USDJPY|FE|15M|HIGHLOW|LOW", "2026-11-05T01:05:00.000Z", "1.85", status="Open"),
              upd("USDJPY|FE|15M|HIGHLOW|HIGH", "2026-11-05T01:05:00.000Z", "1.85", status="Unknown"),
              upd("USDJPY|FE|1H|HIGHLOW|LOW", "2026-11-05T02:00:00.000Z", "1.9"),
              upd("USDJPY|FE|15M|HIGHLOW|LOW", "2026-11-05T01:05:00.000Z", "1.85", status="Closed")]
    c = L.pick_contract(frames[:4], nk, day); assert c and c["name"] == "USDJPY|FE|15M|HIGHLOW|LOW" and c["expiration_time"] == "2026-11-05T01:05:00.000Z"
    assert L.pick_contract([frames[4]], nk, day) is None                                  # Closed は選ばない
    n6 = next(l for l in L.MENU if l["id"] == "EURJPY_N6")                                # 23H 脚は従来どおり Open のみ
    assert L.pick_contract([upd("EURJPY|FE|23H|HIGHLOW|HIGH", "2026-10-26T21:00:00.000Z", status="Unknown")], n6, MON) is None
    assert L.stake_for(nk, "1.85") == 7000 and L.stake_for(nk, "1.80") == 0 and L.stake_for(nk, "2.0") == 10500

def test_run_entries_fast_path_for_15m(monkeypatch):
    calls = []; sleeps = []
    def fake_rest(base, path, key, body=None, timeout=15):
        calls.append((path, body, timeout))
        if path == "/wallet/balance": return 200, {"status": "success", "data": {"balance": 200000}}
        if path == "/trading/buy":
            if len([c for c in calls if c[0] == "/trading/buy"]) == 1: return 200, {"status": "fail", "errors": [{"errorCode": 300}]}   # 1 本目は未開場で拒否→再試行
            return 200, {"status": "success", "data": {"trade": 7, "order_properties": {"strike": 153.21}}}
        return 200, {"status": "success", "data": {"isActive": True}}
    monkeypatch.setattr(L, "rest", fake_rest); monkeypatch.setattr(L, "sleep_until", lambda t: sleeps.append(t)); monkeypatch.setattr(L.time, "sleep", lambda s: None)
    scans = []
    async def fake_scan(wss, key, secs, done=None):
        scans.append(secs)
        frames = [upd("USDJPY|FE|15M|HIGHLOW|LOW", "2026-11-05T01:05:00.000Z", "1.85")]   # 1 つ前の枠だけ → まだ打ち切らない
        assert done is not None and not done(frames)
        frames += [upd(f"{p}|FE|15M|HIGHLOW|LOW", "2026-11-05T01:05:00.000Z", "1.85", status="Unknown") for p in ("USDJPY", "EURJPY", "GBPJPY", "CHFJPY", "CADJPY")]
        assert done(frames)   # 5 本そろった瞬間に打ち切る
        return frames
    monkeypatch.setattr(L, "scan_contracts", fake_scan)
    with tempfile.TemporaryDirectory() as tmp:
        now = dt.datetime(2026, 11, 5, 9, 54, tzinfo=L.JST)
        assert L.run_entries("demo", DEMO, tmp, L.Log(os.path.join(tmp, "l.jsonl")), now) == 0
        e = dt.datetime(2026, 11, 5, 9, 55, tzinfo=L.JST)
        assert sleeps == [e - dt.timedelta(seconds=35), e - dt.timedelta(seconds=8)] and scans == [55]   # v1.25: −35 秒から最長 +20 秒まで購読。v1.37: 定刻 −8 秒から発注
        buys = [c for c in calls if c[0] == "/trading/buy"]; assert len(buys) == 6 and all(c[2] == 8 for c in buys)   # 拒否 1 回 + 成功 5 本
        rows = open(os.path.join(tmp, "live_entries_demo.csv"), encoding="utf-8").read().splitlines()
        assert len(rows) == 6 and all(",7000,7,153.21," in r for r in rows[1:]) and rows[-1].startswith("2026-11-05,USDJPY_NK,USDJPY,LOW,1.85,7000")   # v1.16: 拒否された USDJPY は 2 巡目で約定するので行は最後
        assert [c[1]["contract"][:6] for c in buys] == ["USDJPY", "EURJPY", "GBPJPY", "CHFJPY", "CADJPY", "USDJPY"]   # 1 巡目で全脚 → 拒否された脚だけ再試行

def test_v116_fast_path_tries_every_leg_before_retrying(monkeypatch):
    """v1.16(追補77): 11/20 09:55 の実測。5 本とも 1 回目が 213、USDJPY・CADJPY は 3 回とも 213。前の脚の再試行が後ろの脚を待たせないこと、1 脚 3 回までで打ち切ること、送信間隔が FAST_GAP であること。"""
    clock = {"t": 1000.0}; sends = []
    monkeypatch.setattr(L.time, "time", lambda: clock["t"]); monkeypatch.setattr(L.time, "sleep", lambda s: clock.__setitem__("t", clock["t"] + s))
    monkeypatch.setattr(L, "sleep_until", lambda t: None)
    n = {}
    def fake_rest(base, path, key, body=None, timeout=15):
        if path == "/wallet/balance": return 200, {"status": "success", "data": {"balance": 300000}}
        if path == "/trading/buy":
            p = body["contract"][:6]; n[p] = n.get(p, 0) + 1; sends.append((p, clock["t"])); clock["t"] += 0.9   # 応答まで 0.9 秒
            ok = {"EURJPY": 3, "GBPJPY": 2, "CHFJPY": 2}.get(p)
            if ok and n[p] >= ok: return 200, {"status": "success", "data": {"trade": 5, "order_properties": {"strike": 1.5}}}
            return 200, {"status": "fail", "data": None, "errors": [{"errorCode": 213, "description": "The rate has significantly shifted since you invested. Please try again."}]}
        return 200, {"status": "success", "data": {"isActive": True}}
    monkeypatch.setattr(L, "rest", fake_rest)
    async def fake_scan(wss, key, secs, done=None):
        return [upd(f"{p}|FE|15M|HIGHLOW|LOW", "2026-11-20T01:05:00.000Z", "1.85", status="Unknown") for p in ("USDJPY", "EURJPY", "GBPJPY", "CHFJPY", "CADJPY")]
    monkeypatch.setattr(L, "scan_contracts", fake_scan)
    with tempfile.TemporaryDirectory() as tmp:
        assert L.run_entries("demo", DEMO, tmp, L.Log(os.path.join(tmp, "l.jsonl")), dt.datetime(2026, 11, 20, 9, 54, tzinfo=L.JST)) == 0
        order = [p for p, _ in sends]
        assert order[:5] == ["USDJPY", "EURJPY", "GBPJPY", "CHFJPY", "CADJPY"]                       # 1 巡目: 全脚を 1 回ずつ
        assert order[5:10] == ["USDJPY", "EURJPY", "GBPJPY", "CHFJPY", "CADJPY"]                     # 2 巡目: 拒否された脚(今回は全部)
        assert order[10:13] == ["USDJPY", "EURJPY", "CADJPY"] and (n["EURJPY"], n["GBPJPY"], n["CHFJPY"]) == (3, 2, 2)   # 3 巡目まで全脚
        # v1.59: 213 が続く脚(USDJPY・CADJPY)は 3 巡で打ち切らず、発注の開始から 38 秒(= 定刻 +30 秒)まで続ける。4 巡目からは 1 巡 2.4 秒以上
        assert set(order[13:]) == {"USDJPY", "CADJPY"} and n["USDJPY"] == n["CADJPY"] and 10 <= n["USDJPY"] <= L.FAST_RETRY_HARD_MAX
        t0 = sends[0][1]; assert L.FAST_RETRY_UNTIL_S - L.FAST_BUY_DELAY - 3.0 <= sends[-1][1] - t0 <= L.FAST_RETRY_UNTIL_S - L.FAST_BUY_DELAY + 3.0
        gaps = [round(b[1] - a[1], 3) for a, b in zip(sends, sends[1:])]
        assert all(abs(g - L.FAST_GAP) < 1e-6 for g in gaps[:12])                                    # 3 巡目までの送信間隔は 1.2 秒(応答待ち込み)
        uj = [tt for p, tt in sends if p == "USDJPY"]; assert all(b - a >= L.FAST_RETRY_ROUND_S - 1e-6 for a, b in zip(uj[2:], uj[3:]))   # 4 巡目からは同じ脚を 2.4 秒以上あけて
        assert sends[4][1] - sends[0][1] < 5.0                                                       # 5 本目の 1 回目は 1 本目の 4.8 秒後(11/20 は 20 秒後)
        rows = open(os.path.join(tmp, "live_entries_demo.csv"), encoding="utf-8").read().splitlines()
        assert len(rows) == 6 and sum(",7000,5,1.5," in r for r in rows) == 3 and sum("buy 拒否 [213]" in r for r in rows) == 2
        state = json.load(open(os.path.join(tmp, "_diag", "live_state.json"), encoding="utf-8"))["2026-11-20"]
        assert {k for k, v in state.items() if v["stake"] == 7000} == {"EURJPY_NK", "GBPJPY_NK", "CHFJPY_NK"} and len(state) == 5

def test_payout_rule():
    leg1h = dict(id="X_1H", pair="AUDJPY", sel="HIGH", entry="08:00", judge="09:00", next=False, stake=8000, wds=[0], months=None, kind="1H")
    leg23 = next(l for l in L.MENU if l["kind"] == "23H")
    assert L.stake_for(leg1h, "1.9") == leg1h["stake"] and L.stake_for(leg1h, "1.84") == 0
    assert L.stake_for(leg23, "1.95") == leg23["stake"] and L.stake_for(leg23, "1.89") == 0
    assert L.stake_for(leg23, "2.0") == int(leg23["stake"] * 1.5) and L.stake_for(leg23, None) == 0

def test_buy_body_and_account_guards():
    assert L.buy_body("X|FE|1H|HIGHLOW|HIGH", "2026-10-25T23:00:00.000Z", 10500) == {"contract": "X|FE|1H|HIGHLOW|HIGH", "amount": 10500, "order_type": "market", "order_properties": {"expiration_time": "2026-10-25T23:00:00.000Z"}}
    assert L.key_matches_account("demo", DEMO) and not L.key_matches_account("demo", REAL)
    assert L.key_matches_account("real", REAL) and not L.key_matches_account("real", DEMO) and not L.key_matches_account("real", "junk")

def test_default_account_is_demo_without_double_opt_in(monkeypatch):
    monkeypatch.setenv("THEOPTION_API_KEY", DEMO); monkeypatch.setenv("THEOPTION_API_KEY_REAL", REAL)
    monkeypatch.setattr(L, "HERE", tempfile.mkdtemp())      # to_config.json 無し → お試し
    assert L.load_account("x")[0] == "demo"
    with open(os.path.join(L.HERE, "to_config.json"), "w", encoding="utf-8") as f: json.dump({"out": "x", "live_real": True}, f)
    assert L.load_account("x") == ("real", REAL)
    monkeypatch.delenv("THEOPTION_API_KEY_REAL"); assert L.load_account("x")[0] == "demo"

def test_config_with_bom_is_read(monkeypatch):
    # to_setup.ps1(PS 5.1 の Set-Content -Encoding UTF8)が書く BOM 付き to_config.json でも live_real を読めること
    monkeypatch.setenv("THEOPTION_API_KEY", DEMO); monkeypatch.setenv("THEOPTION_API_KEY_REAL", REAL)
    monkeypatch.setattr(L, "HERE", tempfile.mkdtemp())
    with open(os.path.join(L.HERE, "to_config.json"), "w", encoding="utf-8-sig") as f: json.dump({"out": "x", "live_real": True}, f)
    assert L.load_account("x") == ("real", REAL)
    with open(os.path.join(L.HERE, "to_config.json"), "w", encoding="utf-8-sig") as f: json.dump({"out": "x"}, f)
    assert L.load_account("x")[0] == "demo"

def test_run_entries_skips_missing_contract_and_records_csv(monkeypatch):
    calls = []
    def fake_rest(base, path, key, body=None, timeout=15):
        calls.append((path, body))
        if path == "/wallet/balance": return 200, {"status": "success", "data": {"balance": 200000}}
        if path == "/trading/buy": return 200, {"status": "success", "data": {"trade": 1, "order_properties": {"strike": 176.1}}}
        return 200, {"status": "success", "data": {"isActive": True}}
    monkeypatch.setattr(L, "rest", fake_rest); monkeypatch.setattr(L, "sleep_until", lambda t: None); monkeypatch.setattr(L.time, "sleep", lambda s: None)
    frames = [upd("EURJPY|FE|23H|HIGHLOW|HIGH", "2026-10-26T21:00:00.000Z", "1.95")]
    async def fake_scan(wss, key, secs, done=None): return frames
    monkeypatch.setattr(L, "scan_contracts", fake_scan)
    with tempfile.TemporaryDirectory() as tmp:
        now = dt.datetime(2026, 10, 26, 6, 58, tzinfo=L.JST)   # 月曜 07:00: 3 本のうち EURJPY だけ契約がある → 1 本購入・2 本「契約なし」
        assert L.run_entries("demo", DEMO, tmp, L.Log(os.path.join(tmp, "l.jsonl")), now) == 0
        rows = open(os.path.join(tmp, "live_entries_demo.csv"), encoding="utf-8").read().splitlines()
        assert len(rows) == 4 and rows[1].startswith("2026-10-26,EURJPY_N6,EURJPY,HIGH,1.95,21300,1,176.1,EURJPY|FE|23H|HIGHLOW|HIGH")
        assert rows[2].startswith("2026-10-26,AUDJPY_N6,AUDJPY,HIGH,,0,") and rows[3].startswith("2026-10-26,NZDJPY_N6,NZDJPY,HIGH,,0,")
        assert [p for p, _ in calls] == ["/trading/health", "/wallet/balance", "/trading/buy"]
        # 同じ日に再実行しても二重発注しない
        assert L.run_entries("demo", DEMO, tmp, L.Log(os.path.join(tmp, "l.jsonl")), now) == 0 and [p for p, _ in calls].count("/trading/buy") == 1

def test_run_entries_retries_transient_216_until_feed_is_live(monkeypatch):
    """v1.5a: 11/2(月)07:00 の実測。業者のレート配信が凍結している間は buy が 216 で拒否される → 15 秒おきに再試行し、配信開始後に約定する。"""
    calls = []; slept = []
    fake_now = {"t": dt.datetime(2026, 11, 9, 7, 0, 10, tzinfo=L.JST)}
    class FakeDT(dt.datetime):
        @classmethod
        def now(cls, tz=None): return fake_now["t"]
    monkeypatch.setattr(L.dt, "datetime", FakeDT)
    def fake_sleep(s): slept.append(s); fake_now["t"] = fake_now["t"] + dt.timedelta(seconds=s)
    monkeypatch.setattr(L.time, "sleep", fake_sleep); monkeypatch.setattr(L, "sleep_until", lambda t: None)
    def fake_rest(base, path, key, body=None, timeout=15):
        calls.append((path, body, timeout, fake_now["t"]))
        if path == "/wallet/balance": return 200, {"status": "success", "data": {"balance": 1005350}}
        if path == "/trading/buy":
            if fake_now["t"] < dt.datetime(2026, 11, 9, 7, 8, 30, tzinfo=L.JST):   # 07:08:30 までレート凍結
                return 200, {"status": "fail", "data": None, "errors": [{"description": "Unable to process your request. Please try again later.", "errorCode": 216}]}
            return 200, {"status": "success", "data": {"trade": 9, "order_properties": {"strike": 175.9}}}
        return 200, {"status": "success", "data": {"isActive": True}}
    monkeypatch.setattr(L, "rest", fake_rest)
    async def fake_scan(wss, key, secs, done=None):
        return [upd(f"{p}|FE|23H|HIGHLOW|HIGH", "2026-11-09T21:00:00.000Z", "1.95", status="Open") for p in ("EURJPY", "AUDJPY", "NZDJPY")]
    monkeypatch.setattr(L, "scan_contracts", fake_scan)
    with tempfile.TemporaryDirectory() as tmp:
        assert L.run_entries("demo", DEMO, tmp, L.Log(os.path.join(tmp, "l.jsonl")), fake_now["t"]) == 0
        buys = [c for c in calls if c[0] == "/trading/buy"]
        first_ok = next(c for c in buys if c[3] >= dt.datetime(2026, 11, 9, 7, 8, 30, tzinfo=L.JST))
        assert first_ok[3] < dt.datetime(2026, 11, 9, 7, 9, 0, tzinfo=L.JST)          # 配信開始から 15 秒以内に約定
        assert all(s in (L.FAST_GAP, 2, L.STALE_RETRY_SECS) or 4.0 <= s <= 8.0 for s in slept)   # 2 秒 → 保留(1.2 秒おきに次の脚)→ 15 秒おきの巡回、約定後の脚間は 4〜8 秒
        rows = open(os.path.join(tmp, "live_entries_demo.csv"), encoding="utf-8").read().splitlines()
        assert len(rows) == 4 and all(",9,175.9," in r for r in rows[1:])            # 3 本とも約定として記録

def test_run_entries_gives_up_at_deadline(monkeypatch):
    fake_now = {"t": dt.datetime(2026, 11, 9, 7, 0, 10, tzinfo=L.JST)}
    class FakeDT(dt.datetime):
        @classmethod
        def now(cls, tz=None): return fake_now["t"]
    monkeypatch.setattr(L.dt, "datetime", FakeDT)
    monkeypatch.setattr(L.time, "sleep", lambda s: fake_now.__setitem__("t", fake_now["t"] + dt.timedelta(seconds=s))); monkeypatch.setattr(L, "sleep_until", lambda t: None)
    n = {"buy": 0}
    def fake_rest(base, path, key, body=None, timeout=15):
        if path == "/wallet/balance": return 200, {"status": "success", "data": {"balance": 1005350}}
        if path == "/trading/buy": n["buy"] += 1; return 200, {"status": "fail", "errors": [{"errorCode": 216}]}
        return 200, {"status": "success", "data": {"isActive": True}}
    monkeypatch.setattr(L, "rest", fake_rest)
    async def fake_scan(wss, key, secs, done=None): return [upd("EURJPY|FE|23H|HIGHLOW|HIGH", "2026-11-09T21:00:00.000Z", "1.95", status="Open")]
    monkeypatch.setattr(L, "scan_contracts", fake_scan)
    with tempfile.TemporaryDirectory() as tmp:
        L.run_entries("demo", DEMO, tmp, L.Log(os.path.join(tmp, "l.jsonl")), fake_now["t"])
        assert dt.datetime(2026, 11, 9, 7, 29, 0, tzinfo=L.JST) <= fake_now["t"] <= dt.datetime(2026, 11, 9, 7, 30, 30, tzinfo=L.JST) and n["buy"] >= 100   # v1.43: 07:30 で打ち切り(約 120 回)
        rows = open(os.path.join(tmp, "live_entries_demo.csv"), encoding="utf-8").read().splitlines()
        row = next(r for r in rows if ",EURJPY_N6," in r)
        assert "buy 拒否 [216]" in row and ",0,,," in row

def test_v114_frozen_leg_does_not_block_other_legs(monkeypatch):
    """v1.14(追補72): 11/16(月)の実測。EURJPY が 216 で 10 分凍結している間、AUDJPY・NZDJPY は試行されなかった → 凍結中の脚は保留に回し、配信が戻った脚から建てる。"""
    fake_now = {"t": dt.datetime(2026, 11, 16, 7, 0, 10, tzinfo=L.JST)}
    class FakeDT(dt.datetime):
        @classmethod
        def now(cls, tz=None): return fake_now["t"]
    monkeypatch.setattr(L.dt, "datetime", FakeDT)
    monkeypatch.setattr(L.time, "sleep", lambda s: fake_now.__setitem__("t", fake_now["t"] + dt.timedelta(seconds=s))); monkeypatch.setattr(L, "sleep_until", lambda t: None)
    T = lambda h, m, s=0: dt.datetime(2026, 11, 16, h, m, s, tzinfo=L.JST)
    thaw = {"EURJPY": T(7, 45), "AUDJPY": T(7, 3), "NZDJPY": T(7, 0)}   # EURJPY は打ち切り(v1.43: 07:30)まで凍結、AUDJPY は 07:03 まで、NZDJPY は最初から配信あり
    fills = {}; tries = {"EURJPY": 0, "AUDJPY": 0, "NZDJPY": 0}
    def fake_rest(base, path, key, body=None, timeout=15):
        if path == "/wallet/balance": return 200, {"status": "success", "data": {"balance": 400000}}
        if path == "/trading/buy":
            p = body["contract"][:6]; tries[p] += 1
            if fake_now["t"] < thaw[p]: return 200, {"status": "fail", "errors": [{"errorCode": 216}]}
            assert p not in fills; fills[p] = fake_now["t"]
            return 200, {"status": "success", "data": {"trade": 7, "order_properties": {"strike": 1.0}}}
        return 200, {"status": "success", "data": {"isActive": True}}
    monkeypatch.setattr(L, "rest", fake_rest)
    async def fake_scan(wss, key, secs, done=None):
        return [upd(f"{p}|FE|23H|HIGHLOW|HIGH", "2026-11-16T21:00:00.000Z", "1.95", status="Open") for p in ("EURJPY", "AUDJPY", "NZDJPY")]
    monkeypatch.setattr(L, "scan_contracts", fake_scan)
    with tempfile.TemporaryDirectory() as tmp:
        assert L.run_entries("demo", DEMO, tmp, L.Log(os.path.join(tmp, "l.jsonl")), fake_now["t"]) == 0
        assert fills["NZDJPY"] < T(7, 0, 30)                          # 凍結していない脚は待たされない
        assert T(7, 3) <= fills["AUDJPY"] < T(7, 3, 25)               # 配信が戻ってから一巡以内
        assert "EURJPY" not in fills and fake_now["t"] <= T(7, 30, 30) and tries["EURJPY"] >= 100   # 凍結したままの脚だけ 07:30 で見送り(v1.43)
        rows = open(os.path.join(tmp, "live_entries_demo.csv"), encoding="utf-8").read().splitlines()
        assert len(rows) == 4 and sum(",7,1.0," in r for r in rows) == 2 and sum("buy 拒否 [216]" in r for r in rows) == 1
        state = json.load(open(os.path.join(tmp, "_diag", "live_state.json"), encoding="utf-8"))["2026-11-16"]
        assert state["AUDJPY_N6"]["stake"] == 22700 and state["NZDJPY_N6"]["stake"] == 18700 and state["EURJPY_N6"]["stake"] == 0
        # 再実行しても二重発注しない
        n0 = sum(tries.values()); L.run_entries("demo", DEMO, tmp, L.Log(os.path.join(tmp, "l.jsonl")), T(7, 0, 10)); assert sum(tries.values()) == n0

def test_v115_monday_legs_skip_jp_holiday(monkeypatch):
    """v1.15(追補74): 日本の祝日(振替休日・年末年始を含む)の月曜は月曜 3 本を見送る。他の脚と通常の月曜は不変。"""
    mon = [l for l in L.MENU if l["id"].endswith("_N6")]; assert len(mon) == 3 and all(l.get("skip_jp_holiday") for l in mon)
    assert [l["id"] for l in L.MENU if l.get("skip_jp_holiday")] == ["EURJPY_N6", "AUDJPY_N6", "NZDJPY_N6"]
    D = dt.date
    for hol in (D(2026, 11, 23), D(2027, 1, 11), D(2027, 3, 22), D(2026, 5, 4), D(2029, 12, 31)):   # 勤労感謝の日・成人の日・振替休日・みどりの日・年末
        assert hol.weekday() == 0 and not any(L.is_due_today(l, hol) for l in mon), hol
    for normal in (D(2026, 11, 16), D(2026, 11, 30), D(2026, 12, 7)):
        assert all(L.is_due_today(l, normal) for l in mon), normal
    eg = next(l for l in L.MENU if l["id"] == "EURGBP_N6L"); assert L.is_due_today(eg, D(2026, 11, 23))            # 23:00 EURGBP は祝日でも建てる
    assert L.legs_for_slot(dt.datetime(2026, 11, 23, 6, 58, tzinfo=L.JST)) == []
    assert [l["id"] for l in L.legs_for_slot(dt.datetime(2026, 11, 23, 22, 58, tzinfo=L.JST))] == ["EURGBP_N6L"]
    assert len(L.legs_for_slot(dt.datetime(2026, 11, 30, 6, 58, tzinfo=L.JST))) == 3
    # 祝日の 06:58 起動: 発注も残高照会もせず、見送りを記録して終了
    calls = []
    monkeypatch.setattr(L, "rest", lambda *a, **k: calls.append(a) or (200, {}))
    with tempfile.TemporaryDirectory() as tmp:
        lp = os.path.join(tmp, "l.jsonl")
        assert L.run_entries("real", REAL, tmp, L.Log(lp), dt.datetime(2026, 11, 23, 6, 58, tzinfo=L.JST), only_ids=set()) == 0 and calls == []
        txt = open(lp, encoding="utf-8").read(); assert '"skip"' in txt and "EURJPY_N6" in txt and "2026-11-23" in txt
        assert not os.path.exists(os.path.join(tmp, "live_entries_real.csv"))

def test_v16_per_leg_account_routing(monkeypatch):
    """v1.6(追補37・裁定 B): live_real でも demo_legs(既定: 月曜 3 本 + 仲値 3 本)はお試し口座、EURGBP 23:00 と AUDJPY 02:00 は実口座。"""
    monkeypatch.setenv("THEOPTION_API_KEY", DEMO); monkeypatch.setenv("THEOPTION_API_KEY_REAL", REAL)
    monkeypatch.setattr(L, "HERE", tempfile.mkdtemp()); monkeypatch.setattr(L, "keep_awake", lambda: None)
    with open(os.path.join(L.HERE, "to_config.json"), "w", encoding="utf-8-sig") as f: json.dump({"out": "x", "live_real": True}, f)
    runs = []
    monkeypatch.setattr(L, "run_entries", lambda acc, key, out, log, now, only_ids=None: runs.append((acc, key, tuple(sorted(only_ids)))) or 0)
    class FakeDT(dt.datetime):
        @classmethod
        def now(cls, tz=None): return FakeDT.t
    monkeypatch.setattr(L.dt, "datetime", FakeDT)
    with tempfile.TemporaryDirectory() as tmp:
        FakeDT.t = dt.datetime(2026, 11, 3, 22, 58, tzinfo=L.JST)     # 火曜 22:58 → 23:00 EURGBP(11 月は対象月)は実口座
        assert L.main(["--out", tmp]) == 0 and runs == [("real", REAL, ("EURGBP_N6L",))]
        runs.clear(); FakeDT.t = dt.datetime(2026, 11, 4, 1, 58, tzinfo=L.JST)   # 水曜 01:58 → 02:00 AUDJPY プール脚は実口座
        assert L.main(["--out", tmp]) == 0 and runs == [("real", REAL, ("AUDJPY_02", "USDJPY_02"))]
        runs.clear(); FakeDT.t = dt.datetime(2026, 11, 9, 6, 58, tzinfo=L.JST)   # 月曜 06:58 → v1.10: 3 本は実口座
        assert L.main(["--out", tmp]) == 0 and runs == [("real", REAL, ("AUDJPY_N6", "EURJPY_N6", "NZDJPY_N6"))]
        runs.clear(); FakeDT.t = dt.datetime(2026, 11, 5, 9, 54, tzinfo=L.JST)   # ゴトー日 09:54 → v1.13: 仲値 5 本も実口座
        assert L.main(["--out", tmp]) == 0 and runs == [("real", REAL, ("CADJPY_NK", "CHFJPY_NK", "EURJPY_NK", "GBPJPY_NK", "USDJPY_NK"))]
        # demo_legs に書いた脚だけお試しに戻せる
        with open(os.path.join(L.HERE, "to_config.json"), "w", encoding="utf-8-sig") as f: json.dump({"out": "x", "live_real": True, "demo_legs": ["EURJPY_N6", "AUDJPY_N6", "NZDJPY_N6"]}, f)
        runs.clear(); FakeDT.t = dt.datetime(2026, 11, 9, 6, 58, tzinfo=L.JST)
        assert L.main(["--out", tmp]) == 0 and runs == [("demo", DEMO, ("AUDJPY_N6", "EURJPY_N6", "NZDJPY_N6"))]
        # live_real が無ければ従来どおり全脚お試し(実口座キーがあっても)
        with open(os.path.join(L.HERE, "to_config.json"), "w", encoding="utf-8-sig") as f: json.dump({"out": "x"}, f)
        runs.clear(); FakeDT.t = dt.datetime(2026, 11, 3, 22, 58, tzinfo=L.JST)
        assert L.main(["--out", tmp]) == 0 and runs == [("demo", DEMO, ("EURGBP_N6L",))]
        # 実口座キーの iss が合わなければその口座は止まる(お試し側は影響なし)
        with open(os.path.join(L.HERE, "to_config.json"), "w", encoding="utf-8-sig") as f: json.dump({"out": "x", "live_real": True}, f)
        monkeypatch.setenv("THEOPTION_API_KEY_REAL", DEMO); runs.clear()
        assert L.main(["--out", tmp]) == 3 and runs == []
        monkeypatch.setenv("THEOPTION_API_KEY_REAL", REAL)
        # --settle は実口座・お試しの両方
        settles = []; monkeypatch.setattr(L, "run_settle", lambda acc, key, out, log: settles.append(acc) or 0)
        assert L.main(["--settle", "--out", tmp]) == 0 and settles == ["real", "demo"]

def test_v17_gotobi_kind_and_stake():
    """v1.7(追補43): 仲値脚は 25 日 ×1.5 / 月末 ×0.75 / 他 ×1.0。前倒し後の日付から名目ゴトー日を判定する。"""
    K = L.gotobi_kind
    assert K(dt.date(2026, 11, 5)) == "other" and K(dt.date(2026, 11, 13)) == "other"   # 11/15 日曜 → 11/13 金曜
    assert K(dt.date(2026, 11, 25)) == "25" and K(dt.date(2026, 10, 23)) == "25"        # 10/25 日曜 → 10/23 金曜
    assert K(dt.date(2026, 11, 30)) == "eom" and K(dt.date(2026, 1, 30)) == "eom"        # 1/31 土曜 → 1/30 金曜
    assert K(dt.date(2026, 12, 30)) == "eom" and K(dt.date(2026, 5, 1)) == "other"       # 大晦日前倒し / 5/5 → 5/1
    assert K(dt.date(2026, 11, 4)) is None and K(dt.date(2026, 11, 7)) is None
    nk = next(l for l in L.MENU if l["id"] == "USDJPY_NK"); mon = next(l for l in L.MENU if l["id"] == "EURJPY_N6")
    assert L.stake_for(nk, "1.85", dt.date(2026, 11, 25)) == 10500 and L.stake_for(nk, "1.85", dt.date(2026, 11, 30)) == 5200
    assert L.stake_for(nk, "1.85", dt.date(2026, 11, 5)) == 7000 and L.stake_for(nk, "1.85") == 7000      # day 無しは従来どおり
    assert L.stake_for(nk, "2.0", dt.date(2026, 11, 25)) == 15800                                         # BOOST ×1.5 と重なれば 7000×1.5×1.5=15,750 → 100 円丸め
    assert L.stake_for(mon, "1.95", dt.date(2026, 11, 30)) == 21300                                       # 23H 脚は影響なし
    assert 72700 + 5 * 10500 <= L.DAILY_STAKE_CAP and 72700 * L.BOOST_MULT + 5 * 10500 <= L.DAILY_STAKE_CAP   # 25 日が月曜でも日次上限内(v1.8)


def test_skew_gate_record_only(monkeypatch):
    """v1.11: SKEW 門は記録のみ。分位は直前 251 営業日のうち当日値より小さい割合、門 = 0.8 超。月曜 3 本にだけ記録し、失敗しても発注は変えない。"""
    d0 = dt.date(2025, 1, 1); days = []; d = d0
    while len(days) < 300:
        if d.weekday() < 5: days.append(d)
        d += dt.timedelta(days=1)
    fri = [x for x in days if x.weekday() == 4][-1]; mon = fri + dt.timedelta(days=3)
    def csv_for(v_fri): return "DATE,SKEW\n" + "\n".join(f"{x:%m/%d/%Y},{(v_fri if x == fri else 100 + (i % 100)):.2f}" for i, x in enumerate(days))
    st = L.skew_gate_state(csv_for(250.0), mon); assert st["ref_date"] == str(fri) and st["pct"] == 1.0 and st["on"] is True and st["stale_days"] == 0
    st = L.skew_gate_state(csv_for(50.0), mon); assert st["pct"] == 0.0 and st["on"] is False
    st = L.skew_gate_state(csv_for(179.5), mon); assert 0.7 < st["pct"] <= 0.8 and st["on"] is False     # 80 分位「超」だけ ON
    with pytest.raises(ValueError): L.skew_gate_state("DATE,SKEW\n01/02/2025,120\n", mon)
    legs_mon = [l for l in L.MENU if l["id"] in L.SKEW_LEGS]; legs_other = [l for l in L.MENU if l["id"] == "EURGBP_N6L"]
    with tempfile.TemporaryDirectory() as tmp:
        log = L.Log(os.path.join(tmp, "l.jsonl"))
        assert L.record_skew_gate(mon, legs_other, tmp, log) is None and not os.path.exists(os.path.join(tmp, "skew_gate_log.csv"))
        st = L.record_skew_gate(mon, legs_mon, tmp, log); assert "error" in st                                  # 取得失敗でも例外にしない
        monkeypatch.setattr(L, "fetch_skew_csv", lambda timeout=12: csv_for(250.0))
        st = L.record_skew_gate(mon, legs_mon, tmp, log); assert st["on"] is True
        rows = open(os.path.join(tmp, "skew_gate_log.csv"), encoding="utf-8").read().splitlines()
        assert rows[0] == "date,ref_date,skew,pct,on,error" and len(rows) == 3 and rows[2].startswith(f"{mon},{fri},250.0,1.0,True,")


def test_runup_record_only(monkeypatch):
    """v1.12: 仲値 run-up は記録のみ。09:30 と発注直前のレート差(pip)と上げ/下げを残し、余裕が無ければ飛ばす。ゴトー日以外は 09:30 の記録もしない。"""
    r0 = {"USDJPY": {"rate": 158.00}, "EURJPY": {"rate": 177.50}, "CADJPY": {"rate": 112.00}}
    r1 = {"USDJPY": {"rate": 158.05}, "EURJPY": {"rate": 177.44}, "GBPJPY": {"rate": 212.0}, "CADJPY": {"rate": 112.00}}
    assert L.runup_rows(r0, r1) == [("USDJPY", 158.0, 158.05, 5.0, True), ("EURJPY", 177.5, 177.44, -6.0, False), ("CADJPY", 112.0, 112.0, 0.0, False)]
    assert L.runup_rows(None, r1) == [] and L.runup_rows(r0, {"_error": "x"}) == []
    with tempfile.TemporaryDirectory() as tmp:
        log = L.Log(os.path.join(tmp, "l.jsonl")); slept = []
        monkeypatch.setattr(L, "sleep_until", lambda t: slept.append(t)); monkeypatch.setattr(L, "snap_rates_sync", lambda wss, key, pairs, secs: r0)
        assert L.run_ratesnap("demo", DEMO, tmp, log, dt.datetime(2026, 11, 19, 9, 29, tzinfo=L.JST)) == 0 and slept == []            # 11/19 はゴトー日でない
        assert L.run_ratesnap("demo", DEMO, tmp, log, dt.datetime(2026, 11, 20, 9, 29, tzinfo=L.JST)) == 0 and len(slept) == 1
        assert json.load(open(L.runup_path(tmp), encoding="utf-8"))["2026-11-20"]["USDJPY"]["rate"] == 158.0
        monkeypatch.setattr(L, "snap_rates_sync", lambda wss, key, pairs, secs: r1); day = dt.date(2026, 11, 20)
        assert L.record_runup("wss://x", DEMO, day, dt.datetime.now(L.JST) + dt.timedelta(seconds=2), tmp, log) is None                 # 残り 5 秒未満 → 飛ばす
        rows = L.record_runup("wss://x", DEMO, day, dt.datetime.now(L.JST) + dt.timedelta(seconds=30), tmp, log); assert len(rows) == 3
        lines = open(os.path.join(tmp, "nk_runup_log.csv"), encoding="utf-8").read().splitlines()
        assert lines[0] == "date,pair,rate_0930,rate_pre,pip,up" and lines[1] == "2026-11-20,USDJPY,158.0,158.05,5.0,True" and len(lines) == 4

def test_v117_friday_state_and_record_only(monkeypatch):
    """v1.17(追補96): 前の金曜の騰落は記録のみ。木 21:00 UTC → 金 21:00 UTC。金曜 21:00 の足が無い(夏時間の引け)ときは直前の足の終値。取得失敗は error を残して発注は続く。"""
    day = dt.date(2026, 11, 30)   # 月曜。金曜 = 11/27、木曜 = 11/26
    H = lambda d, h, o, c: (dt.datetime(2026, 11, d, h), o, c)
    bars = [H(26, 20, 174.00, 174.10), H(26, 21, 174.20, 174.25), H(27, 19, 173.90, 173.80), H(27, 20, 173.80, 173.50), H(27, 21, 173.40, 173.45)]
    st = L.friday_state(bars, day); assert st == {"thu": 174.2, "fri": 173.4, "ret_bp": -45.9, "down": True}
    st2 = L.friday_state(bars[:-1], day); assert st2["fri"] == 173.5 and st2["down"] is True                    # 金曜 21:00 の足なし → 20:00 の足の終値
    up = L.friday_state([H(26, 21, 174.0, 174.0), H(27, 21, 174.0, 174.0)], day); assert up["down"] is False and up["ret_bp"] == 0.0   # 変わらず = 下落ではない
    with pytest.raises(ValueError): L.friday_state([H(27, 21, 1.0, 1.0)], day)
    legs = [l for l in L.MENU if l["id"] in ("EURJPY_N6", "NZDJPY_N6", "EURGBP_N6L")]
    with tempfile.TemporaryDirectory() as tmp:
        log = L.Log(os.path.join(tmp, "l.jsonl"))
        out = L.record_friday(day, legs, tmp, log); assert set(out) == {"EURJPY_N6", "NZDJPY_N6"} and all("error" in v for v in out.values())   # 既定のテスト環境は offline
        monkeypatch.setattr(L, "fetch_hourly", lambda pair, timeout=12: bars)
        out = L.record_friday(day, legs, tmp, log); assert out["EURJPY_N6"]["down"] is True
        lines = open(os.path.join(tmp, "fri_down_log.csv"), encoding="utf-8").read().splitlines()
        assert lines[0] == "date,pair,thu,fri,ret_bp,down,error" and len(lines) == 5 and lines[3] == "2026-11-30,EURJPY,174.2,173.4,-45.9,True,"
        assert L.record_friday(day, [l for l in L.MENU if l.get("gotobi")], tmp, log) == {}                      # 月曜 3 本以外では何もしない

def _nk_run(monkeypatch, tmp, r0, r1):
    """11/20(ゴトー日・倍率 1.0)の 09:55 仲値を、09:30 のレート r0・発注直前のレート r1 で 1 回走らせ、通貨ごとの発注額を返す。"""
    clock = {"t": 1000.0}; bought = {}
    monkeypatch.setattr(L.time, "time", lambda: clock["t"]); monkeypatch.setattr(L.time, "sleep", lambda s: clock.__setitem__("t", clock["t"] + s))
    monkeypatch.setattr(L, "sleep_until", lambda t: None)
    def fake_rest(base, path, key, body=None, timeout=15):
        if path == "/wallet/balance": return 200, {"status": "success", "data": {"balance": 300000}}
        if path == "/trading/buy": bought[body["contract"][:6]] = body["amount"]; return 200, {"status": "success", "data": {"trade": 5, "order_properties": {"strike": 1.5}}}
        return 200, {"status": "success", "data": {"isActive": True}}
    monkeypatch.setattr(L, "rest", fake_rest)
    async def fake_scan(wss, key, secs, done=None):
        return [upd(f"{p}|FE|15M|HIGHLOW|LOW", "2026-11-20T01:05:00.000Z", "1.85", status="Unknown") for p in ("USDJPY", "EURJPY", "GBPJPY", "CHFJPY", "CADJPY")]
    monkeypatch.setattr(L, "scan_contracts", fake_scan)
    os.makedirs(os.path.join(tmp, "_diag"), exist_ok=True); json.dump({"2026-11-20": r0}, open(L.runup_path(tmp), "w", encoding="utf-8"))
    monkeypatch.setattr(L, "snap_rates_sync", lambda wss, key, pairs, secs: r1)
    monkeypatch.setattr(L, "record_runup", lambda wss, key, day, entry0, out_dir, log: L.runup_rows(r0, r1))     # 残り時間の判定はテスト対象外(test_runup_record_only で確認済み)
    assert L.run_entries("demo", DEMO, tmp, L.Log(os.path.join(tmp, "l.jsonl")), dt.datetime(2026, 11, 20, 9, 54, tzinfo=L.JST)) == 0
    return bought

def test_v117_runup_sizing_off_keeps_stakes_and_logs_shadow(monkeypatch):
    """v1.17: RUNUP_SIZING は既定 OFF。発注額は変えず、ON だった場合の額(stake_if_sized)だけを記録する。"""
    monkeypatch.setattr(L, "RUNUP_SIZING", False)
    r0 = {"USDJPY": {"rate": 158.00}, "EURJPY": {"rate": 177.50}, "CADJPY": {"rate": 112.00}}
    r1 = {"USDJPY": {"rate": 158.05}, "EURJPY": {"rate": 177.44}, "CADJPY": {"rate": 112.00}, "GBPJPY": {"rate": 212.0}}
    with tempfile.TemporaryDirectory() as tmp:
        bought = _nk_run(monkeypatch, tmp, r0, r1)
        assert bought == {p: 7000 for p in ("USDJPY", "EURJPY", "GBPJPY", "CHFJPY", "CADJPY")}
        g = {j["frame"]["leg"]: j["frame"] for j in map(json.loads, open(os.path.join(tmp, "l.jsonl"), encoding="utf-8")) if j["kind"] == "gotobi"}
        assert g["USDJPY_NK"]["stake"] == 7000 and g["USDJPY_NK"]["stake_if_sized"] == 9800 and g["USDJPY_NK"]["runup_mult"] == 1.4
        assert g["EURJPY_NK"]["stake_if_sized"] == 2800 and g["CADJPY_NK"]["stake_if_sized"] == 2800               # 下げ・変わらずは ×0.4
        assert g["GBPJPY_NK"]["stake_if_sized"] == 7000 and g["CHFJPY_NK"]["runup_mult"] == 1.0                    # レートが片方でも無い通貨は ×1.0

def test_v117_runup_sizing_on_changes_stakes(monkeypatch):
    """v1.17: RUNUP_SIZING を ON にした場合(将来の版)。上げ ×1.4 / 他 ×0.4 / レート無し ×1.0。ゴトー日の倍率(25 日 ×1.5 など)の後に掛け、100 円単位。"""
    monkeypatch.setattr(L, "RUNUP_SIZING", True)
    assert L.runup_mult("USDJPY", [("USDJPY", 1, 2, 5.0, True)]) == 1.4 and L.runup_mult("USDJPY", [("USDJPY", 1, 1, 0.0, False)]) == 0.4 and L.runup_mult("USDJPY", None) == 1.0
    r0 = {"USDJPY": {"rate": 158.00}, "EURJPY": {"rate": 177.50}, "CADJPY": {"rate": 112.00}}
    r1 = {"USDJPY": {"rate": 158.05}, "EURJPY": {"rate": 177.44}, "CADJPY": {"rate": 112.00}}
    with tempfile.TemporaryDirectory() as tmp:
        bought = _nk_run(monkeypatch, tmp, r0, r1)
        assert bought == {"USDJPY": 9800, "EURJPY": 2800, "GBPJPY": 7000, "CHFJPY": 7000, "CADJPY": 2800}
        rows = open(os.path.join(tmp, "live_entries_demo.csv"), encoding="utf-8").read().splitlines()
        assert any(",USDJPY,LOW,1.85,9800," in r for r in rows) and any(",EURJPY,LOW,1.85,2800," in r for r in rows)

def test_v118_stake_scale_and_cap(monkeypatch):
    """v1.18(追補102): 発注額 = 基準額 × STAKE_SCALE(100 円単位)。1.49 で 50 万円版。1 日上限 240,000 に収まること。"""
    monkeypatch.setattr(L, "STAKE_SCALE", 1.49)
    by = {l["id"]: L.base_stake(l) for l in L.MENU + L.ME_LEGS}
    assert by["EURJPY_N6"] == 31700 and by["AUDJPY_N6"] == 33800 and by["NZDJPY_N6"] == 27900 and by["EURGBP_N6L"] == 14900 and by["AUDJPY_02"] == 7200
    assert by["USDJPY_NK"] == 10400 and by["EURUSD_ME"] == 14900
    nk = next(l for l in L.MENU if l["id"] == "USDJPY_NK"); mon = next(l for l in L.MENU if l["id"] == "EURJPY_N6")
    assert L.stake_for(nk, "1.85", dt.date(2026, 11, 25)) == 15600 and L.stake_for(nk, "1.85", dt.date(2026, 11, 30)) == 7800 and L.stake_for(mon, "1.95", dt.date(2026, 11, 30)) == 31700
    assert L.stake_for(mon, "1.89") == 0 and L.stake_for(mon, "2.0") == 47550
    monday = 31700 + 33800 + 27900
    assert monday + 5 * 15600 + 14900 <= L.DAILY_STAKE_CAP and monday + 5 * 7800 + 14900 + 3 * 14900 <= L.DAILY_STAKE_CAP

def test_v118_month_end_legs_calendar():
    """v1.18: 月末脚の日付。ロンドンの最終営業日(土日は前倒し)。夏時間は同日 23:00 JST、冬時間は翌日 00:00 JST。それ以外の日は無い。"""
    w = L.month_end_legs(dt.date(2026, 12, 1)); assert [l["id"] for l in w][:4] == ["EURUSD_ME", "GBPUSD_ME", "AUDUSD_ME", "USDCHF_ME"] and w[0]["entry"] == "00:00" and w[0]["judge"] == "01:00" and w[0]["_ldn"] == dt.date(2026, 11, 30)
    assert L.judge_utc(w[0], dt.date(2026, 12, 1)) == dt.datetime(2026, 11, 30, 16, 0, tzinfo=L.UTC)             # ロンドン 16:00(冬)
    assert L.month_end_legs(dt.date(2026, 11, 30)) == [] and L.month_end_legs(dt.date(2026, 12, 2)) == []
    s = L.month_end_legs(dt.date(2026, 7, 31)); assert s[0]["entry"] == "23:00" and s[0]["next"] is True and L.judge_utc(s[0], dt.date(2026, 7, 31)) == dt.datetime(2026, 7, 31, 15, 0, tzinfo=L.UTC)   # ロンドン 16:00(夏)
    assert [l["id"] for l in L.month_end_legs(dt.date(2026, 8, 1))] == [l["id"] for l in L.MP_LEGS]   # v1.40: 夏時間は翌日 00:00 に値決めの直後の 5 本
    o = L.month_end_legs(dt.date(2026, 10, 31)); assert o and o[0]["_ldn"] == dt.date(2026, 10, 30) and o[0]["entry"] == "00:00"   # 10/31 は土曜 → 10/30(金)。夏時間は 10/25 に終了済み
    assert L.month_end_legs(dt.date(2026, 10, 30)) == []
    m = L.month_end_legs(dt.date(2026, 5, 29)); assert m and m[0]["entry"] == "23:00"                              # 5/31 は日曜 → 5/29(金)
    assert L.london_bst(dt.date(2026, 3, 29)) and not L.london_bst(dt.date(2026, 3, 27)) and not L.london_bst(dt.date(2026, 10, 25))
    slot = L.legs_for_slot(dt.datetime(2026, 11, 30, 23, 58, tzinfo=L.JST)); assert sorted(l["id"] for l in slot) == ["AUDUSD_ME", "EURUSD_ME", "GBPUSD_ME", "USDCHF_ME", "USDJPY_00"] and slot[0]["_day"] == dt.date(2026, 12, 1)   # v1.29: 火曜 00:00 の USDJPY_00 も同じ起動
    slot = L.legs_for_slot(dt.datetime(2026, 7, 31, 22, 58, tzinfo=L.JST)); assert sorted(l["id"] for l in slot) == ["AUDUSD_ME", "EURGBP_N6L", "EURUSD_ME", "GBPUSD_ME", "USDCHF_ME"]

def test_v118_spx_state():
    """v1.18: S&P500 の月間騰落。当日(ロンドンの最終営業日)の足は使わず、前営業日の終値と前月末の終値を比べる。足りない・古いときは例外(= 見送り)。"""
    D = dt.date; bars = [(D(2026, 10, 29), 5000.0), (D(2026, 10, 30), 5010.0), (D(2026, 11, 2), 5050.0), (D(2026, 11, 27), 5100.0), (D(2026, 11, 30), 4000.0)]
    st = L.spx_mtd_state(bars, D(2026, 11, 30)); assert st == {"ref": "2026-11-27", "base": "2026-10-30", "mtd_pct": 1.8, "up": True}
    assert L.spx_mtd_state([(D(2026, 10, 30), 5010.0), (D(2026, 11, 27), 5010.0)], D(2026, 11, 30))["up"] is False       # 変わらず = 株高ではない
    with pytest.raises(ValueError): L.spx_mtd_state([(D(2026, 11, 27), 5100.0)], D(2026, 11, 30))                         # 前月の足が無い
    with pytest.raises(ValueError): L.spx_mtd_state([(D(2026, 10, 30), 5010.0), (D(2026, 11, 20), 5100.0)], D(2026, 11, 30))   # 直近の足が 6 日以上前

def _me_run(monkeypatch, tmp, spx):
    monkeypatch.setattr(L, "STAKE_SCALE", 1.49); monkeypatch.setattr(L, "sleep_until", lambda t: None); monkeypatch.setattr(L.time, "sleep", lambda s: None)
    bought = []
    def fake_rest(base, path, key, body=None, timeout=15):
        if path == "/wallet/balance": return 200, {"status": "success", "data": {"balance": 450000}}
        if path == "/trading/buy": bought.append((body["contract"], body["amount"])); return 200, {"status": "success", "data": {"trade": 9, "order_properties": {"strike": 1.1}}}
        return 200, {"status": "success", "data": {"isActive": True}}
    monkeypatch.setattr(L, "rest", fake_rest)
    async def fake_scan(wss, key, secs, done=None):
        return [upd(f"{p}|FE|1H|HIGHLOW|{sel}", "2026-11-30T16:00:00.000Z", "1.90") for p in ("EURUSD", "GBPUSD", "AUDUSD", "USDCHF") for sel in ("HIGH", "LOW")]
    monkeypatch.setattr(L, "scan_contracts", fake_scan)
    def gone(timeout=12): raise OSError("offline")
    monkeypatch.setattr(L, "fetch_spx_daily", (lambda timeout=12: spx) if spx is not None else gone)
    assert L.run_entries("demo", DEMO, tmp, L.Log(os.path.join(tmp, "l.jsonl")), dt.datetime(2026, 11, 30, 23, 58, tzinfo=L.JST)) == 0
    return bought, open(os.path.join(tmp, "live_entries_demo.csv"), encoding="utf-8").read().splitlines()

def test_v118_month_end_buys_high_only_when_spx_up(monkeypatch):
    """v1.18: 月末脚。S&P500 が月間プラスなら 3 通貨を HIGH で 14,900 円ずつ。マイナスの月と取得失敗の月は発注せず、見送りを記録する(同じ日に再実行しても発注しない)。
    v1.32: USDCHF は株高の月 LOW / 株安の月 HIGH(基準額 15,000)。取得失敗の月は 4 本とも見送り。"""
    D = dt.date; up = [(D(2026, 10, 30), 5000.0), (D(2026, 11, 27), 5100.0)]; dn = [(D(2026, 10, 30), 5000.0), (D(2026, 11, 27), 4900.0)]
    chf = int(round(15000 * 1.49 / 100) * 100)
    with tempfile.TemporaryDirectory() as tmp:
        bought, rows = _me_run(monkeypatch, tmp, up)
        assert bought == [(f"{p}|FE|1H|HIGHLOW|HIGH", 14900) for p in ("EURUSD", "GBPUSD", "AUDUSD")] + [("USDCHF|FE|1H|HIGHLOW|LOW", chf)]
        rows = [r for r in rows if "USDJPY_00" not in r]; assert len(rows) == 5 and rows[1].startswith("2026-12-01,EURUSD_ME,EURUSD,HIGH,1.90,14900,9,1.1,EURUSD|FE|1H|HIGHLOW|HIGH")   # v1.29: 同じ起動の USDJPY_00(契約なしで見送り)の行は除いて数える
        assert rows[4].startswith(f"2026-12-01,USDCHF_ME,USDCHF,LOW,1.90,{chf},")
    with tempfile.TemporaryDirectory() as tmp:   # 株安の月: 3 本は見送り、USDCHF だけ HIGH
        bought, rows = _me_run(monkeypatch, tmp, dn)
        rows = [r for r in rows if "USDJPY_00" not in r]; assert bought == [("USDCHF|FE|1H|HIGHLOW|HIGH", chf)] and len(rows) == 5
        assert all(",0,,,," in r and "月間 -2.0%" in r for r in rows[1:4]) and rows[4].startswith(f"2026-12-01,USDCHF_ME,USDCHF,HIGH,1.90,{chf},")
        state = json.load(open(os.path.join(tmp, "_diag", "live_state.json"), encoding="utf-8"))["2026-12-01"]
        assert all(state[i]["stake"] == 0 for i in ("EURUSD_ME", "GBPUSD_ME", "AUDUSD_ME")) and state["USDCHF_ME"]["stake"] == chf
        assert L.run_entries("demo", DEMO, tmp, L.Log(os.path.join(tmp, "l.jsonl")), dt.datetime(2026, 11, 30, 23, 59, tzinfo=L.JST)) == 0 and len(bought) == 1
    with tempfile.TemporaryDirectory() as tmp:   # 取得失敗: 4 本とも見送り
        bought, rows = _me_run(monkeypatch, tmp, None)
        rows = [r for r in rows if "USDJPY_00" not in r]; assert bought == [] and len(rows) == 5 and all(",0,,,," in r and "取得失敗" in r for r in rows[1:])
        state = json.load(open(os.path.join(tmp, "_diag", "live_state.json"), encoding="utf-8"))["2026-12-01"]
        assert set(state) - {"USDJPY_00"} == {"EURUSD_ME", "GBPUSD_ME", "AUDUSD_ME", "USDCHF_ME"} and all(v["stake"] == 0 for v in state.values())
        assert L.run_entries("demo", DEMO, tmp, L.Log(os.path.join(tmp, "l.jsonl")), dt.datetime(2026, 11, 30, 23, 59, tzinfo=L.JST)) == 0 and bought == []

def test_v119_sizing_is_on_and_scale(monkeypatch):
    """v1.19(追補104): 強弱は 2 つともオン、倍率 1.67、1 日上限 300,000。最大の日(金曜下落の月曜 + 25 日の仲値が全通貨上げ + EURGBP)が上限内。"""
    monkeypatch.setattr(L, "STAKE_SCALE", 1.67)
    assert L.RUNUP_SIZING is True and L.FRI_SIZING is True
    by = {l["id"]: L.base_stake(l) for l in L.MENU + L.ME_LEGS}
    assert (by["EURJPY_N6"], by["AUDJPY_N6"], by["NZDJPY_N6"], by["EURGBP_N6L"], by["AUDJPY_02"], by["USDJPY_NK"], by["EURUSD_ME"]) == (35600, 37900, 31200, 16700, 8000, 11700, 16700)
    mon = sum(round(by[k] * 1.25 / 100) * 100 for k in ("EURJPY_N6", "AUDJPY_N6", "NZDJPY_N6")); nk = round(round(11700 * 1.5 / 100) * 100 * 1.4 / 100) * 100
    assert mon == 130900 and nk == 24600 and mon + 5 * nk + by["EURGBP_N6L"] <= L.DAILY_STAKE_CAP
    assert L.fri_mult({"ret_bp": -45.9, "down": True}) == 1.25 and L.fri_mult({"ret_bp": 12.0, "down": False}) == 0.75 and L.fri_mult({"ret_bp": 0.0, "down": False}) == 0.75
    assert L.fri_mult({"error": "x"}) == 1.0 and L.fri_mult(None) == 1.0 and L.fri_mult({"ret_bp": -900.0, "down": True}) == 1.0     # 取得失敗・異常値は ×1.0
    assert L.runup_mult("USDJPY", [("USDJPY", 158.0, 160.0, 200.0, True)]) == 1.0                                                    # 150pip 超は読み取り異常 → ×1.0

def test_v119_monday_legs_sized_by_friday(monkeypatch):
    """v1.19: 月曜 3 本は前の金曜が下落なら ×1.25、上昇なら ×0.75、取得失敗なら ×1.0(100 円単位)。EURGBP など他の脚は変えない。"""
    monkeypatch.setattr(L, "STAKE_SCALE", 1.67); monkeypatch.setattr(L, "sleep_until", lambda t: None); monkeypatch.setattr(L.time, "sleep", lambda s: None)
    H = lambda d, h, o, c: (dt.datetime(2026, 11, d, h), o, c)
    down = [H(26, 21, 174.20, 174.25), H(27, 21, 173.40, 173.45)]; up = [H(26, 21, 174.20, 174.25), H(27, 21, 174.90, 174.95)]
    def fetch(pair, timeout=12):
        if pair == "EURJPY": return down
        if pair == "AUDJPY": return up
        raise OSError("offline")
    monkeypatch.setattr(L, "fetch_hourly", fetch); bought = {}
    def fake_rest(base, path, key, body=None, timeout=15):
        if path == "/wallet/balance": return 200, {"status": "success", "data": {"balance": 450000}}
        if path == "/trading/buy": bought[body["contract"][:6]] = body["amount"]; return 200, {"status": "success", "data": {"trade": 3, "order_properties": {"strike": 100.0}}}
        return 200, {"status": "success", "data": {"isActive": True}}
    monkeypatch.setattr(L, "rest", fake_rest)
    async def fake_scan(wss, key, secs, done=None):
        return [upd(f"{p}|FE|23H|HIGHLOW|HIGH", "2026-11-30T21:00:00.000Z") for p in ("EURJPY", "AUDJPY", "NZDJPY")]
    monkeypatch.setattr(L, "scan_contracts", fake_scan)
    with tempfile.TemporaryDirectory() as tmp:
        assert L.run_entries("demo", DEMO, tmp, L.Log(os.path.join(tmp, "l.jsonl")), dt.datetime(2026, 11, 30, 6, 58, tzinfo=L.JST)) == 0
        assert bought == {"EURJPY": 44500, "AUDJPY": 28400, "NZDJPY": 31200}                                   # 35,600×1.25 / 37,900×0.75 / 31,200×1.0
        z = [json.loads(x)["frame"] for x in open(os.path.join(tmp, "l.jsonl"), encoding="utf-8") if json.loads(x)["kind"] == "fri_sizing"]
        assert [(f["leg"], f["mult"], f["stake"]) for f in z] == [("EURJPY_N6", 1.25, 44500), ("AUDJPY_N6", 0.75, 28400), ("NZDJPY_N6", 1.0, 31200)]

def test_v120_ny_state_and_mult():
    """v1.20(追補107〜109): AUDJPY 02:00 の強弱。建ての 4 時間前(13:00 UTC)の始値 → 建て時刻(17:00 UTC)の始値。17:00 の足がまだ無ければ直前の足の終値。"""
    H = lambda h, o, c: (dt.datetime(2026, 11, 30, h), o, c); e = dt.datetime(2026, 11, 30, 17, 0, 10)
    bars = [H(12, 105.90, 106.00), H(13, 106.00, 105.80), H(14, 105.80, 105.70), H(15, 105.70, 105.60), H(16, 105.60, 105.47), H(17, 105.47, 105.50)]
    assert L.ny_state(bars, e) == {"ref": 106.0, "now": 105.47, "ret_bp": -50.0, "down": True}
    assert L.ny_state(bars[:-1], e)["now"] == 105.47                                                       # 17:00 の足なし → 16:00 の足の終値
    assert L.ny_state([H(13, 106.0, 106.0), H(17, 106.0, 106.0)], e)["down"] is False                       # 変わらず = 下げではない
    with pytest.raises(ValueError): L.ny_state(bars[2:], e)                                                 # 13:00 の足が無い
    with pytest.raises(ValueError): L.ny_state(bars[:2], e)                                                 # 直前 2 時間の足が無い
    assert L.aj_mult({"ret_bp": -50.0, "down": True}) == 1.25 and L.aj_mult({"ret_bp": 10.0, "down": False}) == 0.75
    assert L.aj_mult({"error": "x"}) == 1.0 and L.aj_mult({"ret_bp": -400.0, "down": True}) == 1.0 and L.AJ_SIZING is True

def test_v120_audjpy02_sized_by_ny_session(monkeypatch):
    """v1.20: 02:00 の AUDJPY は、直前 4 時間に下げていれば ×1.25、そうでなければ ×0.75、取得失敗なら ×1.0。記録は aj_ny_log.csv。"""
    monkeypatch.setattr(L, "STAKE_SCALE", 1.67); monkeypatch.setattr(L, "sleep_until", lambda t: None); monkeypatch.setattr(L.time, "sleep", lambda s: None)
    H = lambda h, o, c: (dt.datetime(2026, 12, 1, h), o, c)   # 12/2(水)02:00 JST = 12/1 17:00 UTC
    def run(bars):
        bought = []
        def fake_rest(base, path, key, body=None, timeout=15):
            if path == "/wallet/balance": return 200, {"status": "success", "data": {"balance": 450000}}
            if path == "/trading/buy": bought.append(body["amount"]); return 200, {"status": "success", "data": {"trade": 4, "order_properties": {"strike": 105.5}}}
            return 200, {"status": "success", "data": {"isActive": True}}
        monkeypatch.setattr(L, "rest", fake_rest)
        async def fake_scan(wss, key, secs, done=None): return [upd("AUDJPY|FE|23H|HIGHLOW|HIGH", "2026-12-01T21:00:00.000Z")]
        monkeypatch.setattr(L, "scan_contracts", fake_scan)
        if bars is None:
            def gone(pair, timeout=12): raise OSError("offline")
            monkeypatch.setattr(L, "fetch_hourly", gone)
        elif callable(bars): monkeypatch.setattr(L, "fetch_hourly", bars)
        else: monkeypatch.setattr(L, "fetch_hourly", lambda pair, timeout=12: bars)
        with tempfile.TemporaryDirectory() as tmp:
            assert L.run_entries("demo", DEMO, tmp, L.Log(os.path.join(tmp, "l.jsonl")), dt.datetime(2026, 12, 2, 1, 58, tzinfo=L.JST)) == 0
            return bought, open(os.path.join(tmp, "aj_ny_log.csv"), encoding="utf-8").read().splitlines()
    b, rows = run([H(13, 106.00, 105.9), H(16, 105.60, 105.47)]); assert b == [10000] and rows[1] == "2026-12-02,106.0,105.47,-50.0,True,1.25,"   # 8,000 × 1.25
    b, rows = run([H(13, 105.00, 105.1), H(17, 105.40, 105.4)]); assert b == [6000] and rows[1].endswith(",False,0.75,")                        # 8,000 × 0.75
    b, rows = run(None); assert b == [8000] and rows[1].endswith(",1.0,OSError('offline')")                                                     # 取得失敗 → 基準額

def test_v121_scale_351_amounts_and_cap(monkeypatch):
    """v1.21(追補115): 100 万円版。倍率 3.51、1 日上限 600,000、1 脚の上限 200,000 以内。残高ガードの必要額(月曜 3 本 = 基準 ×1.5 ×1.25)。"""
    monkeypatch.setattr(L, "STAKE_SCALE", 3.51); monkeypatch.setattr(L, "DAILY_STAKE_CAP", 600000); assert L.MAX_STAKE == 200000   # v1.24 で本番は 50 万円版に戻した(100 万円版の計算だけ残す)
    by = {l["id"]: L.base_stake(l) for l in L.MENU + L.ME_LEGS}
    assert (by["EURJPY_N6"], by["AUDJPY_N6"], by["NZDJPY_N6"], by["EURGBP_N6L"], by["AUDJPY_02"], by["USDJPY_NK"], by["EURUSD_ME"]) == (74800, 79700, 65600, 35100, 16800, 24600, 35100)
    r = lambda x: round(x / 100) * 100
    mon = sum(r(by[k] * 1.25) for k in ("EURJPY_N6", "AUDJPY_N6", "NZDJPY_N6")); nk25 = r(r(24600 * 1.5) * 1.4); nkeom = r(r(24600 * 0.75) * 1.4)
    assert mon == 275100 and nk25 == 51700 and nkeom == 25800 and max(r(v * 1.25) for v in by.values()) <= L.MAX_STAKE
    assert mon + 5 * nk25 + by["EURGBP_N6L"] <= L.DAILY_STAKE_CAP and mon + 5 * nkeom + by["EURGBP_N6L"] + 3 * by["EURUSD_ME"] <= L.DAILY_STAKE_CAP
    need_mon = sum(by[k] for k in ("EURJPY_N6", "AUDJPY_N6", "NZDJPY_N6")) * L.BOOST_MULT * L.FRI_MULT_DOWN; assert need_mon == 412687.5

def test_v124_scale_167_amounts_and_cap(monkeypatch):
    """v1.24(追補127): 50 万円版に戻す。倍率 1.67、1 日上限 300,000。"""
    monkeypatch.setattr(L, "STAKE_SCALE", 1.67); monkeypatch.setattr(L, "DAILY_STAKE_CAP", 300000); assert L.MAX_STAKE == 200000   # v1.28 で本番は 100 万円版のまま(50 万円版の計算だけ残す)
    by = {l["id"]: L.base_stake(l) for l in L.MENU + L.ME_LEGS}; print(by)
    r = lambda x: round(x / 100) * 100
    mon = sum(r(by[k] * 1.25) for k in ("EURJPY_N6", "AUDJPY_N6", "NZDJPY_N6")); nk25 = r(r(by["USDJPY_NK"] * 1.5) * 1.4); nkeom = r(r(by["USDJPY_NK"] * 0.75) * 1.4)
    assert mon + 5 * nk25 + by["EURGBP_N6L"] <= L.DAILY_STAKE_CAP and mon + 5 * nkeom + by["EURGBP_N6L"] + 3 * by["EURUSD_ME"] <= L.DAILY_STAKE_CAP
    assert by["EURGBP_N6L"] == 16700

def test_v125_nakane_starts_4s_early():
    """v1.25(追補141): 仲値(15M)の発注は定刻の 4 秒前から。間隔 1.2 秒(API の 1 秒 1 回の制限内)は変えない。23H・1H の脚には影響しない。"""
    assert L.FAST_BUY_DELAY == -8.0 and L.FAST_PRESCAN_SECS == 35 and L.FAST_GAP >= 1.0   # v1.37(追補203): 4 秒前 → 8 秒前
    assert L.FAST_BUY_DELAY + 4 * L.FAST_GAP <= -3.0 and L.FAST_PRESCAN_SECS + L.FAST_BUY_DELAY >= 20   # 5 本目を出すのは定刻の 3 秒以上前、先読みから発注まで 20 秒以上
    assert {l["kind"] for l in L.MENU if l.get("gotobi")} == {"15M"} and all(l.get("gotobi") for l in L.MENU if l["kind"] == "15M")

def test_v126_usdjpy02_only_after_ny_decline(monkeypatch):
    """v1.26(追補150): USDJPY 02:00 HIGH は、直前 4 時間(13→17 UTC)に USDJPY が下げた日だけ買う。下げていない日・取得失敗・異常値は見送り。記録は uj_ny_log.csv。"""
    leg = next(l for l in L.MENU if l["id"] == "USDJPY_02"); assert (leg["pair"], leg["sel"], leg["entry"], leg["judge"], leg["wds"], leg["kind"], leg["stake"]) == ("USDJPY", "HIGH", "02:00", "06:00", [1, 2, 3, 4], "23H", 10000)   # v1.30: 基準額 2 倍
    assert L.uj_ok({"ret_bp": -12.0, "down": True}) and not L.uj_ok({"ret_bp": 5.0, "down": False}) and not L.uj_ok({"error": "x"}) and not L.uj_ok({"ret_bp": -400.0, "down": True}) and not L.uj_ok(None)
    monkeypatch.setattr(L, "STAKE_SCALE", 1.67); monkeypatch.setattr(L, "sleep_until", lambda t: None); monkeypatch.setattr(L.time, "sleep", lambda s: None)
    H = lambda h, o, c: (dt.datetime(2026, 12, 1, h), o, c)   # 12/2(水)02:00 JST = 12/1 17:00 UTC
    def run(bars):
        bought = []
        def fake_rest(base, path, key, body=None, timeout=15):
            if path == "/wallet/balance": return 200, {"status": "success", "data": {"balance": 450000}}
            if path == "/trading/buy": bought.append((body["name"] if "name" in body else str(body), body["amount"])); return 200, {"status": "success", "data": {"trade": 5, "order_properties": {"strike": 158.1}}}
            return 200, {"status": "success", "data": {"isActive": True}}
        monkeypatch.setattr(L, "rest", fake_rest)
        async def fake_scan(wss, key, secs, done=None): return [upd("USDJPY|FE|23H|HIGHLOW|HIGH", "2026-12-01T21:00:00.000Z")]
        monkeypatch.setattr(L, "scan_contracts", fake_scan)
        if bars is None:
            def gone(pair, timeout=12): raise OSError("offline")
            monkeypatch.setattr(L, "fetch_hourly", gone)
        elif callable(bars): monkeypatch.setattr(L, "fetch_hourly", bars)
        else: monkeypatch.setattr(L, "fetch_hourly", lambda pair, timeout=12: bars)
        with tempfile.TemporaryDirectory() as tmp:
            assert L.run_entries("demo", DEMO, tmp, L.Log(os.path.join(tmp, "l.jsonl")), dt.datetime(2026, 12, 2, 1, 58, tzinfo=L.JST), only_ids={"USDJPY_02"}) == 0
            ent = open(os.path.join(tmp, "live_entries_demo.csv"), encoding="utf-8-sig").read()
            return [a for _, a in bought], open(os.path.join(tmp, "uj_ny_log.csv"), encoding="utf-8").read().splitlines(), ent
    b, rows, ent = run([H(13, 158.50, 158.4), H(16, 158.30, 158.20)]); assert b == [20900] and rows[1].endswith(",True,1.0,")          # 下げた日。v1.31: 4 通貨とも同じ下げ = 円高が主因 → 16,700 × 1.25 = 20,900 円
    usd = lambda pair, timeout=12: [H(13, 158.50, 158.4), H(16, 158.30, 158.20)] if pair == "USDJPY" else ([H(13, 0.6500, 0.65), H(16, 0.6510, 0.6510)] if pair == "AUDUSD" else [H(13, 180.0, 180.0), H(16, 180.0, 180.0)])
    b, rows, ent = run(usd); assert b == [12500]                                                                                     # v1.31: 円クロスは動かず豪ドル高 = ドル安が主因 → × 0.75
    part = lambda pair, timeout=12: [H(13, 158.50, 158.4), H(16, 158.30, 158.20)] if pair == "USDJPY" else (_ for _ in ()).throw(OSError("offline"))
    b, rows, ent = run(part); assert b == [16700]                                                                                    # v1.31: 主因が取れない → × 1.0
    b, rows, ent = run([H(13, 158.00, 158.1), H(17, 158.40, 158.4)]); assert b == [] and rows[1].endswith(",False,0.0,") and "見送り" in ent   # 下げていない日 → 見送り
    b, rows, ent = run(None); assert b == [] and rows[1].endswith(",0.0,OSError('offline')") and "見送り" in ent                          # 取得失敗 → 見送り

def test_v127_nakane_three_tier_with_spx(monkeypatch):
    """v1.27(追補155): 仲値の強弱 3 段。直前の上げ + 前の米国の取引日の株高 = ×1.5、1 つ = ×1.0、無し = 見送り。S&P が取れなければ 2 段(×1.4 / ×0.4)。run-up 不明の通貨は ×1.0。"""
    D = dt.date; bars = [(D(2026, 11, 17), 7000.0), (D(2026, 11, 18), 7050.0), (D(2026, 11, 19), 7100.0)]
    st = L.spx_prev_state(bars, D(2026, 11, 20)); assert st == {"ref": "2026-11-19", "prev": "2026-11-18", "ret_pct": 0.71, "up": True}
    assert L.spx_prev_state(bars + [(D(2026, 11, 20), 6900.0)], D(2026, 11, 20))["up"] is True          # 当日の足(あっても)は使わない
    assert L.spx_prev_state(bars, D(2026, 11, 23))["ref"] == "2026-11-19"                               # 週明け(4 日前)まで可
    with pytest.raises(ValueError): L.spx_prev_state(bars, D(2026, 11, 26))                              # 古い
    with pytest.raises(ValueError): L.spx_prev_state(bars[:1], D(2026, 11, 20))
    up, dn = {"up": True}, {"up": False}
    assert (L.nk_mult(1.4, up), L.nk_mult(1.4, dn), L.nk_mult(0.4, up), L.nk_mult(0.4, dn)) == (1.5, 1.0, 1.0, 0.0)
    assert L.nk_mult(1.0, up) == 1.0 and L.nk_mult(1.0, dn) == 1.0                                      # run-up 不明 → ×1.0
    assert L.nk_mult(1.4, {"error": "x"}) == 1.4 and L.nk_mult(0.4, None) == 0.4                         # S&P 無し → 2 段のまま
    r0 = {"USDJPY": {"rate": 158.00}, "EURJPY": {"rate": 177.50}, "CADJPY": {"rate": 112.00}}
    r1 = {"USDJPY": {"rate": 158.05}, "EURJPY": {"rate": 177.44}, "CADJPY": {"rate": 112.00}}            # USDJPY 上げ / EURJPY 下げ / CADJPY 変わらず / GBPJPY・CHFJPY 不明
    monkeypatch.setattr(L, "fetch_spx_daily", lambda timeout=12: bars)                                   # 前日は株高
    with tempfile.TemporaryDirectory() as tmp:
        assert _nk_run(monkeypatch, tmp, r0, r1) == {"USDJPY": 10500, "EURJPY": 7000, "GBPJPY": 7000, "CHFJPY": 7000, "CADJPY": 7000}
        assert open(os.path.join(tmp, "nk_spx_log.csv"), encoding="utf-8").read().splitlines()[1] == "2026-11-20,2026-11-19,2026-11-18,0.71,True,"
    monkeypatch.setattr(L, "fetch_spx_daily", lambda timeout=12: bars[:2] + [(D(2026, 11, 19), 6990.0)])  # 前日は株安
    with tempfile.TemporaryDirectory() as tmp:
        assert _nk_run(monkeypatch, tmp, r0, r1) == {"USDJPY": 7000, "GBPJPY": 7000, "CHFJPY": 7000}       # EURJPY・CADJPY は見送り
        ent = open(os.path.join(tmp, "live_entries_demo.csv"), encoding="utf-8").read(); assert ent.count("見送り") == 2
    need = lambda: sum(L.base_stake(l) for l in L.MENU if l.get("gotobi")) * 1.5 * 1.5                    # 25 日 ×1.5 × 3 段の上限 ×1.5 でも 1 日上限内
    monkeypatch.setattr(L, "STAKE_SCALE", 1.67); assert need() + 130900 + 16700 <= L.DAILY_STAKE_CAP

def test_v128_stays_at_1m_scale(monkeypatch):
    """v1.28(追補157): 100 万円版のまま。倍率 3.51・1 日上限 600,000。新しい脚(USDJPY 02:00)・仲値 3 段(×1.5)を入れても、最大の日が上限に収まる。"""
    monkeypatch.setattr(L, "DAILY_STAKE_CAP", 600000); assert L.MAX_STAKE == 200000   # v1.30 で本番は 50 万円版(100 万円版の計算だけ残す)
    monkeypatch.setattr(L, "STAKE_SCALE", 3.51); by = {l["id"]: L.base_stake(l) for l in L.MENU + L.ME_LEGS}; r = lambda x: round(x / 100) * 100
    assert (by["USDJPY_02"], by["AUDJPY_02"], by["USDJPY_NK"], by["EURUSD_ME"]) == (35100, 16800, 24600, 35100)
    mon = sum(r(by[k] * 1.25) for k in ("EURJPY_N6", "AUDJPY_N6", "NZDJPY_N6")); nk25 = r(r(24600 * 1.5) * 1.5); nkeom = r(r(24600 * 0.75) * 1.5)
    assert (mon, nk25, nkeom) == (275100, 55400, 27600) and nk25 <= L.MAX_STAKE
    assert mon + 5 * nk25 + by["EURGBP_N6L"] <= L.DAILY_STAKE_CAP and mon + 5 * nkeom + by["EURGBP_N6L"] + 3 * by["EURUSD_ME"] <= L.DAILY_STAKE_CAP

def test_v129_usdjpy_00_and_05(monkeypatch):
    """v1.29(追補165): USDJPY 00:00・05:00 HIGH。建ての前 4 時間に下げた日だけ買う(02:00 と同じ規則)。記録は uj00_ny_log.csv / uj05_ny_log.csv。"""
    for i, e in (("USDJPY_00", "00:00"), ("USDJPY_05", "05:00")):
        leg = next(l for l in L.MENU if l["id"] == i); assert (leg["pair"], leg["sel"], leg["entry"], leg["judge"], leg["wds"], leg["kind"], leg["stake"], leg["next"]) == ("USDJPY", "HIGH", e, "06:00", [1, 2, 3, 4], "23H", 10000, False)
        assert L.judge_utc(leg, dt.date(2026, 12, 2)) == dt.datetime(2026, 12, 1, 21, 0, tzinfo=L.UTC) and i in L.UJ_LEGS
    monkeypatch.setattr(L, "STAKE_SCALE", 3.51); monkeypatch.setattr(L, "sleep_until", lambda t: None); monkeypatch.setattr(L.time, "sleep", lambda s: None)
    H = lambda h, o, c: (dt.datetime(2026, 12, 1, h), o, c)
    def run(now, leg_id, bars):
        bought = []
        def fake_rest(base, path, key, body=None, timeout=15):
            if path == "/wallet/balance": return 200, {"status": "success", "data": {"balance": 650000}}
            if path == "/trading/buy": bought.append(body["amount"]); return 200, {"status": "success", "data": {"trade": 6, "order_properties": {"strike": 158.1}}}
            return 200, {"status": "success", "data": {"isActive": True}}
        monkeypatch.setattr(L, "rest", fake_rest)
        async def fake_scan(wss, key, secs, done=None): return [upd("USDJPY|FE|23H|HIGHLOW|HIGH", "2026-12-01T21:00:00.000Z")]
        monkeypatch.setattr(L, "scan_contracts", fake_scan); monkeypatch.setattr(L, "fetch_hourly", lambda pair, timeout=12: bars)
        with tempfile.TemporaryDirectory() as tmp:
            assert L.run_entries("demo", DEMO, tmp, L.Log(os.path.join(tmp, "l.jsonl")), now, only_ids={leg_id}) == 0
            return bought, sorted(f for f in os.listdir(tmp) if f.startswith("uj"))
    t00 = dt.datetime(2026, 12, 1, 23, 58, tzinfo=L.JST); t05 = dt.datetime(2026, 12, 2, 4, 58, tzinfo=L.JST)
    assert run(t00, "USDJPY_00", [H(11, 158.50, 158.4), H(15, 158.20, 158.2)]) == ([43900], ["uj00_ny_log.csv", "uj_driver_log.csv"])      # v1.31: 円高が主因 ×1.25。11:00 → 15:00 UTC に下げ → 5,000 × 3.51 = 17,600 円
    assert run(t00, "USDJPY_00", [H(11, 158.00, 158.1), H(15, 158.20, 158.2)]) == ([], ["uj00_ny_log.csv"])           # 上げ → 見送り
    assert run(t05, "USDJPY_05", [H(16, 158.50, 158.4), H(19, 158.30, 158.25)]) == ([43900], ["uj05_ny_log.csv", "uj_driver_log.csv"])     # 16:00 → 20:00 UTC に下げ(20:00 の足が無ければ直前の終値)
    assert run(t05, "USDJPY_05", [H(13, 158.50, 158.4), H(17, 158.20, 158.2)]) == ([], ["uj05_ny_log.csv"])           # 16:00 の足が無い = 取得失敗 → 見送り

def test_v130_half_scale_with_double_usdjpy(monkeypatch):
    """v1.30(追補170): 50 万円版(倍率 1.67・1 日上限 300,000)+ USDJPY 00:00・02:00・05:00 の基準額 2 倍(10,000 → 16,700 円)。最大の日が上限に収まる。"""
    assert "\nSTAKE_SCALE = 1.34\n" in open(L.__file__, encoding="utf-8").read() and L.VERSION == "1.65" and L.DAILY_STAKE_CAP == 600000 and L.MAX_STAKE == 200000
    monkeypatch.setattr(L, "STAKE_SCALE", 1.67); by = {l["id"]: L.base_stake(l) for l in L.MENU + L.ME_LEGS}; r = lambda x: round(x / 100) * 100
    assert (by["USDJPY_00"], by["USDJPY_02"], by["USDJPY_05"], by["AUDJPY_02"], by["USDJPY_NK"], by["EURJPY_N6"], by["EURUSD_ME"]) == (16700, 16700, 16700, 8000, 11700, 35600, 16700)
    mon = sum(r(by[k] * 1.25) for k in ("EURJPY_N6", "AUDJPY_N6", "NZDJPY_N6")); nk25 = r(r(11700 * 1.5) * 1.5); night = 3 * 16700 + r(8000 * 1.25)
    assert mon + 5 * nk25 + by["EURGBP_N6L"] <= L.DAILY_STAKE_CAP                               # 月曜 + 25 日の仲値(全通貨 ×1.5)+ EURGBP
    assert night + 5 * nk25 + by["EURGBP_N6L"] + 3 * by["EURUSD_ME"] <= L.DAILY_STAKE_CAP       # 火〜金: 深夜 4 本 + 仲値 + EURGBP + 月末の脚

def test_v122_no_legs_run_still_logs_balance(monkeypatch):
    """v1.22: 実行する脚が無い時間帯の起動でも、残高だけは記録する(発注・health の確認はしない)。取得に失敗しても正常終了。"""
    calls = []
    def fake_rest(base, path, key, body=None, timeout=15): calls.append(path); return 200, {"status": "success", "data": {"balance": 849595}}
    monkeypatch.setattr(L, "rest", fake_rest)
    with tempfile.TemporaryDirectory() as tmp:
        assert L.run_entries("real", REAL, tmp, L.Log(os.path.join(tmp, "l.jsonl")), dt.datetime(2026, 11, 28, 22, 58, tzinfo=L.JST)) == 0   # 土曜 22:58: 脚なし
        rows = [json.loads(x) for x in open(os.path.join(tmp, "l.jsonl"), encoding="utf-8")]
        assert calls == ["/wallet/balance"] and rows[-1]["kind"] == "balance" and rows[-1]["frame"]["body"]["data"]["balance"] == 849595 and rows[-1]["frame"]["note"] == "no_legs"
    def boom(base, path, key, body=None, timeout=15): raise OSError("offline")
    monkeypatch.setattr(L, "rest", boom)
    with tempfile.TemporaryDirectory() as tmp:
        assert L.run_entries("real", REAL, tmp, L.Log(os.path.join(tmp, "l.jsonl")), dt.datetime(2026, 11, 28, 22, 58, tzinfo=L.JST)) == 0

def test_v123_shadow_demo_buys_same_contract_after_real(monkeypatch):
    """v1.23: 実口座で買えた脚と同じ商品を、お試し口座で 1,000 円だけ買う。実口座で買えなかった脚・2 回目の呼び出しでは買わない。失敗しても例外を出さない。"""
    monkeypatch.setattr(L, "STAKE_SCALE", 1.67); monkeypatch.setattr(L, "sleep_until", lambda t: None); monkeypatch.setattr(L.time, "sleep", lambda s: None)
    monkeypatch.setattr(L, "fetch_hourly", lambda pair, timeout=12: [])
    monkeypatch.setenv("THEOPTION_API_KEY", DEMO); calls = []
    def fake_rest(base, path, key, body=None, timeout=15):
        if path == "/wallet/balance": return 200, {"status": "success", "data": {"balance": 450000}}
        if path == "/trading/buy": calls.append((base, key, body)); return 200, {"status": "success", "data": {"trade": 7 if "demo" in base else 4, "order_properties": {"strike": 105.5}}}
        return 200, {"status": "success", "data": {"isActive": True}}
    monkeypatch.setattr(L, "rest", fake_rest)
    async def fake_scan(wss, key, secs, done=None): return [upd("AUDJPY|FE|23H|HIGHLOW|HIGH", "2026-12-01T21:00:00.000Z")]
    monkeypatch.setattr(L, "scan_contracts", fake_scan)
    now = dt.datetime(2026, 12, 2, 1, 58, tzinfo=L.JST)
    with tempfile.TemporaryDirectory() as tmp:
        log = L.Log(os.path.join(tmp, "l.jsonl"))
        assert L.run_shadow(tmp, log, now, {"AUDJPY_02"}) == 0 and calls == []          # 実口座の記録が無ければ何もしない
        assert L.run_entries("real", REAL, tmp, log, now) == 0 and len(calls) == 1 and calls[0][0] == L.HOSTS["real"][0]
        assert L.run_shadow(tmp, log, now, {"AUDJPY_02"}) == 1
        base, key, body = calls[1]; assert base == L.HOSTS["demo"][0] and key == DEMO and body == L.buy_body("AUDJPY|FE|23H|HIGHLOW|HIGH", "2026-12-01T21:00:00.000Z", 1000)
        assert L.run_shadow(tmp, log, now, {"AUDJPY_02"}) == 0 and len(calls) == 2      # 同じ日の 2 回目は買わない
        rows = open(os.path.join(tmp, "live_entries_demo.csv"), encoding="utf-8-sig").read(); assert "shadow(実口座 trade 4)" in rows and ",1000,7," in rows
        assert L.run_shadow(tmp, log, now, set()) == 0                                   # 実口座の脚が無い
    monkeypatch.delenv("THEOPTION_API_KEY")
    with tempfile.TemporaryDirectory() as tmp:
        assert L.run_shadow(tmp, L.Log(os.path.join(tmp, "l.jsonl")), now, {"AUDJPY_02"}) == 0   # お試しのキーが無ければ何もしない


def test_uj_driver_v131():
    """v1.31: USDJPY の 3 本の強弱。下げの主因が円高 ×1.25 / ドル安 ×0.75 / 取れない ×1.0"""
    mk = lambda u, e, g, a: {"USDJPY": {"ret_bp": u}, "EURJPY": {"ret_bp": e}, "GBPJPY": {"ret_bp": g}, "AUDUSD": {"ret_bp": a}}
    d = L.uj_driver_state(mk(-20.0, -18.0, -22.0, 1.0))      # 円クロスも同じだけ下げ、ドルストレートは動かず = 円高
    assert d["yen_driven"] is True and L.uj_mult(d) == 1.25
    d = L.uj_driver_state(mk(-20.0, -1.0, 2.0, 19.0))        # 円クロスは動かず、ドルストレートが上げ = ドル安
    assert d["yen_driven"] is False and L.uj_mult(d) == 0.75
    assert abs(d["usd_bp"] - (19.0 + 22.0 + 19.0) / 3) < 0.11 and abs(d["yen_bp"] - (-(-1.0 + 2.0 - 1.0) / 3)) < 0.11
    assert L.uj_mult({"error": "x"}) == 1.0 and L.uj_mult(None) == 1.0
    import pytest
    with pytest.raises(ValueError): L.uj_driver_state(mk(-20.0, -18.0, -22.0, 1.0) | {"GBPJPY": {"error": "x"}})
    with pytest.raises(ValueError): L.uj_driver_state(mk(-20.0, -18.0, 900.0, 1.0))
    assert L.VERSION == "1.65" and L.UJ_SIZING


def test_v133_reweight(monkeypatch):
    """v1.33(追補186): 月曜 3 本 ×0.75、仲値 ×1.25、全体 2.02 倍、1 日上限 400,000。最大の日が上限に収まる。"""
    monkeypatch.setattr(L, "MON_MULT", 0.75); monkeypatch.setattr(L, "NK_MULT", 1.25); monkeypatch.setattr(L, "STAKE_SCALE", 2.02)
    by = {l["id"]: L.base_stake(l) for l in L.MENU + L.ME_LEGS}
    assert (by["EURJPY_N6"], by["AUDJPY_N6"], by["NZDJPY_N6"]) == (32300, 34400, 28300)
    assert all(by[i] == 17700 for i in by if i.endswith("_NK")) and sum(1 for i in by if i.endswith("_NK")) == 5
    assert (by["EURGBP_N6L"], by["AUDJPY_02"], by["USDJPY_00"], by["USDJPY_02"], by["USDJPY_05"], by["EURUSD_ME"], by["USDCHF_ME"]) == (20200, 9700, 20200, 20200, 20200, 20200, 30300)
    mon = sum(int(round(by[i] * L.FRI_MULT_DOWN / 100) * 100) for i in ("EURJPY_N6", "AUDJPY_N6", "NZDJPY_N6"))
    nk25 = 5 * int(round(17700 * L.GOTOBI_MULT["25"] * L.NK3_BOTH / 100) * 100); nkeom = 5 * int(round(17700 * L.GOTOBI_MULT["eom"] * L.NK3_BOTH / 100) * 100)
    night = 3 * int(round(20200 * L.UJ_MULT_YEN / 100) * 100) + int(round(9700 * L.AJ_MULT_DOWN / 100) * 100)
    me = 3 * by["EURUSD_ME"] + by["USDCHF_ME"]
    assert mon + nk25 + by["EURGBP_N6L"] <= 400000 <= L.DAILY_STAKE_CAP            # 金曜下落の月曜 + 25 日の仲値 + EURGBP
    assert night + nk25 + by["EURGBP_N6L"] <= L.DAILY_STAKE_CAP                      # 火〜金: 深夜 4 本 + 25 日の仲値 + EURGBP
    assert mon + nkeom + by["EURGBP_N6L"] + me <= L.DAILY_STAKE_CAP                  # 月末の月曜
    assert max(by.values()) * L.FRI_MULT_DOWN * L.BOOST_MULT <= L.MAX_STAKE


def test_v140_post_fix_legs_and_reweight(monkeypatch):
    """v1.40(追補217): 月曜 ×0.5625・USDJPY 3 本 ×1.25・全体 2.14 倍・1 日上限 600,000。月末の値決めの直後の 5 本(1H)は S&P500 の月間上昇が 2.5% を超えた月だけ。"""
    assert L.ME_POST_MIN == 2.5
    monkeypatch.setattr(L, "MON_MULT", 0.5625); monkeypatch.setattr(L, "NK_MULT", 1.25); monkeypatch.setattr(L, "UJG_MULT", 1.25); monkeypatch.setattr(L, "STAKE_SCALE", 2.14)
    by = {l["id"]: L.base_stake(l) for l in L.MENU + L.ME_LEGS + L.MP_LEGS}
    assert (by["EURJPY_N6"], by["AUDJPY_N6"], by["NZDJPY_N6"]) == (25600, 27300, 22500) and all(by[i] == 18700 for i in by if i.endswith("_NK"))
    assert (by["USDJPY_00"], by["USDJPY_02"], by["USDJPY_05"], by["EURGBP_N6L"], by["AUDJPY_02"], by["EURAUD_08"], by["EURUSD_ME"], by["USDCHF_ME"]) == (26800, 26800, 26800, 21400, 10300, 21400, 21400, 32100)
    assert [(l["id"], l["sel"], by[l["id"]]) for l in L.MP_LEGS] == [("EURUSD_MP", "LOW", 42800), ("GBPUSD_MP", "LOW", 42800), ("AUDUSD_MP", "LOW", 42800), ("USDCHF_MP", "HIGH", 42800), ("USDJPY_MP", "HIGH", 42800)]
    # 1 日の上限: 月末の夜(直前 4 本 + 直後 5 本)+ 深夜の 4 本(強い側)+ EURGBP + EURAUD + 金曜下落の月曜
    night = 3 * int(round(26800 * L.UJ_MULT_YEN / 100) * 100) + int(round(10300 * L.AJ_MULT_DOWN / 100) * 100); mon = sum(int(round(by[i] * L.FRI_MULT_DOWN / 100) * 100) for i in ("EURJPY_N6", "AUDJPY_N6", "NZDJPY_N6"))
    assert 3 * 21400 + 32100 + 5 * 42800 + night + 21400 + 21400 + mon <= 600000   # v1.48 で 1 日の上限は 450,000 に下げた(v1.40 の計算だけ残す)
    # 暦: 冬時間は翌日 01:00 建て(判定 02:00 = ロンドン 17:00)、夏時間は翌日 00:00 建て(判定 01:00)
    w = [l for l in L.month_end_legs(dt.date(2026, 12, 1)) if l.get("me_post")]; assert len(w) == 5 and w[0]["entry"] == "01:00" and w[0]["judge"] == "02:00" and w[0]["_ldn"] == dt.date(2026, 11, 30)
    assert L.judge_utc(w[0], dt.date(2026, 12, 1)) == dt.datetime(2026, 11, 30, 17, 0, tzinfo=L.UTC)
    s = L.month_end_legs(dt.date(2026, 8, 1)); assert len(s) == 5 and s[0]["entry"] == "00:00" and L.judge_utc(s[0], dt.date(2026, 8, 1)) == dt.datetime(2026, 7, 31, 16, 0, tzinfo=L.UTC)
    assert not any(l.get("me_post") for l in L.month_end_legs(dt.date(2026, 7, 31))) and L.month_end_legs(dt.date(2026, 12, 2)) == []
    assert sorted(l["id"] for l in L.legs_for_slot(dt.datetime(2026, 12, 1, 0, 58, tzinfo=L.JST))) == ["AUDUSD_MP", "EURUSD_MP", "GBPUSD_MP", "USDCHF_MP", "USDJPY_MP"]
    assert sorted(l["id"] for l in L.legs_for_slot(dt.datetime(2026, 7, 31, 23, 58, tzinfo=L.JST))) == ["AUDUSD_MP", "EURUSD_MP", "GBPUSD_MP", "USDCHF_MP", "USDJPY_MP"]   # 8/1 は土曜で USDJPY_00 は無い
    # 発注: 月間 +3.0% → 5 本を固定の向きで。+2.0% と取得失敗は 5 本とも見送り(記録を残す)
    monkeypatch.setattr(L, "sleep_until", lambda t: None); monkeypatch.setattr(L.time, "sleep", lambda s: None); D = dt.date
    def run(spx, bal=450000):
        bought = []
        def fake_rest(base, path, key, body=None, timeout=15):
            if path == "/wallet/balance": return 200, {"status": "success", "data": {"balance": bal}}
            if path == "/trading/buy": bought.append((body["contract"], body["amount"])); return 200, {"status": "success", "data": {"trade": 9, "order_properties": {"strike": 1.1}}}
            return 200, {"status": "success", "data": {"isActive": True}}
        monkeypatch.setattr(L, "rest", fake_rest)
        async def fake_scan(wss, key, secs, done=None):
            return [upd(f"{p}|FE|1H|HIGHLOW|{sel}", "2026-11-30T17:00:00.000Z", "1.90") for p in ("EURUSD", "GBPUSD", "AUDUSD", "USDCHF", "USDJPY") for sel in ("HIGH", "LOW")]
        monkeypatch.setattr(L, "scan_contracts", fake_scan)
        def gone(timeout=12): raise OSError("offline")
        monkeypatch.setattr(L, "fetch_spx_daily", (lambda timeout=12: spx) if spx is not None else gone)
        with tempfile.TemporaryDirectory() as tmp:
            rc = L.run_entries("demo", DEMO, tmp, L.Log(os.path.join(tmp, "l.jsonl")), dt.datetime(2026, 12, 1, 0, 58, tzinfo=L.JST))
            p = os.path.join(tmp, "live_entries_demo.csv"); return rc, bought, (open(p, encoding="utf-8").read().splitlines() if os.path.exists(p) else [])
    rc, bought, rows = run([(D(2026, 10, 30), 5000.0), (D(2026, 11, 27), 5150.0)])
    assert rc == 0 and bought == [(f"{p}|FE|1H|HIGHLOW|{sel}", 42800) for p, sel in (("EURUSD", "LOW"), ("GBPUSD", "LOW"), ("AUDUSD", "LOW"), ("USDCHF", "HIGH"), ("USDJPY", "HIGH"))]
    assert rows[1].startswith("2026-12-01,EURUSD_MP,EURUSD,LOW,1.90,42800,")
    rc, bought, rows = run([(D(2026, 10, 30), 5000.0), (D(2026, 11, 27), 5100.0)]); assert rc == 0 and bought == [] and len(rows) == 6 and all(",0,,,," in r and "2.5% を超えた月だけ" in r for r in rows[1:])
    rc, bought, rows = run([(D(2026, 10, 30), 5000.0), (D(2026, 11, 27), 4800.0)]); assert bought == [] and all("2.5% を超えた月だけ" in r for r in rows[1:])
    rc, bought, rows = run(None); assert bought == [] and len(rows) == 6 and all("取得失敗" in r for r in rows[1:])
    rc, bought, rows = run([(D(2026, 10, 30), 5000.0), (D(2026, 11, 27), 5150.0)], bal=200000); assert rc == 1 and bought == []   # 残高が 5 本分(214,000)に足りない → 発注しない
    rc, bought, rows = run([(D(2026, 10, 30), 5000.0), (D(2026, 11, 27), 5150.0)], bal=220000); assert rc == 0 and len(bought) == 5   # 等倍で見積もる(1.5 倍の割り増しは起きない)


def test_v141_best_allocation(monkeypatch):
    """v1.41(追補221): 月曜 ×0.28125・EURGBP ×0.5・EURAUD ×1.5・AUDJPY 02:00 ×1.5・全体 2.67 倍・1 日上限 700,000。"""
    src = open(L.__file__, encoding="utf-8").read(); assert "\nMON_MULT = 0.28125; NK_MULT = 1.25; UJG_MULT = 1.25; XJ_IDS" in src and "\nSTAKE_SCALE = 1.34\n" in src   # v1.49 で全体は 2.23 倍(v1.41 の配分の計算は下で 2.67 を当てて残す)
    assert '\nGRP_MULT = {"EURGBP_N6L": 0.5, "EURAUD_08": 1.5, "AUDJPY_02": 1.5}' in src
    monkeypatch.setattr(L, "MON_MULT", 0.28125); monkeypatch.setattr(L, "NK_MULT", 1.25); monkeypatch.setattr(L, "UJG_MULT", 1.25); monkeypatch.setattr(L, "STAKE_SCALE", 2.67)
    monkeypatch.setattr(L, "GRP_MULT", {"EURGBP_N6L": 0.5, "EURAUD_08": 1.5, "AUDJPY_02": 1.5})
    by = {l["id"]: L.base_stake(l) for l in L.MENU + L.ME_LEGS + L.MP_LEGS}
    assert (by["EURJPY_N6"], by["AUDJPY_N6"], by["NZDJPY_N6"]) == (16000, 17000, 14000) and all(by[i] == 23400 for i in by if i.endswith("_NK"))
    assert (by["USDJPY_00"], by["USDJPY_02"], by["USDJPY_05"], by["EURGBP_N6L"], by["AUDJPY_02"], by["EURAUD_08"], by["EURUSD_ME"], by["USDCHF_ME"], by["EURUSD_MP"], by["USDJPY_MP"]) == (33400, 33400, 33400, 13400, 19200, 40000, 26700, 40000, 53400, 53400)
    night = 3 * int(round(33400 * L.UJ_MULT_YEN / 100) * 100) + int(round(19200 * L.AJ_MULT_DOWN / 100) * 100); mon = sum(int(round(by[i] * L.FRI_MULT_DOWN / 100) * 100) for i in ("EURJPY_N6", "AUDJPY_N6", "NZDJPY_N6"))
    assert 3 * 26700 + 40000 + 5 * 53400 + night + 13400 + 40000 + mon <= 700000 and L.DAILY_STAKE_CAP == 600000   # 月末の夜 + 深夜 4 本(強い側)+ EURGBP + EURAUD + 金曜下落の月曜
    nk25 = 5 * int(round(23400 * L.GOTOBI_MULT["25"] * L.NK3_BOTH / 100) * 100); assert nk25 + night + 13400 + 40000 + mon <= 700000   # 25 日の仲値の日(v1.41 の上限)
    assert max(by.values()) * L.FRI_MULT_DOWN * L.BOOST_MULT <= L.MAX_STAKE and nk25 // 5 <= L.MAX_STAKE


def test_v142_demo_extra_legs(monkeypatch):
    """v1.42(追補225): お試し口座だけの脚(各 1,000 円)。未採用の候補と、実口座が条件で見送った脚。実口座の MENU には入らない。同じ日に 2 回買わない。"""
    assert not ({l["id"] for l in L.DEMO_LEGS} & {l["id"] for l in L.MENU + L.ME_LEGS + L.MP_LEGS}) and all(l["demo_only"] and l["stake"] == 0 for l in L.DEMO_LEGS)
    monkeypatch.setattr(L, "DEMO_EXTRA", True)
    ids = lambda t: sorted(l["id"] for l in L.demo_legs_for_slot(t)); J = L.JST
    assert ids(dt.datetime(2026, 12, 8, 1, 58, tzinfo=J)) == ["EURJPY_02D", "NZDJPY_02D"] and ids(dt.datetime(2026, 12, 8, 4, 58, tzinfo=J)) == ["USDCHF_05D"]
    assert ids(dt.datetime(2026, 12, 10, 9, 38, tzinfo=J)) == ["EURJPY_NPD", "GBPJPY_NPD", "USDJPY_NPD"] and ids(dt.datetime(2026, 12, 10, 9, 54, tzinfo=J)) == ["AUDJPY_NKD"]
    assert ids(dt.datetime(2026, 12, 17, 7, 58, tzinfo=J)) == ["EURJPY_R8D", "GBPJPY_R8D", "USDJPY_R8D"] and ids(dt.datetime(2026, 12, 16, 7, 58, tzinfo=J)) == [] and ids(dt.datetime(2026, 6, 18, 7, 58, tzinfo=J)) == []   # v1.53: 冬の木曜 08:00 だけ
    assert ids(dt.datetime(2026, 12, 21, 15, 58, tzinfo=J)) == ["EURJPY_M16D", "GBPJPY_M16D", "USDJPY_M16D"] and ids(dt.datetime(2026, 12, 22, 15, 58, tzinfo=J)) == [] and ids(dt.datetime(2027, 1, 11, 15, 58, tzinfo=J)) == []   # v1.56: 月曜 16:00 だけ、日本の祝日(成人の日)は見送り
    assert ids(dt.datetime(2026, 12, 21, 9, 58, tzinfo=J)) == ["AUDUSD_M10D"] and ids(dt.datetime(2026, 12, 22, 9, 58, tzinfo=J)) == []   # v1.58: 月曜 10:00 の 1H
    assert ids(dt.datetime(2026, 12, 9, 9, 54, tzinfo=J)) == [] and len(ids(dt.datetime(2026, 12, 9, 6, 58, tzinfo=J))) == 6 and ids(dt.datetime(2026, 12, 7, 6, 58, tzinfo=J)) == []   # ゴトー日でない日・水曜だけ
    monkeypatch.setattr(L, "sleep_until", lambda t: None); monkeypatch.setattr(L.time, "sleep", lambda s: None); calls = []
    def fake_rest(base, path, key, body=None, timeout=15):
        if path == "/trading/buy": calls.append((base, body["contract"], body["amount"])); return 200, {"status": "success", "data": {"trade": len(calls), "order_properties": {"strike": 1.5}}}
        return 200, {"status": "success", "data": {}}
    monkeypatch.setattr(L, "rest", fake_rest)
    async def fake_scan(wss, key, secs, done=None):
        return [upd(f"{p}|FE|23H|HIGHLOW|HIGH", "2026-12-07T21:00:00.000Z", "1.95") for p in ("EURJPY", "NZDJPY", "USDJPY", "AUDJPY")]
    monkeypatch.setattr(L, "scan_contracts", fake_scan); monkeypatch.setattr(L, "fetch_hourly", lambda pair, timeout=6: (_ for _ in ()).throw(OSError("offline")))
    now = dt.datetime(2026, 12, 8, 1, 58, tzinfo=J)
    with tempfile.TemporaryDirectory() as tmp:
        log = L.Log(os.path.join(tmp, "l.jsonl"))
        monkeypatch.delenv("THEOPTION_API_KEY", raising=False); monkeypatch.setattr(L, "key_for", lambda acc: None); assert L.run_demo_extra(tmp, log, now) == 0 and calls == []   # お試し口座のキーが無ければ何もしない
        monkeypatch.setattr(L, "key_for", lambda acc: DEMO if acc == "demo" else None)
        os.makedirs(os.path.join(tmp, "_diag")); state = {"2026-12-08": {"USDJPY_02": {"stake": 0, "note": "直前 4 時間に下げていない(または取得失敗)ため見送り"}, "AUDJPY_02": {"stake": 0, "note": "契約なし(判定時刻が一致する HIGHLOW が無い)"}}}
        json.dump(state, open(os.path.join(tmp, "_diag", "live_state.json"), "w", encoding="utf-8"))
        assert L.run_demo_extra(tmp, log, now) == 3
        assert calls == [(L.HOSTS["demo"][0], f"{p}|FE|23H|HIGHLOW|HIGH", 1000) for p in ("EURJPY", "NZDJPY", "USDJPY")]   # 候補 2 本 + 条件で見送った USDJPY_02(契約なしの AUDJPY_02 は写さない)
        rows = open(os.path.join(tmp, "live_entries_demo.csv"), encoding="utf-8").read().splitlines()
        assert rows[1].startswith("2026-12-08,EURJPY_02D,EURJPY,HIGH,1.95,1000,1,1.5,") and "down4h=na" in rows[1] and rows[3].startswith("2026-12-08,USDJPY_02_SK,USDJPY,HIGH,1.95,1000,3,") and "実口座は見送り" in rows[3]
        assert L.run_demo_extra(tmp, log, now) == 0 and len(calls) == 3   # 2 回目は買わない
    # v1.45: 購読が通信の失敗で落ちても取り直す
    n = {"scan": 0}
    async def flaky(wss, key, secs, done=None):
        n["scan"] += 1
        if n["scan"] == 1: raise OSError(11001, "getaddrinfo failed")
        return [upd(f"{p}|FE|23H|HIGHLOW|HIGH", "2026-12-07T21:00:00.000Z", "1.95") for p in ("EURJPY", "NZDJPY")]
    monkeypatch.setattr(L, "scan_contracts", flaky); calls.clear()
    with tempfile.TemporaryDirectory() as tmp:
        assert L.run_demo_extra(tmp, L.Log(os.path.join(tmp, "l.jsonl")), now) == 2 and n["scan"] == 2 and len(calls) == 2


def test_v143_deadline_by_leg_and_reject_probe(monkeypatch):
    """v1.43(追補227): 打ち切りは 23H 30 分 / 1H 10 分 / 月末の値決めの直後 2 分。実口座が保留になったら、お試し口座で同じ商品を 1 回だけ試して記録する。"""
    assert L.STALE_RETRY_DEADLINE_MIN == 30 and L.stale_deadline_min({"kind": "23H"}) == 30 and L.stale_deadline_min({"kind": "1H"}) == 10 and L.stale_deadline_min(L.MP_LEGS[0]) == 2 and L.stale_deadline_min(L.ME_LEGS[0]) == 10
    monkeypatch.setattr(L, "REJECT_PROBE", True); calls = []
    def fake_rest(base, path, key, body=None, timeout=15): calls.append((base, body["contract"], body["amount"])); return 200, {"status": "success", "data": {"trade": 5, "order_properties": {"strike": 1.2}}}
    monkeypatch.setattr(L, "rest", fake_rest); monkeypatch.setattr(L, "key_for", lambda acc: DEMO if acc == "demo" else None)
    leg = next(l for l in L.MENU if l["id"] == "EURJPY_N6"); c = {"name": "EURJPY|FE|23H|HIGHLOW|HIGH", "expiration_time": "2026-12-07T21:00:00.000Z", "payout": "1.95"}
    with tempfile.TemporaryDirectory() as tmp:
        log = L.Log(os.path.join(tmp, "l.jsonl"))
        assert L.reject_probe("demo", leg, c, dt.date(2026, 12, 7), tmp, log, [216]) is None and calls == []   # 実口座の時だけ
        assert L.reject_probe("real", leg, c, dt.date(2026, 12, 7), tmp, log, [216], 12000) is True and calls == [(L.HOSTS["demo"][0], "EURJPY|FE|23H|HIGHLOW|HIGH", 12000)]   # v1.47: 実口座と同じ金額
        row = open(os.path.join(tmp, "live_entries_demo.csv"), encoding="utf-8").read().splitlines()[1]
        assert row.startswith("2026-12-07,EURJPY_N6_RP,EURJPY,HIGH,1.95,12000,5,1.2,") and "お試し口座は約定" in row and "同じ金額 12000 円" in row
        monkeypatch.setattr(L, "rest", lambda *a, **k: (_ for _ in ()).throw(OSError("x"))); assert L.reject_probe("real", leg, c, dt.date(2026, 12, 7), tmp, log, [216]) is None   # 失敗しても例外を出さない
    # 月末の値決めの直後は 2 分で打ち切る
    fake_now = {"t": dt.datetime(2026, 12, 1, 0, 58, 0, tzinfo=L.JST)}
    class FakeDT(dt.datetime):
        @classmethod
        def now(cls, tz=None): return fake_now["t"]
    monkeypatch.setattr(L.dt, "datetime", FakeDT); monkeypatch.setattr(L, "REJECT_PROBE", False)
    monkeypatch.setattr(L.time, "sleep", lambda s: fake_now.__setitem__("t", fake_now["t"] + dt.timedelta(seconds=s))); monkeypatch.setattr(L, "sleep_until", lambda t: fake_now.__setitem__("t", max(fake_now["t"], t)))
    n = {"buy": 0}
    def rest2(base, path, key, body=None, timeout=15):
        if path == "/wallet/balance": return 200, {"status": "success", "data": {"balance": 900000}}
        if path == "/trading/buy": n["buy"] += 1; return 200, {"status": "fail", "errors": [{"errorCode": 216}]}
        return 200, {"status": "success", "data": {"isActive": True}}
    monkeypatch.setattr(L, "rest", rest2); D = dt.date
    async def fake_scan(wss, key, secs, done=None): return [upd(f"{p}|FE|1H|HIGHLOW|{sel}", "2026-11-30T17:00:00.000Z", "1.90") for p in ("EURUSD", "GBPUSD", "AUDUSD", "USDCHF", "USDJPY") for sel in ("HIGH", "LOW")]
    monkeypatch.setattr(L, "scan_contracts", fake_scan); monkeypatch.setattr(L, "fetch_spx_daily", lambda timeout=12: [(D(2026, 10, 30), 5000.0), (D(2026, 11, 27), 5150.0)])
    with tempfile.TemporaryDirectory() as tmp:
        L.run_entries("demo", DEMO, tmp, L.Log(os.path.join(tmp, "l.jsonl")), fake_now["t"])
        assert fake_now["t"] <= dt.datetime(2026, 12, 1, 1, 2, 30, tzinfo=L.JST) and n["buy"] >= 15   # 01:02 までに打ち切り
        rows = open(os.path.join(tmp, "live_entries_demo.csv"), encoding="utf-8").read().splitlines(); assert len(rows) == 6 and all("buy 拒否" in r for r in rows[1:])


def test_v144_wait_network_and_health_retry(monkeypatch):
    """v1.44(追補228): 起動の直後に、業者のサーバー名が引けるまで最大 25 秒待つ。引けなくても例外は出さず進む。health の通信失敗は 2 回まで取り直す。"""
    import socket
    assert "\nNET_WAIT_SECS = 25\n" in open(L.__file__, encoding="utf-8").read()
    clock = {"t": 1000.0}; monkeypatch.setattr(L, "NET_WAIT_SECS", 25); monkeypatch.setattr(L.time, "time", lambda: clock["t"]); monkeypatch.setattr(L.time, "sleep", lambda s: clock.__setitem__("t", clock["t"] + s))
    calls = {"n": 0}
    def gai(host, port):
        calls["n"] += 1; assert host == "api.theoption.com" or host.endswith("theoption.com")
        if calls["n"] < 4: raise socket.gaierror(11001, "getaddrinfo failed")
        return [1]
    monkeypatch.setattr(socket, "getaddrinfo", gai)
    with tempfile.TemporaryDirectory() as tmp:
        log = L.Log(os.path.join(tmp, "l.jsonl")); assert L.wait_network("real", log) is True and calls["n"] == 4 and clock["t"] == 1006.0   # 3 回失敗 → 6 秒後につながる
        assert '"netwait"' in open(os.path.join(tmp, "l.jsonl"), encoding="utf-8").read()
        calls["n"] = -999; clock["t"] = 2000.0; assert L.wait_network("demo", log) is False and 2020.0 <= clock["t"] <= 2026.0   # ずっと引けない → 25 秒以内に諦めて進む
        monkeypatch.setattr(L, "NET_WAIT_SECS", 0); calls["n"] = 0; assert L.wait_network("real", log) is True and calls["n"] == 0
    # health: 1 回目が通信失敗でも、取り直して発注まで進む
    monkeypatch.setattr(L, "sleep_until", lambda t: None); h = {"n": 0}; bought = []
    def fake_rest(base, path, key, body=None, timeout=15):
        if path == "/trading/health":
            h["n"] += 1; return (None, {"error": "URLError"}) if h["n"] == 1 else (200, {"status": "success", "data": {"isActive": True}})
        if path == "/wallet/balance": return 200, {"status": "success", "data": {"balance": 400000}}
        if path == "/trading/buy": bought.append(body["contract"]); return 200, {"status": "success", "data": {"trade": 3, "order_properties": {"strike": 1.0}}}
        return 200, {"status": "success", "data": {}}
    monkeypatch.setattr(L, "rest", fake_rest)
    async def fake_scan(wss, key, secs, done=None): return [upd("EURGBP|FE|23H|HIGHLOW|LOW", "2026-11-09T21:00:00.000Z", "1.95", status="Open")]
    monkeypatch.setattr(L, "scan_contracts", fake_scan)
    with tempfile.TemporaryDirectory() as tmp:
        assert L.run_entries("demo", DEMO, tmp, L.Log(os.path.join(tmp, "l.jsonl")), dt.datetime(2026, 11, 9, 22, 58, tzinfo=L.JST)) == 0 and h["n"] == 2 and bought == ["EURGBP|FE|23H|HIGHLOW|LOW"]


def test_v145_scan_retry_on_network_error(monkeypatch):
    """v1.45(追補229): 契約の購読が通信の失敗で落ちたら 2 回まで取り直す。3 回とも失敗なら従来どおり「契約なし」で見送り。"""
    assert L.SCAN_RETRIES == 2
    monkeypatch.setattr(L, "sleep_until", lambda t: None); monkeypatch.setattr(L.time, "sleep", lambda s: None); st = {"scan": 0, "fail": 1}; bought = []
    def fake_rest(base, path, key, body=None, timeout=15):
        if path == "/wallet/balance": return 200, {"status": "success", "data": {"balance": 400000}}
        if path == "/trading/buy": bought.append(body["contract"]); return 200, {"status": "success", "data": {"trade": 3, "order_properties": {"strike": 1.0}}}
        return 200, {"status": "success", "data": {"isActive": True}}
    monkeypatch.setattr(L, "rest", fake_rest)
    async def fake_scan(wss, key, secs, done=None):
        st["scan"] += 1
        if st["scan"] <= st["fail"]: raise OSError(11001, "getaddrinfo failed")
        return [upd("EURGBP|FE|23H|HIGHLOW|LOW", "2026-11-09T21:00:00.000Z", "1.95", status="Open")]
    monkeypatch.setattr(L, "scan_contracts", fake_scan); now = dt.datetime(2026, 11, 9, 22, 58, tzinfo=L.JST)
    with tempfile.TemporaryDirectory() as tmp:
        assert L.run_entries("demo", DEMO, tmp, L.Log(os.path.join(tmp, "l.jsonl")), now) == 0 and st["scan"] == 2 and bought == ["EURGBP|FE|23H|HIGHLOW|LOW"]   # 1 回失敗 → 取り直して発注
    st.update(scan=0, fail=9); bought.clear()
    with tempfile.TemporaryDirectory() as tmp:
        assert L.run_entries("demo", DEMO, tmp, L.Log(os.path.join(tmp, "l.jsonl")), now) == 0 and st["scan"] == 3 and bought == []
        assert "契約なし" in open(os.path.join(tmp, "live_entries_demo.csv"), encoding="utf-8").read()


def test_v147_prep_deadline_and_demo_lock(monkeypatch):
    """v1.47(追補239): 05:00 の準備は 45 秒前から。下げの主因の読み取りは残り時間が無ければ打ち切り ×1.0。お試し口座だけの脚は印のファイルで二重買いを防ぐ。"""
    assert L.PREP_SECS == 45
    st_uj = {"ref": 160.5, "now": 160.3, "ret_bp": -12.5, "down": True}; leg = next(l for l in L.MENU if l["id"] == "USDJPY_05"); n = {"f": 0}
    def slow_fetch(pair, timeout=12): n["f"] += 1; raise OSError("should not be called")
    monkeypatch.setattr(L, "fetch_hourly", slow_fetch)
    with tempfile.TemporaryDirectory() as tmp:
        log = L.Log(os.path.join(tmp, "l.jsonl"))
        dr = L.record_uj_driver(dt.date(2026, 12, 8), leg, st_uj, tmp, log, deadline=dt.datetime.now(L.JST) - dt.timedelta(seconds=5))   # 締め切りを過ぎている → 読まずに打ち切り
        assert "error" in dr and "時間切れ" in dr["error"] and n["f"] == 0 and L.uj_mult(dr) == 1.0
    # 印のファイル: 同じ日・同じ脚は 1 回だけ
    monkeypatch.setattr(L, "DEMO_EXTRA", True); monkeypatch.setattr(L, "sleep_until", lambda t: None); monkeypatch.setattr(L.time, "sleep", lambda s: None); calls = []
    def fake_rest(base, path, key, body=None, timeout=15):
        if path == "/trading/buy": calls.append(body["contract"]); return 200, {"status": "success", "data": {"trade": len(calls), "order_properties": {"strike": 1.5}}}
        return 200, {"status": "success", "data": {}}
    monkeypatch.setattr(L, "rest", fake_rest); monkeypatch.setattr(L, "key_for", lambda acc: DEMO if acc == "demo" else None)
    async def fake_scan(wss, key, secs, done=None): return [upd(f"{p}|FE|23H|HIGHLOW|HIGH", "2026-12-07T21:00:00.000Z", "1.95") for p in ("EURJPY", "NZDJPY")]
    monkeypatch.setattr(L, "scan_contracts", fake_scan); now = dt.datetime(2026, 12, 8, 1, 58, tzinfo=L.JST)
    with tempfile.TemporaryDirectory() as tmp:
        os.makedirs(os.path.join(tmp, "_diag", "locks")); open(os.path.join(tmp, "_diag", "locks", "demo_extra_2026-12-08_EURJPY_02D.lock"), "w").close()   # 別の起動が EURJPY を先に取った状態
        assert L.run_demo_extra(tmp, L.Log(os.path.join(tmp, "l.jsonl")), now) == 1 and calls == ["NZDJPY|FE|23H|HIGHLOW|HIGH"]
        assert os.path.exists(os.path.join(tmp, "_diag", "locks", "demo_extra_2026-12-08_NZDJPY_02D.lock"))


def test_v134_euraud_08(monkeypatch):
    """v1.34(追補193): EURAUD 08:00 LOW(火〜木、翌 06:00 判定)。04:00 → 08:00 JST に EURAUD が上げ、かつ AUDUSD が下げた日だけ買う。他の日・取得失敗・異常値は見送り。"""
    leg = next(l for l in L.MENU if l["id"] == "EURAUD_08"); assert (leg["pair"], leg["sel"], leg["entry"], leg["judge"], leg["next"], leg["wds"], leg["kind"], leg["stake"]) == ("EURAUD", "LOW", "08:00", "06:00", True, [1, 2, 3], "23H", 10000)
    assert L.judge_utc(leg, dt.date(2026, 12, 8)) == dt.datetime(2026, 12, 8, 21, 0, tzinfo=L.UTC)
    up, dn = {"ret_bp": 12.0, "down": False}, {"ret_bp": -9.0, "down": True}
    assert L.ea_ok(up, dn) and not L.ea_ok(up, {"ret_bp": 3.0}) and not L.ea_ok(dn, dn) and not L.ea_ok(up, {"error": "x"}) and not L.ea_ok({"ret_bp": 400.0}, dn) and not L.ea_ok(None, dn)
    monkeypatch.setattr(L, "STAKE_SCALE", 2.02); monkeypatch.setattr(L, "sleep_until", lambda t: None); monkeypatch.setattr(L.time, "sleep", lambda s: None)
    H = lambda h, o, c: (dt.datetime(2026, 12, 7, h), o, c)   # 12/8(火)08:00 JST = 12/7 23:00 UTC。基準 = 19:00 UTC
    def run(ea, au):
        bought = []
        def fake_rest(base, path, key, body=None, timeout=15):
            if path == "/wallet/balance": return 200, {"status": "success", "data": {"balance": 450000}}
            if path == "/trading/buy": bought.append((body["contract"], body["amount"])); return 200, {"status": "success", "data": {"trade": 7, "order_properties": {"strike": 1.75}}}
            return 200, {"status": "success", "data": {"isActive": True}}
        monkeypatch.setattr(L, "rest", fake_rest)
        async def fake_scan(wss, key, secs, done=None): return [upd("EURAUD|FE|23H|HIGHLOW|LOW", "2026-12-08T21:00:00.000Z")]
        monkeypatch.setattr(L, "scan_contracts", fake_scan)
        def fh(pair, timeout=12):
            b = {"EURAUD": ea, "AUDUSD": au}[pair]
            if b is None: raise OSError("offline")
            return b
        monkeypatch.setattr(L, "fetch_hourly", fh)
        with tempfile.TemporaryDirectory() as tmp:
            assert L.run_entries("demo", DEMO, tmp, L.Log(os.path.join(tmp, "l.jsonl")), dt.datetime(2026, 12, 8, 7, 58, tzinfo=L.JST), only_ids={"EURAUD_08"}) == 0
            return [a for _, a in bought], open(os.path.join(tmp, "ea08_log.csv"), encoding="utf-8").read().splitlines()[1], open(os.path.join(tmp, "live_entries_demo.csv"), encoding="utf-8-sig").read()
    ea_up = [H(19, 1.7500, 1.7505), H(22, 1.7520, 1.7530)]; ea_dn = [H(19, 1.7500, 1.7495), H(22, 1.7480, 1.7470)]
    au_dn = [H(19, 0.6500, 0.6498), H(22, 0.6490, 0.6485)]; au_up = [H(19, 0.6500, 0.6502), H(22, 0.6510, 0.6515)]
    b, row, ent = run(ea_up, au_dn); assert b == [20200] and row.endswith(",True,") and "EURAUD|FE|23H|HIGHLOW|LOW" in ent     # 豪ドル安が主因の上げ → 10,000 × 2.02
    b, row, ent = run(ea_up, au_up); assert b == [] and ",False," in row and "見送り" in ent                                   # ユーロ高が主因 → 見送り
    b, row, ent = run(ea_dn, au_dn); assert b == [] and "見送り" in ent                                                        # EURAUD が上げていない → 見送り
    b, row, ent = run(ea_up, None); assert b == [] and "offline" in row and "見送り" in ent                                    # 取得失敗 → 見送り
    slot = L.legs_for_slot(dt.datetime(2026, 12, 8, 7, 58, tzinfo=L.JST)); assert [l["id"] for l in slot] == ["EURAUD_08"]
    assert L.legs_for_slot(dt.datetime(2026, 12, 7, 7, 58, tzinfo=L.JST)) == [] and "EURAUD_08" not in [l["id"] for l in L.legs_for_slot(dt.datetime(2026, 12, 11, 7, 58, tzinfo=L.JST))]   # 月曜・金曜は無し


def test_v135_spread_shadow_for_nakane(monkeypatch):
    """v1.35(追補199): 記録のみ。仲値で実口座が買えた通貨は、お試し口座で同じ商品 + スプレッド型 LOW を 1,000 円ずつ買い、権利行使価格の差(ずれ)を残す。仲値以外の脚ではスプレッド型を買わない。"""
    assert L.spread_name("USDJPY|FE|15M|HIGHLOW|LOW") == "USDJPY|FE|15M|SPREAD|LOW" and L.spread_name("X|FE|15M|SPREAD|LOW") is None and L.SPREAD_SHADOW
    monkeypatch.setattr(L, "sleep_until", lambda t: None); monkeypatch.setattr(L.time, "sleep", lambda s: None); monkeypatch.setenv("THEOPTION_API_KEY", DEMO)
    calls = []
    def fake_rest(base, path, key, body=None, timeout=15):
        if path == "/trading/buy":
            calls.append((base, body["contract"], body["amount"])); return 200, {"status": "success", "data": {"trade": len(calls), "order_properties": {"strike": 155.497 if "SPREAD" in body["contract"] else 155.500}}}
        return 200, {"status": "success", "data": {"isActive": True}}
    monkeypatch.setattr(L, "rest", fake_rest)
    day = dt.date(2026, 12, 10); now = dt.datetime(2026, 12, 10, 9, 54, tzinfo=L.JST); assert L.is_gotobi(day)
    with tempfile.TemporaryDirectory() as tmp:
        os.makedirs(os.path.join(tmp, "_diag"))
        state = {str(day): {"USDJPY_NK": {"stake": 17700, "trade": "9", "strike": 155.5, "exp": "2026-12-10T01:05:00.000Z", "contract": "USDJPY|FE|15M|HIGHLOW|LOW", "payout": 1.85},
                            "EURJPY_NK": {"stake": 0, "note": "見送り"}}}
        json.dump(state, open(os.path.join(tmp, "_diag", "live_state.json"), "w", encoding="utf-8"))
        log = L.Log(os.path.join(tmp, "l.jsonl"))
        assert L.run_shadow(tmp, log, now, {"USDJPY_NK", "EURJPY_NK"}) == 1
        assert calls == [(L.HOSTS["demo"][0], "USDJPY|FE|15M|HIGHLOW|LOW", 1000), (L.HOSTS["demo"][0], "USDJPY|FE|15M|SPREAD|LOW", 1000)]   # 見送りの通貨は買わない
        row = open(os.path.join(tmp, "nk_spread_log.csv"), encoding="utf-8").read().splitlines()[1]; assert row.startswith("2026-12-10,USDJPY_NK,155.5,155.497,0.3,2,")
        ent = open(os.path.join(tmp, "live_entries_demo.csv"), encoding="utf-8-sig").read(); assert "USDJPY_NK_SP,USDJPY,LOW,2.0,1000,2,155.497,USDJPY|FE|15M|SPREAD|LOW" in ent
        assert L.run_shadow(tmp, log, now, {"USDJPY_NK"}) == 0 and len(calls) == 2    # 2 回目は買わない
    # v1.39: 買う順番は通貨ごと・日ごとに入れ替わる(ずれの符号は同じ = HIGH/LOW の権利行使価格 − スプレッド型の権利行使価格)
    assert L.spread_first(dt.date(2026, 12, 10), 0) != L.spread_first(dt.date(2026, 12, 10), 1) and L.spread_first(dt.date(2026, 12, 10), 0) != L.spread_first(dt.date(2026, 12, 15), 0)
    for flag, want in ((True, ["SPREAD", "HIGHLOW"]), (False, ["HIGHLOW", "SPREAD"])):
        calls.clear(); monkeypatch.setattr(L, "spread_first", lambda day, idx, f=flag: f)
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "_diag")); json.dump(state, open(os.path.join(tmp, "_diag", "live_state.json"), "w", encoding="utf-8"))
            assert L.run_shadow(tmp, L.Log(os.path.join(tmp, "l.jsonl")), now, {"USDJPY_NK"}) == 1 and [c[1].split("|")[3] for c in calls] == want
            row = open(os.path.join(tmp, "nk_spread_log.csv"), encoding="utf-8").read().splitlines()[1]
            assert row.startswith("2026-12-10,USDJPY_NK,155.5,155.497,0.3,") and row.endswith("SP_HL" if flag else "HL_SP")


def test_v136_cross_check_with_broker_rate(monkeypatch):
    """v1.36(追補201): 外部の価格の「いまの値」が業者のレートと 20bp を超えて食い違えば、取得失敗と同じ扱い(USDJPY は見送り)。業者のレートが取れなければ突き合わせずに続ける。"""
    good = {"ref": 158.5, "now": 158.2, "ret_bp": -18.9, "down": True}
    monkeypatch.setattr(L, "_XCHK", None); assert L.xchk_states({"USDJPY": good}) == {"USDJPY": good}                       # 突き合わせ無し
    monkeypatch.setattr(L, "snap_rates_sync", lambda wss, key, pairs, secs: {"USDJPY": {"rate": 158.25}, "EURJPY": {"rate": 170.0}})
    with tempfile.TemporaryDirectory() as tmp:
        log = L.Log(os.path.join(tmp, "l.jsonl")); monkeypatch.setattr(L, "_XCHK", L.make_xchk("wss", "k", log))
        assert L.xchk_states({"USDJPY": good}) == {"USDJPY": good}                                                           # 3bp の差 → そのまま
        bad = dict(good, now=157.5); out = L.xchk_states({"USDJPY": bad}); assert "error" in out["USDJPY"] and "食い違う" in out["USDJPY"]["error"] and not L.uj_ok(out["USDJPY"])   # 47bp → 取得失敗の扱い
        assert L.xchk_states({"GBPJPY": dict(good, now=1.0)}) == {"GBPJPY": dict(good, now=1.0)}                             # 業者のレートが無い通貨はそのまま
        assert L.xchk_states({"USDJPY": {"error": "x"}}) == {"USDJPY": {"error": "x"}}
        assert '"xcheck"' in open(os.path.join(tmp, "l.jsonl"), encoding="utf-8").read()
    # 発注の流れ: 外部は「下げた」と言うが、業者のレートと大きく食い違う → 見送り
    monkeypatch.setattr(L, "STAKE_SCALE", 2.02); monkeypatch.setattr(L, "sleep_until", lambda t: None); monkeypatch.setattr(L.time, "sleep", lambda s: None)
    H = lambda h, o, c: (dt.datetime(2026, 12, 1, h), o, c); bought = []
    def fake_rest(base, path, key, body=None, timeout=15):
        if path == "/wallet/balance": return 200, {"status": "success", "data": {"balance": 450000}}
        if path == "/trading/buy": bought.append(body["amount"]); return 200, {"status": "success", "data": {"trade": 5, "order_properties": {"strike": 158.1}}}
        return 200, {"status": "success", "data": {"isActive": True}}
    monkeypatch.setattr(L, "rest", fake_rest)
    async def fake_scan(wss, key, secs, done=None): return [upd("USDJPY|FE|23H|HIGHLOW|HIGH", "2026-12-01T21:00:00.000Z")]
    monkeypatch.setattr(L, "scan_contracts", fake_scan); monkeypatch.setattr(L, "fetch_hourly", lambda pair, timeout=12: [H(13, 158.50, 158.4), H(16, 158.30, 158.20)])
    for broker, n in ((160.0, 0), (158.22, 1)):   # 業者 160.0 = 外部 158.20 と 112bp の差 → 見送り / 158.22 → 発注
        monkeypatch.setattr(L, "snap_rates_sync", lambda wss, key, pairs, secs, b=broker: {p: {"rate": b} for p in pairs})
        bought.clear()
        with tempfile.TemporaryDirectory() as tmp:
            assert L.run_entries("demo", DEMO, tmp, L.Log(os.path.join(tmp, "l.jsonl")), dt.datetime(2026, 12, 2, 1, 58, tzinfo=L.JST), only_ids={"USDJPY_02"}) == 0
            assert len(bought) == n


def test_v138_usdjpy05_orders_on_the_hour(monkeypatch):
    """v1.38(追補208): USDJPY 05:00 は定刻の 30 秒前から契約と条件を読み、定刻まで待って発注する。02:00 の脚は従来どおり(定刻 +10 秒から)。"""
    assert L.PREP_LEGS == {"USDJPY_05"} and L.PREP_SECS == 45
    monkeypatch.setattr(L, "STAKE_SCALE", 2.02); monkeypatch.setattr(L.time, "sleep", lambda s: None)
    H = lambda h, o, c: (dt.datetime(2026, 12, 1, h), o, c)
    def run(now, leg_id, bars):
        sleeps = []; events = []
        monkeypatch.setattr(L, "sleep_until", lambda t: (sleeps.append(t), events.append("sleep")))
        def fake_rest(base, path, key, body=None, timeout=15):
            if path == "/wallet/balance": return 200, {"status": "success", "data": {"balance": 450000}}
            if path == "/trading/buy": events.append(("buy", body["amount"])); return 200, {"status": "success", "data": {"trade": 6, "order_properties": {"strike": 158.1}}}
            return 200, {"status": "success", "data": {"isActive": True}}
        monkeypatch.setattr(L, "rest", fake_rest)
        async def fake_scan(wss, key, secs, done=None): events.append("scan"); return [upd("USDJPY|FE|23H|HIGHLOW|HIGH", "2026-12-01T21:00:00.000Z")]
        monkeypatch.setattr(L, "scan_contracts", fake_scan)
        def fh(pair, timeout=12): events.append("cond"); return bars
        monkeypatch.setattr(L, "fetch_hourly", fh)
        with tempfile.TemporaryDirectory() as tmp:
            assert L.run_entries("demo", DEMO, tmp, L.Log(os.path.join(tmp, "l.jsonl")), now, only_ids={leg_id}) == 0
        return sleeps, events
    e5 = dt.datetime(2026, 12, 2, 5, 0, tzinfo=L.JST)
    sleeps, ev = run(dt.datetime(2026, 12, 2, 4, 58, tzinfo=L.JST), "USDJPY_05", [H(16, 158.50, 158.4), H(19, 158.30, 158.25)])
    assert sleeps == [e5 - dt.timedelta(seconds=45), e5]                                    # v1.47: 45 秒前に起きて契約と条件を読み、定刻まで待つ
    buy = next(i for i, x in enumerate(ev) if isinstance(x, tuple)); assert ev[buy] == ("buy", 25200)   # 4 通貨とも同じ下げ = 円高が主因 ×1.25(20,200 × 1.25 = 25,250 → 100 円単位で 25,200)
    assert ev.index("scan") < ev.index("cond") < len(ev) - 1 - ev[::-1].index("sleep") < buy and "cond" not in ev[buy:]   # 条件は発注の前(定刻前)に読み終え、発注の時には読み直さない
    sleeps, ev = run(dt.datetime(2026, 12, 2, 4, 58, tzinfo=L.JST), "USDJPY_05", [H(16, 158.00, 158.1), H(19, 158.30, 158.25)])
    assert sleeps == [e5 - dt.timedelta(seconds=45), e5] and not any(isinstance(x, tuple) for x in ev)   # 下げていない日は見送り
    e2 = dt.datetime(2026, 12, 2, 2, 0, tzinfo=L.JST)
    sleeps, ev = run(dt.datetime(2026, 12, 2, 1, 58, tzinfo=L.JST), "USDJPY_02", [H(13, 158.50, 158.4), H(16, 158.30, 158.20)])
    assert sleeps == [e2 + dt.timedelta(seconds=10)] and any(isinstance(x, tuple) for x in ev)       # 02:00 の脚は従来どおり


def test_v148_ten_legs(monkeypatch):
    """v1.48(追補256): 合格の 10 本・全体 × 0.62。月曜 3 本と EURGBP はお試し口座へ、AUDJPY 02:00 は下げた日だけ。"""
    src = open(L.__file__, encoding="utf-8").read(); assert '\nDEMO_LEGS_FORCED = ("EURJPY_N6", "AUDJPY_N6", "NZDJPY_N6", "EURGBP_N6L")\n' in src and "AJ_MULT_OTHER = 0.0; AJ_MULT_ERR = 0.0;" in src
    monkeypatch.setattr(L, "DEMO_LEGS_FORCED", ("EURJPY_N6", "AUDJPY_N6", "NZDJPY_N6", "EURGBP_N6L")); monkeypatch.setattr(L, "AJ_MULT_OTHER", 0.0); monkeypatch.setattr(L, "AJ_MULT_ERR", 0.0)
    monkeypatch.setattr(L, "STAKE_SCALE", 1.64); monkeypatch.setattr(L, "MON_MULT", 0.28125); monkeypatch.setattr(L, "NK_MULT", 1.25); monkeypatch.setattr(L, "UJG_MULT", 1.25)
    monkeypatch.setattr(L, "GRP_MULT", {"EURGBP_N6L": 0.5, "EURAUD_08": 1.5, "AUDJPY_02": 1.5})
    legs = {l["id"]: l for l in L.MENU + L.ME_LEGS + L.MP_LEGS}; by = {i: L.base_stake(l) for i, l in legs.items()}
    assert (by["USDJPY_NK"], by["USDJPY_00"], by["AUDJPY_02"], by["EURAUD_08"], by["EURUSD_ME"], by["USDCHF_ME"], by["EURUSD_MP"]) == (14400, 20500, 11800, 24600, 16400, 24600, 32800)
    assert int(round(by["AUDJPY_02"] * L.AJ_MULT_DOWN / 100) * 100) == 14800
    assert L.aj_mult({"ret_bp": -50.0, "down": True}) == 1.25 and L.aj_mult({"ret_bp": 10.0, "down": False}) == 0.0 and L.aj_mult({"error": "x"}) == 0.0
    for cfg in ({}, {"demo_legs": []}, {"demo_legs": ["USDJPY_NK"]}):   # to_config.json に何が書いてあっても、不合格の 4 本はお試し口座
        assert all(L.account_for_leg(legs[i], "real", cfg) == "demo" for i in L.DEMO_LEGS_FORCED)
        assert all(L.account_for_leg(legs[i], "real", cfg) == "real" for i in ("USDJPY_00", "USDJPY_02", "USDJPY_05", "AUDJPY_02", "EURAUD_08", "EURUSD_ME", "USDCHF_ME", "USDJPY_MP"))
    assert L.account_for_leg(legs["USDJPY_NK"], "real", {}) == "real" and L.account_for_leg(legs["USDJPY_NK"], "real", {"demo_legs": ["USDJPY_NK"]}) == "demo"
    nk25 = 5 * int(round(int(round(by["USDJPY_NK"] * 1.5 / 100) * 100) * 1.5 / 100) * 100); night = 3 * int(round(by["USDJPY_00"] * L.UJ_MULT_YEN / 100) * 100) + 14800
    assert nk25 + night + by["EURAUD_08"] <= 450000 and 3 * by["EURUSD_ME"] + by["USDCHF_ME"] + 5 * by["EURUSD_MP"] + night + by["EURAUD_08"] <= 450000


def test_v149_dd_rule_and_demo_v147(monkeypatch):
    """v1.49(追補271): 実口座 = 合格の 10 本 × 2.23 + 落ち込みで半分。お試し口座 = v1.47 の額。"""
    src = open(L.__file__, encoding="utf-8").read()
    assert "\nDD_RULE = True; DD_HALF_AT = 163200; DD_RESTORE_AT = 81600; DD_MULT = 0.5\nDD_START = \"2026-12-09T15:00:00\"" in src and "\nDEMO_V147 = True; DEMO_STAKE_SCALE = 2.67" in src
    monkeypatch.setattr(L, "DD_RULE", True); monkeypatch.setattr(L, "DEMO_V147", True); monkeypatch.setattr(L, "DEMO_LEGS_FORCED", ("EURJPY_N6", "AUDJPY_N6", "NZDJPY_N6", "EURGBP_N6L"))
    monkeypatch.setattr(L, "DD_HALF_AT", 272000); monkeypatch.setattr(L, "DD_RESTORE_AT", 136000); monkeypatch.setattr(L, "STAKE_SCALE", 2.23); monkeypatch.setattr(L, "MON_MULT", 0.28125); monkeypatch.setattr(L, "NK_MULT", 1.25); monkeypatch.setattr(L, "UJG_MULT", 1.25)
    monkeypatch.setattr(L, "GRP_MULT", {"EURGBP_N6L": 0.5, "EURAUD_08": 1.5, "AUDJPY_02": 1.5})
    legs = {l["id"]: l for l in L.MENU + L.ME_LEGS + L.MP_LEGS}; by = {i: L.base_stake(l) for i, l in legs.items()}
    assert (by["USDJPY_NK"], by["USDJPY_00"], by["AUDJPY_02"], by["EURAUD_08"], by["EURUSD_ME"], by["USDCHF_ME"], by["EURUSD_MP"]) == (19500, 27900, 16100, 33400, 22300, 33400, 44600)   # 実口座: 2.23
    assert (by["EURJPY_N6"], by["AUDJPY_N6"], by["NZDJPY_N6"], by["EURGBP_N6L"]) == (16000, 17000, 14000, 13400)   # お試し口座に回した脚は v1.47 の額(2.67)
    assert L.shadow_amount({"stake": 27900}) == 33400 and L.shadow_amount({"stake": 14000, "dd_mult": 0.5}) == 33500 and L.shadow_amount({"stake": 19500}) == 23300   # 写しは v1.47 の額(半分の時も等倍に直す)
    assert L.shadow_amount({"stake": 190000}) == 200000 and L.shadow_amount({}) == 1000
    aj = dict(legs["AUDJPY_02"], id="AUDJPY_02_SK", _why="AUDJPY 02:00: 直前 4 時間に下げていない(または取得失敗)ため見送り"); assert L.demo_extra_amount(aj) == 14400
    assert L.demo_extra_amount(dict(legs["USDJPY_02"], id="USDJPY_02_SK", _why="直前 4 時間に下げていない")) == 1000 and L.demo_extra_amount(dict(aj, _why="契約なし")) == 1000
    # 落ち込みの決まり: 27.2 万円を超えたら半分、13.6 万円以内に戻ったら元に戻す。半分で買った取引は等倍に直して数える
    with tempfile.TemporaryDirectory() as tmp:
        log = L.Log(os.path.join(tmp, "l.jsonl")); assert L.dd_mult(tmp) == 1.0
        def row(i, amt, win, exp, start="2026-12-10T00:00:00Z", contract="USDJPY|FE|23H|HIGHLOW|HIGH"): return {"trade_action_id": i, "status": "Closed", "amount": amt, "income": amt * 1.95 if win else 0.0, "start_time": start, "expiration_time": exp, "contract": contract}
        st = L.dd_update(tmp, [row(1, 100000, True, "2026-12-10T21:00:00Z"), row(0, 500000, False, "2026-12-09T21:00:00Z", start="2026-12-09T14:59:59Z")], log)
        assert st["cum"] == 95000 and st["peak"] == 95000 and st["half"] is False          # 開始日より前の取引は数えない
        st = L.dd_update(tmp, [row(1, 100000, True, "2026-12-10T21:00:00Z"), row(2, 200000, False, "2026-12-11T21:00:00Z"), row(3, 80000, False, "2026-12-12T21:00:00Z")], log)
        assert st["cum"] == -185000 and st["half"] is True and L.dd_mult(tmp) == 0.5      # 落ち込み 28 万 > 27.2 万 → 半分(同じ取引は 2 度数えない)
        L.dd_note_trade(tmp, "USDJPY|FE|23H|HIGHLOW|HIGH", "2026-12-15T21:00:00.000Z", 0.5)
        st = L.dd_update(tmp, [row(4, 50000, True, "2026-12-15T21:00:00Z")], log)          # 半分の 5 万円で勝ち → 等倍に直すと +9.5 万
        assert st["cum"] == -90000 and st["half"] is True                                   # 落ち込み 18.5 万: まだ半分(13.6 万以内に戻るまで)
        st = L.dd_update(tmp, [row(5, 60000, True, "2026-12-16T21:00:00Z", contract="EURAUD|FE|23H|HIGHLOW|LOW")], log)   # 倍率の記録が無い取引は等倍として数える(+5.7 万)
        assert st["cum"] == -33000 and st["half"] is False and L.dd_mult(tmp) == 1.0        # 落ち込み 12.8 万 ≤ 13.6 万 → 元に戻す
        monkeypatch.setattr(L, "DD_RULE", False); assert L.dd_mult(tmp) == 1.0

def test_v149_dd_rule_applied_in_entries(monkeypatch):
    """v1.49: 落ち込みの決まりが半分の間、実口座の発注額は半分になり、掛けた倍率が記録に残る(お試し口座の発注には掛けない)。"""
    monkeypatch.setattr(L, "DD_RULE", True); monkeypatch.setattr(L, "sleep_until", lambda t: None); monkeypatch.setattr(L.time, "sleep", lambda s: None)
    H = lambda h, o, c: (dt.datetime(2026, 12, 1, h), o, c); bought = []
    def fake_rest(base, path, key, body=None, timeout=15):
        if path == "/wallet/balance": return 200, {"status": "success", "data": {"balance": 450000}}
        if path == "/trading/buy": bought.append((base, body["amount"])); return 200, {"status": "success", "data": {"trade": 4, "order_properties": {"strike": 105.5}}}
        return 200, {"status": "success", "data": {"isActive": True}}
    monkeypatch.setattr(L, "rest", fake_rest)
    async def fake_scan(wss, key, secs, done=None): return [upd("AUDJPY|FE|23H|HIGHLOW|HIGH", "2026-12-01T21:00:00.000Z")]
    monkeypatch.setattr(L, "scan_contracts", fake_scan); monkeypatch.setattr(L, "fetch_hourly", lambda pair, timeout=12: [H(13, 106.00, 105.9), H(16, 105.60, 105.47)])
    now = dt.datetime(2026, 12, 2, 1, 58, tzinfo=L.JST)
    for acc, key, half, want in (("real", REAL, False, 6000), ("real", REAL, True, 3000), ("demo", DEMO, True, 6000)):   # 4,800 × 1.25(下げた日)= 6,000
        with tempfile.TemporaryDirectory() as tmp:
            if half: st = L.dd_load(tmp); st["half"] = True; L.dd_save(tmp, st)
            bought.clear(); assert L.run_entries(acc, key, tmp, L.Log(os.path.join(tmp, "l.jsonl")), now, only_ids={"AUDJPY_02"}) == 0
            assert [a for _, a in bought] == [want]
            rec = json.load(open(os.path.join(tmp, "_diag", "live_state.json"), encoding="utf-8"))["2026-12-02"]["AUDJPY_02"]
            assert rec["stake"] == want and rec["dd_mult"] == (0.5 if (half and acc == "real") else 1.0)
            if acc == "real": assert L.dd_load(tmp)["mults"] == {"AUDJPY|FE|23H|HIGHLOW|HIGH@2026-12-01T21:00": 0.5 if half else 1.0}


def test_v150_dd_start_jst_and_state_reset_and_balance_retry(monkeypatch):
    """v1.50: 落ち込みの決まりは日本時間 12/10 00:00 以降の建てを数える(12/10 02:00 JST = UTC 12/9 17:00 も数える)。古い版の状態は作り直す。残高の読み取り失敗は読み直す。"""
    monkeypatch.setattr(L, "DD_RULE", True)
    row = lambda i, amt, win, start, exp: {"trade_action_id": i, "status": "Closed", "amount": amt, "income": amt * 1.95 if win else 0.0, "start_time": start, "expiration_time": exp, "contract": "USDJPY|FE|23H|HIGHLOW|HIGH"}
    rows = [row(1, 34900, False, "2026-12-09T17:00:36.000Z", "2026-12-09T21:00:00.000Z"), row(2, 34900, False, "2026-12-09T20:00:05.000Z", "2026-12-09T21:00:00.000Z"), row(3, 24000, True, "2026-12-08T17:00:38.000Z", "2026-12-08T21:00:00.000Z")]
    with tempfile.TemporaryDirectory() as tmp:
        log = L.Log(os.path.join(tmp, "l.jsonl")); os.makedirs(os.path.join(tmp, "_diag"))
        json.dump({"cum": 0.0, "peak": 0.0, "half": False, "mults": {"USDJPY|FE|23H|HIGHLOW|HIGH@2026-12-09T21:00": 1.0}, "seen": ["1", "2", "3"]}, open(L.dd_path(tmp), "w"))   # v1.49 が残した状態(版の印なし)
        st = L.dd_update(tmp, rows, log)
        assert st["ver"] == 3 and st["cum"] == -69800 and st["peak"] == 0 and st["half"] is False and st["mults"] and sorted(st["seen"]) == ["1", "2", "3"]   # 12/10 の 2 本を数え直す。12/8 の取引は数えない
        assert L.dd_update(tmp, rows, log)["cum"] == -69800   # 2 度は数えない
    calls = []
    def fake_rest(base, path, key, body=None, timeout=15):
        if path == "/wallet/balance": calls.append(1); return (200, {"status": "success", "data": {"balance": 450000}}) if len(calls) >= 2 else (0, None)
        if path == "/trading/buy": return 200, {"status": "success", "data": {"trade": 4, "order_properties": {"strike": 105.5}}}
        return 200, {"status": "success", "data": {"isActive": True}}
    monkeypatch.setattr(L, "rest", fake_rest); monkeypatch.setattr(L, "sleep_until", lambda t: None); monkeypatch.setattr(L.time, "sleep", lambda s: None); monkeypatch.setattr(L, "DD_RULE", False)
    async def fake_scan(wss, key, secs, done=None): return [upd("AUDJPY|FE|23H|HIGHLOW|HIGH", "2026-12-01T21:00:00.000Z")]
    monkeypatch.setattr(L, "scan_contracts", fake_scan)
    with tempfile.TemporaryDirectory() as tmp:
        assert L.run_entries("demo", DEMO, tmp, L.Log(os.path.join(tmp, "l.jsonl")), dt.datetime(2026, 12, 2, 1, 58, tzinfo=L.JST), only_ids={"AUDJPY_02"}) == 0 and len(calls) == 2
        assert json.load(open(os.path.join(tmp, "_diag", "live_state.json"), encoding="utf-8"))["2026-12-02"]["AUDJPY_02"]["stake"] > 0   # 読み直しで残高が取れ、発注まで進む


def test_v150_net_diag(monkeypatch):
    """v1.50(追補275): 通信の診断。名前が引けるか・直接の接続ができるかで「正常 / DNS の不調 / 回線が不通 / 業者の名前だけ引けない」を分ける。発注は待たせない。"""
    import socket
    class Conn:
        def close(self): pass
    def setup(names_ok, line_ok):
        def gai(name, port, *a, **k):
            if name in names_ok: return [(2, 1, 6, "", ("203.0.113.7", port))]
            raise socket.gaierror(11001, "getaddrinfo failed")
        def conn(addr, timeout=None):
            if line_ok: return Conn()
            raise TimeoutError("timed out")
        monkeypatch.setattr(socket, "getaddrinfo", gai); monkeypatch.setattr(socket, "create_connection", conn)
    host = "api.theoption.com"
    setup({host, "www.google.com", "www.cloudflare.com"}, True); d = L.net_diag("real"); assert d["verdict"] == "正常" and d["dns"][host]["ip"] == "203.0.113.7" and "203.0.113.7:443" in d["tcp"]
    setup(set(), True); d = L.net_diag("real"); assert d["verdict"] == "DNS の不調(回線は生きている)" and "error" in d["dns"][host] and "error" not in d["tcp"]["1.1.1.1:443"]
    setup({"www.google.com"}, True); assert L.net_diag("real")["verdict"] == "業者の名前だけ引けない"
    setup({host}, False); assert L.net_diag("real")["verdict"] == "回線が不通"
    setup(set(), False); assert L.net_diag("real")["verdict"] == "回線が不通"
    monkeypatch.setattr(L, "NET_DIAG", True); setup({"apidemo.theoption.com", "www.google.com", "www.cloudflare.com"}, True)
    with tempfile.TemporaryDirectory() as tmp:
        log = L.Log(os.path.join(tmp, "l.jsonl")); th = L.start_net_diag("demo", log); th.join(5)
        rows = [json.loads(x) for x in open(os.path.join(tmp, "l.jsonl"), encoding="utf-8")]; assert [r["kind"] for r in rows] == ["netdiag"] and rows[0]["frame"]["verdict"] == "正常" and "apidemo.theoption.com" in rows[0]["frame"]["dns"]
    monkeypatch.setattr(L, "NET_DIAG", False); assert L.start_net_diag("demo", None) is None


def test_v150_dns_fallback(monkeypatch):
    """v1.50(追補276): 業者の名前が引けない時は、覚えた接続先 → 公開の DNS の順で代わりを使う。業者以外の名前はそのまま失敗させる。"""
    import socket
    monkeypatch.setattr(L, "DNS_FALLBACK", True); host = "api.theoption.com"; state = {"dns_ok": True}; calls = []
    def gai(h, port, *a, **k):
        calls.append(h)
        if h.replace(".", "").isdigit(): return [(2, 1, 6, "", (h, port))]
        if state["dns_ok"]: return [(2, 1, 6, "", ("203.0.113.7", port))]
        raise socket.gaierror(11001, "getaddrinfo failed")
    monkeypatch.setattr(socket, "getaddrinfo", gai); monkeypatch.setattr(socket, "_chien_orig_getaddrinfo", None, raising=False); L.DNS_EVENTS.clear()
    with tempfile.TemporaryDirectory() as tmp:
        try:
            assert L.install_dns_fallback(tmp) is True and L.install_dns_fallback(tmp) is False   # 2 度は包まない
            assert socket.getaddrinfo(host, 443)[0][4][0] == "203.0.113.7" and L.dns_cache_load(tmp)[host]["ip"] == "203.0.113.7" and not L.DNS_EVENTS   # 引けた時は覚える
            state["dns_ok"] = False
            assert socket.getaddrinfo(host, 443)[0][4][0] == "203.0.113.7" and L.DNS_EVENTS[-1]["via"] == "cache"   # 引けない時は覚えた接続先
            with pytest.raises(socket.gaierror): socket.getaddrinfo("example.com", 443)       # 業者以外はそのまま失敗
            monkeypatch.setattr(L, "doh_lookup", lambda h, o=None: "198.51.100.9")
            assert socket.getaddrinfo("gateway.theoption.com", 443)[0][4][0] == "198.51.100.9" and L.DNS_EVENTS[-1]["via"] == "doh" and L.dns_cache_load(tmp)["gateway.theoption.com"]["ip"] == "198.51.100.9"   # 覚えが無ければ公開の DNS
            monkeypatch.setattr(L, "doh_lookup", lambda h, o=None: None)
            with pytest.raises(socket.gaierror): socket.getaddrinfo("apidemo.theoption.com", 443)   # どちらも無ければ失敗のまま
            assert L.DNS_EVENTS[-1]["via"] is None
        finally: L.uninstall_dns_fallback(); L.DNS_EVENTS.clear()
    assert set(L.DNS_HOSTS) == {"api.theoption.com", "apidemo.theoption.com", "gateway.theoption.com", "gatewaydemo.theoption.com"}

def test_v150_balance_fallback(monkeypatch):
    """v1.50(追補276): 残高が読めない時は、最後に読めた残高(買った分を引いたもの)が新しく、必要額の 1.2 倍以上なら発注に進む。"""
    with tempfile.TemporaryDirectory() as tmp:
        assert L.bal_fallback(tmp, "real", 100000) is None                      # 記録が無ければ使わない
        L.bal_note(tmp, "real", balance=464665); assert L.bal_fallback(tmp, "real", 219375) == 464665 and L.bal_fallback(tmp, "demo", 1000) is None
        L.bal_note(tmp, "real", spent=250000); assert L.bal_fallback(tmp, "real", 100000) == 214665 and L.bal_fallback(tmp, "real", 219375) is None   # 買った分は引く。1.2 倍に足りなければ使わない
        c = json.load(open(L.bal_path(tmp))); c["real"]["t"] = "2026-01-01T00:00:00Z"; json.dump(c, open(L.bal_path(tmp), "w")); assert L.bal_fallback(tmp, "real", 1000) is None   # 古い記録は使わない
    calls = []; bought = []
    def fake_rest(base, path, key, body=None, timeout=15):
        if path == "/wallet/balance": calls.append(1); return (200, {"status": "success", "data": {"balance": 450000}}) if state["ok"] else (0, None)
        if path == "/trading/buy": bought.append(body["amount"]); return 200, {"status": "success", "data": {"trade": 4, "order_properties": {"strike": 105.5}}}
        return 200, {"status": "success", "data": {"isActive": True}}
    state = {"ok": True}; monkeypatch.setattr(L, "rest", fake_rest); monkeypatch.setattr(L, "sleep_until", lambda t: None); monkeypatch.setattr(L.time, "sleep", lambda s: None)
    async def fake_scan(wss, key, secs, done=None): return [upd("AUDJPY|FE|23H|HIGHLOW|HIGH", "2026-12-01T21:00:00.000Z"), upd("AUDJPY|FE|23H|HIGHLOW|HIGH", "2026-12-02T21:00:00.000Z")]
    monkeypatch.setattr(L, "scan_contracts", fake_scan)
    with tempfile.TemporaryDirectory() as tmp:
        log = L.Log(os.path.join(tmp, "l.jsonl"))
        assert L.run_entries("demo", DEMO, tmp, log, dt.datetime(2026, 12, 2, 1, 58, tzinfo=L.JST), only_ids={"AUDJPY_02"}) == 0 and len(bought) == 1
        assert json.load(open(L.bal_path(tmp)))["demo"]["balance"] == 450000 - bought[0]     # 読めた残高を覚え、買った分を引く
        state["ok"] = False
        assert L.run_entries("demo", DEMO, tmp, log, dt.datetime(2026, 12, 3, 1, 58, tzinfo=L.JST), only_ids={"AUDJPY_02"}) == 0 and len(bought) == 2   # 残高が読めなくても、覚えた残高で発注まで進む
        assert any(json.loads(x)["kind"] == "balance_fallback" for x in open(os.path.join(tmp, "l.jsonl"), encoding="utf-8"))
        monkeypatch.setattr(L, "BAL_FALLBACK", False)
        assert L.run_entries("demo", DEMO, tmp, log, dt.datetime(2026, 12, 4, 1, 58, tzinfo=L.JST), only_ids={"AUDJPY_02"}) == 1 and len(bought) == 2   # 切れば従来どおり発注しない

def test_v150_envcheck(monkeypatch):
    """v1.50(追補276): 環境の定時の測定。env_health.csv に 1 行足し、劣っている点を warn に書く。"""
    ok = {"verdict": "正常", "dns_ms": 20, "tcp_ms": 15, "health_http": 200, "health_ms": 300, "clock_s": 0.2, "disk_gb": 80.0, "mem_pct": 55, "cpu_pct": 10, "ac_power": True, "battery_pct": 100, "wifi_pct": 80, "uptime_h": 30.0, "dns_fallback": False}
    assert L.env_warnings(ok) == [] and L.env_warnings(dict(ok, wifi_pct=None, ac_power=None, clock_s=None)) == []
    w = L.env_warnings(dict(ok, verdict="DNS の不調(回線は生きている)", dns_ms=4000, tcp_ms=900, health_ms=5000, clock_s=-3.5, disk_gb=1.0, mem_pct=95, cpu_pct=97, ac_power=False, battery_pct=40, wifi_pct=30, uptime_h=24 * 20, dns_fallback=True))
    assert len(w) == 12 and w[0].startswith("通信: DNS") and any("時計のずれ" in x for x in w) and any("無線が弱い" in x for x in w) and any("電源が外れている" in x for x in w) and any("再起動から 20 日" in x for x in w)
    assert L.env_warnings(dict(ok, health_http=None))[0].startswith("業者の応答なし")
    monkeypatch.setattr(L, "net_diag", lambda acc: {"verdict": "正常", "dns": {"apidemo.theoption.com": {"ms": 12, "ip": "203.0.113.7"}, "www.google.com": {"ms": 5, "ip": "1.2.3.4"}, "www.cloudflare.com": {"ms": 5, "error": "x"}}, "tcp": {"1.1.1.1:443": {"ms": 18}, "8.8.8.8:53": {"ms": 25}, "203.0.113.7:443": {"ms": 140}}})
    monkeypatch.setattr(L, "sys_state", lambda: {"uptime_h": 12.0, "disk_gb": 50.0, "mem_pct": 60, "cpu_pct": 5, "ac_power": True, "battery_pct": 100, "wifi_pct": 40})
    now = dt.datetime.now(L.UTC).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    monkeypatch.setattr(L, "rest", lambda base, path, key, body=None, timeout=15: (200, {"status": "success", "data": {"isActive": True}, "timestamp": now}))
    with tempfile.TemporaryDirectory() as tmp:
        assert L.run_envcheck("demo", DEMO, tmp, L.Log(os.path.join(tmp, "l.jsonl"))) == 0
        rows = list(__import__("csv").DictReader(open(os.path.join(tmp, "env_health.csv"), encoding="utf-8-sig")))
        assert len(rows) == 1 and rows[0]["verdict"] == "正常" and rows[0]["dns_ms"] == "12" and rows[0]["tcp_ms"] == "18" and rows[0]["broker_tcp_ms"] == "140" and rows[0]["health_http"] == "200" and rows[0]["wifi_pct"] == "40"
        assert rows[0]["warn"] == "無線が弱い(40%)" and abs(float(rows[0]["clock_s"])) < 2 and rows[0]["version"] == L.VERSION
        assert L.main(["--envcheck", "--out", tmp]) == 0 and len(open(os.path.join(tmp, "env_health.csv"), encoding="utf-8-sig").read().splitlines()) == 3   # main からも呼べる(発注はしない)
    assert L.ensure_env_task() is None   # Windows 以外・テストでは登録しない
    assert isinstance(L.sys_state(), dict) and set(L.sys_state()) == {"uptime_h", "disk_gb", "mem_pct", "cpu_pct", "ac_power", "battery_pct", "wifi_pct"}


# ---- v1.51: 発注の前の点検・Discord の通知・本番と予備 ----
class _Log:
    def __init__(self): self.rows = []; self.said = []
    def write(self, k, v): self.rows.append((k, v))
    def say(self, *a): self.said.append(" ".join(map(str, a)))

def test_v151_role_parse():
    assert L.machine_role({}) == "primary"; assert L.machine_role({"role": "Standby"}) == "standby"; assert L.machine_role({"role": "xx"}) == "primary"

def test_v151_discord_only_webhook_urls(monkeypatch, tmp_path):
    sent = []
    class R:
        status = 204
        def __enter__(self): return self
        def __exit__(self, *a): return False
    monkeypatch.setattr(L.urllib.request, "urlopen", lambda req, timeout=0: sent.append(req.full_url) or R())
    monkeypatch.setenv(L.DISCORD_ENV, "https://example.com/hook"); assert L.discord_notify("x") is False and not sent
    monkeypatch.setenv(L.DISCORD_ENV, ""); assert L.discord_notify("x") is False
    monkeypatch.setenv(L.DISCORD_ENV, "https://discord.com/api/webhooks/1/abc")
    assert L.discord_notify("x", str(tmp_path), "k") is True and len(sent) == 1
    assert L.discord_notify("x", str(tmp_path), "k") is False and len(sent) == 1   # 同じ種類は 60 分に 1 回
    assert L.discord_notify("y", str(tmp_path), "k2") is True and len(sent) == 2

def test_v151_discord_failure_is_quiet(monkeypatch):
    def boom(*a, **k): raise OSError("down")
    monkeypatch.setattr(L.urllib.request, "urlopen", boom); monkeypatch.setenv(L.DISCORD_ENV, "https://discord.com/api/webhooks/1/abc")
    assert L.discord_notify("x") is False

def test_v151_heartbeat_roundtrip(tmp_path):
    L.write_heartbeat(str(tmp_path), "entries"); age, hb = L.heartbeat_age_min(str(tmp_path))
    assert age is not None and age < 1 and hb["what"] == "entries"
    assert L.heartbeat_age_min(str(tmp_path / "none")) == (None, None)

def test_v151_preflight_legs_only_future_and_window():
    now = dt.datetime(2026, 12, 15, 9, 45, tzinfo=L.JST)   # 15 日(ゴトー日)
    ids = [l["id"] for l in L.preflight_legs(now, "real", {})]
    assert ids and all(i in [x["id"] for x in L.legs_for_slot(now, window_min=20)] for i in ids)
    late = dt.datetime(2026, 12, 15, 9, 56, tzinfo=L.JST)
    assert all((L.jst(l["_day"], l["entry"]) - late).total_seconds() > 0 for l in L.preflight_legs(late, "real", {}))

def _pf_env(monkeypatch, bal=10_000_000, health=200, net="正常", contracts=True, ac=True):
    monkeypatch.setattr(L, "net_diag", lambda acc: {"verdict": net})
    def rest(base, path, key, body=None, timeout=15):
        if path == "/trading/health": return (health, {"status": "ok", "timestamp": dt.datetime.now(L.UTC).strftime("%Y-%m-%dT%H:%M:%S")})
        return (200, {"balance": bal})
    monkeypatch.setattr(L, "rest", rest)
    async def scan(wss, key, secs, done=None): return []
    monkeypatch.setattr(L, "scan_contracts", scan); monkeypatch.setattr(L, "pick_contract", lambda f, l, d: {"id": 1} if contracts else None)
    monkeypatch.setattr(L, "sys_state", lambda: {"ac_power": ac, "battery_pct": 80, "disk_gb": 50, "mem_pct": 40})
    sent = []; monkeypatch.setattr(L, "discord_notify", lambda text, out_dir=None, kind=None: sent.append(text) or True)
    return sent

def test_v151_preflight_ok_is_quiet(monkeypatch, tmp_path):
    sent = _pf_env(monkeypatch); now = dt.datetime(2026, 12, 15, 9, 45, tzinfo=L.JST)
    assert L.run_preflight("real", "k", str(tmp_path), str(tmp_path), _Log(), now, {}) == [] and not sent
    assert L.heartbeat_age_min(str(tmp_path))[0] is not None and (tmp_path / "preflight_log.csv").exists()

def test_v151_preflight_detects_problems(monkeypatch, tmp_path):
    sent = _pf_env(monkeypatch, bal=1000, net="DNS が遅い", contracts=False, ac=False); now = dt.datetime(2026, 12, 15, 23, 50, tzinfo=L.JST)
    legs = L.preflight_legs(now, "real", {}); assert legs   # 00:00 USDJPY(火曜の朝 = 月曜 NY の下げ日だけ買う脚も、点検は前もって行う)
    p = L.run_preflight("real", "k", str(tmp_path), str(tmp_path), _Log(), now, {})
    assert any("通信" in x for x in p) and any("残高" in x for x in p) and any("電源" in x for x in p) and len(sent) == 1
    if any(l.get("kind") == "23H" for l in legs): assert any("商品" in x for x in p)

def test_v151_preflight_health_fail(monkeypatch, tmp_path):
    sent = _pf_env(monkeypatch, health=503); now = dt.datetime(2026, 12, 15, 9, 45, tzinfo=L.JST)
    p = L.run_preflight("real", "k", str(tmp_path), str(tmp_path), _Log(), now, {}); assert any("稼働確認" in x for x in p) and sent

def test_v151_standby_watches_primary(monkeypatch, tmp_path):
    sent = _pf_env(monkeypatch); now = dt.datetime(2026, 12, 15, 12, 0, tzinfo=L.JST)   # 発注の無い時刻
    p = L.run_preflight("real", "k", str(tmp_path / "standby"), str(tmp_path), _Log(), now, {"role": "standby"})
    assert any("生きている印" in x for x in p) and sent
    L.write_heartbeat(str(tmp_path), "entries"); sent.clear()
    assert L.run_preflight("real", "k", str(tmp_path / "standby"), str(tmp_path), _Log(), now, {"role": "standby"}) == [] and not sent
    old = (dt.datetime.now(L.UTC) - dt.timedelta(minutes=90)).strftime("%Y-%m-%dT%H:%M:%SZ")
    L.json.dump({"host": "pc", "t": old, "version": "1.51", "what": "x"}, open(L.heartbeat_path(str(tmp_path)), "w"))
    assert any("途絶え" in x for x in L.run_preflight("real", "k", str(tmp_path / "standby"), str(tmp_path), _Log(), now, {"role": "standby"}))

def test_v151_standby_never_orders(monkeypatch, tmp_path):
    monkeypatch.setattr(L, "load_config", lambda: {"role": "standby", "live_real": True})
    monkeypatch.setenv("THEOPTION_API_KEY_REAL", "k")
    called = []
    monkeypatch.setattr(L, "run_entries", lambda *a, **k: called.append("e") or 0); monkeypatch.setattr(L, "run_settle", lambda *a, **k: called.append("s") or 0)
    monkeypatch.setattr(L.sys, "argv", ["to_live.py", "--out", str(tmp_path)])
    assert L.main() == 0 and not called and (tmp_path / "standby").is_dir()
    monkeypatch.setattr(L.sys, "argv", ["to_live.py", "--settle", "--out", str(tmp_path)])
    assert L.main() == 0 and not called

def test_v151_notify_fail_primary_only(monkeypatch, tmp_path):
    sent = []; monkeypatch.setattr(L, "discord_notify", lambda text, out_dir=None, kind=None: sent.append(text) or True)
    monkeypatch.setattr(L, "load_config", lambda: {"role": "standby"}); L.notify_fail(str(tmp_path), "k", "x"); assert not sent
    monkeypatch.setattr(L, "load_config", lambda: {}); L.notify_fail(str(tmp_path), "k", "x"); assert sent


# ---- v1.52: 二重の発注の防止 ----
def _hb(tmp_path, host, mins):
    t = (dt.datetime.now(L.UTC) - dt.timedelta(minutes=mins)).strftime("%Y-%m-%dT%H:%M:%SZ")
    L.os.makedirs(L.os.path.dirname(L.heartbeat_path(str(tmp_path))), exist_ok=True)
    L.json.dump({"host": host, "t": t, "version": "1.52", "what": "x"}, open(L.heartbeat_path(str(tmp_path)), "w"))

def test_v152_other_primary_active(tmp_path):
    assert L.other_primary_active(str(tmp_path)) is None                      # 印が無い
    _hb(tmp_path, L.host_name(), 1); assert L.other_primary_active(str(tmp_path)) is None   # 自分の印
    _hb(tmp_path, "other-pc", 10); o = L.other_primary_active(str(tmp_path)); assert o and o[0] == "other-pc"
    _hb(tmp_path, "other-pc", 60); assert L.other_primary_active(str(tmp_path)) is None     # 古い印(もう 1 台は止まっている)

def test_v152_dup_guard_blocks_orders(monkeypatch, tmp_path):
    monkeypatch.setattr(L, "load_config", lambda: {"live_real": True}); monkeypatch.setenv("THEOPTION_API_KEY_REAL", "k")
    called = []; sent = []
    monkeypatch.setattr(L, "run_entries", lambda *a, **k: called.append("e") or 0); monkeypatch.setattr(L, "run_settle", lambda *a, **k: called.append("s") or 0)
    monkeypatch.setattr(L, "discord_notify", lambda text, out_dir=None, kind=None: sent.append(text) or True)
    monkeypatch.setattr(L, "legs_for_slot", lambda now, **k: [dict(L.MENU[0], _day=now.date())])
    monkeypatch.setattr(L, "key_matches_account", lambda acc, k: True); monkeypatch.setattr(L, "keep_awake", lambda: None); monkeypatch.setattr(L, "start_net_diag", lambda acc, log: None)
    monkeypatch.setattr(L.sys, "argv", ["to_live.py", "--out", str(tmp_path)])
    _hb(tmp_path, "other-pc", 5)
    assert L.main() == 4 and not called and len(sent) == 1 and "2 台" in sent[0]
    age, hb = L.heartbeat_age_min(str(tmp_path)); assert hb["host"] == "other-pc"          # 発注しなかった時は印を書き換えない
    _hb(tmp_path, "other-pc", 90); L.main(); assert called == ["e"]                          # 古い印なら発注へ進む

def test_v152_claim(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(L, "load_config", lambda: {}); monkeypatch.setattr(L, "save_config", lambda c: None); monkeypatch.setattr(L.sys, "argv", ["to_live.py", "--claim", "--out", str(tmp_path)])   # 設定のファイルを本当には書かない
    _hb(tmp_path, "other-pc", 5); assert L.main() == 0
    assert "WARNING" in capsys.readouterr().out and L.heartbeat_age_min(str(tmp_path))[1]["host"] == L.host_name()
    monkeypatch.setattr(L, "load_config", lambda: {"role": "standby"}); _hb(tmp_path, "other-pc", 5); assert L.main() == 0
    assert L.heartbeat_age_min(str(tmp_path))[1]["host"] == "other-pc"                       # 予備は印を書き換えない


# ---- v1.54: 30 万円版 ----
def test_v154_scale_and_dd_migration(tmp_path, monkeypatch):
    monkeypatch.setattr(L, "STAKE_SCALE", 1.34); monkeypatch.setattr(L, "MON_MULT", 0.28125); monkeypatch.setattr(L, "NK_MULT", 1.25); monkeypatch.setattr(L, "UJG_MULT", 1.25)
    monkeypatch.setattr(L, "GRP_MULT", {"EURGBP_N6L": 0.5, "EURAUD_08": 1.5, "AUDJPY_02": 1.5}); monkeypatch.setattr(L, "DD_RULE", True)
    by = {l["id"]: L.base_stake(l) for l in L.MENU + L.ME_LEGS + L.MP_LEGS}
    assert (by["USDJPY_NK"], by["USDJPY_00"], by["AUDJPY_02"], by["EURAUD_08"], by["EURUSD_MP"]) == (11700, 16800, 9600, 20100, 26800)
    out = str(tmp_path); os.makedirs(os.path.dirname(L.dd_path(out)), exist_ok=True)
    key = L.dd_key("EURAUD|FE|23H|HIGHLOW|LOW", "2026-12-15T21:00:00.000Z")
    json.dump({"ver": 2, "cum": -180000.0, "peak": 0.0, "half": False, "mults": {key: 1.0}, "seen": ["1", "2"]}, open(L.dd_path(out), "w"))
    st = L.dd_load(out); k = 1.34 / 2.23
    assert st["ver"] == 3 and abs(st["cum"] - (-180000 * k)) < 1 and st["half"] is False and st["seen"] == ["1", "2"] and abs(st["mults"][key] - 1 / k) < 1e-9
    class Lg:
        def write(self, *a): pass
        def say(self, *a): pass
    # 2.23 の額で買ってあった取引(33,400 円の負け)は 0.6 倍に直して数える。新しい額の取引はそのまま
    rows = [{"trade_action_id": 9, "status": "Closed", "start_time": "2026-12-14T23:00:35", "amount": 33400, "income": 0, "contract": "EURAUD|FE|23H|HIGHLOW|LOW", "expiration_time": "2026-12-15T21:00:00.000Z"},
            {"trade_action_id": 10, "status": "Closed", "start_time": "2026-12-15T15:00:05", "amount": 16800, "income": 0, "contract": "USDJPY|FE|23H|HIGHLOW|HIGH", "expiration_time": "2026-12-15T21:00:00.000Z"}]
    st2 = L.dd_update(out, rows, Lg())
    assert abs(st2["cum"] - (-180000 * k - 33400 * k - 16800)) < 1 and st2["half"] is False and L.dd_load(out)["ver"] == 3
    st2 = L.dd_update(out, [{"trade_action_id": 11, "status": "Closed", "start_time": "2026-12-16T15:00:05", "amount": 20000, "income": 0, "contract": "X", "expiration_time": "2026-12-16T21:00:00.000Z"}], Lg())
    assert st2["half"] is True and L.dd_mult(out) == 0.5   # 163,200 を超えたら半分


# ---- v1.55: 本番の切り替えを 1 か所の操作に(新しい宣言が勝つ) ----
def test_v155_claim_and_demote(monkeypatch, tmp_path):
    saved = []; cfg = {"live_real": True, "role": "primary"}
    monkeypatch.setattr(L, "load_config", lambda: dict(cfg)); monkeypatch.setattr(L, "save_config", lambda c: saved.append(dict(c)))
    monkeypatch.setattr(L, "discord_notify", lambda *a, **k: True)
    # 宣言: 時刻を設定と印に残す
    monkeypatch.setattr(L.sys, "argv", ["to_live.py", "--claim", "--out", str(tmp_path)]); assert L.main() == 0
    hb = L.heartbeat_age_min(str(tmp_path))[1]; assert hb["host"] == L.host_name() and hb["claim_t"] and saved[-1]["claim_t"] == hb["claim_t"]
    # もう 1 台が後から宣言した印が届いた → この機械は予備に下がり、発注しない
    later = (dt.datetime.now(L.UTC) + dt.timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    L.json.dump({"host": "cloud", "t": later, "version": "1.55", "what": "claim", "claim_t": later}, open(L.heartbeat_path(str(tmp_path)), "w"))
    cfg["claim_t"] = hb["claim_t"]; called = []
    monkeypatch.setattr(L, "run_entries", lambda *a, **k: called.append("e") or 0); monkeypatch.setattr(L, "legs_for_slot", lambda now, **k: [dict(L.MENU[0], _day=now.date())])
    monkeypatch.setenv("THEOPTION_API_KEY_REAL", "k"); monkeypatch.setattr(L, "key_matches_account", lambda acc, k: True)
    monkeypatch.setattr(L.sys, "argv", ["to_live.py", "--out", str(tmp_path)]); assert L.main() == 0
    assert not called and saved[-1]["role"] == "standby" and L.heartbeat_age_min(str(tmp_path))[1]["host"] == "cloud"   # 相手の印は消さない
    # 宣言の無い古い印(v1.54 までの機械)では下がらない(従来の二重の発注の防止で止まる)
    assert L.claimed_by_other(str(tmp_path), "9999") is None and L.claimed_by_other(str(tmp_path), "") is not None

def test_v155_write_heartbeat_keeps_newer_claim(monkeypatch, tmp_path):
    monkeypatch.setattr(L, "load_config", lambda: {"claim_t": ""})
    L.os.makedirs(L.os.path.dirname(L.heartbeat_path(str(tmp_path))), exist_ok=True)
    L.json.dump({"host": "cloud", "t": "2026-12-17T12:00:00Z", "claim_t": "2026-12-17T12:00:00Z"}, open(L.heartbeat_path(str(tmp_path)), "w"))
    L.write_heartbeat(str(tmp_path), "envcheck"); assert L.heartbeat_age_min(str(tmp_path))[1]["host"] == "cloud"
    monkeypatch.setattr(L, "load_config", lambda: {"claim_t": "2026-12-17T13:00:00Z"})
    L.write_heartbeat(str(tmp_path), "envcheck"); assert L.heartbeat_age_min(str(tmp_path))[1]["host"] == L.host_name()


# ---- v1.57: 予備の機械でお試し口座の脚だけを動かす ----
def test_v157_demo_on_standby(monkeypatch, tmp_path):
    cfg = {"role": "standby", "live_real": True, "demo_on_standby": True}
    monkeypatch.setattr(L, "load_config", lambda: dict(cfg)); monkeypatch.setenv("THEOPTION_API_KEY_REAL", "k"); monkeypatch.setenv("THEOPTION_API_KEY", "d")
    monkeypatch.setattr(L, "key_matches_account", lambda acc, k: True); monkeypatch.setattr(L, "keep_awake", lambda: None)
    monkeypatch.setattr(L, "start_net_diag", lambda acc, log: None); monkeypatch.setattr(L, "wait_network", lambda acc, log: True)
    calls = []
    monkeypatch.setattr(L, "run_entries", lambda acc, k, out, log, now, only_ids=None: calls.append(("e", acc, k, sorted(only_ids), os.path.basename(out))) or 0)
    monkeypatch.setattr(L, "run_settle", lambda acc, k, out, log: calls.append(("s", acc, k, os.path.basename(out))) or 0)
    monkeypatch.setattr(L, "run_demo_extra", lambda out, log, now: calls.append(("x", os.path.basename(out)))); monkeypatch.setattr(L, "run_shadow", lambda *a, **k: calls.append(("shadow",)))
    real_leg = dict(id="USDJPY_00", pair="USDJPY"); demo_leg = dict(id="EURJPY_N6", pair="EURJPY")
    monkeypatch.setattr(L, "DEMO_LEGS_FORCED", ("EURJPY_N6",)); monkeypatch.setattr(L, "DEMO_EXTRA", True); monkeypatch.setattr(L, "SHADOW_DEMO", True)
    monkeypatch.setattr(L, "legs_for_slot", lambda now: [real_leg, demo_leg])
    monkeypatch.setattr(L.sys, "argv", ["to_live.py", "--out", str(tmp_path)])
    assert L.main() == 0 and calls == [("e", "demo", "d", ["EURJPY_N6"], "standby"), ("x", "standby")]   # 実口座の脚は捨てる・写しは動かない・記録は standby/
    assert not os.path.exists(L.heartbeat_path(str(tmp_path)))   # 予備は本番の生きている印を書かない
    calls.clear(); monkeypatch.setattr(L, "legs_for_slot", lambda now: [real_leg])
    assert L.main() == 0 and calls == [("e", "demo", "d", [], "standby"), ("x", "standby")]                 # 実口座の脚だけの時刻でも実口座には触らない
    calls.clear(); monkeypatch.setattr(L.sys, "argv", ["to_live.py", "--settle", "--out", str(tmp_path)])
    assert L.main() == 0 and calls == [("s", "demo", "d", "standby")]
    # 本番がお試しを動かしている(印に demo = true)なら、予備は動かさない
    os.makedirs(tmp_path / "_diag", exist_ok=True); L.json.dump({"host": "cloud", "t": "2026-12-16T00:00:00Z", "demo": True}, open(L.heartbeat_path(str(tmp_path)), "w"))
    calls.clear(); monkeypatch.setattr(L.sys, "argv", ["to_live.py", "--out", str(tmp_path)]); assert L.main() == 0 and not calls
    os.remove(L.heartbeat_path(str(tmp_path)))
    # 設定が無い・お試し用のキーが無い時は今までどおり何もしない
    cfg["demo_on_standby"] = False; assert L.main() == 0 and not calls
    cfg["demo_on_standby"] = True; monkeypatch.delenv("THEOPTION_API_KEY"); assert L.main() == 0 and not calls

def test_v157_demo_here_flag(monkeypatch, tmp_path):
    saved = []; monkeypatch.setattr(L, "load_config", lambda: {"role": "standby"}); monkeypatch.setattr(L, "save_config", lambda c: saved.append(c))
    monkeypatch.setattr(L.sys, "argv", ["to_live.py", "--demo-here", "on", "--out", str(tmp_path)]); assert L.main() == 0 and saved[-1] == {"role": "standby", "demo_on_standby": True}
    monkeypatch.setattr(L.sys, "argv", ["to_live.py", "--demo-here", "off", "--out", str(tmp_path)]); assert L.main() == 0 and saved[-1]["demo_on_standby"] is False


# ---- v1.59: 15M の一時的な拒否は定刻 +30 秒まで再試行 ----
def test_v159_fast_retry_until_plus_30s(monkeypatch):
    """12/18 の仲値: 5 本中 3 本が 213 を 3 回で不成立(追補331)。遅れて通る場合は約定させ、一時的でない拒否はすぐ打ち切る。"""
    clock = {"t": 5000.0}; sends = []; n = {}
    monkeypatch.setattr(L.time, "time", lambda: clock["t"]); monkeypatch.setattr(L.time, "sleep", lambda s: clock.__setitem__("t", clock["t"] + s)); monkeypatch.setattr(L, "sleep_until", lambda t: None)
    def fake_rest(base, path, key, body=None, timeout=15):
        if path == "/wallet/balance": return 200, {"status": "success", "data": {"balance": 300000}}
        if path == "/trading/buy":
            p = body["contract"][:6]; n[p] = n.get(p, 0) + 1; sends.append((p, clock["t"])); clock["t"] += 0.9
            if p == "USDJPY" and clock["t"] - 5000.0 < 20: return 200, {"status": "fail", "data": None, "errors": [{"errorCode": 213, "description": "rate shifted"}]}   # 発注の開始から 20 秒(定刻 +12 秒)まで拒否
            if p == "EURJPY": return 200, {"status": "fail", "data": None, "errors": [{"errorCode": 101, "description": "insufficient"}]}                              # 一時的でない拒否
            return 200, {"status": "success", "data": {"trade": 9, "order_properties": {"strike": 1.5}}}
        return 200, {"status": "success", "data": {"isActive": True}}
    monkeypatch.setattr(L, "rest", fake_rest)
    async def fake_scan(wss, key, secs, done=None):
        return [upd(f"{p}|FE|15M|HIGHLOW|LOW", "2026-11-20T01:05:00.000Z", "1.85", status="Unknown") for p in ("USDJPY", "EURJPY", "GBPJPY", "CHFJPY", "CADJPY")]
    monkeypatch.setattr(L, "scan_contracts", fake_scan)
    with tempfile.TemporaryDirectory() as tmp:
        assert L.run_entries("demo", DEMO, tmp, L.Log(os.path.join(tmp, "l.jsonl")), dt.datetime(2026, 11, 20, 9, 54, tzinfo=L.JST)) == 0
        assert n["EURJPY"] == 2 and n["GBPJPY"] == n["CHFJPY"] == n["CADJPY"] == 1          # 一時的でない拒否は 2 巡目で打ち切り(1 巡目は全脚を 1 回ずつ)
        assert n["USDJPY"] > L.FAST_MAX_ATTEMPTS and 19.0 <= sends[-1][1] - 5000.0 <= 24.0   # 3 回で打ち切らず、通るようになった時点(約 20 秒後)で約定して終わる
        rows = open(os.path.join(tmp, "live_entries_demo.csv"), encoding="utf-8").read().splitlines()
        assert sum(",7000,9,1.5," in r for r in rows) == 4 and sum("buy 拒否 [101]" in r for r in rows) == 1 and any(r.startswith("2026-11-20,USDJPY_NK") and ",7000,9," in r for r in rows)

def test_v161_night_eurjpy_gbpjpy_half(monkeypatch):
    """v1.61(追補350): 夜の円の戻りを EURJPY・GBPJPY にも。USDJPY の半額、00:00・02:00・05:00、直前 4 時間にその通貨が下げた日だけ。強弱(下げの主因)は付けない。"""
    src = open(L.__file__, encoding="utf-8").read(); real_menu = [eval("dict(" + ln.strip()[5:].split("),")[0] + ")") for ln in src.splitlines() if ln.startswith(' dict(id="EURJPY_0') or ln.startswith(' dict(id="GBPJPY_0')]
    assert L.VERSION == "1.65" and sorted(l["id"] for l in real_menu) == sorted(L.XJ_IDS) == ["EURJPY_00", "EURJPY_02", "EURJPY_05", "GBPJPY_00", "GBPJPY_02", "GBPJPY_05"]
    uj = next(l for l in L.MENU if l["id"] == "USDJPY_02")
    for l in real_menu: assert (l["sel"], l["judge"], l["wds"], l["kind"], l["next"], l["stake"] * 2) == ("HIGH", "06:00", [1, 2, 3, 4], "23H", False, uj["stake"]) and l["entry"] == l["id"][-2:] + ":00" and l["pair"] == l["id"][:6]
    assert '\nPREP_LEGS = {"USDJPY_05", "EURJPY_05", "GBPJPY_05"}; PREP_SECS = 45' in src and L.XJ_LEGS == set(L.XJ_IDS) and not (L.XJ_LEGS & L.UJ_LEGS) and L.NY_COND_LEGS == L.UJ_LEGS | L.XJ_LEGS
    assert not ({l["id"] for l in L.DEMO_LEGS} & {i + "D" for i in L.XJ_IDS} - {"EURJPY_02D"})   # v1.60 のお試しの 5 本は外した(EURJPY_02D は前からある)
    monkeypatch.setattr(L, "MENU", L.MENU + real_menu); monkeypatch.setattr(L, "UJG_MULT", 1.25); monkeypatch.setattr(L, "STAKE_SCALE", 1.34)
    assert L.base_stake(real_menu[0]) == 8400 and L.base_stake(uj) == 16800 and all(L.account_for_leg(l, "real", {}) == "real" for l in real_menu)   # 5,000 × 1.34 × 1.25 = 8,375 → 8,400 円(USDJPY 16,800 円の半分)
    J = L.JST; ids = lambda t: sorted(l["id"] for l in L.legs_for_slot(t))
    assert ids(dt.datetime(2026, 12, 21, 23, 58, tzinfo=J)) == ["EURJPY_00", "GBPJPY_00", "USDJPY_00"] and ids(dt.datetime(2026, 12, 22, 4, 58, tzinfo=J)) == ["EURJPY_05", "GBPJPY_05", "USDJPY_05"]
    assert {"EURJPY_02", "GBPJPY_02", "USDJPY_02", "AUDJPY_02"} <= set(ids(dt.datetime(2026, 12, 22, 1, 58, tzinfo=J))) and not (set(ids(dt.datetime(2026, 12, 20, 23, 58, tzinfo=J))) & L.XJ_LEGS)   # 月曜の 00:00 は無し
    monkeypatch.setattr(L, "sleep_until", lambda t: None); monkeypatch.setattr(L.time, "sleep", lambda s: None)
    H = lambda h, o, c: (dt.datetime(2026, 12, 21, h), o, c); drv = []
    monkeypatch.setattr(L, "record_uj_driver", lambda *a, **k: drv.append(1) or {"error": "x"})
    def run(now, leg_id, bars, payout_ok=True):
        bought = []; pair = leg_id[:6]
        def fake_rest(base, path, key, body=None, timeout=15):
            if path == "/wallet/balance": return 200, {"status": "success", "data": {"balance": 650000}}
            if path == "/trading/buy": bought.append((body["amount"], body.get("name") or body.get("contract") or "")); return 200, {"status": "success", "data": {"trade": 6, "order_properties": {"strike": 180.1}}}
            return 200, {"status": "success", "data": {"isActive": True}}
        monkeypatch.setattr(L, "rest", fake_rest)
        async def fake_scan(wss, key, secs, done=None): return [upd(f"{pair}|FE|23H|HIGHLOW|HIGH", "2026-12-21T21:00:00.000Z")] if payout_ok else []
        monkeypatch.setattr(L, "scan_contracts", fake_scan); monkeypatch.setattr(L, "fetch_hourly", lambda p, timeout=12: bars)
        with tempfile.TemporaryDirectory() as tmp:
            assert L.run_entries("demo", DEMO, tmp, L.Log(os.path.join(tmp, "l.jsonl")), now, only_ids={leg_id}) == 0
            rows = open(os.path.join(tmp, "live_entries_demo.csv"), encoding="utf-8").read().splitlines()[1:] if os.path.exists(os.path.join(tmp, "live_entries_demo.csv")) else []
            return [b[0] for b in bought], sorted(f for f in os.listdir(tmp) if f.endswith("_ny_log.csv")), rows
    t00 = dt.datetime(2026, 12, 21, 23, 58, tzinfo=J); t05 = dt.datetime(2026, 12, 22, 4, 58, tzinfo=J)
    b, f, rows = run(t00, "EURJPY_00", [H(11, 181.50, 181.4), H(15, 181.20, 181.2)]); assert b == [8400] and f == ["eurjpy00_ny_log.csv"] and drv == []   # 下げた日 → 半額で買う。下げの主因は読まない
    b, f, rows = run(t00, "GBPJPY_00", [H(11, 206.00, 206.1), H(15, 206.20, 206.2)]); assert b == [] and f == ["gbpjpy00_ny_log.csv"] and "下げていない" in rows[0]   # 上げた日 → 見送り
    b, f, rows = run(t05, "GBPJPY_05", [H(16, 206.50, 206.4), H(19, 206.30, 206.25)]); assert b == [8400] and f == ["gbpjpy05_ny_log.csv"]            # 05:00 は先読み(PREP_LEGS)でも同じ
    b, f, rows = run(t00, "EURJPY_00", []); assert b == [] and "下げていない(または取得失敗)" in rows[0]   # 価格が取れない日 → 見送り
    b, f, rows = run(t00, "EURJPY_00", [H(11, 181.50, 181.4), H(15, 181.20, 181.2)], payout_ok=False); assert b == []   # 契約が無ければ買わない

def test_v162_50man_from_new_year(monkeypatch, tmp_path):
    """v1.62(追補365): 2027-01-02 12:00 JST を過ぎた起動から 50 万円版(2.23、線 272,000 / 136,000)。それまでは 30 万円版のまま。落ち込みの累計は 2.23 / 1.34 倍で引き継ぐ。
    v1.65 で切り替えは取りやめた(V50_ON = False)。ここは、V50_ON を True にした時の仕組みが壊れていないことの検査として残す。"""
    src = open(L.__file__, encoding="utf-8").read(); J = L.JST
    assert L.VERSION == "1.65" and "\nSTAKE_SCALE = 1.34\n" in src and '\nV50_ON = False; V50_FROM = "2027-01-02T12:00:00+09:00"; V50_SCALE = 2.23; V50_HALF_AT = 272000; V50_RESTORE_AT = 136000; V50_DD_VER = 4; V30_SCALE = 1.34; V30_DD_VER = 3\n' in src
    assert "    apply_schedule()   # v1.62" in src.split("def main(argv=None):")[1][:2500]
    for k, v in (("V50_ON", True), ("NK_HOLD", False), ("NK_SCALE", None), ("STAKE_SCALE", 1.34), ("DD_HALF_AT", 163200), ("DD_RESTORE_AT", 81600), ("DD_STATE_VER", 3), ("NK_MULT", 1.25), ("UJG_MULT", 1.25), ("MON_MULT", 0.28125), ("DD_RULE", True)): monkeypatch.setattr(L, k, v)
    uj = next(l for l in L.MENU if l["id"] == "USDJPY_02"); nk = next(l for l in L.MENU if l["id"] == "USDJPY_NK")
    assert L.apply_schedule(dt.datetime(2026, 12, 31, 23, 58, tzinfo=J)) is False and L.apply_schedule(dt.datetime(2027, 1, 2, 11, 59, tzinfo=J)) is False
    assert (L.STAKE_SCALE, L.DD_HALF_AT, L.DD_STATE_VER, L.base_stake(uj), L.base_stake(nk)) == (1.34, 163200, 3, 16800, 11700)          # 年内は 30 万円版のまま
    out = str(tmp_path); os.makedirs(os.path.join(out, "_diag"))
    json.dump({"ver": 3, "cum": -86380.0, "peak": 0.0, "half": False, "mults": {"X@2027-01-01T21:00": 1.0, "Y@2027-01-01T21:00": 0.5}, "seen": ["1", "2"]}, open(L.dd_path(out), "w", encoding="utf-8"))
    assert L.dd_load(out)["cum"] == -86380.0                                                                                                   # 切り替え前は換算しない
    assert L.apply_schedule(dt.datetime(2027, 1, 4, 23, 58, tzinfo=J)) is True
    assert (L.STAKE_SCALE, L.DD_HALF_AT, L.DD_RESTORE_AT, L.DD_STATE_VER, L.base_stake(uj), L.base_stake(nk)) == (2.23, 272000, 136000, 4, 27900, 19500)   # 50 万円版の額(v1.49 と同じ)
    st = L.dd_load(out); k = 2.23 / 1.34
    assert st["ver"] == 4 and abs(st["cum"] - (-86380.0 * k)) < 0.01 and st["half"] is False and st["seen"] == ["1", "2"] and abs(st["mults"]["X@2027-01-01T21:00"] - 1 / k) < 1e-9 and abs(st["mults"]["Y@2027-01-01T21:00"] - 0.5 / k) < 1e-9
    json.dump({"ver": 3, "cum": -170000.0, "peak": 0.0, "half": True, "mults": {}, "seen": []}, open(L.dd_path(out), "w", encoding="utf-8"))
    st = L.dd_load(out); assert st["half"] is True and abs(st["cum"] + 170000.0 * k) < 0.01                                                    # 半分の状態も引き継ぐ(282,900 > 272,000)
    L.dd_save(out, st); assert L.dd_load(out)["cum"] == st["cum"] and L.dd_mult(out) == 0.5                                                     # 2 回目は換算しない
    xj = dict(uj, id="EURJPY_02", pair="EURJPY", stake=5000); assert L.base_stake(xj) == 13900                                                 # 夜の EURJPY・GBPJPY は 5,000 × 2.23 × 1.25 = 13,938 → 13,900 円
    monkeypatch.setattr(L, "V50_ON", False); monkeypatch.setattr(L, "STAKE_SCALE", 1.34); assert L.apply_schedule(dt.datetime(2027, 2, 1, tzinfo=J)) is False and L.STAKE_SCALE == 1.34   # 止める時は V50_ON を False に


def test_v163_nakane_stays_at_30man(monkeypatch):
    """v1.63(追補387): 年始に 50 万円版へ切り替えた後も、仲値の脚だけは 30 万円版の額のまま。ほかの脚・落ち込みの線は v1.62 と同じ。"""
    src = open(L.__file__, encoding="utf-8").read(); J = L.JST
    assert "\nNK_HOLD = True; NK_SCALE = None\n" in src
    for k, v in (("V50_ON", True), ("NK_HOLD", True), ("NK_SCALE", None), ("STAKE_SCALE", 1.34), ("DD_HALF_AT", 163200), ("DD_RESTORE_AT", 81600), ("DD_STATE_VER", 3), ("NK_MULT", 1.25), ("UJG_MULT", 1.25), ("DEMO_V147", True)): monkeypatch.setattr(L, k, v)
    uj = next(l for l in L.MENU if l["id"] == "USDJPY_02"); nks = [l for l in L.MENU if l.get("gotobi")]; assert len(nks) == 5
    before = [L.base_stake(l) for l in nks]; assert before == [11700] * 5
    assert L.apply_schedule(dt.datetime(2027, 1, 2, 11, 59, tzinfo=J)) is False and L.NK_SCALE is None
    assert L.apply_schedule(dt.datetime(2027, 1, 5, 9, 53, tzinfo=J)) is True
    assert (L.STAKE_SCALE, L.NK_SCALE, L.DD_HALF_AT, L.DD_RESTORE_AT) == (2.23, 1.34, 272000, 136000)
    assert [L.base_stake(l) for l in nks] == before and L.base_stake(uj) == 27900                 # 仲値は据え置き、夜の脚は 50 万円版
    ea = next(l for l in L.MENU if l["id"] == "EURAUD_08"); assert L.base_stake(ea) == int(round(ea["stake"] * 2.23 * L.group_mult(ea) / 100) * 100) > 20100
    assert L.shadow_amount({"stake": 11700, "dd_mult": 1.0}, nks[0]) == 23300                       # お試し口座の写しは変わらない(11,700 × 2.67 ÷ 1.34)
    assert L.shadow_amount({"stake": 27900, "dd_mult": 1.0}, uj) == 33400 and L.shadow_amount({"stake": 27900, "dd_mult": 1.0}) == 33400
    monkeypatch.setattr(L, "NK_HOLD", False); assert L.apply_schedule(dt.datetime(2027, 1, 5, 9, 53, tzinfo=J)) is True and L.NK_SCALE is None and L.base_stake(nks[0]) == 19500   # 戻す時


# ---- v1.64: 同じ回が 2 つ起動した時に、発注するのを 1 つだけにする ----
def _v164_env(monkeypatch, now):
    """水曜 00:00 の USDJPY(直前 4 時間に下げた日)を、偽の業者で買う準備。"""
    buys = []; ctl = {"health": 200, "balance": 900000}
    def fake_rest(base, path, key, body=None, timeout=15):
        if path == "/trading/health": return ctl["health"], {"status": "success" if ctl["health"] == 200 else "fail", "data": {"isActive": True}}
        if path == "/wallet/balance": return 200, {"status": "success", "data": {"balance": ctl["balance"]}}
        if path == "/trading/buy": buys.append(body["contract"]); return 200, {"status": "success", "data": {"trade": 100 + len(buys), "order_properties": {"strike": 160.1}}}
        return 200, {"status": "success", "data": {}}
    async def fake_scan(wss, key, secs, done=None): return [upd("USDJPY|FE|23H|HIGHLOW|HIGH", (now + dt.timedelta(days=1)).strftime("%Y-%m-%dT21:00:00.000Z") if now.hour < 6 else now.strftime("%Y-%m-%dT21:00:00.000Z"))]
    monkeypatch.setattr(L, "rest", fake_rest); monkeypatch.setattr(L, "scan_contracts", fake_scan); monkeypatch.setattr(L.time, "sleep", lambda s: None); monkeypatch.setattr(L, "notify_fail", lambda *a, **k: None)
    u = now.astimezone(dt.timezone.utc); H = lambda h, o, c: (dt.datetime(u.year, u.month, u.day, h), o, c)
    monkeypatch.setattr(L, "fetch_hourly", lambda p, timeout=12: [H(11, 160.9, 160.8), H(15, 160.2, 160.1)]); monkeypatch.setattr(L, "record_uj_driver", lambda *a, **k: {"error": "x"})
    return buys, ctl

def test_v164_two_starts_of_one_slot_buy_once(monkeypatch, tmp_path):
    """火曜 23:58 はタスクが 2 つある。1 つ目が定刻を待つ間に 2 つ目が起動しても、発注は 1 回だけ。"""
    now = dt.datetime(2027, 1, 5, 23, 58, 2, tzinfo=L.JST); buys, _ = _v164_env(monkeypatch, now); out = str(tmp_path / "a"); os.makedirs(out); second = []
    def wait_and_start_second(t):   # 1 つ目が定刻を待っている間に、2 つ目の起動が動く
        if not second: second.append("started"); second[0] = L.run_entries("real", REAL, out, L.Log(os.path.join(out, "second.jsonl")), now)
    monkeypatch.setattr(L, "sleep_until", wait_and_start_second)
    assert L.run_entries("real", REAL, out, L.Log(os.path.join(out, "first.jsonl")), now) == 0
    assert second == [L.RC_DUP] and buys == ["USDJPY|FE|23H|HIGHLOW|HIGH"]
    rows = open(os.path.join(out, "live_entries_real.csv"), encoding="utf-8").read().splitlines()[1:]; assert len(rows) == 1 and rows[0].startswith("2027-01-06,USDJPY_00,USDJPY,HIGH,1.95,")
    st = json.load(open(os.path.join(out, "_diag", "live_state.json"), encoding="utf-8")); assert st["2027-01-06"]["USDJPY_00"]["stake"] > 0
    log2 = open(os.path.join(out, "second.jsonl"), encoding="utf-8").read(); assert '"dup_run": "real_2027-01-06_0000"' in log2 and '"scan"' not in log2 and '"buy"' not in log2
    assert L.run_entries("real", REAL, out, L.Log(os.path.join(out, "third.jsonl")), now) == 0 and len(buys) == 1   # 終わった後に起動しても買わない(状態に残っている)
    # 守りを切ると 2 回買う = この検査が 2 重の発注を本当に再現している
    monkeypatch.setattr(L, "SLOT_GUARD", False); buys.clear(); second.clear(); out = str(tmp_path / "b"); os.makedirs(out)
    assert L.run_entries("real", REAL, out, L.Log(os.path.join(out, "first.jsonl")), now) == 0 and second == [0] and len(buys) == 2

def test_v164_slot_is_taken_only_when_ready_to_order(monkeypatch, tmp_path):
    """稼働の確認・残高の確認に失敗した起動は印を取らない(もう 1 つの起動が発注できる)。口座・定刻が違えば別の印。印を作れない時は従来どおり進む。"""
    now = dt.datetime(2027, 1, 5, 23, 58, 2, tzinfo=L.JST); buys, ctl = _v164_env(monkeypatch, now); monkeypatch.setattr(L, "sleep_until", lambda t: None)
    out = str(tmp_path / "a"); os.makedirs(out); locks = os.path.join(out, "_diag", "locks"); run = lambda acc="real", key=REAL, t=now, o=out: L.run_entries(acc, key, o, L.Log(os.path.join(o, "l.jsonl")), t)
    ctl["health"] = 503; assert run() == 1 and not buys and not os.path.exists(locks)
    ctl["health"] = 200; ctl["balance"] = 100; assert run() == 1 and not buys and not os.path.exists(locks)
    ctl["balance"] = 900000; assert run() == 0 and len(buys) == 1 and os.listdir(locks) == ["live_real_2027-01-06_0000.lock"]
    assert L.take_slot(out, "demo", [dict(id="x", _day=dt.date(2027, 1, 6), entry="00:00")], L.Log(os.path.join(out, "l.jsonl"))) is True    # 口座が違う
    assert L.take_slot(out, "real", [dict(id="x", _day=dt.date(2027, 1, 6), entry="02:00")], L.Log(os.path.join(out, "l.jsonl"))) is True    # 定刻が違う
    assert L.take_slot(out, "real", [dict(id="x", _day=dt.date(2027, 1, 13), entry="00:00")], L.Log(os.path.join(out, "l.jsonl"))) is True   # 日が違う
    assert L.take_slot(out, "real", [dict(id="x", _day=dt.date(2027, 1, 13), entry="00:00")], L.Log(os.path.join(out, "l.jsonl"))) is False
    out2 = str(tmp_path / "b"); os.makedirs(os.path.join(out2, "_diag")); open(os.path.join(out2, "_diag", "locks"), "w").close(); buys.clear()                 # 置き場所が作れない(同じ名前のファイルがある)
    assert run(o=out2) == 0 and len(buys) == 1 and "slot_lock dir" in open(os.path.join(out2, "l.jsonl"), encoding="utf-8").read()
    out3 = str(tmp_path / "c"); os.makedirs(out3); buys.clear(); real_open = os.open
    monkeypatch.setattr(L.os, "open", lambda p, *a, **k: (_ for _ in ()).throw(PermissionError(13, "denied")) if str(p).endswith(".lock") else real_open(p, *a, **k))
    assert run(o=out3) == 0 and len(buys) == 1 and "slot_lock PermissionError" in open(os.path.join(out3, "l.jsonl"), encoding="utf-8").read()

def test_v164_exactly_one_winner_under_contention(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    legs = [dict(id="USDJPY_00", _day=dt.date(2027, 1, 6), entry="00:00")]; log = L.Log(str(tmp_path / "l.jsonl"))
    with ThreadPoolExecutor(16) as ex: got = list(ex.map(lambda i: L.take_slot(str(tmp_path), "real", legs, log), range(64)))
    assert got.count(True) == 1 and got.count(False) == 63

def test_v164_main_leaves_demo_mirrors_to_the_other_start(monkeypatch, tmp_path):
    monkeypatch.setattr(L, "load_config", lambda: {"live_real": True}); monkeypatch.setenv("THEOPTION_API_KEY_REAL", "k"); monkeypatch.setenv("THEOPTION_API_KEY", "d")
    monkeypatch.setattr(L, "key_matches_account", lambda acc, k: True); monkeypatch.setattr(L, "keep_awake", lambda: None); monkeypatch.setattr(L, "start_net_diag", lambda acc, log: None)
    monkeypatch.setattr(L, "legs_for_slot", lambda now, **k: [dict(L.MENU[0], _day=now.date())]); monkeypatch.setattr(L, "DEMO_EXTRA", True); monkeypatch.setattr(L, "SHADOW_DEMO", True)
    calls = []; rc = {"v": 0}
    monkeypatch.setattr(L, "run_entries", lambda *a, **k: calls.append("e") or rc["v"]); monkeypatch.setattr(L, "run_demo_extra", lambda *a: calls.append("x")); monkeypatch.setattr(L, "run_shadow", lambda *a: calls.append("s"))
    monkeypatch.setattr(L.sys, "argv", ["to_live.py", "--out", str(tmp_path)])
    assert L.main() == 0 and calls == ["e", "x", "s"]
    calls.clear(); rc["v"] = L.RC_DUP; assert L.main() == 0 and calls == ["e"]        # 2 つ目: 発注もお試しの写しもしない。終了コードは正常
    calls.clear(); rc["v"] = 1; assert L.main() == 1 and calls == ["e", "x", "s"]     # 発注できなかった時の扱いは今までどおり

def test_v164_every_scheduled_start_sees_one_slot():
    """印の名前は最初の脚の定刻から作る。どのタスクの起動も 2 つの定刻をまたがないこと、2 つのタスクが重なるのは火曜の夜と火曜 00:58 だけであることを、2027 年の全部の日で確かめる。"""
    import to_probe as P
    wd = {"MON": 0, "TUE": 1, "WED": 2, "THU": 3, "FRI": 4, "SAT": 5, "SUN": 6}; tasks = [(n, d if d is None else wd[d], at) for n, d, at, m in P.EXTRA_TASKS if m == "live"]; twice = set(); d = dt.date(2027, 1, 1)
    while d.year == 2027:
        seen = {}
        for n, w, at in tasks:
            if w is not None and w != d.weekday(): continue
            legs = L.legs_for_slot(dt.datetime(d.year, d.month, d.day, int(at[:2]), int(at[3:]), 2, tzinfo=L.JST)); keys = {(l["_day"], l["entry"]) for l in legs}; assert len(keys) <= 1
            for k in keys: seen[k] = seen.get(k, 0) + 1
        twice |= {(d.weekday(), k[1]) for k, c in seen.items() if c > 1}; d += dt.timedelta(days=1)
    assert twice and twice <= {(1, "00:00"), (1, "01:00")}

# ---- v1.64: main() を、本番の脚の一覧と偽の業者で通す(点検で足した検査) ----
_PROD = {k: getattr(L, k) for k in ("MENU", "DEMO_LEGS_FORCED", "PREP_LEGS", "AJ_MULT_OTHER", "AJ_MULT_ERR")}; _LFS = L.legs_for_slot
_SLOTS = {"0000_two_tasks_on_tuesday": (2027, 1, 5, 23, 58), "0200": (2027, 1, 6, 1, 58), "0500_prepared": (2027, 1, 6, 4, 58), "0800": (2027, 1, 6, 7, 58), "0955_fixing": (2027, 1, 5, 9, 54),
          "0000_month_end": (2027, 11, 30, 23, 58), "0100_month_end": (2028, 2, 1, 0, 58), "0700_monday_demo": (2027, 1, 18, 6, 58), "2300_month_end_demo_and_real": (2027, 8, 31, 22, 58)}
def _v164_main(monkeypatch, out, t, starts, spx):
    """時刻 t の起動。starts = 2 なら、1 つ目が定刻を待つ間に 2 つ目が最初から最後まで動く。"""
    now = dt.datetime(*t, 2, tzinfo=L.JST); legs = _LFS(now); buys = []; rcs = []; second = []; out = str(out); os.makedirs(out, exist_ok=True)
    for k, v in _PROD.items(): monkeypatch.setattr(L, k, v)
    legs = _LFS(now); day = legs[0]["_day"]; e0 = L.jst(day, legs[0]["entry"]).astimezone(dt.timezone.utc).replace(tzinfo=None)
    monkeypatch.setattr(L, "legs_for_slot", lambda n, *a, **k: _LFS(now, *a, **k)); monkeypatch.setattr(L, "SHADOW_DEMO", False); monkeypatch.setattr(L, "load_config", lambda: {"live_real": True})
    monkeypatch.setenv("THEOPTION_API_KEY_REAL", REAL); monkeypatch.setenv("THEOPTION_API_KEY", DEMO); monkeypatch.setattr(L, "keep_awake", lambda: None); monkeypatch.setattr(L.time, "sleep", lambda s: None); monkeypatch.setattr(L, "notify_fail", lambda *a, **k: None)
    def fake_rest(base, path, key, body=None, timeout=15):
        if path == "/trading/buy": buys.append(("demo" if "demo" in base else "real", body["contract"], body["amount"])); return 200, {"status": "success", "data": {"trade": 100 + len(buys), "order_properties": {"strike": 1.1}}}
        return 200, {"status": "success", "data": {"isActive": True, "balance": 900000}}
    async def fake_scan(wss, key, secs, done=None): return [upd(f"{l['pair']}|FE|{l['kind']}|HIGHLOW|{s}", L.judge_utc(l, day).strftime("%Y-%m-%dT%H:%M:%S.000Z")) for l in legs for s in ("HIGH", "LOW")]
    lv = lambda p, h: 1.5 * (1 + (0.002 if p == "EURAUD" else -0.002) * min(1.0, max(0.0, (h + 4) / 4)))      # どの通貨も直前 4 時間に下げ、EURAUD だけ上げる
    monkeypatch.setattr(L, "rest", fake_rest); monkeypatch.setattr(L, "scan_contracts", fake_scan); monkeypatch.setattr(L, "fetch_hourly", lambda p, timeout=12: [(e0 + dt.timedelta(hours=h), lv(p, h), lv(p, h)) for h in range(-12, 1)])
    def wait(t_=None):      # 1 つ目が定刻か S&P500 を待つ → ここで 2 つ目が動く
        if starts == 2 and not second: second.append(1); rcs.append(L.main())
        return []
    monkeypatch.setattr(L, "fetch_spx_daily", lambda timeout=12: wait()); monkeypatch.setattr(L, "spx_mtd_state", lambda bars, ldn: {"up": spx > 0, "mtd_pct": spx}); monkeypatch.setattr(L.sys, "argv", ["to_live.py", "--out", out])
    monkeypatch.setattr(L, "sleep_until", wait); rcs.append(L.main()); files = {}
    for q, _, fs in os.walk(out):
        for f in fs:
            if f.endswith(".csv") or f == "live_state.json": files[os.path.relpath(os.path.join(q, f), out)] = open(os.path.join(q, f), encoding="utf-8").read()
    return {"buys": buys, "files": files, "rc": rcs, "want": sorted((L.account_for_leg(l, "real", {"live_real": True}), l["pair"], l["kind"]) for l in legs)}

def _v164_main_in(monkeypatch, out, t, spx):
    """v1.65 の検査用: 先に置いた状態のファイル(_diag)を残したまま、1 回だけ起動する。全体の倍率・配分・落ち込みの決まりは、呼ぶ側が入れた本番の数字のまま。"""
    keep = {k: getattr(L, k) for k in ("STAKE_SCALE", "MON_MULT", "NK_MULT", "UJG_MULT", "GRP_MULT", "DD_RULE", "DEMO_V147", "NK_SCALE", "NK_HOLD", "DD_HALF_AT", "DD_RESTORE_AT", "DD_STATE_VER", "V50_ON", "V50_FROM")}
    r = _v164_main(monkeypatch, out, t, 1, spx)
    for k, v in keep.items(): monkeypatch.setattr(L, k, v)
    return r

@pytest.mark.parametrize("spx", [3.0, -2.0])
@pytest.mark.parametrize("name", list(_SLOTS))
def test_v164_two_starts_leave_the_same_orders_and_files_as_one(monkeypatch, tmp_path, name, spx):
    """2 つ起動しても、注文と記録(csv・状態のファイル)が 1 つの時とまったく同じ。"""
    one = _v164_main(monkeypatch, tmp_path / "1", _SLOTS[name], 1, spx); two = _v164_main(monkeypatch, tmp_path / "2", _SLOTS[name], 2, spx)
    if spx > 0: assert sorted((a, c.split("|")[0], c.split("|")[2]) for a, c, _ in one["buys"]) == one["want"]      # 1 つの起動は、その回の脚を 1 回ずつ、決めた口座で買う
    assert one["rc"] == [0] and two["rc"] == [0, 0] and two["buys"] == one["buys"] and two["files"] == one["files"]

@pytest.mark.parametrize("where", ["open", "makedirs"])
def test_v164_any_error_of_the_marker_does_not_stop_the_order(monkeypatch, tmp_path, where):
    legs = [dict(id="x", _day=dt.date(2027, 1, 6), entry="00:00")]; log = L.Log(str(tmp_path / "l.jsonl")); real = getattr(os, where)
    def bad(p, *a, **k):
        if str(p).endswith(".lock") or os.path.basename(str(p)) == "locks": raise OSError(22, "Invalid argument")      # 2026-12-19 に Drive の上の実行フォルダで起きた形
        return real(p, *a, **k)
    monkeypatch.setattr(L.os, where, bad); assert L.take_slot(str(tmp_path / "o"), "real", legs, log) is True

def test_v164_marker_is_atomic(monkeypatch, tmp_path):
    """「あるか見てから作る」形では、見た後に別の起動が作ると両方が取れてしまう。見る処理に頼っていないこと。"""
    legs = [dict(id="x", _day=dt.date(2027, 1, 6), entry="00:00")]; log = L.Log(str(tmp_path / "l.jsonl")); assert L.take_slot(str(tmp_path), "real", legs, log) is True
    monkeypatch.setattr(L.os.path, "exists", lambda p: False); assert L.take_slot(str(tmp_path), "real", legs, log) is False

def test_v164_loser_keeps_an_earlier_error_code_and_the_heartbeat(monkeypatch, tmp_path):
    monkeypatch.setattr(L, "load_config", lambda: {"live_real": True}); monkeypatch.setenv("THEOPTION_API_KEY_REAL", REAL); monkeypatch.setenv("THEOPTION_API_KEY", DEMO); monkeypatch.setattr(L, "keep_awake", lambda: None); monkeypatch.setattr(L, "SHADOW_DEMO", False)
    for k, v in _PROD.items(): monkeypatch.setattr(L, k, v)
    now = dt.datetime(2027, 8, 31, 22, 58, 2, tzinfo=L.JST); monkeypatch.setattr(L, "legs_for_slot", lambda n, *a, **k: _LFS(now, *a, **k)); hb = []; monkeypatch.setattr(L, "write_heartbeat", lambda *a, **k: hb.append(a[1])); seen = []
    monkeypatch.setattr(L, "run_entries", lambda acc, *a, **k: seen.append(acc) or (1 if acc == "demo" else L.RC_DUP)); monkeypatch.setattr(L.sys, "argv", ["to_live.py", "--out", str(tmp_path)])
    assert L.main() == 1 and seen == ["demo", "real"] and hb == ["entries"]

# ---- v1.64: 返事が届かなかった注文は出し直さない・知らせる ----
@pytest.mark.parametrize("st,resp,unsure", [
    (200, {"status": "success", "data": {"trade": 1}}, False), (200, {"status": "fail", "errors": [{"errorCode": 213}]}, False), (200, {"status": "fail", "errors": [{"errorCode": 101}]}, False),
    (None, {"error": "URLError(ConnectionRefusedError(111, 'Connection refused'))"}, False), (None, {"error": "URLError(TimeoutError('timed out'))"}, False), (429, {"raw": "Too Many Requests"}, False), (400, {"message": "Bad Request"}, False),
    (None, {"error": "TimeoutError('The read operation timed out')"}, True), (None, {"error": "RemoteDisconnected('Remote end closed connection without response')"}, True), (None, {"error": "ConnectionResetError(104, 'reset')"}, True),
    (None, {"error": "JSONDecodeError('Expecting value')"}, True), (502, {"raw": "<html>Bad Gateway</html>"}, True), (504, {"message": "Endpoint request timed out"}, True), (500, {"error": "IncompleteRead(3 bytes read)"}, True),
    (200, {}, True), (200, None, True), (200, {"status": "fail", "errors": []}, True), (None, None, True)])
def test_v164_no_answer_is_told_apart_from_a_refusal(st, resp, unsure):
    assert L.no_answer(st, resp) is unsure

def test_v164_rest_over_a_real_socket():
    """本物の通信で、返事の形ごとに「買えたか不明」の見分けが合うこと(接続できない = 送れていない、受け取った後に切れる・時間切れ・途中で切れる = 不明)。"""
    import socket, threading
    def serve(reply, hold=0.0):
        s = socket.socket(); s.bind(("127.0.0.1", 0)); s.listen(1); got = []
        def run():
            c, _ = s.accept(); data = b""
            while b"\r\n\r\n" not in data or len(data.split(b"\r\n\r\n", 1)[1]) < 2: data += c.recv(65536)
            got.append(data)
            if hold: ev.wait(hold)
            if reply: c.sendall(reply)
            c.close(); s.close()
        ev = threading.Event(); th = threading.Thread(target=run, daemon=True); th.start(); return f"http://127.0.0.1:{s.getsockname()[1]}", got, ev
    http = lambda code, body, extra=0: f"HTTP/1.1 {code} X\r\nContent-Type: application/json\r\nContent-Length: {len(body) + extra}\r\nConnection: close\r\n\r\n{body}".encode()
    for reply, hold, unsure in ((b"", 0, True), (http(200, "{", 0), 0, True), (http(200, '{"status":', 50), 0, True), (http(502, "<html>"), 0, True), (http(502, "<ht", 90), 0, True), (http(200, '{"status":"fail","errors":[{"errorCode":213}]}'), 0, False),
                                (http(200, '{"status":"success","data":{"trade":7}}'), 0, False), (http(400, '{"status":"fail","errors":[{"errorCode":101}]}'), 0, False), (b"", 5, True)):
        base, got, ev = serve(reply, hold); st, resp = L.rest(base, "/trading/buy", "k", {"a": 1}, timeout=0.5 if hold else 5); ev.set()
        assert len(got) == 1 and L.no_answer(st, resp) is unsure, (reply, st, resp)
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    st, resp = L.rest(f"http://127.0.0.1:{port}", "/trading/buy", "k", {"a": 1}, timeout=2); assert st is None and "URLError" in resp["error"] and L.no_answer(st, resp) is False

@pytest.mark.parametrize("lost,again", [((None, {"error": "TimeoutError('The read operation timed out')"}), False), ((504, {"message": "timeout"}), False), ((None, {"error": "URLError(gaierror(11001, 'getaddrinfo failed'))"}), True),
                                        ((200, {"status": "fail", "errors": [{"errorCode": 213}]}), True)])
def test_v164_fixing_order_without_an_answer_is_not_sent_again(monkeypatch, tmp_path, lost, again):
    """仲値の 1 回目の返事が届かなかった脚は出し直さない(1.63 までは次の巡でもう一度出していた)。拒否された脚・送れていない脚は今までどおり出し直す。知らせは発注が終わってから 1 回だけ。"""
    clock = {"t": 5000.0}; seq = []; n = {}
    monkeypatch.setattr(L.time, "time", lambda: clock["t"]); monkeypatch.setattr(L.time, "sleep", lambda s: clock.__setitem__("t", clock["t"] + s)); monkeypatch.setattr(L, "sleep_until", lambda t: None)
    monkeypatch.setattr(L, "notify_fail", lambda out, kind, text: seq.append(("tell", kind, text))); monkeypatch.setattr(L, "DD_RULE", True)
    def fake_rest(base, path, key, body=None, timeout=15):
        if path == "/wallet/balance": return 200, {"status": "success", "data": {"balance": 300000}}
        if path == "/trading/buy":
            p = body["contract"][:6]; n[p] = n.get(p, 0) + 1; seq.append(("buy", p)); clock["t"] += 0.9
            if p in ("USDJPY", "GBPJPY") and n[p] == 1: return lost
            return 200, {"status": "success", "data": {"trade": 9, "order_properties": {"strike": 1.5}}}
        return 200, {"status": "success", "data": {"isActive": True}}
    monkeypatch.setattr(L, "rest", fake_rest)
    async def fake_scan(wss, key, secs, done=None): return [upd(f"{p}|FE|15M|HIGHLOW|LOW", "2026-11-20T01:05:00.000Z", "1.85", status="Unknown") for p in ("USDJPY", "EURJPY", "GBPJPY", "CHFJPY", "CADJPY")]
    monkeypatch.setattr(L, "scan_contracts", fake_scan); out = str(tmp_path)
    assert L.run_entries("real", REAL, out, L.Log(os.path.join(out, "l.jsonl")), dt.datetime(2026, 11, 20, 9, 54, tzinfo=L.JST)) == 0
    two = 2 if again else 1; assert n == {"USDJPY": two, "EURJPY": 1, "GBPJPY": two, "CHFJPY": 1, "CADJPY": 1}
    rows = open(os.path.join(out, "live_entries_real.csv"), encoding="utf-8").read().splitlines()[1:]; st = json.load(open(os.path.join(out, "_diag", "live_state.json"), encoding="utf-8"))["2026-11-20"]
    tells = [x for x in seq if x[0] == "tell"]; bal = json.load(open(L.bal_path(out), encoding="utf-8"))["real"]["balance"]; assert len(rows) == 5 and bal == 300000 - 5 * 7000    # 残高の控えは、買えたか不明の分も引いておく
    if again: assert not tells and sum(",7000,9,1.5," in r for r in rows) == 5 and all(v["stake"] == 7000 for v in st.values())
    else:
        assert sum(",7000,9,1.5," in r for r in rows) == 3 and sum("buy 拒否 返事なし(買えたか不明)" in r for r in rows) == 2 and st["USDJPY_NK"]["stake"] == 0 and st["EURJPY_NK"]["stake"] == 7000
        assert len(tells) == 1 and seq[-1] is tells[0] and "USDJPY_NK(7,000 円)" in tells[0][2] and "GBPJPY_NK(7,000 円)" in tells[0][2] and "EURJPY" not in tells[0][2]
        assert st["USDJPY_NK"]["note"].startswith(L.SKIP_MIRROR_EXCLUDE)      # お試し口座の「見送った脚の写し」には回さない
        assert len(json.load(open(L.dd_path(out), encoding="utf-8"))["mults"]) == 5   # 買えていた時に、掛けた倍率が分かる

def test_v164_night_order_without_an_answer(monkeypatch, tmp_path):
    """夜の脚は 1.63 でも出し直していない。記録を「拒否 []」から「返事なし」に変え、知らせる。"""
    now = dt.datetime(2027, 1, 5, 23, 58, 2, tzinfo=L.JST); _v164_env(monkeypatch, now); real_rest = L.rest; buys = []; tells = []
    def lost(base, path, key, body=None, timeout=15):
        if path == "/trading/buy": buys.append(1); return None, {"error": "TimeoutError('The read operation timed out')"}
        return real_rest(base, path, key, body, timeout)
    monkeypatch.setattr(L, "rest", lost); monkeypatch.setattr(L, "sleep_until", lambda t: None); monkeypatch.setattr(L, "notify_fail", lambda out, kind, text: tells.append((kind, text))); out = str(tmp_path)
    assert L.run_entries("real", REAL, out, L.Log(os.path.join(out, "l.jsonl")), now) == 0 and len(buys) == 1 and [k for k, _ in tells] == ["no_answer_USDJPY_00"]
    assert "返事なし(買えたか不明)" in open(os.path.join(out, "live_entries_real.csv"), encoding="utf-8").read()

def test_v164_tells_when_the_list_or_the_marker_fails(monkeypatch, tmp_path):
    now = dt.datetime(2027, 1, 5, 23, 58, 2, tzinfo=L.JST); buys, _ = _v164_env(monkeypatch, now); monkeypatch.setattr(L, "sleep_until", lambda t: None); tells = []; good = L.scan_contracts; n = {"v": 0}
    monkeypatch.setattr(L, "notify_fail", lambda out, kind, text: tells.append((kind, text)))
    async def bad(*a, **k):
        n["v"] += 1
        if n["v"] <= n["fail"]: raise OSError("getaddrinfo failed")
        return await good(*a, **k)
    monkeypatch.setattr(L, "scan_contracts", bad); run = lambda o, acc="real", key=REAL: L.run_entries(acc, key, str(o), L.Log(str(tmp_path / "l.jsonl")), now)
    n["fail"] = L.SCAN_RETRIES; assert run(tmp_path / "a") == 0 and len(buys) == 1 and tells == []                                       # 取り直しで読めた → 知らせない
    n.update(v=0, fail=99); assert run(tmp_path / "b") == 0 and len(buys) == 1 and n["v"] == L.SCAN_RETRIES + 1 and [k for k, _ in tells] == ["scan_real"] and "USDJPY_00" in tells[0][1]
    n.update(v=0, fail=0); tells.clear(); os.makedirs(tmp_path / "c" / "_diag"); open(tmp_path / "c" / "_diag" / "locks", "w").close()                    # 印の置き場所が作れない
    assert run(tmp_path / "c") == 0 and len(buys) == 2 and [k for k, _ in tells] == ["slot_lock"]
    tells.clear(); os.makedirs(tmp_path / "d" / "_diag"); open(tmp_path / "d" / "_diag" / "locks", "w").close(); assert run(tmp_path / "d", "demo", DEMO) == 0 and tells == []     # お試し口座では知らせない

# ---- v1.64: 返事が届かなかった注文と知らせの検査(点検で足した分) ----
def _v164_run(monkeypatch, out, t, reply, account="real", half=False, scan=None):
    """時刻 t の起動で run_entries を 1 回。reply(通貨, 何回目) = 返事(None なら約定)。出来事の順・csv の行・記録の行を返す。時計は仮(出し直しの打ち切りの時刻まで本物の計算が動く)。"""
    import types, csv as _csv
    now = dt.datetime(*t, 2, tzinfo=L.JST); clk = {"t": now.timestamp()}; seq = []; n = {}; out = str(out); os.makedirs(os.path.join(out, "_diag"), exist_ok=True)
    class FDT(dt.datetime):
        @classmethod
        def now(cls, tz=None): x = dt.datetime.fromtimestamp(clk["t"], tz); return cls(x.year, x.month, x.day, x.hour, x.minute, x.second, x.microsecond, tzinfo=x.tzinfo)
    for k, v in _PROD.items(): monkeypatch.setattr(L, k, v)
    legs = _LFS(now); day = legs[0]["_day"]; e0 = L.jst(day, legs[0]["entry"]).astimezone(dt.timezone.utc).replace(tzinfo=None)
    monkeypatch.setattr(L, "dt", types.SimpleNamespace(datetime=FDT, timedelta=dt.timedelta, timezone=dt.timezone, date=dt.date, time=dt.time))
    monkeypatch.setattr(L.time, "time", lambda: clk["t"]); monkeypatch.setattr(L.time, "sleep", lambda s: clk.__setitem__("t", clk["t"] + max(0.0, s)))
    monkeypatch.setattr(L, "notify_fail", lambda o, kind, text: seq.append(("tell", kind, text))); monkeypatch.setattr(L, "DD_RULE", True)
    if half: json.dump({"ver": L.DD_STATE_VER, "cum": -9e6, "peak": 0.0, "half": True, "mults": {}, "seen": []}, open(L.dd_path(out), "w", encoding="utf-8"))
    def fake_rest(base, path, key, body=None, timeout=15):
        if path != "/trading/buy": return 200, {"status": "success", "data": {"isActive": True, "balance": 900000}}
        p = body["contract"][:6]; n[p] = n.get(p, 0) + 1; seq.append(("buy", p, body["amount"])); clk["t"] += 0.5; r = reply(p, n[p])
        return r if r else (200, {"status": "success", "data": {"trade": 9, "order_properties": {"strike": 1.5}}})
    async def good(wss, key, secs, done=None): return [upd(f"{l['pair']}|FE|{l['kind']}|HIGHLOW|{s}", L.judge_utc(l, day).strftime("%Y-%m-%dT%H:%M:%S.000Z")) for l in legs for s in ("HIGH", "LOW")]
    lv = lambda p, h: 1.5 * (1 - 0.002 * min(1.0, max(0.0, (h + 4) / 4)))
    monkeypatch.setattr(L, "rest", fake_rest); monkeypatch.setattr(L, "scan_contracts", scan or good); monkeypatch.setattr(L, "fetch_hourly", lambda p, timeout=12: [(e0 + dt.timedelta(hours=h), lv(p, h), lv(p, h)) for h in range(-12, 1)])
    log = os.path.join(out, "l.jsonl"); rc = L.run_entries(account, REAL if account == "real" else DEMO, out, L.Log(log), now); p = os.path.join(out, f"live_entries_{account}.csv")
    rows = {r["strategy_id"]: r for r in _csv.DictReader(open(p, encoding="utf-8"))} if os.path.exists(p) else {}
    return dict(rc=rc, seq=seq, n=n, rows=rows, tells=[x[1:] for x in seq if x[0] == "tell"], log=[json.loads(x) for x in open(log, encoding="utf-8")], out=out)
_LOST = (None, {"error": "TimeoutError('The read operation timed out')"}); _NO = lambda c: (200, {"status": "fail", "errors": [{"errorCode": c}]}); _FIX = (2027, 1, 5, 9, 54); _NIGHT = (2027, 1, 5, 23, 58); _UNSURE = "buy 拒否 返事なし(買えたか不明)"

@pytest.mark.parametrize("odd", [(200, [1]), (200, "ok"), (200, {"status": "fail", "errors": {}}), (302, {"raw": ""}), (502, {"error": "IncompleteRead(3 bytes read)"}),
                                 (200, {"status": "fail", "errors": None}), (200, {"status": "fail", "errors": [{"description": "x"}]}), (500, {"errors": [{"errorCode": None}]}), (200, {"errors": 5}), (200, {"errors": [{"errorCode": [213]}]})])
def test_v164_odd_reply_stops_neither_the_leg_twice_nor_the_others(monkeypatch, tmp_path, odd):
    r = _v164_run(monkeypatch, tmp_path, _FIX, lambda p, k: odd if (p, k) == ("USDJPY", 1) else None)
    assert r["rc"] == 0 and set(r["n"].values()) == {1} and len(r["n"]) == 5 and r["rows"]["USDJPY_NK"]["note"] == _UNSURE and sum(x["stake"] != "0" for x in r["rows"].values()) == 4 and [k for k, _ in r["tells"]] == ["no_answer_USDJPY_NK"]
    assert L.err_codes({"errors": [{"errorCode": "x1"}, {"errorCode": None}, 3]}) == ["x1"] and L.err_codes([1]) == [] and L.err_codes(None) == []
    assert L.no_answer(200, [1]) is True and L.no_answer(302, {}) is True and L.no_answer(None, {"error": "ValueError('URLError(')"}) is True

def test_v164_lost_legs_are_told_once_each_round_and_counted(monkeypatch, tmp_path):
    lost = lambda p, k: _LOST if p in ("USDJPY", "GBPJPY") else None
    r = _v164_run(monkeypatch, tmp_path / "a", _FIX, lost, half=True); s = r["seq"][0][2]
    assert [k for k, _ in r["tells"]] == ["no_answer_USDJPY_NK_GBPJPY_NK"] and set(json.load(open(L.dd_path(r["out"]), encoding="utf-8"))["mults"].values()) == {0.5}      # 半分の時の倍率も残す
    assert [(x["frame"]["leg"], x["frame"]["stake"]) for x in r["log"] if x["kind"] == "no_answer"] == [("USDJPY_NK", s), ("GBPJPY_NK", s)]
    monkeypatch.setattr(L, "DAILY_STAKE_CAP", 4 * s); c = _v164_run(monkeypatch, tmp_path / "b", _FIX, lost, half=True); assert "日次ベット上限" in c["rows"]["CADJPY_NK"]["note"] and "CADJPY" not in c["n"]      # 買えたか不明の分も 1 日の上限に入れる
    monkeypatch.setattr(L, "DAILY_STAKE_CAP", 600000); e = _v164_run(monkeypatch, tmp_path / "d", _FIX, lost, account="demo"); assert e["n"]["USDJPY"] == 1 and len(e["tells"]) == 1 and "(demo)" in e["tells"][0][1] and not os.path.exists(L.dd_path(e["out"]))      # お試し口座は倍率を残さない
    monkeypatch.setattr(L, "dd_note_trade", lambda *a: 1 / 0); d = _v164_run(monkeypatch, tmp_path / "c", _FIX, lost); assert d["rc"] == 0 and len(d["rows"]) == 5 and len(d["tells"]) == 1      # 倍率を残せなくても落ちない

def test_v164_lost_in_the_parked_loop(monkeypatch, tmp_path):
    """1 本目の返事が届かず、2 本目は 213 が 3 回続いた後の 4 回目で返事が届かない。1 本目は出し直しの前に、2 本目は終わりに知らせる。どちらも出し直さない。"""
    r = _v164_run(monkeypatch, tmp_path, _NIGHT, lambda p, k: _LOST if p == "USDJPY" or (p, k) == ("EURJPY", 4) else _NO(213) if p == "EURJPY" else None); s = [x[1] for x in r["seq"]]
    assert r["n"] == {"USDJPY": 1, "EURJPY": 4, "GBPJPY": 1} and [k for k, _ in r["tells"]] == ["no_answer_USDJPY_00", "no_answer_EURJPY_00"] and r["rows"]["EURJPY_00"]["note"] == _UNSURE
    assert s.index("GBPJPY") < s.index("no_answer_USDJPY_00") < len(s) - 1 - s[::-1].index("EURJPY") < s.index("no_answer_EURJPY_00") == len(s) - 1
    q = _v164_run(monkeypatch, tmp_path / "2", _NIGHT, lambda p, k: (_NO(216) if k == 1 else _LOST) if p == "USDJPY" else None); assert q["n"]["USDJPY"] == 2 and q["rows"]["USDJPY_00"]["note"] == _UNSURE and len(q["tells"]) == 1      # 2 回目の注文の返事が届かない

def test_v164_scan_alert_names_every_leg_and_only_on_failure(monkeypatch, tmp_path):
    async def bad(*a, **k): raise OSError("getaddrinfo failed")
    async def empty(*a, **k): return [{"type": "ready"}]
    r = _v164_run(monkeypatch, tmp_path / "a", _NIGHT, lambda p, k: None, scan=bad); assert [k for k, _ in r["tells"]] == ["scan_real"] and all(i in r["tells"][0][1] for i in ("USDJPY_00", "EURJPY_00", "GBPJPY_00")) and len(r["rows"]) == 3 and not r["n"]
    r = _v164_run(monkeypatch, tmp_path / "b", (2027, 1, 18, 6, 58), lambda p, k: None, account="demo", scan=bad); assert [k for k, _ in r["tells"]] == ["scan_demo"]
    r = _v164_run(monkeypatch, tmp_path / "c", _NIGHT, lambda p, k: None, scan=empty); assert r["tells"] == [] and len(r["rows"]) == 3      # 一覧は読めたが商品が無い日(祝日)は知らせない

def test_v164_cut_error_body_keeps_the_http_number():
    import socket, threading
    s = socket.socket(); s.bind(("127.0.0.1", 0)); s.listen(1)
    def run():
        c, _ = s.accept(); d = b""
        while not d.endswith(b'{"a": 1}'): d += c.recv(65536)
        c.sendall(b"HTTP/1.1 502 X\r\nContent-Length: 90\r\nConnection: close\r\n\r\n<ht"); c.close()
    threading.Thread(target=run, daemon=True).start(); st, resp = L.rest(f"http://127.0.0.1:{s.getsockname()[1]}", "/trading/buy", "k", {"a": 1}, timeout=5); s.close()
    assert st == 502 and "IncompleteRead" in resp["error"]

def test_v164_redirect_is_not_followed():
    """注文を受け取った後に別の頁へ転送されても追わない(追った先の失敗が「送れていない・拒否」に見えて、もう一度出してしまう)。"""
    import socket, threading
    for page in (404, 0):      # 転送先が 404 / つながらない
        s = socket.socket(); s.bind(("127.0.0.1", 0)); s.listen(4); port = s.getsockname()[1]; d = socket.socket(); d.bind(("127.0.0.1", 0)); dead = d.getsockname()[1]; d.close(); got = []
        def run():
            while True:
                try: c, _ = s.accept()
                except OSError: return
                x = c.recv(65536); got.append(x[:4]); c.sendall((f"HTTP/1.1 302 X\r\nLocation: http://127.0.0.1:{port if page else dead}/m\r\n" if x.startswith(b"POST") else f"HTTP/1.1 {page} X\r\n").encode() + b"Content-Length: 0\r\nConnection: close\r\n\r\n"); c.close()
        threading.Thread(target=run, daemon=True).start(); st, resp = L.rest(f"http://127.0.0.1:{port}", "/trading/buy", "k", {"a": 1}, timeout=5); s.close(); assert st == 302 and got == [b"POST"] and L.no_answer(st, resp) is True

def test_v164_short_deadline_legs_are_retried_before_the_alert(monkeypatch, tmp_path):
    """月末の値決めの直後(締め切り 2 分)は、出し直しが終わってから知らせる。"""
    monkeypatch.setattr(L, "fetch_spx_daily", lambda timeout=12: []); monkeypatch.setattr(L, "spx_mtd_state", lambda bars, ldn: {"up": True, "mtd_pct": 3.0})
    r = _v164_run(monkeypatch, tmp_path, (2027, 1, 30, 0, 58), lambda p, k: _LOST if p == "EURUSD" else _NO(216) if p == "GBPUSD" and k < 4 else None); s = [x[1] for x in r["seq"]]
    assert r["n"]["GBPUSD"] == 4 and r["rows"]["GBPUSD_MP"]["stake"] != "0" and s[-1] == "no_answer_EURUSD_MP" and len(r["tells"]) == 1


# ---- v1.65: 50 万円版への切り替えを取りやめ、30 万円版のまま ----
_V165_30 = (("NK_HOLD", True), ("NK_SCALE", None), ("STAKE_SCALE", 1.34), ("DD_HALF_AT", 163200), ("DD_RESTORE_AT", 81600), ("DD_STATE_VER", 3), ("NK_MULT", 1.25), ("UJG_MULT", 1.25), ("MON_MULT", 0.28125),
            ("GRP_MULT", {"EURGBP_N6L": 0.5, "EURAUD_08": 1.5, "AUDJPY_02": 1.5}), ("DD_RULE", True), ("DEMO_V147", True))
class _Lg165:
    def write(self, *a): pass
    def say(self, *a): pass

def test_v165_the_shipped_file_never_switches(monkeypatch):
    """配る to_live.py そのものの数字で確かめる(テスト用の差し替えを外して、ファイルを読み直す)。どの日時でも 30 万円版のまま。"""
    import importlib.util
    spec = importlib.util.spec_from_file_location("to_live_as_shipped", L.__file__); M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M); J = M.JST
    assert M.VERSION == "1.65" and M.V50_ON is False and (M.STAKE_SCALE, M.NK_SCALE, M.NK_HOLD, M.DD_HALF_AT, M.DD_RESTORE_AT, M.DD_STATE_VER, M.DD_MULT, M.DEMO_STAKE_SCALE) == (1.34, None, True, 163200, 81600, 3, 0.5, 2.67)
    want = {l["id"]: M.base_stake(l) for l in M.MENU + M.ME_LEGS + M.MP_LEGS}
    assert (want["USDJPY_NK"], want["USDJPY_00"], want["EURJPY_02"], want["AUDJPY_02"], want["EURAUD_08"], want["EURUSD_ME"], want["USDCHF_ME"], want["EURUSD_MP"]) == (11700, 16800, 8400, 9600, 20100, 13400, 20100, 26800)
    for t in ((2027, 1, 2, 11, 59), (2027, 1, 2, 12, 0), (2027, 1, 2, 22, 58), (2027, 1, 4, 23, 58), (2027, 1, 5, 9, 53), (2027, 1, 29, 23, 58), (2027, 6, 30, 4, 58), (2028, 1, 4, 0, 0), (2035, 12, 31, 23, 59)):
        assert M.apply_schedule(dt.datetime(*t, tzinfo=J)) is False
        assert (M.STAKE_SCALE, M.NK_SCALE, M.DD_HALF_AT, M.DD_RESTORE_AT, M.DD_STATE_VER) == (1.34, None, 163200, 81600, 3) and {l["id"]: M.base_stake(l) for l in M.MENU + M.ME_LEGS + M.MP_LEGS} == want
    assert M.apply_schedule() is False and M.STAKE_SCALE == 1.34                                        # いまの時計でも同じ
    nk = next(l for l in M.MENU if l["id"] == "USDJPY_NK"); uj = next(l for l in M.MENU if l["id"] == "USDJPY_02")
    assert M.shadow_amount({"stake": 11700, "dd_mult": 1.0}, nk) == 23300 and M.shadow_amount({"stake": 16800, "dd_mult": 1.0}, uj) == 33500   # お試し口座の写しの額も 30 万円版の時のまま

def test_v165_state_saved_at_50man_size_comes_back(monkeypatch, tmp_path):
    """v1.64 が切り替えの後に保存した状態(版 4)を、v1.65 は 30 万円版の大きさ(版 3)に戻して読む。行って帰ると元の数字になる。"""
    for k, v in _V165_30: monkeypatch.setattr(L, k, v)
    J = L.JST; out = str(tmp_path); os.makedirs(os.path.join(out, "_diag")); old = {"N|FE|23H|HIGHLOW|HIGH@2026-12-22T21:00": 1.0, "U|FE|15M|HIGHLOW|LOW@2026-12-30T01:05": 0.5}
    first = {"ver": 3, "cum": -60000.0, "peak": 12345.5, "half": False, "mults": dict(old), "seen": ["7", "8", "9"]}
    json.dump(first, open(L.dd_path(out), "w", encoding="utf-8")); assert L.dd_load(out) == first                                     # 版 3 はそのまま(換算しない)
    monkeypatch.setattr(L, "V50_ON", True); assert L.apply_schedule(dt.datetime(2027, 1, 3, 6, 10, tzinfo=J)) is True and L.DD_STATE_VER == 4   # v1.64 の 1/3 朝の取り込みと同じ形で保存させる
    st4 = L.dd_update(out, [], _Lg165()); k = 2.23 / 1.34; saved = json.load(open(L.dd_path(out), encoding="utf-8"))
    assert saved["ver"] == 4 and abs(saved["cum"] + 60000.0 * k) < 1e-6 and abs(saved["peak"] - 12345.5 * k) < 1e-6 and st4["half"] is False
    for a, b in _V165_30: monkeypatch.setattr(L, a, b)
    monkeypatch.setattr(L, "V50_ON", False); assert L.apply_schedule(dt.datetime(2027, 1, 4, 23, 58, tzinfo=J)) is False and L.DD_STATE_VER == 3    # ここからが v1.65
    st = L.dd_load(out)
    assert st["ver"] == 3 and abs(st["cum"] + 60000.0) < 1e-6 and abs(st["peak"] - 12345.5) < 1e-6 and st["half"] is False and st["seen"] == ["7", "8", "9"]
    assert set(st["mults"]) == set(old) and all(abs(st["mults"][a] - old[a]) < 1e-9 for a in old)                                        # 切り替えより前の取引の倍率も元どおり
    assert json.load(open(L.dd_path(out), encoding="utf-8"))["ver"] == 4 and L.dd_load(out) == st and L.dd_mult(out) == 1.0               # 読むだけでは書き換えない。何回読んでも同じ
    st2 = L.dd_update(out, [], _Lg165()); again = json.load(open(L.dd_path(out), encoding="utf-8"))
    assert again["ver"] == 3 and abs(again["cum"] + 60000.0) < 1e-6 and L.dd_load(out) == again and abs(st2["cum"] + 60000.0) < 1e-6      # 保存した後は版 3。2 回目は換算しない

@pytest.mark.parametrize("dd50,was,want", [(282900.0, True, True), (282900.0, False, True), (200000.0, True, True), (200000.0, False, False), (100000.0, True, False), (100000.0, False, False), (0.0, True, False)])
def test_v165_half_flag_follows_the_30man_lines(monkeypatch, tmp_path, dd50, was, want):
    """半分の印は、30 万円版の線(163,200 / 81,600)で決め直す。線の間にある時は、保存されていた印のまま。"""
    for k, v in _V165_30: monkeypatch.setattr(L, k, v)
    out = str(tmp_path); os.makedirs(os.path.join(out, "_diag")); json.dump({"ver": 4, "cum": 50000.0 - dd50, "peak": 50000.0, "half": was, "mults": {}, "seen": ["1"]}, open(L.dd_path(out), "w", encoding="utf-8"))
    st = L.dd_load(out); k = 1.34 / 2.23
    assert st["ver"] == 3 and st["half"] is want and abs((st["peak"] - st["cum"]) - dd50 * k) < 1e-6 and L.dd_mult(out) == (0.5 if want else 1.0)

def test_v165_trades_bought_at_50man_size_before_the_merge(monkeypatch, tmp_path):
    """マージが遅れて、50 万円版の額の取引が残っていた時。夜の脚(2.23)は 1.34 / 2.23 倍に直して数え、仲値(据え置きで 1.34 のまま買った)はそのまま数える。"""
    for k, v in _V165_30: monkeypatch.setattr(L, k, v)
    out = str(tmp_path); os.makedirs(os.path.join(out, "_diag")); k = 1.34 / 2.23
    night = L.dd_key("USDJPY|FE|23H|HIGHLOW|HIGH", "2027-01-04T21:00:00.000Z"); nk = L.dd_key("USDJPY|FE|15M|HIGHLOW|LOW", "2027-01-05T01:05:00.000Z"); nkh = L.dd_key("EURJPY|FE|15M|HIGHLOW|LOW", "2027-01-05T01:05:00.000Z")
    oldnk = L.dd_key("GBPJPY|FE|15M|HIGHLOW|LOW", "2026-12-30T01:05:00.000Z"); edge = L.dd_key("CHFJPY|FE|15M|HIGHLOW|LOW", "2027-01-02T03:00:00.000Z")   # edge: 判定がちょうど切り替えの分(実際にはその時刻の取引は無い。後として扱う)
    json.dump({"ver": 4, "cum": -100000.0, "peak": 0.0, "half": False, "mults": {night: 1.0, nk: 1.0, nkh: 0.5, oldnk: 1.0 / (2.23 / 1.34), edge: 1.0}, "seen": []}, open(L.dd_path(out), "w", encoding="utf-8"))
    st = L.dd_load(out)
    assert abs(st["mults"][night] - 1.0 / k) < 1e-9 and st["mults"][nk] == 1.0 and st["mults"][nkh] == 0.5 and abs(st["mults"][oldnk] - 1.0) < 1e-9 and st["mults"][edge] == 1.0
    rows = [{"trade_action_id": 1, "status": "Closed", "start_time": "2027-01-04T15:00:05", "amount": 27900, "income": 0, "contract": "USDJPY|FE|23H|HIGHLOW|HIGH", "expiration_time": "2027-01-04T21:00:00.000Z"},
            {"trade_action_id": 2, "status": "Closed", "start_time": "2027-01-05T00:54:53", "amount": 11700, "income": 0, "contract": "USDJPY|FE|15M|HIGHLOW|LOW", "expiration_time": "2027-01-05T01:05:00.000Z"},
            {"trade_action_id": 3, "status": "Closed", "start_time": "2027-01-05T00:54:54", "amount": 5900, "income": 10915, "contract": "EURJPY|FE|15M|HIGHLOW|LOW", "expiration_time": "2027-01-05T01:05:00.000Z"}]
    st2 = L.dd_update(out, rows, _Lg165())
    assert abs(st2["cum"] - (-100000.0 * k - 27900 * k - 11700 + (10915 - 5900) / 0.5)) < 1e-6 and L.dd_load(out)["ver"] == 3
    monkeypatch.setattr(L, "NK_HOLD", False); json.dump({"ver": 4, "cum": 0.0, "peak": 0.0, "half": False, "mults": {nk: 1.0}, "seen": []}, open(L.dd_path(out), "w", encoding="utf-8"))
    assert abs(L.dd_load(out)["mults"][nk] - 1.0 / k) < 1e-9                                                                            # 据え置きが無い形なら、仲値も同じ割合で直す

def test_v165_other_states_are_handled_as_before(monkeypatch, tmp_path):
    for k, v in _V165_30: monkeypatch.setattr(L, k, v)
    out = str(tmp_path); os.makedirs(os.path.join(out, "_diag")); blank = {"ver": 3, "cum": 0.0, "peak": 0.0, "half": False, "mults": {}, "seen": []}
    assert L.dd_load(out) == blank                                                                                                      # ファイルが無い
    for bad in ("", "{", "[1, 2]", "null", '{"ver": 5, "cum": -1.0, "mults": {"a@b": 1.0}}', '{"cum": -1.0}'):
        open(L.dd_path(out), "w", encoding="utf-8").write(bad); st = L.dd_load(out)
        assert (st["ver"], st["cum"], st["peak"], st["half"], st["seen"]) == (3, 0.0, 0.0, False, [])                                   # 読めない・知らない版は、これまでどおり作り直す
    json.dump({"ver": 4}, open(L.dd_path(out), "w", encoding="utf-8")); assert L.dd_load(out) == blank                                   # 版 4 で中身が無い
    json.dump({"ver": 4, "cum": None, "peak": None, "half": True, "mults": {"a@2027-01-04T21:00": None}, "seen": ["5"]}, open(L.dd_path(out), "w", encoding="utf-8"))
    st = L.dd_load(out); assert (st["ver"], st["cum"], st["peak"], st["half"], st["seen"]) == (3, 0.0, 0.0, False, ["5"]) and abs(st["mults"]["a@2027-01-04T21:00"] - 2.23 / 1.34) < 1e-9

@pytest.mark.parametrize("half", [False, True])
@pytest.mark.parametrize("name", ["0000_two_tasks_on_tuesday", "0200", "0500_prepared", "0800", "0955_fixing", "0000_month_end", "0100_month_end"])
def test_v165_orders_are_those_of_the_30man_size(monkeypatch, tmp_path, name, half):
    """main() を偽の業者で通す。v1.65 の注文は、切り替えの日時が来ていない時の注文とまったく同じ。切り替えた時の注文とは違う(検査が違いを見分けられることの確かめ)。
    half = True は、落ち込みが 2 本の線の間にあって半分になっている状態。換算せずに作り直すと半分でなくなるので、換算が効いていることも分かる。"""
    def run(sub, on, frm, ver, cum):
        for k, v in _V165_30: monkeypatch.setattr(L, k, v)
        monkeypatch.setattr(L, "V50_ON", on); monkeypatch.setattr(L, "V50_FROM", frm); out = tmp_path / sub; os.makedirs(os.path.join(str(out), "_diag"))
        json.dump({"ver": ver, "cum": cum, "peak": 0.0, "half": half, "mults": {}, "seen": []}, open(L.dd_path(str(out)), "w", encoding="utf-8"))
        return _v164_main_in(monkeypatch, out, _SLOTS[name], 3.0)
    new = run("new", False, "2027-01-02T12:00:00+09:00", 4, -120000.0 * 2.23 / 1.34)       # v1.65。状態は v1.64 が切り替えの後に保存した版 4
    old = run("old", True, "2099-01-01T00:00:00+09:00", 3, -120000.0)                      # 切り替えの日時が来ていない時(= 年内の v1.64)
    big = run("big", True, "2020-01-01T00:00:00+09:00", 3, -120000.0)                      # 切り替えた時(= 何もしなかった時の年始)
    real = [b for b in new["buys"] if b[0] == "real"]; gone = run("gone", False, "2027-01-02T12:00:00+09:00", 5, -120000.0)   # 知らない版 = 作り直し(半分でなくなる)
    assert (gone["buys"] != new["buys"]) is half
    assert new["rc"] == [0] and real and new["buys"] == old["buys"] and new["files"] == old["files"]
    assert [b[:2] for b in big["buys"]] == [b[:2] for b in new["buys"]]
    if name == "0955_fixing": assert big["buys"] == new["buys"]                            # 仲値は据え置きなので、切り替えても同じ額だった
    else: assert all(x[2] > y[2] for x, y in zip(big["buys"], new["buys"]) if x[0] == "real") and big["buys"] != new["buys"]

def test_v165_half_is_kept_through_main(monkeypatch, tmp_path):
    """版 4 で半分になっていた状態は、v1.65 でも半分のまま発注する(30 万円版の額の半分)。"""
    def run(sub, st):
        for k, v in _V165_30: monkeypatch.setattr(L, k, v)
        out = tmp_path / sub; os.makedirs(os.path.join(str(out), "_diag")); json.dump(st, open(L.dd_path(str(out)), "w", encoding="utf-8")); return _v164_main_in(monkeypatch, out, _SLOTS["0200"], 3.0)
    full = run("f", {"ver": 4, "cum": -100000.0, "peak": 0.0, "half": False, "mults": {}, "seen": []}); half = run("h", {"ver": 4, "cum": -300000.0, "peak": 0.0, "half": True, "mults": {}, "seen": []})
    fr = [b for b in full["buys"] if b[0] == "real"]; hr = [b for b in half["buys"] if b[0] == "real"]
    assert fr and len(fr) == len(hr) and all(abs(h[2] - f[2] / 2) <= 50 for f, h in zip(fr, hr))

# ---- v1.65: 点検で足した検査(いまの時計によらない・円の数字そのもの・保存された状態・境目) ----
@pytest.mark.parametrize("name,want", [
    ("0000_two_tasks_on_tuesday", [("USDJPY", 21000), ("EURJPY", 8400), ("GBPJPY", 8400)]), ("0200", [("AUDJPY", 12000), ("USDJPY", 21000), ("EURJPY", 8400), ("GBPJPY", 8400)]),
    ("0800", [("EURAUD", 20100)]), ("0955_fixing", [(p, 11700) for p in ("USDJPY", "EURJPY", "GBPJPY", "CHFJPY", "CADJPY")]),
    ("2300_month_end_demo_and_real", [("EURUSD", 13400), ("GBPUSD", 13400), ("AUDUSD", 13400), ("USDCHF", 20100)]), ("0100_month_end", [(p, 26800) for p in ("EURUSD", "GBPUSD", "AUDUSD", "USDCHF", "USDJPY")])])
def test_v165_amounts_in_yen_after_the_switch_time(monkeypatch, tmp_path, name, want):
    """main() の実口座の注文を、円の数字そのもので確かめる。V50_FROM を過去にするので、いまの時計(1/2 正午の前か後か)に関係なく「切り替えの日時を過ぎた起動」になる。
    21,000 = 16,800 × 1.25(主因が円)、12,000 = 9,600 × 1.25。買った後の状態のファイルは版 3 で、買う前の取引の倍率は直り、いま買った取引は 1.0。"""
    for k, v in _V165_30: monkeypatch.setattr(L, k, v)
    monkeypatch.setattr(L, "V50_ON", False); monkeypatch.setattr(L, "V50_FROM", "2020-01-01T00:00:00+09:00"); out = str(tmp_path); os.makedirs(os.path.join(out, "_diag")); before = "N|FE|23H|HIGHLOW|HIGH@2027-01-01T21:00"
    json.dump({"ver": 4, "cum": -223000.0, "peak": 22300.0, "half": False, "mults": {before: 1.0}, "seen": ["9"]}, open(L.dd_path(out), "w", encoding="utf-8"))
    r = _v164_main_in(monkeypatch, out, _SLOTS[name], 3.0); real = [b for b in r["buys"] if b[0] == "real"]
    assert r["rc"] == [0] and [(c.split("|")[0], a) for _, c, a in real] == want
    st = json.load(open(L.dd_path(out), encoding="utf-8")); new = {k: v for k, v in st["mults"].items() if k != before}
    assert st["ver"] == 3 and abs(st["cum"] + 134000.0) < 1e-6 and abs(st["peak"] - 13400.0) < 1e-6 and st["half"] is False and st["seen"] == ["9"]
    assert abs(st["mults"][before] - 2.23 / 1.34) < 1e-9 and sorted(k.split("@")[0] for k in new) == sorted(c for _, c, _ in real) and set(new.values()) == {1.0}

def test_v165_settle_through_main(monkeypatch, tmp_path):
    """python to_live.py --settle を版 4 の状態から 2 回。1 回目で版 3 になり、2.23 で買った夜の脚は 1.34 の大きさ、仲値はそのままで数える。2 回目は何も変わらない。"""
    for k, v in _V165_30: monkeypatch.setattr(L, k, v)
    monkeypatch.setattr(L, "V50_ON", False); monkeypatch.setattr(L, "load_config", lambda: {"live_real": True}); monkeypatch.setenv("THEOPTION_API_KEY_REAL", REAL); monkeypatch.setenv("THEOPTION_API_KEY", DEMO); monkeypatch.setattr(L, "keep_awake", lambda: None)
    N, K = "USDJPY|FE|23H|HIGHLOW|HIGH", "USDJPY|FE|15M|HIGHLOW|LOW"; row = lambda i, c, a, e: {"trade_action_id": i, "status": "Closed", "start_time": e[:10] + "T00:00:00", "amount": a, "income": 0, "contract": c, "expiration_time": e}
    rows = [row(1, N, 22300, "2027-01-04T21:00:00.000Z"), row(2, K, 11700, "2027-01-05T01:05:00.000Z"), row(3, N, 16800, "2027-01-05T21:00:00.000Z")]
    monkeypatch.setattr(L, "rest", lambda base, path, key, body=None, timeout=15: (200, {"status": "success", "data": {"results": rows if "demo" not in base else []}}))
    out = str(tmp_path); os.makedirs(os.path.join(out, "_diag")); json.dump({"ver": 4, "cum": -223000.0, "peak": 0.0, "half": False, "mults": {N + "@2027-01-04T21:00": 1.0, K + "@2027-01-05T01:05": 1.0}, "seen": []}, open(L.dd_path(out), "w", encoding="utf-8"))
    L.dd_note_trade(out, N, "2027-01-05T21:00:00.000Z", 1.0)                                  # v1.65 が版 4 の状態のまま買った 1 本目。保存で版 3 になり、この取引は 1.0 のまま
    st = json.load(open(L.dd_path(out), encoding="utf-8")); assert st["ver"] == 3 and st["mults"][N + "@2027-01-05T21:00"] == 1.0 and abs(st["mults"][N + "@2027-01-04T21:00"] - 2.23 / 1.34) < 1e-9
    for _ in range(2):
        assert L.main(["--settle", "--out", out]) == 0; st = json.load(open(L.dd_path(out), encoding="utf-8"))
        assert st["ver"] == 3 and abs(st["cum"] - (-134000.0 - 13400.0 - 11700.0 - 16800.0)) < 1e-6 and st["half"] is True and st["seen"] == ["1", "2", "3"]   # 17.59 万 > 16.32 万 → 半分(50 万円版の線 27.2 万なら半分にならない)

def test_v165_the_edge_of_the_switch_minute(monkeypatch, tmp_path):
    """据え置きの仲値かどうかの境目は 2027-01-02 03:00 UTC(= 12:00 JST)。1 分前までは直し、その分からは直さない。いまの時計にはよらない。"""
    for k, v in _V165_30: monkeypatch.setattr(L, k, v)
    out = str(tmp_path); os.makedirs(os.path.join(out, "_diag")); c = "USDJPY|FE|15M|HIGHLOW|LOW@"; k = 2.23 / 1.34
    json.dump({"ver": 4, "cum": 0.0, "peak": 0.0, "half": False, "mults": {c + t: 1.0 for t in ("2026-12-30T01:05", "2027-01-01T23:59", "2027-01-02T00:00", "2027-01-02T02:59", "2027-01-02T03:00", "2027-01-02T11:59", "2027-01-05T01:05", "2027-01-08T01:05")}, "seen": []}, open(L.dd_path(out), "w", encoding="utf-8"))
    assert {a.split("@")[1]: round(b, 9) for a, b in L.dd_load(out)["mults"].items()} == {"2026-12-30T01:05": round(k, 9), "2027-01-01T23:59": round(k, 9), "2027-01-02T00:00": round(k, 9), "2027-01-02T02:59": round(k, 9), "2027-01-02T03:00": 1.0, "2027-01-02T11:59": 1.0, "2027-01-05T01:05": 1.0, "2027-01-08T01:05": 1.0}

def test_v165_the_shipped_file_reads_a_version_4_state(tmp_path):
    """配るファイルそのもの(差し替え無し)で、版 4 の状態を読む。決まりが動いていること(DD_RULE)と、全部の脚の基準額も円で確かめる。"""
    import importlib.util
    spec = importlib.util.spec_from_file_location("to_live_as_shipped2", L.__file__); M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M); M.apply_schedule(dt.datetime(2027, 1, 4, 23, 58, tzinfo=M.JST))
    assert M.DD_RULE is True and M.DEMO_V147 is True and M.real_scale({"gotobi": True}) == M.real_scale({}) == 1.34
    assert {l["id"]: M.base_stake(l) for l in M.MENU + M.ME_LEGS + M.MP_LEGS if l["id"] not in M.DEMO_LEGS_FORCED} == {**{p + "_NK": 11700 for p in ("USDJPY", "EURJPY", "GBPJPY", "CHFJPY", "CADJPY")}, **{"USDJPY_" + h: 16800 for h in ("00", "02", "05")}, **{p + "_" + h: 8400 for p in ("EURJPY", "GBPJPY") for h in ("00", "02", "05")},
        "AUDJPY_02": 9600, "EURAUD_08": 20100, "EURUSD_ME": 13400, "GBPUSD_ME": 13400, "AUDUSD_ME": 13400, "USDCHF_ME": 20100, **{p + "_MP": 26800 for p in ("EURUSD", "GBPUSD", "AUDUSD", "USDCHF", "USDJPY")}}
    out = str(tmp_path); os.makedirs(os.path.join(out, "_diag"))
    for cum, half in ((-223000.0, False), (-280000.0, True)):                                # 13.4 万(線の間 → 元のまま)/ 16.8 万(163,200 を超える → 半分)
        json.dump({"ver": 4, "cum": cum, "peak": 0.0, "half": False, "mults": {}, "seen": []}, open(M.dd_path(out), "w", encoding="utf-8")); st = M.dd_load(out)
        assert st["ver"] == 3 and abs(st["cum"] - cum * 1.34 / 2.23) < 1e-6 and st["half"] is half and M.dd_mult(out) == (0.5 if half else 1.0)
