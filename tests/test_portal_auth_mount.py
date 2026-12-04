"""Regression tests for a missing portal Basic Auth credentials file."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PortalAuthMountTests(unittest.TestCase):
    def test_missing_auth_file_not_automatically_created_as_directory(self):
        compose = (ROOT / "compose.portal.yaml").read_text(encoding="utf-8")
        self.assertIn("source: ./secrets/web_htpasswd", compose)
        self.assertIn("target: /etc/nginx/auth/users", compose)
        self.assertIn("create_host_path: false", compose)
        self.assertNotIn("./secrets/web_htpasswd:/etc/nginx/auth/users:ro", compose)

    def test_setup_script_rejects_directory_with_helpful_message(self):
        script = (ROOT / "scripts/setup_portal_auth.sh").read_text(encoding="utf-8")
        self.assertIn("[[ -d secrets/web_htpasswd ]]", script)
        self.assertIn("rmdir secrets/web_htpasswd", script)
        self.assertIn("htpasswd -B -c secrets/web_htpasswd", script)


if __name__ == "__main__":
    unittest.main()
