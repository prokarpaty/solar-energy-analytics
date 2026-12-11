#!/usr/bin/env python3
"""Read-only, secret-safe diagnostics for missing Solar Energy Analytics emails.

Run on the HA host: sudo python3 scripts/diagnose_delivery.py
No SMTP calls, scheduler restarts, database writes or external uploads.
"""
import json
import os
import sqlite3
import subprocess
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
STATE = BASE / "state"
SENSITIVE_KEYS = ("SMTP_PASSWORD", "TOKEN", "SECRET", "KEY", "PASS", "AUTH")


def section(name):
    print("\n=== " + name + " ===")


def env_settings():
    result = {}
    path = BASE / ".env"
    if not path.is_file():
        return result
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if "=" not in line or line.startswith("#"):
            continue
        key, value = line.split("=", 1)
        result[key.strip()] = value.strip()
    return result


def docker(*args, timeout=12):
    try:
        command = subprocess.run(
            ["docker", *args], capture_output=True, text=True,
            timeout=timeout, check=False,
        )
        return command.returncode, command.stdout, command.stderr
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, "", type(exc).__name__


def readonly_sqlite(path, sql, params=()):
    if not path.is_file():
        return []
    db = sqlite3.connect(f"file:{path.resolve()}?mode=ro", uri=True, timeout=2)
    try:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute(sql, params)]
    finally:
        db.close()


def classify_error(message):
    """Only emit a category, never raw SMTP responses or user-supplied strings."""
    if not message:
        return "-"
    s = str(message).lower()
    for label, terms in (
        ("SMTP authentication", ("authentication", "535", "534", "invalid credentials", "login failed")),
        ("SMTP relay rejected", ("recipient rejected", "relay access", "550", "553")),
        ("SMTP TLS", ("ssl", "tls", "certificate")),
        ("SMTP connectivity", ("connection refused", "timed out", "timeout", "network is unreachable", "dns")),
        ("Home Assistant or sensor source", ("home assistant", "sensor", "statistics", "websocket")),
        ("Report generation", ("generate", "report", "pdf", "permission denied", "no such file")),
    ):
        if any(term in s for term in terms):
            return label
    return "Other error (details withheld)"


def main():
    section("READ-ONLY SOLAR REPORT DIAGNOSTICS")
    print("Timestamp UTC:", datetime.now(timezone.utc).isoformat(timespec="seconds"))
    print("Project:", str(BASE))
    print("No credentials, recipient addresses, or raw SMTP error messages printed.")

    section("SCHEDULER CONTAINER")
    code, out, err = docker("ps", "-a", "--filter", "name=^/solar-reports$", "--format",
                            "{{.Names}} | {{.Status}} | {{.Image}}")
    print(out.strip() or ("Docker unavailable: " + err[:150] if code else "solar-reports container not found"))
    code, out, _ = docker("inspect", "solar-reports", "--format",
                          "Running={{.State.Running}} RestartCount={{.RestartCount}} ExitCode={{.State.ExitCode}}")
    if code == 0:
        print(out.strip())

    section("SMTP AND REPORT SETTINGS (REDACTED)")
    config = env_settings()
    for key in ("SMTP_ENABLED", "LOCAL_REPORTS_ENABLED", "REPORT_TIMEZONE",
                "REPORT_LANGUAGE", "SMTP_PORT", "SMTP_STARTTLS"):
        print(key + ":", config.get(key, "<unset>"))
    print("SMTP_HOST:", "configured" if config.get("SMTP_HOST") else "<unset>")
    print("SMTP_TO:", "configured" if config.get("SMTP_TO") else "<unset>")
    print("SMTP_PASSWORD_FILE:", "configured" if config.get("SMTP_PASSWORD_FILE") else "<unset>")
    if config.get("SMTP_PASSWORD_FILE"):
        mounted = BASE / "secrets" / Path(config["SMTP_PASSWORD_FILE"]).name
        print("SMTP password file exists:", mounted.is_file())

    section("SAVED REPORT SCHEDULE")
    db_path = STATE / "scheduler-settings.sqlite"
    try:
        rows = readonly_sqlite(db_path, "SELECT revision,body,updated_at FROM settings WHERE id=1")
        if rows:
            row = rows[0]
            schedule = json.loads(row["body"])
            print("Revision:", row["revision"], "Updated:", row["updated_at"])
            for kind, entry in (schedule.get("reports") or {}).items():
                print(kind + ":", "enabled" if entry.get("enabled") else "disabled",
                      "send_time", entry.get("send_time", "?"))
            print("Catch-up enabled:", schedule.get("scheduler", {}).get("catch_up"))
        else:
            print("No saved DB schedule; fallback YAML may be in use.")
    except Exception as exc:
        print("Schedule read error:", type(exc).__name__)

    section("RECENT DELIVERY JOBS")
    path = STATE / "scheduler.sqlite"
    try:
        rows = readonly_sqlite(
            path, "SELECT report_id,report_type,status,attempts,updated_at,last_error "
                  "FROM jobs ORDER BY updated_at DESC LIMIT 25"
        )
        if not rows:
            print("No jobs found (database absent or no entries).")
        else:
            for row in rows:
                print(row["report_id"], "|", row["status"], "| tries:", row["attempts"],
                      "| updated:", row["updated_at"],
                      "| issue:", classify_error(row["last_error"]))
            print("Status counts among last 25:", dict(Counter(row["status"] for row in rows)))
    except Exception as exc:
        print("Job read error:", type(exc).__name__)

    section("SCHEDULER LOG EVENT COUNTS (LAST 48 HOURS)")
    code, logs, err = docker("logs", "--since", "48h", "--tail", "1500", "solar-reports", timeout=15)
    if code:
        print("Unable to retrieve container log:", err[:150])
    else:
        matches = {
            "smtp_accepted": ("report accepted by smtp server", "message-id:"),
            "reported_success": ("| success |",),
            "failure": ("| error |", "| exception |", "| failed |", "traceback"),
            "queued": ("| queued ",),
            "retry": ("retry", "next attempt"),
            "disabled": ("disabled", "smtp not configured"),
        }
        lowercase = logs.lower().splitlines()
        for name, terms in matches.items():
            print(name + ":", sum(any(term in line for term in terms) for line in lowercase))
        print("Log lines in sample:", len(lowercase))

    section("RECENT GENERATED REPORT FILES")
    files = sorted(
        (p for p in (BASE / "reports").rglob("solar-*") if p.is_file()
         and p.suffix in (".pdf", ".html", ".json")),
        key=lambda p: p.stat().st_mtime, reverse=True
    )[:12]
    for p in files:
        print(datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).isoformat(timespec="minutes"),
              p.relative_to(BASE), p.stat().st_size, "bytes")
    if not files:
        print("No report files found.")

    section("SUMMARY HINT")
    if config.get("SMTP_ENABLED", "").lower() != "true":
        print("SMTP_ENABLED is not true; scheduled email delivery is disabled.")
    elif not files:
        print("No local reports found; inspect scheduler generation before SMTP.")
    else:
        print("Match job statuses and timestamps to determine why email did not arrive.")


if __name__ == "__main__":
    main()
