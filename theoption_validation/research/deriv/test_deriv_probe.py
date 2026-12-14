import datetime as dt
import deriv_probe as D

def test_next_eod_and_due():
    n = dt.datetime(2026, 12, 15, 17, 0, 5, tzinfo=D.UTC)
    assert D.next_eod(n) == dt.datetime(2026, 12, 15, 21, 0, tzinfo=D.UTC)
    assert D.next_eod(dt.datetime(2026, 12, 15, 20, 50, tzinfo=D.UTC)).day == 16          # 満期まで 15 分を切ったら翌日
    assert D.next_eod(dt.datetime(2026, 12, 15, 23, 0, tzinfo=D.UTC)) == dt.datetime(2026, 12, 16, 21, 0, tzinfo=D.UTC)
    assert [s[0] for s in D.due_specs(n)] == ["night02", "night02_fix"] and D.due_specs(dt.datetime(2026, 12, 15, 12, 0, tzinfo=D.UTC)) == []
    assert [s[0] for s in D.due_specs(dt.datetime(2026, 12, 15, 0, 54, tzinfo=D.UTC))] == ["nakane"] and len(D.due_specs(n, all_=True)) == len(D.SPECS)

def test_body_and_row():
    n = dt.datetime(2026, 12, 15, 17, 0, tzinfo=D.UTC)
    b = D.body_for("frxUSDJPY", "CALL", ("eod",), n); assert b["date_expiry"] == int(dt.datetime(2026, 12, 15, 21, 0, tzinfo=D.UTC).timestamp()) and "duration" not in b
    b = D.body_for("frxUSDJPY", "PUT", ("min", 15), n); assert b["duration"] == 15 and b["duration_unit"] == "m" and "date_expiry" not in b
    r = D.row_for(n, "night02", "frxUSDJPY", "CALL", {"proposal": {"ask_price": 10.0, "payout": 17.85, "spot": 161.4, "date_expiry": b_exp(n), "validation_params": {"payout": {"max": "100.00"}, "stake": {"min": "0.50"}}}})
    assert r[8] == 1.785 and r[5] == 240 and r[10] == "100.00" and r[-1] == ""
    assert "nope" in D.row_for(n, "x", "s", "CALL", {"error": {"message": "nope"}})[-1] and D.row_for(n, "x", "s", "CALL", None)[-1] == "no response"

def b_exp(n): return int(dt.datetime(2026, 12, 15, 21, 0, tzinfo=D.UTC).timestamp())

def test_ref_minutes():
    assert D.ref_minutes(("eod",)) == 240 and D.ref_minutes(("min", 15)) == 25 and D.ref_minutes(("min", 60)) is None and len(D.COLS) == 15
def test_fix_ref():
    assert D.ref_minutes(("min", 60, 240)) == 240 and D.ref_minutes(("min", 15)) == 25 and D.ref_minutes(("min", 60)) is None
    assert D.body_for("frxUSDJPY", "CALL", ("min", 360, 240), dt.datetime(2026, 12, 15, 15, 0, tzinfo=D.UTC))["duration"] == 360
