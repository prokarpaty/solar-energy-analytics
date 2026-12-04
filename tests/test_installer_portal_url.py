"""Ensure clean installs show a usable local portal URL and safe setup steps."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "installer"))
import wizard


class InstallerPortalURLTests(unittest.TestCase):
    def test_ukrainian_local_portal_instructions(self):
        message = wizard.portal_access_instructions("uk")
        self.assertIn("ЛОКАЛЬНИЙ ВЕБПОРТАЛ", message)
        self.assertIn("http://127.0.0.1:8088/", message)
        self.assertIn("http://127.0.0.1:8088/live.html", message)
        self.assertIn("Портал ще НЕ запущено", message)
        self.assertIn("Пароль порталу вже збережено майстром", message)

    def test_english_local_portal_instructions(self):
        message = wizard.portal_access_instructions("en")
        self.assertIn("LOCAL WEB PORTAL", message)
        self.assertIn("http://127.0.0.1:8088/", message)
        self.assertIn("The portal is NOT running yet", message)
        self.assertIn("docker compose -f compose.portal.yaml -p solar-portal up -d report-api report-web", message)

    def test_only_enabled_portals_get_instructions(self):
        source = (ROOT / "installer/wizard.py").read_text(encoding="utf-8")
        self.assertIn("if portal_enabled:\n            ui.message(portal_access_instructions(lang))", source)

if __name__ == "__main__":
    unittest.main()
