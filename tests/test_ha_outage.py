"""Regression tests for reusing the working Home Assistant Ukraine Grid schedule."""
import os
import sys
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "portal"))
import ha_outage


class HomeAssistantOutageTests(unittest.TestCase):
    def setUp(self):
        self.today = datetime.now(ZoneInfo("Europe/Kyiv")).date().isoformat()
        ha_outage._CACHE.clear()

    def record(self, *, group="5.2", date=None, stale=False, intervals=None):
        return {
            "entity_id": "sensor.ukraine_grid_ua_46_lvivoblenergo_5_2",
            "state": "scheduled_on",
            "last_updated": self.today + "T12:00:00+02:00",
            "attributes": {
                "region": "UA-46",
                "operator": "lvivoblenergo",
                "group": group,
                "date": date or self.today,
                "stale": stale,
                "groups": {"5.2": [[660, 690]] if intervals is None else intervals},
                "published": "18:39 " + self.today,
            },
        }

    def test_confirmed_today(self):
        data = ha_outage.from_entity(self.record(), "UA-46", "lvivoblenergo", "5.2", self.today)
        self.assertEqual(data["groups"]["5.2"], [[660, 690]])
        self.assertFalse(data["stale"])
        self.assertIn("Home Assistant", data["source"])

    def test_reject_stale_and_wrong_day(self):
        self.assertIsNone(ha_outage.from_entity(self.record(stale=True), "UA-46", "lvivoblenergo", "5.2", self.today))
        self.assertIsNone(ha_outage.from_entity(self.record(date="2026-01-01"), "UA-46", "lvivoblenergo", "5.2", self.today))

    def test_no_outages_is_valid_only_when_explicit(self):
        result = ha_outage.from_entity(self.record(intervals=[]), "UA-46", "lvivoblenergo", "5.2", self.today)
        self.assertEqual(result["groups"]["5.2"], [])
        record = self.record()
        record["attributes"]["groups"] = {}
        self.assertIsNone(ha_outage.from_entity(record, "UA-46", "lvivoblenergo", "5.2", self.today))

    def test_reject_invalid_interval_and_other_group(self):
        self.assertIsNone(ha_outage.from_entity(self.record(intervals=[[900, 800]]), "UA-46", "lvivoblenergo", "5.2", self.today))
        self.assertIsNone(ha_outage.from_entity(self.record(group="3.1"), "UA-46", "lvivoblenergo", "5.2", self.today))

    def test_matching_sensor_queried_and_cached(self):
        with patch.object(ha_outage, "_ha_get", return_value=self.record()) as get:
            first = ha_outage.schedule("UA-46", "lvivoblenergo", "5.2")
            second = ha_outage.schedule("UA-46", "lvivoblenergo", "5.2")
        self.assertEqual(first, second)
        self.assertEqual(get.call_count, 1)
        self.assertIn("/api/states/sensor.ukraine_grid_ua_46_lvivoblenergo_5_2", get.call_args.args[0])

    def test_customized_entity_name_discovered(self):
        custom = self.record()
        custom["entity_id"] = "sensor.ukraine_grid_my_house"
        with patch.object(ha_outage, "_ha_get", side_effect=[ValueError("not found"), [custom]]):
            result = ha_outage.schedule("UA-46", "lvivoblenergo", "5.2")
        self.assertEqual(result["groups"]["5.2"], [[660, 690]])

    def test_nonexistent_schedule_returns_unknown(self):
        with patch.object(ha_outage, "_ha_get", side_effect=ValueError("offline")):
            self.assertIsNone(ha_outage.schedule("UA-46", "lvivoblenergo", "5.2"))

    def test_browser_passes_selected_lviv_group(self):
        html = (ROOT / "portal/site/live.html").read_text(encoding="utf-8")
        self.assertIn('encodeURIComponent(region==="UA-46"?"lvivoblenergo":operator)', html)
        self.assertIn('encodeURIComponent(group)', html)
        compose = (ROOT / "compose.portal.yaml").read_text(encoding="utf-8")
        self.assertIn('./portal/ha_outage.py:/app/portal/ha_outage.py:ro', compose)


    def test_official_ha_metadata_is_preserved(self):
        record=self.record()
        record["attributes"].update(source="https://poweron.loe.lviv.ua/",unofficial=False)
        result=ha_outage.from_entity(record,"UA-46","lvivoblenergo","5.2",self.today)
        self.assertIs(result["unofficial"],False)
        self.assertEqual(result["source_url"],"https://poweron.loe.lviv.ua/")
        with patch.object(ha_outage,"schedule",return_value=result),patch.object(ha_outage,"outage_schedule") as direct:
            self.assertEqual(ha_outage.selected_schedule("UA-46","lvivoblenergo","5.2"),result)
            direct.assert_not_called()
        record["attributes"]["source"]="https://svitlopulse.andrewboyko.name/en/map"
        self.assertIs(ha_outage.from_entity(record,"UA-46","lvivoblenergo","5.2",self.today)["unofficial"],True)

    def test_official_jsonld_and_array_schedules(self):
        today=datetime.now(ZoneInfo("Europe/Kyiv")).date()
        groups="".join(f"<p>Група {i}.{j}. відключень не буде</p>" for i in range(1,7) for j in (1,2))
        html=f"<p>Графік погодинних відключень на {today:%d.%m.%Y}</p>"+groups
        raw=[{"type":"photo-grafic","menuItems":[{"name":"Today","rawHtml":html}]}]
        for payload in (raw,{"hydra:member":raw},{"member":raw}):
            result=ha_outage.parse_schedule(payload,today)
            self.assertEqual(result["groups"]["5.2"],[])
        with self.assertRaises(ValueError):
            ha_outage.parse_schedule({},today)

    def test_official_precedence_and_fallback_provenance(self):
        today=datetime.now(ZoneInfo("Europe/Kyiv")).date().isoformat()
        official={"date":today,"stale":False,"groups":{"5.2":[]}}
        fallback={"date":today,"stale":False,"groups":{"5.2":[[60,120]]},"unofficial":True}
        with patch.object(ha_outage,"outage_schedule",return_value=official) as direct, \
             patch("ha_outage.schedule",return_value=fallback) as other:
            result=ha_outage.selected_schedule("UA-46","lvivoblenergo","5.2")
            self.assertEqual(result["groups"]["5.2"],[])
            self.assertIs(result["unofficial"],False)
            other.assert_called_once_with("UA-46","lvivoblenergo","5.2")
            direct.return_value=dict(official,stale=True)
            self.assertIs(ha_outage.selected_schedule("UA-46","lvivoblenergo","5.2")["unofficial"],True)
            direct.return_value=dict(official,date="2000-01-01")
            self.assertIs(ha_outage.selected_schedule("UA-46","lvivoblenergo","5.2")["unofficial"],True)
            direct.reset_mock()
            self.assertEqual(ha_outage.selected_schedule("UA-30","other","5.2"),fallback)
            direct.assert_not_called()

if __name__ == "__main__":
    unittest.main()
