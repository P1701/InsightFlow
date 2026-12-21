import unittest
from pathlib import Path

import pandas as pd

from utils.channel_analytics import calculate_channel_renewal_kpis, merge_membership_sources
from utils.membership_periods import calculate_renewal_kpis


class ChannelAnalyticsTests(unittest.TestCase):
    def setUp(self):
        data = Path(__file__).resolve().parents[1] / "data"
        self.members = pd.read_csv(data / "members.csv")
        self.periods = pd.read_csv(data / "membership_periods.csv")

    def report(self, date="2026-12-19", **options):
        return calculate_channel_renewal_kpis(
            self.periods, self.members, as_of_date=date, **options
        ).set_index("source")

    def test_join_and_input_preservation(self):
        periods, members = self.periods.copy(), self.members.copy()
        merged = merge_membership_sources(self.periods, self.members)
        self.assertEqual(merged.period_id.tolist(), periods.period_id.tolist())
        self.assertEqual(merged.loc[merged.member_id == "M001", "source"].tolist(),
                         ["Email"] * 4)
        self.report()
        pd.testing.assert_frame_equal(self.periods, periods)
        pd.testing.assert_frame_equal(self.members, members)

    def test_bad_relationships_and_sources(self):
        duplicate = pd.concat([self.members, self.members.iloc[:1]])
        with self.assertRaises(pd.errors.MergeError):
            merge_membership_sources(self.periods, duplicate)
        with self.assertRaisesRegex(ValueError, "Unknown member"):
            merge_membership_sources(self.periods, self.members.iloc[1:])
        for value in ["  ", None]:
            self.members.loc[0, "source"] = value
            with self.assertRaisesRegex(ValueError, "source"):
                self.report()

    def test_channel_denominators(self):
        report = self.report()
        fields = ["acquired_members", "eligible", "renewed", "pending", "lapsed",
                  "finalized_eligible", "finalized_renewed"]
        self.assertEqual(report[fields].T.to_dict("list"), {
            "Email": [4, 4, 4, 0, 0, 2, 2],
            "Community Event": [3, 1, 1, 0, 0, 0, 0],
            "Library": [3, 3, 1, 2, 0, 1, 1],
            "Social Media": [2, 1, 0, 0, 1, 1, 0],
        })
        self.assertAlmostEqual(report.at["Library", "renewal_rate"], 1/3)
        self.assertEqual(report.at["Library", "finalized_on_time_rate"], 0)
        self.assertEqual(report.at["Social Media", "finalized_lapse_rate"], 1)
        self.assertTrue(pd.isna(report.at["Community Event", "finalized_renewal_rate"]))

    def test_historical_sources_and_advance_confirmations(self):
        self.assertTrue(self.report("2026-09-01").empty)
        self.members.loc[0, "source"] = " Email "
        self.periods.loc[4, "confirmed_date"] = "2026-09-03"
        early = self.report("2026-09-03")
        self.assertEqual(early.acquired_members.to_dict(), {"Email": 1})
        self.assertTrue(early.renewal_rate.isna().all())
        self.assertEqual(self.report("2026-10-01").eligible.sum(), 0)
        self.assertEqual(self.report("2026-10-02").renewed.sum(), 1)

    def test_deadline_and_historical_confirmation(self):
        before = self.report("2026-11-19")
        after = self.report("2026-11-20")
        self.assertEqual(before.at["Library", "pending"], 1)
        self.assertEqual(after.at["Library", "late"], 1)
        self.assertEqual(before.at["Social Media", "finalized_eligible"], 0)
        self.assertEqual(after.at["Social Media", "finalized_lapsed"], 1)
        self.assertEqual(self.report(grace_days=5).at["Library", "lapsed"], 1)

    def test_expiration_month_keeps_all_acquired_channels(self):
        report = self.report(reporting_month="2026-12")
        self.assertEqual(report.acquired_members.sum(), 12)
        self.assertEqual(report.eligible.sum(), 5)
        self.assertEqual(report.renewed.sum(), 3)
        self.assertTrue(pd.isna(report.at["Social Media", "renewal_rate"]))
        self.assertTrue(report.finalized_renewal_rate.isna().all())
        with self.assertRaises(ValueError):
            self.report(reporting_month="2026-12-19")

    def test_reconcile_with_global_counts(self):
        for date, month, grace in [
            ("2026-09-01", None, 30), ("2026-10-01", None, 30),
            ("2026-11-19", "2026-10", 30), ("2026-11-20", "2026-11", 5),
            ("2026-12-19", "2026-12", 0), ("2026-12-19", None, 30),
        ]:
            with self.subTest(date=date, month=month, grace=grace):
                options = dict(reporting_month=month, grace_days=grace)
                report = self.report(date, **options)
                totals = calculate_renewal_kpis(self.periods, as_of_date=date, **options)
                self.assertEqual(report.open_windows.sum(), totals["open_windows"])
                for basis, prefix in [("provisional", ""), ("finalized", "finalized_")]:
                    for key in ("eligible", "renewed", "on_time", "late", "pending", "lapsed"):
                        self.assertEqual(report[prefix + key].sum(), totals[basis][key])
