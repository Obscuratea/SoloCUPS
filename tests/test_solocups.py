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


if __name__ == "__main__":
    unittest.main()
