import copy
import json

from src import extraction
from src import nlp as nlp_module
from src.extraction import extract_article_entities, extract_articles_entities


def _sample_article(**overrides):
    base = {
        "id": "1",
        "title": "BAHIA COCOA REVIEW",
        "content": (
            "Showers continued in the Bahia cocoa zone since early January. "
            "Arrivals for the week ended February 22 rose in New York."
        ),
        "date": "1987-02-26T15:01:01",
        "dateline": "SALVADOR, Feb 26",
        "places": ["el-salvador", "usa"],
        "topics": ["cocoa"],
        "authors": [{"first_name": "Jane", "last_name": "Doe", "email": None}],
    }
    base.update(overrides)
    return base


def test_enriched_article_schema_provenance_and_no_mutation(tmp_path):
    original = _sample_article()
    snapshot = copy.deepcopy(original)
    cache_path = tmp_path / "geo.sqlite3"

    enriched = extract_article_entities(original, cache_path=cache_path)
    assert original == snapshot

    assert list(enriched.keys())[:8] == [
        "id",
        "title",
        "content",
        "date",
        "dateline",
        "places",
        "topics",
        "authors",
    ]
    for key in snapshot:
        assert enriched[key] == snapshot[key]
    assert enriched["places"] is not original["places"]
    assert enriched["authors"] is not original["authors"]

    assert len(enriched["temporal_expressions"]) == 2
    for item in enriched["temporal_expressions"]:
        assert set(item) == {
            "text",
            "value",
            "range_start",
            "range_end",
            "precision",
            "resolved",
            "approximate",
        }

    assert [(g["text"], g["source"], g["country"], g["resolved"]) for g in enriched["georeferences"]] == [
        ("Bahia", "content", "BR", True),
        ("New York", "content", "US", True),
    ]
    for geo in enriched["georeferences"]:
        assert set(geo) == {
            "text",
            "label",
            "location",
            "country",
            "resolved",
            "coordinate_basis",
            "source",
        }
    json.dumps(enriched)


def test_title_and_body_provenance_and_repeated_mentions(tmp_path):
    article = _sample_article(
        id="42",
        title="LONDON OIL PRICES",
        content="Traders in London and London watched prices.",
        dateline="LONDON, Feb 26",
    )
    enriched = extract_article_entities(article, cache_path=tmp_path / "geo.sqlite3")
    assert [(g["text"], g["source"], g["country"]) for g in enriched["georeferences"]] == [
        ("LONDON", "title", "GB"),
        ("London", "content", "GB"),
        ("London", "content", "GB"),
    ]


def test_shared_spacy_doc_processes_each_text_once(tmp_path, monkeypatch):
    real_nlp = nlp_module.get_nlp()
    calls = []

    def counting_nlp():
        class _CountingWrapper:
            def __call__(self, text):
                calls.append(("call", text))
                return real_nlp(text)

            def pipe(self, texts, **kwargs):
                items = list(texts)
                calls.append(("pipe", items))
                return real_nlp.pipe(items, **kwargs)

        return _CountingWrapper()

    monkeypatch.setattr(extraction, "get_nlp", counting_nlp)
    article = _sample_article()
    extract_article_entities(article, cache_path=tmp_path / "geo.sqlite3")
    assert calls == [("pipe", [article["title"], article["content"]])]


def test_uncertain_and_missing_publication_dates(tmp_path, caplog):
    cache_path = tmp_path / "geo.sqlite3"
    uncertain = _sample_article(
        id="15370",
        title="MERGER BID",
        content="Hospital Corp received a letter today after earning 10 mln in 1986.",
        date="1987-04-09T00:00:00",
        dateline="NEW YORK, April 9",
    )
    with caplog.at_level("WARNING", logger="src.extraction"):
        out_15370 = extract_article_entities(uncertain, cache_path=cache_path)
    assert "NEWID=15370 uses uncertain source date" in caplog.text
    by_text = {item["text"]: item for item in out_15370["temporal_expressions"]}
    assert by_text["today"]["value"] == "1987-04-09"
    assert by_text["today"]["approximate"] is True
    assert by_text["1986"]["value"] == "1986"
    assert by_text["1986"]["approximate"] is False

    missing = _sample_article(
        id="17192",
        title="HONG KONG LISTING",
        content="Shares will list on February 22 or in 1987.",
        date=None,
        dateline="HONG KONG, March 31",
    )
    caplog.clear()
    with caplog.at_level("WARNING", logger="src.extraction"):
        out_17192 = extract_article_entities(missing, cache_path=cache_path)
    assert "NEWID=17192 has no reliable publication date" in caplog.text
    assert out_17192["date"] is None
    by_text = {item["text"]: item for item in out_17192["temporal_expressions"]}
    assert by_text["February 22"]["resolved"] is False
    assert by_text["1987"]["resolved"] is True


def test_empty_brief_unproc_and_batch_extraction(tmp_path):
    empty = _sample_article(id="12793", title="", content="", dateline="", places=[], topics=[], authors=[])
    brief = _sample_article(id="30", title="FUNDS ROSE", content="", dateline="")
    unproc = _sample_article(id="99", title="", content="REPORT - FEB 26", dateline="")

    results = list(
        extract_articles_entities(
            [empty, brief, unproc],
            cache_path=tmp_path / "geo.sqlite3",
            batch_size=2,
        )
    )
    assert [r["id"] for r in results] == ["12793", "30", "99"]
    assert results[0]["temporal_expressions"] == []
    assert results[0]["georeferences"] == []
    assert results[1]["georeferences"] == []
    assert results[2]["temporal_expressions"][0]["value"] == "1987-02-26"
    for item in results:
        json.dumps(item)
