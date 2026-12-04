"""Regression coverage for optional portal launch in the top-level installer."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class InstallerPortalLaunchTests(unittest.TestCase):
    def setUp(self):
        self.script = (ROOT / "install.sh").read_text(encoding="utf-8")

    def test_portal_starts_only_when_enabled(self):
        self.assertIn("grep -Eq '^REPORT_WEB_ENABLED=true$' .env", self.script)
        self.assertIn("Start web portal now?", self.script)
        self.assertIn("up -d report-api report-web", self.script)

    def test_portal_auth_is_required(self):
        self.assertIn("! -f secrets/web_htpasswd", self.script)
        self.assertIn("Portal credentials file is missing", self.script)

    def test_shows_link_after_start(self):
        self.assertIn("http://127.0.0.1:${portal_port}/", self.script)
        self.assertIn("http://127.0.0.1:${portal_port}/live.html", self.script)
        self.assertIn('if [[ "$portal_started" == true ]]', self.script)

    def test_scheduler_remains_separate_opt_in(self):
        self.assertIn("Start scheduler?", self.script)
        self.assertIn("bash deploy.sh --start", self.script)
        self.assertLess(self.script.index("Start web portal now?"), self.script.index("Start scheduler?"))


if __name__ == "__main__":
    unittest.main()
