"""Validate the final mapping on a disposable local Elasticsearch index."""

import json
from math import hypot
from pathlib import Path
from uuid import uuid4

import pytest
from elasticsearch import BadRequestError, Elasticsearch

from src.embeddings import embedding_dimension, encode_articles
from src.extraction import extract_article_entities
from src.geocoding import geocode_mentions
from src.parser import iter_articles

ROOT = Path(__file__).resolve().parents[2]


def test_final_mapping(tmp_path):
    config = json.loads(
        (ROOT / "config/index_mapping.json").read_text(encoding="utf-8")
    )
    name = "reuters21578-test-" + uuid4().hex
    with Elasticsearch("http://127.0.0.1:9200") as es:
        assert es.info()["version"]["number"] == "8.15.5"
        es.indices.create(index=name, **config)
        try:
            mapping = es.indices.get_mapping(index=name)[name]["mappings"]
            assert mapping["dynamic"] == "strict"
            fields = mapping["properties"]
            assert {k: v["type"] for k, v in fields.items()} == {
                "id": "keyword",
                "temporal_expressions": "nested",
                "georeferences": "nested",
                "content_vector": "dense_vector",
                "title": "text",
                "content": "text",
                "authors": "nested",
                "date": "date",
                "dateline": "text",
                "places": "keyword",
                "topics": "keyword",
                "geopoint": "geo_point",
                "geopoint_source": "keyword",
            }
            assert fields["date"]["format"] == "yyyy-MM-dd'T'HH:mm:ss"
            assert fields["authors"]["properties"] == {
                "first_name": {"type": "text"},
                "last_name": {"type": "text"},
                "email": {"type": "keyword"},
            }
            title = fields["title"]
            assert title["analyzer"] == "english"
            assert title["fields"]["keyword"]["type"] == "keyword"
            prefix = title["fields"]["autocomplete"]
            assert prefix["type"] == "text"

            def tokens(analyzer, text):
                result = es.indices.analyze(index=name, analyzer=analyzer, text=text)
                return [item["token"] for item in result["tokens"]]

            sentence = "Showers continued throughout the week in <b>Bahia</b>"
            assert tokens(fields["content"]["analyzer"], sentence) == [
                "shower",
                "continu",
                "throughout",
                "week",
                "bahia",
            ]
            word = "Internationalization"
            assert tokens(prefix["analyzer"], word) == [
                word[:n].lower() for n in range(3, 16)
            ]
            assert tokens(prefix["search_analyzer"], word) == [word.lower()]
            with pytest.raises(BadRequestError):
                es.index(index=name, document={"unknown": "reject"})

            assert fields["content_vector"]["dims"] == embedding_dimension() == 384
            cache = tmp_path / "geo.db"
            pending = {"1", "3", "4", "30", "49", "59", "99", "12793", "15370", "17192"}
            docs = []
            for article in iter_articles(ROOT / "data-project-IR"):
                key = article["id"]
                if key in pending:
                    if key == "17192":
                        assert article["date"] is None
                    docs.append(extract_article_entities(article, cache_path=cache))
                    pending.remove(key)
                    if not pending:
                        break
            assert not pending
            for doc, vector in zip(docs, encode_articles(docs), strict=True):
                key = doc["id"]
                if key == "12793":
                    assert vector is None and not doc["title"] and not doc["content"]
                    assert doc["temporal_expressions"] == doc["georeferences"] == []
                else:
                    assert len(vector) == 384 and hypot(*vector) == pytest.approx(1)
                    doc["content_vector"] = vector
                es.index(index=name, id=key, document=doc)
                assert es.get(index=name, id=key)["_source"] == doc

            dates = docs[0]["temporal_expressions"]
            assert {"1986", "1987-03", "1987-01-05", None} <= {
                d["value"] for d in dates
            }
            assert any(
                d["range_start"] == "1987-02-16" and d["range_end"] == "1987-02-22"
                for d in dates
            )
            places = [g for doc in docs for g in doc["georeferences"]]
            assert {g["source"] for g in places} == {"title", "content"}
            assert {
                "country_representative",
                "admin_region",
                "natural_feature",
                None,
            } <= {g["coordinate_basis"] for g in places}
            assert any(not g["resolved"] and g["location"] is None for g in places)
            gulf = geocode_mentions(
                [{"text": "Persian Gulf", "label": "LOC"}], cache_path=cache
            )
            assert gulf[0]["country"] is None and gulf[0]["resolved"]
            es.index(index=name, id="probe", document={"georeferences": gulf})
            es.indices.refresh(index=name)
            for path, condition in [
                (
                    "temporal_expressions",
                    {
                        "bool": {
                            "filter": [
                                {
                                    "range": {
                                        "temporal_expressions.range_start": {
                                            "lte": "1987-02-22"
                                        }
                                    }
                                },
                                {
                                    "range": {
                                        "temporal_expressions.range_end": {
                                            "gte": "1987-02-22"
                                        }
                                    }
                                },
                            ]
                        }
                    },
                ),
                (
                    "georeferences",
                    {
                        "geo_distance": {
                            "distance": "1km",
                            "georeferences.location": {"lat": -12, "lon": -42},
                        }
                    },
                ),
            ]:
                result = es.search(
                    index=name, query={"nested": {"path": path, "query": condition}}
                )
                assert "1" in {h["_id"] for h in result["hits"]["hits"]}
            result = es.search(
                index=name,
                knn={
                    "field": "content_vector",
                    "query_vector": docs[0]["content_vector"],
                    "k": 1,
                    "num_candidates": 10,
                },
            )
            assert result["hits"]["hits"][0]["_id"] == "1"
        finally:
            es.indices.delete(index=name)
