"""Independent rankings for processed Reuters queries."""

import calendar
from datetime import date
from math import exp, isfinite

from elasticsearch import Elasticsearch


def _hits(es, index, query, limit, *, fields=(), origin=None):
    if not 1 <= limit <= 10_000:
        raise ValueError("limit must be between 1 and 10000")
    sort = [{"_score": "desc"}, {"id": "asc"}]
    if origin is not None:
        # Return the same spherical arc distance used by geo decay.
        sort.append(
            {
                "_geo_distance": {
                    "geopoint": origin,
                    "unit": "km",
                    "distance_type": "arc",
                }
            }
        )
    response = es.search(
        index=index,
        query=query,
        size=limit,
        sort=sort,
        source=["title", *fields],
        allow_partial_search_results=False,
    )
    results = []
    for hit in response["hits"]["hits"]:
        row = {"id": hit["_id"], **hit["_source"], "score": hit["_score"]}
        if origin is not None:
            row["distance_km"] = hit["sort"][-1]
        results.append(row)
    return results


def lexical_search(
    es: Elasticsearch, query: dict, limit: int = 10, *, index="reuters21578"
) -> list[dict]:
    """Return native BM25 scores, boosting title matches."""
    if not query["text"]:
        return []
    match = {"query": query["text"], "fields": ["title^3", "content"]}
    return _hits(es, index, {"multi_match": match}, limit)


def semantic_search(
    es: Elasticsearch, query: dict, limit: int = 10, *, index="reuters21578"
) -> list[dict]:
    """Exact cosine ranking. Subtract one from the raw ES score to recover cosine."""
    if not query["text"] or query["embedding"] is None:
        return []
    scoring = {
        "query": {"exists": {"field": "content_vector"}},
        "script": {
            "source": "cosineSimilarity(params.q, 'content_vector') + 1.0",
            "params": {"q": query["embedding"]},
        },
    }
    return _hits(es, index, {"script_score": scoring}, limit)


def date_interval(expression: dict) -> tuple[date, date]:
    """Expand one resolved Phase 04 expression to inclusive calendar dates."""
    precision = expression["precision"]
    value = expression["value"]
    if precision == "range":
        start = date.fromisoformat(expression["range_start"])
        end = date.fromisoformat(expression["range_end"])
    elif precision == "year":
        start, end = date(int(value), 1, 1), date(int(value), 12, 31)
    elif precision == "month":
        start = date.fromisoformat(f"{value}-01")
        end = start.replace(day=calendar.monthrange(start.year, start.month)[1])
    elif precision == "day":
        start = end = date.fromisoformat(value)
    else:
        raise ValueError("Unsupported temporal precision")
    if start > end:
        raise ValueError("Reversed temporal range")
    return start, end


def _resolved(records, sigma):
    if not isfinite(sigma) or sigma <= 0:
        raise ValueError("Sigma must be positive and finite")
    if len(records) != 1 or not records[0]["resolved"]:
        raise ValueError("Expected exactly one resolved query expression")
    return records[0]


def temporal_search(
    es: Elasticsearch,
    query: dict,
    limit: int = 10,
    *,
    sigma_days=7,
    index="reuters21578",
) -> list[dict]:
    """Score publication days by distance from an inclusive interval."""
    if not query["temporal_expression"]:
        return []
    start, end = date_interval(_resolved(query["temporal_expressions"], sigma_days))
    half = (end - start).days / 2
    # Epoch days avoid penalizing late publication times on the final day.
    params = {
        "center": (start - date(1970, 1, 1)).days + half,
        "offset": half,
        "scale": float(sigma_days),
        "decay": exp(-0.5),
    }
    scoring = {
        "query": {"exists": {"field": "date"}},
        "script": {
            "source": "decayNumericGauss(params.center, params.scale, params.offset, "
            "params.decay, doc['date'].value.toLocalDate().toEpochDay())",
            "params": params,
        },
    }
    return _hits(es, index, {"script_score": scoring}, limit, fields=("date",))


def spatial_search(
    es: Elasticsearch,
    query: dict,
    limit: int = 10,
    *,
    sigma_km=500,
    index="reuters21578",
) -> list[dict]:
    """Score article geopoints using Elasticsearch great-circle distance."""
    if not query["georeference"]:
        return []
    point = _resolved(query["georeferences"], sigma_km)["location"]
    if not point or not (-90 <= point["lat"] <= 90 and -180 <= point["lon"] <= 180):
        raise ValueError("Invalid query coordinates")
    scoring = {
        "query": {"exists": {"field": "geopoint"}},
        "gauss": {
            "geopoint": {"origin": point, "scale": f"{sigma_km}km", "decay": exp(-0.5)}
        },
        "boost_mode": "replace",
    }
    return _hits(
        es,
        index,
        {"function_score": scoring},
        limit,
        fields=("date", "geopoint", "geopoint_source"),
        origin=point,
    )
