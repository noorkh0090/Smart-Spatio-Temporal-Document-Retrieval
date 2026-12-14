"""Country membership, boundary support and point-only controls."""

from math import exp
from uuid import uuid4

import pytest
from elasticsearch import Elasticsearch
from elasticsearch.helpers import bulk

from src.query_processing import process_query
from src.search import hybrid_search, spatial_search


def test_country_evidence():
    name = "reuters21578-country-" + uuid4().hex
    fields = {
        "id": {"type": "keyword"},
        "geopoint": {"type": "geo_point"},
        "geopoint_source": {"type": "keyword"},
        "georeferences": {
            "type": "nested",
            "properties": {
                "country": {"type": "keyword"},
                "resolved": {"type": "boolean"},
            },
        },
    }
    brazil = process_query(("", "", "Brazil"))
    br = {"country": "BR", "resolved": True}
    coast = [-38.491, -12.976]
    samples = [
        ("inside", [-47.88, -15.79], []),
        ("coast", coast, [br]),
        (
            "split",
            coast,
            [{"country": "BR", "resolved": False}, {"country": "US", "resolved": True}],
        ),
        ("far", [-74, 40.71], [br]),
        ("missing", None, [br]),
        ("centroid", [-47.88, -15.79], []),
    ]
    with Elasticsearch("http://127.0.0.1:9200") as es:
        es.indices.create(index=name, mappings={"properties": fields})
        try:
            bulk(
                es,
                [
                    {
                        "_index": name,
                        "_id": key,
                        "_source": {
                            "id": key,
                            "title": key,
                            "geopoint": point,
                            "georeferences": refs,
                            "geopoint_source": "country_centroid"
                            if key == "centroid"
                            else "dateline_city",
                        },
                    }
                    for key, point, refs in samples
                ],
                refresh=True,
            )
            rows = spatial_search(es, brazil, index=name)
            scores = {r["id"]: r["score"] for r in rows}
            assert scores["inside"] == scores["coast"] == 1
            assert scores["far"] < scores["split"] < 0.01
            assert scores["centroid"] < 1
            assert "missing" not in scores
            hybrid = hybrid_search(es, brazil, index=name)
            assert [(r["id"], r["scores"]["spatial"]) for r in hybrid] == list(
                scores.items()
            )
            for place in ("London", "Persian Gulf"):
                q = process_query(("", "", place))
                for row in spatial_search(es, q, index=name, sigma_km=5000):
                    assert row["score"] == pytest.approx(
                        exp(-0.5 * (row["distance_km"] / 5000) ** 2)
                    )
            brazil["georeferences"][0]["location"] = None
            hits = spatial_search(es, brazil, index=name)
            assert [r["id"] for r in hits] == ["coast", "inside"]
            assert all("distance_km" not in r for r in hits)
            assert [r["id"] for r in hybrid_search(es, brazil, index=name)] == [
                "coast",
                "inside",
            ]
            brazil["georeferences"][0]["resolved"] = False
            with pytest.raises(ValueError, match="resolved"):
                spatial_search(es, brazil, index=name)
        finally:
            es.indices.delete(index=name)


def test_salvador_on_existing_index():
    with Elasticsearch("http://127.0.0.1:9200") as es:
        q = process_query(("", "", "Brazil"))
        hit = next(r for r in spatial_search(es, q, limit=200) if r["id"] == "1")
        assert hit["score"] == 1
        assert hit["distance_km"] > 1000
