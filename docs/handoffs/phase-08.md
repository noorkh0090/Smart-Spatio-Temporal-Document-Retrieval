# Phase 08 handoff

## 2026-12-14 — 08-A implemented, pending review

Branch phase-08 from 83e76537162d081b1623b209081336a7bde16317.
Codex assisted with src/query_processing.py (27 lines), src/search.py (46 lines),
notebook 08, tests/test_search.py, tests/integration/test_text_retrieval.py and
Phase 08 documentation. Existing dependencies only. Read-only access to 21,578 articles.

### Interface

- `process_query((text, time, place), reference_date=None)` in src.query_processing
  accepts strings or None. The reference is keyword-only. Strip surrounding whitespace.
  Preserve the Phase 04 arrays temporal_expressions and georeferences including
  precision, inclusive ranges, source and resolution flags. Raw temporal_expression
  and georeference are None when omitted. A supplied string with no resolved
  record remains visible even when detection returns an empty list.
- Pass an explicit historical ISO reference or date for relative expressions.
  No current date fallback. Without a reference, “last year” stays unresolved.
  A year stated in the expression can anchor a range. Numeric dates inherit
  Phase 04 ambiguity and century rules. Only text is embedded (384 normalized values).
- `lexical_search(es, query, limit=10, *, index="reuters21578")` and
  `semantic_search(es, query, limit=10, *, index="reuters21578")` in src.search
  accept the processed dictionary. Both return lists of id, title and raw score
  ordered by descending score then ascending keyword id (lexicographic).
  Limits 1–10,000. Empty text skips encoding and both searches and returns [].
- BM25 multi_match uses title^3 and content with default best_fields and OR.
  Exact script_score scans documents with content_vector (12793 excluded).
  Elasticsearch requires nonnegative scores. We add 1 to cosine, giving [0,2].
  Subtract 1 to recover cosine. No vector is returned by either search.

### Normalization and results

| Query text | Time | Place (latitude, longitude) |
|---|---|---|
| Q1 cocoa harvest | 1987-02 | Brazil (-10, -55) |
| Q2 oil prices OPEC | 1987-03-23 through 1987-03-29 | Persian Gulf (27, 51) |
| Q3 interest rates | omitted | Tokyo (35.69, 139.692) |
| Q4 grain exports | 1987-04 | omitted |
| Q5 empty | 1987-06-15 | London (51.509, -0.126) |

Q5 produced no embedding or text hits. Top-ten ranges and ordered IDs follow.

### Q1

BM25 21.96820..24.16096, semantic 1.54248..1.60686, cosine 0.54248..0.60686

- BM25 IDs in order 15106, 1582, 1785, 14440, 18375, 18531, 21530, 8613, 9919, 1
- Semantic IDs in order 14204, 1, 4470, 13773, 15095, 13934, 13601, 11811, 3225, 14468

### Q2

BM25 29.36120..40.31975, semantic 1.62316..1.65039, cosine 0.62316..0.65039

- BM25 IDs in order 19285, 19588, 17359, 6177, 6208, 1909, 3571, 19560, 144, 17478
- Semantic IDs in order 2449, 597, 19285, 3571, 19998, 21131, 18621, 18448, 144, 873

### Q3

BM25 28.81465..30.77078, semantic 1.54189..1.58645, cosine 0.54189..0.58645

- BM25 IDs in order 17063, 17247, 322, 3493, 12073, 14642, 15310, 15552, 1995, 20769
- Semantic IDs in order 13024, 322, 10775, 7310, 15603, 19167, 7538, 12084, 13829, 17147

### Q4

BM25 29.19893..31.18114, semantic 1.61098..1.65448, cosine 0.61098..0.65448

- BM25 IDs in order 13179, 14716, 4637, 11065, 11316, 12361, 12428, 13173, 13861, 7215
- Semantic IDs in order 10882, 15914, 5531, 19821, 12428, 17722, 694, 21091, 16525, 8443

### Interpretation and timing

Inspected the actual title and content of the first hits. In Q1, 15106 discusses
Brazilian grain storage losses. Its title matches harvest and the OR query does
not require cocoa. The semantic leader 14204 has a cocoa tender headline with
only a short postings summary. BAHIA COCOA REVIEW moved from 10 to 2.
Q2 lexical leader 19285 discusses high crude prices before OPEC meets.
Semantic leader 2449 describes the effect of production limits on energy futures.
These are observations only. No judgments, metrics or tuning.

Project kernel measurements in milliseconds. Q1 first includes cold model
initialization after imports. Other first passes share models. Server and OS caches
were not flushed. These are single observations. Q5 skips both requests.

```text
Q1 first: process 8780.60, BM25 514.69, semantic 287.49, total 9582.78
Q1 repeat: process 55.03, BM25 60.10, semantic 59.84, total 174.98
Q2 first: process 41.05, BM25 71.28, semantic 33.38, total 145.71
Q2 repeat: process 24.03, BM25 48.13, semantic 50.55, total 122.72
Q3 first: process 17.95, BM25 33.77, semantic 24.26, total 75.97
Q3 repeat: process 18.14, BM25 31.42, semantic 31.19, total 80.75
Q4 first: process 14.13, BM25 31.73, semantic 27.88, total 73.74
Q4 repeat: process 16.38, BM25 32.97, semantic 24.44, total 73.79
Q5 first: process 17.89, BM25 0.00, semantic 0.00, total 17.90
Q5 repeat: process 11.77, BM25 0.00, semantic 0.00, total 11.78
```

### Verification and 08-B

Five code cells ran successfully in the project kernel. Notebook contains measured
outputs. Ruff passed and 82 focused tests passed with three warnings in 12.71 s.

```powershell
$env:HF_HUB_OFFLINE='1'
.\.venv\Scripts\python.exe -m ruff check src tests notebooks/08_search_ranking.ipynb
.\.venv\Scripts\python.exe -m pytest -q tests/test_search.py tests/integration/test_text_retrieval.py tests/test_temporal.py tests/test_geographic.py tests/test_geocoding.py tests/test_embeddings.py tests/integration/test_embeddings_model.py --tb=short --disable-warnings
```

Run notebooks/08_search_ranking.ipynb from a fresh project kernel with cached
MiniLM weights and the local index. Exact cosine cost grows with corpus size.
For 08-B handle time/place-only candidates including Q5, omitted or unresolved
signals, partial dates and missing article fields. BM25 and shifted cosine have
different scales. Choose fusion and decay parameters on separate training queries,
then freeze before evaluation. No fusion, time or place scoring implemented here.

## 2026-12-14 — 08-B implemented, pending review

Phase 08-A accepted. Branch phase-08 at f6bba2bbdbdaf85290587765c483ab318377b0fd.
Codex extended src/search.py (156 lines total, +110 net), notebook 08, Phase 08
tracking and tests/test_decay.py plus tests/integration/test_decay_search.py.
No new dependencies. Production index read only.

### Independent signals

- `date_interval(expression)` converts one resolved record to inclusive Python
  dates. Day uses the same endpoints, month and year use calendar boundaries,
  and range uses both stored endpoints. Reject a reversed interval.
- `temporal_search(es, query, limit=10, *, sigma_days=7, index="reuters21578")`
  returns id, title, score and publication date. The built-in Painless
  decayNumericGauss uses epoch days, interval midpoint and half-span offset.
  Distance is zero throughout the interval, including late on the final day.
  Outside, distance is days to the nearer endpoint. Nested temporal_expressions
  are optional future evidence about events. Keep them separate from publication
  date and use a nested query to preserve each expression's precision and bounds.
- `spatial_search(es, query, limit=10, *, sigma_km=500, index="reuters21578")`
  returns those keys plus geopoint, geopoint_source and distance_km. Native
  function_score gauss replaces the base score. The geo sort reports great-circle
  km on a sphere, not an ellipsoid. A country representative point can differ
  significantly from both article locations and polygon centroids.
- Both use the 08-A processed dictionary. Omission returns [] without a request.
  Supplied unresolved or multiple candidates raise ValueError. Do not silently
  select one. Preserve Phase 04 estimates as supplied. Sigma must be finite and
  positive. Exists queries exclude missing document fields before scoring.
  Sort by descending score then ascending keyword ID. Equal scores can produce
  large ties. Distances can underflow to score zero at very large separations.
- Gaussian score exp(-0.5 × (distance / sigma)²) is in [0,1]. Elasticsearch
  scale is the distance beyond offset at which the score equals decay. Setting
  decay to exp(-0.5) makes scale equal sigma, with score about 0.60653 at one sigma.

### Production observations

All seven notebook code cells executed in the project kernel. Two illustrative
SVG plots and results saved. IPython history was read-only, with no effect on cell
execution. Single wall times include requests and result formatting inside the
search functions, excluding query processing. Top-ten IDs in order:

```text
Q1
temporal_search 21.94 ms 1 10 100 101 102 103 104 105 106 107
spatial_search 16.85 ms 14655 1591 2290 3292 4226 4832 8110 8192 10828 12280
Q2
temporal_search 21.98 ms 10000 10001 10002 10003 10004 10005 10006 10007 10008 10009
spatial_search 15.29 ms 10735 16096 16180 17204 20034 21482 2966 10704 11838 13325
Q3
temporal_search omitted
spatial_search 12.37 ms 10259 10261 10265 10269 10270 10271 10273 10274 10275 10278
Q4
temporal_search 24.76 ms 11773 11774 11775 11776 11777 11778 11779 11780 11781 11782
spatial_search omitted
Q5
temporal_search 19.74 ms 18371 18372 18373 18374 18375 18376 18377 18378 18379 18380
spatial_search 11.55 ms 10005 10009 10013 10016 10043 10048 1008 10091 10122 10123
```

All active temporal top tens scored 1. Q1 spatial covered 0–211.990 km
(scores 1–0.9140410), Q2 115.865–116.475 km (0.9735077–0.9732320).
Q3 and Q5 spatial matches were at zero displayed km with score 1.
Q5's first temporal hit 18371 was published June 15. Its first London hit
10005 was published March 26. These are independent lists, not an intersection.
See notebook 08 for all dates, distances, titles and scores.

### Verification and next review

A disposable four-point fixture plus a missing-field record tested exact matches,
decreasing scores, interval edges, configurable sigmas and null exclusion.
The production Q5 test checked deterministic repeats. Final focused run passed
92 tests with three warnings in 11.42 s. Ruff passed.

```powershell
$env:HF_HUB_OFFLINE='1'
.\.venv\Scripts\python.exe -m ruff check src tests notebooks/08_search_ranking.ipynb
.\.venv\Scripts\python.exe -m pytest -q tests/test_decay.py tests/integration/test_decay_search.py tests/test_search.py tests/integration/test_text_retrieval.py tests/test_temporal.py tests/test_geographic.py tests/test_geocoding.py --tb=short --disable-warnings
```

For 08-C plan candidate coverage for textless queries and large ties. Avoid
restricting fusion to intersections of these top tens. Decide how missing evidence,
approximate dates and coarse points contribute. Reserve separate training queries
for calibration. No fusion, tuning or manual relevance judgments in this phase.

## 2026-12-14 — 08-C implemented, pending review

Branch phase-08 from d919f13889a73228b96856bbc615e0ae2da15585.
08-A and 08-B accepted. Codex extended src/search.py (276 lines, +120 net),
notebook 08 and Phase 08 tracking. Added tests/test_hybrid.py and
tests/integration/test_hybrid_search.py. No new dependencies. Existing 27-line
query processor unchanged. Production index read only, 21,578 documents.

### API for Phases 10 and 11

Pass `process_query((text, time, place), reference_date=...)` to
`hybrid_search(es, query, limit=10, *, variant="D", weights=None, sigma_days=7,
sigma_km=500, reward_all=True, index="reuters21578")`. Return rows contain id,
title, excerpt (first 200 content characters), date, geopoint, scores (active
normalized components only) and score (weighted sum). No vectors leave the
retrieval API. Use limit=20 for Phase 11 pooling with the same settings per variant.
Preserve the query tuple, variant and rank with each result. Do not label results
automatically. Q5 A/B have no active signals. Record these as inapplicable empty
lists and agree on evaluation treatment before computing metrics.

Empty tuple or no variant signals returns []. A supplied unresolved or multiple
time/place candidate raises ValueError even if a variant excludes that signal.
Report validation errors to the caller. Use the existing historical date policy.
Query weights are a complete dictionary of finite nonnegative numbers. Divide by
the sum for active signals once per query. Reject zero active sum. Missing document
evidence contributes zero, with no per-document adjustment.

Elasticsearch evaluates optional should clauses over the full index, without
shortlists, approximate kNN or lexical prefilter. At least one active clause must
match. Documents lacking every active field/match have no evidence and are omitted.
Named inner clauses report raw contributions. Multiplicative outer weights avoid
overriding the spatial function's replace mode. Order by score then keyword ID.
A uses lexical, B lexical and semantic, C lexical and both decays, D all available.

- b/(b+10) monotonically saturates BM25 at a fixed half-score pivot of 10.
  This avoids dependence on top-k or query-specific extrema. It is a heuristic.
  b uses title^3 and content OR plus an optional second multi_match AND for
  multiword queries (all analyzed terms in one field). The original independent
  lexical_search remains plain OR. Partial matches remain candidates.
- Divide the existing cosine + 1 by two. A missing vector contributes zero.
- Retain publication-day interval and spherical point Gaussians from 08-B.
  Keep event time distinct. No additional nested score, country membership
  bonus or PLACES label feature. Extra mentions can refer to unrelated events.

### Training-only comparison

Reserve these four tuples exclusively for calibration. Notebook 08 lists top-five
candidate IDs for each profile for human review. Compared OR, OR with AND bonus,
bonus with 40/40/10/10 percent weights, and bonus with scales 14 days/1000 km.
Inspected actual text, dates and locations. Examples:

- Coffee production / March 1987 / Colombia. The wide profile moved April 8
  story 15198 to second. The text-heavy profile raised Madagascar report 7143
  to third. Both weaken the intended time or place constraint.
- Car exports / April 1987 / Japan. The bonus moved 16760, reporting Japanese
  vehicle exports on April 17, above March 30 article 10680. The Tokyo point
  for leader 10740 obscures that the body also concerns Nissan Mexicana.
- Gold mining / June 1987 / South Africa. Toronto earnings article 17791 led all
  profiles despite a near-zero spatial score. Country point distance is a weak
  proxy for coverage. A reporting city and an event country can differ.
- Bank profits / March 1987 / New York. With the bonus, New York Citicorp
  article 9048 rose to second behind Washington-based banking report 3029.
  Its body discusses expected growth in retail banking income.

Locked for these runs before Q1–Q5: bonus on, 0.35 lexical, 0.35 semantic,
0.15 temporal, 0.15 spatial, 7 days and 500 km. Retain those starting numbers
because the alternatives showed tradeoffs without a consistent reason to change.
No human labels or metric claims. Review training candidates and confirm/freeze
the configuration before formal Phase 11 evaluation. Never tune on Q1–Q5.

### Measured production results

Retrieval-only milliseconds with processed queries, then IDs in rank order.

```text
Q1 (cocoa harvest, February 1987, Brazil)
A 27.61 ms [15095, 17568, 1, 20005, 18397, 11459, 4470, 15106, 1582, 1785]
B 34.54 ms [1, 15095, 4470, 17568, 11459, 18397, 20005, 11811, 14204, 3225]
C 49.22 ms [1, 1582, 1785, 275, 2521, 4470, 3225, 934, 1246, 1591]
D 54.98 ms [1, 1582, 1785, 275, 4470, 3225, 2521, 15095, 3190, 17568]
Q2 (oil prices OPEC, last week of March 1987, Persian Gulf)
A 33.53 ms [19285, 19588, 17359, 6177, 6208, 3571, 144, 1909, 17478, 597]
B 38.89 ms [19285, 19588, 6208, 6177, 17359, 3571, 597, 144, 17478, 19497]
C 45.24 ms [8610, 8672, 6348, 10632, 13236, 5167, 5273, 6996, 6177, 6208]
D 49.57 ms [8610, 8672, 6348, 10632, 5167, 6996, 13236, 5273, 6208, 6177]
Q3 (interest rates, , Tokyo)
A 23.26 ms [17063, 17247, 322, 3493, 12073, 14642, 15310, 15552, 1995, 20769]
B 28.09 ms [322, 13024, 7310, 12084, 7538, 16083, 2952, 17191, 11776, 20759]
C 27.97 ms [322, 7538, 17448, 17943, 17883, 2988, 16074, 221, 225, 17077]
D 39.78 ms [322, 7538, 221, 16074, 225, 17448, 17883, 17943, 17077, 8103]
Q4 (grain exports, April 1987, )
A 26.67 ms [13179, 14716, 4637, 11065, 11316, 12361, 12428, 13173, 13861, 7215]
B 33.17 ms [14716, 12428, 11065, 11316, 13179, 4637, 7215, 13173, 13861, 15500]
C 33.95 ms [13179, 14716, 12361, 12428, 13173, 13861, 11316, 15500, 11065, 12711]
D 42.27 ms [14716, 12428, 13179, 11065, 11316, 13173, 13861, 15500, 12361, 15914]
Q5 (, 15 June 1987, London)
A 0.04 ms no active signals
B 0.01 ms no active signals
C 25.62 ms [18395, 18396, 18435, 18438, 18446, 18474, 18483, 18495, 18497, 18499]
D 26.24 ms [18395, 18396, 18435, 18438, 18446, 18474, 18483, 18495, 18497, 18499]
```

| Query | D top ID | Final | Lexical | Semantic | Time | Place |
|---|---|---|---|---|---|---|
| Q1 | 1 | 0.69646 | 0.75777 | 0.80300 | 1.00000 | 0.00125 |
| Q2 | 8610 | 0.79132 | 0.75848 | 0.77400 | 1.00000 | 0.69966 |
| Q3 | 322 | 0.85555 | 0.86022 | 0.78897 | - | 1.00000 |
| Q4 | 14716 | 0.86189 | 0.86181 | 0.80279 | 1.00000 | - |
| Q5 | 18395 | 1.00000 | - | - | 1.00000 | 1.00000 |

A separate depth-1000 check confirmed Q2 article 8610 went from B rank 44 to D
rank 1. It quotes Kuwait's oil minister on OPEC output and prices on March 24,
inside March 23–29. Article 19285, a June 19 US crude price story from New York,
fell from 1 to 53. Its time and place scores were effectively zero. Q5's top
London result 18395 was absent from both standalone top tens. Q1's Bahia story
received spatial 0.00125 despite being in Brazil, illustrating point bias.

Fresh Python process after imports, cached weights, Q1 D: 10,409.05 ms processing
plus 113.62 ms search, 10,522.67 ms total. Immediate repeat 27.66 + 94.64 =
122.30 ms. No server cache flush. Notebook warm end-to-end D times for Q1–Q5
were 95.52, 103.56, 69.61, 87.74 and 57.46 ms. Single observations only.
Exact vector scoring scales linearly and named breakdowns add work per hit.

### Verification

All ten code cells executed in the project kernel with outputs saved. IPython
history was read-only. Focused pytest passed 29 tests (3 warnings) in 16.08 s.
Ruff passed. The missing-evidence test creates and removes a UUID fixture index.

```powershell
$env:HF_HUB_OFFLINE='1'
.\.venv\Scripts\python.exe -m ruff check src tests notebooks/08_search_ranking.ipynb
.\.venv\Scripts\python.exe -m pytest -q tests/test_search.py tests/test_decay.py tests/test_hybrid.py tests/integration/test_text_retrieval.py tests/integration/test_decay_search.py tests/integration/test_hybrid_search.py --tb=short --disable-warnings
```

## 2026-12-14 — Country spatial correction, pending review

Branch phase-08, base 460815cd3c011dfa5a7d21c5667b35efd01c0434.
Codex updated src/search.py (332 lines), notebook 08, tests/integration/test_country_search.py
and Phase 08 tracking. Same public signatures, production mapping, index and dependencies.

### Selection and evidence

A country is identified by a resolved country_representative record with an ISO
country code. Reuse the verified Natural Earth 1:50m cache from indexing, pycountry
and Shapely to construct oriented polygons. Elasticsearch geo_shape tests the
article geopoint directly. Boundaries and filters are cached for 16 codes.
Initial counts on the 21,578 documents, before excluding centroid-derived points:

| Country | Point inside | Resolved nested mention | Both |
|---|---:|---:|---:|
| Colombia | 29 | 68 | 25 |
| Japan | 768 | 1342 | 578 |
| South Africa | 80 | 125 | 57 |
| Brazil | 98 | 335 | 81 |

Japan alone has 764 mentions outside the point intersection, including possible
missing points. A mention-only rule would conflate reporting location and subject.
Membership alone misses coastal locations. Salvador (-12.976, -38.491) lies
about 1.92 km outside the generalized coastline. The source mentions Bahia
with a resolved BR code. Give score 1 inside the polygon or within its 0.05°
margin with the same nested record matching both country and resolved=true.
The margin is a map tolerance, not a constant kilometer radius. It can cross
borders and differs by latitude. It is not a relevance weight.
Exclude country_centroid provenance from this bonus. No direct PLACES lookup.
The original Gaussian fallback still uses the indexed point, which can itself
be a centroid. Body-derived points can also represent a mention.

Shared _spatial uses dis_max (maximum, no additive bonus) with the existing
Gaussian for countries with coordinates. Cities, facilities and natural features
use only the existing distance rule. A resolved country with a polygon but no
coordinates uses membership alone and omits distance_km. Without a polygon,
use a valid point or raise ValueError. Unresolved inputs still raise. Missing
document points yield no spatial hit and zero when another signal matches.
The distance column always refers to the query point, not the border. Large
in-country ties sort by keyword ID. The exact full-index hybrid query and
normalized per-signal breakdown are unchanged.

### Training candidates for human review

The notebook replays the same training tuples without the country marker to
isolate the point-only baseline. Spatial top tens, before and after:

```text
(coffee production, March 1987, Colombia)
point spatial [10100, 1212, 12689, 13007, 13184, 15198, 15329, 15357, 15687, 15725]
current spatial [10100, 1212, 12689, 13007, 13184, 15198, 15329, 15357, 15687, 15725]
(car exports, April 1987, Japan)
point spatial [10204, 10696, 10697, 1079, 10807, 12366, 13692, 16567, 17245, 17274]
current spatial [10204, 10259, 10261, 10265, 10269, 10270, 10271, 10273, 10274, 10275]
(gold mining, June 1987, South Africa)
point spatial [1099, 1429, 6142, 4562, 4574, 2946, 309, 10339, 10372, 10646]
current spatial [10339, 10372, 10378, 10531, 10645, 10646, 1077, 1099, 11122, 12442]
(bank profits, March 1987, New York)
point spatial [1000, 10012, 10014, 10017, 10031, 10038, 10045, 10051, 10056, 10061]
current spatial [1000, 10012, 10014, 10017, 10031, 10038, 10045, 10051, 10056, 10061]
```

Hybrid top-ten order stayed fixed for coffee, cars and banking. Coffee leader
1212 changed spatially from 0.97412 to 1. Japan leader 10740 went from 0.99994
to 1 despite its Mexico-related content. The New York control was unchanged.
South African gold report 8757 (Johannesburg) moved from D rank 3 to 1,
spatial 0.59986 to 1, final 0.66780 to 0.72783. Compare its March 24 publication
with the requested June and Toronto report 17791 (June 1, now second). Human
review should weigh the location and time tradeoff. No labels or metrics assigned.
Weights and scales stayed fixed throughout. No tuning on Q1–Q5.

### Handout rerun

Variant D, retrieval-only wall time in parentheses. Each line gives ID, combined
score and spatial score in rank order. A dash means omitted. Notebook 08 retains
the other components, titles, dates, excerpts, variants and independent runs.

```text
Q1 (82.70 ms)
  1 0.84627 1.00000
  4470 0.71107 1.00000
  17568 0.67184 1.00000
  11459 0.66827 1.00000
  1842 0.64230 1.00000
  9919 0.62866 1.00000
  15106 0.62733 1.00000
  15653 0.62389 1.00000
  2436 0.62200 1.00000
  1582 0.61538 0.00000
Q2 (29.28 ms)
  8610 0.79132 0.69966
  8672 0.79132 0.69966
  6348 0.76523 0.69966
  10632 0.73064 0.67558
  5167 0.72245 0.60736
  6996 0.71368 0.60736
  13236 0.71206 0.67558
  5273 0.71200 0.60736
  6208 0.69463 0.00000
  6177 0.68532 0.00000
Q3 (25.39 ms)
  322 0.85555 1.00000
  7538 0.84005 1.00000
  221 0.74590 1.00000
  16074 0.74463 1.00000
  225 0.74403 1.00000
  17448 0.74307 1.00000
  17883 0.73834 1.00000
  17943 0.73054 1.00000
  17077 0.70029 1.00000
  8103 0.69878 1.00000
Q4 (31.53 ms)
  14716 0.86189 -
  12428 0.86090 -
  13179 0.85304 -
  11065 0.85163 -
  11316 0.85147 -
  13173 0.84462 -
  13861 0.84424 -
  15500 0.84057 -
  12361 0.83572 -
  15914 0.80977 -
Q5 (17.25 ms)
  18395 1.00000 1.00000
  18396 1.00000 1.00000
  18435 0.99492 1.00000
  18438 0.99492 1.00000
  18446 0.99492 1.00000
  18474 0.95613 1.00000
  18483 0.95613 1.00000
  18495 0.95613 1.00000
  18497 0.95613 1.00000
  18499 0.95613 1.00000
```

- Q1 warm D including preprocessing 123.01 ms
- Q2 warm D including preprocessing 81.70 ms
- Q3 warm D including preprocessing 63.81 ms
- Q4 warm D including preprocessing 64.20 ms
- Q5 warm D including preprocessing 46.37 ms

Single measurements with warm models. Article 1 moved from spatial 0.00125 to
1 and total 0.69646 to 0.84627. Q2–Q5 D top-ten orders match the preceding run.
Full pytest passed 141 tests with six warnings in 46.64 s. Ruff passed. All
11 code cells ran in the project kernel. IPython history could not be written,
which did not affect outputs. Only disposable indices were used for test writes.

```powershell
$env:HF_HUB_OFFLINE='1'
.\.venv\Scripts\python.exe -m ruff check src tests notebooks/08_search_ranking.ipynb
.\.venv\Scripts\python.exe -m pytest -q --tb=short --disable-warnings
```
