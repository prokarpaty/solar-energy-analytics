"""Durable administrator report requests shared with the existing scheduler."""
import os
import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timezone, timedelta
import re
import stat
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
    connection.execute("BEGIN IMMEDIATE")
    columns = {row[1] for row in connection.execute("PRAGMA table_info(manual_jobs)")}
    for name in ("resend", "regenerate"):
        if name not in columns:
            connection.execute(f"ALTER TABLE manual_jobs ADD COLUMN {name} INTEGER NOT NULL DEFAULT 0")
    connection.commit()
    try:
        with connection:
            yield connection
    finally:
        connection.close()

def timestamp():
    return datetime.now(timezone.utc).isoformat()

def period_dates(period, selected):
    if period not in TYPES or not isinstance(selected, str):
        raise ValueError("Invalid report date")
    day = date.fromisoformat(selected)
    today = datetime.now(ZoneInfo("Europe/Kyiv")).date()
    if day.isoformat() != selected or not date(2000,1,1) <= day <= today:
        raise ValueError("Invalid report date")
    if period == "daily":
        start, end = day, day+timedelta(days=1)
    elif period == "weekly":
        start = day-timedelta(days=day.weekday())
        end = start+timedelta(days=7)
    elif period in ("monthly","quarterly"):
        step = 1 if period == "monthly" else 3
        month = day.month if step == 1 else ((day.month-1)//3)*3+1
        start = day.replace(month=month,day=1)
        year,m = divmod(start.year*12+start.month-1+step,12)
        end = date(year,m+1,1)
    else:
        start,end = date(day.year,1,1),date(day.year+1,1,1)
    if end > today:
        raise ValueError("Report period is not complete")
    return start,end

def inspect_period(period, selected):
    start,end = period_dates(period,selected)
    last = end-timedelta(days=1)
    report = f"solar-{period}-{start}_{last}"
    marker = "SUCCESS | "+report+".json | Message-ID:"
    previous = None
    try:
        fd = os.open(os.getenv("MANUAL_DELIVERY_LOG","/app/logs/email-delivery.log"),os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,"rb") as stream:
            info = os.fstat(stream.fileno())
            if stat.S_ISREG(info.st_mode) and info.st_size <= 32*1024*1024:
                for line in stream:
                    text = line.decode("utf-8",errors="replace")
                    if marker in text:
                        match = re.match(r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) UTC \|",text)
                        previous = {"recorded":True,"accepted_at":match.group(1).replace(" ","T")+"Z" if match else None}
    except OSError:
        pass
    return {"report":report,"start":str(start),"end":str(last),"previous_acceptance":previous}

def submit(data):
    required = {"period","language","email"}
    if not isinstance(data,dict) or not required <= set(data) or set(data)-required-{"date","reference","resend","regenerate"} or ("date" in data)==("reference" in data):
        raise ValueError("Invalid fields")
    resend,regenerate = data.get("resend",False),data.get("regenerate",False)
    if type(resend) is not bool or type(regenerate) is not bool or (resend and data["email"] is not True):
        raise ValueError("Invalid manual options")
    if data["period"] not in TYPES or data["language"] not in ("uk","en") or type(data["email"]) is not bool:
        raise ValueError("Invalid parameters")
    if "date" in data:
        _,reference = period_dates(data["period"],data["date"])
    else:
        reference = date.fromisoformat(data["reference"])
        if reference.isoformat() != data["reference"] or not date(2000,1,1) <= reference <= datetime.now(ZoneInfo("Europe/Kyiv")).date():
            raise ValueError("Invalid reference date")
    with db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("SELECT count(*) FROM manual_jobs WHERE state IN ('queued','generating','sending')").fetchone()[0] >= 5:
            raise BlockingIOError("Queue full")
        ident = uuid.uuid4().hex
        now = timestamp()
        conn.execute("INSERT INTO manual_jobs (id,period,reference,language,email,state,created,updated,report,error,resend,regenerate) VALUES (?,?,?,?,?,'queued',?,?,NULL,NULL,?,?)",
            (ident,data["period"],reference.isoformat(),data["language"],int(data["email"]),now,now,int(resend),int(regenerate)))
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
