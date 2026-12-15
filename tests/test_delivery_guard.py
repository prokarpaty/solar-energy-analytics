"""Regression tests for idempotent report submission."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from send_report import delivery_guard


class DeliveryGuardTests(unittest.TestCase):
    def test_sends_when_no_success_record_exists(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with delivery_guard(
                root / "solar-daily-2026-11-28_2026-11-28.json",
                lock_path=root / "lock",
                history=root / "delivery.log",
            ) as should_send:
                self.assertTrue(should_send)

    def test_skips_after_successful_smtp_submission(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = root / "solar-daily-2026-11-28_2026-11-28.json"
            history = root / "delivery.log"
            history.write_text(
                "SUCCESS | solar-daily-2026-11-28_2026-11-28.json "
                "| Message-ID: <accepted@example.test>\n",
                encoding="utf-8",
            )
            with delivery_guard(
                report, lock_path=root / "lock", history=history,
            ) as should_send:
                self.assertFalse(should_send)

    def test_explicit_resend(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            report=root/"solar-daily-2026-11-28_2026-11-28.json"
            history=root/"delivery.log"
            history.write_text("SUCCESS | "+report.name+" | Message-ID: <accepted@example.test>\n")
            with delivery_guard(report,lock_path=root/"lock",history=history,resend=True) as should_send:
                self.assertTrue(should_send)

    def test_other_reports_do_not_block_delivery(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            history = root / "delivery.log"
            history.write_text(
                "SUCCESS | solar-daily-2026-11-27_2026-11-27.json "
                "| Message-ID: <accepted@example.test>\n",
                encoding="utf-8",
            )
            with delivery_guard(
                root / "solar-daily-2026-11-28_2026-11-28.json",
                lock_path=root / "lock",
                history=history,
            ) as should_send:
                self.assertTrue(should_send)


if __name__ == "__main__":
    unittest.main()
