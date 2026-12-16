"""Independent and hybrid rankings for processed Reuters queries."""

import calendar
from datetime import date
from functools import lru_cache
from math import exp, isfinite

import pycountry
from elasticsearch import Elasticsearch
from shapely.geometry import box, mapping, shape
from shapely.ops import orient

from src.indexing import _boundaries


def _hits(es, index, query, limit, *, fields=(), origin=None, breakdown=False):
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
        include_named_queries_score=breakdown,
        allow_partial_search_results=False,
    )
    if response.get("timed_out"):
        raise TimeoutError("Incomplete search response")
    results = []
    for hit in response["hits"]["hits"]:
        row = {"id": hit["_id"], **hit["_source"], "score": hit["_score"]}
        if origin is not None:
            row["distance_km"] = hit["sort"][-1]
        if breakdown:
            row["scores"] = hit.get("matched_queries", {})
            row["excerpt"] = row.pop("content", "")[:200]
        results.append(row)
    return results


def _lexical(text, reward_all=False):
    match = {"query": text, "fields": ["title^3", "content"]}
    base = {"multi_match": match}
    if not reward_all or len(text.split()) < 2:
        return base
    bonus = {"multi_match": {**match, "operator": "and"}}
    return {"bool": {"should": [base, bonus]}}


def lexical_search(
    es: Elasticsearch, query: dict, limit: int = 10, *, index="reuters21578"
) -> list[dict]:
    """Return native BM25 scores, boosting title matches."""
    if not query["text"]:
        return []
    return _hits(es, index, _lexical(query["text"]), limit)


def semantic_search(
    es: Elasticsearch, query: dict, limit: int = 10, *, index="reuters21578"
) -> list[dict]:
    """Exact cosine ranking. Subtract one from the raw ES score to recover cosine."""
    if not query["text"] or query["embedding"] is None:
        return []
    return _hits(es, index, _semantic(query["embedding"]), limit)


def _semantic(vector):
    scoring = {
        "query": {"exists": {"field": "content_vector"}},
        "script": {
            "source": "cosineSimilarity(params.q, 'content_vector') + 1.0",
            "params": {"q": vector},
        },
    }
    return {"script_score": scoring}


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
    return _hits(es, index, _temporal(query, sigma_days), limit, fields=("date",))


def _temporal(query, sigma_days):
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
    return {"script_score": scoring}


def spatial_search(
    es: Elasticsearch,
    query: dict,
    limit: int = 10,
    *,
    sigma_km=500,
    index="reuters21578",
) -> list[dict]:
    """Use article membership for countries and great-circle decay otherwise."""
    if not query["georeference"]:
        return []
    scoring, point = _spatial(query, sigma_km)
    return _hits(
        es,
        index,
        scoring,
        limit,
        fields=("date", "geopoint", "geopoint_source"),
        origin=point,
    )


@lru_cache(maxsize=16)
def _country_filter(code):
    country = pycountry.countries.get(alpha_2=code)
    geometry = _boundaries().get(country.alpha_3) if country else None
    if not geometry:
        return None
    polygon = shape(geometry)

    def inside(area):
        return {"geo_shape": {"geopoint": {"shape": mapping(orient(area))}}}

    # The generalized coastline can put coastal cities just offshore.
    nearby = polygon.buffer(0.05, quad_segs=2).intersection(box(-180, -90, 180, 90))
    mention = {
        "nested": {
            "path": "georeferences",
            "ignore_unmapped": True,
            "query": {
                "bool": {
                    "filter": [
                        {"term": {"georeferences.country": code}},
                        {"term": {"georeferences.resolved": True}},
                    ]
                }
            },
        }
    }
    edge = {"bool": {"filter": [inside(nearby), mention]}}
    return {
        "bool": {
            "should": [inside(polygon), edge],
            "minimum_should_match": 1,
            "must_not": {"term": {"geopoint_source": "country_centroid"}},
        }
    }


def _spatial(query, sigma_km):
    place = _resolved(query["georeferences"], sigma_km)
    point = place.get("location")
    membership = None
    if place.get("coordinate_basis") == "country_representative" and place.get(
        "country"
    ):
        boundary = _country_filter(place["country"])
        if boundary:
            membership = {"constant_score": {"filter": boundary}}
            if point is None:
                return membership, None
    if not point or not (-90 <= point["lat"] <= 90 and -180 <= point["lon"] <= 180):
        raise ValueError("Invalid query coordinates")
    scoring = {
        "query": {"exists": {"field": "geopoint"}},
        "gauss": {
            "geopoint": {"origin": point, "scale": f"{sigma_km}km", "decay": exp(-0.5)}
        },
        "boost_mode": "replace",
    }
    distance = {"function_score": scoring}
    if membership:
        return {"dis_max": {"queries": [membership, distance]}}, point
    return distance, point


DEFAULT_WEIGHTS = {"lexical": 0.35, "semantic": 0.35, "temporal": 0.15, "spatial": 0.15}
VARIANTS = {
    "A": ("lexical",),
    "B": ("lexical", "semantic"),
    "C": ("lexical", "temporal", "spatial"),
    "D": tuple(DEFAULT_WEIGHTS),
}


def hybrid_search(
    es: Elasticsearch,
    query: dict,
    limit: int = 10,
    *,
    variant="D",
    weights=None,
    sigma_days=7,
    sigma_km=500,
    reward_all=True,
    index="reuters21578",
) -> list[dict]:
    """Score all eligible documents. Empty or inapplicable variants return []."""
    if variant not in VARIANTS:
        raise ValueError("Expected variant A, B, C or D")
    if any(
        type(s) not in (int, float) or not isfinite(s) or s <= 0
        for s in (sigma_days, sigma_km)
    ):
        raise ValueError("Scales must be positive and finite")
    weights = DEFAULT_WEIGHTS if weights is None else weights
    if (
        not isinstance(weights, dict)
        or weights.keys() != DEFAULT_WEIGHTS.keys()
        or any(
            type(w) not in (int, float) or not isfinite(w) or w < 0
            for w in weights.values()
        )
    ):
        raise ValueError("Supply four finite nonnegative weights")

    signals = {}
    if query["text"]:
        signals["lexical"] = {
            "script_score": {
                "query": _lexical(query["text"], reward_all),
                "script": {"source": "_score / (_score + 10.0)"},
            }
        }
        if query["embedding"] is None and "semantic" in VARIANTS[variant]:
            raise ValueError("Text requires a query embedding for this variant")
        signals["semantic"] = _semantic(query["embedding"])
    if query["temporal_expression"]:
        signals["temporal"] = _temporal(query, sigma_days)
    if query["georeference"]:
        signals["spatial"], _ = _spatial(query, sigma_km)

    active = [key for key in VARIANTS[variant] if key in signals]
    if not active:
        return []
    total = sum(weights[key] for key in active)
    if not total or not isfinite(total):
        raise ValueError("Active weights must have a positive finite sum")

    # Name the unweighted inner clauses so Elasticsearch can report each raw score.
    clauses = []
    for key in active:
        factor = weights[key] / total
        if key == "semantic":
            factor /= 2
        named = {"bool": {"must": signals[key], "_name": key}}
        clauses.append(
            {
                "function_score": {
                    "query": named,
                    "weight": factor,
                    "boost_mode": "multiply",
                }
            }
        )
    hits = _hits(
        es,
        index,
        {"bool": {"should": clauses}},
        limit,
        fields=("content", "date", "geopoint"),
        breakdown=True,
    )
    for hit in hits:
        raw = hit["scores"]
        hit["scores"] = {
            key: raw.get(key, 0.0) / (2 if key == "semantic" else 1) for key in active
        }
    return hits
