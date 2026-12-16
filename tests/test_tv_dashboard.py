import sys,unittest
from datetime import datetime, timezone, timedelta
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
    def test_phase_allowlist_and_units(self):
        now=datetime(2026,12,15,10,tzinfo=timezone.utc)
        def row(entity,value,unit,age=0,**extra):
            return {"entity_id":entity,"state":value,"attributes":{"unit_of_measurement":unit,"private":"hidden"},
                    "last_updated":(now-timedelta(seconds=age)).isoformat(),**extra}
        rows=[
            row("sensor.inverter_load_l1_power","245","W"),
            row("sensor.inverter_load_l2_power","0.368","kW"),
            row("sensor.inverter_load_l3_power","0.000593","MW"),
            row("sensor.inverter_grid_l1_voltage","233.3","V"),
            row("sensor.inverter_grid_l2_voltage","217.3","V"),
            row("sensor.inverter_grid_l3_voltage","225.7","V"),
            row("sensor.inverter_grid_frequency","50.1","Hz"),
            row("sensor.private_power","123456","W"),
        ]
        out=d.electrical_data({r["entity_id"]:r for r in rows},now)
        self.assertEqual(out["phases"],{
            "l1":{"load_power_w":245.0,"grid_voltage_v":233.3},
            "l2":{"load_power_w":368.0,"grid_voltage_v":217.3},
            "l3":{"load_power_w":593.0,"grid_voltage_v":225.7}})
        self.assertEqual(out["grid_frequency_hz"],50.1)
        self.assertNotIn("hidden",str(out))
        self.assertNotIn("123456",str(out))

    def test_phase_stale_and_invalid_values_are_unknown(self):
        now=datetime(2026,12,15,10,tzinfo=timezone.utc)
        fresh=now.isoformat()
        stale=(now-timedelta(minutes=16)).isoformat()
        byid={
            "sensor.inverter_load_l1_power":{"state":"50","attributes":{"unit_of_measurement":"W"},"last_updated":stale},
            "sensor.inverter_load_l2_power":{"state":"nan","attributes":{"unit_of_measurement":"W"},"last_updated":fresh},
            "sensor.inverter_load_l3_power":{"state":"0","attributes":{"unit_of_measurement":"W"},"last_updated":stale,"last_reported":fresh},
            "sensor.inverter_grid_l1_voltage":{"state":"230","attributes":{"unit_of_measurement":"kW"},"last_updated":fresh},
            "sensor.inverter_grid_l2_voltage":{"state":"-1","attributes":{"unit_of_measurement":"V"},"last_updated":fresh},
            "sensor.inverter_grid_l3_voltage":{"state":"0","attributes":{"unit_of_measurement":"V"},"last_updated":fresh},
            "sensor.inverter_grid_frequency":{"state":True,"attributes":{"unit_of_measurement":"Hz"},"last_updated":fresh},
        }
        out=d.electrical_data(byid,now)
        self.assertEqual(out["phases"]["l1"],{"load_power_w":None,"grid_voltage_v":None})
        self.assertEqual(out["phases"]["l2"],{"load_power_w":None,"grid_voltage_v":None})
        self.assertEqual(out["phases"]["l3"],{"load_power_w":0.0,"grid_voltage_v":0.0})
        self.assertIsNone(out["grid_frequency_hz"])
        self.assertEqual(d.electrical_data({},now)["phases"]["l1"],{"load_power_w":None,"grid_voltage_v":None})

    def test_electrical_data_is_additive(self):
        electrical={"phases":{"l1":{"load_power_w":245,"grid_voltage_v":233.3}},"grid_frequency_hz":50}
        site={"grid":"online","daily":{"date":d.local_day()},"electrical":electrical}
        with patch("device_api.payload",return_value={"timestamp":"t","metrics":{"home":{"value":2,"unit":"kW"}}}),patch.object(d,"cached",side_effect=[site,None,None]):
            out=d.dashboard()
        self.assertEqual(out["dashboard"]["electrical"],electrical)
        self.assertEqual(out["metrics"]["home"]["value"],2)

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
        self.assertIsNone(out["dashboard"]["electrical"])
