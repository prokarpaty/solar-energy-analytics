import os
import re
import sys
from report_loader import load_validated_report
from report_paths import secure_report_directory
import time
import yaml
import signal
import sqlite3
import logging
import argparse
import subprocess
import fcntl

from pathlib import Path
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from schedule_times import delivery_ready_at
from scheduler_store import load_config as load_web_configuration
from secure_files import PrivateRotatingFileHandler, private_append, private_database

from ha_client import get_period, CONFIG as SENSORS, TZ as REPORT_TZ, numeric, valid_rows


BASE = Path("/app")
STATE = BASE / "state"
LOGS = BASE / "logs"
SCRIPTS = BASE / "scripts"

REPORTS = Path(
    os.environ.get("REPORT_DIRECTORY", "/app/reports")
)

DB = STATE / "scheduler.sqlite"

CONFIG = yaml.safe_load(
    (BASE / "config/schedule.yaml").read_text()
)

TZ = ZoneInfo(CONFIG["timezone"])
if TZ.key != REPORT_TZ.key:
    raise ValueError("Schedule timezone must match REPORT_TIMEZONE")
# The legacy YAML remains the safe initial default.
_stored = load_web_configuration()
CONFIG["reports"] = _stored["reports"]
CONFIG["scheduler"] = _stored["scheduler"]
SETTINGS = CONFIG["scheduler"]
os.environ["REPORT_LANGUAGE"] = _stored["language"]

CHECK_INTERVAL = SETTINGS["check_interval_seconds"]
DELAY = SETTINGS["statistics_delay_minutes"]
RETRY = SETTINGS["retry_interval_minutes"]
MAX_ATTEMPTS = SETTINGS["max_attempts"]
CATCH_UP_DAYS = SETTINGS["catch_up_days"]

STOP = False

logging.Formatter.converter = time.gmtime

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s UTC | %(levelname)s | %(message)s",
    handlers=[
        logging.StreamHandler(),
        PrivateRotatingFileHandler(
            LOGS / "scheduler.log",
            maxBytes=5 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8"
        )
    ]
)

log = logging.getLogger("solar-scheduler")


def reload_configuration(conn):
    global CONFIG, SETTINGS, CHECK_INTERVAL, DELAY, RETRY, MAX_ATTEMPTS, CATCH_UP_DAYS
    new = load_web_configuration()
    if new["timezone"] != TZ.key:
        raise ValueError("Web scheduler timezone differs from installation timezone")
    if new["reports"] == CONFIG["reports"] and new["scheduler"] == CONFIG["scheduler"] and new["language"] == os.environ.get("REPORT_LANGUAGE"):
        return
    with conn:
        for job in conn.execute("""
            SELECT report_id, report_type, scheduled_at FROM jobs
            WHERE status='pending' AND attempts=0
        """).fetchall():
            entry = new["reports"][job["report_type"]]
            ready_at = delivery_ready_at(
                datetime.fromisoformat(job["scheduled_at"]),
                entry, new["scheduler"]["statistics_delay_minutes"])
            conn.execute("""
                UPDATE jobs SET next_attempt=?, updated_at=?
                WHERE report_id=? AND status='pending' AND attempts=0
            """, (ready_at, now().isoformat(), job["report_id"]))
    CONFIG["reports"] = new["reports"]
    CONFIG["scheduler"] = new["scheduler"]
    SETTINGS = CONFIG["scheduler"]
    CHECK_INTERVAL = SETTINGS["check_interval_seconds"]
    DELAY = SETTINGS["statistics_delay_minutes"]
    RETRY = SETTINGS["retry_interval_minutes"]
    MAX_ATTEMPTS = SETTINGS["max_attempts"]
    CATCH_UP_DAYS = SETTINGS["catch_up_days"]
    os.environ["REPORT_LANGUAGE"] = new["language"]
    log.info("Web scheduler configuration reloaded")


def now():
    return datetime.now(TZ)


def stop_handler(signum, frame):
    global STOP
    STOP = True
    log.info("Shutdown requested")


signal.signal(signal.SIGTERM, stop_handler)
signal.signal(signal.SIGINT, stop_handler)


def connect():
    conn = private_database(DB, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def initialize(conn):

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS metadata (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS jobs (
            report_id TEXT PRIMARY KEY,
            report_type TEXT NOT NULL,
            scheduled_at TEXT NOT NULL,
            source TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            attempts INTEGER NOT NULL DEFAULT 0,
            next_attempt REAL NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL,
            last_error TEXT
        );

        CREATE INDEX IF NOT EXISTS idx_jobs_status
        ON jobs(status, next_attempt);
    """)

    conn.execute("""
        INSERT OR IGNORE INTO metadata(key, value)
        VALUES ('activated_at', ?)
    """, (now().isoformat(),))

    conn.commit()


def report_details(report_type, scheduled):

    start, end = get_period(
        report_type,
        now=scheduled
    )

    last = end.date() - timedelta(days=1)

    report_id = (
        f"solar-{report_type}-"
        f"{start.date()}_{last}"
    )

    source = (
        REPORTS / report_type /
        f"{report_id}.json"
    )

    return report_id, source


def import_delivery_history(conn):

    path = LOGS / "email-delivery.log"

    if not path.exists():
        return

    pattern = re.compile(
        r"SUCCESS \| "
        r"(solar-(daily|weekly|monthly|quarterly|yearly)-"
        r"\d{4}-\d{2}-\d{2}_"
        r"(\d{4}-\d{2}-\d{2}))\.json"
        r" \| Message-ID:"
    )

    imported = 0

    for line in path.read_text(
        encoding="utf-8",
        errors="replace"
    ).splitlines():

        match = pattern.search(line)

        if not match:
            continue

        report_id, report_type, last = match.groups()

        scheduled = (
            datetime.fromisoformat(last)
            .replace(tzinfo=TZ)
            + timedelta(days=1)
        )

        source = (
            REPORTS / report_type /
            f"{report_id}.json"
        )

        cursor = conn.execute("""
            INSERT INTO jobs (
                report_id, report_type,
                scheduled_at, source,
                status, updated_at
            )
            VALUES (?, ?, ?, ?, 'sent', ?)
            ON CONFLICT(report_id) DO UPDATE SET
                status = 'sent',
                updated_at = excluded.updated_at,
                last_error = NULL
            WHERE jobs.status != 'sent'
        """, (
            report_id,
            report_type,
            scheduled.isoformat(),
            str(source),
            now().isoformat()
        ))

        imported += cursor.rowcount

    conn.commit()

    log.info(
        "Imported or reconciled %d successful deliveries",
        imported
    )


def recover_interrupted_jobs(conn):

    conn.execute("""
        UPDATE jobs
        SET status = CASE WHEN attempts >= ? THEN 'failed' ELSE 'retry' END,
            next_attempt = 0,
            updated_at = ?,
            last_error = 'Interrupted during generation'
        WHERE status = 'generating'
    """, (MAX_ATTEMPTS, now().isoformat()))

    conn.execute("""
        UPDATE jobs
        SET status = 'unknown',
            updated_at = ?,
            last_error = 'Interrupted during SMTP delivery'
        WHERE status = 'sending'
    """, (now().isoformat(),))

    conn.commit()


def is_scheduled(report_type, day):

    if report_type == "daily":
        return True

    if report_type == "weekly":
        return day.weekday() == 0

    if report_type == "monthly":
        return day.day == 1

    if report_type == "quarterly":
        return (
            day.day == 1
            and day.month in (1, 4, 7, 10)
        )

    if report_type == "yearly":
        return day.month == 1 and day.day == 1

    return False


def enqueue_jobs(conn):

    current = now()

    activated = datetime.fromisoformat(
        conn.execute("""
            SELECT value FROM metadata
            WHERE key = 'activated_at'
        """).fetchone()["value"]
    )

    days = (
        CATCH_UP_DAYS
        if SETTINGS.get("catch_up", True)
        else 0
    )

    for offset in range(days, -1, -1):

        scheduled = (
            current - timedelta(days=offset)
        ).replace(
            hour=0,
            minute=0,
            second=0,
            microsecond=0
        )

        if scheduled > current:
            continue

        for report_type, config in CONFIG["reports"].items():

            if not config["enabled"]:
                continue

            if not is_scheduled(report_type, scheduled):
                continue

            report_id, source = report_details(
                report_type, scheduled
            )

            ready_at = delivery_ready_at(scheduled, config, DELAY)

            if ready_at < activated.timestamp():
                continue

            cursor = conn.execute("""
                INSERT OR IGNORE INTO jobs (
                    report_id, report_type,
                    scheduled_at, source,
                    status, next_attempt, updated_at
                )
                VALUES (?, ?, ?, ?, 'pending', ?, ?)
            """, (
                report_id,
                report_type,
                scheduled.isoformat(),
                str(source),
                ready_at,
                current.isoformat()
            ))

            if cursor.rowcount:
                log.info(
                    "Queued %s | ready at %s",
                    report_id,
                    datetime.fromtimestamp(
                        ready_at, TZ
                    ).isoformat()
                )

    conn.commit()


def update_job(conn, report_id, status,
               error=None, next_attempt=0):

    conn.execute("""
        UPDATE jobs
        SET status = ?,
            last_error = ?,
            next_attempt = ?,
            updated_at = ?
        WHERE report_id = ?
    """, (
        status,
        error,
        next_attempt,
        now().isoformat(),
        report_id
    ))

    conn.commit()


def run_script(script, *args, env=None):

    command = [
        sys.executable,
        str(SCRIPTS / script),
        *map(str, args)
    ]

    log.info("Executing %s", script)

    # Do not capture subprocess output: upstream failures may include secrets.
    # CalledProcessError still preserves the exit code for stage diagnostics.
    subprocess.run(
        command,
        check=True,
        timeout=1800,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )


def statistics_ready(source, *, expected=None):

    data = load_validated_report(
        source, energy_mapping=SENSORS["energy"]
    )

    if expected is not None:
        report_type, scheduled = expected
        start, end = get_period(report_type, now=scheduled)

        if (
            data["report_type"] != report_type
            or data["timezone"] != REPORT_TZ.key
            or datetime.fromisoformat(data["start"]) != start
            or datetime.fromisoformat(data["end"]) != end
        ):
            raise ValueError("Scheduled report identity mismatch")

    end = datetime.fromisoformat(data["end"])

    last_hour = int(
        (end.timestamp() - 3600) * 1000
    )

    raw = data["raw"]["energy"]

    missing = []

    for name, entity in SENSORS["energy"].items():
        if name not in data["energy"]:
            continue

        rows = raw.get(entity, [])

        valid = valid_rows(rows, datetime.fromtimestamp(last_hour / 1000, TZ), end)
        found = any(
            numeric(row.get("change"))
            and row["change"] >= 0
            for row in valid.values()
        )
        if not found:
            missing.append(name)

    return missing


def validate_job_identity(job, scheduled):
    if scheduled.tzinfo is None:
        raise ValueError("Invalid scheduled timestamp")

    local = scheduled.astimezone(TZ)

    if (
        local.hour or local.minute
        or local.second or local.microsecond
        or local > now()
        or not is_scheduled(job["report_type"], local)
    ):
        raise ValueError("Invalid scheduled report period")

    report_id, expected_source = report_details(
        job["report_type"], local
    )

    if (
        job["report_id"] != report_id
        or Path(job["source"]) != expected_source
    ):
        raise ValueError("Invalid scheduled report path")

    secure_report_directory(expected_source.parent)


def smtp_delivery_enabled():
    import smtp_settings
    return smtp_settings.enabled()


def automatic_generation_enabled():
    # Local-only installations can schedule reports without SMTP.
    return smtp_delivery_enabled() or os.getenv("LOCAL_REPORTS_ENABLED", "").lower() == "true"


def process_job(conn, job):

    report_id = job["report_id"]
    source = Path(job["source"])

    if STOP or not CONFIG["reports"].get(job["report_type"], {}).get("enabled"):
        return
    if not automatic_generation_enabled():
        return

    # Claim and increment in a single durable transaction.
    cursor = conn.execute("""
        UPDATE jobs SET attempts = attempts + 1, status = 'generating',
            updated_at = ?, last_error = NULL
        WHERE report_id = ? AND status IN ('pending', 'retry')
            AND attempts < ? AND next_attempt <= ?
    """, (now().isoformat(), report_id, MAX_ATTEMPTS, time.time()))
    conn.commit()
    if not cursor.rowcount:
        return
    attempts = conn.execute("SELECT attempts FROM jobs WHERE report_id = ?",
                            (report_id,)).fetchone()[0]

    log.info(
        "Processing %s | attempt %d/%d",
        report_id, attempts, MAX_ATTEMPTS
    )

    stage = "identity"
    try:

        scheduled = datetime.fromisoformat(
            job["scheduled_at"]
        )

        validate_job_identity(job, scheduled)

        stage = "generation"
        run_script(
            "generate_report.py",
            "--type", job["report_type"],
            "--as-of", scheduled.date()
        )

        stage = "validation"
        missing = statistics_ready(
            source,
            expected=(job["report_type"], scheduled)
        )

        if missing and attempts < MAX_ATTEMPTS:

            raise RuntimeError(
                "Final-hour statistics missing: "
                + ", ".join(missing)
            )

        if missing:
            log.warning(
                "Sending report with incomplete data: %s",
                ", ".join(missing)
            )

        stage = "rendering"
        run_script(
            "render_report.py",
            source
        )

        stage = "attachments"
        for extension in (".pdf", ".html"):

            attachment = source.with_suffix(extension)

            if (
                not attachment.is_file()
                or attachment.stat().st_size == 0
            ):
                raise RuntimeError(
                    f"Invalid attachment: {attachment}"
                )

        if STOP:
            update_job(
                conn, report_id, "failed" if attempts >= MAX_ATTEMPTS else "retry",
                "Shutdown before sending"
            )
            return

    except Exception as exc:
        # Avoid generic "generation failed" for validation/rendering errors.
        # Never log exception text: it may contain credentials or URLs.
        code = (
            f", exit={exc.returncode}"
            if isinstance(exc, subprocess.CalledProcessError) else ""
        )
        error = f"{stage}: {type(exc).__name__}{code}"
        log.error("Report %s failed at %s (%s%s)",
                  report_id, stage, type(exc).__name__, code)

        if attempts < MAX_ATTEMPTS:

            update_job(
                conn,
                report_id,
                "retry",
                error,
                time.time() + RETRY * 60
            )

        else:

            update_job(
                conn,
                report_id,
                "failed",
                error
            )

        return

    if not smtp_delivery_enabled():
        update_job(conn, report_id, "generated")
        log.info("GENERATED | %s (SMTP disabled)", report_id)
        return

    import manual_reports
    if manual_reports.db_available() and manual_reports.blocked(report_id):
        update_job(conn, report_id, "unknown", "Manual delivery requires review")
        return
    import_delivery_history(conn)
    if conn.execute("SELECT status FROM jobs WHERE report_id = ?", (report_id,)).fetchone()[0] == "sent":
        return
    update_job(conn, report_id, "sending")

    try:

        run_script(
            "send_report.py",
            source
        )

    except Exception as exc:

        # Reconcile any SMTP success recorded before
        # the process terminated.
        import_delivery_history(conn)

        status = conn.execute("""
            SELECT status FROM jobs
            WHERE report_id = ?
        """, (report_id,)).fetchone()["status"]

        if status != "sent":
            code = exc.returncode if isinstance(exc, subprocess.CalledProcessError) else None
            outcome = {20: "retry", 21: "failed", 22: "unknown"}.get(code, "unknown")
            if outcome == "retry" and attempts >= MAX_ATTEMPTS:
                outcome = "failed"
            update_job(conn, report_id, outcome,
                       f"SMTP subprocess outcome: {code}",
                       time.time() + RETRY * 60 if outcome == "retry" else 0)
            log.warning("SMTP delivery %s: %s", outcome, report_id)

        return

    update_job(conn, report_id, "sent")

    log.info("DELIVERED | %s", report_id)


def show_status(conn):

    print("\n=== SCHEDULER DELIVERY HISTORY ===\n")

    for row in conn.execute("""
        SELECT report_id, status, attempts, updated_at
        FROM jobs
        ORDER BY scheduled_at DESC, report_type
    """):

        print(
            f"{row['report_id']:48} "
            f"{row['status']:12} "
            f"attempts={row['attempts']} "
            f"{row['updated_at']}"
        )


def show_schedule():

    print("\n=== NEXT SCHEDULED REPORTS ===\n")

    current = now()

    for report_type, config in CONFIG["reports"].items():

        if not config["enabled"]:

            print(f"{report_type:12} DISABLED")
            continue

        for offset in range(367):

            candidate = (
                current + timedelta(days=offset)
            ).replace(
                hour=0,
                minute=0,
                second=0,
                microsecond=0
            )

            if not is_scheduled(report_type, candidate):
                continue

            ready_at = datetime.fromtimestamp(
                delivery_ready_at(candidate, config, DELAY), TZ
            )
            if ready_at <= current:
                continue

            report_id, _ = report_details(
                report_type, candidate
            )
            print(
                f"{report_type:12} {ready_at.isoformat()} | "
                f"{report_id}"
            )

            break


def has_delivery_record(source):
    history = LOGS / "email-delivery.log"
    if not history.is_file():
        return False
    marker = f"SUCCESS | {source.name} | Message-ID:"
    with history.open(encoding="utf-8", errors="replace") as stream:
        return any(marker in line for line in stream)


def regenerate_manual_bundle(job, reference, source):
    import tempfile
    from report_integrity import load_manifest
    secure_report_directory(source.parent)
    with tempfile.TemporaryDirectory(prefix=".manual-",dir=source.parent) as temporary:
        env = {**os.environ,"REPORT_DIRECTORY":temporary}
        candidate = Path(temporary)/job["period"]/source.name
        run_script("generate_report.py","--type",job["period"],"--as-of",job["reference"],env=env)
        run_script("render_report.py",candidate,"--language",job["language"])
        statistics_ready(candidate,expected=(job["period"],reference))
        load_manifest(candidate)
        extensions = (".json",".html",".pdf",".manifest.json")
        for ext in extensions:
            if not candidate.with_suffix(ext).is_file():
                raise ValueError("Incomplete regenerated bundle")
        source.with_suffix(".manifest.json").unlink(missing_ok=True)
        for ext in extensions:
            os.replace(candidate.with_suffix(ext),source.with_suffix(ext))


def process_manual_report(conn):
    import manual_reports
    job = manual_reports.claim()
    if not job:
        return False
    ident = job["id"]
    stage = "generation"
    report_id = None
    try:
        reference = datetime.fromisoformat(job["reference"]).replace(tzinfo=TZ)
        report_id, source = report_details(job["period"], reference)
        manual_reports.change(ident, "generating", report_id)
        # Never overwrite an already published bundle simply to send it again.
        from report_integrity import load_manifest
        existing = all(source.with_suffix(ext).is_file() for ext in (".json",".pdf",".html",".manifest.json"))
        if job["regenerate"] or not existing:
            regenerate_manual_bundle(job, reference, source)
        elif load_manifest(source)["language"] != job["language"]:
            run_script("render_report.py",source,"--language",job["language"])
        stage = "validation"
        missing = statistics_ready(source, expected=(job["period"],reference))
        if not job["email"]:
            manual_reports.change(ident,"completed",report_id,"incomplete_data" if missing else None)
            return True
        if missing:
            manual_reports.change(ident,"failed",report_id,"incomplete_data")
            return True
        import smtp_settings
        try:
            smtp_settings.password(smtp_settings.load())
        except ValueError:
            manual_reports.change(ident,"failed",report_id,"smtp_password_required")
            return True
        scheduled = conn.execute("SELECT status FROM jobs WHERE report_id=?", (report_id,)).fetchone()
        if (scheduled and scheduled["status"] in ("unknown","sending")) or manual_reports.blocked(report_id,ident):
            manual_reports.change(ident,"failed",report_id,"delivery_requires_review")
            return True
        previously_accepted = has_delivery_record(source)
        if previously_accepted and not job["resend"]:
            manual_reports.change(ident,"completed",report_id,"already_sent")
            return True
        if scheduled and scheduled["status"] == "sent" and not previously_accepted:
            manual_reports.change(ident,"failed",report_id,"delivery_requires_review")
            return True
        stage = "sending"
        manual_reports.change(ident,"sending",report_id)
        from report_integrity import load_manifest
        history = LOGS / "email-delivery.log"
        before = history.stat().st_size if history.exists() else 0
        args = ["--resend"] if job["resend"] else []
        run_script("send_report.py",source,"--language",load_manifest(source)["language"],"--manual",*args)
        import_delivery_history(conn)
        marker = f"SUCCESS | {source.name} | Message-ID:".encode()
        accepted = False
        if history.is_file():
            with history.open("rb") as stream:
                stream.seek(before)
                accepted = any(marker in line for line in stream)
        if accepted:
            manual_reports.change(ident,"completed",report_id,"smtp_resent" if previously_accepted else "smtp_accepted")
        elif has_delivery_record(source) and not job["resend"]:
            manual_reports.change(ident,"completed",report_id,"already_sent")
        else:
            manual_reports.change(ident,"unknown",report_id,"delivery_record_missing")
    except Exception as exc:
        code = exc.returncode if isinstance(exc, subprocess.CalledProcessError) else None
        state = "unknown" if stage == "sending" and code not in (20,21) else "failed"
        manual_reports.change(ident,state,report_id,stage+"_failed")
    return True


def main():
    os.umask(0o077)

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--init", action="store_true"
    )

    parser.add_argument(
        "--status", action="store_true"
    )

    parser.add_argument(
        "--schedule", action="store_true"
    )

    args = parser.parse_args()

    if args.schedule:
        show_schedule()
        return

    if args.status:
        with connect() as conn:
            show_status(conn)
        return

    lock = private_append(STATE / "scheduler.lock")

    try:
        fcntl.flock(
            lock,
            fcntl.LOCK_EX | fcntl.LOCK_NB
        )
    except BlockingIOError:
        raise SystemExit("Scheduler already running")

    with connect() as conn:

        initialize(conn)

        import_delivery_history(conn)

        recover_interrupted_jobs(conn)
        import manual_reports
        if manual_reports.db_available():
            manual_reports.recover()

        if args.init:

            show_status(conn)
            show_schedule()
            return

        log.info(
            "Solar Reports scheduler started | timezone=%s",
            TZ
        )

        show_schedule()

        while not STOP:

            try:

                reload_configuration(conn)
                enqueue_jobs(conn)
                if manual_reports.db_available() and process_manual_report(conn):
                    continue

                job = next((row for row in conn.execute("""
                    SELECT * FROM jobs
                    WHERE status IN ('pending', 'retry')
                      AND next_attempt <= ? AND attempts < ?
                    ORDER BY scheduled_at,
                        CASE report_type
                            WHEN 'daily' THEN 1
                            WHEN 'weekly' THEN 2
                            WHEN 'monthly' THEN 3
                            WHEN 'quarterly' THEN 4
                            WHEN 'yearly' THEN 5
                            ELSE 6
                        END
                """, (time.time(), MAX_ATTEMPTS))
                    if CONFIG["reports"].get(row["report_type"], {}).get("enabled")
                    and automatic_generation_enabled()), None)

                if job:

                    process_job(conn, job)
                    continue

            except Exception:

                log.error("Scheduler loop failed")

            for _ in range(CHECK_INTERVAL):

                if STOP:
                    break

                time.sleep(1)

        log.info("Scheduler stopped")


if __name__ == "__main__":
    main()
