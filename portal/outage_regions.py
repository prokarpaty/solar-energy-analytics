"""Regional planned-outage discovery via the public, unofficial SvitloPulse API.

Fail closed: missing/unknown upstream data is NEVER interpreted as power on.
The existing official Lvivoblenergo schedule remains the default for Lviv.
"""
import json
import re
import time
from datetime import datetime, timedelta
from threading import Lock
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

BASE = "https://svitlopulse.andrewboyko.name/api/v1"
SOURCE = "https://svitlopulse.andrewboyko.name/en/map"
REGIONS = (
    ("UA-05", "Vinnytsia", "Вінницька"),
    ("UA-07", "Volyn", "Волинська"),
    ("UA-12", "Dnipropetrovsk", "Дніпропетровська"),
    ("UA-14", "Donetsk", "Донецька"),
    ("UA-18", "Zhytomyr", "Житомирська"),
    ("UA-21", "Zakarpattia", "Закарпатська"),
    ("UA-23", "Zaporizhzhia", "Запорізька"),
    ("UA-26", "Ivano-Frankivsk", "Івано-Франківська"),
    ("UA-30", "Kyiv city", "м. Київ"),
    ("UA-32", "Kyiv oblast", "Київська область"),
    ("UA-35", "Kirovohrad", "Кіровоградська"),
    ("UA-09", "Luhansk", "Луганська"),
    ("UA-46", "Lviv", "Львівська"),
    ("UA-48", "Mykolaiv", "Миколаївська"),
    ("UA-51", "Odesa", "Одеська"),
    ("UA-53", "Poltava", "Полтавська"),
    ("UA-56", "Rivne", "Рівненська"),
    ("UA-59", "Sumy", "Сумська"),
    ("UA-61", "Ternopil", "Тернопільська"),
    ("UA-63", "Kharkiv", "Харківська"),
    ("UA-65", "Kherson", "Херсонська"),
    ("UA-68", "Khmelnytskyi", "Хмельницька"),
    ("UA-71", "Cherkasy", "Черкаська"),
    ("UA-74", "Chernihiv", "Чернігівська"),
    ("UA-77", "Chernivtsi", "Чернівецька"),
)
REGION_IDS = {row[0] for row in REGIONS}
SAFE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}\Z")
_CACHE = {}
_LOCK = Lock()


def _get(path):
    """Only hard-coded upstream host and validated path segments."""
    now = time.monotonic()
    with _LOCK:
        cached = _CACHE.get(path)
        if cached and now - cached[0] < 300:
            return cached[1]
    request = Request(BASE + path, headers={
        "Accept": "application/json", "User-Agent": "SolarEnergyAnalytics/1.0"})
    with urlopen(request, timeout=6) as response:
        raw = response.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError("Upstream response too large")
    data = json.loads(raw)
    if not isinstance(data, (list, dict)):
        raise ValueError("Invalid upstream response")
    with _LOCK:
        _CACHE[path] = (now, data)
    return data


def _region_info():
    result = _get("/oblasts")
    entries = result.get("oblasts", []) if isinstance(result, dict) else result
    found = {}
    for item in entries:
        if not isinstance(item, dict):
            continue
        iso = item.get("iso") or item.get("code") or item.get("iso_code")
        slug = item.get("slug")
        if iso in REGION_IDS and isinstance(slug, str) and SAFE.fullmatch(slug):
            found[iso] = slug
    return found


def regions():
    # Always list all oblasts and Kyiv city, even if upstream is unreachable.
    try:
        slugs = _region_info()
    except Exception:
        slugs = {}
    return {"regions": [
        {"id": iso, "en": en, "uk": uk, "slug": slugs.get(iso)}
        for iso, en, uk in REGIONS
    ], "source": SOURCE, "unofficial": True}


def _name(value):
    if isinstance(value, str):
        return value[:100]
    if isinstance(value, dict):
        return str(value.get("uk") or value.get("en") or "")[:100]
    return ""


def _queue_id(value):
    if isinstance(value, (str, int, float)):
        s = str(value).strip()
    elif isinstance(value, dict):
        s = str(value.get("group") or value.get("queue") or
                value.get("number") or value.get("name") or "").strip()
    else:
        return None
    return s if SAFE.fullmatch(s) else None


def _queue_list(raw):
    if isinstance(raw, dict):
        raw = [{"group": key} for key in raw]
    if not isinstance(raw, list):
        return []
    output = sorted({s for value in raw if (s := _queue_id(value))},
                    key=lambda x: [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", x)])
    return output[:120]


def operators(region):
    if region not in REGION_IDS:
        raise ValueError("Unknown region")
    try:
        slug = _region_info().get(region)
        if not slug:
            raise ValueError("Region unavailable")
        detail = _get("/oblasts/" + slug)
        raw_ops = detail.get("operators", []) if isinstance(detail, dict) else []
        if isinstance(raw_ops, dict):
            raw_ops = [dict(v, id=k) for k, v in raw_ops.items() if isinstance(v, dict)]
        result = []
        for op in raw_ops if isinstance(raw_ops, list) else []:
            if not isinstance(op, dict):
                continue
            oid = op.get("id") or op.get("operator_id") or op.get("slug")
            if not isinstance(oid, str) or not SAFE.fullmatch(oid):
                continue
            queues = _queue_list(op.get("queues") or op.get("groups") or [])
            discovered = [g for g in detail.get("groups", []) if isinstance(g, dict) and g.get("operator_id") == oid] if isinstance(detail.get("groups"), list) else []
            queues = _queue_list(queues + discovered)
            result.append({"id": oid, "name": _name(op.get("name_uk") or op.get("name") or op.get("title")) or oid,
                           "name_uk": op.get("name_uk") or oid, "name_en": op.get("name_en") or oid,
                           "queues": queues})
        if not result and isinstance(detail, dict):
            # Some providers expose queues at oblast level rather than per operator.
            raw = detail.get("queues", []) or detail.get("groups", [])
            by_operator = {}
            for item in raw if isinstance(raw, list) else []:
                if not isinstance(item, dict):
                    continue
                oid = item.get("operator_id") or item.get("operator")
                q = _queue_id(item)
                if isinstance(oid, str) and SAFE.fullmatch(oid) and q:
                    by_operator.setdefault(oid, set()).add(q)
            result = [{"id": op, "name": op, "queues": sorted(qs)}
                      for op, qs in by_operator.items()]
        return {"region": region, "operators": result, "available": bool(result),
                "source": SOURCE, "unofficial": True}
    except Exception:
        return {"region": region, "operators": [], "available": False,
                "source": SOURCE, "unofficial": True}


def _minutes(value, today):
    if not isinstance(value, str):
        return None
    try:
        if re.fullmatch(r"\d{1,2}:\d{2}", value):
            h, m = map(int, value.split(":"))
            return h * 60 + m if h < 24 and m < 60 else None
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        local = stamp.astimezone(ZoneInfo("Europe/Kyiv"))
        if local.date() != today:
            return 0 if local.date() < today else 1440
        return local.hour * 60 + local.minute
    except (ValueError, TypeError):
        return None


def _intervals(payload, today):
    """Accept explicit outage intervals only. Never infer green slots from absent data."""
    sections = [payload]
    if isinstance(payload, dict):
        sections += [payload.get(key) for key in
                     ("today", "schedule_today", "schedule", "planned", "outages")]
    found = []
    for section in sections:
        if isinstance(section, dict):
            for key in ("outages", "intervals", "planned", "slots"):
                val = section.get(key)
                if isinstance(val, list):
                    sections.append(val)
        if not isinstance(section, list):
            continue
        for slot in section:
            if not isinstance(slot, dict):
                continue
            status = str(slot.get("kind", slot.get("state", slot.get("status", "unknown")))).lower()
            if status not in ("off", "outage", "planned", "scheduled", "blackout"):
                continue
            a = _minutes(slot.get("start") or slot.get("from"), today)
            b = _minutes(slot.get("end") or slot.get("to"), today)
            if a is not None and b is not None and 0 <= a < b <= 1440:
                found.append([a, b])
    return sorted({tuple(pair) for pair in found})


def _ics_intervals(raw, today):
    """Extract same-day outage segments from a small RFC5545 calendar."""
    if len(raw) > 512_000 or "BEGIN:VCALENDAR" not in raw:
        raise ValueError("Invalid calendar")
    lines = []
    for line in raw.replace("\r\n", "\n").split("\n"):
        if line.startswith((" ", "\t")) and lines:
            lines[-1] += line[1:]
        else:
            lines.append(line.strip())
    kyiv = ZoneInfo("Europe/Kyiv")
    midnight = datetime(today.year, today.month, today.day, tzinfo=kyiv)
    finish = midnight + timedelta(days=1)
    intervals = []
    event = None

    def parse_stamp(value, key):
        tzid = re.search(r";TZID=([A-Za-z_/-]+)", key)
        stamp = value.strip()
        if re.fullmatch(r"\d{8}T\d{6}Z", stamp):
            return datetime.strptime(stamp, "%Y%m%dT%H%M%SZ").replace(
                tzinfo=ZoneInfo("UTC")).astimezone(kyiv)
        if re.fullmatch(r"\d{8}T\d{6}", stamp):
            zone = ZoneInfo(tzid.group(1)) if tzid else kyiv
            return datetime.strptime(stamp, "%Y%m%dT%H%M%S").replace(
                tzinfo=zone).astimezone(kyiv)
        return None

    for line in lines:
        if line == "BEGIN:VEVENT":
            event = {}
        elif line == "END:VEVENT" and event is not None:
            if event.get("status") != "CANCELLED":
                start, end = event.get("start"), event.get("end")
                if start and end and start < finish and end > midnight and end > start:
                    a = max(0, int((start - midnight).total_seconds() // 60))
                    b = min(1440, int((end - midnight).total_seconds() // 60))
                    if 0 <= a < b <= 1440:
                        intervals.append((a, b))
            event = None
        elif event is not None and ":" in line:
            key, value = line.split(":", 1)
            field = key.split(";", 1)[0].upper()
            if field == "DTSTART":
                event["start"] = parse_stamp(value, key)
            elif field == "DTEND":
                event["end"] = parse_stamp(value, key)
            elif field == "STATUS":
                event["status"] = value.strip().upper()
    return sorted(set(intervals))


def _fetch_ics(operator, group):
    path = "/ics/" + operator + "/" + group
    request = Request(BASE + path, headers={
        "Accept": "text/calendar", "User-Agent": "SolarEnergyAnalytics/1.0"})
    with urlopen(request, timeout=6) as response:
        data = response.read(512_001)
    if len(data) > 512_000:
        raise ValueError("Calendar too large")
    return data.decode("utf-8")


def group_schedule(region, operator, group):
    if region not in REGION_IDS or not SAFE.fullmatch(operator) or not SAFE.fullmatch(group):
        raise ValueError("Invalid region or queue")
    current = datetime.now(ZoneInfo("Europe/Kyiv")).date()
    result = {"date": current.isoformat(), "region": region, "groups": {},
              "published": None, "stale": True, "source": SOURCE, "unofficial": True}
    # Validate that the operator and queue belong to the requested oblast.
    meta = operators(region)
    selected = next((op for op in meta["operators"] if op["id"] == operator), None)
    if not selected or (selected["queues"] and group not in selected["queues"]):
        return result
    try:
        raw = _get("/groups/" + operator + "/" + group)
        if not isinstance(raw, dict) or raw.get("demo") is True:
            return result
        # Prefer explicit outage intervals; iCalendar is a standardized fallback.
        group_data = raw.get("group") if isinstance(raw.get("group"), dict) else raw
        operator_data = raw.get("operator") if isinstance(raw.get("operator"), dict) else {}
        intervals = _intervals(group_data, current)
        if not intervals:
            try:
                intervals = _ics_intervals(_fetch_ics(operator, group), current)
            except Exception:
                pass
        if not intervals and raw.get("has_schedule") is not True and not (group_data.get("plan_status") == "applies" and group_data.get("today") == []):
            return result
        result["groups"] = {group: [list(pair) for pair in intervals]}
        result["published"] = operator_data.get("updated_at") or raw.get("updated_at") or raw.get("published_at")
        tomorrow = current + timedelta(days=1)
        if group_data.get("plan_status") == "applies" and isinstance(group_data.get("tomorrow"), list) and (not group_data["tomorrow"] or _intervals({"today": group_data["tomorrow"]}, tomorrow)):
            result["tomorrow"] = {"date": tomorrow.isoformat(), "groups": {group: [list(pair) for pair in _intervals({"today": group_data["tomorrow"]}, tomorrow)]}}
        result["next_at"] = group_data.get("next_at")
        result["next_state"] = group_data.get("next_state")
        result["stale"] = bool(operator_data.get("stale", raw.get("stale", True)))
    except Exception:
        try:
            intervals = _ics_intervals(_fetch_ics(operator, group), current)
            if intervals:
                result["groups"] = {group: [list(pair) for pair in intervals]}
                result["stale"] = False
        except Exception:
            pass
    return result
