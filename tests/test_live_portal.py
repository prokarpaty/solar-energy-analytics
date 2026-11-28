"""Regression tests for live Home Assistant API and report archive.

Uses synthetic data only; never calls a real Home Assistant server.
"""
import contextlib
import http.client
import io
import json
import math
import os
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "portal"))
import app
import live_api


class FakeResponse:
    def __init__(self, data):
        self.data = data

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def read(self, count=-1):
        return self.data if count < 0 else self.data[:count]


def sensor(entity, value, unit="kW", name=None, updated="2026-11-28T17:00:00+00:00"):
    return {
        "entity_id": entity,
        "state": value,
        "last_updated": updated,
        "attributes": {"unit_of_measurement": unit, "friendly_name": name or entity},
    }


class LiveSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.token_file = Path(self.temp.name) / "ha_token"
        self.token_file.write_text("SYNTHETIC_TEST_ONLY\n")
        self.env = patch.dict(os.environ, {
            "HA_URL": "http://ha.local:8123",
            "HA_TOKEN_FILE": str(self.token_file),
        })
        self.env.start()
        self.addCleanup(self.env.stop)
        previous = dict(live_api._CACHE)
        self.addCleanup(lambda: live_api._CACHE.update(previous))
        live_api._CACHE.update(at=0.0, data=None)

    def snapshot(self, records, calls=None):
        calls = calls if calls is not None else []
        def fetch(request, timeout):
            calls.append((request, timeout))
            return FakeResponse(json.dumps(records).encode("utf-8"))
        with patch.object(live_api, "urlopen", side_effect=fetch):
            return live_api.snapshot()

    def test_core_metrics_and_zero_values(self):
        result = self.snapshot([
            sensor("sensor.deye_solar_power_kw", "0"),
            sensor("sensor.deye_house_power_kw", "1.05"),
            sensor("sensor.deye_grid_import_power", "0.01"),
            sensor("sensor.deye_grid_export_power", "0"),
            sensor("sensor.deye_battery_power_kw", "1.2"),
            sensor("sensor.inverter_battery", "48", "%"),
        ])
        self.assertEqual(result["source"], "Home Assistant")
        self.assertEqual(len(result["sensors"]), 6)
        self.assertEqual(result["metrics"]["solar"]["value"], 0)
        self.assertEqual(result["metrics"]["grid_export"]["value"], 0)
        self.assertEqual(result["metrics"]["battery_soc"]["value"], 48)
        self.assertEqual(result["metrics"]["home"]["unit"], "kW")
        self.assertIsNotNone(datetime.fromisoformat(result["timestamp"]))

    def test_absent_sensor_is_null_not_invented(self):
        result = self.snapshot([sensor("sensor.deye_house_power_kw", "0.5")])
        self.assertIsNone(result["metrics"]["solar"])
        self.assertIsNone(result["metrics"]["battery"])
        self.assertIsNone(result["metrics"]["grid_import"])

    def test_missing_invalid_or_unrelated_sensors_excluded(self):
        result = self.snapshot([
            sensor("sensor.deye_solar_power_kw", "unknown"),
            sensor("sensor.deye_house_power_kw", "NaN"),
            sensor("sensor.deye_battery_power_kw", "inf"),
            sensor("sensor.deye_grid_export_power", "-inf"),
            sensor("sensor.test_pressure", "4", "bar"),
            sensor("light.deye_lamp", "2"),
            sensor("sensor.outside_temperature", "21", "°C"),
            sensor("sensor.deye_grid_import_power", "-0.15"),
            {"attributes": {"unit_of_measurement": "kW"}, "state": "2"},
            "bad",
            None,
        ])
        self.assertEqual([s["id"] for s in result["sensors"]],
                         ["sensor.deye_grid_import_power", "sensor.outside_temperature"])
        self.assertEqual(result["metrics"]["grid_import"]["value"], -0.15)

    def test_private_attributes_and_token_never_in_json(self):
        record = sensor("sensor.deye_house_power_kw", 1)
        record["attributes"]["access_token"] = "SUPER_PRIVATE"
        record["attributes"]["password"] = "SECRET_PASSWORD"
        result = self.snapshot([record])
        encoded = json.dumps(result)
        for secret in ("SUPER_PRIVATE", "SECRET_PASSWORD", "SYNTHETIC_TEST_ONLY", "attributes"):
            self.assertNotIn(secret, encoded)
        self.assertEqual(set(result["sensors"][0]), {"id", "name", "value", "unit", "updated"})

    def test_request_authentication_headers_and_timeout(self):
        calls = []
        self.snapshot([sensor("sensor.deye_house_power_kw", 1)], calls)
        req, timeout = calls[0]
        self.assertEqual(req.full_url, "http://ha.local:8123/api/states")
        self.assertEqual(req.get_header("Authorization"), "Bearer SYNTHETIC_TEST_ONLY")
        self.assertEqual(timeout, 8)

    def test_cache_prevents_repeated_fetch(self):
        calls = []
        first = self.snapshot([sensor("sensor.deye_house_power_kw", 1)], calls)
        second = self.snapshot([sensor("sensor.deye_house_power_kw", 5)], calls)
        self.assertIs(first, second)
        self.assertEqual(len(calls), 1)

    def test_cache_does_not_store_failures(self):
        with patch.object(live_api, "urlopen", side_effect=TimeoutError("offline")):
            with self.assertRaises(TimeoutError):
                live_api.snapshot()
        self.assertIsNone(live_api._CACHE["data"])
        self.assertEqual(self.snapshot([sensor("sensor.deye_house_power_kw", "4")])["metrics"]["home"]["value"], 4)

    def test_filters_and_sorts_and_limits(self):
        records = [sensor("sensor.deye_power_%03d" % i, i) for i in range(190)]
        records.reverse()
        result = self.snapshot(records)
        self.assertEqual(len(result["sensors"]), 180)
        ids = [r["id"] for r in result["sensors"]]
        self.assertEqual(ids, sorted(ids))
        self.assertEqual(ids[0], "sensor.deye_power_000")

    def test_malformed_response_rejected(self):
        with patch.object(live_api, "urlopen", return_value=FakeResponse(b'{"not":"a list"}')):
            with self.assertRaises(RuntimeError):
                live_api.snapshot()

    def test_large_response_rejected(self):
        with patch.object(live_api, "urlopen", return_value=FakeResponse(b"x" * 3_000_001)):
            with self.assertRaisesRegex(RuntimeError, "size limit"):
                live_api.snapshot()

    def test_invalid_home_assistant_urls_rejected(self):
        urls = ["", "ftp://ha.local", "http://user:pass@ha.local", "http://ha.local?token=secret",
                "http://ha.local#fragment"]
        for url in urls:
            with self.subTest(url=url), patch.dict(os.environ, {"HA_URL": url}):
                with self.assertRaises(RuntimeError):
                    live_api.snapshot()

    def test_empty_token_rejected(self):
        self.token_file.write_text("")
        with self.assertRaisesRegex(RuntimeError, "authentication"):
            live_api.snapshot()

    def test_non_numeric_values_not_accepted(self):
        for value in ("unknown", "unavailable", None, "", "nan", "inf", "-inf", "1,23", {}, []):
            with self.subTest(value=value):
                self.assertIsNone(live_api._number(value))

    def test_friendly_name_limited_to_100_chars(self):
        result = self.snapshot([sensor("sensor.deye_power", 1, name="x" * 500)])
        self.assertEqual(len(result["sensors"][0]["name"]), 100)


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.patch_root = patch.object(app, "REPORTS", self.root)
        self.patch_root.start()
        self.addCleanup(self.patch_root.stop)

    def create(self, period, filename, content=b"<html>ok</html>"):
        directory = self.root / period
        directory.mkdir(parents=True, exist_ok=True)
        file = directory / filename
        file.write_bytes(content)
        return file

    def test_listing_both_html_pdf_and_ytd(self):
        self.create("daily", "solar-daily-2026-11-26_2026-11-26.html")
        self.create("daily", "solar-daily-2026-11-26_2026-11-26.pdf", b"%PDF-1.4")
        self.create("yearly", "solar-year_to_date-2026-07-01_2026-11-26.html")
        rows = app.list_reports()
        self.assertEqual(len(rows), 3)
        self.assertEqual(set(x["kind"] for x in rows), {"html", "pdf"})
        self.assertTrue(all(x["url"].startswith("/report/") for x in rows))

    def test_only_approved_files_exposed(self):
        self.create("daily", "secret.txt", b"private")
        self.create("daily", "solar-monthly-2026-11-01_2026-11-30.html")
        self.create("daily", "solar-daily-2026-11-26_2026-11-26.json")
        self.create("daily", "solar-daily-2026-11-26_2026-11-26.html")
        self.assertEqual(len(app.list_reports()), 1)

    def test_symlink_is_not_listed(self):
        target = self.root / "secret.txt"
        target.write_text("private")
        directory = self.root / "daily"
        directory.mkdir()
        (directory / "solar-daily-2026-11-26_2026-11-26.html").symlink_to(target)
        self.assertEqual(app.list_reports(), [])

    def test_no_reports_is_empty(self):
        self.assertEqual(app.list_reports(), [])


class ApiHandlerTests(unittest.TestCase):
    def setUp(self):
        from http.server import ThreadingHTTPServer
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.thread.join, 2)
        self.addCleanup(self.server.shutdown)

    def get(self, path):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        try:
            conn.request("GET", path)
            response = conn.getresponse()
            return response.status, dict(response.getheaders()), response.read()
        finally:
            conn.close()

    def test_config_languages_are_restricted(self):
        for env, expected in [("uk", "uk"), ("en", "en"), ("xx", "en")]:
            with self.subTest(env=env), patch.dict(os.environ, {"REPORT_LANGUAGE": env}):
                code, headers, body = self.get("/api/config")
                self.assertEqual(code, 200)
                self.assertEqual(json.loads(body)["language"], expected)
                self.assertEqual(headers["Cache-Control"], "private, no-store")

    def test_live_success_no_credentials_in_response(self):
        payload = {"source": "Home Assistant", "sensors": [], "metrics": {}, "timestamp": "ok"}
        with patch.object(app, "snapshot", return_value=payload):
            code, headers, body = self.get("/api/live")
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(body), payload)
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")

    def test_live_failure_returns_generic_503(self):
        with patch.object(app, "snapshot", side_effect=RuntimeError("Bearer SECRET_TOKEN")):
            code, headers, body = self.get("/api/live")
        self.assertEqual(code, 503)
        self.assertEqual(json.loads(body), {"error": "live_data_unavailable"})
        self.assertNotIn(b"SECRET_TOKEN", body)

    def test_reports_list_api(self):
        with patch.object(app, "list_reports", return_value=[]):
            code, _, body = self.get("/api/reports")
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(body), {"reports": []})

    def test_unknown_and_traversal_routes_denied(self):
        for path in ("/api/secrets", "/report/daily/../secret", "/report/unknown/file.html",
                     "/report/daily/not-a-report.html", "/report/daily/%2e%2e%2fsecrets"):
            with self.subTest(path=path):
                code, _, _ = self.get(path)
                self.assertEqual(code, 404)

    def test_archive_download_content(self):
        with tempfile.TemporaryDirectory() as dirname, patch.object(app, "REPORTS", Path(dirname)):
            directory = Path(dirname) / "daily"
            directory.mkdir()
            content = b"<html><body>synthetic</body></html>"
            (directory / "solar-daily-2026-11-26_2026-11-26.html").write_bytes(content)
            code, headers, body = self.get("/report/daily/solar-daily-2026-11-26_2026-11-26.html")
            self.assertEqual(code, 200)
            self.assertEqual(body, content)
            self.assertIn("text/html", headers["Content-Type"])


if __name__ == "__main__":
    unittest.main()
