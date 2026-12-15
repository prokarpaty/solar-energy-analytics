"""Tests for the Home Assistant portal's independent schedule preferences."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import scheduler_store as store


class WebSchedulerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "settings.sqlite"
        self.yaml = Path(self.temp.name) / "schedule.yaml"
        self.yaml.write_text("""
timezone: Europe/Kyiv
scheduler:
  check_interval_seconds: 60
  statistics_delay_minutes: 10
  retry_interval_minutes: 15
  max_attempts: 5
  catch_up: true
  catch_up_days: 7
reports:
  daily: {enabled: true, send_time: '08:00'}
  weekly: {enabled: true, send_time: '09:00'}
  monthly: {enabled: true, send_time: '10:00'}
  quarterly: {enabled: false, send_time: '11:00'}
  yearly: {enabled: true, send_time: '12:00'}
""")
        patcher = patch.multiple(store, DB_PATH=self.db, YAML_PATH=self.yaml)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_yaml_default_and_readonly_worker(self):
        original = store.load_config()
        self.assertEqual(original["reports"]["daily"]["send_time"], "08:00")
        self.assertFalse(self.db.exists())

    def test_save_reload_and_audit(self):
        original = store.public_config()
        self.assertEqual(original["revision"], 0)
        payload = {key: original[key] for key in ("revision","timezone","language","scheduler","reports")}
        payload["reports"] = dict(payload["reports"])
        payload["reports"]["daily"] = {"enabled": True, "send_time": "05:00"}
        update = store.save_config(payload)
        self.assertEqual(update["revision"], 1)
        self.assertEqual(store.load_config()["reports"]["daily"]["send_time"], "05:00")
        self.assertEqual(len(store.history()), 1)
        self.assertEqual(store.history()[0]["new_values"]["revision"], 1)

    def test_concurrent_edit_conflict(self):
        payload = store.public_config()
        payload = {key: payload[key] for key in ("revision","timezone","language","scheduler","reports")}
        store.save_config(payload)
        with self.assertRaises(store.ConflictError):
            store.save_config(payload)
        self.assertEqual(len(store.history()), 1)

    def test_reject_invalid_times_and_types(self):
        config = store.public_config()
        payload = {key: config[key] for key in ("revision","timezone","language","scheduler","reports")}
        for value in ("24:00", "5:00", "23:60", "05:00:00", "05:00\nSQL"):
            changed = dict(payload, reports={**payload["reports"],"daily":{"enabled":True,"send_time":value}})
            with self.subTest(value=value), self.assertRaises(ValueError):
                store.validate(changed)
        changed = dict(payload, scheduler={**payload["scheduler"],"max_attempts":True})
        with self.assertRaises(ValueError):
            store.validate(changed)

    def test_next_execution_and_disabled_reports(self):
        config = store.public_config()
        self.assertIsNotNone(config["next_execution"]["daily"])
        self.assertIsNone(config["next_execution"]["quarterly"])

    def test_no_changes_to_job_history(self):
        store.public_config()
        self.assertFalse((Path(self.temp.name) / "scheduler.sqlite").exists())

    def test_unified_navigation(self):
        for path in ("index.html","live.html","scheduler.html"):
            text = (ROOT / "portal/site" / path).read_text()
            header = text.split("</header>", 1)[0]
            self.assertNotIn('href="/scheduler.html"', header)
            self.assertIn('settings-navigation.js', text)
        navigation = (ROOT / "portal/site/assets/settings-navigation.js").read_text()
        self.assertIn("a.href='/settings.html'", navigation)
        self.assertIn("navSettings", navigation)
        self.assertIn("solar-language-change",
                      (ROOT / "portal/site/assets/scheduler.js").read_text())


if __name__ == "__main__":
    unittest.main()
