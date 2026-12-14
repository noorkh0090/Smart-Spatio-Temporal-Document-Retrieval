from uuid import uuid4

import pytest
from elasticsearch import Elasticsearch
from elasticsearch.helpers import bulk

from src.query_processing import process_query
from src.search import (
    DEFAULT_WEIGHTS,
    VARIANTS,
    hybrid_search,
    lexical_search,
    spatial_search,
    temporal_search,
)


def test_full_coverage_and_variants():
    q = process_query(("gold mining", "June 1987", "South Africa"))
    with Elasticsearch("http://127.0.0.1:9200") as es:
        for variant, keys in VARIANTS.items():
            rows = hybrid_search(es, q, variant=variant)
            assert len(rows) == 10 and rows == hybrid_search(es, q, variant=variant)
            for hit in rows:
                assert set(hit["scores"]) == set(keys)
                assert all(0 <= v <= 1 for v in hit["scores"].values())
                expected = sum(DEFAULT_WEIGHTS[k] * hit["scores"][k] for k in keys)
                assert hit["score"] == pytest.approx(
                    expected / sum(DEFAULT_WEIGHTS[k] for k in keys)
                )
                assert "content_vector" not in hit

        q5 = process_query(("", "15 June 1987", "London"))
        assert (
            hybrid_search(es, q5, variant="A")
            == hybrid_search(es, q5, variant="B")
            == []
        )
        rows = hybrid_search(es, q5)
        assert rows == hybrid_search(es, q5, variant="C")
        outside = {r["id"] for r in temporal_search(es, q5) + spatial_search(es, q5)}
        assert rows[0]["id"] not in outside
        assert rows[0]["scores"] == {"temporal": 1, "spatial": 1}
        for parts, key in [
            (("", "June 1987", ""), "temporal"),
            (("", "", "Tokyo"), "spatial"),
        ]:
            first = hybrid_search(es, process_query(parts), limit=1)[0]
            assert first["scores"] == {key: 1}


def test_missing_evidence_and_cosine():
    name = "reuters21578-hybrid-" + uuid4().hex
    with Elasticsearch("http://127.0.0.1:9200") as es:
        fields = {
            "id": {"type": "keyword"},
            "title": {"type": "text"},
            "content": {"type": "text"},
            "date": {"type": "date"},
            "geopoint": {"type": "geo_point"},
            "content_vector": {"type": "dense_vector", "dims": 2, "index": False},
        }
        es.indices.create(index=name, mappings={"properties": fields})
        try:
            bulk(
                es,
                [
                    {
                        "_index": name,
                        "_id": "1",
                        "_source": {"id": "1", "title": "oil"},
                    },
                    {
                        "_index": name,
                        "_id": "2",
                        "_source": {
                            "id": "2",
                            "title": "other",
                            "content_vector": [1, 0],
                        },
                    },
                    {
                        "_index": name,
                        "_id": "3",
                        "_source": {
                            "id": "3",
                            "title": "other",
                            "content_vector": [0, 1],
                        },
                    },
                ],
                refresh=True,
            )
            q = process_query(("", "March 1987", "London"))
            q.update(text="oil", embedding=[1, 0])
            bm = lexical_search(es, q, index=name)[0]["score"]
            hits = {h["id"]: h for h in hybrid_search(es, q, index=name)}
            assert hits["1"]["scores"]["lexical"] == pytest.approx(bm / (bm + 10))
            assert hits["1"]["score"] == pytest.approx(0.35 * bm / (bm + 10))
            assert hits["2"]["score"] == pytest.approx(0.35)
            assert hits["3"]["score"] == pytest.approx(0.175)
            assert hits["2"]["scores"] == {
                "lexical": 0,
                "semantic": 1,
                "temporal": 0,
                "spatial": 0,
            }
        finally:
            es.indices.delete(index=name)
