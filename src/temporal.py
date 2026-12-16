"""Extract and normalize temporal expressions from article or query text."""

import calendar
import re
from datetime import date, datetime, time, timedelta
from typing import Literal, TypedDict

from dateparser import DateDataParser
from spacy.tokens import Doc

from src.nlp import get_nlp

TemporalPrecision = Literal["day", "month", "year", "range", "unknown"]


class TemporalExpression(TypedDict):
    text: str
    value: str | None
    range_start: str | None
    range_end: str | None
    precision: TemporalPrecision
    resolved: bool
    approximate: bool


MONTH = (
    r"(?:January|February|March|April|May|June|July|August|September|October|"
    r"November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)"
)
DAY_MONTH = (
    rf"{MONTH}\s+\d{{1,2}}(?:st|nd|rd|th)?(?:,\s*\d{{4}})?|"
    rf"\d{{1,2}}(?:st|nd|rd|th)?\s+{MONTH}\s+\d{{4}}"
)
WEEK_ENDED = re.compile(rf"\b(?:the\s+)?week\s+ended\s+(?P<end>{DAY_MONTH})\b", re.IGNORECASE)
MONTH_YEAR = rf"(?P<month>{MONTH})(?:\s+(?P<year>\d{{4}}))?\b"
LAST_WEEK_OF_MONTH = re.compile(rf"\blast\s+week\s+of\s+{MONTH_YEAR}", re.IGNORECASE)
APPROXIMATE_MONTH = re.compile(rf"\b(?P<part>early|mid|middle|late)\s+{MONTH_YEAR}", re.IGNORECASE)
SIMPLE_DATE = re.compile(rf"\b(?:{DAY_MONTH}|{MONTH}\s+\d{{4}}|\d{{4}})\b", re.IGNORECASE)
WEEKDAY = r"(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)"
RELATIVE_DATE = re.compile(rf"\b(?:last|next|this)\s+(?:year|month|week|day|{WEEKDAY})\b", re.IGNORECASE)
NUMERIC_DATE = re.compile(
    r"\b(?P<first>\d{1,2})\s*[/.-]\s*(?P<second>\d{1,2})\s*[/.-]\s*(?P<year>\d{2}|\d{4})\b"
)
EXPLICIT_YEAR = re.compile(r"\b\d{4}\b")
YEAR_LABEL = re.compile(r"(?:(?:the\s+)?year\s+|the\s+)?(\d{4})\s+(?:years?|yrs?)", re.IGNORECASE)
# Standalone wire times and high/low/bid/ask quotations can look like dates.
NON_DATE = re.compile(r"\d{4}\s*GMT|(?:\d{4}[HLAB]\s+)+\d{4}(?:\s+\d{4})*", re.IGNORECASE)
TEMPORAL_CUE = re.compile(
    rf"\d|\b{MONTH}\b|\b{WEEKDAY}"
    r"|today|yesterday|tomorrow|ago|early|middle|mid|late"
    r"|(?:last|next|this)\s+(?:year|month|week|day)|week\s+ended",
    re.IGNORECASE,
)
RELATIVE_CUE = re.compile(r"\b(?:last|next|this|today|yesterday|tomorrow|ago)\b", re.IGNORECASE)


def _reference_date(value: date | datetime | str | None) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value).date()
        except ValueError as exc:
            raise ValueError(f"reference_date must be an ISO date or datetime: {value!r}") from exc
    raise TypeError("reference_date must be date, datetime, ISO string, or None")


def _expression(
    text: str,
    value: str | None = None,
    precision: TemporalPrecision = "unknown",
    *,
    approximate: bool = False,
    week_end: date | None = None,
) -> TemporalExpression:
    if week_end:
        precision = "range"
    return {
        "text": text,
        "value": value,
        "range_start": (week_end - timedelta(days=6)).isoformat() if week_end else None,
        "range_end": week_end.isoformat() if week_end else None,
        "precision": precision,
        "resolved": precision != "unknown",
        "approximate": approximate,
    }


def _inferred_year(month: int, reference: date) -> int:
    difference = month - reference.month
    if difference > 6:
        return reference.year - 1
    if difference < -6:
        return reference.year + 1
    return reference.year


def _dateparser(reference: date | None) -> DateDataParser:
    base = reference or date(2000, 1, 1)
    return DateDataParser(
        settings={
            "DATE_ORDER": "MDY",
            "PREFER_DATES_FROM": "current_period",
            "RELATIVE_BASE": datetime.combine(base, time.min),
        }
    )


def _two_digit_year(year: int, reference: date | None) -> int:
    if reference is None:
        return 2000 + year if year <= 68 else 1900 + year
    century = reference.year // 100 * 100
    return min(
        (century - 100 + year, century + year, century + 100 + year),
        key=lambda candidate: (abs(candidate - reference.year), candidate),
    )


def _normalize_single(text: str, parser: DateDataParser, reference: date | None) -> TemporalExpression | None:
    # dateparser treats "1986 year" as a duration relative to publication.
    label = YEAR_LABEL.fullmatch(text)
    if label and int(label[1]):
        return _expression(text, label[1], "year")
    if NON_DATE.fullmatch(text):
        return _expression(text)
    numeric = NUMERIC_DATE.fullmatch(text)
    if numeric:
        first, second = int(numeric["first"]), int(numeric["second"])
        if (first <= 12) == (second <= 12):
            return _expression(text)
    explicit_year = numeric or EXPLICIT_YEAR.search(text)
    needs_reference = reference is None and (not explicit_year or RELATIVE_CUE.search(text))
    data = None if needs_reference else parser.get_date_data(text)
    if data is None or data.date_obj is None:
        return _expression(text) if TEMPORAL_CUE.search(text) else None
    if "year" in data.parts and not explicit_year and not RELATIVE_CUE.search(text):
        return None
    parsed = data.date_obj.date()
    try:
        if numeric and len(numeric["year"]) == 2:
            parsed = parsed.replace(year=_two_digit_year(int(numeric["year"]), reference))
        elif reference is not None and "year" not in data.parts:
            parsed = parsed.replace(year=_inferred_year(parsed.month, reference))
    except ValueError:
        return _expression(text)

    if data.period in {"day", "week"}:
        return _expression(text, parsed.isoformat(), "day")
    if data.period == "month":
        return _expression(text, parsed.strftime("%Y-%m"), "month")
    if data.period == "year":
        if parsed.year < 1000:
            # Bare 0xxx tokens in Reuters include clock times and price fragments.
            return _expression(text)
        return _expression(text, str(parsed.year), "year")
    return _expression(text)


def _normalize(text: str, parser: DateDataParser, reference: date | None) -> TemporalExpression | None:
    match = WEEK_ENDED.fullmatch(text)
    if match:
        end_result = _normalize_single(match["end"], parser, reference)
        if not end_result or not end_result["resolved"] or end_result["precision"] != "day":
            return _expression(text)
        return _expression(text, week_end=date.fromisoformat(end_result["value"]))

    match = LAST_WEEK_OF_MONTH.fullmatch(text) or APPROXIMATE_MONTH.fullmatch(text)
    if not match:
        return _normalize_single(text, parser, reference)

    month_text = " ".join(filter(None, (match["month"], match["year"])))
    month = _normalize_single(month_text, parser, reference)
    if not month or not month["resolved"]:
        return _expression(text)
    first = date.fromisoformat(f"{month['value']}-01")
    if match.re is APPROXIMATE_MONTH:
        day = {"early": 5, "mid": 15, "middle": 15, "late": 25}[match["part"].lower()]
        return _expression(text, first.replace(day=day).isoformat(), "day", approximate=True)

    # The last Sunday is always on or after day 22, so the entire week fits.
    last = first.replace(day=calendar.monthrange(first.year, first.month)[1])
    return _expression(text, week_end=last - timedelta(days=(last.weekday() + 1) % 7))


def extract_temporal_expressions_from_doc(
    document: Doc, reference_date: date | datetime | str | None = None
) -> list[TemporalExpression]:
    """Extract date mentions from a pre-processed spaCy Doc."""
    text = document.text
    if not text.strip():
        return []

    reference = _reference_date(reference_date)
    patterns = (WEEK_ENDED, LAST_WEEK_OF_MONTH, APPROXIMATE_MONTH, SIMPLE_DATE, RELATIVE_DATE, NUMERIC_DATE)
    candidates = {m.span(): m.group() for pattern in patterns for m in pattern.finditer(text)}
    for entity in document.ents:
        if entity.label_ == "DATE":
            if entity.text.casefold() == "may" and entity[0].pos_ == "AUX":
                continue
            candidates.setdefault((entity.start_char, entity.end_char), entity.text)

    if not candidates:
        return []
    parser = _dateparser(reference)
    # Earliest start first, longest span first on ties. Only the last accepted end matters.
    spans = sorted(candidates, key=lambda span: (span[0], -span[1]))
    results = {}
    accepted_end = 0
    for start, end in spans:
        if start < accepted_end:
            continue
        result = _normalize(candidates[start, end], parser, reference)
        if result is None:
            continue
        accepted_end = end
        results.setdefault(tuple(result.values()), result)
    return list(results.values())


def extract_temporal_expressions(
    text: str, reference_date: date | datetime | str | None = None
) -> list[TemporalExpression]:
    """Extract date mentions, preserving their source text and date precision.

    ``reference_date`` may be a ``date``, ``datetime``, ISO string, or ``None``.
    Single values use an ISO day, month, or year in ``value``. Inclusive ranges
    have a null ``value`` and ISO ``range_start``/``range_end``. Results also
    include ``precision``, ``resolved``, and ``approximate``.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    if not text.strip():
        return []
    return extract_temporal_expressions_from_doc(get_nlp()(text), reference_date)
