"""Garmin Connect からデータを取り、analyze.py が読む形にそろえる。

非公式ライブラリ garminconnect を使う。取れない項目は飛ばして続ける(Garmin 側の変更に備える)。
このリポジトリは公開なので、取った値はログに出さない。
"""

from __future__ import annotations

import time
from datetime import date, timedelta

ACTIVITY_DAYS = 42  # 負荷の計算には 28日、週ごとの表示に余裕を持たせる
DAILY_DAYS = 15  # 回復の指標(今日 + 安静時心拍の基準の 14日)


def _get(obj, *keys):
    for k in keys:
        if obj is None:
            return None
        if isinstance(obj, list):
            obj = obj[k] if isinstance(k, int) and len(obj) > k else None
        else:
            obj = obj.get(k) if isinstance(obj, dict) else None
    return obj


def normalize_activity(a: dict) -> dict:
    zones = [a.get(f"hrTimeInZone_{i}") for i in range(1, 6)]
    dist = a.get("distance")
    return {
        "date": (a.get("startTimeLocal") or "")[:10],
        "type": _get(a, "activityType", "typeKey") or "other",
        "name": a.get("activityName"),
        "minutes": (a.get("duration") or 0) / 60,
        "km": dist / 1000 if dist else None,
        "avg_hr": a.get("averageHR"),
        "load": a.get("activityTrainingLoad"),
        "aerobic_te": a.get("aerobicTrainingEffect"),
        "anaerobic_te": a.get("anaerobicTrainingEffect"),
        "zones": zones if any(z is not None for z in zones) else None,
        "vo2max": a.get("vO2MaxValue"),
    }


def normalize_day(hrv: dict | None, sleep: dict | None, stats: dict | None, readiness) -> dict:
    s = _get(hrv, "hrvSummary") or {}
    sleep_sec = _get(sleep, "dailySleepDTO", "sleepTimeSeconds")
    day = {
        "hrv": s.get("lastNightAvg"),
        "hrv_status": s.get("status"),
        "hrv_low": _get(s, "baseline", "balancedLow"),
        "hrv_high": _get(s, "baseline", "balancedUpper"),
        "rhr": _get(stats, "restingHeartRate"),
        "sleep_score": _get(sleep, "dailySleepDTO", "sleepScores", "overall", "value"),
        "sleep_hours": sleep_sec / 3600 if sleep_sec else None,
        "readiness": _get(readiness, 0, "score") if isinstance(readiness, list) else _get(readiness, "score"),
        "body_battery": _get(stats, "bodyBatteryHighestValue"),
    }
    return {k: v for k, v in day.items() if v is not None}


RACES = {"race_5k": "time5K", "race_10k": "time10K", "race_half": "timeHalfMarathon", "race_full": "timeMarathon"}


def normalize_races(preds) -> dict:
    """レース予想タイム(日ごと)→ {日付: {"race_5k": 秒, ...}}"""
    if isinstance(preds, dict):
        preds = [preds]
    out = {}
    for p in preds or []:
        if not isinstance(p, dict) or not p.get("calendarDate"):
            continue
        v = {k: p[src] for k, src in RACES.items() if p.get(src)}
        if v:
            out[p["calendarDate"][:10]] = v
    return out


def normalize_lactate(lt) -> dict:
    """乳酸閾値 → {"lt_hr": 拍/分, "lt_pace": 秒/km}"""
    sh = _get(lt, "speed_and_heart_rate") or {}
    out = {}
    if sh.get("heartRate"):
        out["lt_hr"] = sh["heartRate"]
    speed = sh.get("speed")
    if speed:
        # Garmin はこの値を 10m/s 単位で返す(0.33 = 3.3m/s)。念のため m/s で来た場合も扱う
        mps = speed * 10 if speed < 1.5 else speed
        out["lt_pace"] = round(1000 / mps)
    return out


def _safe(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except Exception:  # 1項目の失敗で全体を止めない(内容はログに出さない)
        return None


def fetch_all(api, today: date) -> tuple[list[dict], dict]:
    start = (today - timedelta(days=ACTIVITY_DAYS)).isoformat()
    raw = api.get_activities_by_date(start, today.isoformat()) or []
    activities = [normalize_activity(a) for a in raw]
    activities = [a for a in activities if a["date"]]

    days = {}
    for i in range(DAILY_DAYS):
        d = (today - timedelta(days=i)).isoformat()
        # 回復の基準(安静時心拍)は過去日も要るが、HRV・睡眠・レディネスは今日の分だけで足りる
        stats = _safe(api.get_stats, d)
        if i == 0:
            day = normalize_day(
                _safe(api.get_hrv_data, d),
                _safe(api.get_sleep_data, d),
                stats,
                _safe(api.get_training_readiness, d),
            )
        else:
            day = normalize_day(None, None, stats, None)
        if day:
            days[d] = day
        time.sleep(0.3)  # Garmin に負担をかけない

    # 走力: レース予想タイム(4週前と比べるため 35日分を1回で)と乳酸閾値
    races = normalize_races(
        _safe(api.get_race_predictions, (today - timedelta(days=35)).isoformat(), today.isoformat(), "daily")
    )
    if not races:  # 日ごとの取得が使えないときは最新の1件だけ
        latest = _safe(api.get_race_predictions)
        if isinstance(latest, dict) and not latest.get("calendarDate"):
            latest = {**latest, "calendarDate": today.isoformat()}
        races = normalize_races(latest)
    for d, v in races.items():
        days.setdefault(d, {}).update(v)
    lt = normalize_lactate(_safe(api.get_lactate_threshold))
    if lt:
        days.setdefault(today.isoformat(), {}).update(lt)
    return activities, days
