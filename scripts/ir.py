"""Project commands shared by the Windows and Linux terminals."""

import argparse
import os
import subprocess
import sys
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
URL = "http://127.0.0.1:8000"
MODULES = {
    "check": ["scripts.check_environment"],
    "test": ["pytest"],
    "lint": ["ruff", "check"],
    "serve": ["uvicorn", "src.api:app", "--host", "127.0.0.1", "--port", "8000"],
}


def interpreter():
    relative = "Scripts/python.exe" if os.name == "nt" else "bin/python"
    folders = [ROOT / ".venv"]
    if os.environ.get("VIRTUAL_ENV"):
        folders.append(Path(os.environ["VIRTUAL_ENV"]).absolute())
    return next((d / relative for d in folders if (d / relative).is_file()), None)


def main():
    parser = argparse.ArgumentParser(prog="ir", description=__doc__)
    parser.add_argument(
        "command",
        nargs="?",
        default="help",
        choices=["help", "setup", "services", "stop", *MODULES, "open", "docs"],
    )
    parser.add_argument(
        "args", nargs=argparse.REMAINDER, help="options for test, check or lint"
    )
    options = parser.parse_args()
    command, args = options.command, options.args
    if args and command not in ("test", "check", "lint"):
        parser.error(f"{command} takes no additional arguments")
    if command == "help":
        parser.print_help()
        return 0
    if command in ("open", "docs"):
        url = URL + ("/docs" if command == "docs" else "/")
        print(url, flush=True)
        return 0 if webbrowser.open(url) else 1
    if command == "setup":
        cmd = [sys.executable, "scripts/setup.py"]
    elif command in ("services", "stop"):
        action = ["up", "-d", "--wait"] if command == "services" else ["down"]
        cmd = ["docker", "compose", *action]
    else:
        python = interpreter()
        if not python:
            parser.error(
                "No virtual environment found. Run ir setup or activate a venv."
            )
        cmd = [str(python), "-m", *MODULES[command], *args]
    try:
        return subprocess.run(cmd, cwd=ROOT, check=False).returncode
    except OSError as exc:
        parser.error(str(exc))
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
