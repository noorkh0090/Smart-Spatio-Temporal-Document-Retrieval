"""Resolve geographic mentions offline using PyWorldAtlas and an SQLite cache."""

import json
import logging
import math
import re
import sqlite3
from collections import Counter
from collections.abc import Sequence
from contextlib import closing
from functools import lru_cache
from pathlib import Path
from typing import Literal, TypedDict

import pyworldatlas
from pyworldatlas import Atlas
from pyworldatlas._normalization import normalize_name

from src.geographic import GeographicLabel, GeographicMention

logger = logging.getLogger(__name__)
DEFAULT_CACHE_PATH = Path(__file__).resolve().parents[1] / "cache" / "geocoding.sqlite3"
ATLAS_CACHE_DIR = DEFAULT_CACHE_PATH.parent / "pyworldatlas"
CACHE_PROVIDER = f"pyworldatlas-{pyworldatlas.__version__}-v1"

CoordinateBasis = Literal[
    "city", "country_representative", "admin_region", "natural_feature", "landmark"
]
GeoreferenceSource = Literal["title", "content", "query"]

_MIN_CITY_POP = 5000
_ACRONYMS = {
    "u.s.": "US", "u.s.a.": "US", "usa": "US",
    "u.k.": "GB", "uk": "GB", "u.a.e.": "AE", "uae": "AE", "drc": "CD",
}


class GeoPoint(TypedDict):
    lat: float
    lon: float


class Georeference(TypedDict):
    text: str
    label: GeographicLabel
    location: GeoPoint | None
    country: str | None
    resolved: bool
    coordinate_basis: CoordinateBasis | None
    source: GeoreferenceSource


def _clean_query(text: str) -> str:
    cleaned = text.strip().rstrip("/,;:")
    return cleaned[:-2].strip() if cleaned.endswith(("'s", "\u2019s")) else cleaned


def _valid_coordinates(latitude: float | None, longitude: float | None) -> bool:
    return (
        isinstance(latitude, (int, float))
        and isinstance(longitude, (int, float))
        and not isinstance(latitude, bool)
        and not isinstance(longitude, bool)
        and math.isfinite(latitude)
        and math.isfinite(longitude)
        and -90 <= latitude <= 90
        and -180 <= longitude <= 180
    )


@lru_cache(maxsize=1)
def _country_metadata() -> tuple[set[str], dict[str, str]]:
    """Load valid ISO alpha-2 codes and unambiguous multi-character country aliases."""
    ATLAS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    with Atlas(data_dir=ATLAS_CACHE_DIR) as atlas:
        iso_codes = {c.codes.alpha2.upper() for c in atlas.countries()}
        aliases: dict[str, set[str]] = {}
        rows = atlas._db.connection.execute(
            "SELECT c.alpha2, cn.normalized_name FROM country_name cn "
            "JOIN country c ON c.id = cn.country_id"
        ).fetchall()
        for alpha2, norm in rows:
            if norm and len(norm) >= 4:
                aliases.setdefault(norm, set()).add(alpha2.upper())
        for row in atlas._places()[0].execute(
            "SELECT country, name, english FROM place "
            "WHERE code LIKE 'A.PCL%' OR code = 'A.TERR'"
        ).fetchall():
            code = (row["country"] or "").upper()
            if not code:
                continue
            iso_codes.add(code)
            for label in (row["name"], row["english"]):
                if label and len(norm := normalize_name(label)) >= 4:
                    aliases.setdefault(norm, set()).add(code)
    unique = {alias: next(iter(codes)) for alias, codes in aliases.items() if len(codes) == 1}
    return iso_codes, unique


def _valid_country(country: str | None) -> bool:
    if country is None:
        return True
    iso_codes, _ = _country_metadata()
    return len(country) == 2 and country.upper() in iso_codes


def _classify(code: str) -> tuple[str, CoordinateBasis] | None:
    if code.startswith("A.PCL") or code == "A.TERR":
        return "country", "country_representative"
    if code == "A.ADM1":
        return "admin1", "admin_region"
    if code.startswith("A.ADM"):
        return "admin2", "admin_region"
    if code == "P.PPLC":
        return "capital", "city"
    if code == "P.PPLX":
        return "neighborhood", "city"
    if code.startswith("P.PPL"):
        return "city", "city"
    if code.startswith(("H.CNL", "S.")) or code in {"H.DAM", "L.PRK"}:
        return "landmark", "landmark"
    if code.startswith(("H.", "T.", "L.")):
        return "natural_feature", "natural_feature"
    return None


def _add_candidate(
    candidates: list[dict],
    seen: set[tuple[str, str | None, float, float]],
    name: str,
    code: str,
    cc: str,
    lat: float,
    lon: float,
    pop: int | None,
) -> None:
    classified = _classify(code)
    if classified is None or not _valid_coordinates(lat, lon):
        return
    kind, basis = classified
    country = cc.upper() if cc and _valid_country(cc.upper()) else None
    sig = (kind, country, round(lat, 4), round(lon, 4))
    if sig not in seen:
        seen.add(sig)
        candidates.append({
            "kind": kind, "name": name, "country": country,
            "latitude": float(lat), "longitude": float(lon),
            "coordinate_basis": basis, "population": pop,
        })


def _lookup_candidates(atlas: Atlas, text: str, label: GeographicLabel) -> list[dict]:
    cleaned = _clean_query(text)
    key = normalize_name(cleaned)
    if not key:
        return []
    if len(cleaned) < 3 and cleaned.casefold() not in _ACRONYMS and cleaned != "US":
        return []

    _, aliases = _country_metadata()
    candidates: list[dict] = []
    seen: set[tuple[str, str | None, float, float]] = set()

    # Match explicit country names and acronyms only (never arbitrary 2-letter codes).
    country_code = _ACRONYMS.get(cleaned.casefold()) or ("US" if cleaned == "US" else aliases.get(key))
    if country_code and label in {"GPE", "LOC"}:
        pcl = atlas._places()[0].execute(
            "SELECT name, code, country, latitude, longitude, population FROM place "
            "WHERE country = ? AND (code LIKE 'A.PCL%' OR code = 'A.TERR') ORDER BY fame DESC LIMIT 1",
            (country_code,),
        ).fetchone()
        if pcl:
            _add_candidate(candidates, seen, pcl["name"], pcl["code"], pcl["country"], pcl["latitude"], pcl["longitude"], pcl["population"])

    for p in atlas.search_places(cleaned, limit=50):
        name_match = normalize_name(p.name) == key
        if not (name_match or normalize_name(p.english_name) == key):
            continue
        if p.feature_code.startswith(("A.ADM2", "A.ADM3", "A.ADM4")) and not name_match:
            continue
        if p.feature_code == "P.PPL" and (p.population or 0) < _MIN_CITY_POP:
            continue
        _add_candidate(candidates, seen, p.name, p.feature_code, p.country_code, p.coordinates.latitude, p.coordinates.longitude, p.population)

    if label == "FAC":
        return [c for c in candidates if c["kind"] == "landmark"]
    if label == "LOC":
        return [
            c for c in candidates
            if c["kind"] in {"natural_feature", "admin1", "country", "capital"}
            or (c["kind"] == "city" and (c["population"] or 0) >= 50_000)
        ]
    gpe = [c for c in candidates if c["kind"] in {"country", "admin1", "admin2", "capital", "city", "neighborhood"}]
    return gpe if gpe else [c for c in candidates if c["kind"] == "natural_feature"]


def _load_candidates(
    mentions: Sequence[GeographicMention], cache_path: str | Path | None
) -> dict[tuple[str, GeographicLabel], list[dict]]:
    path = Path(cache_path) if cache_path is not None else DEFAULT_CACHE_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    distinct: dict[tuple[str, GeographicLabel], str] = {}
    for mention in mentions:
        distinct.setdefault((normalize_name(_clean_query(mention["text"])), mention["label"]), mention["text"])

    results: dict[tuple[str, GeographicLabel], list[dict]] = {}
    misses: list[tuple[str, GeographicLabel, str]] = []
    with closing(sqlite3.connect(path)) as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS candidate_cache ("
            "provider TEXT NOT NULL, query TEXT NOT NULL, label TEXT NOT NULL, "
            "candidates TEXT NOT NULL, PRIMARY KEY (provider, query, label))"
        )
        for (key, label), raw in distinct.items():
            row = conn.execute(
                "SELECT candidates FROM candidate_cache WHERE provider = ? AND query = ? AND label = ?",
                (CACHE_PROVIDER, key, label),
            ).fetchone()
            if row is not None:
                logger.debug("Geocoding cache hit: %s (%s)", raw, label)
                results[(key, label)] = json.loads(row[0])
            else:
                logger.debug("Geocoding cache miss: %s (%s)", raw, label)
                misses.append((key, label, raw))

        if misses:
            ATLAS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
            with Atlas(data_dir=ATLAS_CACHE_DIR) as atlas:
                for key, label, raw in misses:
                    found = _lookup_candidates(atlas, raw, label)
                    results[(key, label)] = found
                    conn.execute(
                        "INSERT OR REPLACE INTO candidate_cache VALUES (?, ?, ?, ?)",
                        (CACHE_PROVIDER, key, label, json.dumps(found, ensure_ascii=False)),
                    )
            conn.commit()
    return results


def _context_scores(
    mentions: Sequence[GeographicMention],
    candidate_map: dict[tuple[str, GeographicLabel], list[dict]],
    context: str,
) -> Counter[str]:
    _, aliases = _country_metadata()
    normalized = f" {normalize_name(context)} "
    scores: Counter[str] = Counter()
    for alias, code in aliases.items():
        if f" {alias} " in normalized:
            scores[code] += 2
    for token in re.findall(r"\bU\.S\.A?\.|\bU\.K\.|\bU\.A\.E\.|\b(?:US|USA|UK|UAE|DRC)\b", context):
        code = _ACRONYMS.get(token.casefold()) or ("US" if token == "US" else None)
        if code:
            scores[code] += 2
    for mention in mentions:
        key = (normalize_name(_clean_query(mention["text"])), mention["label"])
        codes = {c["country"] for c in candidate_map.get(key, []) if c["country"]}
        if len(codes) == 1:
            scores[next(iter(codes))] += 1

    return scores


def _type_hint(text: str, context: str) -> str | None:
    match = re.search(re.escape(text), context, flags=re.IGNORECASE)
    if not match:
        return None
    window = context[max(0, match.start() - 32) : match.end() + 32].casefold()
    hints = [
        kind for kind, pat in (
            ("admin1", r"\b(?:state|province|prefecture)\b"),
            ("country", r"\bcountry\b"),
            ("city", r"\bcity\b"),
        )
        if re.search(pat, window)
    ]
    return hints[0] if len(hints) == 1 else None


def _select_candidate(
    mention: GeographicMention, candidates: list[dict], article_scores: Counter[str], context: str
) -> dict | None:
    if not candidates:
        return None

    if (
        normalize_name(mention["text"]) == "georgia"
        and re.search(r"\bTbilisi\b", context, flags=re.IGNORECASE)
    ):
        georgia = [c for c in candidates if c["country"] == "GE"]
        if len(georgia) == 1:
            return georgia[0]

    if hint := _type_hint(mention["text"], context):
        hinted = [
            c for c in candidates
            if (c["kind"] in {"capital", "city"} if hint == "city" else c["kind"] == hint)
        ]
        if len(hinted) == 1:
            return hinted[0]
        if hinted:
            candidates = hinted

    # Exclude this mention's own country/alias vote so ambiguous places (e.g. Georgia) cannot self-confirm.
    cleaned = _clean_query(mention["text"])
    norm_key = normalize_name(cleaned)
    _, aliases = _country_metadata()
    scores = article_scores.copy()
    own_codes = {c["country"] for c in candidates if c["country"]}
    if len(own_codes) == 1:
        own = next(iter(own_codes))
        scores[own] = max(0, scores[own] - 1)
    if norm_key in aliases:
        scores[aliases[norm_key]] = max(0, scores[aliases[norm_key]] - 2)
    if own_acr := _ACRONYMS.get(cleaned.casefold()):
        scores[own_acr] = max(0, scores[own_acr] - 2)

    if scores and (top := max(scores.values())) > 0:
        winners = [code for code, score in scores.items() if score == top]
        if len(winners) == 1:
            matching = [c for c in candidates if c["country"] == winners[0]]
            if len(matching) == 1:
                return matching[0]
            if matching:
                candidates = matching

    if len(candidates) == 1:
        return candidates[0]

    if mention["label"] == "GPE":
        countries = [c for c in candidates if c["kind"] == "country"]
        c_codes = {c["country"] for c in countries}
        if len(countries) == 1 and not any(c["kind"] == "admin1" and c["country"] not in c_codes for c in candidates):
            return countries[0]
    elif mention["label"] in {"LOC", "FAC"}:
        target = "natural_feature" if mention["label"] == "LOC" else "landmark"
        typed = [c for c in candidates if c["kind"] == target]
        if len(typed) == 1:
            return typed[0]

    # Secondary prominence heuristic: never override genuine equal-tier ambiguity.
    candidates = [c for c in candidates if c["kind"] != "neighborhood"] or candidates
    if len(candidates) == 1:
        return candidates[0]

    capitals = [c for c in candidates if c["kind"] == "capital"]
    cities = sorted(
        (c for c in candidates if c["kind"] in {"capital", "city"}),
        key=lambda c: c["population"] or 0,
        reverse=True,
    )
    if len(capitals) == 1:
        cap = capitals[0]
        rivals = [
            c for c in cities
            if c is not cap and c["country"] != cap["country"] and (c["population"] or 0) > (cap["population"] or 0) / 5
        ]
        if not rivals and not any(c["kind"] == "admin1" and c["country"] != cap["country"] for c in candidates):
            return cap

    if cities and (cities[0]["population"] or 0) >= 100_000:
        lead = cities[0]
        second_pop = cities[1]["population"] or 0 if len(cities) > 1 else 0
        same_country = len({c["country"] for c in candidates if c["country"]}) == 1
        other_admin = any(c["kind"] in {"country", "admin1"} and c["country"] != lead["country"] for c in candidates)
        if not other_admin and (same_country or (second_pop > 0 and (lead["population"] or 0) >= 10 * second_pop) or len(cities) == 1):
            return lead
    return None


def geocode_mentions(
    mentions: Sequence[GeographicMention],
    *,
    title: str = "",
    content: str = "",
    dateline: str = "",
    sources: Sequence[GeoreferenceSource] | None = None,
    cache_path: str | Path | None = None,
) -> list[Georeference]:
    """Resolve mentions offline, retaining repetitions, provenance, and unresolved records."""
    if sources is not None and len(sources) != len(mentions):
        raise ValueError("sources must match mentions in length")
    if not mentions:
        return []

    mention_sources = sources or ("query",) * len(mentions)
    context = "\n".join((title, content, dateline, *(m["text"] for m in mentions)))
    candidate_map = _load_candidates(mentions, cache_path)
    article_scores = _context_scores(mentions, candidate_map, context)

    records: list[Georeference] = []
    for mention, source in zip(mentions, mention_sources, strict=True):
        key = (normalize_name(_clean_query(mention["text"])), mention["label"])
        candidates = candidate_map.get(key, [])
        selected = _select_candidate(mention, candidates, article_scores, context)
        pool = [selected] if selected is not None else candidates
        countries = {c["country"] for c in pool if c["country"] and _valid_country(c["country"])}
        country = next(iter(countries)) if len(countries) == 1 else None
        resolved = selected is not None and _valid_coordinates(selected["latitude"], selected["longitude"])
        records.append({
            "text": mention["text"],
            "label": mention["label"],
            "location": {"lat": selected["latitude"], "lon": selected["longitude"]} if resolved else None,
            "country": country,
            "resolved": resolved,
            "coordinate_basis": selected["coordinate_basis"] if resolved else None,
            "source": source,
        })
    return records
