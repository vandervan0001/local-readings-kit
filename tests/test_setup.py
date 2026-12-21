"""Guided setup through the loopback server, with fictional device readings."""

from contextlib import closing
from http.client import HTTPConnection
import json
from pathlib import Path
import sqlite3
import tempfile
from threading import Event, Thread
import time
import unittest
from unittest.mock import Mock, patch

from readings_kit.__main__ import DEMO
from readings_kit.setup import Setup
from readings_kit.sources import load_config
from readings_kit.store import Store, copy_database
from readings_kit.web import Health, make_server


SIM = {"action": "new", "source": "simulated", "name": "Room", "metric": "Temperature",
       "unit": "°C", "low": 18, "high": 25}
FAKE_PASSWORD = "fictional-memory-only-marker"
PLUG = {"action": "new", "source": "shelly", "name": "Plug", "metric": "Power",
        "field": "apower", "ip": "192.168.1.18", "port": 80, "authorized": True,
        "password": FAKE_PASSWORD}
METER = {"action": "new", "source": "modbus", "name": "Meter", "metric": "Temperature",
         "unit": "°C", "ip": "10.0.0.5", "port": 502, "function": 4, "unit_id": 7,
         "address": 0, "kind": "int16", "factor": 0.1, "authorized": True}


class SetupTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.db = self.root / "installation.sqlite3"
        self.setup = Setup(self.db)
        self.health = Health()
        self.enterContext(patch("readings_kit.shelly.HTTPConnection", side_effect=AssertionError("device HTTP")))
        self.enterContext(patch("readings_kit.modbus.socket", side_effect=AssertionError("device TCP")))
        self.plug = Mock(return_value={"apower": 42.5, "voltage": 231})
        self.enterContext(patch("readings_kit.setup.read_shelly", self.plug))
        self.enterContext(patch("readings_kit.sources.read_shelly", self.plug))
        self.meter = self.enterContext(patch("readings_kit.sources.read_register", return_value=21.5))
        self.enterContext(patch("readings_kit.web.probe_ids", return_value=[]))
        self.probe = self.enterContext(patch("readings_kit.sources.read_w1", return_value=20.5))
        server = make_server(self.setup.store, self.setup.config, self.health, 0, self.setup)
        self.host, self.port = server.server_address
        self.assertEqual(self.host, "127.0.0.1")
        thread = Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)

    def request(self, path, data=None, expected=200, headers=None):
        host = f"{self.host}:{self.port}"
        fields = {"Origin": "http://" + host, "Host": host, "Content-Type": "application/json",
                  "X-Setup-Version": self.setup.version}
        fields.update(headers or {})
        with closing(HTTPConnection(self.host, self.port, timeout=3)) as client:
            client.request("GET" if data is None else "POST", path,
                           None if data is None else json.dumps(data).encode(), fields)
            with client.getresponse() as response:
                raw = response.read()
                self.assertNotIn(FAKE_PASSWORD.encode(), raw)
                self.assertEqual(response.status, expected, raw[:200])
                return json.loads(raw) if path.startswith("/api") else raw

    def confirm(self, payload):
        preview = self.request("/api/setup/test", payload)
        saved = self.request("/api/setup/save", {"ticket": preview["ticket"]})
        return preview, saved

    def test_empty_installation_and_demo_database_refusal(self):
        self.assertIn(b"/setup.js", self.request("/"))
        info = self.request("/api/setup")
        self.assertEqual(info["devices"], [])
        self.assertEqual(info["instance"], self.setup.version)
        self.assertTrue(self.setup.store.empty())
        path = self.root / "demo.sqlite3"
        demo = Store(path, load_config(DEMO))
        demo.put([("room", "temperature", 1, 21)])
        with self.assertRaises(ValueError):
            Setup(path)
        self.assertEqual(demo.latest()[0]["value"], 21)

    def test_post_requires_same_origin_host_json_and_current_version(self):
        for headers, code in [
            ({"Origin": "http://example.invalid"}, 403),
            ({"Host": "example.invalid", "Origin": "http://example.invalid"}, 403),
            ({"Content-Type": "text/plain"}, 403),
            ({"X-Setup-Version": "outdated"}, 409),
        ]:
            with self.subTest(headers=headers):
                self.request("/api/setup/test", PLUG, code, headers)
        self.plug.assert_not_called()
        for device in (PLUG, METER, {"action": "new", "source": "w1", "name": "Probe"}):
            with self.subTest(source=device["source"]):
                result = self.request("/api/setup/test", dict(device, authorized=1), 400)
                self.assertEqual(result["error"], "permission")
        self.plug.assert_not_called()
        self.meter.assert_not_called()
        self.probe.assert_not_called()
        self.confirm(PLUG)
        self.plug.assert_called_once()

    def test_proxy_origin_works_only_for_configured_host_and_origin(self):
        server = make_server(self.setup.store, self.setup.config, self.health, 0, self.setup,
                             origin="https://readings.example.test", instance_name="Workshop VPS")
        thread = Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)
        self.host, self.port = server.server_address
        self.assertEqual(self.host, "127.0.0.1")

        headers = {"Host": "readings.example.test", "Origin": "https://readings.example.test"}
        self.request("/api/setup", expected=403)
        self.request("/api/setup/test", SIM, expected=403,
                     headers=dict(headers, Origin="https://elsewhere.example.test"))
        self.assertEqual(self.request("/api/setup", headers=headers)["instance_name"], "Workshop VPS")
        preview = self.request("/api/setup/test", SIM, headers=headers)
        self.request("/api/setup/save", {"ticket": preview["ticket"]}, headers=headers)
        config = self.request("/api/config", headers=headers)
        self.assertEqual([point["label"] for point in config["devices"]], ["Room"])
        self.assertEqual(config["instance_name"], "Workshop VPS")

    def test_ticket_expires_and_cannot_be_replayed(self):
        preview = self.request("/api/setup/test", SIM)
        self.assertTrue(self.setup.store.empty())
        self.assertEqual(Setup(self.db).config["devices"], [])
        save = "/api/setup/save"
        with patch("readings_kit.setup.time", wraps=time) as clock:
            clock.monotonic.return_value = time.monotonic() + 121
            self.assertEqual(self.request(save, {"ticket": preview["ticket"]}, 409)["error"], "expired")
        self.assertTrue(self.setup.store.empty())
        old = self.setup.version
        fresh = self.request("/api/setup/test", SIM)
        self.request(save, {"ticket": preview["ticket"]}, 409)
        ticket = {"ticket": fresh["ticket"]}
        self.request(save, ticket)
        self.assertNotEqual(old, self.setup.version)
        self.request(save, ticket, 409)
        self.request(save, ticket, 409, {"X-Setup-Version": old})
        self.assertEqual(len(self.setup.store.latest()), 1)
        self.assertIn(b"/app.js", self.request("/"))

    def test_failed_retest_invalidates_previous_confirmation(self):
        preview = self.request("/api/setup/test", SIM)
        self.request("/api/setup/test", dict(SIM, low=99), 400)
        self.request("/api/setup/save", {"ticket": preview["ticket"]}, 409)
        self.assertTrue(self.setup.store.empty())

    def test_add_point_then_restore_settings_and_history(self):
        first, saved = self.confirm(SIM)
        second, _ = self.confirm({"action": "point", "device": saved["device"],
                                  "metric": "Humidity", "unit": "%", "low": 45, "high": 55})
        info = self.request("/api/setup")
        self.assertEqual(len(info["devices"]), 1)
        self.assertEqual([m["id"] for m in info["devices"][0]["metrics"]], ["temperature", "humidity"])
        backup, restored = self.root / "snapshot.sqlite3", self.root / "restored.sqlite3"
        copy_database(self.db, backup)
        copy_database(backup, restored)
        reopened = Setup(restored)
        self.assertEqual(reopened.config["devices"], info["devices"])
        rows = reopened.store.latest()
        self.assertEqual(len(rows), 2)
        for row in rows:
            ts, metric = row["ts"], row["metric"]
            value = {"temperature": first["value"], "humidity": second["value"]}[metric]
            history = reopened.store.history("room", metric, ts, ts + 1)
            self.assertEqual(history["points"], [{"ts": ts, "count": 1, "value": value}])
            query = f"?device=room&metric={metric}&start={ts}&end={ts+1}"
            self.assertEqual(self.request("/api/history" + query)["points"], history["points"])

    def test_failed_insert_rolls_back_settings_and_reading_together(self):
        self.confirm(SIM)
        old = self.request("/api/setup")
        preview = self.request("/api/setup/test", {"action": "point", "device": "room",
                               "metric": "Humidity", "unit": "%", "low": 45, "high": 55})
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("""CREATE TRIGGER fail_insert BEFORE INSERT ON readings
                          BEGIN SELECT RAISE(ABORT, 'test failure'); END""")
        result = self.request("/api/setup/save", {"ticket": preview["ticket"]}, 503)
        self.assertEqual(result["error"], "storage")
        self.assertEqual(self.request("/api/setup"), old)
        reopened = Setup(self.db)
        self.assertEqual(reopened.config["devices"], old["devices"])
        self.assertEqual([row["metric"] for row in reopened.store.latest()], ["temperature"])

    def test_password_stays_in_memory_and_restart_requires_reconnection(self):
        self.confirm(PLUG)
        self.setup.cycle(self.health, Event())
        self.plug.assert_called_with(PLUG["ip"], 80, FAKE_PASSWORD)
        self.assertTrue(self.request("/api/setup")["devices"][0]["protected"])
        self.assertEqual(self.request("/api/config")["devices"][0]["id"], "plug")
        self.assertEqual(self.request("/api/latest")["readings"][0]["value"], 42.5)
        backup = self.root / "copy.sqlite3"
        copy_database(self.db, backup)
        for path in (self.db, backup):
            self.assertNotIn(FAKE_PASSWORD.encode(), path.read_bytes())
            with closing(sqlite3.connect(path)) as db:
                settings = json.loads(db.execute("SELECT settings FROM guided").fetchone()[0])
                self.assertNotIn("password", settings["devices"][0])
        restarted = Setup(self.db)
        self.plug.reset_mock()
        restarted.cycle(self.health, Event())
        self.assertIn("plug: auth", self.health.read()["errors"])
        self.plug.assert_not_called()
        reconnect = dict(PLUG, action="reconnect", device="plug")
        preview = restarted.test(restarted.version, reconnect)
        restarted.save(restarted.version, preview["ticket"], self.health)
        self.plug.assert_called_once_with(PLUG["ip"], 80, FAKE_PASSWORD)
        self.assertEqual(self.health.read()["errors"], [])

    def test_password_never_follows_a_changed_ip_automatically(self):
        self.confirm(PLUG)
        self.plug.reset_mock()
        self.plug.side_effect = ValueError("auth")
        change = {"action": "reconnect", "device": "plug", "ip": "192.168.1.25",
                  "port": 80, "authorized": True}
        self.assertEqual(self.request("/api/setup/test", change, 400)["error"], "auth")
        self.plug.assert_called_once_with(change["ip"], 80, "")
        self.assertEqual(self.request("/api/setup")["devices"][0]["ip"], PLUG["ip"])
        self.plug.side_effect = None
        self.setup.cycle(self.health, Event())
        self.plug.assert_called_with(PLUG["ip"], 80, FAKE_PASSWORD)

    def test_modbus_uses_explicit_gateway_and_register(self):
        preview, saved = self.confirm(METER)
        self.meter.assert_called_once_with("10.0.0.5", 502, 7, 4, 0, "int16", 0.1)
        self.assertEqual(preview["value"], 21.5)
        self.assertEqual(saved, {"device": "meter", "metric": "temperature"})
        self.assertEqual(self.setup.store.latest()[0]["value"], 21.5)

    def test_malformed_settings_are_rejected_before_device_access(self):
        for payload in ([], {}, dict(SIM, name=" "), dict(SIM, low=30), dict(PLUG, field="unknown"),
                        dict(PLUG, ip="localhost"), dict(METER, function=6), dict(METER, factor=0)):
            with self.subTest(payload_type=type(payload).__name__):
                self.request("/api/setup/test", payload, 400)
        self.plug.assert_not_called()
        self.meter.assert_not_called()
        self.assertTrue(self.setup.store.empty())
        self.assertEqual(self.request("/api/setup")["devices"], [])
