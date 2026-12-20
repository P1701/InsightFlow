import unittest
from pathlib import Path

import pandas as pd

from utils.membership_periods import calculate_renewal_kpis


class RenewalKpiTests(unittest.TestCase):
    def setUp(self):
        self.data = pd.read_csv(Path(__file__).resolve().parents[1] /
                                "data" / "membership_periods.csv")

    def report(self, day="2026-12-19", month=None, grace=30):
        return calculate_renewal_kpis(self.data, as_of_date=day,
                                      reporting_month=month, grace_days=grace)

    def test_snapshot_counts_periods_and_excludes_open_successes(self):
        original = self.data.copy()
        result = self.report()
        self.assertEqual(result["provisional"], {
            "eligible": 9, "renewed": 6, "on_time": 5, "late": 1,
            "pending": 2, "lapsed": 1, "renewal_rate": 6/9, "on_time_rate": 5/9,
        })
        self.assertEqual(result["finalized"], {
            "eligible": 4, "renewed": 3, "on_time": 2, "late": 1,
            "pending": 0, "lapsed": 1, "renewal_rate": 3/4,
            "on_time_rate": 2/4, "lapse_rate": 1/4,
        })
        self.assertEqual(result["open_windows"], 5)
        pd.testing.assert_frame_equal(self.data, original)

    def test_open_month_and_zero_denominators(self):
        result = self.report(month="2026-12")
        self.assertEqual(result["provisional"]["renewal_rate"], 3/5)
        self.assertIsNone(result["finalized"]["renewal_rate"])
        self.assertIsNone(result["final_monthly_rate"])
        for day in ["2026-09-01", "2026-10-01"]:
            result = self.report(day)
            self.assertEqual(result["provisional"]["eligible"], 0)
            self.assertIsNone(result["provisional"]["renewal_rate"])
            self.assertIsNone(result["finalized"]["lapse_rate"])

    def test_expiration_month_and_inclusive_deadline(self):
        result = self.report("2026-11-19", "2026-10")
        self.assertEqual(result["finalized"]["renewal_rate"], 1)
        self.assertFalse(result["month_final"])
        self.assertIsNone(result["final_monthly_rate"])
        result = self.report("2026-11-20", "2026-10")
        self.assertTrue(result["month_final"])
        self.assertEqual(result["final_monthly_rate"], 0.5)

    def test_future_confirmation_and_early_booking(self):
        before = self.report("2026-11-19", "2026-11")
        after = self.report("2026-11-20", "2026-11")
        self.assertEqual(before["provisional"]["renewal_rate"], 0.5)
        self.assertEqual(after["provisional"]["renewal_rate"], 1)
        self.assertFalse(after["month_final"])
        self.assertEqual(self.report("2026-10-02")["provisional"]["renewed"], 1)

    def test_return_does_not_erase_lapse(self):
        result = self.report("2026-11-20", "2026-11", grace=5)
        self.assertEqual(result["reactivated_members"], 1)
        self.assertEqual(result["finalized"]["lapse_rate"], 0.5)
        self.assertFalse(result["month_final"])
        self.assertEqual(self.report(month="2026-12", grace=5)["reactivated_members"], 0)

    def test_invalid_month(self):
        with self.assertRaises(ValueError):
            self.report(month="2026-12-19")

    def test_upcoming_requires_active_unrenewed_coverage(self):
        self.assertEqual(self.report()["expiring_next_30_days"], 3)
        self.data = self.data[self.data.member_id == "M001"]
        for day, expected in [("2026-09-03", 1), ("2026-10-01", 0),
                              ("2026-12-03", 1), ("2027-01-02", 0)]:
            self.assertEqual(self.report(day)["expiring_next_30_days"], expected)
