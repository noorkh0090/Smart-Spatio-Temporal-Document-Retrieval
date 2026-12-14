from unittest.mock import Mock

import pytest

from src import query_processing
from src.search import lexical_search, semantic_search


def test_empty_and_unresolved(monkeypatch):
    encoder = Mock()
    monkeypatch.setattr(query_processing, "encode_query", encoder)
    monkeypatch.setattr(query_processing, "extract_temporal_expressions", lambda *_: [])
    monkeypatch.setattr(query_processing, "extract_georeferences", lambda _: [])
    blank = query_processing.process_query(("  ", None, ""))
    unknown = query_processing.process_query((None, "unspecified", "Nowhere"))
    assert blank["temporal_expression"] is blank["georeference"] is None
    assert unknown["temporal_expression"] == "unspecified"
    assert unknown["georeference"] == "Nowhere"
    assert unknown["temporal_expressions"] == unknown["georeferences"] == []
    assert unknown["embedding"] is None
    assert lexical_search(None, blank) == semantic_search(None, blank) == []
    encoder.assert_not_called()


def test_search_requests():
    es = Mock()
    es.search.return_value = {"hits": {"hits": []}}
    q = {"text": "coffee", "embedding": [0.1]}
    for method in (lexical_search, semantic_search):
        with pytest.raises(ValueError):
            method(es, q, limit=0)
        assert method(es, q, limit=3) == []
        request = es.search.call_args.kwargs
        assert request["sort"] == [{"_score": "desc"}, {"id": "asc"}]
        assert request["size"] == 3 and request["source"] == ["title"]
    assert es.search.call_args_list[0].kwargs["query"]["multi_match"]["fields"] == [
        "title^3",
        "content",
    ]
    scoring = request["query"]["script_score"]
    assert scoring["query"] == {"exists": {"field": "content_vector"}}
    assert scoring["script"]["params"]["q"] == q["embedding"]
