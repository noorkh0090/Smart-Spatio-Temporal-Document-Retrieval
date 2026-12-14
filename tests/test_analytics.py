from unittest.mock import Mock

import pytest

from src.analytics import daily_histogram, top_georeferences


@pytest.mark.parametrize("limit", [0, -1, 2.5, True, 1001])
def test_invalid_limit(limit):
    with pytest.raises(ValueError):
        top_georeferences(None, limit)


@pytest.mark.parametrize("query", [("", "nonsense", ""), ("", "", "nonsense")])
def test_unresolved(monkeypatch, query):
    monkeypatch.setattr(
        "src.analytics.process_query",
        lambda q: {
            "temporal_expression": q[1],
            "georeference": q[2],
            "temporal_expressions": [],
            "georeferences": [],
        },
    )
    with pytest.raises(ValueError, match="resolved"):
        daily_histogram(None, query)


def test_no_embedding_and_no_partial_result(monkeypatch):
    def normalize(q):
        assert q == ("", "", "")
        return {"temporal_expression": None, "georeference": None}

    monkeypatch.setattr("src.analytics.process_query", normalize)
    es = Mock()
    es.search.return_value = {"timed_out": True}
    with pytest.raises(TimeoutError):
        daily_histogram(es, ("oil", "", ""))
    assert es.search.call_args.kwargs["size"] == 0
