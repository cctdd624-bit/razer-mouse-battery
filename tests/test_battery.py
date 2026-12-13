import ctypes
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import battery as b
from models import BY_PID, MODELS, WIRED_ONLY
import win_battery as bt


def reply(tx=0x1F, cmd=0x80, raw=128, status=2):
    data = bytearray(90)
    data[:10] = bytes([status, tx, 0, 0, 0, 2, 7, cmd, 0, raw])
    for byte in data[2:88]:
        data[88] ^= byte
    return bytes(data)


class TransportTests(unittest.TestCase):
    def setUp(self):
        delay = patch.object(b.time, "sleep")
        delay.start()
        self.addCleanup(delay.stop)
        self.sent = []

    def transport(self, responses):
        packets = iter(responses)

        def send(handle, data, size):
            self.sent.append(data.raw)
            return True

        def receive(handle, data, size):
            packet = next(packets)
            if packet is None:
                return False
            data.raw = (b"\0" if size > 90 else b"") + packet + bytes(max(0, size - 91))
            return True

        return patch.object(b, "hid", SimpleNamespace(HidD_GetFeature=receive, HidD_SetFeature=send))

    def test_profile_identity(self):
        keys = [pid for m in MODELS for pid, _ in m.links]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(len(keys), 76)
        self.assertEqual(len({m.name for m in MODELS}), len(MODELS))
        self.assertFalse(set(keys) & WIRED_ONLY)
        self.assertEqual(BY_PID[0x00B3][0].name, "HyperPolling Wireless Dongle")
        self.assertEqual(BY_PID[0x00C3][0].name, "DeathAdder V3 Pro")
        self.assertEqual(BY_PID[0x007C][0].transaction, 0x3F)
        self.assertEqual(BY_PID[0x0083][0].transaction, 0xFF)

    def test_every_profile_with_both_report_layouts(self):
        for pid, (model, link) in BY_PID.items():
            for length in (90, 91):
                with self.subTest(pid=hex(pid), length=length):
                    self.sent.clear()
                    tx = model.transactions[0]
                    with self.transport([reply(tx), reply(tx, 0x84, 1)]):
                        result = b.read_power(123, length, model, pid, link)
                    self.assertEqual(result.percent, 50)
                    self.assertEqual(result.charging, True if model.charging else None)
                    self.assertEqual(result.transaction, tx)
                    self.assertEqual(len(self.sent), 2 if model.charging else 1)
                    self.assertEqual(self.sent[0][-90:][:8], bytes([0, tx, 0, 0, 0, 2, 7, 0x80]))
                    self.assertEqual(self.sent[0][-2], 0x85)
                    if model.charging:
                        self.assertEqual(self.sent[1][-83], 0x84)

    def test_busy_and_wrong_responses_are_ignored(self):
        bad = bytearray(reply(raw=1))
        bad[88] ^= 0x80
        with self.transport([reply(status=1), reply(0x3F), reply(cmd=0x84), bytes(bad), reply(raw=0)]):
            self.assertEqual(b._query(123, 91, 0x80, 0x1F), 0)

    def test_rejects_truncated_bad_checksum_and_non_read_command(self):
        self.assertFalse(b.valid_reply(reply()[:-1], 0x80, 0x1F))
        self.assertFalse(b.valid_reply(reply()[:88] + b"\0\0", 0x80, 0x1F))
        with self.assertRaises(ValueError):
            b._report(0x01, 0x1F)

    def test_retry_uses_winning_transaction_for_charging(self):
        with self.transport([None, reply(0x3F, raw=255), reply(0x3F, 0x84, 0)]):
            value = b.read_power(1, 91, BY_PID[0x00B6][0], 0x00B6, "USB")
        self.assertEqual(value, b.Reading("USB", 100, False, 0x00B6, 0x3F))
        self.assertEqual([x[2] for x in self.sent], [0x1F, 0x3F, 0x3F])

    def test_missing_or_unrecognized_charging_keeps_percent(self):
        for charge in (None, reply(cmd=0x84, raw=255)):
            with self.transport([reply(raw=0), charge]):
                got = b.read_power(1, 91, BY_PID[0x00B6][0], 0x00B6, "USB")
                self.assertEqual((got.percent, got.charging), (0, None))

    def test_no_answer_is_not_zero(self):
        with self.transport([None] * 3):
            self.assertIsNone(b.read_power(1, 91, BY_PID[0x00B6][0], 0x00B6, "USB"))


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.opened, self.closed = [], []
        self.paths = ["hid#vid_1532&pid_00b7", "hid#vid_1532&pid_00b6", "hid#vid_1532&pid_00c1"]

        def open_path(path):
            self.opened.append(path)
            return path

        def identify(path, pointer):
            attrs = ctypes.cast(pointer, ctypes.POINTER(b.HIDD_ATTRIBUTES)).contents
            attrs.ProductID = int(path.split("pid_")[1][:4], 16)
            attrs.VendorID = 0 if "wrong" in path else 0x1532
            return True

        self.caps = SimpleNamespace(UsagePage=1, Usage=2, FeatureReportByteLength=91)
        self.power = Mock(return_value=b.Reading("USB", 55, False, 0xB6, 0x1F))
        env = patch.multiple(b, hid_paths=lambda: iter(self.paths), bluetooth_readings=lambda: [],
                             hid=SimpleNamespace(HidD_GetAttributes=identify), _caps=lambda h: self.caps,
                             _open=open_path, _close=self.closed.append, _preferred={},
                             read_power=self.power, _product=lambda h: "Razer Viper Future")
        env.start()
        self.addCleanup(env.stop)

    def test_cable_priority_and_separate_models(self):
        values = b.read_devices()
        self.assertEqual(set(values), {"DeathAdder V3 Pro", "Viper V3 Pro"})
        self.assertEqual(self.opened, self.paths[1:])
        self.assertEqual(self.closed, self.opened)

    def test_cable_failure_receiver_recovery(self):
        self.paths.pop()
        self.power.side_effect = [OSError("unplugged"), b.Reading("2.4 GHz", 5, False)]
        self.assertEqual(b.read_devices()["DeathAdder V3 Pro"].percent, 5)
        self.assertEqual(self.closed, self.opened)

    def test_cache_and_transient_errors(self):
        self.paths = [self.paths[1] + x for x in ("&mi_01", "&mi_02")]
        good = b.Reading("USB", 60, True, 0xB6, 0x3F)
        self.power.side_effect = [None, good, good, None, good]
        for _ in range(3):
            self.assertEqual(b.read_devices()["DeathAdder V3 Pro"], good)
        self.assertEqual(self.opened, [self.paths[i] for i in [0, 1, 1, 1, 0]])
        self.assertEqual(self.power.call_args_list[2].args[-1], 0x3F)
        self.assertEqual(self.closed, self.opened)

    def test_ignores_other_vendors_known_corded_and_non_mouse_ranges(self):
        self.paths = ["hid#vid_9999&pid_00b6", "hid#vid_1532&pid_00cb", "hid#vid_1532&pid_0271"]
        self.assertEqual(b.read_devices(), {})
        self.assertEqual(self.opened, [])

    def test_unlisted_must_be_mouse_collection_and_report_known_family(self):
        self.paths = ["hid#vid_1532&pid_00fe"]
        self.caps.Usage = 6
        self.assertEqual(b.read_devices(), {})
        self.caps.Usage = 2
        with patch.object(b, "_product", return_value="Razer BlackWidow"):
            self.assertEqual(b.read_devices(), {})
        self.power.assert_not_called()
        self.assertIn("Viper series [00FE]", b.read_devices())

    def test_actual_vendor_must_match_path(self):
        self.paths = [self.paths[0] + "#wrong"]
        self.assertEqual(b.read_devices(), {})
        self.power.assert_not_called()
        self.assertEqual(self.closed, self.paths)

    def test_diagnostics_do_not_print_identifiers(self):
        self.paths = [self.paths[0] + "#PRIVATE_SERNO"]
        lines = []
        b.read_devices(lines.append)
        self.assertNotIn("PRIVATE_SERNO", "".join(lines))
        self.assertIn("1532:00B7", lines[0])

    def test_bluetooth_fills_gap_only(self):
        with patch.object(b, "bluetooth_readings", return_value=[
                ("DeathAdder V3 Pro", 10), ("Pro Click Mini", 73)]):
            result = b.read_devices()
        self.assertEqual(result["DeathAdder V3 Pro"].percent, 55)
        self.assertEqual(result["Pro Click Mini"], b.Reading("Bluetooth", 73, None))

    def test_bluetooth_name_range_and_connection_filter(self):
        devices = [("Razer Orochi V2", 58, True), ("Razer Viper", 52, False),
                   ("Razer Pro Click", 101, True), ("Razer Kraken", 52, True),
                   ("Other Viper", 52, True), ("Razer Atheris", 0, True)]
        def prop(node, key):
            name, pct, connected = node
            return name if key is bt.FRIENDLY else (connected if key is bt.CONNECTED else pct)
        with patch.object(bt, "_nodes", return_value=devices), patch.object(bt, "_property", prop):
            self.assertEqual(list(bt.bluetooth_readings()), [("Orochi V2", 58), ("Atheris", 0)])
