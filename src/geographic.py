"""Extract geographical entity mentions from article or query text."""

import re
from typing import Literal, TypedDict

from spacy.tokens import Doc

from src.nlp import get_nlp

GeographicLabel = Literal["GPE", "LOC", "FAC"]
MONTH_SUFFIX = re.compile(
    r"\s+(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|"
    r"Dec(?:ember)?)\.?$",
    re.IGNORECASE,
)


class GeographicMention(TypedDict):
    text: str
    label: GeographicLabel


def extract_georeferences_from_doc(document: Doc) -> list[GeographicMention]:
    """Return spaCy GPE, LOC, and FAC mentions from a pre-processed Doc."""
    if not document.text.strip():
        return []

    mentions: list[GeographicMention] = []
    for entity in document.ents:
        if entity.label_ not in {"GPE", "LOC", "FAC"}:
            continue
        mention = entity[1:] if len(entity) > 1 and entity[0].lower_ == "the" else entity
        name = mention.text
        suffix = MONTH_SUFFIX.search(name)
        if suffix and len(name[: suffix.start()].split()) > 1:
            name = name[: suffix.start()]
        mentions.append({"text": name, "label": entity.label_})  # type: ignore[typeddict-item]
    return mentions


def extract_georeferences(text: str) -> list[GeographicMention]:
    """Return spaCy GPE, LOC, and FAC mentions without geocoding them."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    if not text.strip():
        return []
    return extract_georeferences_from_doc(get_nlp()(text))
