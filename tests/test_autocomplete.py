from unittest.mock import Mock

import pytest

from src.autocomplete import autocomplete


@pytest.mark.parametrize("query", ["", "   ", "\n\t", "c", " co  "])
def test_short_input_never_searches(query):
    es = Mock()
    assert autocomplete(es, query) == []
    es.search.assert_not_called()


def test_exact_then_fuzzy_with_duplicate_and_missing_titles():
    es = Mock()
    exact = {"_id": "31", "_source": {"title": "BANK RATES"}}
    fuzzy = {"_id": "2", "_source": {"title": "BUN RATES"}}
    es.search.side_effect = [
        {"hits": {"hits": [exact]}},
        {
            "hits": {
                "hits": [
                    fuzzy,
                    exact,
                    {"_id": "32", "_source": exact["_source"]},
                    {"_source": {}},
                    {"_source": {"title": "  "}},
                ]
            }
        },
    ]
    assert autocomplete(es, "  ban ", index="sample") == [
        {"id": "31", "title": "BANK RATES"},
        {"id": "2", "title": "BUN RATES"},
    ]
    for call, fuzziness in zip(es.search.call_args_list, [0, "AUTO"], strict=True):
        args = call.kwargs
        assert args["index"] == "sample"
        assert args["source"] == ["title"]
        match = args["query"]["bool"]["must"]["match"]["title.autocomplete"]
        assert match == {"query": "ban", "operator": "and", "fuzziness": fuzziness}


def test_full_page_needs_no_fuzzy_search():
    es = Mock()
    hits = [{"_id": str(i), "_source": {"title": f"BANK {i}"}} for i in range(10)]
    es.search.return_value = {"hits": {"hits": hits}}
    assert len(autocomplete(es, "bank")) == 10
    es.search.assert_called_once()
