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


def _safe(fn, *args):
    try:
        return fn(*args)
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
    return activities, days
