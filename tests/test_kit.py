from contextlib import closing, contextmanager
import csv
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from threading import Thread
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import urlopen, Request

from readings_kit.__main__ import DEMO, cycle, run
from readings_kit.sources import collect, load_config, read_w1, simulated
from readings_kit.store import Store, copy_database
from readings_kit.web import Health, make_server


class KitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.config = load_config(DEMO)
        self.db = self.root / "readings.sqlite3"
        self.store = Store(self.db, self.config)

    def test_demo_has_three_finite_values(self):
        rows, errors = collect(self.config, 123456)
        self.assertEqual(errors, [])
        self.assertEqual(len(rows), 3)
        metric = self.config["devices"][0]["metrics"][0]
        self.assertTrue(metric["low"] <= simulated(metric, 123456) <= metric["high"])

    def test_demo_rejects_real_sources_before_any_read_or_database_creation(self):
        hardware = load_config(DEMO.parents[1] / "examples/w1.toml")
        self.config["devices"].extend(hardware["devices"])
        target = self.root / "unsafe.sqlite3"
        with patch("readings_kit.sources.read_w1", side_effect=AssertionError("probe read")) as probe:
            with self.assertRaisesRegex(ValueError, "simulated"):
                run(self.config, target, 0, demo=True)
        probe.assert_not_called()
        self.assertFalse(target.exists())

    def test_cycle_counts_only_new_rows(self):
        with patch("readings_kit.__main__.time.time", return_value=500):
            self.assertEqual(cycle(self.store, self.config, Health()), (3, []))
            self.assertEqual(cycle(self.store, self.config, Health()), (0, []))
        self.assertEqual(len(self.store.latest()), 3)

    def test_failed_probe_does_not_erase_the_last_reading_or_block_other_devices(self):
        hardware = load_config(DEMO.parents[1] / "examples/w1.toml")
        self.config["devices"].extend(hardware["devices"])
        mixed = Store(self.root / "mixed.sqlite3", self.config)
        health = Health()
        with patch("readings_kit.sources.read_w1", return_value=21.5):
            with patch("readings_kit.__main__.time.time", return_value=100):
                self.assertEqual(cycle(mixed, self.config, health), (4, []))
        with patch("readings_kit.sources.read_w1", side_effect=OSError("disconnected")):
            with patch("readings_kit.__main__.time.time", return_value=200), patch("sys.stderr"):
                count, errors = cycle(mixed, self.config, health)
        self.assertEqual((count, errors), (3, ["probe: disconnected"]))
        self.assertEqual(health.read(), {"last_attempt": 200, "errors": errors})
        latest = {row["device"]: row["ts"] for row in mixed.latest()}
        self.assertEqual(latest, {"probe": 100, "room": 200, "outside": 200})

    def test_cli_round_trip_and_overwrite_refusal(self):
        def cli(*args):
            return subprocess.run([sys.executable, "-B", "-m", "readings_kit", *args],
                                  cwd=DEMO.parents[1], text=True, capture_output=True, timeout=15)
        original = self.root / "my data.sqlite3"
        backup = self.root / "my backup.sqlite3"
        restored = self.root / "restored.sqlite3"
        for args in (
            ("collect", "--config", DEMO, "--db", original),
            ("backup", "--db", original, "--output", backup),
            ("restore", "--input", backup, "--db", restored),
        ):
            result = cli(*args)
            self.assertEqual(result.returncode, 0, result.stderr)
        values = Store(original, self.config).latest()
        self.assertEqual(len(values), 3)
        self.assertEqual(Store(restored, self.config).latest(), values)
        result = cli("restore", "--input", backup, "--db", restored)
        self.assertEqual(result.returncode, 1)
        self.assertIn("already exists", result.stderr)
        self.assertEqual(Store(restored, self.config).latest(), values)

    def test_db_replaced_during_collection_cannot_mix_sources(self):
        other = self.root / "other.sqlite3"
        Store(other, load_config(DEMO.parents[1] / "examples/w1.toml"))
        self.db.replace(self.root / "original.sqlite3")
        other.replace(self.db)
        with self.assertRaisesRegex(ValueError, "Configuration differs"):
            self.store.put([("room", "temperature", 50, 18)])
        with self.assertRaisesRegex(ValueError, "Configuration differs"):
            self.store.latest()
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM readings").fetchone()[0], 0)

    def test_latest_preserves_first_duplicate_and_out_of_order(self):
        self.store.put([("room", "temperature", 20, 21), ("room", "temperature", 10, 19)])
        self.store.put([("room", "temperature", 20, 99)])
        self.assertEqual(self.store.latest(), [
            {"device": "room", "metric": "temperature", "ts": 20, "value": 21.0}])

    def test_history_and_export_are_half_open(self):
        self.store.put([("room", "temperature", t, t) for t in (10, 20, 30)])
        result = self.store.history("room", "temperature", 10, 30)
        self.assertEqual([p["ts"] for p in result["points"]], [10, 20])
        with self.store.export("room", "temperature", 10, 30) as rows:
            self.assertEqual([r[2] for r in rows], [10, 20])
        self.assertEqual(self.store.history("room", "humidity", 10, 30)["points"], [])

    def test_history_buckets_are_bounded(self):
        self.store.put([("room", "temperature", t, t) for t in range(100)])
        result = self.store.history("room", "temperature", 0, 100, max_points=10)
        self.assertEqual(len(result["points"]), 10)
        self.assertEqual(result["points"][0]["count"], 10)
        self.assertEqual(result["points"][0]["value"], 4.5)

    def test_invalid_numbers_and_timestamps_rejected(self):
        for row in [("room", "temperature", 1, float("nan")),
                    ("room", "temperature", 1, float("inf")),
                    ("room", "temperature", -1, 2),
                    ("room", "temperature", True, 2)]:
            with self.subTest(row=row), self.assertRaises(ValueError):
                self.store.put([row])
        self.assertTrue(self.store.empty())

    def test_database_cannot_mix_configurations(self):
        self.store.put([("room", "temperature", 10, 20)])
        self.config["interval_seconds"] = 60
        with self.assertRaisesRegex(ValueError, "Configuration differs"):
            Store(self.db, self.config)
        self.assertEqual(len(self.store.latest()), 1)

    def test_backup_restore_and_no_overwrite(self):
        self.store.put([("room", "temperature", 10, 20)])
        backup, restored = self.root / "backup.sqlite3", self.root / "restored.sqlite3"
        copy_database(self.db, backup)
        copy_database(backup, restored)
        self.assertEqual(Store(restored, self.config).latest(), self.store.latest())
        with self.assertRaises(FileExistsError):
            copy_database(backup, restored)
        foreign = self.root / "foreign.sqlite3"
        sqlite3.connect(foreign).close()
        with self.assertRaises(ValueError):
            copy_database(foreign, self.root / "invalid.sqlite3")
        self.assertFalse((self.root / "invalid.sqlite3").exists())

    def test_w1_crc_range_and_id(self):
        ident = "28-000000000001"
        folder = self.root / ident
        folder.mkdir()
        file = folder / "w1_slave"
        raw = "ec ff 4b 46 7f ff 0c 10 aa"
        file.write_text(f"{raw} : crc=aa YES\n{raw} t=-1250\n")
        self.assertEqual(read_w1(ident, self.root), -1.25)
        file.write_text(f"{raw} : crc=aa NO\n{raw} t=20000\n")
        with self.assertRaisesRegex(ValueError, "CRC"):
            read_w1(ident, self.root)
        file.write_text(f"{raw} : crc=aa YES\n{raw} t=126000\n")
        with self.assertRaisesRegex(ValueError, "outside DS18B20 range"):
            read_w1(ident, self.root)
        with self.assertRaises(ValueError):
            read_w1("../escape", self.root)

    def test_w1_rejects_truncated_or_ambiguous_crc(self):
        ident = "28-000000000001"
        (self.root / ident).mkdir()
        raw = "a0 00 4b 46 7f ff 0c 10 aa"
        for header in (f"{raw} : crc=aa NOTYES", "", "YES", f"{raw} : crc=ZZ YES", "aa : crc=aa YES"):
            with self.subTest(header=header):
                (self.root / ident / "w1_slave").write_text(header + f"\n{raw} t=10000\n")
                with self.assertRaisesRegex(ValueError, "CRC"):
                    read_w1(ident, self.root)

    def test_snapshot_includes_committed_wal_only_and_rejects_leftover_journals(self):
        backup = self.root / "snapshot.sqlite3"
        with closing(sqlite3.connect(self.db)) as writer:
            self.store.put([("room", "temperature", 1, 20)])
            writer.execute("INSERT INTO readings VALUES ('room', 'temperature', 2, 22)")
            copy_database(self.db, backup)
            writer.commit()
        self.assertEqual(self.store.latest()[0]["value"], 22)
        with closing(sqlite3.connect(backup)) as snapshot:
            self.assertEqual(snapshot.execute("SELECT value FROM latest").fetchone()[0], 20)
            self.assertEqual(snapshot.execute("PRAGMA journal_mode").fetchone()[0], "delete")
        target = self.root / "new.sqlite3"
        (self.root / "new.sqlite3-wal").touch()
        with self.assertRaises(FileExistsError):
            copy_database(backup, target)
        self.assertFalse(target.exists())

    def test_bad_configuration_is_rejected(self):
        file = self.root / "bad.toml"
        file.write_text("interval_seconds = 0\ndevices = []\n")
        with self.assertRaises(ValueError):
            load_config(file)
        file.write_text("interval_seconds = 30\nunknown = 1\ndevices = []\n")
        with self.assertRaises(ValueError):
            load_config(file)

    def start_dashboard(self):
        server = make_server(self.store, self.config, Health(), 0)
        thread = Thread(target=server.serve_forever)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        return "http://127.0.0.1:" + str(server.server_address[1])

    def test_large_csv_byte_count_and_last_record(self):
        self.store.put(("room", "temperature", t, t / 2) for t in range(20000))
        base = self.start_dashboard()
        path = "/api/export?device=room&metric=temperature&start=0&end=20000"
        with urlopen(base + path, timeout=10) as response:
            data = response.read()
            self.assertGreater(len(data), 1024 * 1024)
            self.assertEqual(int(response.headers["Content-Length"]), len(data))
        lines = data.decode().splitlines()
        self.assertEqual(len(lines), 20001)
        self.assertTrue(lines[-1].endswith(",9999.5,simulated,°C"))

    def test_failed_export_never_sends_partial_csv(self):
        def interrupted_rows():
            yield ("room", "temperature", 10, 20)
            raise sqlite3.OperationalError("interrupted")

        @contextmanager
        def export(*args):
            yield interrupted_rows()

        base = self.start_dashboard()
        path = "/api/export?device=room&metric=temperature&start=10&end=20"
        with patch.object(self.store, "export", export):
            with self.assertRaises(HTTPError) as failed:
                with urlopen(base + path, timeout=5) as response:
                    response.read()
            with failed.exception as response:
                self.assertEqual(response.code, 503)
                self.assertIsNone(response.headers.get("Content-Disposition"))
                self.assertEqual(json.load(response), {"error": "Database unavailable"})

    def test_http_dashboard_history_csv_and_rejections(self):
        self.store.put([("room", "temperature", 10, 20), ("room", "temperature", 20, 22)])
        base = self.start_dashboard()
        def read(path):
            with urlopen(base + path, timeout=5) as response:
                return response.read().decode()
        self.assertIn("Relevés locaux", read("/"))
        self.assertIn("drawChart", read("/app.js"))
        latest = json.loads(read("/api/latest"))
        self.assertEqual(len(latest["readings"]), 1)
        self.assertEqual(json.loads(read("/api/config"))["instance"], latest["instance"])
        query = "?device=room&metric=temperature&start=10&end=20"
        self.assertEqual(len(json.loads(read("/api/history" + query))["points"]), 1)
        export = read("/api/export" + query + "&instance=" + latest["instance"])
        rows = list(csv.DictReader(export.splitlines()))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["timestamp_utc"], "1970-01-01T00:00:10+00:00")
        self.assertEqual((rows[0]["source"], rows[0]["unit"]), ("simulated", "°C"))
        for route in ("/api/history", "/api/export"):
            with self.assertRaises(HTTPError) as expired:
                read(route + query + "&instance=previous")
            with expired.exception as response:
                self.assertEqual(response.code, 409)
        with self.assertRaises(HTTPError) as bad:
            read("/api/history?device=unknown&metric=temperature&start=10&end=20")
        with bad.exception as response:
            self.assertEqual(response.code, 400)
        with self.assertRaises(HTTPError) as host:
            urlopen(Request(base, headers={"Host": "example.invalid"}), timeout=5)
        with host.exception as response:
            self.assertEqual(response.code, 403)
        with self.assertRaises(HTTPError) as period:
            read("/api/history?device=room&metric=temperature&start=0&end=9999999")
        with period.exception as response:
            self.assertEqual(response.code, 400)


if __name__ == "__main__":
    unittest.main()
