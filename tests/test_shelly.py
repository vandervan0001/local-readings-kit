"""Run the real HTTP request/response code against in-memory socket doubles."""

from io import BytesIO
import json
from unittest import TestCase
from unittest.mock import Mock, patch

from readings_kit.shelly import read_shelly


IP = "192.168.0.43"
CHALLENGE = ('Digest qop="auth", realm="shelly-test", nonce="AA+/BB==", '
             'algorithm=SHA-256, opaque="xyz"')


def response(body=b"", status=200, headers=""):
    return (f"HTTP/1.1 {status} Test\r\n{headers}Connection: close\r\n\r\n".encode()
            + body)


def challenge(header=CHALLENGE):
    return response(status=401, headers=f"WWW-Authenticate: {header}\r\n")


class ShellyTests(TestCase):
    def setUp(self):
        # Fail closed. No host lookup or real network connection is needed.
        self.connect = self.enterContext(patch("http.client.socket.create_connection"))
        self.sockets = []

    def reply(self, *responses):
        for raw in responses:
            sock = Mock()
            sock.makefile.return_value = BytesIO(raw)
            self.sockets.append(sock)
        self.connect.side_effect = self.sockets

    def request(self, index):
        return b"".join(call.args[0] for call in self.sockets[index].sendall.call_args_list)

    def test_only_switch_zero_meter_fields_over_direct_get(self):
        body = {"switch:0": {"output": True, "apower": 0, "voltage": 232.1, "current": 0.12,
                             "aenergy": {"total": 1412.3}, "ret_aenergy": {"total": 22}},
                "switch:1": {"apower": 333}, "wifi": {"ssid": "ignore me"}}
        self.reply(response(json.dumps(body).encode()))
        self.assertEqual(read_shelly(IP, 8080, "not-sent"),
                         {"apower": 0, "voltage": 232.1, "current": 0.12, "energy": 1412.3})
        self.connect.assert_called_once()
        endpoint, timeout = self.connect.call_args.args[:2]
        self.assertEqual(endpoint, (IP, 8080))
        self.assertTrue(0 < timeout <= 5)
        self.assertTrue(self.request(0).startswith(b"GET /rpc/Shelly.GetStatus HTTP/1.1\r\n"))
        self.assertIn(b"Host: 192.168.0.43:8080\r\n", self.request(0))
        self.assertNotIn(b"Authorization:", self.request(0))
        self.assertNotIn(b"not-sent", self.request(0))
        self.sockets[0].close.assert_called()

    def test_partial_measurements_skip_invalid_values(self):
        body = {"switch:0": {"apower": -7.25, "current": True, "voltage": "230",
                             "aenergy": {"total": 10**400}}}
        self.reply(response(json.dumps(body).encode()),
                   response(b'{"switch:0":{"apower":NaN,"voltage":1e400,"current":0}}'))
        self.assertEqual(read_shelly("10.0.1.1"), {"apower": -7.25})
        self.assertEqual(read_shelly("172.31.1.1"), {"current": 0})
        self.assertEqual(self.connect.call_args.args[0], ("172.31.1.1", 80))

    def test_digest_sha256_uses_real_get_and_one_challenge(self):
        self.reply(challenge(), response(b'{"switch:0":{"apower":49.5}}'))
        with patch("readings_kit.shelly.secrets.randbelow", return_value=123456788):
            self.assertEqual(read_shelly(IP, 80, "réglage:privé"), {"apower": 49.5})
        self.assertEqual(self.connect.call_count, 2)
        self.assertNotIn(b"Authorization", self.request(0))
        auth = self.request(1)
        self.assertTrue(auth.startswith(b"GET /rpc/Shelly.GetStatus HTTP/1.1\r\n"))
        self.assertIn(b'Authorization: Digest username="admin"', auth)
        self.assertIn(b'uri="/rpc/Shelly.GetStatus"', auth)
        self.assertIn(b'opaque="xyz"', auth)
        self.assertIn(b'algorithm=SHA-256, qop=auth, nc=00000001', auth)
        self.assertIn(b'response="9e3a1ded969c1f007a50179a7544a54b2d64bb9aafad5bc0f06806f103473622"', auth)
        self.assertNotIn("réglage:privé".encode(), auth)

    def test_unsupported_or_missing_credentials_do_not_retry(self):
        for header, password in [(CHALLENGE, ""), (CHALLENGE, "secret\ud800"),
                                 ('Basic realm="test"', "secret"),
                                 (CHALLENGE.replace("SHA-256", "MD5"), "secret"),
                                 (CHALLENGE.replace('"auth"', '"auth-int"'), "secret"),
                                 (CHALLENGE + ', nonce="duplicate"', "secret")]:
            with self.subTest(header=header):
                self.sockets = []
                self.reply(challenge(header))
                with self.assertRaisesRegex(ValueError, "^auth$"):
                    read_shelly(IP, 80, password)
                self.assertNotIn(b"Authorization", self.request(0))

    def test_denied_digest_never_retries_a_third_time(self):
        self.reply(challenge(), challenge())
        with self.assertRaisesRegex(ValueError, "^auth$"):
            read_shelly(IP, 80, "secret")
        self.assertEqual(self.connect.call_count, 2)
        self.assertNotIn(b"secret", self.request(1))

    def test_invalid_endpoints_rejected_before_connect(self):
        for ip in ("localhost", "127.0.0.1", "169.254.0.2", "100.64.1.1", "172.15.0.1",
                   "172.32.0.1", "0.0.0.0", "203.0.113.4", "192.0.2.1", "::1",
                   "http://10.1.2.3", "10.1.2.3/foo", 123):
            with self.subTest(ip=ip), self.assertRaisesRegex(ValueError, "^unreachable$"):
                read_shelly(ip, 80)
        for port in (0, 65536, True, "80", None):
            with self.subTest(port=port), self.assertRaisesRegex(ValueError, "^unreachable$"):
                read_shelly(IP, port)
        self.connect.assert_not_called()

    def test_redirect_truncated_oversize_and_empty_meter_rejected(self):
        replies = [response(status=302, headers="Location: http://10.0.0.2/\r\n"),
                   response(b'{"switch:0":{"apower":4}}', headers="Content-Length: 200\r\n"),
                   response(b'{"switch:0":{"apower":4}}' + b" " * 131072),
                   response(b'{"switch:0":{"output":true}}'), response(b'{bad json'),
                   response(b'{"switch:1":{"apower":4}}'), response(b'[]')]
        self.reply(*replies)
        for index in range(len(replies)):
            with self.subTest(index=index), self.assertRaisesRegex(ValueError, "^response$"):
                read_shelly(IP)
        self.assertEqual(self.connect.call_count, len(replies))

    def test_network_errors_are_generic(self):
        self.connect.side_effect = TimeoutError("private data")
        with self.assertRaisesRegex(ValueError, "^unreachable$"):
            read_shelly(IP, 80, "secret")
