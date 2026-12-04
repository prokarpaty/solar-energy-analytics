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
            "sunrise": [f"2026-12-{i:02d}T08:10" for i in range(4,12)],
            "sunset": [f"2026-12-{i:02d}T16:20" for i in range(4,12)],
            "daylight_duration": [29400]*8,
        },
    }

class WeatherWidgetTests(unittest.TestCase):
    def test_api_has_eight_daily_days_and_solar_data(self):
        result = weather._forecast(payload())
        self.assertEqual(len(result["days"]), 8)
        self.assertEqual(result["days"][0]["sunshine_hours"], 1.0)
        self.assertEqual(result["days"][0]["solar_radiation_mj"], 3.1)
        self.assertEqual(result["timezone"], "Europe/Kyiv")
        self.assertEqual(result["days"][0]["sunrise"], "2026-12-04T08:10")
        self.assertEqual(result["days"][0]["sunset"], "2026-12-04T16:20")
        self.assertEqual(result["days"][0]["daylight_seconds"], 29400)

    def test_incomplete_forecast_rejected(self):
        obj = payload()
        obj["daily"]["time"].pop()
        with self.assertRaises(ValueError):
            weather._forecast(obj)

    def test_nonfinite_values_never_exposed(self):
        obj = payload()
        obj["current"]["temperature_2m"] = float("nan")
        self.assertIsNone(weather._forecast(obj)["current"]["temperature"])

    def test_sun_times_are_validated(self):
        obj = payload()
        obj["daily"]["sunrise"][0] = "invalid"
        with self.assertRaises(ValueError):
            weather._forecast(obj)
        obj = payload()
        obj["daily"]["daylight_duration"][0] = -1
        with self.assertRaises(ValueError):
            weather._forecast(obj)

    def test_animated_sun_path_is_accessible_and_bilingual(self):
        html = (SITE / "live.html").read_text(encoding="utf-8")
        js = (SITE / "assets/weather.js").read_text(encoding="utf-8")
        css = (SITE / "assets/weather.css").read_text(encoding="utf-8")
        for label in ("weatherSunCycle", "weatherSunMarker", "weatherSunrise", "weatherSunset",
                      "weatherDaylength", "weatherSunProgress"):
            self.assertIn('id="' + label + '"', html)
        for token in ("function renderSun()", "Europe/Kyiv", "Схід сонця", "Захід сонця",
                      "solarMinute(day.sunrise)", "solarMinute(day.sunset)", "selected", "setInterval"):
            self.assertIn(token, js)
        self.assertIn("@keyframes weather-sun-glow", css)
        self.assertIn("@media(prefers-reduced-motion:reduce)", css)
        self.assertNotIn("innerHTML", js)

    def test_location_validation_and_precision(self):
        self.assertEqual(weather.normalized_coordinates(), weather.COORDS)
        self.assertEqual(weather.normalized_coordinates("49.8397", "24.0297"), (49.84, 24.03))
        for lat, lon in (("nan", "24"), ("91", "24"), ("49", "181"), ("49", None), ("", "24")):
            with self.subTest(lat=lat, lon=lon), self.assertRaises(ValueError):
                weather.normalized_coordinates(lat, lon)

    def test_forecast_uses_upstream_timezone(self):
        data = payload()
        data["timezone"] = "Europe/Paris"
        result = weather._forecast(data, (48.86, 2.35))
        self.assertEqual(result["timezone"], "Europe/Paris")
        self.assertEqual(result["location"], "Detected location")

    def test_location_control_and_backend_upgrade_notice(self):
        html = (SITE / "live.html").read_text(encoding="utf-8")
        js = (SITE / "assets/weather.js").read_text(encoding="utf-8")
        for token in ('id="weatherDetectLocation"', 'id="weatherLocationStatus"'):
            self.assertIn(token, html)
        for token in ("navigator.geolocation.getCurrentPosition", "window.isSecureContext", "detectLocation();",
                      "sunrise and sunset", "encodeURIComponent(coordinates[0])", "timeZone:zone"):
            self.assertIn(token, js)

    def test_detected_location_has_place_name_lookup(self):
        js = (SITE / "assets/weather.js").read_text(encoding="utf-8")
        html = (SITE / "live.html").read_text(encoding="utf-8")
        for token in ("api.bigdatacloud.net/data/reverse-geocode-client", "localityLanguage",
                      "data.city", "data.locality", "data.countryName",
                      "resolvePlaceName(preciseCoordinates", "placeNames[language]"):
            self.assertIn(token, js)
        self.assertIn("weather.js?v=20261204-5", html)
        self.assertIn("coordinates[0].toFixed(2)", js)
        self.assertNotIn("localStorage.setItem", js)

    def test_settlement_resolution_prefers_village_not_district(self):
        js = (SITE / "assets/weather.js").read_text(encoding="utf-8")
        for token in ("function settlementName(data)", "localityInfo?.informative",
                      "localityInfo?.administrative", "districtName",
                      "preciseCoordinates=[lat,lon]", "enableHighAccuracy:true",
                      "settlementName(data)", "Exact settlement not available"):
            self.assertIn(token, js)
        self.assertIn("weather.js?v=20261204-5", (SITE / "live.html").read_text(encoding="utf-8"))

    def test_weather_isolated_from_live_energy(self):
        app = (PORTAL / "app.py").read_text(encoding="utf-8")
        self.assertIn('path == "/api/weather"', app)
        self.assertIn('path == "/api/live"', app)
        self.assertIn("from weather_api import forecast", app)
        self.assertIn("parse_qs(urlsplit(self.path).query", app)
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
