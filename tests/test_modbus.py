"""Protocol fixtures only. No network or equipment required."""

from socket import AF_INET, SOCK_STREAM
import unittest
from unittest.mock import patch

from readings_kit.modbus import read_register, validate_register


class ModbusTests(unittest.TestCase):
    def setUp(self):
        self.factory = self.enterContext(patch("readings_kit.modbus.socket"))
        self.connection = self.factory.return_value.__enter__.return_value
        self.settings = dict(ip="192.168.3.7", unit_id=17, function=4, address=8, kind="uint16")

    def reply(self, hex_data):
        # A TCP stream can split even the header across several reads.
        data = bytearray.fromhex(hex_data)

        def receive(size):
            self.assertTrue(1 <= size <= 7)
            return bytes([data.pop(0)]) if data else b""

        self.connection.recv.side_effect = receive

    def test_single_input_register_fragmented(self):
        self.reply("0001 0000 0005 11 04 02 fffe")
        self.assertEqual(read_register(**self.settings, factor=0.5), 32767)
        self.factory.assert_called_once_with(AF_INET, SOCK_STREAM)
        self.connection.connect.assert_called_once_with(("192.168.3.7", 502))
        self.connection.sendall.assert_called_once_with(bytes.fromhex("0001 0000 0006 11 04 0008 0001"))
        self.assertEqual(self.connection.recv.call_count, 11)
        self.factory.return_value.__exit__.assert_called_once()

    def test_signed_holding_register_and_explicit_port(self):
        self.reply("0001 0000 0005 f7 03 02 ff9c")
        self.assertEqual(read_register("10.0.0.1", 1502, 247, 3, 65535, "int16", 0.1), -10)
        self.connection.connect.assert_called_once_with(("10.0.0.1", 1502))
        self.connection.sendall.assert_called_once_with(bytes.fromhex("0001 0000 0006 f7 03 ffff 0001"))

    def test_float_reads_two_big_endian_registers(self):
        self.reply("0001 0000 0007 01 04 04 4148 0000")
        self.assertEqual(read_register("172.31.1.1", 502, 1, 4, 65534, "float32", -2), -25)
        self.connection.sendall.assert_called_once_with(bytes.fromhex("0001 0000 0006 01 04 fffe 0002"))

    def test_reject_invalid_targets_and_parameters_before_connecting(self):
        invalid = {
            "ip": ["", "probe.local", "8.8.8.8", "127.0.0.1", "169.254.0.1", "0.0.0.0",
                   "172.15.255.255", "172.32.0.0", "192.169.1.1", "192.168.1.1/24",
                   "192.168.1.001", "192.168.1.1:502", "::1", "::ffff:10.0.0.1", 0x0A000001],
            "port": [0, 65536, True, "502", 502.0],
            "unit_id": [0, 248, True, 1.0],
            "function": [1, 2, 5, 6, 16, 23, 43, True, 3.0, "4"],
            "address": [-1, 65536, False, 1.5],
            "kind": ["", "int32", "float", ["uint16"]],
            "factor": [True, 0, -0.0, "10", float("inf"), float("nan"), 10 ** 500],
        }
        for field, values in invalid.items():
            for value in values:
                with self.subTest(field=field, value=value), self.assertRaisesRegex(ValueError, "^register$"):
                    read_register(**{**self.settings, field: value})
        with self.assertRaisesRegex(ValueError, "^register$"):
            read_register("10.1.1.1", 502, 1, 3, 65535, "float32", 1)
        validate_register("172.16.0.1", 502, 1, 3, 0, "int16", 1)
        self.factory.assert_not_called()

    def test_inconsistent_frames_are_rejected(self):
        for response in (
            "", "0001 0000 00", "0001 0000 0005 11 04 02 ab",  # early EOF
            "0002 0000 0005 11 04 02 0001",  # transaction
            "0001 0001 0005 11 04 02 0001",  # protocol
            "0001 0000 0005 12 04 02 0001",  # unit
            "0001 0000 0005 11 03 02 0001",  # function
            "0001 0000 0005 11 04 01 0001",  # byte count
            "0001 0000 0003 11 04 02",       # short normal response
            "0001 0000 0003 11 83 02",       # unrelated exception
            "0001 0000 0003 11 84 00",       # invalid exception
        ):
            with self.subTest(response=response), self.assertRaisesRegex(ValueError, "^response$"):
                self.reply(response)
                read_register(**self.settings)

    def test_oversized_frame_rejected_before_reading_payload(self):
        self.reply("0001 0000 ffff 11")
        with self.assertRaisesRegex(ValueError, "^response$"):
            read_register(**self.settings)
        self.assertEqual(self.connection.recv.call_count, 7)

    def test_modbus_exception_stops_after_one_request(self):
        self.reply("0001 0000 0003 11 84 02")
        with self.assertRaisesRegex(ValueError, "^register$"):
            read_register(**self.settings)
        self.connection.sendall.assert_called_once()

    def test_nonfinite_values_and_overflow_rejected(self):
        for payload, factor in (("7fc0 0000", 1), ("ff80 0000", 1), ("4000 0000", 1e308)):
            self.reply("0001 0000 0007 11 04 04 " + payload)
            with self.subTest(payload=payload), self.assertRaisesRegex(ValueError, "^response$"):
                read_register(**{**self.settings, "kind": "float32", "factor": factor})

    def test_unreachable_does_not_retry(self):
        self.connection.connect.side_effect = ConnectionRefusedError
        with self.assertRaisesRegex(ValueError, "^unreachable$"):
            read_register(**self.settings)
        self.factory.assert_called_once()
        self.connection.connect.assert_called_once()
        self.connection.sendall.assert_not_called()
        self.factory.return_value.__exit__.assert_called_once()

    def test_slow_fragment_does_not_reset_deadline(self):
        self.reply("0001 0000 0005 11 04 02 0001")
        with patch("readings_kit.modbus.monotonic", side_effect=[0, 0, 0.5, 1, 2.1]):
            with self.assertRaisesRegex(ValueError, "^unreachable$"):
                read_register(**self.settings)
        self.assertEqual([c.args[0] for c in self.connection.settimeout.call_args_list], [2, 1.5, 1])
        self.connection.recv.assert_called_once()
        self.connection.sendall.assert_called_once()
