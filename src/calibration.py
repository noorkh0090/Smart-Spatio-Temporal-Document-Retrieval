"""Training-only review for the Phase 08 hybrid ranking profiles."""

import csv
from pathlib import Path

TRAINING = {
    "T1": ("coffee production", "March 1987", "Colombia"),
    "T2": ("car exports", "April 1987", "Japan"),
    "T3": ("gold mining", "June 1987", "South Africa"),
    "T4": ("bank profits", "March 1987", "New York"),
}
BASE = {"lexical": 0.35, "semantic": 0.35, "temporal": 0.15, "spatial": 0.15}
TEXT = {"lexical": 0.40, "semantic": 0.40, "temporal": 0.10, "spatial": 0.10}
PROFILES = {
    "bonus": {"weights": BASE, "sigma_days": 7, "sigma_km": 500},
    "text": {"weights": TEXT, "sigma_days": 7, "sigma_km": 500},
    "wide": {"weights": BASE, "sigma_days": 14, "sigma_km": 1000},
}
DIMENSIONS = ("text", "time", "location")


def read_review(path: Path, pairs: set[tuple[str, str]]) -> dict:
    """Create a blank sheet once. Reject duplicate or stale query/article pairs."""
    fields = ["query_id", "article_id", *DIMENSIONS, "notes"]
    if not path.exists():
        with path.open("x", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(fields)
            for query, article in sorted(pairs, key=lambda p: (p[0], int(p[1]))):
                writer.writerow([query, article, "", "", "", ""])

    grades = {}
    remaining = set(pairs)
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != fields:
            raise ValueError(f"Expected columns {fields}")
        for row in reader:
            key = row["query_id"], row["article_id"]
            if key not in remaining or None in row or None in row.values():
                raise ValueError(f"Duplicate, unexpected or malformed row {key}")
            remaining.remove(key)
            values = [row[k].strip() for k in DIMENSIONS]
            if any(v not in {"", "0", "1", "2"} for v in values):
                raise ValueError(f"Expected blank or 0–2 for {key}")
            if all(values):
                grades[key] = tuple(map(int, values))
    if remaining:
        raise ValueError(f"Missing training pairs {remaining}")
    return grades
