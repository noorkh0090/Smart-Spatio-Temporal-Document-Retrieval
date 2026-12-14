from datetime import date

import pytest

from src.search import date_interval, spatial_search, temporal_search


@pytest.mark.parametrize(
    ("precision", "value", "start", "end"),
    [
        ("day", "1987-06-15", "1987-06-15", "1987-06-15"),
        ("month", "1987-02", "1987-02-01", "1987-02-28"),
        ("month", "1988-02", "1988-02-01", "1988-02-29"),
        ("year", "1987", "1987-01-01", "1987-12-31"),
        ("range", None, "1987-03-23", "1987-03-29"),
    ],
)
def test_intervals(precision, value, start, end):
    record = {
        "precision": precision,
        "value": value,
        "range_start": start,
        "range_end": end,
    }
    assert date_interval(record) == (date.fromisoformat(start), date.fromisoformat(end))


def test_invalid_dates():
    with pytest.raises(ValueError):
        date_interval({"precision": "month", "value": "1987-13"})
    with pytest.raises(ValueError):
        date_interval(
            {
                "precision": "range",
                "value": None,
                "range_start": "1987-02-10",
                "range_end": "1987-02-01",
            }
        )


def test_inactive_and_unresolved():
    assert spatial_search(None, {"georeference": None}) == []
    assert temporal_search(None, {"temporal_expression": None}) == []
    with pytest.raises(ValueError, match="resolved"):
        temporal_search(
            None,
            {
                "temporal_expression": "last year",
                "temporal_expressions": [{"resolved": False}],
            },
        )
    with pytest.raises(ValueError, match="resolved"):
        spatial_search(None, {"georeference": "unknown", "georeferences": []})
    with pytest.raises(ValueError, match="coordinates"):
        spatial_search(
            None,
            {
                "georeference": "bad",
                "georeferences": [
                    {"resolved": True, "location": {"lat": 91, "lon": 0}}
                ],
            },
        )


@pytest.mark.parametrize("sigma", [0, -1, float("nan"), float("inf")])
def test_invalid_sigma(sigma):
    with pytest.raises(ValueError, match="Sigma"):
        temporal_search(
            None,
            {"temporal_expression": "March", "temporal_expressions": []},
            sigma_days=sigma,
        )
    with pytest.raises(ValueError, match="Sigma"):
        spatial_search(
            None, {"georeference": "London", "georeferences": []}, sigma_km=sigma
        )
