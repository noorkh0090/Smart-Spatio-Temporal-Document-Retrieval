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

## 2026-12-13 — Phase 04-B temporal simplification and geographic NER

**Status:** Phase 04-B's NER intermediate is implemented. Phase 04-C still needs place
disambiguation, geocoding/cache, coordinates and article-level integration. Phase 04 remains
in progress. Codex assisted with implementation, tests, and documentation.

### Changes

- Replaced the previous 439-line temporal implementation with a 295-line version using
  `dateparser.DateDataParser` for date normalization and precision. Kept only targeted
  rules for ranges, approximate month parts, numeric-order ambiguity and spaCy's merged
  entity spans.
- Added `src/nlp.py` as the single lazy, thread-safe `en_core_web_lg` loader used by both
  extractors.
- Added `src/geographic.py` with the reusable `extract_georeferences(text)` interface.
  It returns mention `text` and `label` for `GPE`, `LOC`, and `FAC`; a leading determiner
  "the" is excluded where spaCy includes it in an entity span. No coordinates or place
  disambiguation are attempted.
- Added `tests/test_geographic.py`, expanded temporal regression coverage, updated README
  extraction usage, and updated only the Phase 04 section of `docs/PROGRESS.md`.
- No dependency or pretrained model was added. The existing project environment already
  includes dateparser 1.5.1, spaCy 3.8.21 and `en_core_web_lg` 3.8.0. Existing setup
  commands install these; no extra installation command is needed. Cite dateparser,
  spaCy, and the `en_core_web_lg` model in the report.

### Library comparison and temporal rules

Tested dateparser 1.5.1 against the required phrases with a historical
`RELATIVE_BASE=datetime(1987, 2, 26)`. `DateDataParser` correctly returned the required
day/month/year precision for “February 22”, “February 1987”, “last year”, “last Tuesday”,
“next month”, and “15 June 1987”. It also parsed “5/14/82” as 1982-05-14. It did not
normalize “early January” or either week range.

`dateparser.search.search_dates` was also tested. It returned only `February 22` from
“the week ended February 22”, split “last week of March 1987” into fragments, and
misidentified “may” in ordinary prose as a month. It is not used for full-text search.
Instead, spaCy DATE spans are normalized by DateDataParser; narrowly scoped rules handle
week ranges and approximate month parts. A spaCy `AUX` entity “May” is excluded, while
calendar “May” remains extractable.

- Every parse uses the supplied reference date; when absent, a fixed internal anchor is
  used only to parse absolute values, while relative and incomplete values remain
  unresolved. No system/current date is used.
- Numeric dates resolve only when one of the first two fields is greater than 12, making
  month/day order identifiable. When both fields are 12 or less, retain an unresolved
  result rather than guessing. Two-digit years follow the explicit pivot: `00`–`68` map
  to 2000–2068 and `69`–`99` to 1969–1999.
- “Last week of March 1987” is now the last complete Monday–Sunday week wholly within
  March: 1987-03-23 through 1987-03-29. This supersedes the earlier 04-A handoff's
  week-containing-month-end convention.
- “Early”, “mid” and “late” month expressions retain the 5th/15th/25th approximations
  with `approximate: true`; other unnormalizable DATE spans retain the existing unresolved
  output shape.

### Geographic interface

```python
from src.geographic import extract_georeferences

extract_georeferences("Brazil and the Persian Gulf are near New York.")
# [{"text": "Brazil", "label": "GPE"},
#  {"text": "Persian Gulf", "label": "LOC"},
#  {"text": "New York", "label": "GPE"}]
```

The function accepts article fields or query text, loads the shared model lazily, returns
only the three requested labels, and preserves repeated mentions. It does not interpret
whether “Georgia” is the country or US state, or whether “Salvador” refers to Brazil;
coordinates and context-sensitive resolution are deferred to Phase 04-C.

### Reuters smoke sample

Inspected NEWIDs 1, 5 and 99 from Reuters-21578, Distribution 1.0 using
`iter_articles("data-project-IR")`, extracting title and content separately:

- NEWID 1: the expected “early January” and “the week ended February 22” outputs were
  retained. Geographic NER returned Bahia, New York, U.S. and Uruguay among its mentions.
  It also emitted repeated and overly broad spans (for example “New York Dec”).
- NEWID 5: “5/14/82” resolved to 1982-05-14; “7/1/82” stayed unresolved because its
  month/day order is ambiguous.
- NEWID 99: “FEB 26” resolved to 1987-02-26. Some table-like phrases such as “Two weeks
  ended Feb 25” remain unresolved; the implemented range rule covers singular “week
  ended” expressions.

This is a deterministic implementation smoke test, not an accuracy measure or annotated
evaluation.

### Validation

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check src tests
git diff --check
```

Results: **44 passed** in the full pytest suite; Ruff and `git diff --check` passed.
Pylance diagnostics were empty for the changed Python implementation and geographic test.
The final suite emitted the environment's PyTorch NVML warning. An earlier focused run
reported two failures: dateparser's `"week"` period was not treated as a normalized
relative point, and a noisy NER span hid its nested `FEB 26` date. Both were corrected and
are covered by the final passing suite.

### Limitations and next steps

- NER output can contain duplicate or overly broad geography spans. Keep these observed
  errors visible for later sampling; do not claim geographic accuracy without annotations.
- The temporal candidate recognizer can retain unresolved merged DATE spans such as
  “late this year” or “June/July”. Two-week-ended table phrases are not yet represented as
  ranges.
- Phase 04-C should geocode/cache extracted place mentions, document Salvador/Georgia
  ambiguity handling, preserve mention provenance, and integrate temporal/geographic
  outputs on parsed article titles and content. Do not use Reuters PLACES labels as
  geographic extractor predictions.

## 2026-12-13 — Phase 04-C geocoding and cache

**Status:** Phase 04-C is implemented on branch `phase-04`, based directly on
`origin/main` commit `6881981d5945c2004ff61f03331a404a68b9559d`. The worktree remains
uncommitted. Phase 04-D article-level extraction integration is not implemented. No
Phase 05 branch, mapping, indexing code, parser, or raw Reuters file was changed.

### Libraries and selected approach

- Added `geonamescache>=3.0.2,<4` to `requirements.txt`; version 3.0.2 was installed in
  the project environment. It provides bundled GeoNames country and city records plus US
  state names, so normal corpus lookups work offline without provider limits or network
  variability. The city subset uses the library's 5,000-person population threshold.
- Built one lazy in-memory normalized name index from the bundled data and cache candidate
  lists in SQLite. A library-native `search_cities` comparison took about 1.16–1.22 seconds
  per query in the local trial and made the focused geocoding tests take about 77 seconds;
  the shared index keeps lookup fast without an external search service.
- Kept existing `geopy` as an explicit, optional single-mention Nominatim path to support
  user-requested facilities when available. It uses a descriptive User-Agent, one request
  at a time with a 1.1-second minimum delay, no retries, logs provider failures, and does
  not cache transient failures. The offline resolver never falls through to Nominatim.
- GeoNamesCache software is MIT-licensed; its bundled GeoNames data is CC-BY. Attribute
  GeoNames when using its data ([GeoNames terms](https://www.geonames.org/export/)).
  Nominatim's public service policy requires no more than one request per second, an
  identifying User-Agent, attribution and caching, and discourages bulk geocoding.
  OpenStreetMap data is ODbL and requires attribution
  ([Nominatim policy](https://operations.osmfoundation.org/policies/nominatim/),
  [OSM copyright](https://www.openstreetmap.org/copyright)).
- **Provider-use disclosure:** an early provider-routing error during exploratory sample
  work caused 13 distinct place lookups to be sent sequentially to public Nominatim. The
  calls were rate-limited; they were not a full-corpus run. The routing was corrected.
  The final Reuters smoke and notebook use only the offline resolver and made zero online
  geocoder requests. Do not use the online function as a corpus-processing fallback.

### Public interfaces and output contract

```python
extract_georeferences(text: str) -> list[GeographicMention]

geocode_mentions(
    mentions: Sequence[GeographicMention],
    *,
    title: str = "",
    content: str = "",
    dateline: str = "",
    cache_path: str | Path | None = None,
) -> list[Georeference]

geocode_mention_online(
    mention: GeographicMention,
    *,
    title: str = "",
    content: str = "",
    dateline: str = "",
    nearby_mentions: Sequence[GeographicMention] = (),
    cache_path: str | Path | None = None,
) -> Georeference
```

`extract_georeferences` returns spaCy `GPE`, `LOC`, and `FAC` surface mentions and preserves
repetitions. It removes the trailing month token from the demonstrated noisy span
“New York Dec”. `geocode_mentions` is the reusable offline API for document text or query
text. Online lookup is opt-in and limited by its API to one requested mention per call.

The final JSON-serializable georeference schema is:

```json
{
  "text": "London",
  "label": "GPE",
  "location": {"lat": 51.5074, "lon": -0.1278},
  "country": "GB",
  "resolved": true,
  "coordinate_basis": "city"
}
```

`location` is null when coordinates are not reliable. `country` is an ISO 3166-1 alpha-2
code or null. `coordinate_basis` is `city`, `country_capital`, `nominatim`, or null; the
extra field distinguishes a city point from a country represented by its capital. Country
coordinates are capital coordinates, not country centroids. Unresolved records retain the
original `text` and `label`, `resolved: false`, and null location/basis. Reuters PLACES
labels are never used as prediction context.

### Candidate lookup, cache, and disambiguation

- The default persistent cache is `cache/geocoding.sqlite3`, covered by the existing
  `.gitignore`; remove this file to reset it. SQLite stores JSON candidate lists using
  `(provider/version, normalized query, NER label)` as the key. It distinguishes different
  candidates with the same normalized name. Valid empty candidate results are cached;
  transient Nominatim errors are not. Context is not part of the key, so cached candidates
  are reselected for each title/content/dateline. Repeated mentions retain their positions
  in output while reusing candidate rows.
- Context selection uses country names and country evidence from uniquely identified
  nearby geographic mentions in title, content and dateline. A nearby “state” or “country”
  phrase can constrain entity type. No arbitrary first candidate is selected when multiple
  candidates remain. Other article mentions can clarify a place, but no large manually
  maintained place dictionary or Reuters label is used.
- Unit examples: “Salvador, Brazil” resolves to the Salvador city in BR; “El Salvador”
  resolves to SV. Bare “Georgia” remains ambiguous. “Georgia, United States, Atlanta”
  identifies the US state but remains coordinate-unresolved; “Georgia, Tbilisi” selects GE
  and its capital point. `Golden Gate Bridge` remains unresolved offline as a FAC.
- The source subset is incomplete: cities below the population threshold, many regions,
  some `LOC` mentions and facilities can be absent. GeoNames does not provide authoritative
  facility coordinates here. US state records identify country context but have no
  coordinates. Country capital points can be a poor geographic approximation for
  localization/ranking; keep `coordinate_basis` when mapping them.

### Historical years and geographic-span regression

The temporal interface and seven-field schema are unchanged. For numeric dates with a
two-digit year and a publication reference date, the year is chosen from the nearest
century to that reference: for a 1987 article, `82` maps to 1982, `68` to 1968, and `69`
to 1969. With no reference date, the conventional pivot remains `00`–`68` to 2000–2068
and `69`–`99` to 1969–1999. Tests cover both policies. This avoids silently mapping
historical Reuters dates to future centuries while keeping deterministic behavior without
a reference date.

The trailing-month cleanup is limited to a recognized month suffix after a multiword
geographic span. Regression coverage confirms repeated mentions are preserved. It is not
a general-purpose NER correction model; broad or duplicate model output remains possible.

### Reuters smoke and notebook

The deterministic offline smoke parsed NEWID 1 (`BAHIA COCOA REVIEW`, dateline
`SALVADOR, Feb 26`) with 16 geographic mention records:

- Resolved: `U.S.` twice, `Uruguay` twice, and `Argentina` once.
- Unresolved: `Bahia` three times and `New York` eight times. The latter had US country
  evidence but no single reliable point among candidates.
- First run: 5 SQLite misses, 118 hits, 5 distinct cached mention rows, 7.111 seconds.
  Repeat: 123 hits, 0 misses, 0.023 seconds. Both serialized result lists were identical.
  Online geocoder requests: 0. These timings are machine-specific smoke observations.

Created `notebooks/02_entity_extraction.ipynb` with 5 code cells demonstrating parsed
NEWID 1, temporal extraction, geographic NER, offline geocoding, Salvador/El Salvador and
Georgia context, unresolved facilities, and cache reuse. All 5 code cells executed in
order with the project's Python interpreter, and the Salvador BR/ES cached-candidate
example returned the expected different countries. A Jupyter kernel execution was not
available in this environment: `jupyter nbconvert --version` failed because
`jupyter_core` was missing, and the project environment lacks `nbclient`/`nbformat`.
The code cells were executed directly from notebook JSON; no notebook outputs are saved.
The notebook declares the Python 3 `.venv` kernel. Optional interactive setup is documented
in README; no Jupyter packages were added to project requirements.

### Files, dependencies, and verification

- Added `src/geocoding.py` (486 lines), `tests/test_geocoding.py` (247 lines), and
  `notebooks/02_entity_extraction.ipynb` (175 JSON lines).
- Updated `src/geographic.py` (39 lines) and its tests (40 lines), plus
  `src/temporal.py` (305 lines) and its tests (195 lines) for demonstrated span/year
  findings. Added GeoNamesCache to `requirements.txt`.
- Updated README setup/use and only the Phase 04 section of `docs/PROGRESS.md`.

Commands and actual results:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check src tests
git diff --check
```

Full pytest: **67 passed** in 37.59 seconds. Ruff and whitespace checks passed. Pytest and
the notebook interpreter run emitted the environment's PyTorch “Can't initialize NVML”
warning. Pylance diagnostics for `src/geocoding.py` and `tests/test_geocoding.py` were
empty. No test used a real online service; Nominatim behavior is mocked.

### Future Elasticsearch mapping requirements

Map `georeferences` as `nested`, with `text` searchable (optionally with a keyword
subfield), `label` keyword, `location` as Elasticsearch `geo_point`, `country` keyword,
`resolved` boolean, and `coordinate_basis` keyword. The emitted point object uses
`{"lat": ..., "lon": ...}`. Preserve `coordinate_basis` so capital coordinates are not
mistaken for city coordinates. Keep `temporal_expressions` nested with `text`, `value`,
inclusive `range_start`/`range_end`, `precision`, `resolved`, and `approximate`; choose and
test a date mapping that preserves `YYYY`, `YYYY-MM`, and `YYYY-MM-DD` semantics. No
Elasticsearch mappings or indexing were changed in Phase 04-C.

### Reviewer input and next phase

Please confirm that (1) capital-point coordinates for country mentions are acceptable when
explicitly labeled, (2) the optional user-invoked Nominatim function should remain in the
public API despite its policy limits, and (3) the GeoNames 5,000-population cutoff is
adequate for the course demonstration. Phase 04-D should integrate the existing extractors
with parsed article title/content and publication date, attach the two arrays without
changing the parser contract, and test a small deterministic article sample. Do not start
corpus-wide extraction, mappings, or indexing without its separate authorization.

## 2026-12-13 — Phase 04-D article-level extraction integration

**Status:** Implemented and verified. This completes article-level integration for the
existing temporal and geographic extractors. It does not start corpus-wide extraction,
Elasticsearch mapping/indexing, or future search phases.

### Files

- Added `src/extraction.py` with `extract_article_entities` and
  `extract_articles_entities`.
- Added `tests/test_extraction.py` covering the enriched schema, provenance, no mutation,
  uncertain/missing dates, empty article types, shared spaCy processing and batching.
- Updated the Phase 04 resolver to reject short ordinary-word false matches and preserve
  the required Georgia/Tbilisi disambiguation.

### Article contract

`extract_article_entities(article, cache_path=None)` returns a deep-copied enriched
dictionary. Parser keys and values remain unchanged, and the result adds
`temporal_expressions` and `georeferences`.

Title and content are parsed through the shared lazy spaCy model. Temporal expressions
include publication-date normalization, and geographic records include `source`
(`title` or `content`). Batched extraction uses `nlp.pipe` with bounded chunks.

Reuters `places` labels are never used as extractor context or predictions. Missing
publication dates log a warning and incomplete relative dates remain unresolved. NEWID
15370 uses its uncertain source date for normalization and marks dependent results
approximate.

### Validation

```bash
source .venv/bin/activate
python -m pytest -q
ruff check src tests
git diff --check
python -m scripts.parse_dataset --limit 5
```

Actual results:

- Full pytest: **82 passed**, with only the environment's PyTorch NVML warning.
- Ruff and `git diff --check`: passed.
- Parser smoke: 5 unique articles, 5 valid records and no validation errors.

### Limitations

- This is a deterministic integration sample, not corpus-wide extraction or an accuracy
  evaluation.
- SpaCy can emit duplicate or overly broad mentions. PyWorldAtlas coverage remains
  incomplete for low-population places, some regions and facilities.
