"""Serve the 获益-风险评估沙盘 site and record homework submissions.

Standard library only (Python 3.6+). Static files come from BRA_SITE_DIR; submissions go to
SQLite in BRA_DATA_DIR. The teacher downloads them as CSV with the key stored in BRA_KEY_FILE:

    GET  /api/health
    POST /api/submit                       (JSON from homework.js)
    GET  /api/submissions.csv?key=<key>    (Excel-friendly UTF-8 CSV)

Environment: BRA_PORT (default 8080; or pass the port as the first argument), BRA_HOST (default 0.0.0.0;
127.0.0.1 when a reverse proxy sits in front), BRA_SITE_DIR, BRA_DATA_DIR, BRA_KEY_FILE.
"""
from contextlib import closing, contextmanager
import hmac
import json
import mimetypes
import os
import posixpath
import re
import sqlite3
import socket
import sys
import tempfile
from datetime import datetime, timedelta
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import PureWindowsPath
from socketserver import ThreadingMixIn
from urllib.parse import parse_qs, unquote, urlsplit

from submission_csv import safe_cell, write_csv
from submission_schema import (AGENCIES, LAYERS, DECISIONS, RISK_TOOLS, clean,
                               enum_list, enum_choice, unique_json_object, validate)

HERE = os.path.dirname(os.path.abspath(__file__))
BUNDLED_SITE = os.path.join(HERE, "..", "demo")
DEFAULT_SITE = BUNDLED_SITE if os.path.isfile(os.path.join(BUNDLED_SITE, "index.html")) else os.path.join(HERE, "..", "roxadustat")
SITE_DIR = os.path.abspath(os.environ.get("BRA_SITE_DIR", DEFAULT_SITE))
DATA_DIR = os.path.abspath(os.environ.get("BRA_DATA_DIR", os.path.join(HERE, "data")))
KEY_FILE = os.environ.get("BRA_KEY_FILE", os.path.join(DATA_DIR, "teacher_key"))
PORT = int(os.environ.get("BRA_PORT", "8080"))
HOST = os.environ.get("BRA_HOST", "0.0.0.0")
DB = os.path.join(DATA_DIR, "submissions.db")
MAX_BODY = 64 * 1024
REQUEST_TIMEOUT = 30

mimetypes.add_type("image/webp", ".webp")
mimetypes.add_type("text/javascript", ".js")


def db():
    con = sqlite3.connect(DB, timeout=10)
    try:
        con.execute("CREATE TABLE IF NOT EXISTS submissions (id INTEGER PRIMARY KEY, created_at TEXT, name TEXT, agency TEXT, payload TEXT)")
    except BaseException:
        con.close()
        raise
    return con


def teacher_key():
    try:
        with open(KEY_FILE, encoding="utf-8-sig") as f:
            return f.read().strip()
    except (OSError, UnicodeError):
        return ""


@contextmanager
def export_file():
    with tempfile.SpooledTemporaryFile(max_size=1024 * 1024, mode="w+b") as output:
        with closing(db()) as con:
            con.execute("BEGIN")
            write_csv(lambda: con.execute("SELECT created_at, payload FROM submissions ORDER BY id"), output)
        output.seek(0)
        yield output


def export_csv():
    with export_file() as output:
        return output.read()


def checked_static_path(path):
    root = os.path.realpath(SITE_DIR)
    resolved = os.path.realpath(path)
    if os.path.commonpath([root, resolved]) != root:
        raise ValueError("static path leaves the site directory")
    relative = os.path.relpath(resolved, root)
    if any(part.startswith(".") for part in relative.split(os.sep)):
        raise ValueError("hidden static path")
    server_root = os.path.realpath(HERE)
    try:
        server_file = os.path.commonpath([server_root, resolved]) == server_root
    except ValueError:
        server_file = False
    if server_file:
        raise ValueError("server files are private")
    private = [KEY_FILE] + [DB + suffix for suffix in ("", "-wal", "-shm", "-journal")]
    if os.path.normcase(resolved) in {os.path.normcase(os.path.realpath(file)) for file in private}:
        raise ValueError("private file")
    return resolved


class Handler(SimpleHTTPRequestHandler):
    server_version = "BRA"

    def setup(self):
        self.request.settimeout(REQUEST_TIMEOUT)
        SimpleHTTPRequestHandler.setup(self)

    def translate_path(self, path):
        path = posixpath.normpath(unquote(urlsplit(path).path))
        parts = [p for p in path.split("/") if p and p not in (".", "..")]
        if any("\\" in part or PureWindowsPath(part).drive or (os.name == "nt" and ":" in part)
               for part in parts):
            raise ValueError("invalid static path")
        return checked_static_path(os.path.join(SITE_DIR, *parts))

    def send_head(self):
        try:
            path = self.translate_path(self.path)
            if os.path.isdir(path):
                for name in ("index.html", "index.htm"):
                    index = os.path.join(path, name)
                    if os.path.isfile(index):
                        checked_static_path(index)
                        break
        except ValueError:
            self.send_error(404, "Not found")
            return None
        return SimpleHTTPRequestHandler.send_head(self)

    def list_directory(self, path):
        self.send_error(404, "Not found")
        return None

    def request_path(self):
        try:
            return urlsplit(getattr(self, "path", "")).path
        except ValueError:
            return ""

    def parse_target(self):
        try:
            return urlsplit(self.path)
        except ValueError:
            self.send_json(400, {"ok": False, "error": "invalid"})
            return None

    def log_message(self, fmt, *args):
        sys.stderr.write("%s %s\n" % (self.log_date_time_string(), self.request_path()))

    def end_headers(self):
        path = self.request_path()
        if path.startswith("/api/"):
            self.send_header("Cache-Control", "no-store")
        elif path in ("/", "/index.html"):
            self.send_header("Cache-Control", "no-cache")
        SimpleHTTPRequestHandler.end_headers(self)

    def send_json(self, status, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_GET(self):
        url = self.parse_target()
        if url is None:
            return
        if url.path == "/api/health":
            return self.send_json(200, {"ok": True})
        if url.path == "/api/submissions.csv":
            key = teacher_key()
            try:
                values = parse_qs(url.query, keep_blank_values=True, errors="strict").get("key", [])
            except (ValueError, UnicodeError):
                values = []
            given = values[0] if len(values) == 1 else ""
            if not key or not hmac.compare_digest(key.encode("utf-8"), given.encode("utf-8")):
                return self.send_json(403, {"ok": False, "error": "forbidden"})
            headers_sent = False
            try:
                with export_file() as output:
                    length = output.seek(0, 2)
                    output.seek(0)
                    self.send_response(200)
                    self.send_header("Content-Type", "text/csv; charset=utf-8")
                    self.send_header("Content-Disposition", 'attachment; filename="homework.csv"')
                    self.send_header("Content-Length", str(length))
                    self.end_headers()
                    headers_sent = True
                    if self.command != "HEAD":
                        try:
                            while True:
                                chunk = output.read(65536)
                                if not chunk:
                                    break
                                self.wfile.write(chunk)
                        except (BrokenPipeError, ConnectionResetError):
                            pass
            except (sqlite3.Error, OSError, ValueError, KeyError, TypeError):
                if headers_sent:
                    self.close_connection = True
                    return None
                return self.send_json(503, {"ok": False, "error": "storage"})
            return None
        if url.path.startswith("/api/"):
            return self.send_json(404, {"ok": False})
        return SimpleHTTPRequestHandler.do_GET(self)

    def do_HEAD(self):
        url = self.parse_target()
        if url is None:
            return
        if url.path.startswith("/api/"):
            return self.do_GET()
        return SimpleHTTPRequestHandler.do_HEAD(self)

    def do_POST(self):
        url = self.parse_target()
        if url is None:
            return
        if url.path != "/api/submit":
            return self.send_json(404, {"ok": False})
        if self.headers.get_all("Transfer-Encoding"):
            return self.send_json(400, {"ok": False, "error": "invalid"})
        try:
            values = [value.strip(" \t") for header in self.headers.get_all("Content-Length", [])
                      for value in header.split(",")]
            if any(re.fullmatch(r"[0-9]+", value) is None for value in values):
                raise ValueError("invalid content length")
            lengths = [int(value) for value in values]
        except ValueError:
            lengths = []
        if len(set(lengths)) > 1:
            return self.send_json(400, {"ok": False, "error": "invalid"})
        length = lengths[0] if lengths else 0
        if not 0 < length <= MAX_BODY:
            return self.send_json(413, {"ok": False, "error": "size"})
        if self.headers.get_content_type() != "application/json":
            return self.send_json(415, {"ok": False, "error": "media_type"})
        try:
            body = self.rfile.read(length)
            if len(body) != length:
                raise ValueError("incomplete request body")
            sub = validate(json.loads(body.decode("utf-8"), object_pairs_hook=unique_json_object))
        except socket.timeout:
            self.close_connection = True
            return self.send_json(408, {"ok": False, "error": "timeout"})
        except (ValueError, RecursionError):
            return self.send_json(400, {"ok": False, "error": "invalid"})
        created = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
        try:
            with closing(db()) as con:
                with con:
                    cur = con.execute("INSERT INTO submissions (created_at, name, agency, payload) VALUES (?, ?, ?, ?)",
                                      (created, sub["name"], sub["agency"], json.dumps(sub, ensure_ascii=False)))
        except sqlite3.Error:
            return self.send_json(503, {"ok": False, "error": "storage"})
        return self.send_json(200, {"ok": True, "id": cur.lastrowid})


class Server(ThreadingMixIn, HTTPServer):
    daemon_threads = True


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    port = int(argv[0]) if argv else PORT
    if not 0 <= port <= 65535:
        raise ValueError("port must be between 0 and 65535")
    if not os.path.isfile(os.path.join(SITE_DIR, "index.html")):
        sys.exit("site not found: %s" % SITE_DIR)
    server = Server((HOST, port), Handler)
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        db().close()
        print("serving %s on %s:%d; data in %s" %
              (SITE_DIR, HOST, server.server_address[1], DATA_DIR), flush=True)
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
