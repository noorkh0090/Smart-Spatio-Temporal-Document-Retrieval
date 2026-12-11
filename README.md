# Smart-Spatio-Temporal-Document-Retrieval

## Environment setup

Prerequisites:

- Python 3.10 or newer
- Docker with Docker Compose

Create the Python virtual environment and install dependencies. Linux/macOS:

```bash
make setup
```

Windows (PowerShell or Command Prompt), using Python 3.11 or newer:

```powershell
py scripts/setup.py
```

If `make` is unavailable on Windows, run the setup script directly as shown.
The script creates a project-local `.venv` and never modifies the teammate's
global Python installation.

Activate it after setup:

```bash
# Linux/macOS
source .venv/bin/activate

# Windows PowerShell
.venv\Scripts\Activate.ps1
```

Do not commit `.venv` or machine-specific configuration. The virtual
environment is already excluded by `.gitignore` and each teammate should create
their own copy.

Start Elasticsearch:

```bash
make services
```

Elasticsearch is available only on `localhost:9200`. Activate the virtual
environment before running project scripts:

```bash
source .venv/bin/activate
```

The Reuters-21578 source files are under `data-project-IR/`.