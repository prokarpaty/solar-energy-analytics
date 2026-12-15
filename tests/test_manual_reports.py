import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import manual_reports as jobs

class ManualReportsTests(unittest.TestCase):
    def test_queue_recovery_and_unknown_delivery(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{"SMTP_SETTINGS_FILE":str(Path(d)/"settings.json")}):
            data={"period":"monthly","reference":"2025-12-01","language":"uk","email":True}
            ident=jobs.submit(data)["id"]
            self.assertEqual(jobs.claim()["id"],ident)
            jobs.change(ident,"sending","solar-monthly-2025-11-01_2025-11-30")
            jobs.recover()
            self.assertEqual(jobs.history()["jobs"][0]["state"],"unknown")
            self.assertTrue(jobs.blocked("solar-monthly-2025-11-01_2025-11-30"))
            with self.assertRaises(ValueError):
                jobs.submit({**data,"period":"../../etc"})
            with self.assertRaises(ValueError):
                jobs.submit({**data,"reference":"2999-01-01"})

    def test_calendar_date_and_options(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{"SMTP_SETTINGS_FILE":str(Path(d)/"settings.json")}):
            data={"period":"monthly","date":"2025-11-14","language":"en","email":True,"resend":True,"regenerate":True}
            jobs.submit(data)
            job=jobs.claim()
            self.assertEqual(job["reference"],"2025-12-01")
            self.assertEqual(job["resend"],1)
            self.assertEqual(job["regenerate"],1)
            with self.assertRaises(ValueError):
                jobs.submit({**data,"email":False})
            with self.assertRaises(ValueError):
                jobs.submit({**data,"resend":"true"})
    def test_previous_acceptance_metadata(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{"MANUAL_DELIVERY_LOG":str(Path(d)/"email.log")}):
            report="solar-daily-2025-12-01_2025-12-01"
            Path(d,"email.log").write_text("2025-12-02 03:00:00 UTC | SUCCESS | "+report+".json | Message-ID: <test>\n")
            self.assertEqual(jobs.inspect_period("daily","2025-12-01")["previous_acceptance"]["accepted_at"],"2025-12-02T03:00:00Z")
