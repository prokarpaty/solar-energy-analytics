"""Regression checks for the isolated weather widget and read-only forecast API."""
import importlib.util
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
PORTAL = ROOT / "portal"
SITE = PORTAL / "site"
spec = importlib.util.spec_from_file_location("weather_api", PORTAL / "weather_api.py")
weather = importlib.util.module_from_spec(spec)
spec.loader.exec_module(weather)

def payload():
    return {
        "current": {"temperature_2m": -1.5, "relative_humidity_2m": 89,
                    "apparent_temperature": -4, "weather_code": 2, "wind_speed_10m": 12.1},
        "daily": {
            "time": [f"2026-12-{i:02d}" for i in range(4,12)],
            "weather_code": [0,1,2,3,45,61,71,80],
            "temperature_2m_max": [1]*8,
            "temperature_2m_min": [-3]*8,
            "precipitation_probability_max": [20]*8,
            "sunshine_duration": [3600]*8,
            "shortwave_radiation_sum": [3.1]*8,
            "uv_index_max": [1.2]*8,
        },
    }

class WeatherWidgetTests(unittest.TestCase):
    def test_api_has_eight_daily_days_and_solar_data(self):
        result = weather._forecast(payload())
        self.assertEqual(len(result["days"]), 8)
        self.assertEqual(result["days"][0]["sunshine_hours"], 1.0)
        self.assertEqual(result["days"][0]["solar_radiation_mj"], 3.1)
        self.assertEqual(result["timezone"], "Europe/Kyiv")

    def test_incomplete_forecast_rejected(self):
        obj = payload()
        obj["daily"]["time"].pop()
        with self.assertRaises(ValueError):
            weather._forecast(obj)

    def test_nonfinite_values_never_exposed(self):
        obj = payload()
        obj["current"]["temperature_2m"] = float("nan")
        self.assertIsNone(weather._forecast(obj)["current"]["temperature"])

    def test_weather_isolated_from_live_energy(self):
        app = (PORTAL / "app.py").read_text(encoding="utf-8")
        self.assertIn('path == "/api/weather"', app)
        self.assertIn('path == "/api/live"', app)
        self.assertIn("from weather_api import forecast", app)
        compose = (ROOT / "compose.portal.yaml").read_text(encoding="utf-8")
        self.assertIn("./portal/weather_api.py:/app/portal/weather_api.py:ro", compose)

    def test_widget_placement_and_assets(self):
        page = (SITE / "live.html").read_text(encoding="utf-8")
        self.assertLess(page.index('id="flowTitle"'),page.index('id="weatherPanel"'))
        self.assertLess(page.index('id="batteryTitle"'),page.index('id="weatherPanel"'))
        self.assertLess(page.index('id="weatherPanel"'),page.index('id="energyOverview"'))
        self.assertIn("/assets/weather.js", page)
        self.assertIn("/assets/weather.css", page)
        self.assertIn('id="deyeSolarLink"', page)
        self.assertIn('fetch("/api/live"', page)
        self.assertIn('setInterval(refresh,10000)', page)

    def test_bilingual_and_accessibility(self):
        js = (SITE / "assets/weather.js").read_text(encoding="utf-8")
        css = (SITE / "assets/weather.css").read_text(encoding="utf-8")
        for term in ('solar-language-change','document.documentElement.lang','aria-pressed','weatherSolarBar','forecast.days','/api/weather'):
            self.assertIn(term, js)
        self.assertIn("@media(max-width:550px)", css)
        self.assertIn("prefers-reduced-motion", css)
        self.assertNotIn("localStorage.setItem", js)
        self.assertNotIn("innerHTML", js)

if __name__ == "__main__":
    unittest.main()
