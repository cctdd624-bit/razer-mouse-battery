import ctypes
import io
import queue
import sys
import unittest
from unittest.mock import Mock, patch

import razer_mouse as t
from battery import Reading


class TrayTests(unittest.TestCase):
    def setUp(self):
        self.events = []
        def notify(op, ptr):
            nid = ctypes.cast(ptr, ctypes.POINTER(t.NOTIFYICONDATAW)).contents
            self.events.append((op, nid.uID, nid.uFlags, nid.szTip, nid.szInfo))
            return True
        self.user = Mock()
        self.user.PostMessageW.return_value = 0
        env = patch.multiple(t, shell32=Mock(Shell_NotifyIconW=notify), user32=self.user,
                             _state=dict(t._state, hwnd=1), _icons={}, _history={}, _language="en",
                             _icon_size=lambda: 16, make_icon=lambda *args, **kwargs: 77,
                             _results=queue.Queue())
        env.start()
        self.addCleanup(env.stop)

    def test_hotplug_sleep_and_last_seen(self):
        t._sync({})
        t._sync({"Viper": Reading("USB", 55, True), "Naga": Reading("2.4 GHz", 88, False)})
        self.assertEqual(len(t._icons), 2)
        self.assertEqual({s["nid"].uID for s in t._device_states()}, {1, 2})
        t._sync({"Viper": None})
        self.assertIn("last seen 55%", t._icons["Viper"]["text"])
        self.assertNotIn("Naga", t._icons)
        self.assertEqual(len([e for e in self.events if e[0] == t.NIM_DELETE]), 2)
        t._sync({"Viper": Reading("USB", 58, False)})
        self.assertIn("58%", t._icons["Viper"]["text"])

    def test_alerts_are_independent_and_survive_sleep(self):
        for pct in (22, 20, 20, None, 21, 19, 10, 9, 20, 25, 16):
            t._sync({"A": Reading("USB", pct, False) if pct is not None else None,
                     "B": Reading("USB", 8, True)})
        t._sync({"B": Reading("USB", 8, False)})
        t._sync({"A": Reading("USB", 15, False)})
        self.assertEqual([e[4] for e in self.events if e[2] == t.NIF_INFO],
                         ["A — 20%", "A — 10%", "A — 16%", "B — 8%"])

    def test_no_alerts_option(self):
        t._state["alerts"] = False
        t._sync({"A": Reading("Bluetooth", 1, None)})
        self.assertFalse(any(e[2] == t.NIF_INFO for e in self.events))

    def test_explorer_recovery(self):
        t._sync({"A": None, "B": None})
        self.events.clear()
        with patch.object(t, "WM_TASKBARCREATED", 12345), patch.object(t, "_refresh"):
            t._wnd_proc(1, 12345, 0, 0)
        self.assertEqual([(op, i, flags) for op, i, flags, *_ in self.events],
                         [(0, 1, 7), (0, 2, 7)])

    def test_worker_lost_post_and_duplicate_trigger(self):
        with patch.object(t, "read_devices", return_value={"A": Reading("USB", 70, False)}) as read:
            t._refresh()
            t._state["worker"].join(2)
            t._wnd_proc(1, t.WM_TIMER, t.POLL_TIMER_ID, 0)
            self.assertFalse(t._state["polling"])
            self.assertEqual(t._icons["A"]["result"].percent, 70)
            self.user.KillTimer.assert_called_once_with(1, t.POLL_TIMER_ID)
            t._wnd_proc(1, t.WM_BATTERY_READY, 0, 0)
            read.assert_called_once()

    def test_no_overlap(self):
        with patch.object(t.threading, "Thread") as thread:
            t._refresh()
            t._refresh()
            thread.assert_called_once()

    def test_once_status_and_language(self):
        for values, expected in (({}, 1), ({"Viper": None}, 1), ({"Viper": Reading("USB", 0, False)}, 0)):
            with patch.object(t, "read_devices", return_value=values), \
                    patch.object(sys, "argv", ["app", "--once", "--lang", "ru"]), \
                    patch("sys.stdout", io.StringIO()) as output:
                self.assertEqual(t.main(), expected)
                if expected == 0:
                    self.assertIn("0% · USB · не заряжается", output.getvalue())

    def test_interval_rejects_bad_input(self):
        for arg in ("4", "nan", "-1", "86401", "oops"):
            with self.assertRaises(t.argparse.ArgumentTypeError):
                t._interval(arg)


class IconTests(unittest.TestCase):
    def test_real_native_icons(self):
        for size in (16, 20, 24, 32):
            for pct, charging, connected in [(0, False, True), (100, True, True), (0, False, False)]:
                handle = t.make_icon(pct, charging, connected, size=size)
                self.assertTrue(handle)
                self.assertTrue(t.user32.DestroyIcon(handle))

    def test_charge_indicator_and_unknown_are_distinct(self):
        self.assertNotEqual(t.render_icon_pixels(25, False), t.render_icon_pixels(25, True))
        self.assertNotEqual(t.render_icon_pixels(0, False), t.render_icon_pixels(0, False, False))
