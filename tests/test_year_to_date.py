"""Manual year-to-date reporting must exclude future days and remain unscheduled."""
import sys
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

sys.path.insert(0,str(Path(__file__).resolve().parents[1] / "scripts"))
with patch.object(Path, "read_text", return_value="{}"):
    import ha_client as ha
from report_validation import validate_metadata, ReportValidationError

TZ = ZoneInfo("Europe/Kyiv")

class YearToDateTests(unittest.TestCase):
    def test_completed_days_only(self):
        start,end=ha.get_period("year_to_date",datetime(2026,11,28,tzinfo=TZ),date(2026,7,1))
        self.assertEqual((start.date(),end.date()),(date(2026,7,1),date(2026,11,28)))
        self.assertLess(len(ha.expected_hours(start,end)),8784)

    def test_invalid_start_dates(self):
        for start in (date(2025,7,1),date(2026,11,28),date(2027,1,1)):
            with self.assertRaises(ValueError):
                ha.get_period("year_to_date",datetime(2026,11,28,tzinfo=TZ),start)

    def test_existing_yearly_unchanged(self):
        start,end=ha.get_period("yearly",datetime(2026,11,28,tzinfo=TZ))
        self.assertEqual((start.date(),end.date()),(date(2025,1,1),date(2026,1,1)))

    def test_ytd_metadata(self):
        start,end=ha.get_period("year_to_date",datetime(2026,11,28,tzinfo=TZ),date(2026,7,1))
        data={"report_type":"year_to_date","start":start.isoformat(),
              "end":end.isoformat(),"timezone":"Europe/Kyiv",
              "generated_at":datetime(2026,11,28,14,tzinfo=TZ).isoformat()}
        first,last,hours=validate_metadata(data)
        self.assertGreater(hours,0)
        self.assertLess(hours,8784)
        invalid=dict(data,end=datetime(2027,1,1,tzinfo=TZ).isoformat())
        with self.assertRaises(ReportValidationError):
            validate_metadata(invalid)

    def test_portal_yearly_archive(self):
        from unittest.mock import patch as mocked
        import importlib.util
        spec=importlib.util.spec_from_file_location("report_portal",Path(__file__).resolve().parents[1]/"portal/app.py")
        app=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(app)
        self.assertTrue(app.NAME.fullmatch("solar-year_to_date-2026-07-01_2026-11-27.pdf"))
        self.assertFalse(app.NAME.fullmatch("solar-year_to_date-../../etc/passwd.pdf"))

if __name__=="__main__":
    unittest.main()
