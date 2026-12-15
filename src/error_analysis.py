"""Post-judgment comparisons using the original Task 6 rankings."""

from src.retrieval_evaluation import QUERIES, Pair, Runs, evaluate


def compare(runs: Runs, grades: dict[Pair, int]) -> tuple[dict, dict]:
    """Return A and D metrics and signed D minus A changes on comparable queries."""
    results = evaluate(runs, grades)
    changes = {}
    for qid, scores in results.items():
        if QUERIES[qid][0]:  # A has no signal for the textless query.
            changes[qid] = tuple(
                round(d - a, 12) for a, d in zip(scores["A"], scores["D"])
            )
    return results, changes


def failure_candidates(
    runs: Runs, grades: dict[Pair, int]
) -> list[tuple[str, str, str]]:
    """Find up to three D top-ten errors with a judged, higher-grade alternative."""
    results, changes = compare(runs, grades)
    # Start with the worst D nDCG. A low score alone is insufficient evidence.
    cases = []
    for qid in sorted(changes, key=lambda q: results[q]["D"][2]):
        ranking = runs[qid]["D"]
        relevant = [key for (q, key), g in grades.items() if q == qid and g > 0]
        if not relevant:
            continue
        for rank, key in enumerate(ranking[:10]):
            if grades[qid, key] != 0:
                continue
            lower = [k for k in relevant if k not in ranking[:rank]]
            if lower:
                # Prefer a full match and then a document with saved D signals.
                better = max(
                    lower, key=lambda k: (grades[qid, k], k in ranking, -int(k))
                )
                cases.append((qid, key, better))
                break
        if len(cases) == 3:
            break
    return cases


def contributions(hit: dict, weights: dict) -> dict[str, float]:
    """Use the same active-signal weight normalization as hybrid_search."""
    signals = hit["signals"]
    total = sum(weights[k] for k in signals)
    return {k: score * weights[k] / total for k, score in signals.items()}
