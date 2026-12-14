import json
from datetime import date

import pytest

from src.temporal import _dateparser, _normalize_single, extract_temporal_expressions


def extract(text, reference="1987-02-26"):
    return extract_temporal_expressions(text, reference)


def test_handout_article_examples():
    expressions = extract(
        "Showers continued throughout the week in the Bahia cocoa zone, "
        "alleviating the drought since early January. Arrivals for the week "
        "ended February 22 were 155,221 bags."
    )
    assert [(item["text"], item["value"]) for item in expressions] == [
        ("early January", "1987-01-05"),
        ("the week ended February 22", None),
    ]
    assert expressions[0]["approximate"] is True
    assert expressions[1]["approximate"] is False
    assert expressions[1]["range_start"] == "1987-02-16"
    assert expressions[1]["range_end"] == "1987-02-22"


@pytest.mark.parametrize(
    ("text", "value", "precision"),
    [
        ("15 June 1987", "1987-06-15", "day"),
        ("February 22", "1987-02-22", "day"),
        ("February 1987", "1987-02", "month"),
        ("1987", "1987", "year"),
    ],
)
def test_absolute_and_partial_dates(text, value, precision):
    (item,) = extract(text)
    assert (item["value"], item["precision"], item["resolved"]) == (
        value,
        precision,
        True,
    )


def test_relative_dates_use_publication_date():
    expressions = extract("last year, last Tuesday and next month")
    assert [(item["text"], item["value"]) for item in expressions] == [
        ("last year", "1986"),
        ("last Tuesday", "1987-02-24"),
        ("next month", "1987-03"),
    ]
    (two_weeks_ago,) = extract("two weeks ago")
    assert two_weeks_ago["value"] == "1987-02-12"


def test_relative_month_crosses_year_boundary():
    expressions = extract("next month and last month", "1987-12-31")
    assert [item["value"] for item in expressions] == ["1988-01", "1987-11"]


def test_inferred_months_cross_year_boundary_to_nearest_occurrence():
    expressions = extract("January 5 and December 22", "1987-12-31")
    assert [item["value"] for item in expressions] == ["1988-01-05", "1987-12-22"]
    (previous_december,) = extract("December 22", "1987-01-02")
    assert previous_december["value"] == "1986-12-22"


def test_week_ranges():
    (item,) = extract("the week ended February 22")
    assert item == {
        "text": "the week ended February 22",
        "value": None,
        "range_start": "1987-02-16",
        "range_end": "1987-02-22",
        "precision": "range",
        "resolved": True,
        "approximate": False,
    }
    (last_week,) = extract("last week of March 1987")
    assert (last_week["range_start"], last_week["range_end"]) == (
        "1987-03-23",
        "1987-03-29",
    )


def test_last_week_of_month_without_year_needs_reference_date():
    (item,) = extract("last week of March")
    assert (item["range_start"], item["range_end"]) == ("1987-03-23", "1987-03-29")


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("5/14/82", "1982-05-14"),
        ("14/5/82", "1982-05-14"),
        ("5/14/00", "2000-05-14"),
        ("5/14/68", "1968-05-14"),
        ("5/14/69", "1969-05-14"),
    ],
)
def test_unambiguous_numeric_dates_and_two_digit_year_pivot(text, value):
    (item,) = extract(text)
    assert item["value"] == value
    assert item["resolved"] is True


def test_ambiguous_numeric_month_and_day_stays_unresolved():
    (item,) = extract("5/6/82")
    assert item["resolved"] is False
    assert item["value"] is None


def test_two_digit_year_without_reference_uses_documented_pivot():
    assert extract_temporal_expressions("5/14/68")[0]["value"] == "2068-05-14"
    assert extract_temporal_expressions("5/14/69")[0]["value"] == "1969-05-14"


def test_modal_may_is_not_extracted_as_a_month():
    assert extract_temporal_expressions("Prices may rise soon.", "1987-02-26") == []
    assert extract_temporal_expressions("May we proceed?", "1987-02-26") == []
    (item,) = extract("Prices may rise in May.")
    assert (item["text"], item["value"]) == ("May", "1987-05")


def test_missing_reference_resolves_only_absolute_expressions():
    expressions = extract_temporal_expressions(
        "15 June 1987, February 1987, 5/14/82, February 22, last year, and early January"
    )
    assert [item["resolved"] for item in expressions] == [
        True,
        True,
        True,
        False,
        False,
        False,
    ]
    assert [item["value"] for item in expressions] == [
        "1987-06-15",
        "1987-02",
        "1982-05-14",
        None,
        None,
        None,
    ]


@pytest.mark.parametrize("text", ["February 30, 1987", "03/04/1987"])
def test_invalid_or_ambiguous_dates_are_unresolved(text):
    (item,) = extract(text)
    assert item["resolved"] is False
    assert item["value"] is None


def test_unqualified_week_is_not_a_temporal_expression():
    assert extract("the week brought heavy rain") == []


def test_ambiguous_spacy_date_does_not_hide_clearer_nested_date():
    (item,) = extract("WEEKLY REPORT 1 - FEB 26")
    assert (item["text"], item["value"]) == ("FEB 26", "1987-02-26")


def test_empty_text_and_bad_arguments():
    assert extract_temporal_expressions("") == []
    with pytest.raises(TypeError, match="text must be a string"):
        extract_temporal_expressions(None)
    with pytest.raises(ValueError, match="reference_date"):
        extract("last year", "not-a-date")


def test_duplicates_and_overlaps_are_not_repeated():
    expressions = extract(
        "February 22; the week ended February 22; February 22."
    )
    assert [item["text"] for item in expressions] == [
        "February 22",
        "the week ended February 22",
    ]
    nested = extract("the week ended February 22")
    assert len(nested) == 1


def test_results_are_deterministic_and_json_serializable():
    text = "February 1987; last Tuesday; early January."
    first = extract(text)
    second = extract(text)
    assert first == second
    json.dumps(first)


def test_datetime_reference_uses_its_calendar_date():
    (item,) = extract_temporal_expressions("last Tuesday", date(1987, 2, 26))
    assert item["value"] == "1987-02-24"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1986 year", "1986"),
        ("1986 YEAR", "1986"),
        ("the year 1986 year", "1986"),
        ("1985 yr", "1985"),
        ("1985 years", "1985"),
        ("1066", "1066"),
        ("0600", None),
        ("0575", None),
        ("0900 GMT", None),
        ("1430 GMT", None),
        ("1550L 1543", None),
        ("1455L 1456H 1451", None),
        ("1925H 1934", None),
    ],
)
def test_reuters_year_candidates(text, expected):
    reference = date(1987, 2, 26)
    result = _normalize_single(text, _dateparser(reference), reference)
    assert result == {
        "text": text,
        "value": expected,
        "precision": "year" if expected else "unknown",
        "resolved": expected is not None,
        "approximate": False,
        "range_start": None,
        "range_end": None,
    }
