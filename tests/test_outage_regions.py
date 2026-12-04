"""Offline regression tests for regional outage selector and data safety."""
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "portal"))
import outage_regions as o


class RegionOutageTests(unittest.TestCase):
    def test_all_24_oblasts_and_separate_kyiv_city(self):
        with patch.object(o, "_get", side_effect=OSError("offline")):
            regions = o.regions()["regions"]
        codes = [r["id"] for r in regions]
        self.assertEqual(len(codes), 25)
        self.assertEqual(len(set(codes)), 25)
        self.assertIn("UA-30", codes)
        self.assertIn("UA-32", codes)
        self.assertIn("UA-46", codes)
        self.assertIn("UA-18", codes)

    def test_dynamic_region_slugs(self):
        with patch.object(o, "_get", return_value={"oblasts": [
            {"iso": "UA-46", "slug": "lviv-oblast"},
            {"iso": "UA-30", "slug": "kyiv-city"},
            {"iso": "UA-18", "slug": "zhytomyr-oblast"}]}):
            data = o.regions()["regions"]
        self.assertEqual({r["id"]: r["slug"] for r in data}["UA-30"], "kyiv-city")

    def test_unknown_region_and_unsafe_operator_blocked(self):
        with self.assertRaises(ValueError):
            o.operators("UNKNOWN")
        for bad in ("../admin", "http://test", "", "%2F"):
            with self.assertRaises(ValueError):
                o.group_schedule("UA-46", bad, "1.1")

    def test_dynamic_operator_queues(self):
        payloads = {
            "/oblasts": {"oblasts": [{"iso": "UA-18", "slug": "zhytomyr-oblast"}]},
            "/oblasts/zhytomyr-oblast": {"operators": [
                {"id": "zhytomyrenergo", "name": "Житомиробленерго",
                 "queues": [{"group": "2.1"}, {"group": "1.1"}]}]}}
        with patch.object(o, "_get", side_effect=lambda path: payloads[path]):
            meta = o.operators("UA-18")
        self.assertEqual(meta["operators"][0]["queues"], ["1.1", "2.1"])

    def test_upstream_failure_is_unknown_not_power_on(self):
        with patch.object(o, "_get", side_effect=OSError("offline")):
            r = o.operators("UA-18")
            self.assertFalse(r["available"])
            schedule = o.group_schedule("UA-18", "zhytomyrenergo", "1.1")
        self.assertEqual(schedule["groups"], {})
        self.assertTrue(schedule["stale"])

    def test_explicit_outage_intervals(self):
        slots = {"today": {"outages": [
            {"start": "09:00", "end": "10:30", "state": "off"},
            {"start": "12:00", "end": "14:00", "state": "on"}]}}
        self.assertEqual(o._intervals(slots, date(2026, 12, 4)), [(540, 630)])

    def test_ics_outages_respect_kyiv_local_day(self):
        calendar = (
            "BEGIN:VCALENDAR\r\nVERSION:2.0\r\n"
            "BEGIN:VEVENT\r\nDTSTART:20261204T090000\r\n"
            "DTEND:20261204T103000\r\nEND:VEVENT\r\n"
            "BEGIN:VEVENT\r\nDTSTART:20261204T120000\r\n"
            "DTEND:20261204T140000\r\nSTATUS:CANCELLED\r\n"
            "END:VEVENT\r\nEND:VCALENDAR\r\n"
        )
        self.assertEqual(o._ics_intervals(calendar, date(2026, 12, 4)),
                         [(540, 630)])

    def test_ics_missing_events_means_no_confirmed_schedule(self):
        self.assertEqual(o._ics_intervals(
            "BEGIN:VCALENDAR\nVERSION:2.0\nEND:VCALENDAR",
            date(2026, 12, 4)), [])

    def test_no_unconfirmed_green_timeline(self):
        with patch.object(o, "operators", return_value={"operators": [
            {"id": "testprovider", "name": "Test", "queues": ["1.1"]}]}):
            with patch.object(o, "_get", return_value={"state": "on"}):
                data = o.group_schedule("UA-18", "testprovider", "1.1")
        self.assertEqual(data["groups"], {})
        self.assertTrue(data["stale"])

    def test_real_regional_schema(self):
        payloads = {
            "/oblasts": {"oblasts": [{"iso": "UA-18", "slug": "zhytomyr-oblast"}]},
            "/oblasts/zhytomyr-oblast": {
                "operators": [{"id": "zhytomyroblenergo", "name_uk": "Житомиробленерго", "name_en": "Zhytomyroblenergo", "groups": 12}],
                "groups": [{"operator_id": "zhytomyroblenergo", "group": "1.1"},
                           {"operator_id": "zhytomyroblenergo", "group": "1.2"}]}}
        with patch.object(o, "_get", side_effect=lambda path: payloads[path]):
            op = o.operators("UA-18")["operators"][0]
        self.assertEqual(op["queues"], ["1.1", "1.2"])
        self.assertEqual(op["name_uk"], "Житомиробленерго")

    def test_real_nested_schedule_schema(self):
        from datetime import datetime
        today = datetime.now(o.ZoneInfo("Europe/Kyiv")).date()
        tomorrow = today + o.timedelta(days=1)
        raw = {"group": {"plan_status": "applies",
                         "today": [{"start": f"{today}T11:00:00+02:00", "end": f"{today}T13:00:00+02:00", "kind": "off"}],
                         "tomorrow": [{"start": f"{tomorrow}T12:00:00+02:00", "end": f"{tomorrow}T16:00:00+02:00", "kind": "off"}]},
               "operator": {"stale": False, "updated_at": "example"}}
        with patch.object(o, "operators", return_value={"operators": [{"id": "zhytomyroblenergo", "queues": ["1.1"]}]}):
            with patch.object(o, "_get", return_value=raw):
                data = o.group_schedule("UA-18", "zhytomyroblenergo", "1.1")
        self.assertTrue(data["groups"]["1.1"])
        self.assertTrue(data["tomorrow"]["groups"]["1.1"])
        self.assertFalse(data["stale"])
        self.assertEqual(data["published"], "example")

    def test_adapter_is_mounted_in_portal_container(self):
        compose = (ROOT / "compose.portal.yaml").read_text(encoding="utf-8")
        self.assertIn("./portal/outage_regions.py:/app/portal/outage_regions.py:ro", compose)

    def test_frontend_region_and_queue_controls(self):
        html = (ROOT / "portal/site/live.html").read_text(encoding="utf-8")
        for text in ("scheduleRegion", "scheduleOperator", "scheduleManualGroup",
                     "UA-30", "UA-32", "UA-46", "/api/outage-operators"):
            self.assertIn(text, html)
        self.assertIn("solar-outage-", html)


if __name__ == "__main__":
    unittest.main()
