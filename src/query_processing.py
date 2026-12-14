"""Normalize a (text, time, place) tuple using the indexing components."""

from datetime import date

from src.embeddings import encode_query
from src.geocoding import geocode_mentions
from src.geographic import extract_georeferences
from src.temporal import extract_temporal_expressions


def process_query(
    query: tuple[str | None, str | None, str | None],
    *,
    reference_date: date | str | None = None,
) -> dict:
    """Keep supplied inputs even when detection fails. Never default to today."""
    text, time, place = ((part or "").strip() for part in query)
    dates = extract_temporal_expressions(time, reference_date) if time else []
    locations = geocode_mentions(extract_georeferences(place)) if place else []
    return {
        "text": text,
        "temporal_expression": time or None,
        "georeference": place or None,
        "temporal_expressions": dates,
        "georeferences": locations,
        "embedding": encode_query(text) if text else None,
    }
