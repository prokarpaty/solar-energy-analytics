"""Read-only solar statistics from archived daily report bundles.

The HA installation uses HA-generated reports; standalone uses PostgreSQL-
generated reports. No cross-instance dependencies or generated energy values.
"""
import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__import__("os").environ.get("REPORT_DIRECTORY", "/app/reports")).resolve()
KYIV = ZoneInfo("Europe/Kyiv")
ROLES = ("production", "consumption", "grid_import", "grid_export",
         "battery_charge", "battery_discharge")
SUFFIX = {
    "production": ("total_production", "total_solar_production"),
    "consumption": ("total_load_consumption",),
    "grid_import": ("total_energy_import", "total_grid_import"),
    "grid_export": ("total_energy_export", "total_grid_export"),
    "battery_charge": ("total_battery_charge",),
    "battery_discharge": ("total_battery_discharge",),
}


def _daily(day):
    filename = ROOT / "daily" / f"solar-daily-{day}_{day}.json"
    if filename.is_symlink() or not filename.is_file() or filename.stat().st_size > 8_000_000:
        return None
    try:
        result = json.loads(filename.read_text(encoding="utf-8"))
        if result.get("report_type") != "daily" or not result.get("start", "").startswith(day):
            return None
        return result
    except (ValueError, OSError, TypeError, AttributeError):
        return None


def _num(value):
    try:
        v = float(value)
        return round(v, 3) if __import__("math").isfinite(v) else None
    except (TypeError, ValueError, OverflowError):
        return None


def _totals(report):
    output = {}
    energy = report.get("energy", {})
    for name in ROLES:
        metric = energy.get(name) or {}
        value = _num(metric.get("total"))
        output[name] = value if metric.get("status") == "complete" else None
    return output


def _series(report):
    raw = (report.get("raw") or {}).get("energy") or {}
    result = {}
    for role in ROLES:
        keys = [key for key in raw if any(str(key).endswith(suffix) for suffix in SUFFIX[role])]
        if not keys:
            continue
        buckets = {}
        for item in raw[keys[0]]:
            if not isinstance(item, dict):
                continue
            start = item.get("start")
            if type(start) not in (int, float):
                continue
            try:
                hour = datetime.fromtimestamp(start / 1000, KYIV).strftime("%H:00")
            except (ValueError, OSError, OverflowError):
                continue
            value = _num(item.get("change"))
            if value is not None and value >= 0:
                buckets[hour] = value
        result[role] = buckets
    soc = {}
    measurements = (report.get("raw") or {}).get("measurements") or {}
    for ident in ("sensor.inverter_battery", "sensor.inverter_battery_1"):
        if ident not in measurements:
            continue
        for item in measurements[ident]:
            if not isinstance(item, dict) or type(item.get("start")) not in (int, float):
                continue
            try:
                hour = datetime.fromtimestamp(item["start"] / 1000, KYIV).strftime("%H:00")
            except (ValueError, OSError, OverflowError):
                continue
            value = _num(item.get("mean"))
            if value is not None and 0 <= value <= 100:
                soc[hour] = value
        break
    # The report statistics are hourly kWh; over one hour they are
    # numerically equal to average kW. Never pretend these are live readings.
    return [{"time": f"{hour:02d}:00", **{role: result.get(role, {}).get(f"{hour:02d}:00") for role in ROLES},
             "soc": soc.get(f"{hour:02d}:00")} for hour in range(24)]


def _today_report(now):
    """Live daily counters and completed Recorder hours; never persist a report."""
    import os
    if not os.getenv("HA_URL") or not os.getenv("HA_TOKEN_FILE"):
        return None
    from ha_client import HAClient, CONFIG, valid_rows
    from ha_connection import rest_open
    from secret_reader import read_secret
    from unit_normalization import normalize_rows, response_unit
    from sensor_validation import statistics_unit
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    end = now.replace(minute=0, second=0, microsecond=0)
    energy = {}
    raw = {"energy": {}, "measurements": {}}
    with rest_open(os.environ["HA_URL"], "/api/states",
                   read_secret(os.environ["HA_TOKEN_FILE"]), timeout=8) as response:
        states = json.loads(response.read(8_000_001))
    byid = {item["entity_id"]: item for item in states if isinstance(item, dict) and "entity_id" in item}
    for role in ROLES:
        item = byid.get(CONFIG.get("energy_daily", {}).get(role), {})
        unit = item.get("attributes", {}).get("unit_of_measurement")
        value = _num(item.get("state"))
        scale = {"Wh": .001, "kWh": 1, "MWh": 1000}.get(unit)
        updated = item.get("last_updated", "")
        try:
            fresh = datetime.fromisoformat(updated).astimezone(KYIV).date() == now.date()
        except (ValueError, TypeError):
            fresh = False
        energy[role] = {"total": round(value * scale, 3) if fresh and scale and value is not None and value >= 0 else None, "status": "complete"}
    if end > start:
        ids = {role: CONFIG.get("energy", {}).get(role) for role in ROLES}
        soc = CONFIG.get("battery_bank", {}).get("soc")
        with HAClient() as ha:
            ha.ws.settimeout(8)
            registry = {m["statistic_id"]: m for m in ha.request("recorder/list_statistic_ids")}
            counters = ha.statistics([v for v in ids.values() if v], start, end, ["change", "sum"])
            measurements = ha.statistics([soc], start, end, ["mean"]) if soc else {}
        for role, ident in ids.items():
            meta = registry.get(ident, {})
            unit = statistics_unit(meta)
            if unit not in ("Wh", "kWh", "MWh"):
                continue
            try:
                rows = normalize_rows(counters.get(ident, []), response_unit(meta, unit))
            except ValueError:
                continue
            records = valid_rows(rows, start, end)
            # Do not allocate a multi-hour counter jump to one hour.
            raw["energy"][ident] = [row for key, row in sorted(records.items())
                if key == int(start.timestamp()*1000) or key-3600000 in records]
        if soc and statistics_unit(registry.get(soc, {})) == "%" and registry[soc].get("display_unit_of_measurement", "%") == "%":
            raw["measurements"]["sensor.inverter_battery"] = list(valid_rows(measurements.get(soc, []), start, end).values())
    return {"energy": energy, "raw": raw, "partial": True}


def _current_report(now):
    try:
        return _today_report(now)
    except Exception:
        # Preserve historical availability when HA is offline.
        return None


# Cache completed historical periods only, with bounded memory and expiry.
_HISTORY_CACHE = {}
def _historical_reports(start, end):
    import os
    import time
    if not os.getenv("HA_URL") or not os.getenv("HA_TOKEN_FILE") or start >= end:
        return {}
    key = (start, end)
    cached = _HISTORY_CACHE.get(key)
    if cached and time.monotonic() - cached[0] < 900:
        return cached[1]
    from ha_client import HAClient, CONFIG, valid_rows, summarize_energy
    from sensor_validation import statistics_unit
    from unit_normalization import normalize_rows, response_unit
    result = {}
    ids = {role: CONFIG.get("energy", {}).get(role) for role in ROLES}
    soc = CONFIG.get("battery_bank", {}).get("soc")
    with HAClient() as ha:
        ha.ws.settimeout(15)
        registry = {m["statistic_id"]: m for m in ha.request("recorder/list_statistic_ids")}
        cursor = start
        while cursor < end:
            finish = min(cursor + timedelta(days=7), end)
            a = datetime.combine(cursor, datetime.min.time(), KYIV)
            z = datetime.combine(finish, datetime.min.time(), KYIV)
            counters = ha.statistics([v for v in ids.values() if v], a, z, ["change", "sum"])
            measurements = ha.statistics([soc], a, z, ["mean"]) if soc else {}
            normalized = {}
            for role, ident in ids.items():
                meta = registry.get(ident, {})
                unit = statistics_unit(meta)
                if unit not in ("Wh", "kWh", "MWh"):
                    continue
                try:
                    normalized[ident] = valid_rows(normalize_rows(counters.get(ident, []), response_unit(meta, unit)), a, z)
                except ValueError:
                    continue
            soc_rows = {}
            if soc and statistics_unit(registry.get(soc, {})) == "%" and registry[soc].get("display_unit_of_measurement", "%") == "%":
                soc_rows = valid_rows(measurements.get(soc, []), a, z)
            while cursor < finish:
                day_start = datetime.combine(cursor, datetime.min.time(), KYIV)
                day_end = datetime.combine(cursor + timedelta(days=1), datetime.min.time(), KYIV)
                lo, hi = int(day_start.timestamp()*1000), int(day_end.timestamp()*1000)
                raw = {"energy": {}, "measurements": {}}
                energy = {}
                for role, ident in ids.items():
                    records = normalized.get(ident, {})
                    rows = [v for k, v in sorted(records.items()) if lo <= k < hi]
                    metric = summarize_energy(rows, day_start, day_end)
                    energy[role] = metric
                    if ident:
                        raw["energy"][ident] = [v for v in rows if v["start"] == lo or v["start"]-3600000 in records]
                raw["measurements"]["sensor.inverter_battery"] = [v for k,v in soc_rows.items() if lo <= k < hi]
                if any(raw["energy"].values()) or raw["measurements"]["sensor.inverter_battery"]:
                    result[cursor.isoformat()] = {"energy": energy, "raw": raw, "partial": any(v.get("status") != "complete" for v in energy.values()), "recovered": True}
                cursor += timedelta(days=1)
    if len(_HISTORY_CACHE) >= 4:
        _HISTORY_CACHE.pop(next(iter(_HISTORY_CACHE)))
    _HISTORY_CACHE[key] = (time.monotonic(), result)
    return result


def _recover(start, end):
    try:
        return _historical_reports(start, end)
    except Exception as exc:
        __import__("logging").getLogger(__name__).warning("Historical Recorder recovery failed: %s", type(exc).__name__)
        return {}


def statistics(query):
    period = query.get("period", ["month"])[0]
    if period not in ("month", "year"):
        raise ValueError("Invalid statistics period")
    now = datetime.now(KYIV)
    today = now.date()
    value = query.get("date", [today.strftime("%Y-%m") if period == "month" else today.strftime("%Y")])[0]
    if period == "month":
        if not re.fullmatch(r"20\d{2}-(0[1-9]|1[0-2])", value):
            raise ValueError("Invalid month")
        year, month = map(int, value.split("-"))
        start = date(year, month, 1)
        end = date(year + (month == 12), (month % 12) + 1, 1)
    else:
        if not re.fullmatch(r"20\d{2}", value):
            raise ValueError("Invalid year")
        year = int(value)
        start, end = date(year, 1, 1), date(year + 1, 1, 1)
    if start > today or start < today - timedelta(days=366 * 4):
        raise ValueError("Date outside supported archive")
    end = min(end, today + timedelta(days=1))
    live = _current_report(now) if start <= today < end else None
    archived = {d.isoformat(): _daily(d.isoformat()) for d in (start + timedelta(days=i) for i in range((min(end, today)-start).days))}
    recovered = _recover(start, min(end, today)) if any(v is None for v in archived.values()) else {}
    rows = []
    cursor = start
    while cursor < end:
        filename_date = cursor.isoformat()
        report = live if cursor == today and live is not None else (archived.get(filename_date) or recovered.get(filename_date))
        if report:
            rows.append({"date": filename_date, **_totals(report), "partial": bool(report.get("partial"))})
        cursor += timedelta(days=1)
    requested_day = query.get("day", [""])[0]
    if requested_day and (not re.fullmatch(r"20\d{2}-\d{2}-\d{2}", requested_day)
                          or requested_day < start.isoformat() or requested_day >= end.isoformat()):
        raise ValueError("Invalid profile day")
    selected_day = requested_day or (rows[-1]["date"] if rows else "")
    profile_report = live if selected_day == today.isoformat() and live is not None else ((archived.get(selected_day) or recovered.get(selected_day)) if selected_day else None)
    if period == "year":
        grouped = {}
        for row in rows:
            key = row["date"][:7]
            item = grouped.setdefault(key, {"date": key, "days": 0, **{role: 0.0 for role in ROLES},
                                             "_counts": {role: 0 for role in ROLES}})
            item["days"] += 1
            item["partial"] = item.get("partial", False) or row["partial"]
            for role in ROLES:
                if row[role] is not None:
                    item[role] += row[role]
                    item["_counts"][role] += 1
        history = []
        for item in grouped.values():
            counts = item.pop("_counts")
            for role in ROLES:
                item[role] = round(item[role], 3) if counts[role] else None
                if counts[role] != item["days"]:
                    item["partial"] = True
            item["coverage"] = counts
            history.append(item)
    else:
        history = rows
    return {"period": period, "date": value,
            "available_days": [row["date"] for row in rows],
            "profile_day": selected_day,
            "profile_resolution": "hourly report statistics",
            "profile": _series(profile_report) if profile_report else [],
            "history": history, "days_with_reports": len(rows),
            "source": "Home Assistant Recorder and archived daily reports", "timezone": "Europe/Kyiv"}
