"""SQLite storage, consistent backups and non-overwriting restoration."""

from contextlib import closing, contextmanager
import os
from pathlib import Path
import sqlite3
import tempfile

from .sources import fingerprint, number

APP_ID = 0x4C524B31
VERSION = 1
SCHEMA = """
CREATE TABLE installation (id INTEGER PRIMARY KEY CHECK(id=1), fingerprint TEXT NOT NULL);
CREATE TABLE readings (
    device TEXT NOT NULL, metric TEXT NOT NULL, ts INTEGER NOT NULL CHECK(ts>=0),
    value REAL NOT NULL, PRIMARY KEY(device, metric, ts)
) WITHOUT ROWID;
CREATE INDEX readings_time ON readings(ts);
CREATE TABLE latest (
    device TEXT NOT NULL, metric TEXT NOT NULL, ts INTEGER NOT NULL, value REAL NOT NULL,
    PRIMARY KEY(device, metric)
) WITHOUT ROWID;
"""
LATEST_TRIGGER = """
CREATE TRIGGER update_latest AFTER INSERT ON readings BEGIN
    INSERT INTO latest VALUES (NEW.device, NEW.metric, NEW.ts, NEW.value)
    ON CONFLICT(device, metric) DO UPDATE SET ts=excluded.ts, value=excluded.value
    WHERE excluded.ts > latest.ts;
END;
"""


def connect(path, mode="ro"):
    uri = Path(path).resolve().as_uri() + "?mode=" + mode
    return sqlite3.connect(uri, uri=True, timeout=10)


def validate(db):
    if (db.execute("PRAGMA application_id").fetchone()[0] != APP_ID
            or db.execute("PRAGMA user_version").fetchone()[0] != VERSION):
        raise ValueError("Unknown database or incompatible version")
    if not db.execute("SELECT fingerprint FROM installation WHERE id=1").fetchone():
        raise ValueError("Database configuration missing")
    db.execute("SELECT device, metric, ts, value FROM readings LIMIT 0")
    db.execute("SELECT device, metric, ts, value FROM latest LIMIT 0")


class Store:
    def __init__(self, path, config):
        self.path = Path(path).resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.path, os.O_CREAT | os.O_RDWR, 0o600)
        os.close(fd)
        with closing(connect(self.path, "rw")) as db:
            with db:
                db.execute("BEGIN IMMEDIATE")
                app_id = db.execute("PRAGMA application_id").fetchone()[0]
                version = db.execute("PRAGMA user_version").fetchone()[0]
                if app_id == 0 and version == 0:
                    if db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone():
                        raise ValueError("Existing database belongs to another application")
                    for statement in SCHEMA.split(";"):
                        if statement.strip():
                            db.execute(statement)
                    db.execute(LATEST_TRIGGER)
                    db.execute(f"PRAGMA application_id={APP_ID}")
                    db.execute(f"PRAGMA user_version={VERSION}")
                    db.execute("INSERT INTO installation VALUES (1, ?)", (fingerprint(config),))
                else:
                    validate(db)
                stored = db.execute("SELECT fingerprint FROM installation WHERE id=1").fetchone()[0]
                if stored != fingerprint(config):
                    raise ValueError("Configuration differs. Choose a new database.")
            db.execute("PRAGMA journal_mode=WAL")

    def put(self, rows):
        checked = []
        for device, metric, ts, value in rows:
            if type(ts) is not int or not 0 <= ts <= 253402300799:
                raise ValueError("Invalid timestamp")
            checked.append((device, metric, ts, number(value)))
        with closing(connect(self.path, "rw")) as db, db:
            # A repeated timestamp keeps the first observation.
            db.executemany("INSERT OR IGNORE INTO readings VALUES (?, ?, ?, ?)", checked)

    def empty(self):
        with closing(connect(self.path)) as db:
            return db.execute("SELECT 1 FROM readings LIMIT 1").fetchone() is None

    def latest(self):
        with closing(connect(self.path)) as db:
            rows = db.execute("SELECT device, metric, ts, value FROM latest ORDER BY device, metric").fetchall()
        return [dict(zip(("device", "metric", "ts", "value"), row)) for row in rows]

    def history(self, device, metric, start, end, max_points=1200):
        width = max(1, (end - start + max_points - 1) // max_points)
        with closing(connect(self.path)) as db:
            rows = db.execute("""
                SELECT MIN(ts), AVG(value), COUNT(*) FROM readings
                WHERE device=? AND metric=? AND ts>=? AND ts<?
                GROUP BY CAST((ts-?)/? AS INTEGER) ORDER BY MIN(ts)
            """, (device, metric, start, end, start, width)).fetchall()
        return {"bucket_seconds": width, "points": [
            {"ts": ts, "value": value, "count": count} for ts, value, count in rows
        ]}

    @contextmanager
    def export(self, device, metric, start, end):
        with closing(connect(self.path)) as db:
            yield db.execute("""
                SELECT device, metric, ts, value FROM readings
                WHERE device=? AND metric=? AND ts>=? AND ts<? ORDER BY ts
            """, (device, metric, start, end))


def copy_database(source, destination):
    """Copy a live SQLite snapshot to a new file. Never replace a destination."""
    source, destination = Path(source).resolve(), Path(destination).absolute()
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Destination already exists")
    if not destination.parent.is_dir():
        raise FileNotFoundError("Destination directory must exist")
    fd, temporary = tempfile.mkstemp(prefix=".snapshot-", dir=destination.parent)
    os.close(fd)
    try:
        with closing(connect(source)) as src, closing(sqlite3.connect(temporary)) as dst:
            validate(src)
            src.backup(dst)
            validate(dst)
            if dst.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Integrity check failed")
        # Hard link publishes a complete file atomically and refuses an existing target.
        os.link(temporary, destination)
    finally:
        os.unlink(temporary)
