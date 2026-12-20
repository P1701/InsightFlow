from pathlib import Path
import unittest

import pandas as pd

from utils.membership_periods import validate_membership_periods


DATA = Path(__file__).resolve().parents[1] / "data"
SNAPSHOT = "2026-12-19"


class MembershipPeriodTests(unittest.TestCase):
    def setUp(self):
        self.members = pd.read_csv(DATA / "members.csv")
        self.periods = pd.read_csv(DATA / "membership_periods.csv")

    def assert_invalid(self, message):
        result, errors = validate_membership_periods(
            self.periods, self.members, as_of_date=SNAPSHOT
        )
        self.assertIsNone(result)
        self.assertIn(message, " ".join(errors))

    def test_complete_snapshot_and_inclusive_end_dates(self):
        shuffled = self.periods.iloc[::-1]
        original = shuffled.copy()
        data, errors = validate_membership_periods(
            shuffled, self.members, as_of_date=SNAPSHOT
        )
        self.assertEqual(errors, [])
        pd.testing.assert_frame_equal(shuffled, original)
        self.assertEqual(len(data), 18)
        self.assertEqual(data.member_id.nunique(), 12)
        self.assertEqual(data.period_id.iloc[0], "P001")
        day = pd.Timestamp(SNAPSHOT)
        active = data.loc[(data.start_date <= day) & (data.end_date >= day), "member_id"]
        self.assertEqual(active.nunique(), 10)
        self.assertIn("M005", active.values)
        self.assertEqual(set(data.member_id) - set(active), {"M003", "M009"})

    def test_invalid_periods(self):
        original = self.periods
        for field, value, message in [
            ("period_id", "P002", "Duplicate period_id"),
            ("period_id", " ", "Missing period_id"),
            ("member_id", None, "Missing member_id"),
            ("member_id", "M999", "Unknown member"),
            ("membership_type", "Weekly", "Invalid membership_type"),
            ("start_date", "2026-02-30", "invalid start_date"),
            ("end_date", None, "invalid end_date"),
            ("confirmed_date", "bad", "invalid confirmed_date"),
            ("start_date", "2026-09-04", "First start"),
            ("end_date", "2026-09-02", "End precedes"),
            ("end_date", "2026-10-03", "Overlapping"),
            ("confirmed_date", "2026-09-04", "Confirmation after start"),
        ]:
            with self.subTest(field=field, value=value):
                self.periods = original.copy()
                self.periods.loc[0, field] = value
                self.assert_invalid(message)

    def test_missing_history_and_required_columns(self):
        self.periods = self.periods[self.periods.member_id != "M003"]
        self.assert_invalid("Missing history for: ['M003']")
        self.periods = self.periods.drop(columns="start_date")
        self.assert_invalid("missing columns: start_date")

    def test_member_keys_and_dates(self):
        self.members.loc[0, "member_id"] = "M002"
        self.assert_invalid("Duplicate member_id")
        self.members.loc[0, "join_date"] = "bad"
        self.assert_invalid("invalid join_date")

    def test_snapshot_reconciliation(self):
        self.members.loc[self.members.member_id == "M009", "status"] = "Active"
        self.assert_invalid("Status mismatch: ['M009']")

    def test_future_confirmation(self):
        self.periods.loc[len(self.periods)] = [
            "P019", "M005", "2026-12-20", "2027-01-19", "2026-12-20", "Monthly"
        ]
        self.assert_invalid("Confirmation after snapshot")
