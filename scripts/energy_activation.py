"""Explicit per-metric activation dates and scoped historical coverage.

This module does not alter energy totals or the raw historical dataset.
"""
import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

HOUR_MS = 3600000
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}\Z")

def parse_activation_config(config):
    from sensor_validation import ENERGY_ROLES
    raw = config.get("energy_start_dates", {})
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ValueError("energy_start_dates must be a mapping")
    result = {}
    for role, value in raw.items():
        if role not in ENERGY_ROLES:
            raise ValueError("Unknown energy start date role")
        if not isinstance(value, str) or DATE_RE.fullmatch(value) is None:
            raise ValueError("Invalid energy start date; use YYYY-MM-DD")
        try:
            parsed = date.fromisoformat(value)
        except ValueError:
            raise ValueError("Invalid energy start date") from None
        result[role] = parsed.isoformat()
    return result


def summarize_activation(rows, start, end, configured_start, timezone_name=None):
    from ha_client import expected_hours, valid_rows, numeric, assess_energy_gaps
    if type(configured_start) is not str or DATE_RE.fullmatch(configured_start) is None:
        raise ValueError("Invalid configured activation date")
    try:
        activation_date = date.fromisoformat(configured_start)
    except ValueError:
        raise ValueError("Invalid configured activation date") from None

    tz = ZoneInfo(timezone_name) if timezone_name else start.tzinfo
    # The report's timezone (including DST) defines local activation midnight.
    activation = datetime(activation_date.year, activation_date.month,
                          activation_date.day, tzinfo=tz)
    # Compare instants: a start date outside the report must not create
    # a negative range or a pseudo-hour in a completed report.
    effective = max(start, activation)
    report_hours = expected_hours(start, end)
    if effective >= end:
        scoped = set()
        scoped_start = None
    else:
        scoped = expected_hours(effective, end)
        scoped_start = effective.isoformat()

    records = valid_rows(rows, start, end)
    usable = {
        hour: row for hour, row in records.items()
        if hour in scoped and numeric(row.get("change"))
    }
    quality = assess_energy_gaps(usable, scoped)
    expected = len(scoped)
    recorded = len(usable)

    return {
        "configured_start": configured_start,
        "effective_start": scoped_start,
        "expected_hours": expected,
        "recorded_hours": recorded,
        "missing_hours": expected - recorded,
        "coverage": round(recorded / expected * 100, 2) if expected else None,
        "pre_activation_hours": len(report_hours) - expected,
        "bridged_missing_hours": quality["bridged_missing_hours"],
        "unresolved_missing_hours": quality["unresolved_missing_hours"],
        "bridged_intervals": quality["bridged_intervals"]
    }
