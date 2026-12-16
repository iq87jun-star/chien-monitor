"""garmin/ のテスト(Garmin・Discord には繋がない)。  python -m unittest -v  (garmin/ で実行)"""

import unittest
from datetime import date, timedelta

from analyze import (
    acwr_label,
    analyze,
    format_report,
    intensity_distribution,
    is_hard,
    load_summary,
    recovery,
)
from fetch import fetch_all, normalize_activity, normalize_day, normalize_lactate, normalize_races

TODAY = date(2026, 12, 9)


def day(n: int) -> str:
    return (TODAY - timedelta(days=n)).isoformat()


def act(n, load=100, zones=(600, 2400, 300, 0, 0), anaerobic=0.5, minutes=55, km=10.0):
    return {
        "date": day(n),
        "type": "running",
        "name": "ラン",
        "minutes": minutes,
        "km": km,
        "load": load,
        "aerobic_te": 3.0,
        "anaerobic_te": anaerobic,
        "zones": list(zones),
        "vo2max": 52,
    }


def steady(weeks=4, per_week=4, load=100):
    """28日間、毎週同じ量を走った人"""
    return [act(w * 7 + d, load=load) for w in range(weeks) for d in (1, 3, 5, 6)[:per_week]]


GOOD_DAY = {"hrv": 60, "hrv_low": 50, "hrv_high": 70, "rhr": 50, "sleep_score": 80, "sleep_hours": 7.5, "readiness": 70}


def days_with(today_vals=None, rhr=50):
    d = {day(i): {"rhr": rhr} for i in range(1, 15)}
    d[day(0)] = {**GOOD_DAY, **(today_vals or {})}
    return d


class LoadTest(unittest.TestCase):
    def test_steady_training_is_appropriate(self):
        s = load_summary(steady(), TODAY)
        self.assertAlmostEqual(s["acwr"], 1.0)
        self.assertEqual(acwr_label(s["acwr"]), "適正")

    def test_spike_is_flagged(self):
        acts = steady() + [act(2, load=300), act(4, load=300)]
        s = load_summary(acts, TODAY)
        self.assertGreater(s["acwr"], 1.5)
        r = analyze(acts, days_with(), TODAY)
        self.assertIn("休養", r["plan"]["title"])
        self.assertTrue(any("急に増えて" in x for x in r["plan"]["advice"]))

    def test_this_mornings_workout_is_not_counted(self):
        self.assertEqual(load_summary([act(0, load=999)], TODAY)["acute"], 0)

    def test_missing_load_falls_back_to_zone_trimp(self):
        a = act(1, load=None, zones=(600, 600, 0, 0, 0))  # 10分×1 + 10分×2
        self.assertEqual(load_summary([a], TODAY)["acute"], 30)

    def test_no_data(self):
        r = analyze([], {}, TODAY)
        self.assertIsNone(r["load"]["acwr"])
        self.assertIn("データ不足", format_report(r))


class IntensityTest(unittest.TestCase):
    def test_too_much_zone3(self):
        acts = [act(i, zones=(0, 1800, 1800, 0, 0)) for i in range(1, 10)]
        dist = intensity_distribution(acts, TODAY)
        self.assertAlmostEqual(dist["mid"], 0.5)
        advice = analyze(acts, days_with(), TODAY)["plan"]["advice"]
        self.assertTrue(any("ゾーン1〜2" in x for x in advice))
        self.assertTrue(any("ゾーン3" in x for x in advice))

    def test_hard_session_detection(self):
        self.assertTrue(is_hard(act(1, anaerobic=2.5)))
        self.assertTrue(is_hard(act(1, anaerobic=0, zones=(0, 0, 0, 400, 300))))
        self.assertFalse(is_hard(act(1)))


class RecoveryTest(unittest.TestCase):
    def test_good_recovery_allows_quality(self):
        acts = [a for a in steady() if a["date"] not in (day(1), day(2))]
        r = analyze(acts, days_with(), TODAY)
        self.assertEqual(r["recovery"]["signals"], [])
        self.assertIn("ポイント練習", r["plan"]["title"])

    def test_after_hard_day_go_easy(self):
        acts = steady() + [act(1, anaerobic=3.0, load=10)]
        self.assertIn("軽め", analyze(acts, days_with(), TODAY)["plan"]["title"])

    def test_multiple_fatigue_signals_mean_rest(self):
        rec = recovery(days_with({"hrv": 40, "rhr": 58}), TODAY)
        self.assertEqual(len(rec["signals"]), 2)
        self.assertEqual(rec["rhr_diff"], 8)
        r = analyze(steady(), days_with({"hrv": 40, "rhr": 58}), TODAY)
        self.assertIn("休養", r["plan"]["title"])

    def test_bad_sleep(self):
        rec = recovery(days_with({"sleep_score": 45}), TODAY)
        self.assertTrue(any("睡眠" in s for s in rec["signals"]))


class ReportTest(unittest.TestCase):
    def test_report_fits_discord(self):
        acts = steady() + [act(1, anaerobic=3.0)] * 30
        text = format_report(analyze(acts, days_with(), TODAY))
        self.assertLessEqual(len(text), 2000)
        self.assertIn("今日のトレーニング", text)
        self.assertIn("昨日の練習", text)


class FetchTest(unittest.TestCase):
    RAW = {
        "startTimeLocal": "2026-12-08 06:30:00",
        "activityType": {"typeKey": "running"},
        "activityName": "朝ラン",
        "duration": 3600.0,
        "distance": 10500.0,
        "averageHR": 145,
        "activityTrainingLoad": 120.5,
        "aerobicTrainingEffect": 3.2,
        "anaerobicTrainingEffect": 0.8,
        "hrTimeInZone_1": 300.0,
        "hrTimeInZone_2": 2700.0,
        "hrTimeInZone_3": 600.0,
        "vO2MaxValue": 53.0,
    }

    def test_normalize_activity(self):
        a = normalize_activity(self.RAW)
        self.assertEqual(a["date"], "2026-12-08")
        self.assertEqual(a["minutes"], 60)
        self.assertEqual(a["km"], 10.5)
        self.assertEqual(a["zones"], [300.0, 2700.0, 600.0, None, None])

    def test_normalize_day(self):
        d = normalize_day(
            {"hrvSummary": {"lastNightAvg": 55, "status": "BALANCED", "baseline": {"balancedLow": 48, "balancedUpper": 66}}},
            {"dailySleepDTO": {"sleepTimeSeconds": 25200, "sleepScores": {"overall": {"value": 82}}}},
            {"restingHeartRate": 48, "bodyBatteryHighestValue": 90},
            [{"score": 75}],
        )
        self.assertEqual(
            d,
            {"hrv": 55, "hrv_status": "BALANCED", "hrv_low": 48, "hrv_high": 66, "rhr": 48,
             "sleep_score": 82, "sleep_hours": 7.0, "readiness": 75, "body_battery": 90},
        )
        self.assertEqual(normalize_day(None, None, None, None), {})

    def test_fetch_all_skips_failing_endpoints(self):
        raw = self.RAW

        class FakeApi:
            def get_activities_by_date(self, start, end):
                return [raw]

            def get_stats(self, d):
                return {"restingHeartRate": 50}

            def get_hrv_data(self, d):
                raise RuntimeError("boom")

            get_sleep_data = get_training_readiness = get_hrv_data
            get_race_predictions = get_lactate_threshold = get_hrv_data

        import fetch

        fetch.time.sleep = lambda s: None
        acts, days = fetch_all(FakeApi(), TODAY)
        self.assertEqual(len(acts), 1)
        self.assertEqual(days[day(0)], {"rhr": 50})
        self.assertEqual(len(days), fetch.DAILY_DAYS)
class FitnessTest(unittest.TestCase):
    def test_normalize_races_and_lactate(self):
        self.assertEqual(
            normalize_races([
                {"calendarDate": day(0), "time5K": 1320, "time10K": 2760, "timeHalfMarathon": 6200, "timeMarathon": 13100},
                {"calendarDate": day(1)},
            ]),
            {day(0): {"race_5k": 1320, "race_10k": 2760, "race_half": 6200, "race_full": 13100}},
        )
        self.assertEqual(normalize_races(None), {})
        lt = {"speed_and_heart_rate": {"speed": 0.3333, "heartRate": 165}, "power": {}}
        self.assertEqual(normalize_lactate(lt), {"lt_hr": 165, "lt_pace": 300})
        self.assertEqual(normalize_lactate({"speed_and_heart_rate": {"speed": 3.3333}})["lt_pace"], 300)
        self.assertEqual(normalize_lactate(None), {})

    def test_report_shows_predictions_trend_and_zones(self):
        d = days_with({"race_5k": 1320, "race_full": 12600, "lt_hr": 165, "lt_pace": 300})
        d[day(30)] = {"race_full": 12900}
        r = analyze(steady(), d, TODAY)
        self.assertEqual(r["fitness"]["races"]["race_full"]["diff"], -300)
        self.assertEqual(r["fitness"]["zones"]["easy_hr"], 140)
        text = format_report(r)
        self.assertIn("フル 3:30:00", text)
        self.assertIn("5km 22:00", text)
        self.assertIn("4週前より -5:00 📈", text)
        self.assertIn("5:00/km前後", text)
        self.assertIn("心拍 157〜165", text)
        self.assertIn("6:00/km〜6:45/km", text)

    def test_no_fitness_data(self):
        self.assertNotIn("走力", format_report(analyze([], {}, TODAY)).replace("VO2max", ""))




if __name__ == "__main__":
    unittest.main()
