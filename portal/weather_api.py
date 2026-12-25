"""Read-only Open-Meteo forecast with optional coordinate-based location."""
import json
import math
import re
import threading
import time
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from urllib.request import Request, urlopen
from urllib.parse import urlencode

COORDS = (49.8397, 24.0297)  # Lviv, Ukraine; fixed site setting, not browser geolocation
ENDPOINT = "https://api.open-meteo.com/v1/forecast"
PARAMS = {
    "latitude": COORDS[0], "longitude": COORDS[1],
    "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m",
    "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunshine_duration,shortwave_radiation_sum,uv_index_max,sunrise,sunset,daylight_duration",
    "hourly": "cloud_cover", "timezone": "auto", "forecast_days": 8,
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

def _forecast(raw, coords=COORDS):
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
    # Hourly data is optional for the existing weather display. Never fabricate
    # missing cloud values; the PV model will mark incomplete daylight unavailable.
    points = []
    try:
        zone = ZoneInfo(raw["timezone"])
        hourly = raw.get("hourly", {})
        stamps, clouds = hourly.get("time"), hourly.get("cloud_cover")
        if isinstance(stamps, list) and isinstance(clouds, list) and len(stamps) == len(clouds):
            previous = -1
            for stamp, cloud in zip(stamps, clouds):
                if not isinstance(stamp, str):
                    continue
                local = datetime.fromisoformat(stamp)
                if local.tzinfo is not None:
                    candidates = [int(local.timestamp())]
                else:
                    candidates = sorted({int(local.replace(tzinfo=zone, fold=fold).timestamp()) for fold in (0, 1)
                        if datetime.fromtimestamp(local.replace(tzinfo=zone, fold=fold).timestamp(), zone).replace(tzinfo=None) == local})
                epoch = next((value for value in candidates if value > previous), None)
                if epoch is None:
                    continue
                previous = epoch
                cloud = _number(cloud)
                points.append([epoch, cloud if cloud is not None and 0 <= cloud <= 100 else None])
        for day in days:
            midnight = datetime.fromisoformat(day["date"]).replace(tzinfo=zone)
            day["start_epoch"] = int(midnight.timestamp())
            day["end_epoch"] = int((midnight + timedelta(days=1)).timestamp())
    except (ValueError, TypeError, KeyError, ZoneInfoNotFoundError, OverflowError):
        points = []
    return {
        "pv_cloud_points": points,
        "location": "Lviv" if coords == COORDS else "Detected location",
        "latitude": coords[0], "longitude": coords[1],
        "timezone": str(raw.get("timezone") or "Europe/Kyiv")[:64],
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


def normalized_coordinates(lat=None, lon=None):
    if lat is None and lon is None:
        return COORDS
    if lat is None or lon is None:
        raise ValueError("Both coordinates are required")
    latitude, longitude = _number(lat), _number(lon)
    if latitude is None or longitude is None or not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
        raise ValueError("Coordinates out of range")
    return (round(latitude, 2), round(longitude, 2))

_CACHES = {}
def forecast(lat=None, lon=None):
    coords = normalized_coordinates(lat, lon)
    now = time.monotonic()
    with _LOCK:
        cache = _CACHES.get(coords)
        if cache is None:
            if len(_CACHES) >= 32:
                oldest = min(_CACHES, key=lambda key: _CACHES[key]["attempt"])
                del _CACHES[oldest]
            cache = {"data": None, "attempt": -120.0, "failed": False}
            _CACHES[coords] = cache
        if cache["data"] is not None and now - cache["attempt"] < TTL_SECONDS:
            return dict(cache["data"], stale=cache["failed"])
        if cache["data"] is None and now - cache["attempt"] < 60:
            raise RuntimeError("Weather temporarily unavailable")
        cache["attempt"] = now
        try:
            params = dict(PARAMS, latitude=coords[0], longitude=coords[1])
            req = Request(ENDPOINT + "?" + urlencode(params),
                          headers={"Accept": "application/json", "User-Agent": "SolarEnergyAnalytics-Weather/1.0"})
            with urlopen(req, timeout=8) as response:
                raw = response.read(150_001)
            if len(raw) > 150_000:
                raise ValueError("Forecast too large")
            data = _forecast(json.loads(raw), coords)
            cache.update(data=data, failed=False)
        except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
            cache["failed"] = True
            if cache["data"] is None:
                raise RuntimeError("Weather temporarily unavailable") from None
        return dict(cache["data"], stale=cache["failed"])
