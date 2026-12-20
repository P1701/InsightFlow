import unittest
from pathlib import Path

import pandas as pd

from utils.membership_periods import classify_renewal_outcomes


class RenewalOutcomeTests(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).resolve().parents[1] / "data" / "membership_periods.csv"
        self.data = pd.read_csv(path)

    def report(self, date, **options):
        return classify_renewal_outcomes(
            self.data, as_of_date=date, **options
        ).set_index("period_id")

    def test_all_demo_periods_and_input_preservation(self):
        self.data = self.data.iloc[::-1]
        original = self.data.copy()
        report = self.report("2026-12-19")
        pd.testing.assert_frame_equal(self.data, original)
        expected = {
            "On-time renewal": ["P001", "P002", "P003", "P005", "P012"],
            "Late renewal": ["P009"],
            "Lapsed": ["P007"],
            "Pending": ["P010", "P015"],
            "Not due": ["P004", "P006", "P008", "P011", "P013", "P014",
                        "P016", "P017", "P018"],
        }
        self.assertEqual(report.renewal_outcome.to_dict(),
                         {pid: label for label, ids in expected.items() for pid in ids})
        self.assertFalse(report.is_reactivation.any())

    def test_early_confirmation_and_future_records(self):
        self.assertTrue(self.report("2026-09-01").empty)
        before = self.report("2026-09-30")
        self.assertNotIn("P002", before.index)
        self.assertEqual(before.at["P001", "renewal_outcome"], "Not due")
        booked = self.report("2026-10-01")
        self.assertEqual(booked.at["P001", "renewal_outcome"], "On-time renewal")
        self.assertFalse(booked.at["P001", "renewal_due"])
        self.assertTrue(self.report("2026-10-02").at["P001", "renewal_due"])

    def test_deadline_and_lapse(self):
        for day, outcome in [("2026-11-19", "Pending"), ("2026-11-20", "Lapsed")]:
            report = self.report(day)
            self.assertEqual(report.at["P007", "renewal_outcome"], outcome)
            self.assertEqual(report.at["P007", "renewal_deadline"], pd.Timestamp("2026-11-19"))

    def test_late_confirmation_and_reactivation(self):
        before = self.report("2026-11-19", grace_days=5)
        self.assertEqual(before.at["P009", "renewal_outcome"], "Pending")
        self.assertNotIn("P010", before.index)
        last_day = self.report("2026-11-20", grace_days=6)
        self.assertEqual(last_day.at["P009", "renewal_outcome"], "Late renewal")
        returned = self.report("2026-11-20", grace_days=5)
        self.assertEqual(returned.at["P009", "renewal_outcome"], "Lapsed")
        self.assertTrue(returned.at["P010", "is_reactivation"])
        self.assertEqual(returned.at["P010", "renewal_outcome"], "Not due")

    def test_zero_grace_and_same_day_confirmation(self):
        report = self.report("2026-12-19", grace_days=0)
        self.assertEqual(report.at["P012", "renewal_outcome"], "On-time renewal")
        self.assertEqual(report.at["P015", "renewal_outcome"], "Lapsed")

    def test_invalid_options(self):
        for date in [None, "2026-02-30", "bad"]:
            with self.assertRaises(ValueError):
                self.report(date)
        for grace in [-1, 1.5, True]:
            with self.assertRaises(ValueError):
                self.report("2026-12-19", grace_days=grace)
