"""Regression tests for Roehn Wizard protocol parsing."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import unittest


PROTOCOL_PATH = (
    Path(__file__).parents[1] / "custom_components" / "roehn_wizard" / "protocol.py"
)
SPEC = importlib.util.spec_from_file_location("roehn_wizard_protocol", PROTOCOL_PATH)
assert SPEC is not None and SPEC.loader is not None
PROTOCOL = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = PROTOCOL
SPEC.loader.exec_module(PROTOCOL)


def _device_record(hsnet_id: int, device_id: int, serial: bytes) -> bytes:
    record = bytearray(40)
    record[0] = 1
    record[1] = 1
    record[3:5] = hsnet_id.to_bytes(2, "little")
    record[5:7] = device_id.to_bytes(2, "little")
    record[7] = 1
    record[8:11] = bytes((4, 0, 0))
    record[11:18] = b"GPLUG\0\0"
    record[18:28] = b"AGP-8D32R\0"
    record[28:34] = serial
    return bytes(record)


def _devices_response(*records: bytes) -> bytes:
    packet = bytearray(18)
    packet[:9] = PROTOCOL.HEADER
    packet[9:18] = bytes((100, 1, 0, 6, 40, len(records), 0, 0, 0))
    return bytes(packet) + b"".join(records)


class ParseDevicesResponseTest(unittest.TestCase):
    def test_zero_serial_modules_use_distinct_hsnet_identity(self) -> None:
        response = _devices_response(
            _device_record(106, 1, bytes(6)),
            _device_record(108, 2, bytes(6)),
        )

        parsed = PROTOCOL.parse_devices_response(response, "192.168.5.30")

        self.assertIsNotNone(parsed)
        devices, quantity, read_index = parsed
        self.assertEqual(quantity, 2)
        self.assertEqual(read_index, 0)
        self.assertEqual([device.serial_hex for device in devices], ["HSNET:106", "HSNET:108"])

    def test_real_serial_number_remains_unchanged(self) -> None:
        response = _devices_response(
            _device_record(106, 1, bytes.fromhex("010203A0B0C0")),
        )

        parsed = PROTOCOL.parse_devices_response(response, "192.168.5.30")

        self.assertIsNotNone(parsed)
        devices, _, _ = parsed
        self.assertEqual(devices[0].serial_hex, "01:02:03:A0:B0:C0")


if __name__ == "__main__":
    unittest.main()
