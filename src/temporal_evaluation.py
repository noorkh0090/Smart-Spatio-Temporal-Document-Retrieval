"""Reuters annotation and article-level temporal expression matching."""

import csv
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from elasticsearch import Elasticsearch

# Fixed review set of short articles containing explicit dates.
ARTICLE_IDS = [
    "3772",
    "8768",
    "9548",
    "12514",
    "15553",
    "6029",
    "9284",
    "12297",
    "19686",
    "5736",
    "6120",
    "6661",
    "8266",
    "12155",
    "13016",
    "16288",
    "19186",
    "3377",
    "10085",
    "6900",
    "15959",
    "19634",
    "4362",
    "7317",
    "18615",
    "4817",
    "7363",
    "15278",
    "7636",
    "16674",
    "1526",
    "2577",
    "12004",
    "12242",
    "13713",
    "19700",
    "15037",
    "17016",
    "11410",
    "13226",
    "15778",
    "18406",
    "19404",
    "2208",
    "3378",
    "19166",
    "3945",
    "4178",
    "17989",
    "18195",
]
FIELDS = [
    "article_id",
    "status",
    "expression",
    "expected_value",
    "range_start",
    "range_end",
    "precision",
    "notes",
]
Normalization = tuple[str, str, str, str]
Mentions = dict[str, set[tuple[str, Normalization]]]


def fetch(es: Elasticsearch, fields: list[str]) -> dict[str, dict]:
    docs = es.mget(
        index="reuters21578", ids=ARTICLE_IDS, source_includes=["id", *fields]
    )["docs"]
    articles = {}
    for key, doc in zip(ARTICLE_IDS, docs, strict=True):
        source = doc.get("_source", {})
        if source.get("id") != key or not all(field in source for field in fields):
            raise ValueError(f"Missing article or fields for NEWID {key}")
        articles[key] = source
    return articles


def surface(text: str) -> str:
    return " ".join(text.split())


def expected(row: dict) -> Normalization:
    precision, value, start, end = (
        row[k] for k in ("precision", "expected_value", "range_start", "range_end")
    )
    if precision == "range":
        valid = not value and date.fromisoformat(start) <= date.fromisoformat(end)
        valid = valid and all(
            date.fromisoformat(d).isoformat() == d for d in (start, end)
        )
    elif precision == "unknown":
        valid = not (value or start or end)
    else:
        suffix = {"day": "", "month": "-01", "year": "-01-01"}.get(precision)
        valid = suffix is not None and not (start or end)
        if valid:
            full = value + suffix
            valid = date.fromisoformat(full).isoformat() == full
    if not valid:
        raise ValueError("Invalid precision, value or range")
    return precision, value, start, end


def read_annotations(path: Path, articles: dict) -> tuple[Mentions, list[str]]:
    """Require explicit review, including articles with no temporal expressions."""
    gold = {key: set() for key in articles}
    statuses = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != FIELDS:
            raise ValueError(f"Expected CSV columns {FIELDS}")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"Wrong column count at line {reader.line_num}")
            row = {k: v.strip() for k, v in row.items()}
            key, status = row["article_id"], row["status"]
            if key not in articles or status not in ("pending", "none", "done"):
                raise ValueError(f"Invalid NEWID or status at line {reader.line_num}")
            if key in statuses and (status != "done" or statuses[key] != "done"):
                raise ValueError(f"Conflicting review rows for NEWID {key}")
            statuses[key] = status
            if status != "done":
                if any(row[k] for k in FIELDS[2:7]):
                    raise ValueError(
                        f"Expected blank expression fields for NEWID {key}"
                    )
                continue
            text = surface(row["expression"])
            if not text or not any(
                text in surface(articles[key][k] or "") for k in ("title", "content")
            ):
                raise ValueError(f"Check expression against NEWID {key}")
            try:
                gold[key].add((text, expected(row)))
            except ValueError as exc:
                raise ValueError(f"NEWID {key}, line {reader.line_num}: {exc}") from exc
    pending = [key for key in articles if statuses.get(key, "pending") == "pending"]
    return gold, pending


def evaluate_temporal(gold: Mentions, predictions: dict) -> tuple[dict, list]:
    """Match identical records first, then pair remaining same-text records once."""
    counts = Counter()
    errors = []
    for key, annotations in gold.items():
        predicted = set()
        for item in predictions[key]["temporal_expressions"]:
            norm = tuple(
                item[k] or ""
                for k in ("precision", "value", "range_start", "range_end")
            )
            if not item["resolved"]:
                norm = ("unknown", "", "", "")
            predicted.add((surface(item["text"]), norm))

        remaining = defaultdict(list)
        for text, norm in sorted(predicted - annotations):
            remaining[text].append(norm)
        # No offsets are indexed. Prefer exact normalizations for repeated surfaces.
        for text, norm in sorted(annotations):
            known = norm[0] != "unknown"
            counts["normalizable"] += known
            if (text, norm) in predicted:
                actual = norm
            elif remaining[text]:
                actual = remaining[text].pop(0)
            else:
                counts["missed"] += 1
                errors.append((key, "missed", text, norm, None))
                continue
            counts["detected"] += 1
            if not known:
                counts["unknown matched"] += 1
            elif actual == norm:
                counts["correct"] += 1
            else:
                counts["incorrect"] += 1
                errors.append((key, "incorrect", text, norm, actual))
        for text, norms in remaining.items():
            for norm in norms:
                counts["false"] += 1
                errors.append((key, "false", text, None, norm))

    tp, fp, fn = counts["detected"], counts["false"], counts["missed"]
    correct = counts["correct"]

    def ratio(n, d):
        return n / d if d else None

    return {
        "Detected": tp,
        "Missed": fn,
        "False detections": fp,
        "Correct": correct,
        "Incorrect": counts["incorrect"],
        "Matched unknown": counts["unknown matched"],
        "Normalizable references": counts["normalizable"],
        "Precision": ratio(tp, tp + fp),
        "Recall": ratio(tp, tp + fn),
        "F1": ratio(2 * tp, 2 * tp + fp + fn),
        "Matched accuracy": ratio(correct, correct + counts["incorrect"]),
        "End-to-end accuracy": ratio(correct, counts["normalizable"]),
    }, errors


def review_results(es: Elasticsearch, path: Path, articles: dict):
    """Read predictions only when the entire fixed sample is explicitly reviewed."""
    if set(articles) != set(ARTICLE_IDS):
        raise ValueError("Expected all 50 sampled articles")
    gold, pending = read_annotations(path, articles)
    if pending:
        return pending, None
    return [], evaluate_temporal(gold, fetch(es, ["temporal_expressions"]))
