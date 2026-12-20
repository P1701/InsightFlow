from datetime import date
import unittest

import pyarrow as pa
from streamlit.testing.v1 import AppTest


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.app = AppTest.from_file("../app.py", default_timeout=15).run()
        self.assertFalse(self.app.exception)

    def test_sections_and_tables(self):
        self.assertEqual([tab.label for tab in self.app.tabs], [
            "Overview", "Membership", "Outreach", "Registration Support", "Data Management"
        ])
        overview, membership, outreach, support, management = self.app.tabs
        self.assertEqual(len(overview.metric), 6)
        self.assertEqual(len(management.file_uploader), 1)
        for tab in (membership, outreach, support):
            self.assertEqual(len(tab.expander), 3 if tab is membership else 2)
            for panel in tab.expander:
                self.assertEqual(len(panel.dataframe), 1)

    def test_support_cards_and_partial_month(self):
        app = self.app
        self.assertEqual([m.value for m in app.tabs[3].metric], ["10", "80.0%", "15.5 min"])
        for tab in (app.tabs[0], app.tabs[3]):
            self.assertIn("8 of 10 requests resolved", [c.value for c in tab.caption])
        self.assertIn("provisional", app.metric[2].label)
        self.assertTrue(any("Dec 1–7, 2026 (2) vs Nov 1–7, 2026 (1)" in c.value
                            for c in app.tabs[0].caption))
        # Two December joins through day 7 versus one in the same November window.
        self.assertEqual(app.metric[2].delta, "+100.0% vs Nov 1–7")
        app.selectbox[0].set_value("2026-09").run()
        self.assertFalse(app.exception)
        self.assertTrue(app.metric[2].delta.startswith("N/A"))

    def test_month_scope(self):
        app = self.app
        before = [metric.value for metric in app.metric]
        app.selectbox[0].set_value("2026-11").run()
        self.assertFalse(app.exception)
        after = [metric.value for metric in app.metric]
        self.assertEqual(before[:2] + before[3:], after[:2] + after[3:])
        self.assertEqual(after[2], "4")
        self.assertEqual(app.metric[2].label, "New Members")
        self.assertEqual(app.metric[2].delta, "+33.3% vs previous month")
        self.assertEqual(len(app.tabs[2].dataframe[1].value), 4)
        self.assertEqual(len(app.tabs[1].dataframe[1].value), 12)

    def test_bad_upload_keeps_other_sections_available(self):
        app = self.app
        app.file_uploader[0].set_value(("bad.csv", b"id\n1", "text/csv")).run()
        self.assertFalse(app.exception)
        self.assertTrue(app.tabs[4].error)
        self.assertTrue(app.tabs[3].warning)
        self.assertFalse(app.tabs[3].dataframe)
        self.assertTrue(app.tabs[1].dataframe)
        self.assertTrue(app.tabs[2].dataframe)

    def test_renewal_snapshot_and_monthly_chart(self):
        tab = self.app.tabs[1]
        self.assertEqual(tab.date_input[0].value, date(2026, 12, 19))
        self.assertEqual([m.value for m in tab.metric],
                         ["9", "66.7%", "75.0%", "55.6%", "25.0%", "3"])
        self.assertEqual(len(tab.dataframe[-1].value), 18)
        chart = tab.get("vega_lite_chart")[-1]
        data = pa.ipc.open_stream(chart.proto.datasets[0].data.data).read_all()
        self.assertEqual(data["Month"].to_pylist(), ["Oct 2026", "Nov 2026", "Dec 2026"])
        self.assertEqual(data["Rate"].to_pylist(), [0.5, 1.0, 0.6])
        self.assertEqual(data["Status"].to_pylist(), ["Final", "Final", "Provisional"])

    def test_renewal_cutoff_does_not_change_overview(self):
        app = self.app
        before = [m.value for m in app.tabs[0].metric]
        app.date_input[0].set_value(date(2026, 9, 3)).run()
        self.assertFalse(app.exception)
        tab = app.tabs[1]
        self.assertEqual([m.value for m in tab.metric][:3], ["0", "N/A", "N/A"])
        self.assertEqual(tab.dataframe[-1].value.period_id.tolist(), ["P001"])
        self.assertIn("No renewals", tab.info[0].value)
        self.assertEqual([m.value for m in app.tabs[0].metric], before)
