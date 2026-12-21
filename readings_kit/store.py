"""SQLite storage, consistent backups and non-overwriting restoration."""

from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import sqlite3
import tempfile

from .sources import fingerprint, number, validate_config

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
    @classmethod
    def guided(cls, path):
        """A guided installation carries its settings inside its own backup."""
        path = Path(path)
        config = {"interval_seconds": 30, "devices": []}
        if path.is_file() and path.stat().st_size:
            with closing(connect(path)) as db:
                validate(db)
                if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='guided'").fetchone():
                    payload = db.execute("SELECT settings FROM guided WHERE id=1").fetchone()
                    if not payload:
                        raise ValueError("Missing setup data")
                    config = validate_config(json.loads(payload[0]), guided=True)
        return cls(path, config), config

    def save_setup(self, config, reading):
        """Commit the tested point, settings and new identity together."""
        validate_config(config, guided=True)
        expected = fingerprint(config)
        with closing(connect(self.path, "rw")) as db, db:
            db.execute("BEGIN IMMEDIATE")
            self._check_config(db)
            db.execute("CREATE TABLE IF NOT EXISTS guided (id INTEGER PRIMARY KEY, settings TEXT NOT NULL)")
            db.execute("INSERT OR REPLACE INTO guided VALUES (1, ?)", (json.dumps(config),))
            db.execute("UPDATE installation SET fingerprint=? WHERE id=1", (expected,))
            db.execute("INSERT INTO readings VALUES (?, ?, ?, ?) ON CONFLICT(device, metric, ts) DO NOTHING",
                       reading)
        self.expected = expected

    def __init__(self, path, config):
        self.path = Path(path).resolve()
        self.expected = fingerprint(config)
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
                    db.execute("INSERT INTO installation VALUES (1, ?)", (self.expected,))
                else:
                    validate(db)
                self._check_config(db)
            db.execute("PRAGMA journal_mode=WAL")

    def _check_config(self, db):
        stored = db.execute("SELECT fingerprint FROM installation WHERE id=1").fetchone()
        if stored != (self.expected,):
            raise ValueError("Configuration differs. Choose a new database.")

    @contextmanager
    def _open(self, mode="ro"):
        # Each operation reopens the path. A replacement must match this installation.
        with closing(connect(self.path, mode)) as db, db:
            self._check_config(db)
            yield db

    def put(self, rows):
        checked = []
        for device, metric, ts, value in rows:
            if type(ts) is not int or not 0 <= ts <= 253402300799:
                raise ValueError("Invalid timestamp")
            checked.append((device, metric, ts, number(value)))
        with self._open("rw") as db:
            cursor = db.executemany("""
                INSERT INTO readings VALUES (?, ?, ?, ?)
                ON CONFLICT(device, metric, ts) DO NOTHING
            """, checked)
            return cursor.rowcount

    def empty(self):
        with self._open() as db:
            return db.execute("SELECT 1 FROM readings LIMIT 1").fetchone() is None

    def latest(self):
        with self._open() as db:
            rows = db.execute("SELECT device, metric, ts, value FROM latest ORDER BY device, metric").fetchall()
        return [dict(zip(("device", "metric", "ts", "value"), row)) for row in rows]

    def history(self, device, metric, start, end, max_points=1200):
        width = max(1, (end - start + max_points - 1) // max_points)
        with self._open() as db:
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
        with self._open() as db:
            yield db.execute("""
                SELECT device, metric, ts, value FROM readings
                WHERE device=? AND metric=? AND ts>=? AND ts<? ORDER BY ts
            """, (device, metric, start, end))


def copy_database(source, destination):
    """Copy a live SQLite snapshot to a new file. Never replace a destination."""
    source, destination = Path(source).resolve(), Path(destination).absolute()
    if any(os.path.lexists(str(destination) + suffix) for suffix in ("", "-wal", "-shm", "-journal")):
        raise FileExistsError("Destination or its SQLite journal already exists")
    if not destination.parent.is_dir():
        raise FileNotFoundError("Destination directory must exist")
    fd, temporary = tempfile.mkstemp(prefix=".snapshot-", dir=destination.parent)
    os.close(fd)
    try:
        with closing(connect(source)) as src, closing(sqlite3.connect(temporary)) as dst:
            validate(src)
            src.backup(dst)
            # Make a standalone file even when live collection uses WAL.
            if dst.execute("PRAGMA journal_mode=DELETE").fetchone()[0] != "delete":
                raise ValueError("Cannot create a standalone snapshot")
            validate(dst)
            if dst.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Integrity check failed")
        # Hard link publishes a complete file atomically and refuses an existing target.
        os.link(temporary, destination)
    finally:
        os.unlink(temporary)
