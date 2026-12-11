"""Validate HTML pattern accepted by browsers using Unicode Sets (v flag)."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class OutageGroupHTMLPatternTests(unittest.TestCase):
    def test_queue_pattern_escapes_hyphen_for_unicode_sets(self):
        html = (ROOT / "portal/site/live.html").read_text(encoding="utf-8")
        match = re.search(r'<input\s+id="scheduleManualGroup"[^>]*\bpattern="([^"]+)"', html)
        self.assertIsNotNone(match, "Queue input needs an explicit HTML pattern")
        self.assertEqual(match.group(1), r"[A-Za-z0-9][A-Za-z0-9._\-]*")
        # JavaScript validates group names separately; keep both in sync.
        for example in ("5.2", "36.1", "group_1", "queue-2"):
            self.assertRegex(example, r"\A[A-Za-z0-9][A-Za-z0-9._\-]*\Z")


if __name__ == "__main__":
    unittest.main()
