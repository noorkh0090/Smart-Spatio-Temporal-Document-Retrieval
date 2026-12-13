"""Extract and normalize temporal expressions from article or query text."""

import calendar
import re
from datetime import date, datetime, timedelta
from threading import Lock
from typing import Literal, TypedDict

import dateparser
import spacy
from spacy.language import Language

TemporalExpressionPrecision = Literal["day", "month", "year", "range", "unknown"]


class TemporalExpression(TypedDict):
    text: str
    value: str | None
    range_start: str | None
    range_end: str | None
    precision: TemporalExpressionPrecision
    resolved: bool
    approximate: bool


MONTH_NAMES = (
    "January February March April May June July August September October November December "
    "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec Sept"
)
MONTH_PATTERN = rf"(?:{MONTH_NAMES.replace(' ', '|')})\.?"
MONTH_NUMBERS = {
    name.casefold(): number
    for number, names in enumerate(
        (
            ("january", "jan"),
            ("february", "feb"),
            ("march", "mar"),
            ("april", "apr"),
            ("may",),
            ("june", "jun"),
            ("july", "jul"),
            ("august", "aug"),
            ("september", "sep", "sept"),
            ("october", "oct"),
            ("november", "nov"),
            ("december", "dec"),
        ),
        start=1,
    )
    for name in names
}
WEEKDAYS = {
    name.casefold(): number
    for number, name in enumerate(
        ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
    )
}

_WEEK_ENDED = re.compile(
    rf"\b(?:the\s+)?week\s+ended\s+"
    rf"(?P<date>{MONTH_PATTERN}\s+\d{{1,2}}(?:st|nd|rd|th)?"
    rf"(?:,\s*\d{{4}})?|\d{{1,2}}(?:st|nd|rd|th)?\s+"
    rf"{MONTH_PATTERN}\s+\d{{4}})\b",
    re.IGNORECASE,
)
_LAST_WEEK_OF_MONTH = re.compile(
    rf"\b(?:the\s+)?last\s+week\s+of\s+(?P<month>{MONTH_PATTERN})"
    rf"(?:\s+(?P<year>\d{{4}}))?\b",
    re.IGNORECASE,
)
_RELATIVE = re.compile(
    r"\b(?P<modifier>last|next|this)\s+"
    r"(?P<unit>year|month|week|day|Monday|Tuesday|Wednesday|Thursday|"
    r"Friday|Saturday|Sunday)\b",
    re.IGNORECASE,
)
_APPROXIMATE_MONTH = re.compile(
    rf"\b(?P<part>early|mid|middle|late)\s+(?P<month>{MONTH_PATTERN})"
    rf"(?:\s+(?P<year>\d{{4}}))?\b",
    re.IGNORECASE,
)
_DAY_MONTH_YEAR = re.compile(
    rf"\b(?P<day>\d{{1,2}})(?:st|nd|rd|th)?\s+"
    rf"(?P<month>{MONTH_PATTERN})\s+(?P<year>\d{{4}})\b",
    re.IGNORECASE,
)
_MONTH_DAY = re.compile(
    rf"\b(?P<month>{MONTH_PATTERN})\s+"
    rf"(?P<day>\d{{1,2}})(?:st|nd|rd|th)?"
    rf"(?:,\s*(?P<year>\d{{4}}))?\b",
    re.IGNORECASE,
)
_MONTH_YEAR = re.compile(
    rf"\b(?P<month>{MONTH_PATTERN})\s+(?P<year>\d{{4}})\b", re.IGNORECASE
)
_MONTH_ONLY = re.compile(rf"\b(?P<month>{MONTH_PATTERN})\b", re.IGNORECASE)
_ISO_DATE = re.compile(r"\b(?P<year>\d{4})-(?P<month>\d{2})-(?P<day>\d{2})\b")
_YEAR = re.compile(r"\b(?P<year>(?:18|19|20|21)\d{2})\b")
_NUMERIC_DATE = re.compile(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b")
_DATEPARSER_RELATIVE = re.compile(
    r"\b(?:today|yesterday|tomorrow|"
    r"(?:(?:a|an|\d+|one|two|three|four|five|six|seven|eight|nine|ten|"
    r"eleven|twelve)\s+(?:day|week|month|year)s?\s+ago)|"
    r"in\s+(?:a|an|\d+)\s+(?:day|week|month|year)s?)\b",
    re.IGNORECASE,
)
_NLP: Language | None = None
_NLP_LOCK = Lock()


def _get_nlp() -> Language:
    """Load the project model only when needed, then reuse it."""
    global _NLP
    if _NLP is None:
        with _NLP_LOCK:
            if _NLP is None:
                _NLP = spacy.load("en_core_web_lg")
    return _NLP


def _as_reference_date(reference_date: date | datetime | str | None) -> date | None:
    if reference_date is None:
        return None
    if isinstance(reference_date, datetime):
        return reference_date.date()
    if isinstance(reference_date, date):
        return reference_date
    if isinstance(reference_date, str):
        try:
            return datetime.fromisoformat(reference_date).date()
        except ValueError as exc:
            raise ValueError(
                f"reference_date must be an ISO date or datetime, got {reference_date!r}"
            ) from exc
    raise TypeError("reference_date must be date, datetime, ISO string, or None")


def _month_number(month: str) -> int:
    return MONTH_NUMBERS[month.rstrip(".").casefold()]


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


def _resolved(
    text: str,
    value: str | None,
    precision: TemporalExpressionPrecision,
    *,
    range_start: str | None = None,
    range_end: str | None = None,
    approximate: bool = False,
) -> TemporalExpression:
    return {
        "text": text,
        "value": value,
        "range_start": range_start,
        "range_end": range_end,
        "precision": precision,
        "resolved": True,
        "approximate": approximate,
    }


def _year_for_month(month: int, reference_date: date | None) -> int | None:
    if reference_date is None:
        return None
    month_difference = month - reference_date.month
    if month_difference > 6:
        return reference_date.year - 1
    if month_difference < -6:
        return reference_date.year + 1
    return reference_date.year


def _make_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _date_value(
    text: str, target: date, *, approximate: bool = False
) -> TemporalExpression:
    return _resolved(
        text, target.isoformat(), "day", approximate=approximate
    )


def _date_range(text: str, start: date, end: date) -> TemporalExpression:
    return _resolved(
        text,
        None,
        "range",
        range_start=start.isoformat(),
        range_end=end.isoformat(),
    )


def _month_day(
    text: str, month: str, day_text: str, year_text: str | None, reference_date: date | None
) -> TemporalExpression:
    month_number = _month_number(month)
    year = int(year_text) if year_text else _year_for_month(month_number, reference_date)
    if year is None:
        return _unresolved(text)
    target = _make_date(year, month_number, int(re.sub(r"\D", "", day_text)))
    if target is None:
        return _unresolved(text)
    return _date_value(text, target)


def _shift_month(reference_date: date, shift: int) -> tuple[int, int]:
    month_index = reference_date.year * 12 + reference_date.month - 1 + shift
    return month_index // 12, month_index % 12 + 1


def _normalize(
    text: str, reference_date: date | None
) -> TemporalExpression | None:
    """Normalize a recognized candidate; return None for non-temporal NER spans."""
    match = _WEEK_ENDED.fullmatch(text)
    if match:
        expression = match.group("date")
        date_match = _MONTH_DAY.fullmatch(expression)
        if date_match:
            normalized = _month_day(
                text,
                date_match.group("month"),
                date_match.group("day"),
                date_match.group("year"),
                reference_date,
            )
        else:
            date_match = _DAY_MONTH_YEAR.fullmatch(expression)
            normalized = (
                _month_day(
                    text,
                    date_match.group("month"),
                    date_match.group("day"),
                    date_match.group("year"),
                    reference_date,
                )
                if date_match
                else _unresolved(text)
            )
        if not normalized["resolved"]:
            return normalized
        week_end = date.fromisoformat(normalized["value"])
        return _date_range(text, week_end - timedelta(days=6), week_end)

    match = _LAST_WEEK_OF_MONTH.fullmatch(text)
    if match:
        month = _month_number(match.group("month"))
        year = int(match.group("year")) if match.group("year") else _year_for_month(
            month, reference_date
        )
        if year is None:
            return _unresolved(text)
        last_day = calendar.monthrange(year, month)[1]
        month_end = date(year, month, last_day)
        week_start = month_end - timedelta(days=month_end.weekday())
        return _date_range(text, week_start, week_start + timedelta(days=6))

    match = _RELATIVE.fullmatch(text)
    if match:
        if reference_date is None:
            return _unresolved(text)
        modifier = match.group("modifier").casefold()
        unit = match.group("unit").casefold()
        direction = {"last": -1, "this": 0, "next": 1}[modifier]
        if unit == "year":
            return _resolved(text, str(reference_date.year + direction), "year")
        if unit == "month":
            year, month = _shift_month(reference_date, direction)
            return _resolved(text, f"{year:04d}-{month:02d}", "month")
        if unit == "week":
            start = reference_date - timedelta(days=reference_date.weekday())
            start += timedelta(weeks=direction)
            return _date_range(text, start, start + timedelta(days=6))
        if unit == "day":
            return _date_value(text, reference_date + timedelta(days=direction))
        weekday = WEEKDAYS[unit]
        if modifier == "last":
            days = (reference_date.weekday() - weekday) % 7 or 7
            target = reference_date - timedelta(days=days)
        elif modifier == "next":
            days = (weekday - reference_date.weekday()) % 7 or 7
            target = reference_date + timedelta(days=days)
        else:
            target = reference_date + timedelta(
                days=weekday - reference_date.weekday()
            )
        return _date_value(text, target)

    match = _APPROXIMATE_MONTH.fullmatch(text)
    if match:
        month = _month_number(match.group("month"))
        year = int(match.group("year")) if match.group("year") else _year_for_month(
            month, reference_date
        )
        if year is None:
            return _unresolved(text)
        day = 15 if match.group("part").casefold() in {"mid", "middle"} else (
            25 if match.group("part").casefold() == "late" else 5
        )
        target = _make_date(year, month, day)
        return _date_value(text, target, approximate=True) if target else _unresolved(text)

    match = _DAY_MONTH_YEAR.fullmatch(text)
    if match:
        return _month_day(
            text, match.group("month"), match.group("day"), match.group("year"), reference_date
        )

    match = _MONTH_DAY.fullmatch(text)
    if match:
        return _month_day(
            text, match.group("month"), match.group("day"), match.group("year"), reference_date
        )

    match = _MONTH_YEAR.fullmatch(text)
    if match:
        return _resolved(
            text, f"{int(match.group('year')):04d}-{_month_number(match.group('month')):02d}", "month"
        )

    match = _ISO_DATE.fullmatch(text)
    if match:
        target = _make_date(
            int(match.group("year")), int(match.group("month")), int(match.group("day"))
        )
        return _date_value(text, target) if target else _unresolved(text)

    match = _YEAR.fullmatch(text)
    if match:
        return _resolved(text, match.group("year"), "year")

    if _NUMERIC_DATE.fullmatch(text):
        return _unresolved(text)

    match = _MONTH_ONLY.fullmatch(text)
    if match:
        month = _month_number(match.group("month"))
        year = _year_for_month(month, reference_date)
        if year is None:
            return _unresolved(text)
        return _resolved(text, f"{year:04d}-{month:02d}", "month")

    if reference_date is None or not _DATEPARSER_RELATIVE.search(text):
        return None
    parsed = dateparser.parse(
        text,
        settings={
            "DATE_ORDER": "DMY",
            "PREFER_DATES_FROM": "past",
            "RELATIVE_BASE": datetime.combine(reference_date, datetime.min.time()),
        },
    )
    if parsed is None:
        return None
    return _date_value(text, parsed.date())


def extract_temporal_expressions(
    text: str, reference_date: date | datetime | str | None = None
) -> list[TemporalExpression]:
    """Extract temporal expressions and return JSON-serializable normalized records.

    Args:
        text: Article title/content or a user query.
        reference_date: Publication date as ``date``, ``datetime``, ISO string,
            or ``None``. Relative and incomplete dates remain unresolved without it.

    Each item contains ``text``, ``value``, ``range_start``, ``range_end``,
    ``precision``, ``resolved`` and ``approximate``. A single normalized value is
    an ISO date, month (``YYYY-MM``), or year (``YYYY``). For ranges, ``value`` is
    null and the inclusive ISO bounds are in ``range_start``/``range_end``.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    if not text.strip():
        return []
    anchor = _as_reference_date(reference_date)
    candidates: dict[tuple[int, int], str] = {}

    for pattern in (
        _WEEK_ENDED,
        _LAST_WEEK_OF_MONTH,
        _RELATIVE,
        _DATEPARSER_RELATIVE,
        _APPROXIMATE_MONTH,
        _DAY_MONTH_YEAR,
        _MONTH_DAY,
        _MONTH_YEAR,
        _ISO_DATE,
        _YEAR,
        _NUMERIC_DATE,
        _MONTH_ONLY,
    ):
        for match in pattern.finditer(text):
            candidates[(match.start(), match.end())] = match.group()

    for entity in _get_nlp()(text).ents:
        if entity.label_ == "DATE":
            candidates.setdefault((entity.start_char, entity.end_char), entity.text)

    # Prefer the longest candidate at a position so a complete range is not
    # emitted again as a nested date.
    spans = sorted(
        candidates.items(),
        key=lambda item: (item[0][0], -(item[0][1] - item[0][0]), item[0][1]),
    )
    results = []
    accepted_spans: list[tuple[int, int]] = []
    seen_results = set()
    for (start, end), expression in spans:
        if any(start < other_end and other_start < end for other_start, other_end in accepted_spans):
            continue
        normalized = _normalize(expression, anchor)
        if normalized is None:
            continue
        accepted_spans.append((start, end))
        result_key = tuple(normalized.values())
        if result_key in seen_results:
            continue
        seen_results.add(result_key)
        results.append(normalized)
    return results
