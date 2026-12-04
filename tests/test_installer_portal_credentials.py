"""Portal credentials wizard: bcrypt, file permissions, no leaked password."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "installer"))
import wizard

PASSWORD = "TEST_SYNTHETIC_PASSWORD_0123456789"


class PortalCredentialsTests(unittest.TestCase):
    def test_real_htpasswd_bcrypt_when_available(self):
        if not shutil.which("htpasswd"):
            self.skipTest("apache2-utils not available")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "web_htpasswd"
            wizard.create_portal_credentials(path, "solaradmin", PASSWORD)
            self.assertTrue(path.is_file())
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            data = path.read_text()
            self.assertTrue(data.startswith("solaradmin:$2"))
            self.assertNotIn(PASSWORD, data)
            verified = subprocess.run(
                ["htpasswd", "-v", "-i", str(path), "solaradmin"],
                input=PASSWORD + "\n", text=True, capture_output=True,
                check=False
            )
            self.assertEqual(verified.returncode, 0)

    def test_not_overwriting_existing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "web_htpasswd"
            path.write_text("original")
            with self.assertRaises(FileExistsError):
                wizard.create_portal_credentials(path, "solaradmin", PASSWORD)
            self.assertEqual(path.read_text(), "original")

    def test_no_secret_in_command_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "web_htpasswd"
            def fake_run(argv, **kwargs):
                self.assertNotIn(PASSWORD, " ".join(argv))
                self.assertEqual(kwargs["input"], PASSWORD + "\n")
                self.assertIn("-B", argv)
                self.assertIn("-i", argv)
                path.write_text("solaradmin:$2b$12$placeholder")
                return subprocess.CompletedProcess(argv, 0)
            with patch.object(wizard.shutil, "which", return_value="/usr/bin/htpasswd"), \\
                 patch.object(wizard.subprocess, "run", side_effect=fake_run):
                wizard.create_portal_credentials(path, "solaradmin", PASSWORD)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_failure_cleans_partial_credentials(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "web_htpasswd"
            def failed_run(argv, **kwargs):
                path.write_text("incomplete")
                return subprocess.CompletedProcess(argv, 1)
            with patch.object(wizard.shutil, "which", return_value="/usr/bin/htpasswd"), \\
                 patch.object(wizard.subprocess, "run", side_effect=failed_run):
                with self.assertRaisesRegex(RuntimeError, "Failed to create"):
                    wizard.create_portal_credentials(path, "solaradmin", PASSWORD)
            self.assertFalse(path.exists())

    def test_wizard_collects_password_only_when_portal_enabled(self):
        source = (ROOT / "installer/wizard.py").read_text(encoding="utf-8")
        self.assertIn('if portal_enabled:', source)
        self.assertIn('create_portal_credentials(auth_file, portal_user, portal_password)', source)
        self.assertIn('confirmation = hidden_input(', source)
        self.assertIn('portal_password != confirmation', source)

if __name__ == "__main__":
    unittest.main()
