"""Static safety checks for the opt-in, read-only mail delivery diagnostic."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class DeliveryDiagnosticTests(unittest.TestCase):
    def test_diagnostic_does_not_modify_services(self):
        source = (ROOT / "scripts/diagnose_delivery.py").read_text(encoding="utf-8")
        for forbidden in ('docker("restart"', 'docker("stop"', 'docker("start"',
                          'docker("exec"', 'docker("compose"', 'INSERT INTO',
                          'UPDATE jobs', 'DELETE FROM', 'smtplib.', 'requests.post'):
            self.assertNotIn(forbidden, source)
        self.assertIn('mode=ro', source)
        self.assertIn('classify_error', source)
        self.assertIn('No credentials, recipient addresses, or raw SMTP error messages printed.', source)

    def test_diagnostic_is_in_repo(self):
        self.assertTrue((ROOT / "scripts/diagnose_delivery.py").is_file())


if __name__ == "__main__":
    unittest.main()
