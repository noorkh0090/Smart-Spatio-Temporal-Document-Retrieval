"""Resolve geographic mentions using an offline GeoNames cache."""

import json
import logging
import math
import re
import sqlite3
import unicodedata
from collections import Counter
from collections.abc import Sequence
from functools import lru_cache
from pathlib import Path
from typing import Literal, TypedDict

import geonamescache
from geopy.exc import GeocoderServiceError
from geopy.extra.rate_limiter import RateLimiter
from geopy.geocoders import Nominatim
from geopy.location import Location

from src.geographic import GeographicLabel, GeographicMention

logger = logging.getLogger(__name__)
DEFAULT_CACHE_PATH = Path(__file__).resolve().parents[1] / "cache" / "geocoding.sqlite3"
CandidateKind = Literal["city", "country", "state", "nominatim"]
CoordinateBasis = Literal["city", "country_capital", "nominatim"]
OFFLINE_PROVIDER = f"geonamescache-{geonamescache.__version__}"


class _Candidate(TypedDict):
    kind: CandidateKind
    name: str
    country: str | None
    latitude: float | None
    longitude: float | None
    coordinate_basis: CoordinateBasis | None
    geonameid: str
    match: Literal["name", "alternate", "code"]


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


def _normalize(value: str) -> str:
    value = unicodedata.normalize("NFKD", unicodedata.normalize("NFKC", value))
    value = "".join(character for character in value if not unicodedata.combining(character))
    value = value.casefold()
    return " ".join(re.sub(r"[^\w]+", " ", value).split())


@lru_cache(maxsize=1)
def _gazetteer() -> tuple[dict[str, list[_Candidate]], set[str], dict[str, str]]:
    data = geonamescache.GeonamesCache(min_city_population=5000)
    countries = data.get_countries()
    iso_codes = {country["iso"].upper() for country in countries.values()}
    index: dict[str, dict[tuple[str, str], _Candidate]] = {}
    capital_cities: dict[tuple[str, str], list[dict]] = {}

    def add(name: str, candidate: _Candidate, match: Literal["name", "alternate", "code"]) -> None:
        key = _normalize(name)
        if not key:
            return
        identity = (candidate["kind"], candidate["geonameid"])
        entries = index.setdefault(key, {})
        existing = entries.get(identity)
        if existing is None or (match == "name" and existing["match"] != "name"):
            entries[identity] = candidate | {"match": match}

    for city in data.get_cities().values():
        code = city["countrycode"].upper()
        if code not in iso_codes:
            continue
        capital_cities.setdefault((_normalize(city["name"]), code), []).append(city)
        candidate: _Candidate = {
            "kind": "city",
            "name": city["name"],
            "country": code,
            "latitude": float(city["latitude"]),
            "longitude": float(city["longitude"]),
            "coordinate_basis": "city",
            "geonameid": str(city["geonameid"]),
            "match": "name",
        }
        add(city["name"], candidate, "name")
        for alternate in city["alternatenames"]:
            add(alternate, candidate, "alternate")

    country_aliases: dict[str, set[str]] = {}
    for country in countries.values():
        code = country["iso"].upper()
        capitals = capital_cities.get((_normalize(country["capital"]), code), [])
        if code == "US":
            capitals = [city for city in capitals if city["admin1code"] == "DC"]
        capital = capitals[0] if len(capitals) == 1 else None
        candidate = {
            "kind": "country",
            "name": country["name"],
            "country": code,
            "latitude": float(capital["latitude"]) if capital else None,
            "longitude": float(capital["longitude"]) if capital else None,
            "coordinate_basis": "country_capital" if capital else None,
            "geonameid": str(country["geonameid"]),
            "match": "name",
        }
        add(country["name"], candidate, "name")
        for alias in (country["iso"], country["iso3"], " ".join(country["iso"])):
            add(alias, candidate, "code")
        add(country["capital"], candidate, "alternate")
        country_aliases.setdefault(_normalize(country["name"]), set()).add(code)

    for state in data.get_us_states().values():
        add(
            state["name"],
            {
                "kind": "state",
                "name": state["name"],
                "country": "US",
                "latitude": None,
                "longitude": None,
                "coordinate_basis": None,
                "geonameid": str(state["geonameid"]),
                "match": "name",
            },
            "name",
        )

    country_names = {
        alias: next(iter(codes))
        for alias, codes in country_aliases.items()
        if alias and len(codes) == 1
    }
    return (
        {
            name: sorted(
                entries.values(),
                key=lambda item: (
                    item["kind"],
                    item["name"].casefold(),
                    item["country"] or "",
                    item["geonameid"],
                ),
            )
            for name, entries in index.items()
        },
        iso_codes,
        country_names,
    )


def _valid_coordinates(latitude: float | None, longitude: float | None) -> bool:
    return (
        isinstance(latitude, (int, float))
        and isinstance(longitude, (int, float))
        and math.isfinite(latitude)
        and math.isfinite(longitude)
        and -90 <= latitude <= 90
        and -180 <= longitude <= 180
    )


def _valid_country(country: str | None) -> bool:
    if country is None:
        return True
    _, iso_codes, _ = _gazetteer()
    return len(country) == 2 and country.upper() in iso_codes


def _offline_candidates(text: str, label: GeographicLabel) -> list[_Candidate]:
    index, _, _ = _gazetteer()
    if label == "FAC":
        return []
    return [
        candidate
        for candidate in index.get(_normalize(text), [])
        if candidate["kind"] in {"country", "state"}
        or candidate["kind"] == "city"
        and (label == "GPE" or candidate["match"] == "name")
    ]


def _database(path: str | Path | None) -> sqlite3.Connection:
    cache_path = Path(path) if path is not None else DEFAULT_CACHE_PATH
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(cache_path)
    connection.execute(
        """CREATE TABLE IF NOT EXISTS candidate_cache (
            provider TEXT NOT NULL,
            query TEXT NOT NULL,
            label TEXT NOT NULL,
            candidates TEXT NOT NULL,
            PRIMARY KEY (provider, query, label)
        )"""
    )
    return connection


def _nominatim_query(text: str) -> list[Location] | None:
    try:
        results = _nominatim_request()(
            text, exactly_one=False, addressdetails=True, limit=10
        )
    except GeocoderServiceError as exc:
        logger.warning("Nominatim lookup failed for %r: %s", text, exc)
        return None
    if results is None:
        return []
    return results if isinstance(results, list) else [results]


@lru_cache(maxsize=1)
def _nominatim_request():
    geocoder = Nominatim(
        user_agent="smart-spatio-temporal-document-retrieval/1.0 (academic project)",
        timeout=10,
    )
    return RateLimiter(
        geocoder.geocode,
        min_delay_seconds=1.1,
        max_retries=0,
        swallow_exceptions=False,
    )


def _nominatim_candidates(text: str) -> list[_Candidate] | None:
    results = _nominatim_query(text)
    if results is None:
        return None
    _, iso_codes, _ = _gazetteer()
    candidates = []
    for result in results:
        raw = result.raw
        address = raw.get("address", {})
        code = address.get("country_code")
        country = code.upper() if isinstance(code, str) else None
        try:
            latitude = float(result.latitude)
            longitude = float(result.longitude)
        except (TypeError, ValueError):
            continue
        if not _valid_coordinates(latitude, longitude):
            continue
        if not _valid_country(country) or (country and country not in iso_codes):
            country = None
        candidates.append(
            {
                "kind": "nominatim",
                "name": raw.get("name") or raw.get("display_name", text),
                "country": country,
                "latitude": latitude,
                "longitude": longitude,
                "coordinate_basis": "nominatim",
                "geonameid": f"{raw.get('osm_type', '')}:{raw.get('osm_id', '')}",
                "match": "name",
            }
        )
    return candidates


def _cached_candidates(
    connection: sqlite3.Connection,
    provider: str,
    text: str,
    label: GeographicLabel,
) -> list[_Candidate] | None:
    query = _normalize(text)
    row = connection.execute(
        "SELECT candidates FROM candidate_cache "
        "WHERE provider = ? AND query = ? AND label = ?",
        (provider, query, label),
    ).fetchone()
    if row:
        logger.debug("Geocoding cache hit: %s [%s]", text, provider)
        return json.loads(row[0])

    logger.debug("Geocoding cache miss: %s [%s]", text, provider)
    if provider == OFFLINE_PROVIDER:
        candidates = _offline_candidates(text, label)
    elif provider == "nominatim":
        candidates = _nominatim_candidates(text)
    else:
        raise ValueError(f"Unknown geocoding provider: {provider}")
    if candidates is None:
        return None
    connection.execute(
        "INSERT INTO candidate_cache (provider, query, label, candidates) "
        "VALUES (?, ?, ?, ?)",
        (provider, query, label, json.dumps(candidates, ensure_ascii=False)),
    )
    connection.commit()
    return candidates


def _context_cues(
    text: str,
    mentions: Sequence[GeographicMention],
    context: str,
    connection: sqlite3.Connection,
    provider: str,
) -> tuple[str | None, str | None]:
    context_provider = OFFLINE_PROVIDER if provider == "nominatim" else provider
    _, _, country_names = _gazetteer()
    other_context = re.sub(re.escape(text), " ", context, flags=re.IGNORECASE)
    normalized_context = f" {_normalize(other_context)} "
    country_scores: Counter[str] = Counter()
    for alias, code in country_names.items():
        if alias and f" {alias} " in normalized_context:
            country_scores[code] += 2

    for mention in mentions:
        if mention["text"].casefold() == text.casefold():
            continue
        candidates = _cached_candidates(
            connection, context_provider, mention["text"], mention["label"]
        ) or []
        codes = {candidate["country"] for candidate in candidates if candidate["country"]}
        if len(codes) == 1:
            country_scores[codes.pop()] += 1

    country = None
    if country_scores:
        highest = max(country_scores.values())
        winners = [code for code, score in country_scores.items() if score == highest]
        if len(winners) == 1:
            country = winners[0]

    nearby = re.search(re.escape(text), context, flags=re.IGNORECASE)
    type_hint = None
    if nearby:
        area = context[max(0, nearby.start() - 32) : nearby.end() + 32].casefold()
        if re.search(r"\bstate\b", area) and not re.search(r"\bcountry\b", area):
            type_hint = "state"
        elif re.search(r"\bcountry\b", area) and not re.search(r"\bstate\b", area):
            type_hint = "country"
    return country, type_hint


def _select_candidate(
    text: str,
    candidates: list[_Candidate],
    mentions: Sequence[GeographicMention],
    context: str,
    connection: sqlite3.Connection,
    provider: str,
) -> _Candidate | None:
    if not candidates:
        return None
    code_matches = [candidate for candidate in candidates if candidate["match"] == "code"]
    if len(code_matches) == 1:
        return code_matches[0]

    country, type_hint = _context_cues(text, mentions, context, connection, provider)
    canonical = [candidate for candidate in candidates if candidate["match"] == "name"]
    if len({candidate["kind"] for candidate in canonical}) == 1:
        candidates = canonical
    if type_hint:
        hinted = [candidate for candidate in candidates if candidate["kind"] == type_hint]
        if len(hinted) == 1:
            return hinted[0]
        if hinted:
            candidates = hinted
    if country:
        matching = [candidate for candidate in candidates if candidate["country"] == country]
        if len(matching) == 1:
            return matching[0]
        if matching:
            candidates = matching
    if not type_hint and not country:
        country_names = [
            candidate
            for candidate in candidates
            if candidate["kind"] == "country" and candidate["match"] == "name"
        ]
        state_names = [
            candidate
            for candidate in candidates
            if candidate["kind"] == "state" and candidate["match"] == "name"
        ]
        if len(country_names) == 1 and not state_names:
            return country_names[0]
    return candidates[0] if len(candidates) == 1 else None


def _make_record(
    mention: GeographicMention,
    candidates: list[_Candidate],
    selected: _Candidate | None,
) -> Georeference:
    possible = [selected] if selected is not None else candidates
    all_countries = {
        candidate["country"]
        for candidate in possible
        if candidate["country"] and _valid_country(candidate["country"])
    }
    country = next(iter(all_countries)) if len(all_countries) == 1 else None
    if (
        selected is not None
        and _valid_country(selected["country"])
        and _valid_coordinates(selected["latitude"], selected["longitude"])
    ):
        return {
            "text": mention["text"],
            "label": mention["label"],
            "location": {
                "lat": float(selected["latitude"]),
                "lon": float(selected["longitude"]),
            },
            "country": country,
            "resolved": True,
            "coordinate_basis": selected["coordinate_basis"],
        }
    return {
        "text": mention["text"],
        "label": mention["label"],
        "location": None,
        "country": country,
        "resolved": False,
        "coordinate_basis": None,
    }


def _resolve(
    mention: GeographicMention,
    mentions: Sequence[GeographicMention],
    context: str,
    connection: sqlite3.Connection,
    provider: str,
) -> Georeference:
    candidates = _cached_candidates(
        connection, provider, mention["text"], mention["label"]
    )
    if candidates is None:
        candidates = []
    selected = _select_candidate(
        mention["text"], candidates, mentions, context, connection, provider
    )
    return _make_record(mention, candidates, selected)


def geocode_mentions(
    mentions: Sequence[GeographicMention],
    *,
    title: str = "",
    content: str = "",
    dateline: str = "",
    cache_path: str | Path | None = None,
) -> list[Georeference]:
    """Resolve mentions offline, retaining repetitions and unresolved records.

    Place candidates are cached by normalized mention and NER label. Context is
    used only to select among cached candidates; it never changes the cache key.
    """
    context = "\n".join((title, content, dateline, *(item["text"] for item in mentions)))
    with _database(cache_path) as connection:
        return [
            _resolve(mention, mentions, context, connection, OFFLINE_PROVIDER)
            for mention in mentions
        ]


def geocode_mention_online(
    mention: GeographicMention,
    *,
    title: str = "",
    content: str = "",
    dateline: str = "",
    nearby_mentions: Sequence[GeographicMention] = (),
    cache_path: str | Path | None = None,
) -> Georeference:
    """Resolve one explicitly requested place with Nominatim; never batch online."""
    mentions = (mention, *nearby_mentions)
    context = "\n".join(
        (title, content, dateline, *(item["text"] for item in mentions))
    )
    with _database(cache_path) as connection:
        return _resolve(mention, mentions, context, connection, "nominatim")
