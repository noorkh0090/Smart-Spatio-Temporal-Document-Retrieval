"""Stream and validate Reuters articles from the repository root."""

import argparse
import json
import sys
from contextlib import nullcontext
from datetime import datetime
from itertools import islice
from pathlib import Path

from src.parser import ParseStats, iter_articles

REFERENCE = {
    "Files": 22,
    "Raw blocks": 21578,
    "Articles": 21578,
    "Unique IDs": 21578,
    "TITLE": 20841,
    "BODY": 19043,
    "DATELINE": 19043,
    "PLACES": 18798,
    "TOPICS": 11367,
    "AUTHOR": 875,
    "BRIEF": 1798,
    "UNPROC": 737,
}
FAILURES = (
    "Duplicate IDs",
    "Missing IDs",
    "Malformed records",
    "Parsing errors",
    "Schema errors",
    "Missing dates",
)
DETAILS = (
    "Missing TITLE",
    "Empty TITLE",
    "Missing BODY",
    "Empty BODY",
    "Missing DATELINE",
    "Empty DATELINE",
    "Missing AUTHOR",
    "Empty AUTHOR",
    "Parsed authors",
    "Invalid dates",
    "Known invalid dates",
    "Uncertain dates",
    "Recovered UNPROC",
    "Empty final content",
)


def valid_article(article: dict) -> bool:
    strings = ("id", "title", "content", "dateline")
    if set(article) != {*strings, "places", "topics", "authors", "date"}:
        return False
    if not all(isinstance(article[k], str) for k in strings):
        return False
    for key in ("places", "topics"):
        if not isinstance(article[key], list) or not all(
            isinstance(v, str) for v in article[key]
        ):
            return False
    if not isinstance(article["authors"], list):
        return False
    for person in article["authors"]:
        if not isinstance(person, dict) or set(person) != {
            "first_name",
            "last_name",
            "email",
        }:
            return False
        if person["email"] is not None or not all(
            isinstance(person[k], str) for k in ("first_name", "last_name")
        ):
            return False
    date = article["date"]
    if date is None:
        return True
    try:
        return len(date) == 19 and datetime.fromisoformat(date).isoformat() == date
    except (TypeError, ValueError):
        return False


def report(stats: ParseStats, limited: bool) -> bool:
    counts = stats.counts
    print(
        "Limited run (no corpus comparison)"
        if limited
        else "Full Reuters-21578 validation"
    )
    print(f"{'Metric':24} {'Observed':>9} {'Reference':>10}")
    ok = counts["Articles"] == counts["Raw blocks"] and counts["Articles"] > 0
    for key, expected in REFERENCE.items():
        mismatch = not limited and counts[key] != expected
        print(
            f"{key:24} {counts[key]:9} {'-' if limited else expected:>10}",
            "MISMATCH" if mismatch else "",
        )
        if mismatch:
            ok = False
    if not limited and stats.ids != {
        str(i) for i in range(1, REFERENCE["Articles"] + 1)
    }:
        print("NEWID range mismatch (expected 1 through 21578)")
        ok = False
    for key in DETAILS + FAILURES:
        print(f"{key:24} {counts[key]:9}")
    return (
        ok
        and not any(counts[k] for k in FAILURES)
        and counts["Invalid dates"] == counts["Known invalid dates"]
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("data-project-IR"))
    parser.add_argument("--limit", type=int, help="Check only the first N articles")
    parser.add_argument("--sample", type=int, default=0, help="Print N examples")
    parser.add_argument("--output", type=Path, help="New UTF-8 JSONL file")
    args = parser.parse_args(argv)
    if (args.limit is not None and args.limit < 1) or args.sample < 0:
        parser.error("--limit must be positive and --sample nonnegative")
    stats = ParseStats()
    try:
        if args.output:
            if args.output.suffix.lower() == ".sgm":
                parser.error("Cannot export to an SGML file")
            args.output.parent.mkdir(parents=True, exist_ok=True)
        with (
            args.output.open("x", encoding="utf-8") if args.output else nullcontext()
        ) as output:
            stream = iter_articles(args.data_dir, stats=stats)
            for i, article in enumerate(islice(stream, args.limit)):
                if not valid_article(article):
                    stats.counts["Schema errors"] += 1
                    print("Invalid schema at block", i + 1, file=sys.stderr)
                if i < args.sample:
                    print(json.dumps(article))
                if output:
                    output.write(json.dumps(article, ensure_ascii=False) + "\n")
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        report(stats, args.limit is not None)
        return 1
    success = report(stats, args.limit is not None)
    print("Validation passed" if success else "Validation FAILED")
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
