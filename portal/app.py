"""Read-only report API behind nginx Basic Auth. Never expose this service directly."""
import json
import os
import re
import base64
import binascii
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit, parse_qs
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from live_api import snapshot
import device_api
import tv_pairing
import access_auth
from statistics_api import statistics
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import smtp_settings
import manual_reports
from scheduler_store import public_config, save_config, history as scheduler_history, ConflictError
from weather_api import forecast
if os.getenv("GOOGLE_USERS_ENABLED") == "true":
    import google_users
else:
    google_users = None
from outage_regions import regions as outage_regions, operators as outage_operators, group_schedule as regional_group_schedule
from ha_outage import schedule as home_assistant_outage_schedule


from html.parser import HTMLParser
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo
from threading import Lock
import time

SCHEDULE_URL = "https://api.loe.lviv.ua/api/menus?page=1&type=photo-grafic"
SCHEDULE_GROUPS = {f"{i}.{j}" for i in range(1,7) for j in (1,2)}
_schedule_cache = {"data": None, "attempt": -300, "failed": False}
_schedule_lock = Lock()

class ScheduleText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
    def handle_data(self, data):
        self.parts.append(data)
    def handle_starttag(self, tag, attrs):
        if tag in ("p", "br", "div"):
            self.parts.append("\n")

def parse_schedule(payload, today):
    items = [item for menu in payload if menu.get("type") == "photo-grafic"
             for item in menu.get("menuItems", []) if item.get("name") == "Today"]
    if len(items) != 1:
        raise ValueError("Missing Today schedule")
    parser = ScheduleText()
    parser.feed(items[0].get("rawHtml") or items[0].get("rawMobileHtml") or "")
    content = "".join(parser.parts)
    date = re.search(r"Графік погодинних відключень на\s+(\d{2}\.\d{2}\.\d{4})", content)
    published = re.search(r"Інформація станом на\s+(\d{2}:\d{2})\s+(\d{2}\.\d{2}\.\d{4})", content)
    if not date or datetime.strptime(date[1], "%d.%m.%Y").date() != today:
        raise ValueError("Schedule date mismatch")
    groups = {}
    for match in re.finditer(r"Група\s+([1-6]\.[12])\.\s*([^\n]+)", content):
        group, line = match.groups()
        if group in groups:
            raise ValueError("Duplicate group")
        intervals = []
        for start, end in re.findall(r"(\d{2}:\d{2})\s*(?:до|[-–—])\s*(\d{2}:\d{2})", line):
            def minutes(value):
                h,m = map(int,value.split(":"))
                if m >= 60 or h > 24 or (h == 24 and m):
                    raise ValueError("Invalid time")
                return h*60+m
            a,b = minutes(start),minutes(end)
            if not 0 <= a < b <= 1440:
                raise ValueError("Invalid interval")
            intervals.append([a,b])
        if not intervals and not re.search(r"(?:відключень|вимкнень)\s+не\s+(?:буде|передбачено)|електроенергія\s+є",line,re.I):
            raise ValueError("Unrecognized schedule")
        groups[group] = sorted(intervals)
    if set(groups) != SCHEDULE_GROUPS:
        raise ValueError("Incomplete schedule")
    return {"date":today.isoformat(),"published": " ".join(published.groups()) if published else None,"groups":groups}

def outage_schedule():
    today = datetime.now(ZoneInfo("Europe/Kyiv")).date()
    with _schedule_lock:
        now = time.monotonic()
        if now - _schedule_cache["attempt"] >= 300:
            _schedule_cache["attempt"] = now
            try:
                with urlopen(Request(SCHEDULE_URL, headers={"Accept":"application/json","User-Agent":"SolarEnergyAnalytics/1.0"}),timeout=8) as response:
                    raw = response.read(8_000_001)
                if len(raw)>8_000_000:
                    raise ValueError("Response too large")
                data = parse_schedule(json.loads(raw),today)
                data["fetched_at"] = datetime.now(timezone.utc).isoformat()
                _schedule_cache.update(data=data,failed=False)
            except Exception:
                _schedule_cache["failed"] = True
        data = _schedule_cache["data"]
        if not data or data["date"] != today.isoformat():
            return {"date":today.isoformat(),"groups":{},"stale":True}
        return dict(data,stale=_schedule_cache["failed"])


REPORTS = Path(os.environ.get("REPORT_DIRECTORY", "/app/reports")).resolve()
TYPES = ("daily", "weekly", "monthly", "quarterly", "yearly")
NAME = re.compile(r"solar-(daily|weekly|monthly|quarterly|yearly|year_to_date)-\d{4}-\d{2}-\d{2}_\d{4}-\d{2}-\d{2}\.(?:html|pdf)")
MAX_RESULTS = 3000

def list_reports():
    results = []
    for period in TYPES:
        directory = REPORTS / period
        if not directory.is_dir() or directory.is_symlink():
            continue
        for file in directory.iterdir():
            if file.is_symlink() or not file.is_file() or not NAME.fullmatch(file.name):
                continue
            if not file.name.startswith("solar-" + period + "-") and not (period == "yearly" and file.name.startswith("solar-year_to_date-")):
                continue
            stat = file.stat()
            results.append({"period":period,"filename":file.name,"kind":file.suffix[1:],
                "size":stat.st_size,"modified":datetime.fromtimestamp(stat.st_mtime,timezone.utc).isoformat(),
                "url":"/report/" + period + "/" + file.name})
    results.sort(key=lambda r:(r["filename"],r["kind"]=="html"),reverse=True)
    return results[:MAX_RESULTS]

def cloudflare_token_expiry_hint(assertion):
    """Presentation-only JWT exp hint; NEVER use this for authentication.

    Access at the edge enforces authentication. We deliberately do not accept
    an unverified JWT payload as evidence of identity or authorization.
    """
    if not isinstance(assertion, str) or len(assertion) > 8192:
        return None
    parts = assertion.split(".")
    if len(parts) != 3:
        return None
    try:
        header = json.loads(base64.urlsafe_b64decode(parts[0] + "=" * (-len(parts[0]) % 4)))
        payload = json.loads(base64.urlsafe_b64decode(parts[1] + "=" * (-len(parts[1]) % 4)))
        if not isinstance(header, dict) or not isinstance(payload, dict):
            return None
        if header.get("alg") != "RS256":
            return None
        issuer = payload.get("iss")
        if not (isinstance(issuer, str) and issuer.startswith("https://")
                and issuer.endswith(".cloudflareaccess.com")):
            return None
        if payload.get("type") != "app":
            return None
        expiry = payload.get("exp")
        issued = payload.get("iat")
        if type(expiry) is not int or type(issued) is not int:
            return None
        now = int(datetime.now(timezone.utc).timestamp())
        if not (now - 86400 < issued <= now + 300 and now < expiry <= now + 86400 * 31):
            return None
        return expiry
    except (ValueError, TypeError, KeyError, binascii.Error, UnicodeDecodeError):
        return None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def send_headers(self, code, mime, size):
        self.send_response(code)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(size))
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Cache-Control","private, no-store")
        self.send_header("X-Frame-Options","SAMEORIGIN")
        self.end_headers()

    def scheduler_json(self, status, result):
        body = json.dumps(result, ensure_ascii=False).encode("utf-8")
        self.send_headers(status, "application/json; charset=utf-8", len(body))
        self.wfile.write(body)

    def smtp_admin(self):
        try:
            if google_users is not None:
                actor = google_users.authorize(self.headers.get("Cookie", ""))
                return bool(actor and actor["role"] == "admin")
            identity = access_auth.verify_token(self.headers.get("Cf-Access-Jwt-Assertion", ""))
            admin = os.getenv("SMTP_ADMIN_EMAIL", "").strip().lower()
            return bool(admin and identity and identity["email"].lower() == admin)
        except Exception:
            return False

    def smtp_route(self, method):
        route = urlsplit(self.path).path
        if route not in ("/api/settings/smtp", "/api/settings/smtp/test", "/api/settings/manual-reports"):
            return False
        if not self.smtp_admin():
            self.scheduler_json(403, {"error": "admin_only"})
            return True
        try:
            if method != "GET":
                trusted = (google_users.same_origin(self) if google_users is not None else
                           access_auth.same_origin(self))
                if not trusted or self.headers.get_content_type() != "application/json":
                    self.scheduler_json(403, {"error": "forbidden"})
                    return True
            if route == "/api/settings/manual-reports" and method == "GET":
                query = parse_qs(urlsplit(self.path).query)
                if "period" in query and "date" in query:
                    result = manual_reports.inspect_period(query["period"][0],query["date"][0])
                else:
                    result = manual_reports.history()
            elif route == "/api/settings/manual-reports" and method == "POST":
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 1024:
                    raise ValueError("Invalid request size")
                result = manual_reports.submit(json.loads(self.rfile.read(size)))
            elif route.endswith("/test") and method == "POST":
                if int(self.headers.get("Content-Length", "0")) != 2 or self.rfile.read(2) != b"{}":
                    raise ValueError("Invalid test request")
                result = smtp_settings.test_delivery()
            elif route == "/api/settings/smtp" and method == "GET":
                result = smtp_settings.public()
            elif route == "/api/settings/smtp" and method == "PUT":
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 32768:
                    raise ValueError("Invalid request size")
                result = smtp_settings.save(json.loads(self.rfile.read(size)))
            else:
                self.scheduler_json(405, {"error": "method_not_allowed"})
                return True
            self.scheduler_json(200, result)
        except BlockingIOError:
            self.scheduler_json(429, {"error": "test_rate_limited"})
        except ValueError as exc:
            errors = {"Report period is not complete": "report_period_incomplete",
                      "SMTP password required": "smtp_password_required",
                      "Password required": "smtp_password_required",
                      "Host not allowed": "smtp_host_not_allowed",
                      "Unsupported SMTP port": "smtp_port_invalid"}
            self.scheduler_json(400, {"error": errors.get(str(exc), "invalid_smtp_configuration")})
        except (KeyError, TypeError):
            self.scheduler_json(400, {"error": "invalid_smtp_configuration"})
        except Exception:
            self.scheduler_json(503, {"error": "smtp_unavailable"})
        return True

    def do_DELETE(self):
        if (self.headers.get("Authorization", "").startswith("Bearer ")
                and urlsplit(self.path).path != "/api/device/v2/live"):
            self.scheduler_json(403, {"error":"device_scope_forbidden"})
            return
        if urlsplit(self.path).path != "/api/admin/users" or google_users is None:
            self.send_error(404)
            return
        actor = google_users.authorize(self.headers.get("Cookie", ""))
        if not actor or actor["role"] != "admin":
            self.scheduler_json(403, {"error": "admin_only"})
            return
        if not google_users.same_origin(self):
            self.scheduler_json(403, {"error": "csrf"})
            return
        try:
            email = parse_qs(urlsplit(self.path).query).get("email", [""])[0]
            google_users.delete_user(actor, email)
            self.scheduler_json(200, {"ok": True})
        except ValueError:
            self.scheduler_json(400, {"error": "invalid_user"})
        except Exception:
            self.scheduler_json(503, {"error": "users_unavailable"})

    def do_PUT(self):
        if (self.headers.get("Authorization", "").startswith("Bearer ")
                and urlsplit(self.path).path != "/api/device/v2/live"):
            self.scheduler_json(403, {"error":"device_scope_forbidden"})
            return
        if self.smtp_route("PUT"):
            return
        if urlsplit(self.path).path == "/api/admin/users":
            if google_users is None:
                self.send_error(404)
                return
            actor = google_users.authorize(self.headers.get("Cookie", ""))
            if not actor or actor["role"] != "admin":
                self.scheduler_json(403, {"error": "admin_only"})
                return
            if not google_users.same_origin(self):
                self.scheduler_json(403, {"error": "csrf"})
                return
            try:
                payload = google_users.read_json(self)
                google_users.save_user(actor, payload.get("email"), payload.get("role"), payload.get("enabled"))
                self.scheduler_json(200, {"ok": True})
            except (ValueError, KeyError, TypeError):
                self.scheduler_json(400, {"error": "invalid_user"})
            except Exception:
                self.scheduler_json(503, {"error": "users_unavailable"})
            return
        if urlsplit(self.path).path != "/api/scheduler":
            self.send_error(404)
            return
        # In Google user-management mode, viewers must not change the
        # reporting schedule. Legacy Basic Auth behavior is unchanged.
        if google_users is not None:
            actor = google_users.authorize(self.headers.get("Cookie", ""))
            if not actor or actor["role"] != "admin":
                self.scheduler_json(403, {"error": "admin_only"})
                return
        origin = self.headers.get("Origin")
        host = self.headers.get("Host", "")
        scheme = self.headers.get("X-Forwarded-Proto", "http")
        if (self.headers.get("X-Scheduler-Request") != "1"
                or self.headers.get("Sec-Fetch-Site", "same-origin") not in ("same-origin", "none")
                or (origin is not None and origin not in (f"http://{host}", f"https://{host}"))):
            self.scheduler_json(403, {"error": "forbidden"})
            return
        if self.headers.get_content_type() != "application/json":
            self.scheduler_json(415, {"error": "invalid_content_type"})
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 16384:
                raise ValueError("Invalid request size")
            payload = json.loads(self.rfile.read(size))
            save_config(payload)
            self.scheduler_json(200, public_config())
        except ConflictError:
            self.scheduler_json(409, {"error": "configuration_changed"})
        except (ValueError, KeyError, TypeError):
            self.scheduler_json(400, {"error": "invalid_configuration"})
        except Exception:
            self.scheduler_json(503, {"error": "scheduler_unavailable"})

    def do_POST(self):
        if (self.headers.get("Authorization", "").startswith("Bearer ")
                and urlsplit(self.path).path != "/api/device/v2/live"):
            self.scheduler_json(403, {"error":"device_scope_forbidden"})
            return
        if tv_pairing.route(self, "POST"):
            return
        if not self.smtp_route("POST"):
            self.send_error(404)

    def do_GET(self):
        if (self.headers.get("Authorization", "").startswith("Bearer ")
                and urlsplit(self.path).path != "/api/device/v2/live"):
            self.scheduler_json(403, {"error":"device_scope_forbidden"})
            return
        if tv_pairing.route(self, "GET"):
            return
        if urlsplit(self.path).path == "/api/device/v1/live":
            if not device_api.authorized(self.headers.get("Cf-Access-Jwt-Assertion", "")):
                self.scheduler_json(403, {"error":"device_forbidden"})
                return
            try:
                self.scheduler_json(200, device_api.payload())
            except Exception:
                self.scheduler_json(503, {"error":"live_unavailable"})
            return
        if self.smtp_route("GET"):
            return
        path = urlsplit(self.path).path
        if path == "/api/session":
            # Only a time hint; do not infer login status from the JWT payload.
            # Nginx Basic Auth and Cloudflare Access remain the real gates.
            expiry = cloudflare_token_expiry_hint(
                self.headers.get("Cf-Access-Jwt-Assertion", "")
            )
            self.scheduler_json(200, {"expires_at": expiry})
            return
        if path == "/internal/google-authz":
            if google_users is None:
                self.send_error(404)
                return
            email = google_users.verified_email(self.headers.get("Cookie", ""))
            if not email:
                self.send_headers(401, "text/plain", 0)
            elif not google_users.account(email):
                self.send_headers(403, "text/plain", 0)
            else:
                self.send_headers(204, "text/plain", 0)
            return
        if path in ("/api/admin/me", "/api/admin/users"):
            if google_users is None:
                self.send_error(404)
                return
            actor = google_users.authorize(self.headers.get("Cookie", ""))
            if not actor:
                self.scheduler_json(401, {"error": "unauthorized"})
                return
            if path == "/api/admin/me":
                self.scheduler_json(200, actor)
                return
            try:
                self.scheduler_json(200, google_users.list_users(actor))
            except PermissionError:
                self.scheduler_json(403, {"error": "admin_only"})
            except Exception:
                self.scheduler_json(503, {"error": "users_unavailable"})
            return
        if path == "/api/statistics":
            try:
                query = parse_qs(urlsplit(self.path).query)
                self.scheduler_json(200, statistics(query))
            except ValueError:
                self.scheduler_json(400, {"error": "invalid_statistics_request"})
            except Exception:
                self.scheduler_json(503, {"error": "statistics_unavailable"})
            return
        if path in ("/api/scheduler", "/api/scheduler/audit"):
            try:
                result = public_config() if path == "/api/scheduler" else {"audit": scheduler_history()}
                self.scheduler_json(200, result)
            except Exception:
                self.scheduler_json(503, {"error": "scheduler_unavailable"})
            return
        if path == "/api/outage-regions":
            body = json.dumps(outage_regions(), ensure_ascii=False).encode("utf-8")
            self.send_headers(200, "application/json; charset=utf-8", len(body))
            self.wfile.write(body)
            return
        if path == "/api/outage-operators":
            query = parse_qs(urlsplit(self.path).query)
            region = query.get("region", [""])[0]
            try:
                data = outage_operators(region)
                status = 200
            except ValueError:
                data, status = {"error": "invalid_region"}, 400
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_headers(status, "application/json; charset=utf-8", len(body))
            self.wfile.write(body)
            return
        if path == "/api/outage-schedule":
            query = parse_qs(urlsplit(self.path).query)
            region = query.get("region", ["UA-46"])[0]
            operator = query.get("operator", [""])[0]
            group = query.get("group", [""])[0]
            try:
                # Preserve legacy endpoint behavior for older portal clients.
                if region == "UA-46" and not operator and not group:
                    data = outage_schedule()
                else:
                    if region == "UA-46" and not operator:
                        operator = "lvivoblenergo"
                    data = home_assistant_outage_schedule(region, operator, group)
                    if data is None:
                        data = regional_group_schedule(region, operator, group)
                    if region == "UA-46" and group not in data.get("groups", {}):
                        # Official schedule is a last resort; never replace a
                        # confirmed zero-outage interval list with stale data.
                        official = outage_schedule()
                        if (not official.get("stale") and official.get("date") == data.get("date")
                                and group in official.get("groups", {})):
                            data = dict(official, source="https://poweron.loe.lviv.ua/",
                                        group=group, operator=operator, region=region)
                status = 200
            except ValueError:
                data, status = {"error": "invalid_region_or_queue"}, 400
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_headers(status, "application/json; charset=utf-8", len(body))
            self.wfile.write(body)
            return
        if path == "/api/weather":
            try:
                query = parse_qs(urlsplit(self.path).query, keep_blank_values=True)
                lat = query.get("lat", [None])
                lon = query.get("lon", [None])
                if len(lat) != 1 or len(lon) != 1:
                    raise ValueError("Invalid location")
                body = json.dumps(forecast(lat[0], lon[0]), ensure_ascii=False).encode("utf-8")
                self.send_headers(200, "application/json; charset=utf-8", len(body))
            except Exception:
                body = b'{"error":"weather_unavailable"}'
                self.send_headers(503, "application/json; charset=utf-8", len(body))
            self.wfile.write(body)
            return
        if path == "/api/live":
            try:
                body = json.dumps(snapshot(), ensure_ascii=False).encode("utf-8")
                self.send_headers(200, "application/json; charset=utf-8", len(body))
            except Exception:
                # Never expose upstream URLs, tokens or error details to browsers.
                body = json.dumps({"error": "live_data_unavailable"}).encode("utf-8")
                self.send_headers(503, "application/json; charset=utf-8", len(body))
            self.wfile.write(body)
            return
        if path == "/api/config":
            lang = os.getenv("REPORT_LANGUAGE", "en").strip().lower()
            if lang not in ("en", "uk"):
                lang = "en"
            body = json.dumps({"language":lang}).encode()
            self.send_headers(200,"application/json; charset=utf-8",len(body))
            self.wfile.write(body)
            return
        if path == "/api/reports":
            body = json.dumps({"reports":list_reports()},ensure_ascii=False).encode()
            self.send_headers(200,"application/json; charset=utf-8",len(body))
            self.wfile.write(body)
            return
        parts = path.split("/")
        if len(parts)!=4 or parts[1]!="report" or parts[2] not in TYPES:
            self.send_error(404)
            return
        period = parts[2]
        filename = unquote(parts[3])
        if not NAME.fullmatch(filename) or not (filename.startswith("solar-"+period+"-") or (period == "yearly" and filename.startswith("solar-year_to_date-"))):
            self.send_error(404)
            return
        directory = REPORTS / period
        file = directory / filename
        if directory.is_symlink() or file.is_symlink() or not file.is_file():
            self.send_error(404)
            return
        try:
            # O_NOFOLLOW and fd-based reads prevent following a swapped final symlink
            fd = os.open(file, os.O_RDONLY | getattr(os,"O_NOFOLLOW",0))
            with os.fdopen(fd,"rb") as stream:
                size = os.fstat(stream.fileno()).st_size
                self.send_headers(200,"application/pdf" if file.suffix==".pdf" else "text/html; charset=utf-8",size)
                while chunk := stream.read(65536):
                    self.wfile.write(chunk)
        except (OSError,ValueError):
            pass

if __name__ == "__main__":
    if google_users is not None:
        google_users.initialize()
    host = os.getenv("REPORT_API_BIND","0.0.0.0")
    port = int(os.getenv("REPORT_API_PORT","8080"))
    ThreadingHTTPServer((host,port),Handler).serve_forever()
