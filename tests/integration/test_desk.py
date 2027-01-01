"""Exercise the project CLI without opening ports or writing deployment artifacts."""

import io
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from scripts import desk


class DeskTests(unittest.TestCase):
    def test_rejects_invalid_options_before_building(self):
        for args in (
            ["build"],
            ["run", "--profile", "local", "--data-dir", "archive"],
            ["run", "--profile", "static", "--port", "65536"],
            ["build", "--profile", "static", "--port", "8080"],
        ):
            with self.subTest(args=args), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as error:
                    desk.main(args)
                self.assertEqual(error.exception.code, 2)

    @patch("scripts.desk.compile_profile")
    def test_local_build_only(self, compile_profile):
        self.assertEqual(desk.main(["build", "--profile", "local"]), 0)
        compile_profile.assert_called_once_with("local", desk.LOCAL)

    @patch("scripts.desk.build_pages")
    def test_static_archive(self, build_pages):
        with redirect_stdout(io.StringIO()):
            code = desk.main(["build", "--profile", "static", "--data-dir", "archive"])
        self.assertEqual(code, 0)
        build_pages.assert_called_once_with(Path("archive"))

    @patch("scripts.desk.subprocess.run")
    def test_test_propagates_failure(self, run):
        run.return_value.returncode = 1
        self.assertEqual(desk.main(["test", "-v"]), 1)
        run.assert_called_once_with(
            [sys.executable, "-m", "unittest", "discover", "-v"], cwd=desk.ROOT
        )

    @patch("scripts.desk.shutil.which", return_value=None)
    def test_verify_requires_uv(self, _which):
        with self.assertRaisesRegex(SystemExit, "Install uv"):
            desk.main(["verify"])

    @patch("scripts.desk.shutil.which", return_value="tool")
    @patch("scripts.desk.Path.is_file", return_value=True)
    @patch("scripts.desk.subprocess.run")
    def test_verify_stops_on_lock_failure(self, run, _exists, _which):
        run.side_effect = subprocess.CalledProcessError(2, ["uv", "lock", "--check"])
        with redirect_stderr(io.StringIO()):
            self.assertEqual(desk.main(["verify"]), 2)
        run.assert_called_once_with(["tool", "lock", "--check"], cwd=desk.ROOT, check=True)
