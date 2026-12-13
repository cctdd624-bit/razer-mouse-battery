from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from PIL import Image

import dashboard
import preferences
import razer_mouse as tray
from battery import Reading
from dashboard import Dashboard
from models import MODELS


class ProductImageTests(unittest.TestCase):
    def test_every_profile_has_a_distinct_decodable_photo(self):
        fingerprints = set()
        for model in MODELS:
            with self.subTest(model=model.name):
                path = dashboard._image_path(model.name)
                self.assertEqual(path.parent, dashboard.ASSETS / "models")
                with Image.open(path) as image:
                    self.assertEqual(image.width * 2, image.height * 3)
                    digest = sha256(image.convert("RGB").tobytes()).digest()
                self.assertNotIn(digest, fingerprints)
                fingerprints.add(digest)

    def test_exact_model_or_fallback(self):
        for label in ("Razer Mouse Battery", "Viper series [00FA]", "Viper V3 Pro Max", "../app"):
            self.assertEqual(dashboard._image_path(label), dashboard.ASSETS / "mouse.png")
        self.assertEqual(dashboard._image_path("Viper V3 Pro SE [00FE]").name, "viper-v3-pro-se.webp")

    def test_missing_and_corrupt_photos_show_generic_art(self):
        fallback = dashboard._make_hero(dashboard.ASSETS / "mouse.png", 1)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.webp"
            self.assertEqual(dashboard._make_hero(path, 1), fallback)
            path.write_bytes(b"damaged")
            self.assertEqual(dashboard._make_hero(path, 1), fallback)


class DashboardTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "settings.json"
        self.enterContext(patch.object(preferences, "settings_path", return_value=self.path))
        self.state = dict(tray._state, language="en", interval=60, hwnd=123)
        self.enterContext(patch.multiple(tray, _state=self.state, _language="en",
                                        user32=Mock(), _icons={}, _dashboard=None))

    def test_settings_survive_relaunch_and_ignore_session_overrides(self):
        self.state["alerts"] = False  # --no-alerts for this process only
        tray._set_preference("interval", 30)
        tray.user32.SetTimer.assert_called_once_with(123, tray.TIMER_ID, 30000, None)
        tray._set_preference("language", "ru")
        self.assertEqual(preferences.load(), {"language": "ru", "interval": 30})
        tray._set_preference("alerts", True)
        self.assertTrue(preferences.load()["alerts"])

    def test_corrupt_or_invalid_settings(self):
        self.path.write_text("{", encoding="utf-8")
        self.assertEqual(preferences.load(), {})
        self.path.write_text('{"interval": 1, "alerts": "no", "language": "en"}', encoding="utf-8")
        self.assertEqual(preferences.load(), {"language": "en"})

    def test_timer_rejection_preserves_old_value(self):
        tray.user32.SetTimer.return_value = 0
        tray._set_preference("interval", 30)
        self.assertEqual(self.state["interval"], 60)
        self.assertEqual(preferences.load(), {})
        self.assertTrue(self.state["error"])

    def test_tray_click_queues_correct_mouse_without_reentering_tk(self):
        nid = tray.NOTIFYICONDATAW()
        nid.uID = 2
        tray._icons["Viper"] = {"nid": nid, "label": "Viper"}
        with patch.object(tray, "_dashboard", Mock()) as window, patch.object(tray, "_refresh"):
            tray._wnd_proc(123, tray.WM_TRAY, 2, tray.WM_LBUTTONUP)
            window.request_open.assert_called_once_with("Viper")
            window.show.assert_not_called()

    def test_controls_render_and_apply_to_existing_window(self):
        items = [{"label": "Viper V3 Pro", "result": Reading("USB", 91, True), "last_good": 91}]
        refresh = Mock()
        window = Dashboard(self.state, lambda: items, tray.tr, refresh, tray._set_preference)
        self.addCleanup(window.root.destroy)
        window.visible = True  # exercise controls while the native window stays withdrawn
        window.redraw()
        window.buttons[("interval", 15)].invoke()
        window.buttons[("language", "ru")].invoke()
        window.buttons["alerts"].invoke()
        window.buttons["refresh"].invoke()
        window.redraw()
        self.assertEqual(preferences.load(), {"interval": 15, "language": "ru", "alerts": False})
        refresh.assert_called_once()
        self.assertEqual(window.buttons["refresh"].cget("text"), "Обновить")
        window.buttons["hide"].invoke()
        self.assertFalse(window.visible)

    def test_photo_follows_selection_sleep_and_automatic_reselection(self):
        items = [{"label": name, "result": Reading("USB", 86, False), "last_good": None}
                 for name in ("DeathAdder V3 Pro", "Basilisk V3 Pro 35K Phantom Green Edition")]
        window = Dashboard(self.state, lambda: items, tray.tr, Mock(), Mock())
        self.addCleanup(window.root.destroy)
        window.visible = True
        window.redraw()
        first = window.hero
        window.selected = items[1]["label"]
        window.redraw()
        second = window.hero
        self.assertNotEqual(first, second)
        items[1]["result"] = None
        window.redraw()
        self.assertIs(window.hero, second)
        items.pop()
        window.redraw()
        self.assertEqual(window.hero, first)
