"""Loopback-only HTTP dashboard."""

import csv
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
import sqlite3
from threading import Lock
import time
from uuid import uuid4
from urllib.parse import parse_qs, urlsplit

STATIC = Path(__file__).with_name("static")
FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
}
MAX_PERIOD = 31 * 86400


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


def make_server(store, config, health, port):
    # An old dashboard tab must not export data from a new server on the same port.
    instance = uuid4().hex
    pairs = {(d["id"], m["id"]): (d["source"], m["unit"])
             for d in config["devices"] for m in d["metrics"]}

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

        def do_GET(self):
            # Reject DNS rebinding and requests addressed to other hosts.
            actual_port = self.server.server_address[1]
            if self.headers.get("Host") not in (f"127.0.0.1:{actual_port}", f"localhost:{actual_port}"):
                self.json(403, {"error": "Host rejected"})
                return
            try:
                url = urlsplit(self.path)
                if url.scheme or url.netloc:
                    raise ValueError("Invalid URL")
                if url.path in FILES:
                    name, kind = FILES[url.path]
                    self.send_bytes(200, kind, (STATIC / name).read_bytes())
                elif url.path == "/api/config":
                    devices = [{"id": d["id"], "label": d["label"], "label_en": d.get("label_en"), "source": d["source"],
                                "metrics": [{"id": m["id"], "label": m["label"], "label_en": m.get("label_en"), "unit": m["unit"]}
                                            for m in d["metrics"]]} for d in config["devices"]]
                    self.json(200, {"devices": devices, "interval_seconds": config["interval_seconds"],
                                    "instance": instance})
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
                    start, end = int(query["start"][0]), int(query["end"][0])
                    if ((device, metric) not in pairs or not 0 <= start < end <= 253402300799
                            or end - start > MAX_PERIOD):
                        raise ValueError("Invalid measurement or period (maximum 31 days)")
                    if url.path == "/api/history":
                        self.json(200, {**store.history(device, metric, start, end), "start": start, "end": end})
                    else:
                        source, unit = pairs[device, metric]
                        if unit.lstrip().startswith(("=", "+", "-", "@")):
                            unit = "'" + unit
                        with store.export(device, metric, start, end) as rows:
                            self.headers_for(200, "text/csv; charset=utf-8",
                                             filename=f"{device}-{metric}-{start}-{end}.csv")
                            buf = io.StringIO(newline="")
                            writer = csv.writer(buf)
                            writer.writerow(("device", "metric", "timestamp_utc", "value", "source", "unit"))
                            self.wfile.write(buf.getvalue().encode())
                            for d, m, ts, value in rows:
                                buf.seek(0)
                                buf.truncate()
                                writer.writerow((d, m, datetime.fromtimestamp(ts, timezone.utc).isoformat(),
                                                 value, source, unit))
                                self.wfile.write(buf.getvalue().encode())
                else:
                    self.json(404, {"error": "Page not found"})
            except (ValueError, OverflowError) as exc:
                self.json(400, {"error": str(exc)})
            except (BrokenPipeError, ConnectionResetError):
                pass
            except sqlite3.Error:
                self.json(503, {"error": "Database unavailable"})

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)
