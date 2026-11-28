"""Regression for rendering date labels on manual year-to-date charts."""
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from report_charts import build_series, create_chart

class YearToDateChartTests(unittest.TestCase):
    def setUp(self):
        tz = ZoneInfo("Europe/Kyiv")
        start = datetime(2026, 7, 1, tzinfo=tz)
        end = datetime(2026, 11, 28, tzinfo=tz)
        hour = int(start.timestamp() * 1000)
        self.data = {
            "report_type": "year_to_date",
            "timezone": "Europe/Kyiv",
            "start": start.isoformat(),
            "end": end.isoformat(),
            "raw": {"energy": {"sensor.test_energy": [
                {"start": hour, "end": hour + 3600000, "change": 1.0},
            ]}, "measurements": {}},
        }

    def test_ytd_chart_renders_without_key_error(self):
        result = create_chart(
            self.data, "Generation", "kWh",
            [("sensor.test_energy", "Solar", "#EAB308")],
            source="energy", metric="change", chart_type="bar",
            language="en",
        )
        self.assertIn("html", result)
        self.assertIn("image", result)
        self.assertIn("plotly", result["html"].lower())
        self.assertTrue(result["image"].startswith("data:image/png;base64,"))

    def test_monthly_chart_grouping_for_year_to_date(self):
        series = build_series(self.data, "sensor.test_energy", "energy", "change")
        self.assertEqual(len(series), 5)  # July through November
        # A month with missing hours must not be mislabeled as a full total.
        self.assertTrue(series.isna().all())

if __name__ == "__main__":
    unittest.main()
