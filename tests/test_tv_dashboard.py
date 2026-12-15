import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"portal"))
import tv_dashboard as d

class TvDashboardTests(unittest.TestCase):
    def test_site_allowlist(self):
        rows=[{"entity_id":"binary_sensor.inverter_grid","state":"off"},{"entity_id":"sensor.inverter_today_production","state":"1000","attributes":{"unit_of_measurement":"Wh"},"last_updated":"2026-12-15T10:00:00+00:00"},{"entity_id":"sensor.inverter_today_load_consumption","state":"8","attributes":{"unit_of_measurement":"kWh"},"last_updated":"2026-12-14T10:00:00+00:00"},{"entity_id":"sensor.secret","state":"private"}]
        with patch("ha_outage._ha_get",return_value=rows),patch.object(d,"local_day",return_value="2026-12-15"):
            out=d.site_data()
        self.assertEqual(out["grid"],"offline")
        self.assertEqual(out["daily"]["production"],1)
        self.assertIsNone(out["daily"]["consumption"])
        self.assertNotIn("private",str(out))
    def test_unknown_schedule(self):
        with patch("ha_outage.schedule",return_value={"stale":True,"groups":{"5.2":[]}}):
            self.assertIsNone(d.schedule_data()["intervals"])
    def test_empty_confirmed_schedule(self):
        with patch("ha_outage.schedule",return_value={"date":d.local_day(),"stale":False,"groups":{"5.2":[]}}):
            self.assertEqual(d.schedule_data()["intervals"],[])
    def test_dashboard_no_private_state(self):
        with patch("device_api.payload",return_value={"timestamp":"t","metrics":{}}),patch.object(d,"cached",return_value=None):
            out=d.dashboard()
        self.assertEqual(out["dashboard"]["grid"],"unknown")
        self.assertIsNone(out["dashboard"]["today"])
        self.assertIsNone(out["dashboard"]["weather"])
