"""Read-only report API behind nginx Basic Auth. Never expose this service directly."""
import json
import os
import re
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from live_api import snapshot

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

    def do_GET(self):
        path = urlsplit(self.path).path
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
    host = os.getenv("REPORT_API_BIND","0.0.0.0")
    port = int(os.getenv("REPORT_API_PORT","8080"))
    ThreadingHTTPServer((host,port),Handler).serve_forever()
