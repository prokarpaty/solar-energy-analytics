import unittest
from datetime import datetime, timedelta
from portal.weather_api import _forecast

class TestPvWeather(unittest.TestCase):
    def fixture(self):
        start = datetime(2026, 12, 25)
        dates = [(start + timedelta(days=i)).date().isoformat() for i in range(8)]
        daily = {key: [1] * 8 for key in (
            "weather_code", "temperature_2m_max", "temperature_2m_min", "precipitation_probability_max",
            "sunshine_duration", "shortwave_radiation_sum", "uv_index_max")}
        daily.update(time=dates,sunrise=[d+"T08:20" for d in dates],sunset=[d+"T16:28" for d in dates],daylight_duration=[29280]*8)
        hourly = {"time":[(start+timedelta(hours=i)).isoformat(timespec="minutes") for i in range(192)],"cloud_cover":[0]*192}
        return {"timezone":"Europe/Kyiv","current":{},"daily":daily,"hourly":hourly}
    def test_local_to_utc(self):
        raw=self.fixture()
        raw["hourly"]["cloud_cover"][10]=None
        raw["hourly"]["cloud_cover"][11]=101
        f=_forecast(raw)
        self.assertEqual(len(f["pv_cloud_points"]),192)
        self.assertEqual(f["pv_cloud_points"][0][0],int(datetime.fromisoformat("2026-12-24T22:00:00+00:00").timestamp()))
        self.assertEqual(f["days"][0]["start_epoch"],f["pv_cloud_points"][0][0])
        self.assertEqual(f["days"][0]["end_epoch"]-f["days"][0]["start_epoch"],86400)
        self.assertIsNone(f["pv_cloud_points"][10][1])
        self.assertIsNone(f["pv_cloud_points"][11][1])
    def test_missing_hourly_preserves_weather(self):
        raw=self.fixture();del raw["hourly"]
        f=_forecast(raw)
        self.assertEqual(f["pv_cloud_points"],[])
        self.assertEqual(len(f["days"]),8)
    def test_dst_midnight(self):
        raw=self.fixture()
        start=datetime(2027,3,28)
        dates=[(start+timedelta(days=i)).date().isoformat() for i in range(8)]
        raw["daily"].update(time=dates,sunrise=[d+"T06:00" for d in dates],sunset=[d+"T19:00" for d in dates])
        raw["hourly"]={}
        f=_forecast(raw)
        self.assertEqual(f["days"][0]["end_epoch"]-f["days"][0]["start_epoch"],23*3600)
if __name__=="__main__":
    unittest.main()
