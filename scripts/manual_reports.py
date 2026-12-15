"""Durable administrator report requests shared with the existing scheduler."""
import os
import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo
from pathlib import Path
from secure_files import private_database

TYPES = ("daily", "weekly", "monthly", "quarterly", "yearly")

@contextmanager
def db():
    directory = Path(os.getenv("SMTP_SETTINGS_FILE", "/app/state/smtp/settings.json")).parent
    connection = private_database(directory / "manual-reports.sqlite")
    connection.row_factory = sqlite3.Row
    connection.execute("""CREATE TABLE IF NOT EXISTS manual_jobs (
        id TEXT PRIMARY KEY, period TEXT NOT NULL, reference TEXT NOT NULL,
        language TEXT NOT NULL, email INTEGER NOT NULL, state TEXT NOT NULL,
        created TEXT NOT NULL, updated TEXT NOT NULL, report TEXT, error TEXT
    )""")
    connection.commit()
    try:
        with connection:
            yield connection
    finally:
        connection.close()

def timestamp():
    return datetime.now(timezone.utc).isoformat()

def submit(data):
    if not isinstance(data, dict) or set(data) != {"period","reference","language","email"}:
        raise ValueError("Invalid fields")
    if data["period"] not in TYPES or data["language"] not in ("uk","en") or type(data["email"]) is not bool:
        raise ValueError("Invalid parameters")
    reference = date.fromisoformat(data["reference"])
    if reference.isoformat() != data["reference"] or not date(2000,1,1) <= reference <= datetime.now(ZoneInfo("Europe/Kyiv")).date():
        raise ValueError("Invalid reference date")
    with db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("SELECT count(*) FROM manual_jobs WHERE state IN ('queued','generating','sending')").fetchone()[0] >= 5:
            raise BlockingIOError("Queue full")
        ident = uuid.uuid4().hex
        now = timestamp()
        conn.execute("INSERT INTO manual_jobs VALUES (?,?,?,?,?,'queued',?,?,NULL,NULL)",
            (ident,data["period"],reference.isoformat(),data["language"],int(data["email"]),now,now))
        conn.execute("""DELETE FROM manual_jobs WHERE id IN (
            SELECT id FROM manual_jobs WHERE state IN ('completed','failed')
            ORDER BY created DESC LIMIT -1 OFFSET 100)""")
    return {"id":ident,"state":"queued"}

def history():
    with db() as conn:
        rows = conn.execute("SELECT * FROM manual_jobs ORDER BY created DESC LIMIT 50").fetchall()
        return {"jobs":[dict(r) for r in rows]}

def change(ident, state, report=None, error=None):
    with db() as conn:
        conn.execute("UPDATE manual_jobs SET state=?,updated=?,report=coalesce(?,report),error=? WHERE id=?",
                     (state,timestamp(),report,error,ident))

def recover():
    with db() as conn:
        conn.execute("UPDATE manual_jobs SET state='failed',error='worker_interrupted',updated=? WHERE state='generating'", (timestamp(),))
        conn.execute("UPDATE manual_jobs SET state='unknown',error='delivery_interrupted',updated=? WHERE state='sending'", (timestamp(),))

def blocked(report, excluding=""):
    with db() as conn:
        return conn.execute("SELECT 1 FROM manual_jobs WHERE report=? AND state IN ('sending','unknown') AND id!=?",
                            (report,excluding)).fetchone() is not None

def claim():
    with db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row=conn.execute("SELECT * FROM manual_jobs WHERE state='queued' ORDER BY created LIMIT 1").fetchone()
        if row:
            conn.execute("UPDATE manual_jobs SET state='generating',updated=? WHERE id=?", (timestamp(),row["id"]))
            return dict(row)
    return None

def db_available():
    return Path(os.getenv('SMTP_SETTINGS_FILE','/app/state/smtp/settings.json')).parent.is_dir()
