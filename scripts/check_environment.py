"""Smoke-check local prerequisites without creating or modifying an index."""
import argparse
import sys
from importlib import import_module
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-elasticsearch", action="store_true")
    args = parser.parse_args()
    failures = []

    def check(name, action):
        try:
            action()
            print(f"PASS: {name}")
        except Exception as exc:  # noqa: BLE001 - report every failed probe before exiting
            failures.append(name)
            print(f"FAIL: {name}: {exc}")

    def check_python():
        if sys.version_info < (3, 10):  # noqa: UP036 - diagnose unsupported interpreters
            raise RuntimeError("Python 3.10+ required")

    def check_data():
        for i in range(22):
            path = ROOT / "data-project-IR" / f"reut2-{i:03d}.sgm"
            if not path.is_file() or path.stat().st_size == 0:
                raise RuntimeError(f"Missing or empty: {path.name}")

    def check_model():
        import spacy
        model = spacy.load("en_core_web_lg")
        if "ner" not in model.pipe_names:
            raise RuntimeError("NER pipeline missing")

    def check_es():
        from elasticsearch import Elasticsearch
        with Elasticsearch("http://127.0.0.1:9200", request_timeout=10) as client:
            info = client.info()
            if info["version"]["number"] != "8.15.5":
                raise RuntimeError("Expected Elasticsearch 8.15.5")
            health = client.cluster.health()
            if health["status"] not in ("green", "yellow"):
                raise RuntimeError(f"Cluster status: {health['status']}")

    check("Python version", check_python)
    check("22 nonempty SGML source files", check_data)
    for module in ("bs4", "elasticsearch", "pyworldatlas", "dateparser", "spacy",
                   "sentence_transformers", "fastapi", "uvicorn", "pytest", "ruff"):
        check(module, lambda module=module: import_module(module))
    check("spaCy English large model", check_model)
    if not args.skip_elasticsearch:
        check("Elasticsearch connection and health", check_es)
    else:
        print("SKIP: Elasticsearch (not verified)")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
