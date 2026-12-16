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
                patch.object(ir, "interpreter", return_value=sys.executable),
                patch.object(ir, "ready", return_value=True),
                patch.object(ir.subprocess, "run") as run,
                patch.object(ir.subprocess, "Popen") as server,
                patch.object(ir.webbrowser, "open", return_value=True) as launch,
            ):
                run.return_value.returncode = 0
                self.assertEqual(ir.main(), 0)
                server.assert_not_called()
                launch.assert_called_once_with("http://127.0.0.1:8000" + suffix)

    def test_open_starts_docker_and_waits_for_site(self):
        with (
            patch.object(ir.subprocess, "run") as run,
            patch.object(ir.subprocess, "Popen") as start,
            patch.object(ir, "ready", side_effect=[False, False, True]) as ready,
            patch.object(ir, "sleep"),
            patch.object(ir.webbrowser, "open") as launch,
        ):
            run.return_value.returncode = 1
            server = start.return_value.__enter__.return_value
            server.poll.return_value = None
            server.wait.return_value = 0
            self.assertEqual(ir.open_site(sys.executable), 0)
            self.assertEqual(
                run.call_args_list[1].args[0][:3], ["docker", "desktop", "start"]
            )
            self.assertIn("--wait", run.call_args.args[0])
            self.assertIn("uvicorn", start.call_args.args[0])
            self.assertEqual(ready.call_count, 3)
            launch.assert_called_once_with(ir.URL + "/")
