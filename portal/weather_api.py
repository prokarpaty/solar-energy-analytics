"""Cached, read-only Open-Meteo forecast for Lviv. No credentials required."""
import json
import math
import re
import threading
import time
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from urllib.parse import urlencode

COORDS = (49.8397, 24.0297)  # Lviv, Ukraine; fixed site setting, not browser geolocation
ENDPOINT = "https://api.open-meteo.com/v1/forecast"
PARAMS = {
    "latitude": COORDS[0], "longitude": COORDS[1],
    "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m",
    "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunshine_duration,shortwave_radiation_sum,uv_index_max,sunrise,sunset,daylight_duration",
    "timezone": "Europe/Kyiv", "forecast_days": 8,
}
_CACHE = {"data": None, "attempt": 0.0, "failed": False}
_LOCK = threading.Lock()
TTL_SECONDS = 1800

def _number(x):
    try:
        y = float(x)
        return y if math.isfinite(y) else None
    except (ValueError, TypeError, OverflowError):
        return None

def _forecast(raw):
    current = raw.get("current")
    daily = raw.get("daily")
    if not isinstance(current, dict) or not isinstance(daily, dict):
        raise ValueError("Invalid forecast")
    fields = ("time", "weather_code", "temperature_2m_max", "temperature_2m_min",
              "precipitation_probability_max", "sunshine_duration", "shortwave_radiation_sum", "uv_index_max",
              "sunrise", "sunset", "daylight_duration")
    if any(not isinstance(daily.get(key), list) or len(daily[key]) != 8 for key in fields):
        raise ValueError("Incomplete daily forecast")
    days = []
    for i in range(8):
        date = daily["time"][i]
        if not isinstance(date, str) or len(date) != 10:
            raise ValueError("Invalid forecast date")
        sunrise, sunset = daily["sunrise"][i], daily["sunset"][i]
        if not all(isinstance(value, str) and
                   re.fullmatch(re.escape(date) + r"T[0-2][0-9]:[0-5][0-9]", value) and
                   int(value[11:13]) < 24 for value in (sunrise, sunset)):
            raise ValueError("Invalid sunrise or sunset")
        daylight = _number(daily["daylight_duration"][i])
        if daylight is None or not 0 <= daylight <= 86400:
            raise ValueError("Invalid daylight duration")
        days.append({
            "date": date,
            "sunrise": sunrise,
            "sunset": sunset,
            "daylight_seconds": daylight,
            "code": _number(daily["weather_code"][i]),
            "high": _number(daily["temperature_2m_max"][i]),
            "low": _number(daily["temperature_2m_min"][i]),
            "rain_probability": _number(daily["precipitation_probability_max"][i]),
            "sunshine_hours": round(max(0, _number(daily["sunshine_duration"][i]) or 0) / 3600, 1),
            "solar_radiation_mj": _number(daily["shortwave_radiation_sum"][i]),
            "uv_index": _number(daily["uv_index_max"][i]),
        })
    return {
        "location": "Lviv", "timezone": "Europe/Kyiv",
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "current": {
            "temperature": _number(current.get("temperature_2m")),
            "feels_like": _number(current.get("apparent_temperature")),
            "humidity": _number(current.get("relative_humidity_2m")),
            "wind": _number(current.get("wind_speed_10m")),
            "code": _number(current.get("weather_code")),
        },
        "days": days,
    }

def forecast():
    now = time.monotonic()
    with _LOCK:
        if _CACHE["data"] is not None and now - _CACHE["attempt"] < TTL_SECONDS:
            return dict(_CACHE["data"], stale=_CACHE["failed"])
        if _CACHE["data"] is None and now - _CACHE["attempt"] < 60:
            raise RuntimeError("Weather temporarily unavailable")
        _CACHE["attempt"] = now
        try:
            req = Request(ENDPOINT + "?" + urlencode(PARAMS),
                          headers={"Accept": "application/json", "User-Agent": "SolarEnergyAnalytics-Weather/1.0"})
            with urlopen(req, timeout=8) as response:
                raw = response.read(150_001)
            if len(raw) > 150_000:
                raise ValueError("Forecast too large")
            data = _forecast(json.loads(raw))
            _CACHE.update(data=data, failed=False)
        except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
            _CACHE["failed"] = True
            if _CACHE["data"] is None:
                raise RuntimeError("Weather temporarily unavailable") from None
        return dict(_CACHE["data"], stale=_CACHE["failed"])
