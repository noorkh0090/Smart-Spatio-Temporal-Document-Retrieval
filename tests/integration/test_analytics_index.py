import json
from datetime import date, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from elasticsearch import Elasticsearch
from elasticsearch.helpers import bulk

from src.analytics import country_counts, daily_histogram, top_georeferences


def test_disposable_analytics():
    name = "reuters21578-analytics-" + uuid4().hex
    config = Path(__file__).resolve().parents[2] / "config/index_mapping.json"
    city = {
        "text": "A",
        "resolved": True,
        "location": [1, 2],
        "country": "US",
        "coordinate_basis": "city",
    }
    unknown = {"text": "B", "resolved": False}
    docs = [
        {
            "date": "1987-02-26T00:00:00",
            "places": ["usa"],
            "georeferences": [city, city, unknown, unknown],
        },
        {
            "date": "1987-10-20T23:59:59",
            "georeferences": [dict(city, location=[30, 40]), unknown],
        },
        {"date": "1987-02-25T23:59:59"},
        {"date": "1987-10-21T00:00:00"},
        {},
    ]
    with Elasticsearch("http://127.0.0.1:9200") as es:
        es.indices.create(index=name, **json.loads(config.read_text()))
        try:
            bulk(es, docs, index=name, refresh=True)
            a, b = top_georeferences(es, index=name)["places"]
            assert [a["name"], b["name"]] == ["A", "B"]
            assert a["mentions"] == b["mentions"] == 3
            assert a["articles"] == b["articles"] == 2
            assert a["point_mentions"] == 2 and a["location"] == {"lat": 2, "lon": 1}
            assert b["location"] is None and b["resolved"] == 0
            assert country_counts(es, index=name) == {
                "labels": {"usa": 1},
                "countries": {"US": {"all": 2, "direct": 0}},
            }
            rows = daily_histogram(es, index=name)
            assert [r["count"] for r in rows] == [1] + [0] * 235 + [1]
        finally:
            es.indices.delete(index=name)


def test_reuters_analytics():
    index = "reuters21578"
    with Elasticsearch("http://127.0.0.1:9200") as es:
        result = top_georeferences(es)
        rows = result["places"]
        assert len(rows) == 10 and result["mention_error"] == 0
        assert rows == sorted(rows, key=lambda r: (-r["mentions"], r["name"]))
        for row in rows:
            assert 0 < row["point_mentions"] <= row["resolved"] <= row["mentions"]
            assert row["point_error"] == 0 and row["location"]
            nested = {
                "nested": {
                    "path": "georeferences",
                    "query": {"term": {"georeferences.text": row["name"]}},
                }
            }
            assert row["articles"] == es.count(index=index, query=nested)["count"]
        assert rows[0]["mentions"] == 7114 and rows[0]["articles"] == 3277
        days = daily_histogram(es)
        assert days == daily_histogram(es, ("", "", ""))
        assert [d["date"] for d in days] == [
            (date(1987, 2, 26) + timedelta(days=i)).isoformat() for i in range(237)
        ]
        assert any(d["count"] == 0 for d in days)
        dated = {"exists": {"field": "date"}}
        assert (
            sum(d["count"] for d in days)
            == es.count(index=index, query=dated)["count"]
            == 21577
        )
        oil = {"multi_match": {"query": "crude oil", "fields": ["title^3", "content"]}}
        march = {
            "range": {
                "date": {"gte": "1987-03-01T00:00:00", "lt": "1987-04-01T00:00:00"}
            }
        }
        gulf = {"geo_distance": {"distance": "500km", "geopoint": [51, 27]}}
        for query, filters in [
            (("crude oil", "", ""), [oil]),
            (("", "March 1987", ""), [march]),
            (("", "", "Persian Gulf"), [gulf]),
            (("crude oil", "", "Persian Gulf"), [oil, gulf]),
            (("crude oil", "March 1987", "Persian Gulf"), [oil, march, gulf]),
        ]:
            count = es.count(
                index=index, query={"bool": {"filter": [dated, *filters]}}
            )["count"]
            assert sum(d["count"] for d in daily_histogram(es, query)) == count > 10
        assert sum(d["count"] for d in daily_histogram(es, ("", "", "Brazil"))) == 132
        with pytest.raises(ValueError):
            daily_histogram(es, ("", "", "Persian Gulf"), radius_km=0)
