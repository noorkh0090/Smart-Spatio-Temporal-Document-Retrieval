"""Validate Phase 05-A on the local Elasticsearch service."""

import json
from pathlib import Path
from uuid import uuid4

import pytest
from elasticsearch import BadRequestError, Elasticsearch

from src.parser import iter_articles

ROOT = Path(__file__).resolve().parents[2]


def test_base_mapping():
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

            pending = {"1", "4", "30", "99", "15370", "17192"}
            for article in iter_articles(ROOT / "data-project-IR"):
                key = article["id"]
                if key in pending:
                    if key == "17192":
                        assert article["date"] is None
                    es.index(index=name, id=key, document=article)
                    assert es.get(index=name, id=key)["_source"] == article
                    pending.remove(key)
                    if not pending:
                        break
            assert not pending
        finally:
            es.indices.delete(index=name)
