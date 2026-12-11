from pathlib import Path
import subprocess
import sys


PROJECT_ROOT = Path(__file__).resolve().parent.parent
VENV_DIR = PROJECT_ROOT / ".venv"


def run(command: list[str]) -> None:
    subprocess.run(command, cwd=PROJECT_ROOT, check=True)


def python_in_venv() -> Path:
    if sys.platform == "win32":
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python"


if sys.version_info < (3, 10):
    raise SystemExit("Python 3.10 or newer is required.")

run([sys.executable, "-m", "venv", str(VENV_DIR)])
venv_python = python_in_venv()
run([str(venv_python), "-m", "pip", "install", "--upgrade", "pip"])
run([str(venv_python), "-m", "pip", "install", "-r", "requirements.txt"])

print(f"Virtual environment ready: {VENV_DIR}")
