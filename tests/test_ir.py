import os
import sys
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from scripts import ir


class ShortcutTests(TestCase):
    def test_project_python_and_arguments(self):
        with (
            patch.object(Path, "is_file", return_value=True),
            patch.object(ir.subprocess, "run") as run,
            patch.object(sys, "argv", ["ir", "test", "-k", "one or two"]),
        ):
            run.return_value.returncode = 5
            self.assertEqual(ir.main(), 5)
            exe = "Scripts/python.exe" if os.name == "nt" else "bin/python"
            run.assert_called_once_with(
                [str(ir.ROOT / ".venv" / exe), "-m", "pytest", "-k", "one or two"],
                cwd=ir.ROOT,
                check=False,
            )

    def test_browser(self):
        for command, suffix in (("open", "/"), ("docs", "/docs")):
            with (
                patch.object(sys, "argv", ["ir", command]),
                patch.object(ir.webbrowser, "open", return_value=True) as launch,
            ):
                self.assertEqual(ir.main(), 0)
                launch.assert_called_once_with("http://127.0.0.1:8000" + suffix)
