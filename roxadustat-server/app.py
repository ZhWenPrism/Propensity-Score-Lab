"""Serve the 获益-风险评估沙盘 site and record homework submissions.

Standard library only (Python 3.6+). Static files come from BRA_SITE_DIR; submissions go to
SQLite in BRA_DATA_DIR. The teacher downloads them as CSV with the key stored in BRA_KEY_FILE:

    GET  /api/health
    POST /api/submit                       (JSON from homework.js)
    GET  /api/submissions.csv?key=<key>    (Excel-friendly UTF-8 CSV)

Environment: BRA_PORT (default 8080; or pass the port as the first argument), BRA_HOST (default 0.0.0.0;
127.0.0.1 when a reverse proxy sits in front), BRA_SITE_DIR, BRA_DATA_DIR, BRA_KEY_FILE.
"""
from contextlib import closing
import csv
import hmac
import io
import json
import mimetypes
import os
import posixpath
import re
import sqlite3
import socket
import sys
from datetime import datetime, timedelta
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import PureWindowsPath
from socketserver import ThreadingMixIn
from urllib.parse import parse_qs, unquote, urlsplit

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

AGENCIES = {"fda": "FDA", "ema": "EMA", "nmpa": "NMPA", "pmda": "PMDA"}
LAYERS = {"evidence": "证据不同", "method": "口径不同", "value": "价值不同"}
DECISIONS = {"approve": "批准", "conditional": "附条件批准 / 限定人群", "trial": "要求先做试验再说", "reject": "不批准"}
RISK_TOOLS = {"label": "说明书警告", "monitor": "Hb 监测与剂量规则", "restrict": "限定适用人群", "pass": "上市后安全性研究",
              "rems": "REMS / 额外风险管理", "trial": "批准前验证低剂量方案"}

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


def clean(text, limit):
    if text is None:
        return ""
    if not isinstance(text, str):
        raise ValueError("expected text")
    text.encode("utf-8")
    return " ".join(text.split())[:limit]


def enum_list(values, choices):
    if values is None:
        return []
    if not isinstance(values, list) or any(not isinstance(value, str) for value in values):
        raise ValueError("bad selection list")
    if any(value not in choices for value in values) or len(set(values)) != len(values):
        raise ValueError("unknown or repeated selection")
    return list(values)


def enum_choice(value, choices):
    if value is not None and (not isinstance(value, str) or value not in choices):
        raise ValueError("bad selection")
    return value if value in choices else None


def unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON field")
        result[key] = value
    return result


def validate(data):
    """Return a sanitised submission or raise ValueError."""
    if not isinstance(data, dict):
        raise ValueError("bad payload")
    name = clean(data.get("name"), 40)
    agency = data.get("agency")
    answers = data.get("answers")
    if not name or not isinstance(agency, str) or agency not in AGENCIES or not isinstance(answers, list) or not 1 <= len(answers) <= 12:
        raise ValueError("missing fields")
    out_answers = []
    for a in answers:
        if not isinstance(a, dict):
            raise ValueError("bad answer")
        layers = enum_list(a.get("layers"), LAYERS)
        reason = clean(a.get("reason"), 400)
        if len(layers) != 1 or not reason:
            raise ValueError("answer requires one layer and a reason")
        out_answers.append({"id": clean(a.get("id"), 12), "layers": layers, "reason": reason})
    identifiers = [answer["id"] for answer in out_answers]
    if any(not identifier for identifier in identifiers) or len(set(identifiers)) != len(identifiers):
        raise ValueError("answer IDs must be non-empty and unique")
    d = data.get("decision") if isinstance(data.get("decision"), dict) else {}
    decision = {
        "ndd": enum_choice(d.get("ndd"), DECISIONS),
        "dd": enum_choice(d.get("dd"), DECISIONS),
        "rm": enum_list(d.get("rm"), RISK_TOOLS),
        "reason": clean(d.get("reason"), 400),
    }
    p = data.get("primary") if isinstance(data.get("primary"), dict) else {}
    return {"name": name, "agency": agency, "answers": out_answers, "decision": decision,
            "primary": {"ndd": clean(p.get("ndd"), 80), "dd": clean(p.get("dd"), 80)},
            "client_time": clean(data.get("client_time"), 40)}


def safe_cell(value):
    text = str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


def export_csv():
    with closing(db()) as con:
        rows = con.execute("SELECT created_at, payload FROM submissions ORDER BY id").fetchall()
    rows = [(created, json.loads(payload)) for created, payload in rows]
    question_ids = list(dict.fromkeys(answer["id"] for _, payload in rows for answer in payload["answers"]))
    head = ["提交时间（北京时间）", "姓名", "扮演机构", "NDD 结论", "DD 结论", "风险管理", "结论理由", "NDD 主要分析", "DD 主要依据"]
    for question_id in question_ids:
        head += [question_id + " 选择", question_id + " 理由"]
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([safe_cell(cell) for cell in head])
    for created, p in rows:
        d = p["decision"]
        when = (datetime.strptime(created, "%Y-%m-%dT%H:%M:%SZ") + timedelta(hours=8)).strftime("%Y-%m-%d %H:%M:%S")
        row = [when, p["name"], AGENCIES[p["agency"]], DECISIONS.get(d.get("ndd"), ""), DECISIONS.get(d.get("dd"), ""),
               "、".join(RISK_TOOLS[k] for k in d.get("rm", [])), d.get("reason", ""), p["primary"].get("ndd", ""), p["primary"].get("dd", "")]
        answers = {answer["id"]: answer for answer in p["answers"]}
        for question_id in question_ids:
            a = answers.get(question_id, {"layers": [], "reason": ""})
            row += ["、".join(LAYERS[k] for k in a["layers"]), a["reason"]]
        row.extend([""] * (len(head) - len(row)))
        w.writerow([safe_cell(c) for c in row])
    return ("﻿" + buf.getvalue()).encode("utf-8")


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
            try:
                body = export_csv()
            except sqlite3.Error:
                return self.send_json(503, {"ok": False, "error": "storage"})
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", "attachment; filename=\"homework.csv\"")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)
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
        try:
            body = self.rfile.read(length)
            if len(body) != length:
                raise ValueError("incomplete request body")
            if self.headers.get_content_type() != "application/json":
                return self.send_json(415, {"ok": False, "error": "media_type"})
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
