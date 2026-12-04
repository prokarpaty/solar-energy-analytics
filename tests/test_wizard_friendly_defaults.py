"""Regression checks for beginner-friendly setup defaults."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "installer"))
import wizard
from profile_wizard import configure_profile


class FriendlyWizardDefaults(unittest.TestCase):
    def test_private_home_assistant_address_uses_default_port(self):
        self.assertEqual(
            wizard.friendly_ha_url("http://192.168.50.134"),
            "http://192.168.50.134:8123"
        )
        self.assertEqual(
            wizard.friendly_ha_url("http://127.0.0.1"),
            "http://127.0.0.1:8123"
        )

    def test_explicit_ports_and_reverse_proxies_unchanged(self):
        for value in (
            "http://192.168.50.134:8123",
            "https://home.example.org",
            "http://home.example.org",
            "http://192.168.50.134:8123/lovelace",
        ):
            with self.subTest(value=value):
                self.assertEqual(wizard.friendly_ha_url(value), value)

    def test_default_profile_no_panel_count_required(self):
        profile = configure_profile(
            ROOT / "config/installation.example.yaml",
            lang="uk",
            ask=lambda question: "",
            show=lambda _: None,
        )
        self.assertIsNone(profile["equipment"]["solar"]["panel_count"])
        self.assertIsNone(profile["equipment"]["inverter"]["model"])
        self.assertIsNone(profile["equipment"]["battery"]["model"])
        self.assertEqual(profile["equipment"]["battery"]["manufacturer"], "Deye")

    def test_core_equipment_values_still_supported(self):
        def ask(question):
            if "Потужність інвертора" in question:
                return "15"
            if "Потужність сонячних" in question:
                return "23"
            if "Ємність акумуляторів" in question:
                return "36"
            return ""
        profile = configure_profile(
            ROOT / "config/installation.example.yaml",
            lang="uk",
            ask=ask,
            show=lambda _: None,
        )
        self.assertEqual(profile["equipment"]["inverter"]["rated_power_kw"], 15)
        self.assertEqual(profile["equipment"]["solar"]["installed_capacity_kwp"], 23)
        self.assertEqual(profile["equipment"]["battery"]["nominal_capacity_kwh"], 36)

    def test_password_requirement_removed(self):
        source = (ROOT / "installer/wizard.py").read_text(encoding="utf-8")
        self.assertNotIn("min. 12 characters", source)
        self.assertNotIn("12 <= len(portal_password)", source)
        self.assertIn("if not portal_password", source)
        self.assertIn("Passwords do not match. Try again.", source)


if __name__ == "__main__":
    unittest.main()
