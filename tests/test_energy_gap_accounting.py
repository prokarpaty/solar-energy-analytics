"""Energy-quality diagnostics: preserve totals and distinguish bridged from unresolved gaps."""
import copy
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
with patch.object(Path, "read_text", return_value="{}"):
    from ha_client import summarize_energy
from report_validation import validate_energy_summary, ReportValidationError
from report_reconciliation import compare_summary

class EnergyGapAccountingTests(unittest.TestCase):
    def setUp(self):
        self.start = datetime(2026,9,19,tzinfo=timezone.utc)
        self.end = self.start + timedelta(hours=6)
        self.hour = int(self.start.timestamp() * 1000)

    def rows(self, entries):
        return [
            {"start":self.hour + i*3600000,
             "end":self.hour+(i+1)*3600000,
             "sum":value, "change":change}
            for i,value,change in entries
        ]

    def test_internal_gap_bridged_with_valid_cumulative_change(self):
        rows = self.rows([(0,100,1),(1,102,2),(4,109,7),(5,110,1)])
        result = summarize_energy(rows,self.start,self.end)
        self.assertEqual(result["quality"],{
            "bridged_missing_hours":2,
            "unresolved_missing_hours":0,
            "bridged_intervals":1})
        self.assertEqual((result["status"],result["total"],result["coverage"]),
                         ("recovered",11,66.67))
        self.assertEqual(result["observed_change"],11)
        # No fabricated rows or changed hourly coverage.
        self.assertEqual(result["records"],4)

    def test_opening_gap_is_unresolved(self):
        rows=self.rows([(2,100,1),(3,101,1),(4,102,1),(5,103,1)])
        result=summarize_energy(rows,self.start,self.end)
        self.assertEqual(result["quality"]["unresolved_missing_hours"],2)
        self.assertEqual(result["quality"]["bridged_missing_hours"],0)
        self.assertIsNone(result["total"])

    def test_trailing_gap_unresolved(self):
        rows=self.rows([(0,100,1),(1,101,1)])
        result=summarize_energy(rows,self.start,self.end)
        self.assertEqual(result["quality"]["unresolved_missing_hours"],4)

    def test_reset_or_mismatched_change_not_bridged(self):
        for next_sum,next_change in ((90,0),(110,3)):
            rows=self.rows([(0,100,1),(3,next_sum,next_change),(4,111,1),(5,112,1)])
            result=summarize_energy(rows,self.start,self.end)
            self.assertEqual(result["quality"]["bridged_missing_hours"],0)
            self.assertEqual(result["quality"]["unresolved_missing_hours"],2)
            self.assertIsNone(result["total"])

    def test_gap_accounting_cannot_be_tampered(self):
        rows=self.rows([(0,100,1),(1,102,2),(4,109,7),(5,110,1)])
        result=summarize_energy(rows,self.start,self.end)
        first=self.hour
        last=self.hour+6*3600000
        validate_energy_summary(result,first,last,6)
        forged=copy.deepcopy(result)
        forged["quality"]["bridged_missing_hours"]=3
        with self.assertRaises(ReportValidationError):
            validate_energy_summary(forged,first,last,6)
        forged=copy.deepcopy(result)
        forged["quality"]["bridged_missing_hours"]=1
        forged["quality"]["unresolved_missing_hours"]=1
        # Structural validation permits plausible counts; reconciliation must
        # recompute exact values from raw observations and reject forged claims.
        validate_energy_summary(forged,first,last,6)
        with self.assertRaises(ReportValidationError):
            compare_summary(forged,result)

    def test_old_signed_reports_without_quality_are_supported(self):
        result=summarize_energy(self.rows([(0,100,1),(1,101,1),(2,102,1),(3,103,1),(4,104,1),(5,105,1)]),
                                self.start,self.end)
        older=dict(result)
        del older["quality"]
        validate_energy_summary(older,self.hour,self.hour+6*3600000,6)
        compare_summary(older,result)

if __name__=="__main__":
    unittest.main()
