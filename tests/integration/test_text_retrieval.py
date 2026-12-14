from elasticsearch import Elasticsearch

from src.query_processing import process_query
from src.search import lexical_search, semantic_search


def test_relative_reference():
    parts = ("", "last year", "")
    assert not process_query(parts)["temporal_expressions"][0]["resolved"]
    assert (
        process_query(parts, reference_date="1987-02-26")["temporal_expressions"][0][
            "value"
        ]
        == "1986"
    )


def test_handout_queries():
    queries = [
        ("cocoa harvest", "February 1987", "Brazil"),
        ("oil prices OPEC", "last week of March 1987", "Persian Gulf"),
        ("interest rates", "", "Tokyo"),
        ("grain exports", "April 1987", ""),
        ("", "15 June 1987", "London"),
    ]
    dates = ["1987-02", None, None, "1987-04", "1987-06-15"]
    points = [(-10, -55), (27, 51), (35.69, 139.692), None, (51.509, -0.126)]
    with Elasticsearch("http://127.0.0.1:9200", request_timeout=60) as es:
        assert es.count(index="reuters21578")["count"] == 21578
        for parts, expected, point in zip(queries, dates, points, strict=True):
            q = process_query(parts)
            dates_found = q["temporal_expressions"]
            if expected:
                assert dates_found[0]["value"] == expected
            elif parts[1]:
                assert dates_found[0]["range_start"] == "1987-03-23"
                assert dates_found[0]["range_end"] == "1987-03-29"
            else:
                assert dates_found == []
            if point:
                assert q["georeferences"][0]["location"] == {
                    "lat": point[0],
                    "lon": point[1],
                }
            else:
                assert q["georeferences"] == []
            if not parts[0]:
                assert q["embedding"] is None
                assert lexical_search(es, q) == semantic_search(es, q) == []
                continue
            assert len(q["embedding"]) == 384
            for method in (lexical_search, semantic_search):
                hits = method(es, q)
                assert len(hits) == len({r["id"] for r in hits}) == 10
                assert all(set(r) == {"id", "title", "score"} for r in hits)
                assert hits == sorted(hits, key=lambda r: (-r["score"], r["id"]))
                assert method(es, q, limit=3) == hits[:3]
                if method is semantic_search:
                    assert all(
                        0 <= r["score"] <= 2 and r["id"] != "12793" for r in hits
                    )
