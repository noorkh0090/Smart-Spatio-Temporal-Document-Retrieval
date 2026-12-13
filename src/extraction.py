"""Article-level temporal and geographic entity extraction pipeline."""

import copy
import logging
from collections.abc import Iterable, Iterator, Mapping
from pathlib import Path
from typing import Any

from spacy.tokens import Doc

from src.geocoding import Georeference, GeoreferenceSource, geocode_mentions
from src.geographic import GeographicMention, extract_georeferences_from_doc
from src.nlp import get_nlp
from src.temporal import TemporalExpression, extract_temporal_expressions_from_doc

logger = logging.getLogger(__name__)
UNCERTAIN_DATE_IDS = frozenset({"15370"})
_PARSER_KEYS = ("id", "title", "content", "date", "dateline", "places", "topics", "authors")


def _build_article_result(
    article: Mapping[str, Any],
    title_doc: Doc | None,
    content_doc: Doc | None,
    *,
    cache_path: str | Path | None = None,
) -> dict[str, Any]:
    article_id = str(article.get("id", ""))
    pub_date = article.get("date")
    if pub_date is None and (title_doc is not None or content_doc is not None):
        logger.warning(
            "NEWID=%s has no reliable publication date; relative temporal expressions remain unresolved",
            article_id,
        )
    uncertain_date = article_id in UNCERTAIN_DATE_IDS and pub_date is not None
    if uncertain_date:
        logger.warning(
            "NEWID=%s uses uncertain source date %r for relative temporal normalization",
            article_id,
            pub_date,
        )

    temporal_expressions: list[TemporalExpression] = []
    seen_temporal: set[tuple[object, ...]] = set()
    mentions: list[GeographicMention] = []
    sources: list[GeoreferenceSource] = []

    for source, doc in (("title", title_doc), ("content", content_doc)):
        if doc is None:
            continue
        extracted_dates = extract_temporal_expressions_from_doc(doc, pub_date)
        if uncertain_date and extracted_dates:
            # Expressions that cannot resolve without the guesswork date are marked approximate.
            without_ref = {
                tuple(item.values())
                for item in extract_temporal_expressions_from_doc(doc, None)
                if item["resolved"]
            }
            for item in extracted_dates:
                if item["resolved"] and tuple(item.values()) not in without_ref:
                    item["approximate"] = True
        for item in extracted_dates:
            key = tuple(item.values())
            if key not in seen_temporal:
                temporal_expressions.append(item)
                seen_temporal.add(key)

        doc_mentions = extract_georeferences_from_doc(doc)
        mentions.extend(doc_mentions)
        sources.extend([source] * len(doc_mentions))  # type: ignore[list-item]

    georeferences: list[Georeference] = geocode_mentions(
        mentions,
        title=article.get("title", "") or "",
        content=article.get("content", "") or "",
        dateline=article.get("dateline", "") or "",
        sources=sources,
        cache_path=cache_path,
    )

    enriched = {key: copy.deepcopy(article[key]) for key in _PARSER_KEYS if key in article}
    for key, value in article.items():
        if key not in enriched:
            enriched[key] = copy.deepcopy(value)
    enriched["temporal_expressions"] = temporal_expressions
    enriched["georeferences"] = georeferences
    return enriched


def extract_article_entities(
    article: Mapping[str, Any],
    *,
    cache_path: str | Path | None = None,
) -> dict[str, Any]:
    """Return an enriched copy of one parsed article with temporal and geographic arrays."""
    nlp = get_nlp()
    title = article.get("title") or ""
    content = article.get("content") or ""
    if title and content:
        title_doc, content_doc = list(nlp.pipe((title, content)))
    else:
        title_doc = nlp(title) if title.strip() else None
        content_doc = nlp(content) if content.strip() else None
    return _build_article_result(article, title_doc, content_doc, cache_path=cache_path)


def extract_articles_entities(
    articles: Iterable[Mapping[str, Any]],
    *,
    cache_path: str | Path | None = None,
    batch_size: int = 32,
) -> Iterator[dict[str, Any]]:
    """Extract temporal and geographic entities across articles using bounded nlp.pipe batches."""
    nlp = get_nlp()
    iterator = iter(articles)
    while True:
        chunk: list[Mapping[str, Any]] = []
        for _ in range(batch_size):
            item = next(iterator, None)
            if item is None:
                break
            chunk.append(item)
        if not chunk:
            break

        texts: list[str] = []
        slots: list[tuple[int | None, int | None]] = []
        for article in chunk:
            title = article.get("title") or ""
            content = article.get("content") or ""
            t_idx = len(texts) if title.strip() else None
            if t_idx is not None:
                texts.append(title)
            c_idx = len(texts) if content.strip() else None
            if c_idx is not None:
                texts.append(content)
            slots.append((t_idx, c_idx))

        docs = list(nlp.pipe(texts, batch_size=batch_size)) if texts else []
        for article, (t_idx, c_idx) in zip(chunk, slots, strict=True):
            yield _build_article_result(
                article,
                docs[t_idx] if t_idx is not None else None,
                docs[c_idx] if c_idx is not None else None,
                cache_path=cache_path,
            )
