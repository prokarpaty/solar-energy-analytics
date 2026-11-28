"""Presentation of observed hourly energy for incomplete long reporting periods.

Never populate the authoritative report total from partial data. This helper only
labels a sum of available hourly changes for display in HTML/PDF and email.
"""
import math

LONG_PERIODS = frozenset(("monthly", "quarterly", "yearly", "year_to_date"))


def observed_energy(item, report_type):
    """Return a safe optional measured sum for display, never a full-period total.

    Report datasets are validated and reconciled by callers before this is used.
    Reject negative, non-finite, missing, or counter-decreasing observations.
    """
    if report_type not in LONG_PERIODS or item.get("status") != "partial":
        return None
    value = item.get("observed_change")
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or value < 0
            or item.get("counter_decreases") != 0
            or not isinstance(item.get("records"), int)
            or item["records"] <= 0
            or not isinstance(item.get("missing_hours"), int)
            or item["missing_hours"] <= 0):
        return None
    return value


def display_energy(item, report_type):
    """Select the value and explicit presentation kind without mutating data."""
    if item.get("total") is not None:
        return item["total"], "total"
    observed = observed_energy(item, report_type)
    if observed is not None:
        return observed, "observed"
    return None, "unavailable"
