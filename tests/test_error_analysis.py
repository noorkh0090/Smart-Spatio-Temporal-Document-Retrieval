import pytest

from src.error_analysis import compare, contributions, failure_candidates


def test_comparison_requires_grades_and_excludes_textless_query():
    lists = {"A": ["1", "2"], "B": [], "C": [], "D": ["2", "1"]}
    runs = {q: lists for q in ("Q1", "Q2", "Q3")}
    runs["Q5"] = {"A": [], "B": [], "C": ["1"], "D": ["1"]}
    labels = {("Q5", "1"): 2}
    with pytest.raises(ValueError, match="Complete"):
        failure_candidates(runs, labels)
    for q, grades in [("Q1", (0, 2)), ("Q2", (1, 0)), ("Q3", (0, 0))]:
        labels.update({(q, "1"): grades[0], (q, "2"): grades[1]})
    results, changes = compare(runs, labels)
    assert "Q5" in results and "Q5" not in changes
    assert changes["Q1"][1] == 0.5 and changes["Q2"][1] == -0.5
    assert changes["Q3"] == (0, 0, 0)
    # A zero-gain pool cannot prove that a better alternative was available.
    assert failure_candidates(runs, labels) == [("Q2", "2", "1")]


def test_only_three_distinct_supported_cases():
    runs = {
        q: {"A": ["1"], "B": ["3"], "C": [], "D": ["2"]}
        for q in ("Q1", "Q2", "Q3", "Q4")
    }
    grades = {
        (q, key): grade for q in runs for key, grade in [("1", 1), ("2", 0), ("3", 2)]
    }
    assert failure_candidates(runs, grades) == [
        (q, "2", "3") for q in ("Q1", "Q2", "Q3")
    ]


def test_contributions_use_only_active_weights():
    hit = {"signals": {"lexical": 0.7, "semantic": 0.5}}
    weights = {"lexical": 0.35, "semantic": 0.35, "temporal": 0.15, "spatial": 0.15}
    assert contributions(hit, weights) == pytest.approx(
        {"lexical": 0.35, "semantic": 0.25}
    )
