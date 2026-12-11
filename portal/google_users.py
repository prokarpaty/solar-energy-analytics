"""Optional Google user authorization with SQLite, roles and audit log.

OAuth2 Proxy verifies the user's Google identity. We verify its session via
the Docker-only auth endpoint before applying a local administrator-controlled
allowlist. No browser-provided identity header is trusted.
"""
import json
from contextlib import contextmanager
import os
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

_DB = Path(os.getenv("GOOGLE_USERS_DB", "/app/state/google_users.sqlite3"))
_EMAIL = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_{}|~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
_LOCK = RLock()
_ROLES = {"admin", "viewer"}


def normalized_email(value):
    if not isinstance(value, str):
        raise ValueError("Invalid email")
    value = value.strip().lower()
    if len(value) > 254 or not _EMAIL.fullmatch(value):
        raise ValueError("Invalid email")
    return value


@contextmanager
def _connect():
    db = sqlite3.connect(str(_DB), timeout=3)
    try:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=3000")
        with db:
            yield db
    finally:
        db.close()


def initialize():
    if not enabled():
        return
    owner = normalized_email(os.environ["GOOGLE_ADMIN_EMAIL"])
    if _DB.is_symlink():
        raise RuntimeError("Refusing symlink database")
    _DB.parent.mkdir(parents=True, exist_ok=True)
    with _LOCK, _connect() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS users (
            email TEXT PRIMARY KEY COLLATE NOCASE,
            role TEXT NOT NULL CHECK (role IN ('admin','viewer')),
            enabled INTEGER NOT NULL CHECK (enabled IN (0,1)),
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS audit (
            id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL,
            actor TEXT NOT NULL, action TEXT NOT NULL, target TEXT NOT NULL)""")
        if db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            ts = datetime.now(timezone.utc).isoformat()
            db.execute("INSERT INTO users VALUES (?, 'admin', 1, ?, ?)", (owner, ts, ts))
            db.execute("INSERT INTO audit (timestamp,actor,action,target) VALUES (?,?,?,?)",
                       (ts, "bootstrap", "create_admin", owner))


def enabled():
    return os.getenv("GOOGLE_USERS_ENABLED") == "true"


def verified_email(cookie):
    if not cookie or len(cookie) > 8192:
        return None
    request = Request("http://google-auth:4180/oauth2/auth", headers={
        "Cookie": cookie,
        "X-Forwarded-Proto": "https",
        "X-Forwarded-Host": "solar.homelabx.org",
        "X-Forwarded-Uri": "/",
    })
    try:
        with urlopen(request, timeout=3) as response:
            if response.status not in (200, 202):
                return None
            return normalized_email(response.headers.get("X-Auth-Request-Email", ""))
    except (HTTPError, URLError, TimeoutError, ValueError, OSError):
        return None


def account(email):
    if not email:
        return None
    with _connect() as db:
        row = db.execute("SELECT email,role,enabled FROM users WHERE email=?", (email,)).fetchone()
        return {"email": row["email"], "role": row["role"]} if row and row["enabled"] else None


def authorize(cookie):
    return account(verified_email(cookie)) if enabled() else None


def list_users(actor):
    if not actor or actor["role"] != "admin":
        raise PermissionError
    with _connect() as db:
        users = db.execute("SELECT email,role,enabled,created_at,updated_at FROM users ORDER BY email").fetchall()
        audit = db.execute("SELECT timestamp,actor,action,target FROM audit ORDER BY id DESC LIMIT 60").fetchall()
        return {"users": [dict(u) for u in users], "audit": [dict(a) for a in audit]}


def _admin_count(db):
    return db.execute("SELECT COUNT(*) FROM users WHERE role='admin' AND enabled=1").fetchone()[0]


def save_user(actor, email, role, active):
    if not actor or actor["role"] != "admin":
        raise PermissionError
    email = normalized_email(email)
    if role not in _ROLES or type(active) is not bool:
        raise ValueError("Invalid role or enabled state")
    if email == actor["email"] and (not active or role != "admin"):
        raise ValueError("Cannot disable or demote your own administrator account")
    ts = datetime.now(timezone.utc).isoformat()
    with _LOCK, _connect() as db:
        old = db.execute("SELECT role,enabled FROM users WHERE email=?", (email,)).fetchone()
        if not old and db.execute("SELECT COUNT(*) FROM users").fetchone()[0] >= 250:
            raise ValueError("User limit reached")
        if old and old["role"] == "admin" and old["enabled"] and (role != "admin" or not active):
            if _admin_count(db) < 2:
                raise ValueError("Cannot disable last administrator")
        if old:
            db.execute("UPDATE users SET role=?,enabled=?,updated_at=? WHERE email=?",
                       (role, int(active), ts, email))
        else:
            db.execute("INSERT INTO users VALUES (?,?,?,?,?)", (email, role, int(active), ts, ts))
        db.execute("INSERT INTO audit (timestamp,actor,action,target) VALUES (?,?,?,?)",
                   (ts, actor["email"], "update" if old else "create", email))


def delete_user(actor, email):
    if not actor or actor["role"] != "admin":
        raise PermissionError
    email = normalized_email(email)
    if email == actor["email"]:
        raise ValueError("Cannot delete your own administrator account")
    ts = datetime.now(timezone.utc).isoformat()
    with _LOCK, _connect() as db:
        old = db.execute("SELECT role,enabled FROM users WHERE email=?", (email,)).fetchone()
        if old is None:
            raise ValueError("Unknown user")
        if old["role"] == "admin" and old["enabled"] and _admin_count(db) < 2:
            raise ValueError("Cannot delete last administrator")
        db.execute("DELETE FROM users WHERE email=?", (email,))
        db.execute("INSERT INTO audit (timestamp,actor,action,target) VALUES (?,?,?,?)",
                   (ts, actor["email"], "delete", email))


def read_json(handler):
    if handler.headers.get_content_type() != "application/json":
        raise ValueError("JSON required")
    size = int(handler.headers.get("Content-Length", "0"))
    if not 0 < size <= 4096:
        raise ValueError("Invalid size")
    data = json.loads(handler.rfile.read(size))
    if not isinstance(data, dict):
        raise ValueError("JSON object required")
    return data


def same_origin(handler):
    return (handler.headers.get("Origin") == "https://solar.homelabx.org"
            and handler.headers.get("X-Solar-Admin-Action") == "1"
            and handler.headers.get("Sec-Fetch-Site", "same-origin") in ("same-origin", "none"))
