from uuid import uuid4

import pytest
from elasticsearch import Elasticsearch

from src.indexing import country_centroid, index_articles


def test_centroids():
    assert country_centroid("uk") == country_centroid("GBR")
    center = country_centroid("usa")
    assert 35 < center["lat"] < 50 and -115 < center["lon"] < -95
    assert country_centroid("ussr") is None


def test_repeatable_sample():
    name = "reuters21578-check-" + uuid4().hex
    with Elasticsearch("http://127.0.0.1:9200") as es:
        try:
            index_articles(es, name, limit=27)
            assert es.get(index=name, id="27")["_source"]["id"] == "27"
            with pytest.raises(ValueError, match="rebuild"):
                index_articles(es, name, limit=1)
            stats = index_articles(es, name, limit=2, rebuild=True)
            assert stats["indexed"] == 2
            assert not es.exists(index=name, id="27")
            doc = es.get(index=name, id="1")["_source"]
            assert doc["geopoint_source"] == "dateline_city"
            assert len(doc["content_vector"]) == 384
            assert doc["temporal_expressions"] and doc["georeferences"]
        finally:
            es.indices.delete(index=name, ignore_unavailable=True)
