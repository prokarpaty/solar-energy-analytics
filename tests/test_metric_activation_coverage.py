"""Per-metric activation dates do not erase report-period availability or totals."""
import copy
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
with patch.object(Path,"read_text",return_value="{}"):
    from ha_client import summarize_energy
from energy_activation import parse_activation_config, summarize_activation
from report_validation import validate_energy_summary, ReportValidationError
from report_reconciliation import compare_summary

class ActivationCoverageTests(unittest.TestCase):
    def setUp(self):
        self.tz=ZoneInfo("Europe/Kyiv")
        self.start=datetime(2026,8,31,tzinfo=self.tz)
        self.end=datetime(2026,9,4,tzinfo=self.tz)
        first=int(self.start.timestamp()*1000)
        self.rows=[]
        counter=0
        for hour in range(96):
            if hour in (2,3,48):
                continue
            counter+=1
            self.rows.append(dict(
                start=first+hour*3600000,
                end=first+(hour+1)*3600000,
                state=counter,sum=counter,change=1))
        self.first=first
        self.last=int(self.end.timestamp()*1000)

    def test_parse_explicit_dates_and_reject_unknown_roles(self):
        self.assertEqual(parse_activation_config({"energy_start_dates":{
            "grid_export":"2026-09-01"}}),{"grid_export":"2026-09-01"})
        self.assertEqual(parse_activation_config({}),{})
        for value in ("mid-October","2026-10-15T09:00","2026-02-30",0,None):
            with self.assertRaises(ValueError):
                parse_activation_config({"energy_start_dates":{"grid_import":value}})
        with self.assertRaises(ValueError):
            parse_activation_config({"energy_start_dates":{"other":"2026-09-01"}})

    def test_scoped_coverage_and_full_period_remain_separate(self):
        overall=summarize_energy(self.rows,self.start,self.end)
        result=summarize_activation(self.rows,self.start,self.end,"2026-09-01")
        self.assertEqual(overall["expected"],96)
        self.assertEqual(overall["records"],93)
        self.assertEqual(overall["coverage"],96.88)
        self.assertEqual(result["expected_hours"],72)
        self.assertEqual(result["pre_activation_hours"],24)
        self.assertEqual(result["recorded_hours"],71)
        self.assertEqual(result["missing_hours"],1)
        self.assertEqual(result["coverage"],98.61)
        # Early source measurements remain in the authoritative dataset.
        self.assertEqual(len(self.rows),93)

    def test_before_activation_is_out_of_scope(self):
        result=summarize_activation(self.rows,self.start,self.end,"2027-01-01")
        self.assertIsNone(result["coverage"])
        self.assertIsNone(result["effective_start"])
        self.assertEqual(result["expected_hours"],0)
        self.assertEqual(result["pre_activation_hours"],96)

    def test_activation_before_report_counts_entire_period(self):
        result=summarize_activation(self.rows,self.start,self.end,"2026-07-01")
        self.assertEqual(result["expected_hours"],96)
        self.assertEqual(result["pre_activation_hours"],0)

    def test_summarized_metadata_can_be_validated_and_reconciled(self):
        item=summarize_energy(self.rows,self.start,self.end)
        item["activation"]=summarize_activation(self.rows,self.start,self.end,"2026-09-01")
        validate_energy_summary(item,self.first,self.last,96)
        result=copy.deepcopy(item)
        result["activation"]["coverage"]=100
        with self.assertRaises(ReportValidationError):
            validate_energy_summary(result,self.first,self.last,96)
        result=copy.deepcopy(item)
        result["activation"]["configured_start"]="2026-09-02"
        validate_energy_summary(result,self.first,self.last,96)
        # The declared date can be changed only if all underlying counts agree.
        calculated=copy.deepcopy(item)
        calculated["activation"]=summarize_activation(self.rows,self.start,self.end,
                                                     result["activation"]["configured_start"])
        with self.assertRaises(ReportValidationError):
            compare_summary(result,calculated)

    def test_dst_boundary_uses_local_activation_midnight(self):
        start=datetime(2026,10,24,tzinfo=self.tz)
        end=datetime(2026,10,28,tzinfo=self.tz)
        scoped=summarize_activation([],start,end,"2026-10-26",
                                   timezone_name="Europe/Kyiv")
        self.assertEqual(scoped["expected_hours"],48)
        self.assertEqual(scoped["pre_activation_hours"],49)
        self.assertEqual(scoped["effective_start"],
                         "2026-10-26T00:00:00+02:00")
        # Parsing a report from disk yields a fixed-offset tzinfo at the
        # beginning, which must not be propagated into later local dates.
        parsed_start=datetime.fromisoformat(start.isoformat())
        parsed_end=datetime.fromisoformat(end.isoformat())
        parsed=summarize_activation([],parsed_start,parsed_end,
                                     "2026-10-26","Europe/Kyiv")
        self.assertEqual(parsed,scoped)

    def test_existing_summaries_without_activation_remain_valid(self):
        item=summarize_energy(self.rows,self.start,self.end)
        validate_energy_summary(item,self.first,self.last,96)

if __name__ == "__main__":
    unittest.main()
