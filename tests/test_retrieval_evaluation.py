import csv
import json
from math import log2
from pathlib import Path
from unittest.mock import Mock

import pytest

from src import retrieval_evaluation as ev
from src.calibration import PROFILES, TRAINING


def test_separate_queries():
    assert len(set(ev.QUERIES.values())) == len(ev.QUERIES) == 15
    assert set(ev.QUERIES.values()).isdisjoint(TRAINING.values())
    assert [q for q, parts in ev.QUERIES.items() if not parts[0]] == ["Q5"]


def test_gate_and_snapshot(tmp_path, monkeypatch):
    folder = tmp_path / "evaluation"
    folder.mkdir()
    sheet = folder / "calibration_review.csv"
    source = Path(__file__).resolve().parents[1] / "evaluation" / sheet.name
    with source.open(encoding="utf-8-sig", newline="") as f:
        header, *rows = csv.reader(f)

    def fixture(grade):
        with sheet.open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(header)
            writer.writerows([q, a, grade, grade, grade, ""] for q, a, *_ in rows)

    fake = {q: {v: [] for v in ev.VARIANTS} for q in ev.QUERIES}
    retrieve = Mock(return_value=(fake, {}))
    monkeypatch.setattr(ev, "_retrieve", retrieve)
    freeze = folder / "ranking_freeze.json"
    record = {
        "approved": True,
        "approved_by": "test fixture",
        "profile": "bonus",
        "settings": {**PROFILES["bonus"], "reward_all": True},
    }
    fixture("")
    freeze.write_text(json.dumps(record))
    assert ev.held_out_runs(None, tmp_path) is None
    evidence = {**record, "basis": "phase-08-and-11-c"}
    freeze.write_text(json.dumps(evidence))
    assert ev.approved_settings(folder) == record["settings"]
    for change in ({"approved": False}, {"approved_by": ""}, {"basis": "unknown"}):
        freeze.write_text(json.dumps({**evidence, **change}))
        assert ev.approved_settings(folder) is None
    freeze.write_text(
        json.dumps(
            {
                **evidence,
                "profile": "wide",
                "settings": {**PROFILES["wide"], "reward_all": True},
            }
        )
    )
    assert ev.approved_settings(folder) is None
    freeze.write_text(
        json.dumps(
            {**evidence, "settings": {**record["settings"], "reward_all": False}}
        )
    )
    with pytest.raises(ValueError, match="settings"):
        ev.approved_settings(folder)
    fixture("0")
    freeze.unlink()
    assert ev.held_out_runs(None, tmp_path) is None
    freeze.write_text(json.dumps({**record, "approved": False}))
    assert ev.held_out_runs(None, tmp_path) is None
    freeze.write_text(json.dumps({**record, "profile": "wide"}))
    with pytest.raises(ValueError, match="settings"):
        ev.held_out_runs(None, tmp_path)
    retrieve.assert_not_called()
    freeze.write_text(json.dumps(record))
    assert ev.held_out_runs(None, tmp_path) == fake
    assert ev.held_out_runs(None, tmp_path) == fake
    retrieve.assert_called_once_with(None, record["settings"])
    checksum = folder / "retrieval_rankings.sha256"
    checksum.write_text("different")
    with pytest.raises(ValueError, match="Rankings differ"):
        ev.held_out_runs(None, tmp_path)
    record.update(profile="wide", settings={**PROFILES["wide"], "reward_all": True})
    freeze.write_text(json.dumps(record))
    with pytest.raises(ValueError, match="changed"):
        ev.held_out_runs(None, tmp_path)


def test_synthetic_retrieval_calls(monkeypatch):
    from src import query_processing, search

    monkeypatch.setattr(ev, "QUERIES", {"example": ("sample", "", "")})
    process = Mock(
        return_value={"text": "sample", "temporal_expressions": [], "georeferences": []}
    )
    hybrid = Mock(
        return_value=[
            {"id": key, "score": 0.2, "scores": {"lexical": 0.2}} for key in ("9", "2")
        ]
    )
    monkeypatch.setattr(query_processing, "process_query", process)
    monkeypatch.setattr(search, "hybrid_search", hybrid)
    options = {**PROFILES["text"], "reward_all": True}
    runs, evidence = ev._retrieve(None, options)
    assert evidence["example"]["hits"]["D"]["9"]["signals"] == {"lexical": 0.2}
    process.assert_called_once_with(("sample", "", ""))
    assert len(hybrid.call_args_list) == 4
    for variant, call in zip("ABCD", hybrid.call_args_list):
        assert call.kwargs == {"limit": 20, "variant": variant, **options}
        assert runs["example"][variant] == ["9", "2"]


def test_pool_blind_reader_and_preserved_grades(tmp_path):
    ranks = {"A": ["9", "2"], "B": ["2"], "C": [], "D": ["9"]}
    pairs = ev.pool({"Q1": ranks, "Q2": ranks})
    assert pairs == [("Q1", "2"), ("Q1", "9"), ("Q2", "2"), ("Q2", "9")]
    es = Mock()
    article = {
        "date": "1987-01-01",
        "dateline": "CITY",
        "title": "Title",
        "content": "x" * 400,
        "score": 0.234,
    }
    es.mget.return_value = {
        "docs": [{"_id": i, "_source": article} for i in ("2", "9")]
    }
    path = tmp_path / "reader.txt"
    ev.write_reader(es, path, pairs)
    text = path.read_text()
    assert text.count("x" * 400) == 4 and "0.234" not in text
    assert "1987-01-01 CITY" in text and "NEWID 2" in text
    path = tmp_path / "grades.csv"
    path.write_text("query_id,article_id,grade,notes\n")
    assert ev.judgments(path, pairs) == {}
    data = path.read_text().replace("Q1,2,,", 'Q1,2,0,"a, note"')
    path.write_text(data)
    assert ev.judgments(path, pairs) == {("Q1", "2"): 0}
    assert path.read_text() == data
    for bad in (
        data + "Q1,2,1,\n",
        data.replace(",0,", ",3,"),
        data.replace("Q2,9,,", ""),
    ):
        path.write_text(bad)
        with pytest.raises(ValueError):
            ev.judgments(path, pairs)


def test_known_metrics():
    # Two hits at ranks 1 and 3. A third relevant item occurs only in the pool.
    labels = {"a": 1, "b": 0, "c": 2, "d": 2}
    ideal = 3 + 3 / log2(3) + 1 / 2
    assert ev.metrics(["a", "b", "c"], labels) == pytest.approx(
        (0.2, (1 + 2 / 3) / 3, (1 + 3 / 2) / ideal)
    )
    assert ev.metrics([], labels) == (0, 0, 0)
    assert ev.metrics(["b"], {"b": 0}) == (0, 0, 0)
    assert ev.metrics([], {}) == (0, 0, 0)


def test_cutoffs():
    ranking = [str(i) for i in range(1, 22)]
    labels = {key: 2 if key in {"11", "20", "21"} else 0 for key in ranking}
    assert ev.metrics(ranking, labels) == pytest.approx((0, (1 / 11 + 2 / 20) / 3, 0))


def test_pending_and_comparable_queries():
    runs = {
        "Q1": {v: ["1"] for v in "ABCD"},
        "Q5": {"A": [], "B": [], "C": ["2"], "D": ["2"]},
    }
    with pytest.raises(ValueError, match="Complete"):
        ev.evaluate(runs, {("Q1", "1"): 2})
    results = ev.evaluate(runs, {("Q1", "1"): 2, ("Q5", "2"): 1})
    assert ev.averages(results)["A"] == (0.05, 0.5, 0.5)
    assert ev.averages(results)["D"] == (0.1, 1, 1)
    assert ev.averages(results, comparable=True)["A"] == (0.1, 1, 1)
