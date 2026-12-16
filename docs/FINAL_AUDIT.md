# Phase 11 final audit

16 December 2026 | evaluation-review | baseline b9c4b52

## Decision

Ready for team review. All computations are complete. Keep Phase 11 sign-off open for the handout's by-hand annotation requirement. The reviewer confirmed checking 50 articles with proposed answers and predictions visible. This evidence establishes review, not independent annotation from scratch. Confirm course acceptance of this method or collect independent annotations before claiming full compliance. The report and demo deliverables are still outstanding.

## Data and method

- Reuters-21578, Distribution 1.0, restricted to teaching and research. Geography uses 500 unique articles sampled with seed 42. Compare deduplicated ISO country sets from title/body mentions against editorial PLACES. Exclude PLACES-derived point fallbacks. Macro means give undefined article metrics zero. The sample includes 41 both-empty cases. Editorial subjects omit some mentions.
- Temporal review used 50 selected short articles with explicit dates, replacing the seed 1102 set. The reviewer checked AI suggestions with predictions visible. Article 2208 was revised after comparison. Detection uses case-sensitive whitespace-normalized expressions per NEWID. The publication timestamp supplies context only. This easy sample and comparison exposure limit generalization.
- AI assisted coding, audit, temporal selection and proposals, and earlier keyword, location and date rules for suggested relevance grades. The team approved the review file. All 573 grades and reviewer assignments match that file exactly. No regrading or tuning during finalization. Reviewer numbers are assignments, not proof of individual independent decisions. The grades coincide with the suggestions. Disclose assistance and possible anchoring in the report.
- Each key combines query ID and NEWID. Verified identical sets against the blank official sheet and frozen pool before copying. 570 distinct articles, 287 assignments to reviewer 1 and 286 to reviewer 2. Grade counts 0 / 1 / 2 are 46 / 392 / 135. A high share of partial matches inflates binary hit rates. The optional 29 calibration rows stay blank. Earlier T1-T4 training evidence supported the all-term bonus, weights 0.35 / 0.35 / 0.15 / 0.15 and Gaussian sigmas 7 days and 500 km.
- A uses boosted BM25 with a monotonic saturation, B adds cosine, C adds time and space to A and D uses all available signals. Weights renormalize over active signals. Semantic cosine is mapped to [0,1]. Time scores inside an inclusive interval are 1. Country membership complements arc-distance decay. No changes to scoring.
- P@10 counts grades 1 and 2 divided by ten. AP sums precision at relevant ranks through 20 divided by all relevant articles in the query pool. MAP averages AP. This is pooled, truncated MAP. Unjudged articles outside the union remain unknown. nDCG@10 uses exponential gain and log2 discount against the ideal pooled list.

## Extraction

| Evaluation | Precision | Recall | F1 |
|---|---:|---:|---:|
| Geographic micro | 69.62% | 48.16% | 56.94% |
| Geographic article macro | 34.95% | 36.61% | 34.80% |
| Temporal detection | 100% | 97.18% | 98.57% |

Geography had 275 TP, 120 FP and 296 FN. The US accounted for 198 misses. Temporal extraction detected 69 of 71 expressions, with zero extras. The two missed expressions had unknown values. Of 69 resolvable references, 67 normalized correctly (97.10%). The intervals in 12004 and 2208 stayed unresolved. See [notebook 10](../notebooks/10_extraction_evaluation.ipynb) for examples.

## Retrieval

Each cell is P@10 / AP / nDCG@10. Mean rows use MAP. See [notebook 11](../notebooks/11_retrieval_evaluation.ipynb) for query tuples and plots.

| Query | A | B | C | D |
|---|---|---|---|---|
| Q1 | 0.7000 / 0.3619 / 0.7088 | 1.0000 / 0.7433 / 1.0000 | 0.4000 / 0.2217 / 0.6798 | 0.5000 / 0.3159 / 0.7453 |
| Q2 | 1.0000 / 0.4444 / 0.5821 | 1.0000 / 0.4444 / 0.5821 | 1.0000 / 0.4444 / 0.6925 | 1.0000 / 0.4444 / 0.6925 |
| Q3 | 1.0000 / 0.4651 / 0.4067 | 1.0000 / 0.4284 / 0.5368 | 0.9000 / 0.2910 / 0.7915 | 1.0000 / 0.3840 / 0.8988 |
| Q4 | 1.0000 / 0.6667 / 0.7643 | 1.0000 / 0.6667 / 0.7623 | 1.0000 / 0.6667 / 0.9069 | 1.0000 / 0.6667 / 0.8800 |
| Q5 | 0.0000 / 0.0000 / 0.0000 | 0.0000 / 0.0000 / 0.0000 | 1.0000 / 1.0000 / 1.0000 | 1.0000 / 1.0000 / 1.0000 |
| Q6 | 1.0000 / 0.4255 / 0.3333 | 1.0000 / 0.4255 / 0.5368 | 1.0000 / 0.4255 / 1.0000 | 1.0000 / 0.4255 / 0.9576 |
| Q7 | 1.0000 / 0.6667 / 1.0000 | 1.0000 / 0.6667 / 1.0000 | 1.0000 / 0.6667 / 1.0000 | 1.0000 / 0.6667 / 1.0000 |
| Q8 | 1.0000 / 0.4762 / 0.6592 | 1.0000 / 0.4762 / 0.5821 | 0.9000 / 0.2910 / 0.9359 | 0.8000 / 0.3164 / 0.8989 |
| Q9 | 0.8000 / 0.3737 / 0.6020 | 1.0000 / 0.5000 / 0.7333 | 0.9000 / 0.4583 / 0.7496 | 1.0000 / 0.4738 / 0.8304 |
| Q10 | 1.0000 / 0.5263 / 0.4074 | 1.0000 / 0.5263 / 0.4074 | 1.0000 / 0.3688 / 0.8207 | 1.0000 / 0.4314 / 0.8676 |
| Q11 | 1.0000 / 0.5556 / 0.3333 | 1.0000 / 0.5556 / 0.3333 | 1.0000 / 0.5556 / 0.9368 | 1.0000 / 0.5556 / 0.9074 |
| Q12 | 1.0000 / 0.4444 / 0.3965 | 1.0000 / 0.4444 / 0.3333 | 1.0000 / 0.3927 / 0.6460 | 1.0000 / 0.3709 / 0.8005 |
| Q13 | 1.0000 / 0.6897 / 0.5160 | 1.0000 / 0.6897 / 0.5160 | 1.0000 / 0.6897 / 1.0000 | 1.0000 / 0.6897 / 0.9545 |
| Q14 | 1.0000 / 0.8000 / 1.0000 | 1.0000 / 0.8000 / 1.0000 | 1.0000 / 0.8000 / 1.0000 | 1.0000 / 0.8000 / 1.0000 |
| Q15 | 1.0000 / 0.6250 / 0.6889 | 1.0000 / 0.6250 / 0.6915 | 1.0000 / 0.5026 / 0.7092 | 1.0000 / 0.5050 / 0.6460 |
| All 15 | 0.9000 / 0.5014 / 0.5599 | 0.9333 / 0.5328 / 0.6010 | 0.9400 / 0.5183 / 0.8579 | 0.9533 / 0.5364 / 0.8720 |
| Comparable 14 | 0.9643 / 0.5372 / 0.5999 | 1.0000 / 0.5709 / 0.6439 | 0.9357 / 0.4839 / 0.8478 | 0.9500 / 0.5033 / 0.8628 |

Q5 has no text. A and B return no hits and score zero in the 15-query mean. Both C and D use time and location, with the two fully relevant London items first. Excluding this structural advantage changes the interpretation of D's results.

| D against A on the 14 comparable queries | Improved | Regressed | Tied | Mean change |
|---|---:|---:|---:|---:|
| P@10 | 1 | 2 | 11 | -0.0143 |
| AP | 1 | 6 | 7 | -0.0339 |
| nDCG@10 | 11 | 1 | 2 | +0.2629 |

Q9 alone improved both binary metrics. Q1 and Q8 lost precision. Q3, Q10, Q12 and Q15 also lost AP. Q6 gained 0.6243 nDCG by bringing six full matches to the first six ranks while A's top ten were partial. Q7 and Q14 tied on every measure. Q7 has only partial matches throughout the pool, so perfect nDCG there carries little evidence of quality. B has the highest comparable MAP. D has the highest graded ranking quality.

### Q1-Q5 top ten

Live API order matched D for every row. NEWIDs run left to right.

- Q1  1, 4470, 17568, 11459, 1842, 9919, 15106, 15653, 2436, 1582
- Q2  8610, 8672, 6348, 10632, 5167, 6996, 13236, 5273, 6208, 6177
- Q3  322, 7538, 221, 16074, 225, 17448, 17883, 17943, 17077, 8103
- Q4  14716, 12428, 13179, 11065, 11316, 13173, 13861, 15500, 12361, 15914
- Q5  18395, 18396, 18435, 18438, 18446, 18474, 18483, 18495, 18497, 18499

### Three observed failures

**Q1, cocoa harvest in Brazil in February.** D moved the Bahia review (NEWID 1, grade 2) from A's third place to first. But Rio coffee quotas (1842, grade 0) ranked fifth above Indonesian cocoa exports (275, grade 1) at 12. Neither was in A's top 20. The March 4 coffee story had weaker lexical evidence (0.401 vs 0.612) and similar semantic similarity after scaling (0.641 vs 0.649). Its Brazil score of 1 vs 0 offset that deficit despite the March 2 alternative being closer to February. Final scores were 0.642 vs 0.585. The location match helped the best answer and also promoted a different commodity. P@10 fell from 0.7 to 0.5.

**Q8, wheat crop in Canada in June.** The June 2 Winnipeg report (18306, grade 0) discusses Manitoba rain, cereals and oilseeds without naming wheat. It ranked third above the March 4 Canadian Wheat Board price report (1674, grade 1) at five. Both were absent from A's top 20. Both scored 1 spatially. The temporal contribution of 0.15 vs effectively zero overcame weaker lexical and semantic signals (0.639 and 0.711 vs 0.720 and 0.745). Scores were 0.773 vs 0.663. The approved zero is debatable given the crop context. D found two full matches first but lost 0.20 in P@10.

**Q15, Malaysian rubber exports.** This is a graded ordering failure. D had no grade-zero top-ten hit here. The Kuala Lumpur shortage report (10615, grade 1) rose from outside A's top 20 to fourth. The Singapore meeting report (15424, grade 2) fell from third to 17th. It describes Malaysia's participation and the producers' share of global rubber exports. Its lexical and semantic signals were stronger (0.770 and 0.817 vs 0.661 and 0.764), but spatial scores were 0.062 vs 1. With no time filter the effective spatial weight was 0.15/0.85. D scored the reports 0.664 vs 0.763. Reporting location can obscure cross-border coverage. nDCG fell from 0.689 to 0.646. The regional article's full grade is a judgment call.

The strict zero-above-positive rule in notebook 12 found only Q1 and Q8. The third case uses a partial-above-full inversion in the sole comparable nDCG regression. Grades and retrieval settings were left intact.

## Requirements and audit scope

Reviewed the original handout sections 1-7, README, progress, historical handoffs 03-11 (01-02 are in progress documentation), source and script modules, tests, notebooks, settings, web client, dependency and setup files. Used static import and function-reference checks, compilation, execution and regression tests. Coverage is evidence for exercised lines, not a guarantee for every branch.

| Handout item | Status | Evidence and limits |
|---|---|---|
| 1-3. Python, shared architecture and data | Verified | Python 3.15.2 Windows environment, local ES 8.15.5 and one shared index. Query and indexing pipelines share normalization and encoding. Team size and individual contributions need team confirmation. |
| 1. Stream, clean and count | Verified | 22 Latin-1 SGML files, tolerant parsing, entity and control cleanup, 21,578 unique IDs, no schema errors. Missing raw title/body/dateline 737/2,535/2,535. Kept 1,798 BRIEF and 737 UNPROC, recovered 736 bodies. Parsed 875 bylines with no invented email. |
| 2. Temporal | Verified | Title and content, spaCy DATE and dateparser, source-relative dates, surface text, ISO partial dates, approximation flags and intervals. Uncertain 15370 retained. See errors above. |
| 2. Geographic | Verified | GPE/LOC/FAC, permitted offline GeoNames via PyWorldAtlas and SQLite cache. Context, feature type and prominence help disambiguate Salvador and Georgia. Unresolved names remain explicit. |
| 3. Mapping and settings | Verified | [JSON](../config/index_mapping.json) strict mapping, English title, keyword and 3-15 edge prefixes, HTML stripping, standard tokenizer, lowercase, English stops, minimum three and Porter. Nested authors, dates and places, geo points, timestamps, keywords and 384-dimensional cosine vector. Notebook 04 returned shower, continu, throughout, week, bahia for the handout content example. Include analyzer evidence in the report. |
| 4. Bulk, recovery and provenance | Verified | Batches 500-2000, guarded opt-in rebuild, failure IDs and final count. Dateline city then modal resolved body point then first label centroid then empty. Median exact date fallback. 17192 has invalid time and no usable substitute. Notebook 06 indexed 30/30 in an isolated demo. No production rebuild. |
| 5a. Typeahead | Verified | Prefix match then AUTO fuzzy fallback with deduplication. co/coc/cocao/opec returned 0/10/10/10 and both cocoa inputs put NEWID 1 first. |
| 5b. Retrieval | Verified | All 15 tuples replayed including Q1-Q5. 58 applicable top-20 lists, 1,160 hits. Two inapplicable empty lists. Ranking change and examples above. |
| 5c. Geographic aggregation and map | Verified | Nested terms and reverse-nested distinct counts. Top ten, zero reported mention error, map in notebook 09, 4,298 names, 47,556 mentions. U.S. 7,114 mentions / 3,277 articles vs 12,541 usa labels. Different semantics. Optional heat map omitted. |
| 5d. Daily plot and query | Verified | 237 inclusive days from Feb 26 to Oct 20, 179 empty, 21,577 dated documents. Crude oil near Persian Gulf returned 38. All matches aggregated. |
| 5. REST | Verified | HTTP GET /, /docs and /api/ routes autocomplete, search, analytics/geo, analytics/locations, analytics/timeline and outlines. Invalid inputs and outages covered. |
| 5. Web interface | Implemented | Served root, inspected date modes, presets, state, autocomplete, excerpts, geography and timeline handlers. JavaScript syntax checked. Browser host unavailable, no interactive or visual confirmation this run. |
| 6. Country evaluation | Verified | Random 500 and metrics above. |
| 6. By-hand temporal annotation | Partially implemented | All 50 manually reviewed with assistance. Course acceptance of that method remains open. |
| 6. Retrieval and errors | Verified | Complete approved 0-2 judgments, attribution, pooled metrics, comparisons and three diagnoses. No independent agreement estimate. |
| 7. Git, README, Compose, separate settings | Verified | Local checks below. Fresh environment and cross-platform rebuild not attempted. |
| 7. Report and presentation | Missing | Deferred by request. Prepare 8-12 pages with design, examples, errors, weights, tables, contributions, citations and AI disclosure. Prepare ten-minute slides and live demo. Team members must explain all code. |

## Corrections and repository hygiene

- Previously incomplete timed-out search or suggestion responses could be presented as complete. Both now raise on timeout, autocomplete also rejects partial shard results. Regression checks expect HTTP 503. Successful results are unchanged.
- Matched the environment check to the indexer's 8.15.5 requirement and the actual offline provider. Removed unused geopy. Declared a TestClient transport for supported Python versions. The installed environment used httpx2. Python 3.10 with httpx was not tested.
- Removed a local machine path from notebook 02 warning output. Refreshed 10-12, retained earlier experiments and historical handoffs. Removed obsolete pending counts from active documentation. No other confirmed dead public functions or interchangeable implementations identified. Checks for common credential markers and absolute home paths found no remaining matches in tracked project text. This is not a guarantee about historical commits.
- Stopped tracking data/calibration_articles.txt, data/relevance_articles.txt, data/temporal_articles.txt and data/temporal_comparison.txt. Preserved identical local copies. Ignore generated data, coverage and caches. Source SGML stays intact. Removed evaluation/relevance_review.csv after exact row verification. Reviewer numbers are in notes. Historical commits still contain earlier files.
- Baseline to review tree: 118 to 114 tracked files, 53 Python files both times, 5,744 to 5,770 physical Python lines including tests, blanks and comments. Ten notebooks and 54 executed code cells. No new runtime framework.

## Verification record

From the root with the project environment active and local models cached:

```sh
python scripts/check_environment.py
python -m pip check
python -m scripts.parse_dataset --sample 0
python -m scripts.index_documents --help
python -m uvicorn src.api:app --host 127.0.0.1 --port 8011
# In another activated terminal
python -m pytest -q
python -m ruff check
git diff --check
git diff --cached --check
```

Run all cells in 02, 04, 05, 06, 07, 08, 09, 10, 11 and 12 with the project kernel. This audit used nbclient with cached models. The setup and production recreation commands were inspected only. Tested the README server command on alternate port 8011. No operating-system browser bridge was available.

- Full pytest passed 206 tests in 42.70 seconds with six deprecation warnings (three native types and three Shapely transforms). Separate coverage run passed 206 tests in 49.54 seconds. Coverage.py measured 1,548/1,698 statements (91%) across src and scripts. Setup, environment and indexing CLI wrappers had no pytest statement coverage. The latter two were exercised separately. Ruff and whitespace checks passed.
- Transient audit dependencies initially caused collection of third-party tests. Windows temporary directory access then caused 59 fixture setup errors. Isolated the project tests with a fresh temporary fixture directory, removed audit libraries and reran plain pytest successfully. Notebook execution emitted Windows event-loop and kernel transport warnings. Keep the service and kernels local.
- Production UUID btb4VvUDSxqxHk4TJzod5w unchanged. Count and full ID scan matched 1-21578. Primary indexing, failure and delete counters stayed zero. Single-node yellow health reflects unassigned replicas. No production writes.
- Full live replay matched the saved order for every variant before and after the timeout change. Ordered SHA-256 `7743b589ab73a06fd068af55ee0f0d71af507018b1f57645d9f668a28f46d2cf`. Private snapshot SHA-256 `ddca87c838704effe70e83307268d9771663514caea938dda9385a92ba5f8bf9`. Keep that file private. The order checksum covers rankings only. No edits to the freeze, calibration rows, temporal labels, raw files, mapping or scoring parameters.
