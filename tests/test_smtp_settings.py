import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import smtp_settings as smtp

class SMTPSettingsTests(unittest.TestCase):
    def test_roundtrip_and_validation(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {
                "SMTP_SETTINGS_FILE": str(Path(directory)/"settings.json"),
                "SMTP_ALLOWED_HOSTS": "smtp.example.com"}):
            config = {"SMTP_ENABLED":"true", "SMTP_HOST":"smtp.example.com",
                "SMTP_PORT":"587","SMTP_ENCRYPTION":"starttls",
                "SMTP_USERNAME":"user","SMTP_FROM":"sender@example.com",
                "SMTP_TO":"recipient@example.com","SMTP_CC":"","password":"test-secret"}
            result = smtp.save(config)
            self.assertNotIn("password", result)
            self.assertTrue(result["password_configured"])
            self.assertEqual(smtp.path().stat().st_mode & 0o777, 0o600)
            self.assertTrue(smtp.enabled())
            smtp.save({**config, "password":""})
            self.assertEqual(smtp.password(smtp.load()), "test-secret")
            with self.assertRaises(ValueError):
                smtp.save({**config,"SMTP_HOST":"localhost"})
            with self.assertRaises(ValueError):
                smtp.save({**config,"SMTP_TO":"x@example.com\r\nBcc:y@example.com"})
            with self.assertRaises(ValueError):
                smtp.save({**config,"SMTP_ENCRYPTION":"none"})

    def test_missing_password_reports_not_configured(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {
                "SMTP_SETTINGS_FILE": str(Path(directory)/"settings.json"),
                "SMTP_PASSWORD_FILE": ""}):
            self.assertFalse(smtp.public()["password_configured"])
            with self.assertRaisesRegex(ValueError, "SMTP password required"):
                smtp.password(smtp.load())
