"""Read-only checks on the complete Reuters index."""

import pytest
from elasticsearch import Elasticsearch

from src.autocomplete import autocomplete


@pytest.fixture(scope="module")
def es():
    with Elasticsearch("http://127.0.0.1:9200") as client:
        assert client.count(index="reuters21578")["count"] == 21578
        yield client


@pytest.mark.parametrize("query", ["co", "  ", "", "zzzzzzzzzzzz"])
def test_no_suggestions(es, query):
    assert autocomplete(es, query) == []


@pytest.mark.parametrize("query", ["coc", "cocao"])
def test_cocoa(es, query):
    rows = autocomplete(es, query)
    assert len(rows) == len({row["title"] for row in rows}) == 10
    assert all(row["id"] and row["title"].strip() for row in rows)
    assert {"id": "1", "title": "BAHIA COCOA REVIEW"} in rows
    assert sum("COCOA" in row["title"] for row in rows) >= 2
    assert rows == autocomplete(es, f"  {query.upper()}  ")


@pytest.mark.parametrize("query", ["opec", "opec oil"])
def test_opec(es, query):
    rows = autocomplete(es, query)
    assert rows and len(rows) <= 10
    assert all(
        all(word in row["title"].upper() for word in query.upper().split())
        for row in rows
    )
    assert rows == autocomplete(es, query)


def test_exact_before_fuzzy(es):
    rows = autocomplete(es, "cocon")
    exact = ["COCON" in row["title"].upper() for row in rows]
    assert any(exact) and not all(exact)
    assert exact == sorted(exact, reverse=True)


def test_multiword_typo(es):
    rows = autocomplete(es, "Bahia cocao")
    assert rows[0]["title"] == "BAHIA COCOA REVIEW"


@pytest.mark.parametrize("query", ["telecommunicatio", "telecommunications"])
def test_long_prefix(es, query):
    rows = autocomplete(es, query)
    assert rows and all(query.upper() in row["title"].upper() for row in rows)
    assert autocomplete(es, "telecommunicatixxxxx") == []
