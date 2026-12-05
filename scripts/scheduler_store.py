"""Validated, auditable SQLite scheduler preferences shared by the HA portal and worker.

Only schedule metadata is persisted. Existing scheduler.sqlite job history is untouched.
"""
import json
import os
import re
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

TYPES = ("daily", "weekly", "monthly", "quarterly", "yearly")
LIMITS = {
    "check_interval_seconds": (10, 300),
    "statistics_delay_minutes": (0, 120),
    "retry_interval_minutes": (1, 120),
    "max_attempts": (1, 10),
    "catch_up_days": (0, 90),
}
DB_PATH = Path(os.environ.get("SCHEDULER_SETTINGS_DB", "/app/state/scheduler-settings.sqlite"))
YAML_PATH = Path(os.environ.get("SCHEDULER_FALLBACK_YAML", "/app/config/schedule.yaml"))
TIME = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]\Z")


class ConflictError(Exception):
    pass


def validate(data):
    if not isinstance(data, dict) or set(data) != {"language", "timezone", "scheduler", "reports", "revision"}:
        raise ValueError("Invalid scheduler configuration")
    if not isinstance(data["timezone"], str) or not data["timezone"] or data["language"] not in ("en", "uk") or not isinstance(data["revision"], int) or isinstance(data["revision"], bool):
        raise ValueError("Invalid language or revision")
    settings = data["scheduler"]
    if not isinstance(settings, dict) or set(settings) != set(LIMITS) | {"catch_up"}:
        raise ValueError("Invalid settings")
    for key, (minimum, maximum) in LIMITS.items():
        value = settings[key]
        if type(value) is not int or not minimum <= value <= maximum:
            raise ValueError("Invalid setting: " + key)
    if type(settings["catch_up"]) is not bool:
        raise ValueError("Invalid catch_up")
    if data["timezone"] != from_yaml()["timezone"]:
        raise ValueError("Timezone must match the installed HA configuration")
    reports = data["reports"]
    if not isinstance(reports, dict) or set(reports) != set(TYPES):
        raise ValueError("Invalid report list")
    for report in reports.values():
        if not isinstance(report, dict) or set(report) != {"enabled", "send_time"}:
            raise ValueError("Invalid report settings")
        if type(report["enabled"]) is not bool or not isinstance(report["send_time"], str) or not TIME.fullmatch(report["send_time"]):
            raise ValueError("Invalid report time")


def from_yaml():
    source = yaml.safe_load(YAML_PATH.read_text(encoding="utf-8"))
    settings = source["scheduler"]
    reports = source["reports"]
    return {
        "language": os.environ.get("REPORT_LANGUAGE", "en") if os.environ.get("REPORT_LANGUAGE", "en") in ("en", "uk") else "en",
        "timezone": source["timezone"],
        "scheduler": {**{key: settings[key] for key in LIMITS}, "catch_up": settings["catch_up"]},
        "reports": {key: {
            "enabled": bool(reports[key]["enabled"]),
            "send_time": reports[key].get("send_time", "00:00"),
        } for key in TYPES},
        "revision": 0,
    }


def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.is_symlink():
        raise ValueError("Scheduler database path must not be a symlink")
    if not DB_PATH.exists():
        try:
            fd = os.open(DB_PATH, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            os.close(fd)
        except FileExistsError:
            pass
    conn = sqlite3.connect(DB_PATH, timeout=5)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def initialize(conn):
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS settings (
          id INTEGER PRIMARY KEY CHECK (id=1),
          revision INTEGER NOT NULL,
          body TEXT NOT NULL,
          updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS audit (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          changed_at TEXT NOT NULL,
          old_body TEXT NOT NULL,
          new_body TEXT NOT NULL
        );
    """)
    if not conn.execute("SELECT 1 FROM settings WHERE id=1").fetchone():
        initial = from_yaml()
        conn.execute("INSERT OR IGNORE INTO settings VALUES (1, 0, ?, ?)",
                     (json.dumps(initial, separators=(",", ":")), datetime.now().astimezone().isoformat()))
        conn.commit()


def load_config(*, initialize_database=False):
    if not DB_PATH.exists() and not initialize_database:
        return from_yaml()
    with connect() as conn:
        if initialize_database:
            initialize(conn)
        row = conn.execute("SELECT body FROM settings WHERE id=1").fetchone()
        return json.loads(row["body"]) if row else from_yaml()


def save_config(payload):
    validate(payload)
    with connect() as conn:
        initialize(conn)
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT revision, body FROM settings WHERE id=1").fetchone()
        if row["revision"] != payload["revision"]:
            raise ConflictError("Schedule changed")
        updated = dict(payload, revision=row["revision"] + 1)
        old = row["body"]
        new = json.dumps(updated, ensure_ascii=False, separators=(",", ":"))
        stamp = datetime.now().astimezone().isoformat()
        conn.execute("UPDATE settings SET revision=?, body=?, updated_at=? WHERE id=1",
                     (updated["revision"], new, stamp))
        if old != new:
            conn.execute("INSERT INTO audit(changed_at,old_body,new_body) VALUES (?,?,?)",
                         (stamp, old, new))
        conn.commit()
        return updated


def history():
    if not DB_PATH.exists():
        return []
    with connect() as conn:
        initialize(conn)
        return [{
            "id": row["id"], "changed_at": row["changed_at"],
            "old_values": json.loads(row["old_body"]),
            "new_values": json.loads(row["new_body"]),
        } for row in conn.execute("SELECT * FROM audit ORDER BY id DESC LIMIT 100")]


def next_runs(config):
    tz = ZoneInfo(config["timezone"])
    current = datetime.now(tz)
    midnight = current.replace(hour=0, minute=0, second=0, microsecond=0)
    result = {}
    for kind, entry in config["reports"].items():
        result[kind] = None
        if not entry["enabled"]:
            continue
        hours, minutes = map(int, entry["send_time"].split(":"))
        for offset in range(370):
            day = midnight + timedelta(days=offset)
            valid = (kind == "daily" or
                (kind == "weekly" and day.weekday() == 0) or
                (kind == "monthly" and day.day == 1) or
                (kind == "quarterly" and day.day == 1 and day.month in (1, 4, 7, 10)) or
                (kind == "yearly" and day.day == 1 and day.month == 1))
            if not valid:
                continue
            target = day.replace(hour=hours, minute=minutes)
            ready = datetime.fromtimestamp(max(
                target.timestamp(),
                day.timestamp() + config["scheduler"]["statistics_delay_minutes"] * 60
            ), tz)
            if ready > current:
                result[kind] = ready.isoformat()
                break
    return result


def public_config():
    config = load_config(initialize_database=True)
    return dict(config, next_execution=next_runs(config))
