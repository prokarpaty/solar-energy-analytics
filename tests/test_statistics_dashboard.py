"""Regression checks for the shared Statistics page and archive API."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "portal"))
import statistics_api as api


class StatisticsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.previous = api.ROOT
        api.ROOT = Path(self.temp.name)
        (api.ROOT / "daily").mkdir()

    def tearDown(self):
        api.ROOT = self.previous
        self.temp.cleanup()

    def store(self, day, production=5.0, status="complete"):
        ts = int(datetime.fromisoformat(day + "T12:00:00+02:00").timestamp() * 1000)
        roles = api.ROLES
        energy = {name: {"total": production + i, "status": status}
                  for i, name in enumerate(roles)}
        value = {
            "report_type": "daily", "start": day + "T00:00:00+02:00",
            "energy": energy,
            "raw": {"energy": {
                "sensor.inverter_total_production": [
                    {"start": ts, "change": production}
                ]
            }},
        }
        name = f"solar-daily-{day}_{day}.json"
        (api.ROOT / "daily" / name).write_text(json.dumps(value))

    def test_month_chart_and_hourly_profile(self):
        self.store("2026-12-09", 3)
        self.store("2026-12-11", 6)
        result = api.statistics({"period": ["month"], "date": ["2026-12"]})
        self.assertEqual(result["days_with_reports"], 2)
        self.assertEqual(result["available_days"], ["2026-12-09", "2026-12-11"])
        self.assertEqual(result["history"][-1]["production"], 6)
        self.assertEqual(result["profile_day"], "2026-12-11")
        self.assertEqual(result["profile"][12]["production"], 6)
        self.assertEqual(result["profile"][0]["production"], None)

    def test_incomplete_energy_not_claimed_as_total(self):
        self.store("2026-12-10", status="partial")
        result = api.statistics({"period": ["month"], "date": ["2026-12"]})
        self.assertIsNone(result["history"][0]["consumption"])

    def test_year_totals_and_available_days(self):
        self.store("2026-11-30", 4)
        self.store("2026-12-09", 3)
        result = api.statistics({"period": ["year"], "date": ["2026"]})
        self.assertEqual(len(result["history"]), 2)
        self.assertEqual(result["history"][0]["production"], 4)
        self.assertEqual(result["available_days"], ["2026-11-30", "2026-12-09"])

    def test_current_day_included(self):
        from unittest.mock import patch
        today = datetime.now(api.KYIV).date().isoformat()
        live = {"energy": {"production": {"total": 12.5, "status": "complete"}},
                "raw": {}, "partial": True}
        with patch.object(api, "_current_report", return_value=live):
            result = api.statistics({"period": ["month"], "date": [today[:7]]})
        self.assertEqual(result["profile_day"], today)
        self.assertEqual(result["history"][-1]["production"], 12.5)
        self.assertTrue(result["history"][-1]["partial"])
        self.assertIsNone(result["profile"][-1]["production"])

    def test_live_recorder_modern_metadata(self):
        from unittest.mock import patch, MagicMock
        import types
        now = datetime(2026, 12, 12, 14, 30, tzinfo=api.KYIV)
        start = int(now.replace(hour=0, minute=0).timestamp()*1000)
        ident = "sensor.inverter_total_production"
        soc = "sensor.inverter_battery"
        row = {"start": start, "end": start+3600000, "change": 2.5}
        client = MagicMock()
        client.__enter__.return_value = client
        client.request.return_value = [
            {"statistic_id": ident, "statistics_unit_of_measurement": "kWh", "display_unit_of_measurement": "kWh"},
            {"statistic_id": soc, "statistics_unit_of_measurement": "%", "display_unit_of_measurement": "%"},
        ]
        client.statistics.side_effect = [{ident: [row]}, {soc: [{"start": start, "end": start+3600000, "mean": 81}]}]
        fake = types.SimpleNamespace(HAClient=lambda: client, CONFIG={"energy": {"production": ident}, "battery_bank": {"soc": soc}}, valid_rows=lambda rows, *args: {r["start"]: r for r in rows})
        sys.path.insert(0, str(BASE / "scripts"))
        try:
            with patch.dict(sys.modules, {"ha_client": fake}), patch.dict("os.environ", {"HA_URL": "http://localhost:8123", "HA_TOKEN_FILE": "/unused"}), patch("secret_reader.read_secret", return_value="test"), patch("ha_connection.rest_open") as rest:
                rest.return_value.__enter__.return_value.read.return_value = b"[]"
                profile = api._series(api._today_report(now))
            self.assertEqual(profile[0]["production"], 2.5)
            self.assertEqual(profile[0]["soc"], 81)
            self.assertIsNone(profile[14]["production"])
        finally:
            sys.path.remove(str(BASE / "scripts"))

    def test_recovered_history_preserves_archive(self):
        from unittest.mock import patch
        self.store("2026-12-09", 3)
        ts = int(datetime.fromisoformat("2026-12-08T12:00:00+02:00").timestamp()*1000)
        recovered = {"energy": {"production": {"total": 7, "status": "complete"}},
                     "raw": {"energy": {"sensor.inverter_total_production": [{"start": ts, "change": 2}]}},
                     "partial": True}
        with patch.object(api, "_recover", return_value={"2026-12-08": recovered, "2026-12-09": recovered}), patch.object(api, "_current_report", return_value=None):
            data = api.statistics({"period": ["month"], "date": ["2026-12"], "day": ["2026-12-08"]})
            annual = api.statistics({"period": ["year"], "date": ["2026"]})
        self.assertEqual(data["available_days"], ["2026-12-08", "2026-12-09"])
        self.assertEqual(data["history"][1]["production"], 3)
        self.assertEqual(data["profile"][12]["production"], 2)
        self.assertEqual(annual["history"][0]["production"], 10)
        self.assertEqual(annual["history"][0]["coverage"]["consumption"], 1)
        self.assertTrue(annual["history"][0]["partial"])

    def test_invalid_date_rejected(self):
        for value in ("../../etc", "2026-00", "2026-13", "3000-01"):
            with self.assertRaises(ValueError):
                api.statistics({"period": ["month"], "date": [value]})

    def test_symlink_archive_rejected(self):
        target = Path(self.temp.name) / "outside.json"
        target.write_text("{}")
        path = api.ROOT / "daily" / "solar-daily-2026-12-10_2026-12-10.json"
        path.symlink_to(target)
        self.assertIsNone(api._daily("2026-12-10"))

    def test_shared_frontend_contract(self):
        html = (BASE / "portal/site/statistics.html").read_text()
        js = (BASE / "portal/site/assets/statistics.js").read_text()
        nav = (BASE / "portal/site/assets/template-manager.js").read_text()
        self.assertIn("/api/statistics", js)
        self.assertIn('id="profileChart"', html)
        self.assertIn('id="historyChart"', html)
        self.assertIn('id="energyTable"', html)
        self.assertIn("navStatistics", nav)
        self.assertNotIn('id="flowGraph"', html)


if __name__ == "__main__":
    unittest.main()
