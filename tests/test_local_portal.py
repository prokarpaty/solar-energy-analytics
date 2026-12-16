"""Read-only Nginx report portal: local archive tests."""
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("report_portal", ROOT / "portal/app.py")
portal = importlib.util.module_from_spec(spec)
spec.loader.exec_module(portal)

class LocalPortalTests(unittest.TestCase):
    def test_periods(self):
        self.assertEqual(portal.TYPES, ("daily", "weekly", "monthly", "quarterly", "yearly"))

    def test_reports_visible_without_symlinks_or_private_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            folder=root/"daily"
            folder.mkdir()
            valid="solar-daily-2026-11-27_2026-11-27.pdf"
            (folder/valid).write_bytes(b"%PDF-1.7")
            (folder/"solar-daily-2026-11-26_2026-11-26.pdf").symlink_to(folder/valid)
            (folder/"secrets.txt").write_text("do not serve")
            with patch.object(portal,"REPORTS",root):
                results=portal.list_reports()
            self.assertEqual(len(results),1)
            self.assertEqual(results[0]["filename"],valid)
            self.assertEqual(results[0]["url"],"/report/daily/"+valid)

    def test_readonly_api_config_only_exposes_language(self):
        import io
        import json
        import os
        from unittest.mock import patch

        class Request(portal.Handler):
            path = "/api/config"
            def __init__(self):
                self.wfile = io.BytesIO()
                self.headers = {}
                self.response_headers = []
            def send_headers(self, code, mime, size):
                self.response_headers.append((code, mime, size))
        for value, expected in (("uk","uk"),("en","en"),("invalid","en")):
            request=Request()
            with patch.dict(os.environ,{"REPORT_LANGUAGE":value}):
                portal.Handler.do_GET(request)
            self.assertEqual(json.loads(request.wfile.getvalue()),{"language":expected})
            self.assertEqual(request.response_headers[0][0],200)

    def test_reject_other_filenames(self):
        self.assertFalse(portal.NAME.fullmatch("../secrets/ha_token"))
        self.assertFalse(portal.NAME.fullmatch("myfile.html"))
        self.assertTrue(portal.NAME.fullmatch("solar-yearly-2025-01-01_2025-12-31.html"))

if __name__ == "__main__":
    unittest.main()
