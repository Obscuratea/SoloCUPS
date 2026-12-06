import os
import subprocess
import sys
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import solocups  # noqa: E402


def done(code=0, out="", err=""):
    return subprocess.CompletedProcess([], code, out, err)


class RunTests(unittest.TestCase):
    def test_run_uses_c_locale(self):
        with mock.patch("subprocess.run", return_value=done()) as sp:
            solocups.run(["lpstat", "-p"])
        kw = sp.call_args.kwargs
        self.assertEqual(kw["env"]["LC_ALL"], "C.UTF-8")
        self.assertIs(kw["stdin"], subprocess.DEVNULL)
        self.assertIs(kw["start_new_session"], True)

    def test_run_pkexec_retry_keeps_env(self):
        results = [done(1, err="Forbidden"), done()]
        with mock.patch("subprocess.run", side_effect=results) as sp, \
                mock.patch("shutil.which", side_effect=lambda n: "/usr/bin/" + n):
            solocups.run(["lpadmin", "-x", "p"], admin=True)
        second = sp.call_args_list[1]
        self.assertEqual(second.args[0][0], "/usr/bin/pkexec")
        self.assertEqual(second.kwargs["env"]["LC_ALL"], "C.UTF-8")


class TestPageTests(unittest.TestCase):
    def test_fallback_test_page_removed(self):
        sent = []
        real_exists = os.path.exists

        def fake_run(cmd, **_kw):
            sent.append(cmd[-1])
            self.assertTrue(real_exists(cmd[-1]))  # still there while printing
            return done()
        with mock.patch.object(solocups.os.path, "exists",
                               side_effect=lambda p: False if p.startswith("/usr/share/cups") else real_exists(p)), \
                mock.patch.object(solocups, "run", side_effect=fake_run):
            r = solocups.send_test_page("HP")
        self.assertEqual(r.returncode, 0)
        self.assertFalse(real_exists(sent[0]))

    def test_cups_test_page_kept(self):
        with mock.patch.object(solocups, "test_page_path", return_value="/usr/share/cups/data/testprint"), \
                mock.patch.object(solocups, "run", return_value=done()) as r, \
                mock.patch.object(solocups.os, "remove") as rm:
            solocups.send_test_page("HP")
        self.assertEqual(r.call_args.args[0], ["lp", "-d", "HP", "/usr/share/cups/data/testprint"])
        rm.assert_not_called()


class QtCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PyQt6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])
        solocups._bridge = solocups._bridge or solocups.Bridge()
        if not solocups.T:
            solocups.set_theme("system")
        cls.app.setStyleSheet(solocups.build_qss())  # sizes depend on it (padding, fonts)


class RefreshTests(QtCase):
    def test_refresh_skips_while_busy(self):
        page = solocups.ScrollPage()
        with mock.patch.object(solocups, "run_async") as ra:
            page.start(lambda: 1, lambda r: None)
            page.start(lambda: 1, lambda r: None)
        self.assertEqual(ra.call_count, 1)

    def test_stale_result_dropped(self):
        page = solocups.ScrollPage()
        got = []
        with mock.patch.object(solocups, "run_async") as ra:
            page.start(lambda: 1, got.append)
        page.invalidate()
        ra.call_args.args[1]("old")
        self.assertEqual(got, [])

    def test_fresh_result_rendered_and_page_freed(self):
        page = solocups.ScrollPage()
        got = []
        with mock.patch.object(solocups, "run_async") as ra:
            page.start(lambda: 1, got.append)
            ra.call_args.args[1]("new")
            page.start(lambda: 1, got.append)
        self.assertEqual(got, ["new"])
        self.assertEqual(ra.call_count, 2)


def window():
    """A main window whose first CUPS check has come back (CUPS on); no real commands run."""
    with mock.patch.object(solocups, "run_async") as ra:
        w = solocups.MainWindow()
        for call in ra.call_args_list:
            if call.args[0] is solocups.cups_state:
                call.args[1]({"on": True, "web": True})
    return w


class CupsCheckTests(QtCase):
    def test_cups_check_skips_while_busy(self):
        w = window()
        with mock.patch.object(solocups, "run_async") as ra:
            w.refresh_cups()
            w.refresh_cups()
        self.assertEqual(ra.call_count, 1)

    def test_cups_check_after_toggle_drops_older_result(self):
        w = window()
        with mock.patch.object(solocups, "run_async") as ra:
            w.refresh_cups()
            old = ra.call_args.args[1]
            w.toggle_cups(True)
            ra.call_args.args[1](done())  # the toggle finished
        old({"on": False, "web": False})  # a check from before the toggle lands late
        self.assertIsNone(w.cups_on)


class RailTests(QtCase):
    def test_rail_switches_pages(self):
        w = window()
        with mock.patch.object(solocups, "run_async"):
            w.rail.buttons[1].click()
        self.assertEqual(w.stack.currentIndex(), 1)
        self.assertEqual([b.isChecked() for b in w.rail.buttons], [False, True, False, False])

    def test_rail_goes_compact_when_narrow(self):
        w = window()
        w.resize(640, 600)
        w.show()
        self.app.processEvents()
        self.assertTrue(all(b.compact for b in w.rail.buttons))
        w.resize(900, 600)
        self.app.processEvents()
        self.assertFalse(any(b.compact for b in w.rail.buttons))
        w.close()


PRINTERS = {"error": None, "printers": [
    {"name": "HP_LaserJet_M110w", "state": "Ready", "uri": "ipp://hp.local/ipp/print", "default": True,
     "markers": [{"name": "black cartridge", "level": 72, "color": "#000000"}], "alerts": []},
    {"name": "Epson_ET-2850", "state": "Printing", "uri": "usb://EPSON", "default": False,
     "markers": [], "alerts": ["Paper low"]}]}
QUEUE = {"jobs": [{"id": "HP_LaserJet_M110w-41", "printer": "HP_LaserJet_M110w", "user": "kingu",
                   "kb": 220, "date": "Sat 05 Dec 2026 11:02:13 PM", "held": False}],
         "history": [{"id": "HP_LaserJet_M110w-40", "printer": "HP_LaserJet_M110w", "user": "kingu",
                      "kb": 88, "date": "Sat 05 Dec 2026 10:40:01 PM", "held": False}], "keep": True}


class NarrowTests(QtCase):
    """At the smallest window size (600px) every page has to fit: about 480px for its content."""

    def shown(self, tab, data):
        w = window()
        w.stack.widget(tab).invalidate()  # the first refresh never came back in window()
        with mock.patch.object(solocups, "run_async", lambda fn, cb: cb(data)):
            w.show_tab(tab)
        w.resize(600, 500)
        w.show()
        self.app.processEvents()
        return w

    def test_printers_page_fits(self):
        need, have = self.page_fits(600, PRINTERS)
        self.assertLessEqual(need, have)

    def test_queue_page_fits(self):
        w = self.shown(1, QUEUE)
        self.assertLessEqual(w.queue_page.widget().minimumSizeHint().width(), 480)
        w.close()

    def page_fits(self, width, data, tab=0):
        w = self.shown(tab, data)
        w.resize(width, 600)
        for _ in range(5):
            self.app.processEvents()
        page = w.stack.widget(tab)
        need, have = page.widget().width(), page.viewport().width()  # wider body = cut off
        w.close()
        return need, have

    def test_printers_page_fits_mid_width(self):
        for width in (820, 860, 900):
            need, have = self.page_fits(width, PRINTERS)
            self.assertLessEqual(need, have, f"window {width}")

    def test_long_printer_name_fits(self):
        data = {"error": None, "printers": [dict(PRINTERS["printers"][1],
                                                 name="HP_LaserJet_Pro_MFP_M428fdw_7A3B2C")]}
        for width in (600, 680):
            need, have = self.page_fits(width, data)
            self.assertLessEqual(need, have, f"window {width}")

    def test_job_title_visible(self):
        w = self.shown(1, QUEUE)
        titles = [l for l in w.queue_page.findChildren(solocups.ElidedLabel) if "job 41" in l._full]
        self.assertGreater(titles[0].width(), 100)
        w.close()

    def test_small_buttons_stay_round(self):
        # Qt draws square corners when the radius is more than half the height.
        w = self.shown(1, QUEUE)
        for b in w.findChildren(solocups.QPushButton):
            if b.isVisible() and b.objectName() in ("tonal", "text", "danger"):
                self.assertGreaterEqual(b.height(), 36, b.text() or b.toolTip())
        w.close()

    def test_no_focus_ring_at_start(self):
        w = window()
        w.show()
        self.app.processEvents()
        self.assertFalse(any(b.hasFocus() for b in w.rail.buttons))
        w.close()


class StatusTests(QtCase):
    def test_status_text(self):
        st = solocups.status_text
        self.assertEqual(st(None, None, None), "Checking…")
        self.assertEqual(st(False, 2, 0), "CUPS is off")
        self.assertEqual(st(True, 1, 0), "CUPS running · 1 printer · 0 jobs")
        self.assertEqual(st(True, 2, 3), "CUPS running · 2 printers · 3 jobs")
        self.assertEqual(st(True, 0, 1), "CUPS running · 0 printers · 1 job")
        self.assertEqual(st(True, None, None), "CUPS running")

    def test_status_bar_shows_counts_and_version(self):
        w = window()
        w.printers_page.invalidate()
        with mock.patch.object(solocups, "run_async", lambda fn, cb: cb(PRINTERS)):
            w.show_tab(0)
        w.set_job_count(3)
        self.assertEqual(w.status_main.text(), "CUPS running · 2 printers · 3 jobs")
        self.assertIn("2.1.0", w.status_version.text())

    def test_message_shows_then_returns(self):
        w = window()
        w.say("Test page sent.")
        self.assertEqual(w.status_main.text(), "Test page sent.")
        w.snack_timer.timeout.emit()
        self.assertTrue(w.status_main.text().startswith("CUPS running"))

    def test_window_builds_when_results_come_back_at_once(self):
        fake = {solocups.get_printers: PRINTERS, solocups.cups_state: {"on": True, "web": True, "jobs": 1}}
        with mock.patch.object(solocups, "run_async", lambda fn, cb: cb(fake[fn])):
            w = solocups.MainWindow()
        self.assertEqual(w.status_main.text(), "CUPS running · 2 printers · 1 job")

    def test_status_survives_resize(self):
        w = window()
        w.resize(900, 600)
        w.show()
        self.app.processEvents()
        w.resize(800, 600)
        self.app.processEvents()
        self.assertTrue(w.status_main.text().startswith("CUPS running"))
        w.close()

    def test_queue_says_cups_off(self):
        w = window()
        w._cups_checked({"on": False, "web": False})
        w.queue_page.invalidate()
        with mock.patch.object(solocups, "run_async", lambda fn, cb: cb(QUEUE | {"jobs": []})):
            w.show_tab(1)
        texts = [l.text() for l in w.queue_page.findChildren(solocups.QLabel)]
        self.assertIn("CUPS is off", texts)
        self.assertNotIn("Nothing is printing", texts)

    def test_empty_printers_page_points_at_rail(self):
        w = window()
        w.printers_page.invalidate()
        with mock.patch.object(solocups, "run_async", lambda fn, cb: cb({"error": None, "printers": []})):
            w.show_tab(0)
        texts = " ".join(l.text() for l in w.printers_page.findChildren(solocups.QLabel))
        self.assertNotIn("tab", texts)
        self.assertIn("Add on the left", texts)

    def test_cups_off_hides_stale_counts(self):
        w = window()
        w.set_job_count(3)
        w._cups_checked({"on": False, "web": False})
        self.assertEqual(w.status_main.text(), "CUPS is off")


class ThemeTests(QtCase):
    def tearDown(self):
        solocups.set_theme("system")

    def load(self, saved):
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "settings.json")
            with open(path, "w") as f:
                json.dump(saved, f)
            with mock.patch.object(solocups, "CONFIG_PATH", path):
                solocups.load_settings()
        return solocups.SETTINGS["theme"]

    def test_old_default_theme_loads_as_night(self):
        self.assertEqual(self.load({"theme": "default"}), "night")
        self.assertEqual(self.load({"theme": "dark"}), "night")

    def test_theme_list(self):
        self.assertEqual(list(solocups.THEMES), ["system", "night", "light", "gold", "wallpaper"])

    def test_every_theme_resolves(self):
        for key in solocups.THEMES:
            t = solocups.resolve(key)
            for role in ("rail", "shadow", "statusbar", "primary", "text"):
                self.assertIn(role, t, f"{key} has no {role}")

    def test_text_contrast(self):
        for key in ("night", "light", "gold"):
            t = solocups.resolve(key)
            self.assertGreaterEqual(solocups.contrast(t["text"], t["bg"]), 7, key)
            self.assertGreaterEqual(solocups.contrast(t["muted"], t["card"]), 4.5, key)
            self.assertGreaterEqual(solocups.contrast(t["accent_text"], t["card"]), 4.5, key)

    def test_gold_uses_vox_colors(self):
        t = solocups.resolve("gold")
        self.assertEqual((t["primary"], t["primary2"], t["bg"]), ("#f7d478", "#c98a2b", "#0d0c09"))


if __name__ == "__main__":
    unittest.main()
