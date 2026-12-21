import json
from pathlib import Path
import sqlite3
import tempfile
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.request import urlopen, Request

from readings_kit.__main__ import DEMO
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
        file.write_text("aa bb : crc=00 YES\naa bb t=-1250\n")
        self.assertEqual(read_w1(ident, self.root), -1.25)
        file.write_text("aa bb : crc=00 NO\naa bb t=20000\n")
        with self.assertRaisesRegex(ValueError, "CRC"):
            read_w1(ident, self.root)
        file.write_text("aa bb : crc=00 YES\naa bb t=126000\n")
        with self.assertRaisesRegex(ValueError, "outside DS18B20 range"):
            read_w1(ident, self.root)
        with self.assertRaises(ValueError):
            read_w1("../escape", self.root)

    def test_bad_configuration_is_rejected(self):
        file = self.root / "bad.toml"
        file.write_text("interval_seconds = 0\ndevices = []\n")
        with self.assertRaises(ValueError):
            load_config(file)
        file.write_text("interval_seconds = 30\nunknown = 1\ndevices = []\n")
        with self.assertRaises(ValueError):
            load_config(file)

    def test_http_dashboard_history_csv_and_rejections(self):
        self.store.put([("room", "temperature", 10, 20), ("room", "temperature", 20, 22)])
        server = make_server(self.store, self.config, Health(), 0)
        thread = Thread(target=server.serve_forever)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        base = "http://127.0.0.1:" + str(server.server_address[1])
        def read(path):
            with urlopen(base + path, timeout=5) as response:
                return response.read().decode()
        self.assertIn("Relevés locaux", read("/"))
        self.assertIn("drawChart", read("/app.js"))
        self.assertEqual(len(json.loads(read("/api/latest"))["readings"]), 1)
        query = "?device=room&metric=temperature&start=10&end=20"
        self.assertEqual(len(json.loads(read("/api/history" + query))["points"]), 1)
        csv = read("/api/export" + query)
        self.assertIn("timestamp_utc", csv)
        self.assertEqual(len(csv.splitlines()), 2)
        with self.assertRaises(HTTPError) as bad:
            read("/api/history?device=unknown&metric=temperature&start=10&end=20")
        self.assertEqual(bad.exception.code, 400)
        with self.assertRaises(HTTPError) as host:
            urlopen(Request(base, headers={"Host": "example.invalid"}), timeout=5)
        self.assertEqual(host.exception.code, 403)
        with self.assertRaises(HTTPError) as period:
            read("/api/history?device=room&metric=temperature&start=0&end=9999999")
        self.assertEqual(period.exception.code, 400)


if __name__ == "__main__":
    unittest.main()
