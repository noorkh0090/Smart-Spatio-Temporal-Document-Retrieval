"""Task 6 held-out retrieval, blind pooling and graded evaluation."""

import csv
import json
from hashlib import sha256
from math import log2
from pathlib import Path
from statistics import mean

from src.calibration import PROFILES, read_review

QUERIES = {
    "Q1": ("cocoa harvest", "February 1987", "Brazil"),
    "Q2": ("oil prices OPEC", "last week of March 1987", "Persian Gulf"),
    "Q3": ("interest rates", "", "Tokyo"),
    "Q4": ("grain exports", "April 1987", ""),
    "Q5": ("", "15 June 1987", "London"),
    "Q6": ("trade deficit", "March 1987", "United States"),
    "Q7": ("copper prices", "April 1987", "Chile"),
    "Q8": ("wheat crop", "June 1987", "Canada"),
    "Q9": ("stock market crash", "19 October 1987", "New York"),
    "Q10": ("currency intervention", "March 1987", "London"),
    "Q11": ("sugar production", "", "Australia"),
    "Q12": ("shipping strike", "April 1987", ""),
    "Q13": ("foreign debt", "March 1987", "Mexico"),
    "Q14": ("airline takeover", "", ""),
    "Q15": ("rubber exports", "", "Malaysia"),
}
VARIANTS = "ABCD"
Runs = dict[str, dict[str, list[str]]]
Pair = tuple[str, str]


def approved_settings(folder: Path) -> dict | None:
    """Accept explicit approval of bonus from training evidence or a fully graded review."""
    freeze = folder / "ranking_freeze.json"
    if not freeze.exists():
        return None
    record = json.loads(freeze.read_text(encoding="utf-8"))
    if record.get("approved") is not True or not record.get("approved_by", "").strip():
        return None
    profile = record.get("profile")
    options = record.get("settings")
    if profile not in PROFILES or options != {**PROFILES[profile], "reward_all": True}:
        raise ValueError("Frozen settings must match the reviewed profile")
    if record.get("basis") == "phase-08-and-11-c" and profile == "bonus":
        return options

    sheet = folder / "calibration_review.csv"
    with sheet.open(encoding="utf-8-sig", newline="") as stream:
        pairs = {(r["query_id"], r["article_id"]) for r in csv.DictReader(stream)}
    # Bind approval to the Phase 11-C candidates, independent of CSV row order.
    keys = "\n".join(f"{q},{a}" for q, a in sorted(pairs))
    if (
        sha256(keys.encode()).hexdigest()
        != "e3b7c7e5226d9f8438edf4f32c7b349084c95d7cdb38931b7491dbbfef206940"
    ):
        raise ValueError("Calibration pool differs from Phase 11-C")
    return options if len(read_review(sheet, pairs)) == 29 else None


def _retrieve(es, options: dict) -> tuple[Runs, dict]:
    from src.query_processing import process_query
    from src.search import hybrid_search

    runs, evidence = {}, {}
    for qid, parts in QUERIES.items():
        query = process_query(parts)
        runs[qid] = {}
        evidence[qid] = {
            "temporal": query["temporal_expressions"],
            "spatial": query["georeferences"],
            "hits": {},
        }
        for variant in VARIANTS:
            hits = hybrid_search(es, query, limit=20, variant=variant, **options)
            runs[qid][variant] = [hit["id"] for hit in hits]
            evidence[qid]["hits"][variant] = {
                hit["id"]: {"score": hit["score"], "signals": hit["scores"]}
                for hit in hits
            }
    return runs, evidence


def held_out_runs(es, root: Path) -> Runs | None:
    """Keep exact rank order private and reuse the original run for judging."""
    options = approved_settings(root / "evaluation")
    if options is None:
        return None
    path = root / "data" / "retrieval_runs.json"
    protocol = {
        "queries": {q: list(t) for q, t in QUERIES.items()},
        "settings": options,
    }
    cached = path.exists()
    if cached:
        saved = json.loads(path.read_text(encoding="utf-8"))
        if saved["protocol"] != protocol:
            raise ValueError("Queries or settings changed since the first run")
        runs = saved["runs"]
    else:
        runs, evidence = _retrieve(es, options)
    if runs.keys() != QUERIES.keys() or any(
        set(r) != set(VARIANTS) for r in runs.values()
    ):
        raise ValueError("Incomplete retrieval run")
    for q, rankings in runs.items():
        for variant, ids in rankings.items():
            if len(ids) > 20 or len(set(ids)) != len(ids):
                raise ValueError(f"Invalid top twenty for {q} {variant}")
            if not QUERIES[q][0] and variant in "AB" and ids:
                raise ValueError("Textless query must have empty A and B rankings")
    # Reject even an order-only change on a different installation.
    checksum = root / "evaluation" / "retrieval_rankings.sha256"
    if checksum.exists():
        ordered = json.dumps(runs, sort_keys=True, separators=(",", ":"))
        if sha256(ordered.encode()).hexdigest() != checksum.read_text().strip():
            raise ValueError("Rankings differ from the recorded Phase 11-D run")
    if cached:
        return runs
    path.parent.mkdir(exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(
            {"protocol": protocol, "runs": runs, "evidence": evidence}, stream, indent=2
        )
    return runs


def pool(runs: Runs) -> list[Pair]:
    """Union the top twenties within each query, ordered independently of rank."""
    pairs = []
    for q, rankings in runs.items():
        ids = {key for v in VARIANTS for key in rankings[v][:20]}
        pairs.extend((q, key) for key in sorted(ids, key=int))
    return pairs


def judgments(path: Path, pairs: list[Pair]) -> dict[Pair, int]:
    """Populate a header-only template once. Never rewrite human rows."""
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != ["query_id", "article_id", "grade", "notes"]:
            raise ValueError("Unexpected judgment columns")
        rows = list(reader)
    if not rows:
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(reader.fieldnames)
            writer.writerows((q, key, "", "") for q, key in pairs)
        return {}
    remaining = set(pairs)
    grades = {}
    for row in rows:
        pair = row["query_id"], row["article_id"]
        if pair not in remaining or None in row or None in row.values():
            raise ValueError(f"Duplicate, stale or malformed judgment {pair}")
        remaining.remove(pair)
        grade = row["grade"].strip()
        if grade not in {"", "0", "1", "2"}:
            raise ValueError(f"Invalid grade for {pair}")
        if grade:
            grades[pair] = int(grade)
    if remaining:
        raise ValueError("Missing judgment rows. Check the saved pool.")
    return grades


def write_reader(es, path: Path, pairs: list[Pair]) -> None:
    """Write only article evidence and query identity to the blind review file."""
    ids = sorted({key for _, key in pairs}, key=int)
    articles = {}
    if ids:
        docs = es.mget(
            index="reuters21578",
            ids=ids,
            source_includes=["date", "dateline", "title", "content"],
        )["docs"]
        for key, doc in zip(ids, docs, strict=True):
            if doc.get("_id") != key or "_source" not in doc:
                raise ValueError(f"Missing NEWID {key}")
            articles[key] = doc["_source"]
    with path.open("w", encoding="utf-8") as out:
        for q, key in pairs:
            a = articles[key]
            print(q, *QUERIES[q], sep=" | ", file=out)
            print(
                "NEWID",
                key,
                a["date"] or "[undated]",
                a["dateline"] or "[no dateline]",
                file=out,
            )
            print(
                a["title"] or "[no title]",
                a["content"] or "[no body]",
                "",
                sep="\n",
                file=out,
            )


def metrics(ranking: list[str], grades: dict[str, int]) -> tuple[float, float, float]:
    """P@10, pooled AP through rank 20 and graded nDCG@10."""
    values = [grades[key] for key in ranking[:20]]
    relevant = sum(g >= 1 for g in grades.values())
    hits = 0
    total = 0.0
    for rank, grade in enumerate(values, 1):
        if grade >= 1:
            hits += 1
            total += hits / rank

    def dcg(items):
        return sum((2**g - 1) / log2(i + 1) for i, g in enumerate(items[:10], 1))

    ideal = dcg(sorted(grades.values(), reverse=True))
    return (
        sum(g >= 1 for g in values[:10]) / 10,
        total / relevant if relevant else 0.0,
        dcg(values) / ideal if ideal else 0.0,
    )


def evaluate(runs: Runs, grades: dict[Pair, int]) -> dict:
    if set(grades) != set(pool(runs)):
        raise ValueError("Complete every pooled judgment before scoring")
    results = {}
    for q, rankings in runs.items():
        labels = {key: grade for (qid, key), grade in grades.items() if qid == q}
        results[q] = {v: metrics(rankings[v], labels) for v in VARIANTS}
    return results


def averages(results: dict, comparable: bool = False) -> dict:
    selected = [row for q, row in results.items() if not comparable or QUERIES[q][0]]
    return {
        v: tuple(mean(col) for col in zip(*(row[v] for row in selected)))
        for v in VARIANTS
    }
