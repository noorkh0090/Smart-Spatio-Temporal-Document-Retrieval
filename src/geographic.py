"""Extract geographical entity mentions from article or query text."""

from typing import Literal, TypedDict

from src.nlp import get_nlp

GeographicLabel = Literal["GPE", "LOC", "FAC"]


class GeographicMention(TypedDict):
    text: str
    label: GeographicLabel


def extract_georeferences(text: str) -> list[GeographicMention]:
    """Return spaCy GPE, LOC, and FAC mentions without geocoding them."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    if not text.strip():
        return []

    mentions = []
    for entity in get_nlp()(text).ents:
        if entity.label_ not in {"GPE", "LOC", "FAC"}:
            continue
        mention = entity[1:] if len(entity) > 1 and entity[0].lower_ == "the" else entity
        mentions.append({"text": mention.text, "label": entity.label_})
    return mentions
