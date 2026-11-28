"""Visible partial energy must never masquerade as complete energy totals."""
import copy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from observed_energy import observed_energy, display_energy
from report_security_fixture import create_reference
from installation_config import load_installation
import render_report
from send_report import build_email

class ObservedEnergyTests(unittest.TestCase):
    def test_partial_long_periods_use_measured_sum(self):
        item={"status":"partial","total":None,"observed_change":123.45,
              "records":60,"missing_hours":12,"counter_decreases":0}
        for period in ("monthly","quarterly","yearly"):
            self.assertEqual(display_energy(item,period),(123.45,"observed"))
            self.assertIsNone(item["total"])
        for period in ("daily","weekly"):
            self.assertEqual(display_energy(item,period),(None,"unavailable"))

    def test_never_display_invalid_measured_values(self):
        baseline={"status":"partial","total":None,"observed_change":123.45,
                  "records":60,"missing_hours":12,"counter_decreases":0}
        for changes in ({"observed_change":float("nan")}, {"observed_change":-1},
                        {"observed_change":None},{"observed_change":True},
                        {"counter_decreases":1},{"records":0},{"missing_hours":0},
                        {"status":"unavailable"}):
            item={**baseline,**changes}
            self.assertIsNone(observed_energy(item,"quarterly"))

    def test_complete_totals_unchanged(self):
        item={"status":"complete","total":99.0,"observed_change":99.0,
              "records":24,"missing_hours":0,"counter_decreases":0}
        self.assertEqual(display_energy(item,"monthly"),(99.0,"total"))

    def test_bilingual_renderer_labels_and_complete_safety(self):
        for period,language,label in (
            ("monthly","en","Measured (partial)"),
            ("quarterly","uk","Виміряно (неповні дані)"),
            ("yearly","en","Measured (partial)"),
        ):
            data=create_reference()
            data["report_type"]=period
            item=data["energy"]["production"]
            item.update(status="partial",total=None,observed_change=45.75,
                        counter_decreases=0,missing_hours=2,records=22,coverage=91.67,
                        complete=False,method=None)
            with patch.object(render_report,"CONFIG",{"energy":{}}):
                context=render_report.build_context(data,language,load_installation())
            production=next(row for row in context["energy"] if row["key"]=="production")
            self.assertEqual(production["value_kind"],"observed")
            self.assertEqual(production["value_note"],label)
            self.assertTrue(context["has_observed_energy"])
            self.assertIsNone(data["energy"]["production"]["total"])

    def test_partial_email_explicitly_qualifies_measured_energy(self):
        data={"report_type":"quarterly","start":"2026-07-01T00:00:00+03:00",
              "end":"2026-10-01T00:00:00+03:00","timezone":"Europe/Kyiv",
              "energy":{"production":{"status":"partial","total":None,
                     "observed_change":45.75,"counter_decreases":0,
                     "records":22,"missing_hours":2,"coverage":91.67}}}
        for lang,label in (("en","Measured (partial)"),("uk","Виміряно (неповні дані)")):
            subject,plain,html=build_email(data,lang)
            self.assertIn(label,plain)
            self.assertIn(label,html)
            self.assertIn("45",plain)
        self.assertIsNone(data["energy"]["production"]["total"])

if __name__=="__main__":
    unittest.main()
