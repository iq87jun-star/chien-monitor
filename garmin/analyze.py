"""Garmin のデータから、練習の負荷・強度の配分・回復を見て、今日の練習の目安を出す。

外部とは通信しない(テストしやすいように、取得は fetch.py・送信は coach.py に分けている)。

入力(fetch.py が作る形):
  activities: [{"date": "YYYY-MM-DD", "type": str, "name": str, "minutes": float, "km": float | None,
                "avg_hr": int | None, "load": float | None, "aerobic_te": float | None,
                "anaerobic_te": float | None, "zones": [秒×5] | None, "vo2max": float | None}]
  days: {"YYYY-MM-DD": {"hrv": int, "hrv_status": str, "hrv_low": int, "hrv_high": int,
                        "rhr": int, "sleep_score": int, "sleep_hours": float,
                        "readiness": int, "body_battery": int}}  (どの項目も欠けてよい)

考え方:
  - 負荷: Garmin のトレーニング負荷(EPOC)。無い活動は心拍ゾーンの時間 × ゾーン番号(Edwards の TRIMP)で代わりにする
  - 急性:慢性 負荷比(ACWR)= 直近7日の負荷 ÷ 直近28日の週平均。0.8〜1.3 が目安、1.5 を超えると故障が増えやすい
  - 強度の配分: 28日の心拍ゾーンの時間。持久系はゾーン1〜2 が 8割前後(ポラライズド)が基本
  - 単調さ(Foster): 7日の日ごとの負荷の 平均 ÷ 標準偏差。2 を超えると同じ負荷の繰り返しで疲れが溜まりやすい
  - 回復: HRV(Garmin のベースラインとの比較)、安静時心拍(14日平均との差)、睡眠、トレーニングレディネス
"""

from __future__ import annotations

import statistics
from datetime import date, timedelta

# 回復の判定に使う閾値
RHR_UP_WARN = 5  # 安静時心拍が 14日平均より何拍高いと疲れのサインとみなすか
SLEEP_SCORE_LOW = 60
SLEEP_HOURS_LOW = 6.0
READINESS_LOW = 33  # Garmin の「低い」以下
HARD_ANAEROBIC_TE = 2.0  # 無酸素 TE がこれ以上なら高強度の練習
HARD_ZONE45_MIN = 10  # ゾーン4〜5 がこれ以上(分)なら高強度の練習


def _d(s: str) -> date:
    return date.fromisoformat(s)


def activity_load(a: dict) -> float:
    if a.get("load") is not None:
        return float(a["load"])
    zones = a.get("zones")
    if zones:
        return sum((i + 1) * (sec or 0) / 60 for i, sec in enumerate(zones))
    return 0.0


def is_hard(a: dict) -> bool:
    if (a.get("anaerobic_te") or 0) >= HARD_ANAEROBIC_TE:
        return True
    zones = a.get("zones") or []
    return sum((s or 0) for s in zones[3:5]) / 60 >= HARD_ZONE45_MIN


def daily_loads(activities: list[dict], today: date, n: int) -> list[float]:
    """today を含まない直近 n 日(古い順)の日ごとの負荷。今朝の練習は判断に入れない"""
    loads = [0.0] * n
    for a in activities:
        back = (today - _d(a["date"])).days
        if 1 <= back <= n:
            loads[n - back] += activity_load(a)
    return loads


def load_summary(activities: list[dict], today: date) -> dict:
    d28 = daily_loads(activities, today, 28)
    acute = sum(d28[-7:])
    chronic_week = sum(d28) / 4
    acwr = acute / chronic_week if chronic_week > 0 else None
    last7 = d28[-7:]
    sd = statistics.pstdev(last7)
    monotony = statistics.mean(last7) / sd if sd > 0 else None
    return {
        "acute": acute,
        "chronic_week": chronic_week,
        "acwr": acwr,
        "monotony": monotony,
        "strain": acute * monotony if monotony else None,
    }


def acwr_label(acwr: float | None) -> str:
    if acwr is None:
        return "データ不足"
    if acwr < 0.8:
        return "少なめ(体力が落ち始める)"
    if acwr <= 1.3:
        return "適正"
    if acwr <= 1.5:
        return "やや急増(注意)"
    return "急増(故障リスク高)"


def intensity_distribution(activities: list[dict], today: date, days: int = 28) -> dict | None:
    """ゾーン1〜2 / 3 / 4〜5 の時間の割合"""
    tot = [0.0] * 5
    for a in activities:
        back = (today - _d(a["date"])).days
        if 0 <= back < days and a.get("zones"):
            for i, s in enumerate(a["zones"][:5]):
                tot[i] += s or 0
    total = sum(tot)
    if total < 60 * 60:  # 1時間未満では割合を出さない
        return None
    return {
        "low": (tot[0] + tot[1]) / total,
        "mid": tot[2] / total,
        "high": (tot[3] + tot[4]) / total,
        "hours": total / 3600,
    }


def weekly_volume(activities: list[dict], today: date, weeks: int = 4) -> list[dict]:
    """直近 weeks 週(今日を含む7日ずつ、新しい順)の時間・距離・回数"""
    out = []
    for w in range(weeks):
        hi, lo = w * 7, w * 7 + 6
        acts = [a for a in activities if hi <= (today - _d(a["date"])).days <= lo]
        out.append(
            {
                "start": (today - timedelta(days=lo)).isoformat(),
                "hours": sum(a.get("minutes") or 0 for a in acts) / 60,
                "km": sum(a.get("km") or 0 for a in acts),
                "count": len(acts),
                "load": sum(activity_load(a) for a in acts),
            }
        )
    return out


def recovery(days: dict, today: date) -> dict:
    t = days.get(today.isoformat(), {})
    signals: list[str] = []

    hrv, low = t.get("hrv"), t.get("hrv_low")
    status = (t.get("hrv_status") or "").upper()
    if hrv is not None and low is not None and hrv < low:
        signals.append(f"HRV がベースラインより低い({hrv}ms < {low}ms)")
    elif status in ("LOW", "POOR"):
        signals.append(f"HRV の状態が低い({status})")

    rhr = t.get("rhr")
    past = [
        days[k]["rhr"]
        for k in ((today - timedelta(days=i)).isoformat() for i in range(1, 15))
        if k in days and days[k].get("rhr")
    ]
    rhr_base = statistics.mean(past) if len(past) >= 5 else None
    rhr_diff = rhr - rhr_base if rhr is not None and rhr_base is not None else None
    if rhr_diff is not None and rhr_diff >= RHR_UP_WARN:
        signals.append(f"安静時心拍が普段より +{rhr_diff:.0f}拍")

    ss, sh = t.get("sleep_score"), t.get("sleep_hours")
    if ss is not None and ss < SLEEP_SCORE_LOW:
        signals.append(f"睡眠スコアが低い({ss})")
    elif sh is not None and sh < SLEEP_HOURS_LOW:
        signals.append(f"睡眠が短い({sh:.1f}時間)")

    rd = t.get("readiness")
    if rd is not None and rd <= READINESS_LOW:
        signals.append(f"トレーニングレディネスが低い({rd})")

    return {"today": t, "rhr_base": rhr_base, "rhr_diff": rhr_diff, "signals": signals}


def recent_hard_days(activities: list[dict], today: date, n: int = 2) -> int:
    """昨日までの n 日で高強度の練習をした日数"""
    return len({a["date"] for a in activities if 1 <= (today - _d(a["date"])).days <= n and is_hard(a)})


def recommend(load: dict, dist: dict | None, rec: dict, hard_recent: int) -> dict:
    """今日の練習の目安と、期間を通しての助言"""
    acwr = load["acwr"]
    sig = rec["signals"]
    if len(sig) >= 2 or (acwr is not None and acwr > 1.5):
        today = ("🛌 休養 or ごく軽く", "完全休養か、ゾーン1で20〜30分の散歩・ジョグ程度。疲れのサインが重なっています")
    elif sig or (acwr is not None and acwr > 1.3) or hard_recent >= 1:
        today = ("🚶 軽め(回復走)", "ゾーン1〜2で30〜60分。会話ができるペースで")
    elif acwr is not None and acwr < 0.8:
        today = ("📈 しっかり練習", "回復は良好で負荷が少なめ。ロング走(ゾーン2で長め)かポイント練習で量を戻しましょう")
    else:
        today = ("💪 ポイント練習OK", "インターバル・テンポ走などの高強度か、ゾーン2のロング走。明日は軽めに")

    advice: list[str] = []
    if acwr is not None and acwr > 1.3:
        advice.append("直近1週間の負荷が4週平均より急に増えています。来週は今週と同じか1割減に")
    elif acwr is not None and acwr < 0.8:
        advice.append("負荷が4週平均を下回っています。週の量は1割ずつ戻すのが安全です")
    if dist:
        if dist["low"] < 0.70:
            advice.append(
                f"低強度(ゾーン1〜2)が {dist['low']:.0%} と少なめ。楽な日はもっとゆっくり走り、8割を目安に"
            )
        if dist["mid"] > 0.25:
            advice.append(f"ゾーン3(きつくも楽でもない)が {dist['mid']:.0%}。楽な日と追い込む日の差をはっきりさせると伸びやすい")
        if dist["high"] < 0.05 and dist["hours"] >= 8:
            advice.append("高強度(ゾーン4〜5)がほとんどありません。週1回のインターバルで最大酸素摂取量を刺激しましょう")
    if load["monotony"] is not None and load["monotony"] > 2.0:
        advice.append("毎日同じような負荷が続いています(単調さが高い)。きつい日と楽な日・休養日の差をつけて")
    return {"title": today[0], "detail": today[1], "advice": advice}


def analyze(activities: list[dict], days: dict, today: date) -> dict:
    load = load_summary(activities, today)
    dist = intensity_distribution(activities, today)
    rec = recovery(days, today)
    hard = recent_hard_days(activities, today)
    vo2 = next(
        (a["vo2max"] for a in sorted(activities, key=lambda a: a["date"], reverse=True) if a.get("vo2max")),
        None,
    )
    return {
        "date": today.isoformat(),
        "load": load,
        "acwr_label": acwr_label(load["acwr"]),
        "distribution": dist,
        "weeks": weekly_volume(activities, today),
        "recovery": rec,
        "hard_recent": hard,
        "vo2max": vo2,
        "yesterday": [a for a in activities if (today - _d(a["date"])).days == 1],
        "plan": recommend(load, dist, rec, hard),
    }


def _f(v, fmt="{:.0f}", none="-"):
    return none if v is None else fmt.format(v)


def format_report(r: dict) -> str:
    """Discord に送る文(2000文字以内)"""
    plan, load, rec, t = r["plan"], r["load"], r["recovery"], r["recovery"]["today"]
    lines = [
        f"**🏃 今日のトレーニング({r['date']})**",
        f"## {plan['title']}",
        plan["detail"],
        "",
        "**回復**",
        f"- HRV {_f(t.get('hrv'))}ms(基準 {_f(t.get('hrv_low'))}〜{_f(t.get('hrv_high'))})"
        f" / 安静時心拍 {_f(t.get('rhr'))}(普段 {_f(rec['rhr_base'])})",
        f"- 睡眠 {_f(t.get('sleep_hours'), '{:.1f}')}時間・スコア {_f(t.get('sleep_score'))}"
        f" / レディネス {_f(t.get('readiness'))} / Body Battery {_f(t.get('body_battery'))}",
    ]
    if rec["signals"]:
        lines.append("- ⚠️ " + "、".join(rec["signals"]))
    lines += [
        "",
        "**負荷**",
        f"- 直近7日 {_f(load['acute'])} / 4週の週平均 {_f(load['chronic_week'])}"
        f" → 比 {_f(load['acwr'], '{:.2f}')}({r['acwr_label']})",
    ]
    if load["monotony"] is not None:
        lines.append(f"- 単調さ {load['monotony']:.1f}(2 を超えると疲れが溜まりやすい)")
    d = r["distribution"]
    if d:
        lines.append(
            f"- 28日の強度配分: 低 {d['low']:.0%} / 中 {d['mid']:.0%} / 高 {d['high']:.0%}(計 {d['hours']:.1f}時間)"
        )
    if r["vo2max"]:
        lines.append(f"- VO2max {r['vo2max']:.0f}")
    if r["yesterday"]:
        lines += ["", "**昨日の練習**"]
        for a in r["yesterday"]:
            km = f" {a['km']:.1f}km" if a.get("km") else ""
            te = (
                f" TE 有酸素{a['aerobic_te']:.1f}/無酸素{a.get('anaerobic_te') or 0:.1f}"
                if a.get("aerobic_te") is not None
                else ""
            )
            lines.append(f"- {a.get('name') or a['type']}: {a['minutes']:.0f}分{km}{te} 負荷 {activity_load(a):.0f}")
    lines += ["", "**週ごと(新しい順)**"]
    for w in r["weeks"]:
        lines.append(f"- {w['start']}〜: {w['hours']:.1f}時間 {w['km']:.0f}km {w['count']}回 負荷 {w['load']:.0f}")
    if plan["advice"]:
        lines += ["", "**助言**"] + [f"- {x}" for x in plan["advice"]]
    text = "\n".join(lines)
    return text if len(text) <= 1990 else text[:1987] + "…"
