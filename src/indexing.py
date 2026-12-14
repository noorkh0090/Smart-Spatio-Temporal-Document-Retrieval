"""Bounded Reuters indexing. Only exact project index names are allowed."""

import json
import logging
import re
from collections import Counter
from datetime import datetime
from functools import cache
from hashlib import sha256
from itertools import islice
from pathlib import Path
from statistics import median
from time import perf_counter

import pycountry
from elasticsearch.helpers import scan, streaming_bulk
from more_itertools import chunked
from pyproj import Transformer
from shapely.geometry import shape
from shapely.ops import transform

from src.embeddings import encode_articles
from src.extraction import extract_articles_entities
from src.geocoding import geocode_mentions
from src.parser import iter_articles

ROOT = Path(__file__).resolve().parents[1]
LOG = logging.getLogger(__name__)
ALIASES = {
    "uk": "GBR",
    "turkey": "TUR",
    "uae": "ARE",
    "ivory-coast": "CIV",
    "burma": "MMR",
    "zaire": "COD",
    "trinidad-tobago": "TTO",
}


@cache
def _boundaries():
    data = (ROOT / "cache/ne50.geojson").read_bytes()
    if (
        sha256(data).hexdigest()
        != "3e458fc036ad0a66411f2c1e6cac49c5d7bfb81cb1123bc513b22511a2b7fdeb"
    ):
        raise ValueError("Wrong Natural Earth boundary file")
    return {
        f["properties"]["ADM0_A3"]: f["geometry"] for f in json.loads(data)["features"]
    }


@cache
def country_centroid(label: str):
    """Compute a land-area centroid in a local equal-area projection."""
    code = ALIASES.get(label)
    if not code:
        try:
            code = pycountry.countries.lookup(label.replace("-", " ")).alpha_3
        except LookupError:
            return None
    geometry = _boundaries().get(code)
    if not geometry:
        return None
    polygon = shape(geometry)
    anchor = polygon.representative_point()
    projection = Transformer.from_crs(
        "EPSG:4326", f"+proj=laea +lat_0={anchor.y} +lon_0={anchor.x}", always_xy=True
    )
    center = transform(projection.transform, polygon).centroid
    lon, lat = projection.transform(center.x, center.y, direction="INVERSE")
    return {"lat": lat, "lon": lon}


def select_geopoint(article: dict):
    city = article["dateline"].partition(",")[0].strip()
    if city:
        (point,) = geocode_mentions(
            [{"text": city, "label": "GPE"}],
            title=article["title"],
            content=article["content"],
            dateline=article["dateline"],
        )
        if point["resolved"] and point["coordinate_basis"] == "city":
            return point["location"], "dateline_city"

    # Counter keeps first occurrence for ties, including aliases at one point.
    counts = Counter(
        (g["location"]["lat"], g["location"]["lon"])
        for g in article["georeferences"]
        if g["source"] == "content" and g["resolved"]
    )
    if counts:
        (lat, lon), _ = counts.most_common(1)[0]
        return {"lat": lat, "lon": lon}, "body"
    if article["places"]:
        center = country_centroid(article["places"][0])
        if center:
            return center, "country_centroid"
    return None, "none"


def prepare_document(article: dict, vector: list | None) -> dict:
    doc = article.copy()
    doc["geopoint"], doc["geopoint_source"] = select_geopoint(article)
    if vector is not None:
        doc["content_vector"] = vector
    if not doc["date"]:
        days = [
            datetime.fromisoformat(t["value"])
            for t in doc["temporal_expressions"]
            if t["resolved"] and not t["approximate"] and t["precision"] == "day"
        ]
        if days:
            origin = min(days)
            doc["date"] = (origin + median([d - origin for d in days])).isoformat()
            LOG.warning(
                "NEWID=%s date estimated by median of %s: %s",
                doc["id"],
                days,
                doc["date"],
            )
        else:
            LOG.warning("NEWID=%s no reliable date", doc["id"])
    return doc


def index_articles(
    es,
    index="reuters21578",
    *,
    rebuild=False,
    limit=None,
    bulk_size=500,
    embedding_batch_size=8,
):
    """Create a new index or explicitly rebuild it. Verify every ID after refresh."""
    if not re.fullmatch(r"reuters21578(?:-[a-z0-9]+)*", index):
        raise ValueError("Expected reuters21578 or a project-specific suffix")
    if (
        not 500 <= bulk_size <= 2000
        or embedding_batch_size < 1
        or (limit is not None and limit < 1)
    ):
        raise ValueError("Invalid batch size or limit")
    if limit is not None and index == "reuters21578":
        raise ValueError("Use a suffixed sample index with --limit")
    start = perf_counter()
    if es.info()["version"]["number"] != "8.15.5":
        raise ValueError("Expected Elasticsearch 8.15.5")
    config = json.loads((ROOT / "config/index_mapping.json").read_text(encoding="utf8"))
    owner = {"project": "reuters21578"}
    config["mappings"]["_meta"] = owner
    _boundaries()
    if es.indices.exists(index=index):
        existing = es.indices.get(index=index)
        if (
            not rebuild
            or set(existing) != {index}
            or existing[index]["mappings"].get("_meta") != owner
        ):
            raise ValueError(
                "Existing index requires --rebuild and an exact concrete name"
            )
        es.indices.delete(index=index)
    es.indices.create(index=index, **config)
    expected = set()
    stats = Counter()
    articles = islice(iter_articles(ROOT / "data-project-IR"), limit)
    for batch in chunked(articles, bulk_size):
        docs = list(extract_articles_entities(batch))
        vectors = encode_articles(docs, batch_size=embedding_batch_size)
        actions = []
        for article, vector in zip(docs, vectors, strict=True):
            key = article["id"]
            if not key or key in expected:
                raise ValueError(f"Missing or duplicate ID: {key!r}")
            expected.add(key)
            doc = prepare_document(article, vector)
            stats[doc["geopoint_source"]] += 1
            stats["approximated"] += doc["date"] != article["date"]
            stats["missing_date"] += doc["date"] is None
            stats["vectors"] += vector is not None
            actions.append({"_index": index, "_id": key, "_source": doc})
        stats["parsed"] += len(batch)
        for ok, item in streaming_bulk(
            es,
            actions,
            chunk_size=bulk_size,
            raise_on_error=False,
            raise_on_exception=False,
        ):
            stats["indexed" if ok else "failed"] += 1
            if not ok:
                failure = item["index"]
                LOG.error(
                    "Bulk failure NEWID=%s: %s",
                    failure.get("_id"),
                    failure.get("error"),
                )
        print(
            f"{index}: {stats['indexed']} indexed, {stats['failed']} failed, {perf_counter() - start:.1f}s",
            flush=True,
        )
    es.indices.refresh(index=index)
    actual = {hit["_id"] for hit in scan(es, index=index, query={"_source": False})}
    count = es.count(index=index)["count"]
    if (
        stats["failed"]
        or not count
        or count != stats["parsed"]
        or actual != expected
        or (limit is None and actual != {str(i) for i in range(1, 21579)})
    ):
        raise RuntimeError(
            f"Integrity failure: {stats}, count={count}, ID differences={sorted(expected ^ actual)[:10]}"
        )
    seconds = perf_counter() - start
    print(
        dict(stats),
        "unique",
        len(actual),
        "seconds",
        seconds,
        "docs/s",
        count / seconds,
    )
    return stats
