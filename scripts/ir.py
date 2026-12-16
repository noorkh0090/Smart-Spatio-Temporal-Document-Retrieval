"""Project commands shared by the Windows and Linux terminals."""

import argparse
import os
import subprocess
import sys
import webbrowser
from pathlib import Path
from time import monotonic, sleep
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
URL = "http://127.0.0.1:8000"
MODULES = {
    "check": ["scripts.check_environment"],
    "test": ["pytest"],
    "lint": ["ruff", "check"],
}
HELP = {
    "open": "Start Docker, Elasticsearch and the site, then open the browser",
    "stop": "Stop Compose after closing the server with Ctrl+C",
    "setup": "Install the project environment",
    "check": "Check dependencies and Elasticsearch",
    "test": "Run tests (example: ir test -q)",
    "lint": "Run Ruff checks",
    "docs": "Open API documentation for the running site",
    "help": "Show these commands",
}


def ready():
    try:
        with urlopen(URL + "/openapi.json", timeout=1) as response:
            return b'"/api/search"' in response.read()
    except OSError:
        return False


def open_site(python):
    if subprocess.run(["docker", "info"], capture_output=True, check=False).returncode:
        subprocess.run(["docker", "desktop", "start", "--timeout", "120"], check=True)
    subprocess.run(["docker", "compose", "up", "-d", "--wait"], cwd=ROOT, check=True)
    print(URL + "/", flush=True)
    if ready():
        webbrowser.open(URL + "/")
        return 0
    cmd = [
        str(python),
        "-m",
        "uvicorn",
        "src.api:app",
        "--host",
        "127.0.0.1",
        "--port",
        "8000",
    ]
    with subprocess.Popen(cmd, cwd=ROOT) as server:
        try:
            deadline = monotonic() + 90
            while server.poll() is None:
                if ready():
                    webbrowser.open(URL + "/")
                    return server.wait()
                if monotonic() >= deadline:
                    raise TimeoutError("Site did not start within 90 seconds")
                sleep(0.3)
            return server.returncode
        finally:
            if server.poll() is None:
                server.terminate()


def interpreter():
    relative = "Scripts/python.exe" if os.name == "nt" else "bin/python"
    folders = [ROOT / ".venv"]
    if os.environ.get("VIRTUAL_ENV"):
        folders.append(Path(os.environ["VIRTUAL_ENV"]).absolute())
    return next((d / relative for d in folders if (d / relative).is_file()), None)


def main():
    parser = argparse.ArgumentParser(prog="ir")
    parser.add_argument(
        "command",
        nargs="?",
        default="help",
        choices=HELP,
    )
    parser.add_argument(
        "args", nargs=argparse.REMAINDER, help="options for test, check or lint"
    )
    options = parser.parse_args()
    command, args = options.command, options.args
    if args and command not in ("test", "check", "lint"):
        parser.error(f"{command} takes no additional arguments")
    if command == "help":
        for name, description in HELP.items():
            print(f"ir {name:<7} {description}")
        return 0
    if command == "docs":
        url = URL + "/docs"
        print(url, flush=True)
        return 0 if webbrowser.open(url) else 1
    try:
        if command == "setup":
            cmd = [sys.executable, "scripts/setup.py"]
        elif command == "stop":
            cmd = ["docker", "compose", "down"]
        else:
            python = interpreter()
            if not python:
                parser.error("Run ir setup or activate a virtual environment.")
            if command == "open":
                return open_site(python)
            cmd = [str(python), "-m", *MODULES[command], *args]
        return subprocess.run(cmd, cwd=ROOT, check=False).returncode
    except subprocess.CalledProcessError as exc:
        parser.error(f"{exc}. Check Docker Desktop or start the Docker Engine.")
    except OSError as exc:
        parser.error(str(exc))
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
