"""Opt-in, owner-approved, read-only television credentials."""
import hashlib
import os
import re
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit
import json

HEX = re.compile(r"[0-9a-f]{64}")
CODE = re.compile(r"[A-Za-z0-9_-]{22}")
TTL = 300
LIFETIME = 365 * 86400

def enabled():
    return os.getenv("TV_PAIRING_ENABLED") == "true"

def digest(value):
    return hashlib.sha256(value.encode("ascii")).hexdigest()

@contextmanager
def db():
    root = Path(os.getenv("TV_PAIRING_STATE_DIR", "/app/state/tv-pairing"))
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    if root.is_symlink() or root.stat().st_mode & 0o077:
        raise RuntimeError("Pairing directory must be private")
    conn = sqlite3.connect(root / "devices.sqlite3", timeout=5)
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS devices (id TEXT PRIMARY KEY, token_hash TEXT UNIQUE NOT NULL, code_hash TEXT UNIQUE, hint TEXT NOT NULL, created INTEGER NOT NULL, approved INTEGER, expires INTEGER NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS attempts (created INTEGER NOT NULL)")
        conn.commit()
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def matches(pattern, value):
    return isinstance(value, str) and bool(pattern.fullmatch(value))

def begin(commitment):
    if not matches(HEX, commitment):
        raise ValueError("invalid_commitment")
    now = int(time.time())
    with db() as conn:
        conn.execute("DELETE FROM devices WHERE expires<=?", (now,))
        conn.execute("DELETE FROM attempts WHERE created<=?", (now-3600,))
        if conn.execute("SELECT COUNT(*) FROM attempts").fetchone()[0]>=60 or conn.execute("SELECT COUNT(*) FROM devices WHERE approved IS NULL").fetchone()[0]>=20 or conn.execute("SELECT COUNT(*) FROM devices WHERE approved IS NOT NULL").fetchone()[0]>=20:
            raise BlockingIOError()
        if conn.execute("SELECT 1 FROM devices WHERE token_hash=?", (commitment,)).fetchone():
            raise ValueError("commitment_exists")
        code=secrets.token_urlsafe(16)
        hint=secrets.token_hex(3).upper()
        conn.execute("INSERT INTO devices VALUES (?,?,?,?,?,NULL,?)",
                     (secrets.token_hex(16),commitment,digest(code),hint,now,now+TTL))
        conn.execute("INSERT INTO attempts VALUES (?)",(now,))
    return {"code":code,"hint":hint,"expires_in":TTL}

def code_row(conn,code):
    if not matches(CODE,code):
        raise ValueError("invalid_code")
    row=conn.execute("SELECT id,hint,expires FROM devices WHERE code_hash=? AND approved IS NULL AND expires>?",(digest(code),int(time.time()))).fetchone()
    if not row:
        raise ValueError("invalid_or_expired_code")
    return row

def inspect_code(code):
    with db() as conn:
        _,hint,expires=code_row(conn,code)
        return {"hint":hint,"expires":expires}

def approve(code):
    now=int(time.time())
    with db() as conn:
        ident,hint,_=code_row(conn,code)
        if conn.execute("SELECT COUNT(*) FROM devices WHERE approved IS NOT NULL AND expires>?",(now,)).fetchone()[0]>=20:
            raise BlockingIOError()
        conn.execute("UPDATE devices SET approved=?,expires=?,code_hash=NULL WHERE id=?",(now,now+LIFETIME,ident))
    return {"ok":True,"hint":hint}

def authorized(header):
    if not enabled() or not isinstance(header,str) or not header.startswith("Bearer ") or not matches(HEX,header[7:]):
        return False
    with db() as conn:
        return bool(conn.execute("SELECT 1 FROM devices WHERE token_hash=? AND approved IS NOT NULL AND expires>?",(digest(header[7:]),int(time.time()))).fetchone())

def listing():
    with db() as conn:
        rows=conn.execute("SELECT id,hint,approved,expires FROM devices WHERE approved IS NOT NULL AND expires>? ORDER BY approved DESC",(int(time.time()),)).fetchall()
    return {"devices":[dict(zip(("id","hint","approved","expires"),row)) for row in rows]}

def revoke(ident):
    if not isinstance(ident,str) or not re.fullmatch(r"[0-9a-f]{32}",ident):
        raise ValueError("invalid_device")
    with db() as conn:
        conn.execute("DELETE FROM devices WHERE id=? AND approved IS NOT NULL",(ident,))
    return {"ok":True}

def route(handler,method):
    path=urlsplit(handler.path).path
    if path not in ("/api/device/v2/pair","/api/device/v2/live","/api/settings/devices"):
        return False
    reply=handler.scheduler_json
    if not enabled():
        reply(404,{"error":"pairing_disabled"})
        return True
    try:
        if path=="/api/device/v2/live":
            if method!="GET":
                reply(405,{"error":"method_not_allowed"})
            elif not authorized(handler.headers.get("Authorization","")):
                reply(403,{"error":"device_forbidden"})
            else:
                import tv_dashboard
                reply(200,tv_dashboard.live_query(urlsplit(handler.path).query))
            return True
        if path=="/api/settings/devices":
            import access_auth
            identity=access_auth.verify_token(handler.headers.get("Cf-Access-Jwt-Assertion",""))
            owner=os.getenv("SMTP_ADMIN_EMAIL","").strip().lower()
            if not owner or not identity or identity["email"].lower()!=owner:
                reply(403,{"error":"admin_only"})
                return True
            if method=="GET":
                reply(200,listing())
                return True
            if not access_auth.same_origin(handler):
                reply(403,{"error":"forbidden"})
                return True
        if method!="POST":
            reply(405,{"error":"method_not_allowed"})
            return True
        if handler.headers.get_content_type()!="application/json":
            reply(415,{"error":"invalid_content_type"})
            return True
        size=int(handler.headers.get("Content-Length","0"))
        if not 0<size<=1024:
            raise ValueError("invalid_size")
        data=json.loads(handler.rfile.read(size))
        if not isinstance(data,dict):
            raise ValueError("invalid_request")
        if path=="/api/device/v2/pair":
            result=begin(data.get("commitment"))
        elif data.get("action")=="inspect":
            result=inspect_code(data.get("code"))
        elif data.get("action")=="approve":
            result=approve(data.get("code"))
        elif data.get("action")=="revoke":
            result=revoke(data.get("id"))
        else:
            raise ValueError("invalid_action")
        reply(200,result)
    except BlockingIOError:
        reply(429,{"error":"pairing_rate_limited"})
    except (ValueError,TypeError,KeyError):
        reply(400,{"error":"invalid_or_expired_request"})
    except Exception:
        reply(503,{"error":"device_unavailable"})
    return True

