import unittest
from datetime import date
from unittest.mock import Mock

from garmin_api import GarminError
from health_metrics import read_health_metrics


class HealthMetricsTests(unittest.TestCase):
    def test_weight_normalization_keeps_two_weigh_ins_from_the_same_local_day(self):
        api = Mock()
        api.read.return_value = [
            {"calendarDate": "2026-11-30", "weight": 69000, "bodyFat": 13.8},
            {
                "calendarDate": "2026-12-01", "timestampGMT": 1796164200000,
                "weight": 68950, "bodyFat": 13.7, "bodyWater": 59.4, "muscleMass": 41200,
                "boneMass": 2940, "bmi": 22, "physiqueRating": 5, "visceralFat": 3, "metabolicAge": 25,
            },
            {"calendarDate": "2026-12-01", "timestampGMT": 1796110200000, "weight": 68810, "bodyFat": None},
            {"calendarDate": "2026-12-02", "weight": True, "bodyFat": -1, "bodyWater": float("nan")},
        ]

        metric = read_health_metrics(api, "2026-12-01", "2026-12-06", "body_composition")["body_composition"]

        self.assertEqual(metric["status"], "available")
        self.assertEqual(metric["counts"]["weight_kg"], 2)
        self.assertEqual(metric["counts"]["body_fat_percent"], 1)
        latest, earlier = metric["records"]
        self.assertEqual(latest["date"], "2026-12-01")
        self.assertEqual(latest["weight_kg"], 68.95)
        self.assertEqual(latest["bone_mass_kg"], 2.94)
        self.assertEqual(latest["muscle_mass_kg"], 41.2)
        self.assertEqual(latest["body_water_percent"], 59.4)
        self.assertEqual(latest["visceral_fat_index"], 3)
        self.assertEqual(latest["body_fat_percent"], 13.7)
        self.assertEqual(earlier["date"], latest["date"])
        self.assertNotIn("body_fat_percent", earlier)
        api.read.assert_called_once_with("weight_all", {"startDate": "2026-12-01", "endDate": "2026-12-06"})

    def test_vo2_estimates_use_precision_and_preserve_sport_boundaries(self):
        api = Mock()
        api.read.return_value = [
            {
                "generic": {"calendarDate": "2026-12-04", "vo2MaxPreciseValue": 51.3, "vo2MaxValue": 51, "sport": "RUNNING"},
                "cycling": {"calendarDate": "2026-12-05", "vo2MaxValue": 55},
            },
            {"generic": {"calendarDate": "2026-12-06", "vo2MaxPreciseValue": 51.5, "sport": "INVALID"}},
        ]

        result = read_health_metrics(api, "2026-12-01", "2026-12-06", "vo2_max")["vo2_max"]
        self.assertEqual([row["sport"] for row in result["records"]], ["generic", "cycling", "running"])
        self.assertEqual([row["vo2_max_ml_kg_min"] for row in result["records"]], [51.5, 55, 51.3])
        self.assertEqual(result["counts"]["walking"], 0)

        generic = read_health_metrics(api, "2026-12-01", "2026-12-06", "vo2_max", "generic")["vo2_max"]
        self.assertEqual([row["sport"] for row in generic["records"]], ["generic", "running"])

        running = read_health_metrics(api, "2026-12-01", "2026-12-06", "vo2_max", "RUNNING")["vo2_max"]
        self.assertEqual(len(running["records"]), 1)
        self.assertEqual(running["records"][0]["sport"], "running")
        self.assertNotIn("sport", api.read.call_args.args[1])

    def test_long_history_chunks_without_gaps_and_distinguishes_partial_availability(self):
        api = Mock()
        api.read.side_effect = [GarminError("Garmin data request returned HTTP 404. Not found."), []]

        result = read_health_metrics(api, "2025-12-01", "2026-12-06", "body_composition")["body_composition"]

        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["records"], [])
        first, second = [call.args[1] for call in api.read.call_args_list]
        self.assertEqual((date.fromisoformat(first["endDate"]) - date.fromisoformat(first["startDate"])).days, 363)
        self.assertEqual((date.fromisoformat(second["startDate"]) - date.fromisoformat(first["endDate"])).days, 1)
        self.assertEqual(second["endDate"], "2026-12-06")
        self.assertEqual(result["unavailable_ranges"], [{"start_date": first["startDate"], "end_date": first["endDate"]}])

    def test_missing_metrics_do_not_become_zero_and_access_errors_propagate(self):
        api = Mock()
        api.read.side_effect = [[], GarminError("Garmin data request returned HTTP 404. Not found."), {"fitnessAge": None}]
        result = read_health_metrics(api, "2026-12-01", "2026-12-06")
        self.assertEqual(result["body_composition"]["status"], "no_data")
        self.assertEqual(result["vo2_max"]["status"], "unavailable")
        self.assertEqual(result["fitness_age"]["status"], "no_data")
        api.read.side_effect = GarminError("Garmin token exchange returned HTTP 401. Invalid key.")
        with self.assertRaisesRegex(GarminError, "HTTP 401"):
            read_health_metrics(api, "2026-12-01", "2026-12-06")

    def test_fitness_age_returns_latest_as_of_end_even_before_range_start(self):
        api = Mock()
        api.read.return_value = {"fitnessAge": 24.5, "lastUpdated": "2026-11-27T18:02:23.177", "chronologicalAge": 26}

        result = read_health_metrics(api, "2026-12-01", "2026-12-06", "fitness_age")["fitness_age"]

        self.assertEqual(result, {"status": "available", "as_of_date": "2026-12-06", "records": [
            {"date": "2026-11-27", "fitness_age_years": 24.5},
        ]})
        api.read.assert_called_once_with("fitness_age", {"calendarDate": "2026-12-06", "fullHistoryScan": True})

    def test_invalid_date_or_metric_fails_before_network(self):
        api = Mock()
        for start, end, metric, sport in [
            ("2026-12-07", "2026-12-06", "all", None),
            ("2026-12-01", "2026-12-06", "oxygen", None),
            ("2026-12-01", "2026-12-06", "body_composition", "running"),
        ]:
            with self.subTest(start=start, metric=metric, sport=sport), self.assertRaises(GarminError):
                read_health_metrics(api, start, end, metric, sport)
        api.read.assert_not_called()


if __name__ == "__main__":
    unittest.main()
