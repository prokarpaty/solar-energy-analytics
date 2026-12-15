"""Private, shared SMTP settings; never return the password to an HTTP client."""
import json
import os
import re
import stat
import ssl
import smtplib
import fcntl
import time
from pathlib import Path
from email.message import EmailMessage
from email_security import validate_mailbox, validate_recipients
from secure_files import write_private, private_append
from secret_reader import read_secret, SecretError

FIELDS = ("SMTP_ENABLED", "SMTP_HOST", "SMTP_PORT", "SMTP_ENCRYPTION",
          "SMTP_USERNAME", "SMTP_FROM", "SMTP_TO", "SMTP_CC")
DEFAULTS = {"SMTP_ENABLED": "false", "SMTP_PORT": "587", "SMTP_ENCRYPTION": "starttls"}
LIMIT = 32768

def path():
    return Path(os.getenv("SMTP_SETTINGS_FILE", "/app/state/smtp/settings.json"))

def load():
    p = path()
    try:
        fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return {key: os.getenv(key, DEFAULTS.get(key, "")) for key in FIELDS}
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1
                or not 0 < info.st_size <= LIMIT):
            raise ValueError("Invalid SMTP settings file")
        data = json.load(stream)
    if set(data) != set(FIELDS) | {"password"}:
        raise ValueError("Invalid SMTP settings file")
    return data

def password(config):
    if "password" in config:
        if not config["password"]:
            raise ValueError("SMTP password required")
        return config["password"]
    try:
        return read_secret(os.environ.get("SMTP_PASSWORD_FILE", ""))
    except (SecretError, KeyError):
        raise ValueError("SMTP password required") from None

def enabled():
    return load()["SMTP_ENABLED"].lower() == "true"

def public():
    config = load()
    try:
        password(config)
        configured = True
    except ValueError:
        configured = False
    return {**{key: config[key] for key in FIELDS}, "password_configured": configured}

def validate(data):
    if not isinstance(data, dict) or set(data) != set(FIELDS) | {"password"}:
        raise ValueError("Invalid fields")
    if any(not isinstance(v, str) or len(v) > 8192 or
           any(ord(ch) < 32 or ord(ch) == 127 for ch in v) for v in data.values()):
        raise ValueError("Invalid settings")
    if data["SMTP_ENABLED"] not in ("true", "false"):
        raise ValueError("Invalid enabled flag")
    if data["SMTP_ENCRYPTION"] not in ("ssl", "starttls"):
        raise ValueError("TLS required")
    host = data["SMTP_HOST"].strip().lower()
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]{0,251}[a-z0-9])?", host):
        raise ValueError("Invalid host")
    allowed = {x.strip().lower() for x in os.getenv("SMTP_ALLOWED_HOSTS", os.getenv("SMTP_HOST", "")).split(",") if x.strip()}
    if host not in allowed:
        raise ValueError("Host not allowed")
    if not data["SMTP_PORT"].isdigit() or int(data["SMTP_PORT"]) not in (465, 587, 2525, 25):
        raise ValueError("Unsupported SMTP port")
    if not data["SMTP_USERNAME"].strip():
        raise ValueError("Username required")
    validate_mailbox(data["SMTP_FROM"])
    validate_recipients(data["SMTP_TO"])
    if data["SMTP_CC"]:
        validate_recipients(data["SMTP_CC"])
    return {**data, "SMTP_HOST": host}

def save(data):
    data = validate(data)
    p = path()
    with private_append(p.parent / "settings.lock") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not data["password"]:
            data["password"] = password(load())
        if not data["password"].strip():
            raise ValueError("Password required")
        encoded = json.dumps(data).encode()
        if len(encoded) > LIMIT:
            raise ValueError("Settings too large")
        write_private(p, encoded)
    return public()

def test_delivery():
    p = path()
    with private_append(p.parent / "test.lock") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        stamp = p.parent / "test.timestamp"
        if stamp.exists() and time.time() - stamp.stat().st_mtime < 30:
            raise BlockingIOError("Test rate limited")
        write_private(stamp, b"test")
        c = load()
        pw = password(c)
        validate({**{k: c[k] for k in FIELDS}, "password": pw})
        msg = EmailMessage()
        msg["From"] = validate_mailbox(c["SMTP_FROM"])
        msg["To"] = validate_recipients(c["SMTP_TO"])
        if c["SMTP_CC"]:
            msg["Cc"] = validate_recipients(c["SMTP_CC"])
        msg["Subject"] = "HomeLab Energy - SMTP test"
        msg.set_content("HomeLab Energy SMTP test message.")
        ctx = ssl.create_default_context()
        host, port = c["SMTP_HOST"], int(c["SMTP_PORT"])
        smtp = (smtplib.SMTP_SSL(host, port, timeout=15, context=ctx)
                if c["SMTP_ENCRYPTION"] == "ssl" else smtplib.SMTP(host, port, timeout=15))
        try:
            smtp.ehlo()
            if c["SMTP_ENCRYPTION"] == "starttls":
                smtp.starttls(context=ctx)
                smtp.ehlo()
            smtp.login(c["SMTP_USERNAME"], pw)
            if smtp.send_message(msg):
                raise RuntimeError("Partial recipient acceptance")
        finally:
            smtp.close()
    return {"status": "accepted"}
