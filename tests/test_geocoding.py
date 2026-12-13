import json
import sqlite3

import pytest
from geopy.exc import GeocoderServiceError
from geopy.location import Location

from src import geocoding
from src.geocoding import geocode_mention_online, geocode_mentions


def mention(text, label="GPE"):
    return {"text": text, "label": label}


@pytest.mark.parametrize(
    ("latitude", "longitude", "valid"),
    [
        (0.0, 0.0, True),
        (90.0, 180.0, True),
        (-90.0, -180.0, True),
        (90.01, 0.0, False),
        (0.0, 180.01, False),
        (float("nan"), 0.0, False),
        (0.0, float("inf"), False),
        (None, 0.0, False),
    ],
)
def test_coordinate_ranges_are_validated(latitude, longitude, valid):
    assert geocoding._valid_coordinates(latitude, longitude) is valid


def test_iso_alpha2_codes_are_validated_and_normalized(tmp_path):
    (record,) = geocode_mentions(
        [mention("U.S.")], cache_path=tmp_path / "places.sqlite3"
    )
    assert record["country"] == "US"
    assert record["resolved"] is True
    assert record["coordinate_basis"] == "country_capital"
    assert record["location"] == {"lat": 38.89511, "lon": -77.03637}
    assert geocoding._valid_country("US")
    assert not geocoding._valid_country("USA")
    assert not geocoding._valid_country("ZZ")


def test_resolves_countries_and_salvador_using_context(tmp_path):
    mentions = [mention("Salvador"), mention("Brazil")]
    results = geocode_mentions(
        mentions,
        title="Salvador, Brazil",
        content="The article discusses Salvador in Brazil.",
        cache_path=tmp_path / "places.sqlite3",
    )
    assert results[0]["location"] == {"lat": -12.97563, "lon": -38.49096}
    assert results[0]["country"] == "BR"
    assert results[0]["coordinate_basis"] == "city"
    assert results[1]["country"] == "BR"
    assert results[1]["coordinate_basis"] == "country_capital"
    assert all(result["resolved"] for result in results)


def test_el_salvador_is_a_country_and_unresolved_facilities_are_preserved(tmp_path):
    records = geocode_mentions(
        [mention("El Salvador"), mention("Golden Gate Bridge", "FAC")],
        cache_path=tmp_path / "places.sqlite3",
    )
    assert records[0]["country"] == "SV"
    assert records[0]["coordinate_basis"] == "country_capital"
    assert records[1] == {
        "text": "Golden Gate Bridge",
        "label": "FAC",
        "location": None,
        "country": None,
        "resolved": False,
        "coordinate_basis": None,
    }


def test_georgia_stays_ambiguous_without_context(tmp_path):
    (record,) = geocode_mentions(
        [mention("Georgia")], cache_path=tmp_path / "places.sqlite3"
    )
    assert record["location"] is None
    assert record["country"] is None
    assert record["resolved"] is False


@pytest.mark.parametrize(
    ("text", "country", "resolved"),
    [
        ("Georgia, United States, Atlanta", "US", False),
        ("Georgia, Tbilisi", "GE", True),
    ],
)
def test_georgia_is_disambiguated_from_context(tmp_path, text, country, resolved):
    mentions = [mention("Georgia")]
    if "Atlanta" in text:
        mentions.append(mention("Atlanta"))
    if "Tbilisi" in text:
        mentions.append(mention("Tbilisi"))
    if "United States" in text:
        mentions.append(mention("United States"))
    results = geocode_mentions(
        mentions,
        title=text,
        content=text,
        cache_path=tmp_path / f"{country}.sqlite3",
    )
    georgia = results[0]
    assert georgia["country"] == country
    assert georgia["resolved"] is resolved
    if not resolved:
        assert georgia["location"] is None


def test_unknown_place_is_kept_as_unresolved_json(tmp_path):
    (record,) = geocode_mentions(
        [mention("Uncatalogued Place QXZ")],
        cache_path=tmp_path / "places.sqlite3",
    )
    assert record["location"] is None
    assert record["country"] is None
    assert record["resolved"] is False
    json.dumps(record)


def test_candidate_cache_persists_and_context_selection_is_not_cached(
    tmp_path, monkeypatch
):
    cache_path = tmp_path / "places.sqlite3"
    place = mention("Salvador")
    brazil = geocode_mentions(
        [place], title="Salvador, Brazil", cache_path=cache_path
    )[0]
    spain = geocode_mentions(
        [place], title="Salvador, Spain", cache_path=cache_path
    )[0]
    assert (brazil["country"], spain["country"]) == ("BR", "ES")

    def cache_only(text, label):
        raise AssertionError(f"candidate lookup missed SQLite for {text} ({label})")

    monkeypatch.setattr(geocoding, "_offline_candidates", cache_only)
    repeated = geocode_mentions(
        [place], title="Salvador, Brazil", cache_path=cache_path
    )[0]
    assert repeated == brazil


def test_same_name_keeps_distinct_candidates_in_persistent_cache(tmp_path):
    cache_path = tmp_path / "places.sqlite3"
    record = geocode_mentions(
        [mention("Georgia")], cache_path=cache_path
    )[0]
    assert record["resolved"] is False
    with sqlite3.connect(cache_path) as connection:
        encoded = connection.execute(
            "SELECT candidates FROM candidate_cache "
            "WHERE provider = ? AND query = ? AND label = ?",
            (geocoding.OFFLINE_PROVIDER, "georgia", "GPE"),
        ).fetchone()[0]
    candidates = json.loads(encoded)
    assert {candidate["country"] for candidate in candidates} == {"GE", "US"}
    assert len({candidate["geonameid"] for candidate in candidates}) == 2


def test_repeated_mentions_share_cache_but_keep_output_order(tmp_path, caplog):
    repeated = [mention("Uruguay"), mention("Uruguay")]
    with caplog.at_level("DEBUG", logger="src.geocoding"):
        records = geocode_mentions(
            repeated, cache_path=tmp_path / "places.sqlite3"
        )
    assert [record["text"] for record in records] == ["Uruguay", "Uruguay"]
    assert all(record["resolved"] for record in records)
    assert "Geocoding cache hit: Uruguay" in caplog.text


def test_online_candidate_success_uses_geopy_result_without_network(
    tmp_path, monkeypatch
):
    result = Location(
        "Golden Gate Bridge",
        (37.8199, -122.4783),
        {
            "address": {"country_code": "us"},
            "display_name": "Golden Gate Bridge, United States",
            "name": "Golden Gate Bridge",
            "osm_type": "way",
            "osm_id": 123,
        },
    )
    def return_result(text, **options):
        assert text == "Golden Gate Bridge"
        assert options["limit"] == 10
        return [result]

    monkeypatch.setattr(geocoding, "_nominatim_request", lambda: return_result)
    record = geocode_mention_online(
        mention("Golden Gate Bridge", "FAC"),
        title="Golden Gate Bridge, United States",
        cache_path=tmp_path / "places.sqlite3",
    )
    assert record == {
        "text": "Golden Gate Bridge",
        "label": "FAC",
        "location": {"lat": 37.8199, "lon": -122.4783},
        "country": "US",
        "resolved": True,
        "coordinate_basis": "nominatim",
    }


def test_online_failure_is_not_cached_and_valid_negative_is_cached(
    tmp_path, monkeypatch, caplog
):
    cache_path = tmp_path / "places.sqlite3"
    calls = 0

    def unavailable(query, **options):
        raise GeocoderServiceError(f"service unavailable for {query}, limit={options['limit']}")

    monkeypatch.setattr(geocoding, "_nominatim_request", lambda: unavailable)
    with caplog.at_level("WARNING", logger="src.geocoding"):
        failed = geocode_mention_online(
            mention("Unknown Facility", "FAC"), cache_path=cache_path
        )
    assert failed["resolved"] is False
    assert "Nominatim lookup failed" in caplog.text
    with sqlite3.connect(cache_path) as connection:
        assert connection.execute(
            "SELECT count(*) FROM candidate_cache WHERE provider = 'nominatim'"
        ).fetchone()[0] == 0

    def no_results(query, **options):
        nonlocal calls
        assert query == "Unknown Facility"
        assert options["limit"] == 10
        calls += 1
        return []

    monkeypatch.setattr(geocoding, "_nominatim_request", lambda: no_results)
    for _ in range(2):
        record = geocode_mention_online(
            mention("Unknown Facility", "FAC"), cache_path=cache_path
        )
        assert record["resolved"] is False
    assert calls == 1
