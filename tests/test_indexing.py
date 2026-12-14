from unittest.mock import MagicMock

import pytest

from src import indexing

EMPTY = {
    "id": "12793",
    "title": "",
    "content": "",
    "date": None,
    "dateline": "",
    "places": [],
    "temporal_expressions": [],
    "georeferences": [],
}


def test_priority_and_ties(monkeypatch):
    a = {"lat": 1, "lon": 2}
    b = {"lat": 3, "lon": 4}
    first = {"source": "content", "resolved": True, "location": a}
    second = dict(first, location=b)
    doc = dict(
        EMPTY,
        dateline="Town, May 2",
        places=["usa"],
        georeferences=[dict(second, source="title"), first, second],
    )
    result = {"resolved": True, "coordinate_basis": "city", "location": b}
    monkeypatch.setattr(indexing, "geocode_mentions", lambda *args, **kwargs: [result])
    assert indexing.select_geopoint(doc) == (b, "dateline_city")
    result["coordinate_basis"] = "admin_region"
    assert indexing.select_geopoint(doc) == (a, "body")
    doc["georeferences"].append(second)
    assert indexing.select_geopoint(doc) == (b, "body")
    doc["georeferences"] = [dict(first, resolved=False, location=None)]
    monkeypatch.setattr(
        indexing, "country_centroid", lambda label: a if label == "usa" else None
    )
    assert indexing.select_geopoint(doc) == (a, "country_centroid")
    doc["places"] = ["ussr", "usa"]
    assert indexing.select_geopoint(doc) == (None, "none")


def test_empty():
    doc = indexing.prepare_document(EMPTY, None)
    assert doc["date"] is None and doc["geopoint"] is None
    assert "content_vector" not in doc
    assert "geopoint" not in EMPTY


def test_dates_and_entities():
    day = {
        "precision": "day",
        "value": "1987-03-01",
        "resolved": True,
        "approximate": False,
    }
    values = [
        day,
        dict(day, value="1987-03-04"),
        dict(day, approximate=True),
        dict(day, precision="month", value="1987-02"),
        dict(day, precision="range", value=None),
        dict(day, resolved=False),
    ]
    article = dict(EMPTY, id="17192", temporal_expressions=values)
    doc = indexing.prepare_document(article, [1.0])
    assert doc["date"] == "1987-03-02T12:00:00"
    assert article["date"] is None and doc["temporal_expressions"] == values
    assert doc["content_vector"] == [1.0]
    article.update(id="15370", date="1987-04-09T00:00:00")
    assert indexing.prepare_document(article, None)["date"] == article["date"]


@pytest.mark.parametrize("name", ["*", "reuters21578-*", "other", "reuters21578,other"])
def test_unsafe_names(name):
    with pytest.raises(ValueError):
        indexing.index_articles(None, name, rebuild=True)


def test_unowned_index(monkeypatch):
    es = MagicMock()
    es.info.return_value = {"version": {"number": "8.15.5"}}
    monkeypatch.setattr(indexing, "_boundaries", dict)
    es.indices.get.return_value = {"reuters21578": {"mappings": {}}}
    with pytest.raises(ValueError):
        indexing.index_articles(es, rebuild=True)
    es.indices.delete.assert_not_called()


def test_failed_document(monkeypatch, caplog):
    es = MagicMock()
    es.info.return_value = {"version": {"number": "8.15.5"}}
    es.indices.exists.return_value = False
    es.count.return_value = {"count": 0}
    monkeypatch.setattr(indexing, "_boundaries", dict)
    monkeypatch.setattr(indexing, "iter_articles", lambda path: iter([EMPTY]))
    monkeypatch.setattr(indexing, "extract_articles_entities", iter)
    monkeypatch.setattr(indexing, "encode_articles", lambda *a, **kw: [None])
    failure = {"index": {"_id": "12793", "error": {"reason": "rejected field"}}}
    monkeypatch.setattr(indexing, "streaming_bulk", lambda *a, **kw: [(False, failure)])
    monkeypatch.setattr(indexing, "scan", lambda *a, **kw: [])
    with pytest.raises(RuntimeError, match="Integrity failure"):
        indexing.index_articles(es, "reuters21578-test", limit=1)
    assert "NEWID=12793" in caplog.text and "rejected field" in caplog.text
