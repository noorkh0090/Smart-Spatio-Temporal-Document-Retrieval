# Phase 09 · Geographic and temporal analytics

2026-12-14 · Implemented, pending review on phase-09 from e59c959.
Reuters-21578, Distribution 1.0. Codex assisted with code, tests, notebook and verification.

## Interfaces for Phase 10

Import from src.analytics. Supply the shared Elasticsearch client and keep the
keyword-only index (default reuters21578) server-side. Return the Python data
directly as JSON. Validate parameter types at the HTTP boundary, surface unresolved
expressions as input errors and keep backend errors distinct from empty results.
All requests use size zero and disable partial shard results. Timeouts raise.

- `top_georeferences(es, limit=10, *, index=...)` accepts integers 1–1000.
  Returns mention_error and places, a list of name, mentions, articles,
  resolved, location (lat/lon or null), point_mentions and point_error.
  Nested terms on georeferences.text count mentions including unresolved ones.
  A reverse_nested bucket counts distinct parents. Sort by decreasing count,
  then ascending exact name (China precedes U.K. at 667).
- Resolved points are grouped by a short Painless terms script on paired
  doc-value coordinates. Take the most frequent pair, breaking ties by ascending
  encoded key, rounded to six decimals for display. No averaging. No known point
  yields null. Error fields are Elasticsearch count error upper bounds. Both
  were zero across this single-shard top ten. Distributed terms can approximate
  counts and subaggregations. Recheck shard sizes if deployment changes.
- `country_counts(es, *, index=...)` returns labels keyed by original PLACES
  and countries keyed by resolved ISO alpha-2. Each country has all (any resolved
  mention including cities) and direct (country_representative only). Both use
  reverse_nested independently. A 300-term cap per group fails on truncation.
- `daily_histogram(es, query=None, *, radius_km=500, index=...)` returns
  237 ordered objects with date (YYYY-MM-DD) and count. A publication range
  includes all of February 26 through October 20, 1987 UTC, excluding missing
  dates. date_histogram uses calendar_interval 1d, min_doc_count 0 and extended
  bounds even when no days match. None and three empty fields select all dated
  articles. Each supplied condition is mandatory across the entire matching set.
- Text uses search._lexical (title^3, content, default OR across analyzed terms).
  The phrase crude oil can match either token. process_query receives only the
  temporal and geographic fields to avoid encoding text. Require exactly one
  resolved record per supplied field, otherwise raise ValueError. Use date_interval
  for inclusive partial dates/ranges. Countries use Phase 08 membership, including
  corroborated coastal tolerance and exclusion of label centroids. Missing
  boundary raises. Other locations use arc distance from the query point to
  geopoint within the positive radius. Missing points fail location filters.
  These are hard filters without hybrid weights, decay, semantic retrieval or
  ranking cutoff. Keep the shared private helper imports aligned with Phase 08.

## Observed results

[Executed notebook](../../notebooks/09_analytics.ipynb) contains the Natural Earth
SVG map and seven independently scaled daily charts. Single client wall times
in ms include normalization, first-use loads and possible Elasticsearch caching.
Top names took 6.58 ms and country counts 10.99 ms.

| Name | Mentions | Articles | Modal support | Latitude, longitude |
|---|---:|---:|---:|---|
| U.S. | 7114 | 3277 | 7114 | 39.76, -98.5 |
| Japan | 2367 | 1047 | 2348 | 35.685, 139.753 |
| Brazil | 1114 | 400 | 781 | -10, -55 |
| United States | 1084 | 730 | 1084 | 39.76, -98.5 |
| Washington | 692 | 496 | 634 | 38.895, -77.036 |
| Canada | 686 | 485 | 686 | 60.109, -113.643 |
| London | 685 | 494 | 531 | 51.509, -0.126 |
| China | 667 | 252 | 656 | 35, 105 |
| U.K. | 667 | 484 | 667 | 54.758, -2.695 |
| New York | 665 | 534 | 659 | 40.714, -74.006 |

Map labels count articles containing the spelling. U.S. and United States
overlap geographically and can occur in the same article. London had 148
unresolved mentions. Brazil had 333 mentions at a different point. A marker
cannot establish where each event took place. Label offsets suit this snapshot.

147 distinct PLACES labels and 178 extracted country codes. For usa/US,
12,541 labeled articles compare with 3,619 direct and 5,547 including other
resolved places. For uk/GB the counts were 1,485, 872 and 1,310. London can
contribute to GB when resolved there. Historical labels and editorial subject
assignment differ from literal place mentions. No formal evaluation performed.

| Filter | Articles | Empty days | ms |
|---|---:|---:|---:|
| Full period | 21577 | 179 | 6.84 |
| crude oil | 1591 | 179 | 5.38 |
| March 1987 (first NLP load) | 11543 | 208 | 1631.51 |
| Persian Gulf (27, 51) | 85 | 203 | 160.52 |
| crude oil near Persian Gulf | 38 | 216 | 13.68 |
| Same in March | 22 | 224 | 19.94 |
| Brazil membership | 132 | 198 | 42.42 |

Only 58 publication days were populated in February, March, April, June and
October. April 7 peaked at 1,531. First and last days had 229 and 852.
Article 17192 has no publication date and contributes to no day.

## Verification

164 implementation lines, 39 unit and 108 integration test lines. Initial
pytest collection collided on identical test filenames. Renamed the integration
module. Complete suite passed 170 tests with six warnings in 54.84 s.
Tests use a UUID disposable fixture plus read-only production counts. An
independent source scan checked all 47,556 mentions, the top ten names,
parent counts and modal coordinates, all labels and daily totals. Production
max sequence number stayed 21,577 across testing. No rebuild or mapping changes.

```powershell
$env:HF_HUB_OFFLINE='1'
.\.venv\Scripts\python.exe -m pytest -q --tb=short --disable-warnings
.\.venv\Scripts\python.exe -m ruff check .
git diff --check
```

Run all six code cells in order in the project .venv Python kernel. Verified
with jupyter_client.run_kernel and execute_interactive, including both SVG
outputs. Local TCP transport and Windows event-loop warnings did not stop execution.
