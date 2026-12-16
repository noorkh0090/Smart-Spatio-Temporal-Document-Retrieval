"""Article-level temporal and geographic entity extraction pipeline."""

import copy
import logging
from collections.abc import Iterable, Iterator, Mapping
from pathlib import Path
from typing import Any

from more_itertools import chunked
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
            "NEWID=%s uses uncertain source date %r for relative temporal normalization", article_id, pub_date
        )

    dates: dict[tuple, TemporalExpression] = {}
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
            dates.setdefault(tuple(item.values()), item)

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

    # Preserve parser field order, followed by any caller-provided metadata.
    keys = dict.fromkeys((*_PARSER_KEYS, *article))
    enriched = {key: copy.deepcopy(article[key]) for key in keys if key in article}
    enriched["temporal_expressions"] = list(dates.values())
    enriched["georeferences"] = georeferences
    return enriched


def extract_article_entities(
    article: Mapping[str, Any], *, cache_path: str | Path | None = None
) -> dict[str, Any]:
    """Return an enriched copy of one parsed article with temporal and geographic arrays."""
    nlp = get_nlp()
    title = article.get("title") or ""
    content = article.get("content") or ""
    if title and content:
        title_doc, content_doc = nlp.pipe((title, content))
    else:
        title_doc = nlp(title) if title.strip() else None
        content_doc = nlp(content) if content.strip() else None
    return _build_article_result(article, title_doc, content_doc, cache_path=cache_path)


def extract_articles_entities(
    articles: Iterable[Mapping[str, Any]], *, cache_path: str | Path | None = None, batch_size: int = 32
) -> Iterator[dict[str, Any]]:
    """Extract temporal and geographic entities across articles using bounded nlp.pipe batches."""
    nlp = get_nlp()
    if batch_size <= 0:
        return
    for batch in chunked(articles, batch_size):
        # Keep title/body positions even when the NLP pipeline skips blank strings.
        fields = [a.get(key) or "" for a in batch for key in ("title", "content")]
        positions = [i for i, text in enumerate(fields) if text.strip()]
        docs = [None] * len(fields)
        if positions:
            texts = [fields[i] for i in positions]
            for i, doc in zip(positions, nlp.pipe(texts, batch_size=batch_size), strict=True):
                docs[i] = doc
        for i, article in enumerate(batch):
            yield _build_article_result(article, docs[2 * i], docs[2 * i + 1], cache_path=cache_path)
