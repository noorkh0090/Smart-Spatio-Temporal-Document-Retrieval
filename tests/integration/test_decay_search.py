from math import exp
from uuid import uuid4

import pytest
from elasticsearch import Elasticsearch
from elasticsearch.helpers import bulk

from src.query_processing import process_query
from src.search import spatial_search, temporal_search


def test_decay_boundaries():
    name = "reuters21578-decay-" + uuid4().hex
    with Elasticsearch("http://127.0.0.1:9200") as es:
        fields = {
            "id": {"type": "keyword"},
            "date": {"type": "date"},
            "geopoint": {"type": "geo_point"},
        }
        es.indices.create(index=name, mappings={"properties": fields})
        try:
            rows = [
                ("a", "1987-02-01T00:00:00", 0),
                ("b", "1987-02-28T23:59:59", 1),
                ("c", "1987-03-01T00:00:00", 2),
                ("d", "1987-01-25T12:00:00", 5),
                ("e", None, None),
            ]
            bulk(
                es,
                [
                    {
                        "_index": name,
                        "_id": key,
                        "_source": {
                            "id": key,
                            "title": key,
                            "date": stamp,
                            "geopoint": None if lon is None else {"lat": 0, "lon": lon},
                        },
                    }
                    for key, stamp, lon in rows
                ],
                refresh=True,
            )
            month = process_query(("", "February 1987", ""))
            hits = temporal_search(es, month, index=name)
            assert [h["id"] for h in hits] == list("abcd")
            assert [h["score"] for h in hits] == pytest.approx(
                [1, 1, exp(-0.5 / 49), exp(-0.5)]
            )
            assert temporal_search(es, month, index=name, sigma_days=1)[2][
                "score"
            ] == pytest.approx(exp(-0.5))
            assert temporal_search(es, month, index=name) == hits
            week = process_query(("", "the week ended February 28, 1987", ""))
            assert [
                h["id"]
                for h in temporal_search(es, week, index=name)
                if h["score"] == 1
            ] == ["b"]
            place = {
                "georeference": "origin",
                "georeferences": [{"resolved": True, "location": {"lat": 0, "lon": 0}}],
            }
            nearby = spatial_search(es, place, index=name)
            assert [h["id"] for h in nearby] == list("abcd")
            assert nearby[0]["score"] == 1
            assert nearby[1]["distance_km"] == pytest.approx(111.195, abs=0.01)
            for h in nearby:
                assert h["score"] == pytest.approx(
                    exp(-0.5 * (h["distance_km"] / 500) ** 2)
                )
            assert (
                spatial_search(es, place, index=name, sigma_km=100)[1]["score"]
                < nearby[1]["score"]
            )
        finally:
            es.indices.delete(index=name)


def test_q5_production():
    q = process_query(("", "15 June 1987", "London"))
    with Elasticsearch("http://127.0.0.1:9200") as es:
        for method in (temporal_search, spatial_search):
            hits = method(es, q)
            assert len(hits) == 10 and hits == method(es, q)
            assert [h["id"] for h in hits] == sorted(h["id"] for h in hits)
            assert all(h["score"] == 1 for h in hits)
            if method is temporal_search:
                assert all(h["date"].startswith("1987-06-15") for h in hits)
            else:
                assert all(h["distance_km"] < 0.01 for h in hits)
