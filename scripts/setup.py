import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
VENV_DIR = PROJECT_ROOT / ".venv"


def run(command: list[str]) -> None:
    subprocess.run(command, cwd=PROJECT_ROOT, check=True)


def main() -> None:
    if sys.version_info < (3, 10):  # noqa: UP036 - bootstrap runs outside the venv
        raise SystemExit("Python 3.10 or newer is required.")
    run([sys.executable, "-m", "venv", str(VENV_DIR)])
    python = VENV_DIR / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    run([str(python), "-m", "pip", "install", "--upgrade", "pip"])
    run([str(python), "-m", "pip", "install", "-r", "requirements.txt"])
    run([str(python), "-m", "spacy", "download", "en_core_web_lg"])
    print(f"Virtual environment ready: {VENV_DIR}")


if __name__ == "__main__":
    main()
