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


class QtCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PyQt6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])
        solocups._bridge = solocups._bridge or solocups.Bridge()
        if not solocups.T:
            solocups.set_theme("system")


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


if __name__ == "__main__":
    unittest.main()
