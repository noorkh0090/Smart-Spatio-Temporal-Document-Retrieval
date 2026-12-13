import pytest

from src.geographic import extract_georeferences


def test_extracts_geographical_labels_and_clean_place_text():
    assert extract_georeferences(
        "Brazil and the Persian Gulf are near New York. Golden Gate Bridge."
    ) == [
        {"text": "Brazil", "label": "GPE"},
        {"text": "Persian Gulf", "label": "LOC"},
        {"text": "New York", "label": "GPE"},
        {"text": "Golden Gate Bridge", "label": "FAC"},
    ]


def test_accepts_query_text_and_ignores_non_geographic_entities():
    assert extract_georeferences("Oil prices may rise in London.") == [
        {"text": "London", "label": "GPE"}
    ]
    assert extract_georeferences("Interest rates may change.") == []


def test_empty_text_and_bad_input():
    assert extract_georeferences("") == []
    with pytest.raises(TypeError, match="text must be a string"):
        extract_georeferences(None)
