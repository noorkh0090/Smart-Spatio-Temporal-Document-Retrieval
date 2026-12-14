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
WEEK_ENDED = re.compile(
    rf"\b(?:the\s+)?week\s+ended\s+"
    rf"(?P<end>{MONTH}\s+\d{{1,2}}(?:st|nd|rd|th)?(?:,\s*\d{{4}})?|"
    rf"\d{{1,2}}(?:st|nd|rd|th)?\s+{MONTH}\s+\d{{4}})\b",
    re.IGNORECASE,
)
LAST_WEEK_OF_MONTH = re.compile(
    rf"\blast\s+week\s+of\s+(?P<month>{MONTH})(?:\s+(?P<year>\d{{4}}))?\b",
    re.IGNORECASE,
)
APPROXIMATE_MONTH = re.compile(
    rf"\b(?P<part>early|mid|middle|late)\s+(?P<month>{MONTH})"
    rf"(?:\s+(?P<year>\d{{4}}))?\b",
    re.IGNORECASE,
)
SIMPLE_DATE = re.compile(
    rf"\b(?:{MONTH}\s+\d{{1,2}}(?:st|nd|rd|th)?(?:,\s*\d{{4}})?|"
    rf"\d{{1,2}}(?:st|nd|rd|th)?\s+{MONTH}\s+\d{{4}}|"
    rf"{MONTH}\s+\d{{4}}|\d{{4}})\b",
    re.IGNORECASE,
)
RELATIVE_DATE = re.compile(
    r"\b(?:last|next|this)\s+"
    r"(?:year|month|week|day|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b",
    re.IGNORECASE,
)
NUMERIC_DATE = re.compile(
    r"\b(?P<first>\d{1,2})\s*[/.-]\s*(?P<second>\d{1,2})\s*[/.-]\s*"
    r"(?P<year>\d{2}|\d{4})\b"
)
EXPLICIT_YEAR = re.compile(r"\b\d{4}\b")
YEAR_LABEL = re.compile(
    r"(?:(?:the\s+)?year\s+|the\s+)?(\d{4})\s+(?:years?|yrs?)", re.IGNORECASE
)
# Standalone wire times and high/low/bid/ask quotations can look like dates.
NON_DATE = re.compile(
    r"\d{4}\s*GMT|(?:\d{4}[HLAB]\s+)+\d{4}(?:\s+\d{4})*", re.IGNORECASE
)
TEMPORAL_CUE = re.compile(
    rf"\d|\b{MONTH}\b|\b(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)"
    r"|today|yesterday|tomorrow|ago|early|middle|mid|late"
    r"|last\s+(?:year|month|week|day)|next\s+(?:year|month|week|day)"
    r"|this\s+(?:year|month|week|day)|week\s+ended",
    re.IGNORECASE,
)
RELATIVE_CUE = re.compile(
    r"\b(?:last|next|this|today|yesterday|tomorrow|ago)\b", re.IGNORECASE
)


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


def _unresolved(text: str) -> TemporalExpression:
    return {
        "text": text,
        "value": None,
        "range_start": None,
        "range_end": None,
        "precision": "unknown",
        "resolved": False,
        "approximate": False,
    }


def _value(
    text: str,
    value: str,
    precision: Literal["day", "month", "year"],
    *,
    approximate: bool = False,
) -> TemporalExpression:
    return {
        "text": text,
        "value": value,
        "range_start": None,
        "range_end": None,
        "precision": precision,
        "resolved": True,
        "approximate": approximate,
    }


def _range(text: str, start: date, end: date) -> TemporalExpression:
    return {
        "text": text,
        "value": None,
        "range_start": start.isoformat(),
        "range_end": end.isoformat(),
        "precision": "range",
        "resolved": True,
        "approximate": False,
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


def _normalize_single(
    text: str, parser: DateDataParser, reference: date | None
) -> TemporalExpression | None:
    # dateparser treats "1986 year" as a duration relative to publication.
    label = YEAR_LABEL.fullmatch(text)
    if label and int(label[1]):
        return _value(text, label[1], "year")
    if NON_DATE.fullmatch(text):
        return _unresolved(text)
    numeric = NUMERIC_DATE.fullmatch(text)
    if numeric:
        first, second = int(numeric["first"]), int(numeric["second"])
        if (first > 12 and second > 12) or (first <= 12 and second <= 12):
            return _unresolved(text)
    if reference is None and (
        not (EXPLICIT_YEAR.search(text) or numeric) or RELATIVE_CUE.search(text)
    ):
        return _unresolved(text) if TEMPORAL_CUE.search(text) else None

    data = parser.get_date_data(text)
    if data.date_obj is None:
        return _unresolved(text) if TEMPORAL_CUE.search(text) else None
    if (
        "year" in data.parts
        and not EXPLICIT_YEAR.search(text)
        and not numeric
        and not RELATIVE_CUE.search(text)
    ):
        return None
    parsed = data.date_obj.date()
    if numeric and len(numeric["year"]) == 2:
        short_year = int(numeric["year"])
        year = _two_digit_year(short_year, reference)
        try:
            parsed = parsed.replace(year=year)
        except ValueError:
            return _unresolved(text)
    elif reference is not None and "year" not in data.parts:
        try:
            parsed = parsed.replace(year=_inferred_year(parsed.month, reference))
        except ValueError:
            return _unresolved(text)

    if data.period in {"day", "week"}:
        return _value(text, parsed.isoformat(), "day")
    if data.period == "month":
        return _value(text, parsed.strftime("%Y-%m"), "month")
    if data.period == "year":
        if parsed.year < 1000:
            # Bare 0xxx tokens in Reuters include clock times and price fragments.
            return _unresolved(text)
        return _value(text, str(parsed.year), "year")
    return _unresolved(text)


def _normalize(
    text: str, parser: DateDataParser, reference: date | None
) -> TemporalExpression | None:
    match = WEEK_ENDED.fullmatch(text)
    if match:
        end_result = _normalize_single(match["end"], parser, reference)
        if not end_result or not end_result["resolved"] or end_result["precision"] != "day":
            return _unresolved(text)
        end = date.fromisoformat(end_result["value"])
        return _range(text, end - timedelta(days=6), end)

    match = LAST_WEEK_OF_MONTH.fullmatch(text)
    if match:
        month_text = match["month"]
        if match["year"]:
            month_text += f" {match['year']}"
        month_result = _normalize_single(month_text, parser, reference)
        if not month_result or not month_result["resolved"]:
            return _unresolved(text)
        month_date = date.fromisoformat(f"{month_result['value']}-01")
        last_day = calendar.monthrange(month_date.year, month_date.month)[1]
        month_end = date(month_date.year, month_date.month, last_day)
        last_sunday = month_end - timedelta(days=(month_end.weekday() + 1) % 7)
        week_start = last_sunday - timedelta(days=6)
        if week_start.month != month_date.month:
            last_sunday -= timedelta(days=7)
            week_start -= timedelta(days=7)
        return _range(text, week_start, last_sunday)

    match = APPROXIMATE_MONTH.fullmatch(text)
    if match:
        month_text = match["month"]
        if match["year"]:
            month_text += f" {match['year']}"
        month_result = _normalize_single(month_text, parser, reference)
        if not month_result or not month_result["resolved"]:
            return _unresolved(text)
        month_date = date.fromisoformat(f"{month_result['value']}-01")
        day = {"early": 5, "mid": 15, "middle": 15, "late": 25}[
            match["part"].lower()
        ]
        approximate = date(month_date.year, month_date.month, day)
        return _value(text, approximate.isoformat(), "day", approximate=True)

    return _normalize_single(text, parser, reference)


def extract_temporal_expressions_from_doc(
    document: Doc, reference_date: date | datetime | str | None = None
) -> list[TemporalExpression]:
    """Extract date mentions from a pre-processed spaCy Doc."""
    text = document.text
    if not text.strip():
        return []

    reference = _reference_date(reference_date)
    parser = _dateparser(reference)
    candidates: dict[tuple[int, int], str] = {}
    for pattern in (
        WEEK_ENDED,
        LAST_WEEK_OF_MONTH,
        APPROXIMATE_MONTH,
        SIMPLE_DATE,
        RELATIVE_DATE,
        NUMERIC_DATE,
    ):
        for match in pattern.finditer(text):
            candidates[(match.start(), match.end())] = match.group()
    for entity in document.ents:
        if entity.label_ == "DATE":
            if entity.text.casefold() == "may" and entity[0].pos_ == "AUX":
                continue
            candidates.setdefault((entity.start_char, entity.end_char), entity.text)

    spans = sorted(
        candidates.items(),
        key=lambda item: (item[0][0], -(item[0][1] - item[0][0])),
    )
    results: list[TemporalExpression] = []
    accepted: list[tuple[int, int]] = []
    seen: set[tuple[object, ...]] = set()
    for (start, end), expression in spans:
        if any(start < other_end and other_start < end for other_start, other_end in accepted):
            continue
        result = _normalize(expression, parser, reference)
        if result is None:
            continue
        accepted.append((start, end))
        key = tuple(result.values())
        if key not in seen:
            results.append(result)
            seen.add(key)
    return results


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
