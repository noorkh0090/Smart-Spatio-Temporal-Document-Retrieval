from unittest.mock import Mock

import pytest

from src.query_processing import process_query
from src.search import DEFAULT_WEIGHTS, hybrid_search


def test_empty_and_unresolved():
    query = process_query(("", "", ""))
    assert hybrid_search(None, query) == []
    query.update(georeference="Unknown place")
    with pytest.raises(ValueError, match="resolved"):
        hybrid_search(None, query)
    query.update(
        georeference=None,
        temporal_expression="yesterday",
        temporal_expressions=[{"resolved": False}],
    )
    with pytest.raises(ValueError, match="resolved"):
        hybrid_search(None, query)


@pytest.mark.parametrize(
    "options",
    [
        {"variant": "Z"},
        {"weights": {}},
        {"weights": dict.fromkeys(DEFAULT_WEIGHTS, 0)},
        {"weights": {**DEFAULT_WEIGHTS, "lexical": -1}},
        {"weights": {**DEFAULT_WEIGHTS, "spatial": float("nan")}},
        {"sigma_days": 0},
        {"sigma_km": float("inf")},
        {"sigma_days": -1},
    ],
)
def test_invalid_parameters(options):
    query = process_query(("", "", ""))
    query.update(text="trade", embedding=[1.0])
    with pytest.raises(ValueError):
        hybrid_search(None, query, **options)


def test_component_breakdown():
    es = Mock()
    es.search.return_value = {
        "hits": {
            "hits": [
                {
                    "_id": "2",
                    "_score": 0.4,
                    "_source": {"title": "test", "content": "x" * 300},
                    "matched_queries": {"semantic": 1.6},
                }
            ]
        }
    }
    q = process_query(("", "", ""))
    q.update(text="trade", embedding=[1.0])
    (hit,) = hybrid_search(es, q)
    assert hit["scores"] == {"lexical": 0, "semantic": 0.8}
    assert len(hit["excerpt"]) == 200
    request = es.search.call_args.kwargs
    assert "content_vector" not in request["source"]
    clauses = request["query"]["bool"]["should"]
    assert [c["function_score"]["weight"] for c in clauses] == [0.5, 0.25]
