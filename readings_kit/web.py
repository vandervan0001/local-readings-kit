"""Loopback-only HTTP dashboard."""

import csv
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import re
from pathlib import Path
from shutil import copyfileobj
import sqlite3
from tempfile import SpooledTemporaryFile
from threading import Lock
import time
from uuid import uuid4
from urllib.parse import parse_qs, urlsplit

from .setup import probe_ids

STATIC = Path(__file__).with_name("static")
FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/setup": ("setup.html", "text/html; charset=utf-8"),
    "/setup.js": ("setup.js", "text/javascript; charset=utf-8"),
    "/setup.css": ("setup.css", "text/css; charset=utf-8"),
}
MAX_PERIOD = 31 * 86400
HOST_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"


def dashboard_origin(value):
    """Allow one explicit origin for a proxy, without using forwarded headers."""
    if re.fullmatch(r"http://127\.0\.0\.1:[0-9]{1,5}", value):
        if 1 <= urlsplit(value).port <= 65535:
            return value
    if re.fullmatch(rf"https://(?:{HOST_LABEL}\.)+{HOST_LABEL}", value):
        host = urlsplit(value).hostname
        if len(host) <= 253 and any(char.isalpha() for char in host.rsplit(".", 1)[1]):
            return value
    raise ValueError("Use an HTTPS domain or an HTTP origin on 127.0.0.1 with a port.")


class Health:
    def __init__(self):
        self.lock = Lock()
        self.value = {"last_attempt": None, "errors": []}

    def update(self, timestamp, errors):
        with self.lock:
            self.value = {"last_attempt": timestamp, "errors": list(errors)}

    def read(self):
        with self.lock:
            return dict(self.value)


def make_server(store, initial_config, health, port, setup=None, *, origin=None, instance_name=None):
    # An old dashboard tab must not export data from a new server on the same port.
    initial_instance = uuid4().hex
    proxy_host = urlsplit(dashboard_origin(origin)).netloc if origin else None
    identity = {"instance_name": instance_name} if instance_name else {}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def headers_for(self, status, content_type, length=None, filename=None):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
            if length is not None:
                self.send_header("Content-Length", str(length))
            if filename:
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.end_headers()

        def send_bytes(self, status, kind, data):
            self.headers_for(status, kind, len(data))
            self.wfile.write(data)

        def json(self, status, obj):
            self.send_bytes(status, "application/json; charset=utf-8",
                            json.dumps(obj, allow_nan=False).encode())

        def send_csv(self, device, metric, start, end, source, unit):
            if unit.lstrip().startswith(("=", "+", "-", "@")):
                unit = "'" + unit
            # Finish the SQLite read before promising a download. Spill large exports to disk.
            with SpooledTemporaryFile(max_size=1024 * 1024) as buf, \
                    io.TextIOWrapper(buf, encoding="utf-8", newline="") as out:
                try:
                    writer = csv.writer(out)
                    writer.writerow(("device", "metric", "timestamp_utc", "value", "source", "unit"))
                    with store.export(device, metric, start, end) as rows:
                        for d, m, ts, value in rows:
                            writer.writerow((d, m, datetime.fromtimestamp(ts, timezone.utc).isoformat(),
                                             value, source, unit))
                    out.flush()
                    length = buf.tell()
                    buf.seek(0)
                except OSError:
                    self.json(503, {"error": "Temporary storage unavailable"})
                    return
                self.headers_for(200, "text/csv; charset=utf-8", length,
                                 filename=f"{device}-{metric}-{start}-{end}.csv")
                copyfileobj(buf, self.wfile)

        def request_origin(self):
            host = self.headers.get("Host")
            if proxy_host:
                return origin if host == proxy_host else None
            actual_port = self.server.server_address[1]
            if host in (f"127.0.0.1:{actual_port}", f"localhost:{actual_port}"):
                return f"http://{host}"
            return None

        def do_POST(self):
            if not setup or self.path not in ("/api/setup/test", "/api/setup/save"):
                self.json(404, {"error": "unavailable"})
                return
            expected_origin = self.request_origin()
            if (not expected_origin or self.headers.get("Origin") != expected_origin
                    or self.headers.get_content_type() != "application/json"
                    or self.headers.get("Transfer-Encoding")):
                self.json(403, {"error": "forbidden"})
                return
            version = self.headers.get("X-Setup-Version")
            if version != setup.version:
                self.json(409, {"error": "expired"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 8192:
                    raise ValueError("invalid")
                self.connection.settimeout(10)
                data = json.loads(self.rfile.read(length).decode("utf-8"))
                if not isinstance(data, dict):
                    raise ValueError("invalid")
                if self.path.endswith("/test"):
                    result = setup.test(version, data)
                else:
                    result = setup.save(version, data["ticket"], health)
                self.json(200, result)
            except (BrokenPipeError, ConnectionResetError):
                pass
            except (KeyError, TypeError, ValueError, OverflowError, RecursionError) as exc:
                known = {"expired", "permission", "duplicate", "auth", "probe", "unreachable",
                         "response", "register", "field", "range", "busy"}
                error = str(exc) if str(exc) in known else "invalid"
                self.json(409 if error == "expired" else 400, {"error": error})
            except (sqlite3.Error, OSError):
                self.json(503, {"error": "storage"})

        def do_GET(self):
            if not self.request_origin():
                self.json(403, {"error": "Host rejected"})
                return
            try:
                instance, config = initial_instance, initial_config
                if setup:
                    instance, config, _ = setup.snapshot()
                url = urlsplit(self.path)
                if url.scheme or url.netloc:
                    raise ValueError("Invalid URL")
                if url.path in FILES:
                    first_run = setup and not config["devices"] and url.path == "/"
                    name, kind = FILES["/setup" if first_run else url.path]
                    self.send_bytes(200, kind, (STATIC / name).read_bytes())
                elif url.path == "/api/setup" and setup:
                    self.json(200, {"devices": config["devices"], "instance": instance,
                                    "probes": probe_ids(), **identity})
                elif url.path == "/api/config":
                    devices = [{"id": d["id"], "label": d["label"], "label_en": d.get("label_en"), "source": d["source"],
                                "metrics": [{"id": m["id"], "label": m["label"], "label_en": m.get("label_en"), "unit": m["unit"]}
                                            for m in d["metrics"]]} for d in config["devices"]]
                    self.json(200, {"devices": devices, "interval_seconds": config["interval_seconds"],
                                    "instance": instance, "guided": bool(setup), **identity})
                elif url.path == "/api/latest":
                    self.json(200, {"readings": store.latest(), "now": int(time.time()),
                                    "health": health.read(), "instance": instance})
                elif url.path in ("/api/history", "/api/export"):
                    query = parse_qs(url.query, strict_parsing=True, keep_blank_values=True, max_num_fields=5)
                    if query.pop("instance", [instance]) != [instance]:
                        self.json(409, {"error": "Dashboard restarted. Refresh this page."})
                        return
                    if set(query) != {"device", "metric", "start", "end"} or any(len(v) != 1 for v in query.values()):
                        raise ValueError("Invalid parameters")
                    device, metric = query["device"][0], query["metric"][0]
                    pairs = {(d["id"], m["id"]): (d["source"], m["unit"])
                             for d in config["devices"] for m in d["metrics"]}
                    start, end = int(query["start"][0]), int(query["end"][0])
                    if ((device, metric) not in pairs or not 0 <= start < end <= 253402300799
                            or end - start > MAX_PERIOD):
                        raise ValueError("Invalid measurement or period (maximum 31 days)")
                    if url.path == "/api/history":
                        self.json(200, {**store.history(device, metric, start, end), "start": start, "end": end})
                    else:
                        self.send_csv(device, metric, start, end, *pairs[device, metric])
                else:
                    self.json(404, {"error": "Page not found"})
            except (ValueError, OverflowError) as exc:
                self.json(400, {"error": str(exc)})
            except (BrokenPipeError, ConnectionResetError):
                pass
            except sqlite3.Error:
                self.json(503, {"error": "Database unavailable"})

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)
