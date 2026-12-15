import csv
from unittest.mock import Mock

import pytest

from src.temporal_evaluation import (
    ARTICLE_IDS,
    FIELDS,
    evaluate_temporal,
    fetch,
    read_annotations,
    review_results,
)


def prediction(text, precision="unknown", value=None, start=None, end=None):
    return {
        "text": text,
        "precision": precision,
        "value": value,
        "range_start": start,
        "range_end": end,
        "resolved": precision != "unknown",
        "approximate": False,
    }


def test_metrics_and_errors():
    gold = {
        "1": {
            ("last year", ("year", "1986", "", "")),
            ("week ended February 22", ("range", "", "1987-02-16", "1987-02-22")),
            ("later", ("unknown", "", "", "")),
            ("May", ("month", "1987-05", "", "")),
        },
        "2": set(),
    }
    year = prediction("last  year", "year", "1986")
    predictions = {
        "1": {
            "temporal_expressions": [
                year,
                year,
                prediction("later"),
                prediction(
                    "week ended February 22", "range", None, "1987-02-17", "1987-02-22"
                ),
                prediction("May 3", "day", "1987-05-03"),
            ]
        },
        "2": {"temporal_expressions": [year]},
    }
    summary, errors = evaluate_temporal(gold, predictions)
    assert summary == {
        "Detected": 3,
        "Missed": 1,
        "False detections": 2,
        "Correct": 1,
        "Incorrect": 1,
        "Matched unknown": 1,
        "Normalizable references": 3,
        "Precision": 3 / 5,
        "Recall": 3 / 4,
        "F1": 6 / 9,
        "Matched accuracy": 1 / 2,
        "End-to-end accuracy": 1 / 3,
    }
    assert sorted(e[1] for e in errors) == ["false", "false", "incorrect", "missed"]


def test_one_to_one_prefers_exact_and_unresolved_is_incorrect():
    gold = {
        "a": {
            ("May", ("month", "1986-05", "", "")),
            ("May", ("month", "1987-05", "", "")),
        }
    }
    items = [prediction("May", "month", "1987-05")]
    summary, _ = evaluate_temporal(gold, {"a": {"temporal_expressions": items}})
    assert summary["Correct"] == summary["Missed"] == 1
    items.append(prediction("May"))
    summary, _ = evaluate_temporal(gold, {"a": {"temporal_expressions": items}})
    assert summary["Incorrect"] == 1
    assert summary["Missed"] == 0


def test_blind_sample_and_completion_gate(tmp_path):
    assert len(set(ARTICLE_IDS)) == len(ARTICLE_IDS) == 50
    es = Mock()
    es.mget.return_value = {
        "docs": [
            {"_source": {"id": k, "date": None, "title": "", "content": ""}}
            for k in ARTICLE_IDS
        ]
    }
    articles = fetch(es, ["date", "title", "content"])
    assert es.mget.call_args.kwargs["source_includes"] == [
        "id",
        "date",
        "title",
        "content",
    ]
    path = tmp_path / "review.csv"
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(FIELDS)
        writer.writerows([k, "none", "", "", "", "", "", ""] for k in ARTICLE_IDS[:-2])
        writer.writerow([ARTICLE_IDS[-2], "pending", "", "", "", "", "", ""])
    assert review_results(es, path, articles) == (ARTICLE_IDS[-2:], None)
    assert es.mget.call_count == 1
    path.write_text(
        path.read_text().replace("pending", "none") + f"{ARTICLE_IDS[-1]},none,,,,,,\n"
    )
    es.mget.return_value = {
        "docs": [
            {"_source": {"id": k, "temporal_expressions": []}} for k in ARTICLE_IDS
        ]
    }
    pending, (summary, errors) = review_results(es, path, articles)
    assert not pending and not errors
    assert summary["F1"] is summary["End-to-end accuracy"] is None


@pytest.mark.parametrize(
    "row",
    [
        "1,done,today,1987-02-30,,,day,",
        "1,done,today,,,,day,",
        "1,done,today,,1987-02-26,1987-02-25,range,",
        "1,done,today,1987,,,unknown,",
        "1,none,today,,,,,",
        "1,done,missing,,,,unknown,",
        "2,none,,,,,,",
        "1,none,,,,,,\n1,done,today,,,,unknown,",
    ],
)
def test_invalid_rows(tmp_path, row):
    path = tmp_path / "review.csv"
    path.write_text(",".join(FIELDS) + "\n" + row)
    with pytest.raises(ValueError):
        read_annotations(path, {"1": {"title": "today", "content": ""}})


def test_repeated_annotation_and_range(tmp_path):
    path = tmp_path / "review.csv"
    row = "1,done,last week,,1987-02-16,1987-02-22,range,\n"
    path.write_text(",".join(FIELDS) + "\n" + row * 2)
    gold, pending = read_annotations(
        path, {"1": {"title": "last week", "content": "last week"}}
    )
    assert not pending
    assert gold["1"] == {("last week", ("range", "", "1987-02-16", "1987-02-22"))}
