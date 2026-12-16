"""TV dashboard: additive, allowlisted read-only data on the existing v2 route."""
import math
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Lock
from zoneinfo import ZoneInfo

KYIV = ZoneInfo("Europe/Kyiv")
DAILY = {
    "production": "sensor.inverter_today_production",
    "consumption": "sensor.inverter_today_load_consumption",
    "grid_import": "sensor.inverter_today_energy_import",
    "grid_export": "sensor.inverter_today_energy_export",
    "battery_charge": "sensor.inverter_today_battery_charge",
    "battery_discharge": "sensor.inverter_today_battery_discharge",
}
# Explicit read-only sensor allowlist. Never expose arbitrary HA states or attributes.
PHASE_SENSORS = {
    f"l{phase}": (f"sensor.inverter_load_l{phase}_power", f"sensor.inverter_grid_l{phase}_voltage")
    for phase in (1, 2, 3)
}
GRID_FREQUENCY = "sensor.inverter_grid_frequency"
LIVE_MAX_AGE = 900  # Same 15-minute freshness limit used by the web portal.
POOL = ThreadPoolExecutor(max_workers=3, thread_name_prefix="tv-dashboard")
LOCK = Lock()
CACHE = {}

def number(value):
    if isinstance(value, bool):
        return None
    try:
        v = float(value)
        return v if math.isfinite(v) else None
    except (ValueError, TypeError, OverflowError):
        return None

def local_day():
    return datetime.now(KYIV).date().isoformat()

def sampled_at():
    return datetime.now(timezone.utc).isoformat()

def live_reading(record, scales, now, nonnegative=False):
    if not isinstance(record, dict):
        return None
    attrs = record.get("attributes")
    unit = attrs.get("unit_of_measurement") if isinstance(attrs, dict) else None
    if not isinstance(unit, str) or unit not in scales:
        return None
    value = number(record.get("state"))
    if value is None or (nonnegative and value < 0):
        return None
    try:
        # HA's last_reported also covers repeated, unchanged sensor samples.
        stamp = datetime.fromisoformat(record.get("last_reported") or record.get("last_updated") or "")
        if stamp.tzinfo is None or not -60 <= (now - stamp).total_seconds() <= LIVE_MAX_AGE:
            return None
    except (TypeError, ValueError, OverflowError):
        return None
    value = number(value * scales[unit])
    return round(value, 3) if value is not None else None


def electrical_data(byid, now):
    powers = {"W": 1, "kW": 1000, "MW": 1000000}
    phases = {}
    for phase, (load_id, voltage_id) in PHASE_SENSORS.items():
        phases[phase] = {
            "load_power_w": live_reading(byid.get(load_id), powers, now),
            "grid_voltage_v": live_reading(byid.get(voltage_id), {"V": 1}, now, nonnegative=True),
        }
    return {
        "phases": phases,
        "grid_frequency_hz": live_reading(byid.get(GRID_FREQUENCY), {"Hz": 1}, now, nonnegative=True),
    }


def site_data():
    from ha_outage import _ha_get
    records = _ha_get("/api/states")
    if not isinstance(records, list):
        raise ValueError("Invalid states")
    byid = {r.get("entity_id"): r for r in records if isinstance(r, dict)}
    grid = byid.get("binary_sensor.inverter_grid", {}).get("state")
    status = "online" if grid == "on" else "offline" if grid == "off" else "unknown"
    day = local_day()
    daily = {}
    for key, entity in DAILY.items():
        r = byid.get(entity, {})
        v = number(r.get("state"))
        scale = {"Wh": .001, "kWh": 1, "MWh": 1000}.get((r.get("attributes") or {}).get("unit_of_measurement"))
        try:
            stamp = datetime.fromisoformat(r.get("last_updated", ""))
            fresh = stamp.tzinfo is not None and stamp.astimezone(KYIV).date().isoformat() == day
        except (ValueError, TypeError):
            fresh = False
        daily[key] = round(v * scale, 3) if v is not None and v >= 0 and scale and fresh else None
    return {"grid": status, "daily": {"date": day, "unit": "kWh", "partial": True, **daily},
            "electrical": electrical_data(byid, datetime.now(timezone.utc)), "updated_at": sampled_at()}

def schedule_data():
    from ha_outage import schedule
    region = os.getenv("TV_GRID_REGION", "UA-46")
    operator = os.getenv("TV_GRID_OPERATOR", "lvivoblenergo")
    group = os.getenv("TV_GRID_GROUP", "5.2")
    result = schedule(region, operator, group)
    if result is None:
        from outage_regions import group_schedule
        result = group_schedule(region, operator, group)
    today = local_day()
    def intervals(record, day):
        if not isinstance(record, dict) or record.get("date") != day:
            return None
        values = (record.get("groups") or {}).get(group)
        if not isinstance(values, list) or len(values) > 48:
            return None
        if any(not isinstance(x,(tuple,list)) or len(x)!=2 or any(type(v) is not int for v in x) or not 0<=x[0]<x[1]<=1440 for x in values):
            return None
        return values
    known = isinstance(result,dict) and result.get("stale") is False
    return {"date":today,"group":group,"intervals":intervals(result,today) if known else None,
            "updated_at":sampled_at(),"unofficial":bool((result or {}).get("unofficial",True))}

def weather_data():
    from weather_api import forecast
    lat, lon = os.getenv("TV_WEATHER_LAT"), os.getenv("TV_WEATHER_LON")
    result = forecast(lat,lon) if lat and lon else forecast()
    days = []
    for row in result.get("days", [])[:8]:
        days.append({k:row.get(k) for k in ("date","code","high","low","rain_probability","sunshine_hours","solar_radiation_mj","sunrise","sunset")})
    return {"location":result.get("location"),"updated_at":result.get("updated_at"),
            "stale":bool(result.get("stale")), "current":{k:(result.get("current") or {}).get(k) for k in ("temperature","code")},
            "days":days}

def _refresh(key, loader):
    try:
        data = loader()
    except Exception:
        data = None
    with LOCK:
        entry = CACHE[key]
        entry["running"] = False
        if data is not None:
            entry.update(data=data, good=time.monotonic())

def cached(key, loader, interval, expiry):
    now = time.monotonic()
    with LOCK:
        entry = CACHE.setdefault(key, {"data":None,"good":-1e9,"attempt":-1e9,"running":False})
        if not entry["running"] and now-entry["attempt"] >= interval:
            entry.update(running=True,attempt=now)
            POOL.submit(_refresh,key,loader)
        return entry["data"] if now-entry["good"] <= expiry else None

def dashboard():
    import device_api
    result = device_api.payload()
    site = cached("site",site_data,10,45)
    schedule = cached("schedule",schedule_data,60,180)
    weather = cached("weather",weather_data,1800,3600)
    today = local_day()
    result["dashboard"] = {"timezone":"Europe/Kyiv","grid":site["grid"] if site else "unknown",
        "today":site["daily"] if site and site["daily"]["date"] == today else None,
        "electrical":site.get("electrical") if site else None,
        "outage":schedule if schedule and schedule["date"] == today else None,
        "weather":weather if weather and weather.get("days") and weather["days"][0]["date"] == today else None}
    return result
