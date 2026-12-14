"""Read-only Reuters analytics across all matching articles."""

from math import isfinite

from src.query_processing import process_query
from src.search import _country_filter, _lexical, date_interval

START, END = "1987-02-26", "1987-10-20"
ARTICLES = {"reverse_nested": {}}


def _aggregate(es, index, aggs, query=None):
    response = es.search(
        index=index, size=0, query=query, aggs=aggs, allow_partial_search_results=False
    )
    if response["timed_out"]:
        raise TimeoutError("Incomplete analytics response")
    return response["aggregations"]


def _terms(field, size, **children):
    return {
        "terms": {
            "field": field,
            "size": size,
            "order": [{"_count": "desc"}, {"_key": "asc"}],
        },
        "aggs": children,
    }


def top_georeferences(es, limit=10, *, index="reuters21578"):
    """Rank exact names by mentions. Return the modal resolved point and its support."""
    if type(limit) is not int or not 1 <= limit <= 1000:
        raise ValueError("Expected a limit from 1 to 1000")
    # Group both coordinates together so the selected pair actually occurred.
    points = {
        "terms": {
            "size": 1,
            "script": {
                "source": """
        if (doc['georeferences.location'].size() == 0) return null;
        def p = doc['georeferences.location'].value;
        return p.lat + '|' + p.lon;
    """
            },
        }
    }
    resolved = {
        "filter": {"term": {"georeferences.resolved": True}},
        "aggs": {"points": points},
    }
    names = _terms("georeferences.text", limit, articles=ARTICLES, resolved=resolved)
    refs = {"nested": {"path": "georeferences"}, "aggs": {"names": names}}
    result = _aggregate(es, index, {"refs": refs})["refs"]["names"]
    rows = []
    for bucket in result["buckets"]:
        group = bucket["resolved"]["points"]
        modes = group["buckets"]
        location = None
        if modes:
            lat, lon = map(float, modes[0]["key"].split("|"))
            location = {"lat": round(lat, 6), "lon": round(lon, 6)}
        rows.append(
            {
                "name": bucket["key"],
                "mentions": bucket["doc_count"],
                "articles": bucket["articles"]["doc_count"],
                "resolved": bucket["resolved"]["doc_count"],
                "location": location,
                "point_mentions": modes[0]["doc_count"] if modes else 0,
                "point_error": group["doc_count_error_upper_bound"],
            }
        )
    return {"places": rows, "mention_error": result["doc_count_error_upper_bound"]}


def location_counts(es, *, index="reuters21578"):
    """Count all exact spellings, including mentions without coordinates."""
    names = _terms("georeferences.text", 10_000, articles=ARTICLES)
    refs = {"nested": {"path": "georeferences"}, "aggs": {"names": names}}
    result = _aggregate(es, index, {"refs": refs})["refs"]["names"]
    if result["sum_other_doc_count"] or result["doc_count_error_upper_bound"]:
        raise RuntimeError("Incomplete location counts")
    return [
        {
            "name": b["key"],
            "mentions": b["doc_count"],
            "articles": b["articles"]["doc_count"],
            "average": b["doc_count"] / b["articles"]["doc_count"],
        }
        for b in result["buckets"]
    ]


def country_counts(es, *, index="reuters21578"):
    """Compare distinct article counts by raw Reuters label and resolved ISO code."""
    direct = {
        "filter": {
            "term": {"georeferences.coordinate_basis": "country_representative"}
        },
        "aggs": {"articles": ARTICLES},
    }
    countries = _terms("georeferences.country", 300, articles=ARTICLES, direct=direct)
    resolved = {
        "filter": {"term": {"georeferences.resolved": True}},
        "aggs": {"countries": countries},
    }
    refs = {"nested": {"path": "georeferences"}, "aggs": {"resolved": resolved}}
    data = _aggregate(es, index, {"labels": _terms("places", 300), "refs": refs})
    labels = data["labels"]
    codes = data["refs"]["resolved"]["countries"]
    if any(group["sum_other_doc_count"] for group in (labels, codes)):
        raise ValueError("Country aggregation truncated")
    return {
        "labels": {b["key"]: b["doc_count"] for b in labels["buckets"]},
        "countries": {
            b["key"]: {
                "all": b["articles"]["doc_count"],
                "direct": b["direct"]["articles"]["doc_count"],
            }
            for b in codes["buckets"]
        },
    }


def _period(start, end):
    return {"range": {"date": {"gte": start, "lte": end, "format": "yyyy-MM-dd"}}}


def _one(records):
    if len(records) != 1 or not records[0]["resolved"]:
        raise ValueError("Expected one resolved expression")
    return records[0]


def daily_histogram(es, query=None, *, radius_km=500, index="reuters21578"):
    """Count dated articles per UTC day. All supplied conditions must match."""
    filters = [_period(START, END)]
    if query is not None:
        text, time, place = query
        # The lexical filter needs no MiniLM vector.
        parsed = process_query(("", time, place))
        if text and text.strip():
            filters.append(_lexical(text.strip()))
        if parsed["temporal_expression"]:
            start, end = date_interval(_one(parsed["temporal_expressions"]))
            filters.append(_period(start.isoformat(), end.isoformat()))
        if parsed["georeference"]:
            ref = _one(parsed["georeferences"])
            if ref["coordinate_basis"] == "country_representative":
                boundary = _country_filter(ref["country"])
                if not boundary:
                    raise ValueError("Country boundary unavailable")
                filters.append(boundary)
            else:
                if not isfinite(radius_km) or radius_km <= 0 or not ref["location"]:
                    raise ValueError(
                        "Expected coordinates and a positive finite radius"
                    )
                filters.append(
                    {
                        "geo_distance": {
                            "distance": f"{radius_km}km",
                            "geopoint": ref["location"],
                        }
                    }
                )
    days = {
        "date_histogram": {
            "field": "date",
            "calendar_interval": "1d",
            "min_doc_count": 0,
            "format": "yyyy-MM-dd",
            "extended_bounds": {"min": START, "max": END},
        }
    }
    data = _aggregate(es, index, {"days": days}, {"bool": {"filter": filters}})
    return [
        {"date": b["key_as_string"], "count": b["doc_count"]}
        for b in data["days"]["buckets"]
    ]
