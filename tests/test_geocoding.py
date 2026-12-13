import json
import sqlite3

import pytest

from src import geocoding
from src.geocoding import geocode_mentions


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
        (True, 0.0, False),
    ],
)
def test_coordinate_ranges_are_validated(latitude, longitude, valid):
    assert geocoding._valid_coordinates(latitude, longitude) is valid


def test_iso_alpha2_codes_and_country_representative_points(tmp_path):
    (record,) = geocode_mentions(
        [mention("U.S.")], cache_path=tmp_path / "places.sqlite3"
    )
    assert record["country"] == "US"
    assert record["resolved"] is True
    assert record["coordinate_basis"] == "country_representative"
    assert record["location"] == {"lat": 39.76, "lon": -98.5}
    assert record["source"] == "query"
    assert geocoding._valid_country("US")
    assert not geocoding._valid_country("USA")
    assert not geocoding._valid_country("ZZ")


@pytest.mark.parametrize(
    ("text", "label", "expected_country", "expected_basis"),
    [
        ("Bahia", "LOC", "BR", "admin_region"),
        ("Brazil", "GPE", "BR", "country_representative"),
        ("El Salvador", "GPE", "SV", "country_representative"),
        ("New York", "GPE", "US", "city"),
        ("Persian Gulf", "LOC", None, "natural_feature"),
        ("London", "GPE", "GB", "city"),
        ("Tokyo", "GPE", "JP", "city"),
        ("Golden Gate Bridge", "FAC", "US", "landmark"),
    ],
)
def test_priority_geographic_examples_resolve_with_provenance(
    tmp_path, text, label, expected_country, expected_basis
):
    (record,) = geocode_mentions(
        [mention(text, label)],
        title=text,
        cache_path=tmp_path / "places.sqlite3",
    )
    assert record["resolved"] is True
    assert record["country"] == expected_country
    assert record["coordinate_basis"] == expected_basis
    assert record["location"] is not None


def test_new_york_state_hint_selects_admin_region(tmp_path):
    (record,) = geocode_mentions(
        [mention("New York")],
        title="Upstate New York state budget",
        cache_path=tmp_path / "places.sqlite3",
    )
    assert record["country"] == "US"
    assert record["coordinate_basis"] == "admin_region"
    assert record["location"] == {"lat": 43.0, "lon": -75.5}


def test_salvador_brazil_vs_el_salvador_and_spain(tmp_path):
    cache_path = tmp_path / "places.sqlite3"
    br_results = geocode_mentions(
        [mention("Salvador"), mention("Brazil")],
        title="Salvador, Brazil",
        content="Showers in Bahia and Salvador, Brazil.",
        cache_path=cache_path,
    )
    assert br_results[0]["country"] == "BR"
    assert br_results[0]["coordinate_basis"] == "city"
    assert br_results[0]["location"] == {"lat": -12.976, "lon": -38.491}
    assert br_results[1]["country"] == "BR"
    assert br_results[1]["coordinate_basis"] == "country_representative"

    (sv_record,) = geocode_mentions([mention("El Salvador")], cache_path=cache_path)
    assert sv_record["country"] == "SV"
    assert sv_record["coordinate_basis"] == "country_representative"


def test_georgia_stays_ambiguous_without_context_and_resolves_with_context(tmp_path):
    (bare,) = geocode_mentions(
        [mention("Georgia")],
        title="Georgia",
        content="Georgia",
        cache_path=tmp_path / "bare.sqlite3",
    )
    assert bare == {
        "text": "Georgia",
        "label": "GPE",
        "location": None,
        "country": None,
        "resolved": False,
        "coordinate_basis": None,
        "source": "query",
    }

    (us_state,) = geocode_mentions(
        [mention("Georgia"), mention("United States"), mention("Atlanta")][:1],
        title="Georgia, United States, Atlanta",
        cache_path=tmp_path / "us.sqlite3",
    )
    assert us_state["country"] == "US"
    assert us_state["resolved"] is True
    assert us_state["coordinate_basis"] == "admin_region"
    assert us_state["location"] == {"lat": 32.75, "lon": -83.5}

    (country_ge,) = geocode_mentions(
        [mention("Georgia")],
        title="Georgia, Tbilisi",
        cache_path=tmp_path / "ge.sqlite3",
    )
    assert country_ge["country"] == "GE"
    assert country_ge["resolved"] is True
    assert country_ge["coordinate_basis"] == "country_representative"
    assert country_ge["location"] == {"lat": 42.0, "lon": 43.5}


@pytest.mark.parametrize(
    ("text", "label"),
    [
        ("Toledo", "GPE"),
        ("Uncatalogued Place QXZ", "GPE"),
        ("Yates Field", "FAC"),
        ("Gulf", "LOC"),
        ("Tower", "FAC"),
    ],
)
def test_ambiguous_and_unknown_locations_remain_unresolved(tmp_path, text, label):
    (record,) = geocode_mentions(
        [mention(text, label)], cache_path=tmp_path / "places.sqlite3"
    )
    assert record["resolved"] is False
    assert record["location"] is None
    assert record["coordinate_basis"] is None
    json.dumps(record)


def test_ordinary_words_and_cities_are_not_treated_as_country_codes(tmp_path):
    cache_path = tmp_path / "places.sqlite3"
    false_codes = [mention(w) for w in ("us", "In", "in", "At", "It", "Is", "La", "Or")]
    for record in geocode_mentions(false_codes, cache_path=cache_path):
        assert record["country"] is None
        assert record["resolved"] is False

    nice, lima = geocode_mentions(
        [mention("Nice"), mention("Lima")], cache_path=cache_path
    )
    assert (nice["country"], nice["coordinate_basis"]) == ("FR", "city")
    assert (lima["country"], lima["coordinate_basis"]) == ("PE", "city")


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

    def cache_only(*args, **kwargs):
        raise AssertionError("candidate lookup missed SQLite cache")

    monkeypatch.setattr(geocoding, "_lookup_candidates", cache_only)
    repeated = geocode_mentions(
        [place], title="Salvador, Brazil", cache_path=cache_path
    )[0]
    assert repeated == brazil


def test_same_name_keeps_distinct_candidates_in_persistent_cache(tmp_path):
    cache_path = tmp_path / "places.sqlite3"
    record = geocode_mentions([mention("Georgia")], cache_path=cache_path)[0]
    assert record["resolved"] is False
    with sqlite3.connect(cache_path) as connection:
        encoded = connection.execute(
            "SELECT candidates FROM candidate_cache "
            "WHERE provider = ? AND query = ? AND label = ?",
            (geocoding.CACHE_PROVIDER, "georgia", "GPE"),
        ).fetchone()[0]
    candidates = json.loads(encoded)
    assert {candidate["country"] for candidate in candidates} == {"GE", "US"}


def test_repeated_mentions_share_one_lookup_and_keep_output_order(tmp_path, caplog):
    repeated = [mention("Uruguay"), mention("Uruguay"), mention("Uruguay")]
    with caplog.at_level("DEBUG", logger="src.geocoding"):
        records = geocode_mentions(
            repeated,
            sources=("title", "content", "content"),
            cache_path=tmp_path / "places.sqlite3",
        )
    assert [(r["text"], r["source"]) for r in records] == [
        ("Uruguay", "title"),
        ("Uruguay", "content"),
        ("Uruguay", "content"),
    ]
    assert all(r["resolved"] for r in records)
    assert caplog.text.count("Geocoding cache miss: Uruguay") == 1
