"""Read-only, authenticated Home Assistant snapshot for the live portal."""
import json
import math
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

_CACHE = {"at": 0.0, "data": None}
CORE = {
    "solar": ["sensor.deye_solar_power_kw", "sensor.deye_pv_power", "sensor.inverter_solar_power"],
    "home": ["sensor.deye_house_power_kw", "sensor.deye_load_power_kw"],
    "battery": ["sensor.deye_battery_power_kw", "sensor.inverter_battery_power"],
    "battery_soc": ["sensor.inverter_battery", "sensor.inverter_battery_1"],
    "grid_import": ["sensor.deye_grid_import_power"],
    "grid_export": ["sensor.deye_grid_export_power"],
}
TAGS = ("deye", "inverter", "battery", "solar", "pv_", "grid_", "garage", "garazh", "energy", "power", "voltage", "current", "temperature")
UNITS = {"W", "kW", "MW", "Wh", "kWh", "MWh", "%", "V", "A", "Hz", "°C", "C", "VA", "kVA", "var", "kvar", "W/m²"}

ROOM_IDS = ["sensor.garazh_temperatura_garazh_temperature","sensor.garazh_temperatura_garazh_humidity","sensor.garazh_temperatura_garazh_battery_state","sensor.garazh_temperatura_ofis_temperature","sensor.garazh_temperatura_ofis_humidity","sensor.garazh_temperatura_ofis_battery_state","sensor.garazh_temperatura_zzovni_temperature","sensor.garazh_temperatura_zzovni_humidity","sensor.garazh_temperatura_zzovni_battery_state","sensor.babulka_khatatemperatura_temperature","sensor.babulka_khatatemperatura_humidity","sensor.babulka_khatatemperatura_battery"]

def _number(value):
    try:
        result = float(value)
        return result if math.isfinite(result) else None
    except (ValueError, TypeError, OverflowError):
        return None

def snapshot():
    now = time.monotonic()
    if _CACHE["data"] is not None and now - _CACHE["at"] < 8:
        return _CACHE["data"]
    base = os.getenv("HA_URL", "").strip().rstrip("/")
    parsed = urlsplit(base)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise RuntimeError("Home Assistant URL is not configured")
    token_path = Path(os.environ["HA_TOKEN_FILE"])
    token = token_path.read_text(encoding="utf-8").strip()
    if not token:
        raise RuntimeError("Home Assistant authentication is not configured")
    request = Request(base + "/api/states", headers={
        "Authorization": "Bearer " + token,
        "Accept": "application/json",
        "User-Agent": "SolarEnergyAnalytics-Live/1.0",
    })
    with urlopen(request, timeout=8) as response:
        raw = response.read(3_000_001)
    if len(raw) > 3_000_000:
        raise RuntimeError("Home Assistant response exceeds size limit")
    states = json.loads(raw)
    if not isinstance(states, list):
        raise RuntimeError("Unexpected Home Assistant response")
    selected = []
    room_sensors = []
    for record in states:
        if not isinstance(record, dict):
            continue
        ident = record.get("entity_id", "")
        if not isinstance(ident, str) or not ident.startswith("sensor.") or len(ident) > 150:
            continue
        attrs = record.get("attributes") or {}
        if not isinstance(attrs, dict):
            continue
        unit = attrs.get("unit_of_measurement", "")
        if ident in ROOM_IDS:
            state = record.get("state")
            value = _number(state)
            room_sensors.append({"id": ident, "value": value if isinstance(unit, str) and unit in UNITS else None,
                "unit": unit if isinstance(unit, str) and unit in UNITS else "",
                "state": state if isinstance(state, str) and state in ("low", "middle", "high") and ident.endswith("_battery_state") else None,
                "updated": str(record.get("last_updated") or "")[:40]})
        if not isinstance(unit, str) or unit not in UNITS:
            continue
        if not any(tag in ident.lower() for tag in TAGS) and not any(ident == item for names in CORE.values() for item in names):
            continue
        value = _number(record.get("state"))
        if value is None:
            continue
        name = attrs.get("friendly_name") or ident.replace("sensor.", "").replace("_", " ").title()
        selected.append({
            "id": ident,
            "name": str(name)[:100],
            "value": value,
            "unit": unit,
            "updated": str(record.get("last_updated") or "")[:40],
        })
    selected.sort(key=lambda row: row["id"])
    selected = selected[:180]
    byid = {item["id"]: item for item in selected}
    highlights = {}
    for name, ids in CORE.items():
        highlights[name] = next((byid[ident] for ident in ids if ident in byid), None)
    output = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": "Home Assistant",
        "metrics": highlights,
        "sensors": selected,
        "room_sensors": room_sensors,
    }
    _CACHE.update(at=now, data=output)
    return output
