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
            row("sensor.inverter_output_l1_voltage","231.1","V"),
            row("sensor.inverter_output_l2_voltage","231.2","V"),
            row("sensor.inverter_output_l3_voltage","231.3","V"),
            row("sensor.inverter_grid_frequency","50.1","Hz"),
            row("sensor.private_power","123456","W"),
        ]
        out=d.electrical_data({r["entity_id"]:r for r in rows},now)
        self.assertEqual(out["phases"],{
            "l1":{"load_power_w":245.0,"grid_voltage_v":233.3,"output_voltage_v":231.1},
            "l2":{"load_power_w":368.0,"grid_voltage_v":217.3,"output_voltage_v":231.2},
            "l3":{"load_power_w":593.0,"grid_voltage_v":225.7,"output_voltage_v":231.3}})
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
            "sensor.inverter_output_l1_voltage":{"state":"230","attributes":{"unit_of_measurement":"V"},"last_updated":stale},
            "sensor.inverter_output_l2_voltage":{"state":"230","attributes":{"unit_of_measurement":"kW"},"last_updated":fresh},
            "sensor.inverter_output_l3_voltage":{"state":"0","attributes":{"unit_of_measurement":"V"},"last_updated":fresh},
            "sensor.inverter_grid_frequency":{"state":True,"attributes":{"unit_of_measurement":"Hz"},"last_updated":fresh},
        }
        out=d.electrical_data(byid,now)
        self.assertEqual(out["phases"]["l1"],{"load_power_w":None,"grid_voltage_v":None,"output_voltage_v":None})
        self.assertEqual(out["phases"]["l2"],{"load_power_w":None,"grid_voltage_v":None,"output_voltage_v":None})
        self.assertEqual(out["phases"]["l3"],{"load_power_w":0.0,"grid_voltage_v":0.0,"output_voltage_v":0.0})
        self.assertIsNone(out["grid_frequency_hz"])
        self.assertEqual(d.electrical_data({},now)["phases"]["l1"],{"load_power_w":None,"grid_voltage_v":None,"output_voltage_v":None})

    def test_inverter_output_independent_of_grid_voltage(self):
        now=datetime.now(timezone.utc)
        byid={}
        for phase in (1,2,3):
            for kind,value in (("grid",0),("output",230+phase)):
                byid[f"sensor.inverter_{kind}_l{phase}_voltage"]={"state":str(value),"attributes":{"unit_of_measurement":"V"},"last_updated":now.isoformat()}
        out=d.electrical_data(byid,now)
        for phase in (1,2,3):
            self.assertEqual(out["phases"][f"l{phase}"]["grid_voltage_v"],0)
            self.assertEqual(out["phases"][f"l{phase}"]["output_voltage_v"],230+phase)

    def test_schedule_source_explicit(self):
        selection=("UA-46","lvivoblenergo","5.2")
        base={"date":d.local_day(),"stale":False,"groups":{"5.2":[]}}
        for source,expected in ((False,False),(True,True),(None,True)):
            with patch("ha_outage.selected_schedule",return_value=dict(base,unofficial=source)):
                self.assertIs(d.schedule_data(selection)["unofficial"],expected)

    def test_electrical_data_is_additive(self):
        electrical={"phases":{"l1":{"load_power_w":245,"grid_voltage_v":233.3}},"grid_frequency_hz":50}
        site={"grid":"online","daily":{"date":d.local_day()},"electrical":electrical}
        with patch("device_api.payload",return_value={"timestamp":"t","metrics":{"home":{"value":2,"unit":"kW"}}}),patch.object(d,"cached",side_effect=[site,None,None]):
            out=d.dashboard()
        self.assertEqual(out["dashboard"]["electrical"],electrical)
        self.assertEqual(out["metrics"]["home"]["value"],2)

    def test_unknown_schedule(self):
        with patch("ha_outage.selected_schedule",return_value={"stale":True,"groups":{"5.2":[]}}):
            self.assertIsNone(d.schedule_data()["intervals"])
    def test_empty_confirmed_schedule(self):
        with patch("ha_outage.selected_schedule",return_value={"date":d.local_day(),"stale":False,"groups":{"5.2":[]}}):
            self.assertEqual(d.schedule_data()["intervals"],[])
    def test_dashboard_no_private_state(self):
        with patch("device_api.payload",return_value={"timestamp":"t","metrics":{}}),patch.object(d,"cached",return_value=None):
            out=d.dashboard()
        self.assertEqual(out["dashboard"]["grid"],"unknown")
        self.assertIsNone(out["dashboard"]["today"])
        self.assertIsNone(out["dashboard"]["weather"])
        self.assertIsNone(out["dashboard"]["electrical"])


    def test_provider_catalog(self):
        with patch("outage_regions.operators",return_value={"operators":[
            {"id":"provider","name_uk":{"bad":1},"name_en":"Provider","queues":["3.1","3.1","../bad","3.2"]},
            {"id":"../bad","queues":["1"]},
            {"id":"empty","queues":[]}
        ]}):
            rows=d.provider_catalog("UA-46")
        self.assertEqual(rows[0]["queues"],d.LVIV_GROUPS)
        self.assertEqual(rows[1],{"id":"provider","name_uk":"provider","name_en":"Provider","queues":["3.1","3.2"]})
        self.assertEqual(len(rows),2)

    def test_live_query_validation(self):
        with patch.object(d,"dashboard") as dashboard:
            for query in ("region=UA-46", "region=INVALID&operator=lvivoblenergo&group=5.2",
                          "region=UA-46&operator=../secret&group=5.2",
                          "region=UA-46&operator=lvivoblenergo&group=", "catalog=regions&catalog=regions",
                          "catalog=operators&region=bad", "catalog=regions&other=x"):
                with self.subTest(query=query),self.assertRaises(ValueError):
                    d.live_query(query)
            dashboard.assert_not_called()
            d.live_query("region=UA-46&operator=lvivoblenergo&group=4.2")
            dashboard.assert_called_once_with(("UA-46","lvivoblenergo","4.2"))
        self.assertEqual(len(d.live_query("catalog=regions")["regions"]),25)

    def test_selected_schedule_only(self):
        selection=("UA-46","lvivoblenergo","1.2")
        result={"date":d.local_day(),"stale":False,"groups":{"5.2":[[1,2]],"1.2":[[600,720]]}}
        with patch("ha_outage.selected_schedule",return_value=result) as schedule:
            out=d.schedule_data(selection)
            schedule.assert_called_once_with(*selection)
            self.assertEqual(out["intervals"],[[600,720]])
            self.assertEqual(out["group"],"1.2")
        with patch("ha_outage.selected_schedule") as schedule:
            self.assertIsNone(d.schedule_data(("UA-46","lvivoblenergo","999")))
            schedule.assert_not_called()

    def test_other_provider_requires_catalog_membership(self):
        selection=("UA-30","operator","2.1")
        with patch.object(d,"provider_catalog",return_value=[]),patch("ha_outage.selected_schedule") as schedule:
            self.assertIsNone(d.schedule_data(selection))
            schedule.assert_not_called()
        rows=[{"id":"operator","name_uk":"Оператор","name_en":"Operator","queues":["2.1"]}]
        with patch.object(d,"provider_catalog",return_value=rows),patch("ha_outage.selected_schedule",return_value={
            "date":d.local_day(),"stale":False,"groups":{"2.1":[]}}) as schedule:
            self.assertEqual(d.schedule_data(selection)["intervals"],[])
            schedule.assert_called_once_with(*selection)

    def test_selection_separated_cache_keys(self):
        with patch("device_api.payload",side_effect=lambda: {"metrics":{}}),patch.object(d,"cached",return_value=None) as cached:
            for group in ("5.2","1.1"):
                selection=("UA-46","lvivoblenergo",group)
                out=d.dashboard(selection)["dashboard"]
                self.assertEqual(out["outage_selection"]["group"],group)
                self.assertIsNone(out["outage"])
            keys=[call.args[0] for call in cached.call_args_list]
            self.assertIn(("schedule","UA-46","lvivoblenergo","5.2"),keys)
            self.assertIn(("schedule","UA-46","lvivoblenergo","1.1"),keys)

    def test_dynamic_cache_bounded(self):
        with patch.object(d,"CACHE",{}),patch.object(d.OUTAGE_POOL,"submit") as submit,patch.object(d.POOL,"submit"):
            for i in range(100):
                d.cached(("schedule",i),lambda: None,60,180)
            self.assertEqual(submit.call_count,d.MAX_CACHE_ENTRIES-2)
            d.cached("site",lambda: None,10,45)
            d.cached("weather",lambda: None,60,180)
            self.assertEqual(len(d.CACHE),d.MAX_CACHE_ENTRIES)
