"""Read-only article-level country evaluation for Reuters-21578."""

import random
from collections import Counter
from statistics import mean

import pycountry
from elasticsearch import Elasticsearch

from src.indexing import ALIASES

# Use present-day codes for renamed countries and reunified territories.
# Do not choose a successor for countries that split, such as the USSR.
LABELS = {
    **ALIASES,
    "east-germany": "DE",
    "west-germany": "DE",
    "yemen-arab-republic": "YE",
    "yemen-demo-republic": "YE",
    "brunei": "BN",
    "kampuchea": "KH",
    "swaziland": "SZ",
    "us-virgin-islands": "VI",
    "antigua": "AG",
}


def sample_articles(es: Elasticsearch, seed: int = 42) -> list[dict]:
    """Sample the validated contiguous NEWID range, independent of index order."""
    index = "reuters21578"
    if es.count(index=index)["count"] != 21578:
        raise ValueError("Expected the complete Reuters index")
    ids = [str(i) for i in random.Random(seed).sample(range(1, 21579), 500)]
    docs = es.mget(
        index=index, ids=ids, source_includes=["id", "places", "georeferences"]
    )["docs"]
    for newid, doc in zip(ids, docs, strict=True):
        if doc.get("_source", {}).get("id") != newid:
            raise ValueError(
                f"Missing or mismatched NEWID {newid}: {doc.get('error', '')}"
            )
    return [doc["_source"] for doc in docs]


def country_code(value: str) -> str | None:
    key = value.strip().lower()
    try:
        return pycountry.countries.lookup(
            LABELS.get(key, key.replace("-", " "))
        ).alpha_2
    except LookupError:
        return None


def country_sets(article: dict, excluded: Counter) -> tuple[set[str], set[str]]:
    """Count exclusions per occurrence but score each country once per article."""
    expected, predicted = set(), set()
    for label in article.get("places") or []:
        code = country_code(label or "")
        if code:
            expected.add(code)
        else:
            excluded[f"Unmapped PLACES: {label or '(blank)'}"] += 1

    # Never read the document geopoint, which may be derived from PLACES.
    for ref in article.get("georeferences") or []:
        if ref.get("source") not in ("title", "content"):
            excluded["Other source"] += 1
        elif not ref.get("resolved"):
            excluded["Unresolved mention"] += 1
        elif not ref.get("country"):
            excluded["Resolved without country"] += 1
        elif code := country_code(ref["country"]):
            predicted.add(code)
        else:
            excluded[f"Unmapped prediction: {ref['country']}"] += 1
    return expected, predicted


def scores(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    """Precision, recall and F1 with zero for undefined ratios."""
    precision = tp / (tp + fp) if tp + fp else 0
    recall = tp / (tp + fn) if tp + fn else 0
    f1 = 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else 0
    return precision, recall, f1


def evaluate(pairs: list[tuple[set[str], set[str]]]) -> dict:
    hits, extra, missed = Counter(), Counter(), Counter()
    per_article = []
    for expected, predicted in pairs:
        tp, fp, fn = expected & predicted, predicted - expected, expected - predicted
        hits.update(tp)
        extra.update(fp)
        missed.update(fn)
        per_article.append(scores(len(tp), len(fp), len(fn)))

    totals = hits.total(), extra.total(), missed.total()
    return {
        "counts": totals,
        "micro": scores(*totals),
        "macro": tuple(mean(column) for column in zip(*per_article)),
        "extra": extra,
        "missed": missed,
    }
