"""Regression tests for report storage permissions after archival migration."""
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "report_storage_check", ROOT / "installer/report_storage_check.py"
)
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

class ReportStorageCheckTests(unittest.TestCase):
    def test_new_installation_with_no_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(checker.check_report_directories(tmp, os.getuid(), os.getgid()), [])

    def test_private_archive_is_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            reports = Path(tmp) / "reports"
            daily = reports / "daily"
            daily.mkdir(parents=True, mode=0o700)
            reports.chmod(0o700)
            self.assertEqual(checker.check_report_directories(tmp, os.getuid(), os.getgid()), [])

    def test_migrated_775_archive_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            reports = Path(tmp) / "reports"
            daily = reports / "daily"
            daily.mkdir(parents=True)
            reports.chmod(0o775)
            daily.chmod(0o775)
            errors = checker.check_report_directories(tmp, os.getuid(), os.getgid())
            self.assertEqual(len(errors), 2)
            self.assertTrue(all("775" in error for error in errors))
            self.assertEqual(daily.stat().st_mode & 0o777, 0o775, "check must be read-only")

    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "reports").symlink_to(Path(tmp) / "other")
            self.assertTrue(checker.check_report_directories(tmp, os.getuid(), os.getgid()))

    def test_mismatched_owner_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            reports = Path(tmp) / "reports"
            reports.mkdir(mode=0o700)
            self.assertTrue(checker.check_report_directories(tmp, os.getuid()+9000, os.getgid()))

    def test_only_uid_gid_read_from_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = Path(tmp) / ".env"
            env.write_text("SMTP_PASSWORD=never-echo\nAPP_UID=1000\nAPP_GID=1000\n")
            self.assertEqual(checker.read_app_identity(env), (1000, 1000))
            with self.assertRaises(ValueError):
                checker.read_app_identity(Path(tmp) / "missing")

if __name__ == "__main__":
    unittest.main()
