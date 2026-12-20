import unittest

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
            self.assertEqual(len(tab.expander), 2)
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
