# Phase 04 handoff

Append a dated entry after each implementation or correction. Preserve earlier entries.

## 2026-12-13 — Phase 04-A temporal extraction

**Status:** Phase 04-A implemented and verified. Phase 04-B (geographic extraction) is not
started. No parser, raw data, Elasticsearch configuration, or shared Phase 04 progress
section was changed.

### Files

- Created `src/temporal.py` and `tests/test_temporal.py`.
- Created this handoff.
- No dependencies added; `spacy`, `dateparser`, and `en_core_web_lg` were already
  specified/installed for the project.

### Public contract

```python
from datetime import date, datetime
from src.temporal import TemporalExpression, extract_temporal_expressions

extract_temporal_expressions(
    text: str,
    reference_date: date | datetime | str | None = None,
) -> list[TemporalExpression]
```

`text` is one title, content field, or query string. `reference_date` accepts a Python
`date`/`datetime`, an ISO date or datetime string, or `None`. Empty text returns an empty
list. Invalid input types and malformed reference strings raise clear errors. Importing the
module does not load spaCy; the `en_core_web_lg` model is loaded lazily once and reused.

Every result is JSON serializable and has this shape:

```json
{
  "text": "February 22",
  "value": "1987-02-22",
  "range_start": null,
  "range_end": null,
  "precision": "day",
  "resolved": true,
  "approximate": false
}
```

`value` is an ISO day (`YYYY-MM-DD`), month (`YYYY-MM`), or year (`YYYY`) string for a
single value. For date ranges, `value` is `null`, `precision` is `"range"`, and
`range_start`/`range_end` are inclusive ISO dates. Unresolved expressions have `value` and
both range bounds set to `null`, `precision` `"unknown"`, and `resolved: false`.
`approximate` flags calendar-day estimates such as “early January”.

For the handout example, article date `1987-02-26` and text “the week ended February 22”
produce `range_start: "1987-02-16"` and `range_end: "1987-02-22"`.
“February 1987” produces the month-precision value `"1987-02"`; “last year” produces
`"1986"`; “last Tuesday” produces `"1987-02-24"`; and “next month” produces `"1987-03"`.

### Detection and normalization

- spaCy `DATE` entities are combined with bounded regular-expression rules for month/day
  forms, month/year and year-only forms, ISO dates, relative units/weekdays, approximate
  parts of months, “week ended …”, and “last week of …”. Candidate spans are sorted to
  prefer longer expressions, preventing a range from also emitting its nested endpoint.
- `dateparser` is used for selected relative-duration forms, always with an explicit
  `RELATIVE_BASE` made from the supplied reference date. No parser path uses the system
  date. The spaCy model is guarded by a lazy, locked singleton.
- Calendar rules handle required cases that dateparser does not reliably parse, including
  incomplete month/day expressions and week ranges. Exact duplicate result records are
  returned once, in first-occurrence order.
- A month/day without a year and a month without a year are assigned the nearest occurrence
  by month relative to the reference date. The same year is used within six months; a month
  more than six months ahead maps to the prior year, and a month more than six months behind
  maps to the following year. With no reference date, incomplete values remain unresolved.
- “Early”, “mid”/“middle”, and “late” month expressions are approximated as the 5th, 15th,
  and 25th, respectively; the result sets `approximate: true`. These are documented
  approximations, not source dates.
- “Week ended DATE” is a seven-day inclusive period ending on DATE. Relative weeks use
  Monday–Sunday ISO weeks. “Last week of MONTH YEAR” is interpreted as the Monday–Sunday
  ISO week containing that month’s final calendar day, which may extend into the next month.
- Ambiguous numeric dates (for example `5/14/82`) and invalid calendar dates remain
  explicitly unresolved. Non-temporal spaCy spans that cannot be normalized are omitted.

### Deterministic Reuters sample

Inspected the fixed NEWID sample `{1, 5, 30, 99, 261}` by streaming
`iter_articles("data-project-IR")` and extracting article titles and content with each
article’s own publication date:

- NEWID 1, published `1987-02-26`: “early January” → `1987-01-05` (approximate);
  “the week ended February 22” → inclusive `1987-02-16`–`1987-02-22`; “last year” → `1986`.
- NEWID 5: “February 25” → `1987-02-25`; numeric dates such as “5/14/82” remain unresolved.
- NEWID 99: “FEB 26” → `1987-02-26`; “week ended Feb 25” → inclusive
  `1987-02-19`–`1987-02-25`. A noisy spaCy span `1 - FEB 26` was rejected while the
  clear nested month/day expression was retained.
- NEWID 30 and 261 produced no content temporal expressions in this sample.

These are inspection examples only, not human annotations or an extraction-accuracy
measurement.

### Commands and results

```bash
.venv/bin/python -m pytest -q tests/test_parser.py tests/test_temporal.py
.venv/bin/ruff check src tests/test_parser.py tests/test_temporal.py
git diff --check
```

Results: **29 passed** (including the existing parser tests), Ruff passed, and
`git diff --check` passed. Pytest emitted a PyTorch NVML initialization warning, but it did
not affect the result. Pylance diagnostics returned no issues for the implementation or its
tests. Calling the `.venv/bin/pytest` launcher directly initially failed
to import `src`; invoking pytest through the project interpreter as shown above succeeded.

### Limitations and reviewer decisions

- No human-annotated corpus or accuracy claim was produced. Broad date mentions in tables
  can still be noisy; sample inspection is not a quality evaluation.
- Please confirm the “last week of March 1987” convention: this implementation returns
  `1987-03-30` through `1987-04-05` (the ISO week containing March 31). A “last complete
  week wholly inside March” convention would instead return March 23–29.
- Please confirm the nearest-month year inference for expressions without an explicit
  year. Ambiguous numeric forms intentionally remain unresolved pending a locale policy.

### Elasticsearch mapping requirements for a later phase

Map `temporal_expressions` as `nested`. Recommended per-item fields: `text` as searchable
text (optionally with a keyword subfield), `value` as a date capable of accepting the
documented partial ISO forms, `range_start` and `range_end` as dates, `precision` as
keyword, and `resolved`/`approximate` as booleans. Keep `precision` because an Elasticsearch
date may internally represent a month/year by a day boundary. Test the chosen date format
against `YYYY`, `YYYY-MM`, and `YYYY-MM-DD` before indexing. Range queries should use the
explicit inclusive bounds rather than trying to parse an interval string from `value`.
No mappings were created or changed in this phase.

### Next: Phase 04-B

Implement only the geographic extractor: use spaCy `GPE`/`LOC`/`FAC` mentions, reuse the
existing parser’s title/content and article IDs, define ambiguity handling, and cache
geocoder results while respecting provider limits. Keep temporal extraction reusable for
later query processing; integrate both extraction arrays only when the relevant phase is
authorized.
