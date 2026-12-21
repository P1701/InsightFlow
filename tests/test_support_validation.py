import unittest
from io import BytesIO

import pandas as pd
from streamlit.testing.v1 import AppTest

from utils.data_processing import validate_support_data


def fictional_requests():
    return pd.DataFrame({
        "request_id": ["001", "002"],
        "request_date": ["2026-12-01", "2026-12-02"],
        "issue_type": ["Login", "Payment"],
        "resolution_status": [" resolved ", "Follow-up Needed"],
        "duration_minutes": ["0", "12.5"],
    })


class SupportValidationTests(unittest.TestCase):
    def test_valid_data_is_cleaned_without_changing_input(self):
        original = fictional_requests()
        clean, errors = validate_support_data(original)
        self.assertEqual(errors, [])
        self.assertEqual(clean["resolution_status"].tolist(), ["Resolved", "Follow-up Needed"])
        self.assertEqual(clean["duration_minutes"].tolist(), [0, 12.5])
        self.assertEqual(clean["request_date"].iloc[0], pd.Timestamp("2026-12-01", tz="UTC"))
        pd.testing.assert_frame_equal(original, fictional_requests())

    def test_missing_columns_and_empty_table(self):
        data = fictional_requests()
        for column in data:
            clean, errors = validate_support_data(data.drop(columns=column))
            self.assertIsNone(clean)
            self.assertIn(column, errors[0])
        self.assertIsNone(validate_support_data(data.head(0))[0])

    def test_invalid_values(self):
        cases = {
            "request_id": [None, "   ", " 001 "],
            "request_date": [None, "2026-02-30", "bad date"],
            "duration_minutes": [None, "-1", "ten", "inf"],
            "resolution_status": [None, "Unknown"],
        }
        for column, values in cases.items():
            for value in values:
                with self.subTest(column=column, value=value):
                    data = fictional_requests()
                    data.loc[1, column] = value
                    clean, errors = validate_support_data(data)
                    self.assertIsNone(clean)
                    self.assertIn(column, errors[0])
                    self.assertIn("3", errors[0])

    def test_reports_multiple_problems_together(self):
        data = fictional_requests()
        data.loc[1, ["request_id", "duration_minutes"]] = ["001", "-5"]
        _, errors = validate_support_data(data)
        self.assertEqual(len(errors), 2)
        self.assertIn("Rows: 2, 3", errors[0])

    def test_dashboard_uploads_and_recovery(self):
        app = AppTest.from_file("../app.py", default_timeout=15).run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.tabs[0].metric), 3)
        self.assertEqual(len(app.tabs[3].metric), 3)
        excel = BytesIO()
        fictional_requests().to_excel(excel, index=False)
        csv = fictional_requests().to_csv(index=False).encode()
        for name, content, expected in [
            ("bad.csv", b"", "Could not read"),
            ("bad.xlsx", b"broken", "Could not read"),
            ("missing.csv", b"request_id\n001", "Missing required columns"),
            ("negative.csv", csv.replace(b"12.5", b"-1"), "duration_minutes"),
            ("valid.csv", csv, None),
            ("valid.xlsx", excel.getvalue(), None),
        ]:
            with self.subTest(name=name):
                app.file_uploader[0].set_value((name, content, "application/octet-stream")).run()
                self.assertFalse(app.exception)
                if expected:
                    self.assertIn(expected, app.error[0].value)
                    self.assertEqual(len(app.tabs[0].metric), 3)
                    self.assertFalse(app.tabs[3].metric)
                else:
                    self.assertFalse(app.error)
                    self.assertEqual([m.value for m in app.tabs[3].metric[:2]], ["2", "50.0%"])
                    self.assertIn("1 of 2 requests resolved", [c.value for c in app.tabs[3].caption])
                    self.assertTrue(any("1 of 2 requests resolved (50.0%)" in c.value
                                        for c in app.tabs[0].caption))
