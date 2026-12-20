# Project progress

Check a phase after acceptance. Record commands, results and outstanding issues below each phase.
Phases 03–06 cover Tasks 1–4, 07–10 cover Task 5, and 11 covers Task 6. The rubric totals 100 points.

## Phase 01

- [x] 01 — Environment Setup
  - [x] Prepare the virtual environment, dependencies and spaCy en_core_web_lg.
  - [x] Start Elasticsearch 8.15.5 locally with Docker Compose.

**Status** Accepted by the user.

**Acceptance** The full environment check passes for Python, dependencies, model, 22 files and cluster health.

- **Implementation notes** User confirmed successful validation. See README.md for platform commands.
- **Tests and results** User-reported pass of scripts/check_environment.py.
- **Known limitations** No independent rerun in Phase 02. The check does not build an index.

### Shared project terminals

The [workspace shortcuts](../README.md#shared-terminal-shortcuts) use one
Python dispatcher with PowerShell and Bash entry points. Make delegates
its existing targets to that file. AI assisted implementation and testing.
Windows PowerShell 5.1 ran `ir test -q` (208 passed, six deprecation warnings).
Ruff initially requested explicit exit-code handling. After making check=False
explicit, `ir lint`, `ir test -q tests/test_ir.py` and `git diff --check` passed.
Ubuntu under WSL ran Bash with the project init file, `ir help`,
`ir check --help` and `python3 -m unittest discover -s tests -p test_ir.py`
(two passed). Bash retained both test and help builtins. Used a temporary
Linux environment without project dependencies. No Linux full suite or
native desktop test. Make was unavailable. Tested shell startup directly,
not the VS Code GUI. Browser dispatch was mocked. Setup and Compose commands
were not run during shortcut verification.

Follow-up: `ir open` now runs Compose, waits for the archive and requests
the browser. It replaces the separate services and serve commands. Verified
HTTP 200 on /openapi.json and / on Windows with a running Docker engine,
substituting an HTTP check for browser launch. Cold Docker Desktop startup
and server reuse were mocked. Three tests passed on both Windows
(`python -m pytest -q tests/test_ir.py`) and Ubuntu WSL
(`python3 -m unittest discover -s tests -p test_ir.py`). Ruff passed.

## Phase 02

- [x] 02 — AGENTS.md and Project Organization
  - [x] Write permanent instructions and a checklist aligned with handout §§4–7.
  - [x] Verify scope, line count, coverage and grading.

**Status** Accepted by the user

**Acceptance** AGENTS.md has fewer than 200 lines, all phases are represented and marks total 100. Only the two requested files are added.

- **Implementation notes** Codex assisted with drafting and checking both documents.
- **Tests and results** PowerShell line and rubric checks, handout review and git status --short --untracked-files=all.
- **Known limitations** Documentation only.

## Phase 03

- [x] 03 — Parsing and Data Cleaning (10 points)
  - [x] Stream one dictionary per REUTERS block across all 22 latin-1 files. Decode entities and handle malformed SGML and control characters.
  - [x] Map NEWID, title, body as content, ISO publication timestamp, dateline, places, topics and authors. Split bylines into first_name and last_name with null email.

**Status** Accepted by the user.

**Acceptance** Report 21,578 unique articles and separate missing title, body and dateline counts. Check NEWID 1, BRIEF and UNPROC records.

- **Implementation notes** See the [Phase 03 handoff](handoffs/phase-03.md) for the parser contract and commands.
- **Tests and results** 14 unit tests and one corpus test passed. Phase Ruff checks passed. CLI verified 21,578 unique IDs in 22 files. Missing TITLE 737, BODY 2,535 and DATELINE 2,535. All reference counts matched.
- **Known limitations** 15370 has an uncertain source date, 17192 has an invalid hour and 12793 has no usable text.

## Phase 04

- [x] 04 — Temporal and Geographic Extraction (20 points)
  - [x] Extract temporal_expressions from titles and bodies. Store surface text and ISO values or ranges relative to publication dates.
  - [x] Extract GPE, LOC and FAC mentions into georeferences with text, coordinates and country where resolved. Cache each distinct lookup locally and respect rate limits.

**Status** Accepted through 04-D. Corpus extraction ran during indexing. See Phase 11 for evaluation results.

**Acceptance** Both arrays exist for every article. Verify relative dates, week ranges,
cache reuse and ambiguity handling for Salvador and Georgia. Document the rules.

- **Implementation notes** See the [Phase 04 handoff](handoffs/phase-04.md) for the
  temporal and georeference schemas, normalization and disambiguation rules, cache,
  licensing, and model/data limitations.
- **Tests and results** First 100 articles offline, 163/259 temporal and 145/173 geographic records resolved. Warm cache hit all 110 lookups. These measure coverage only.
- **Known limitations** Representative country points, ambiguous mentions and incomplete place coverage. See the Phase 05 handoff for updated provider details.

## Phase 05

- [x] 05 — Elasticsearch Mapping and Settings (15 points)
  - [x] Export explicit JSON with English title, title.keyword and title.autocomplete edge n-grams (3–15).
  - [x] Analyze content with html_strip, standard tokenizer, lowercase, English stop words, minimum length 3 and Porter or kstem.
  - [x] Map nested authors, temporal_expressions and georeferences with typed names, keyword email, date values, searchable and aggregatable place names and geo_point locations. Include publication date, geopoint, dense content_vector and keyword places/topics.

**Status** Accepted through 05-B.

**Acceptance** Verify field types and capture _analyze output for the handout examples, including the Bahia sentence, for the report.

- **Implementation notes** See [Phase 05 handoff](handoffs/phase-05.md).
- **Tests and results** 86 tests passed. Ten enriched articles round-tripped on Elasticsearch 8.15.5. Analyzer, nested, geo-distance and kNN checks passed.
- **Known limitations** The strict date format was restored in Phase 06. See the Phase 06 handoff for ambiguous temporal expressions.

## Phase 06

- [x] 06 — Document Indexing (10 points)
  - [x] 06-A — Verify reusable CPU embeddings on a bounded Reuters sample.
  - [x] Recreate only the project index. Embed title plus content and bulk load batches of 500–2,000 using NEWID as _id.
  - [x] Record geopoint_source in priority order of dateline city, most frequent body place, first PLACES country centroid, then empty.
  - [x] Use publication dates. If a date is absent, document any approximation from the median normalized temporal expressions.

**Status** Accepted through 06-B, including the temporal integrity correction.

**Acceptance** Repeated rebuilds log failures and print a verified final count of 21,578. Test each fallback.

- **Implementation notes** [Phase 06 handoff](handoffs/phase-06.md) covers CPU embeddings, indexing and reproduction.
- **Tests and results** 97 passed. Scoped Ruff passed. Disposable rebuild and notebook passed. Full run verified 21,578 distinct IDs with zero failures.
- **Temporal correction** Strict date format restored. All 21,578 IDs verified, zero malformed values, 110 tests passed. See the Phase 06 handoff.
- **Known limitations** 2,115 missing points, one missing date and one missing vector. Ambiguous temporal mentions remain unresolved. Single-node replica unassigned.

## Phase 07

- [x] 07 — Title Autocomplete (10 points)
  - [x] Return the top 10 matching titles from character three onward. Explain the fuzzy matching strategy.

**Status** Reviewed and accepted. [Integrated verification](INTEGRATION_AUDIT.md).

**Acceptance** Demonstrate no results for co, cocoa titles including BAHIA COCOA REVIEW for coc and cocao, and relevant titles for opec oil.

- **Implementation notes** [Phase 07 handoff](handoffs/phase-07.md) covers exact prefix ranking, AUTO fallback and notebook 07.
- **Tests and results** 21,578 IDs verified. 19 tests and scoped Ruff passed. Executed notebook 07 returned no results for co, BAHIA COCOA REVIEW first for coc and cocao, 10 OPEC titles and 9 distinct opec oil titles.
- **Known limitations** Short prefixes can be ambiguous. Long words require correct spelling. Latency measured locally.

## Phase 08

- [x] 08 — Search and Ranking (15 points)
  - [x] Accept optional text, time and place components. Reuse Phase 04 for date ranges and coordinates.
  - [x] Compare separate BM25 and cosine rankings for Q1–Q4 and verify Q5 skips text retrieval.
  - [x] Verify independent Gaussian scores on inclusive publication intervals and great-circle distances, including textless Q5.
  - [x] Combine BM25, cosine and Gaussian time and place scores. Inspect country-point bias.
  - [x] Compare weights and scales on separate training queries and lock settings for the demonstration.
  - [x] Confirm settings from the training evidence before held-out evaluation. Manual calibration grades optional.

**Status** Reviewed and accepted including country scoring. [Integrated verification](INTEGRATION_AUDIT.md) passed 160 tests. The user approved the Phase 11 freeze based on training evidence.

**Acceptance** Report the top 10 for each handout query Q1–Q5 and explain at least one ranking change caused by time or place.

- **Implementation notes** See the [Phase 08 handoff](handoffs/phase-08.md) for interfaces, rankings and timings.
- **Tests and results** 141 tests and Ruff passed. Notebook 08 compared four training queries and reran Q1–Q5. Salvador scored 1 for Brazil.
- **Known limitations** Generalized borders need a small tolerance with corroborating evidence. Reporting location can differ from event location. Training observations have no manual grades.

## Phase 09

- [x] 09 — Analytics (5 points)
  - [x] Use nested terms on georeferences.text for the top 10 places with distinct article counts. Map them and compare with Reuters PLACES counts.
  - [x] Plot a daily date_histogram with calendar_interval 1d from 26 February to 20 October 1987. Accept an optional query tuple.

**Status** Reviewed and accepted.

**Acceptance** Verify the map, label comparison and daily totals. Demonstrate unfiltered coverage and crude oil near the Persian Gulf.

- **Implementation notes** [Phase 09 handoff](handoffs/phase-09.md) covers aggregation semantics and notebook 09.
- **Tests and results** 170 tests passed. All six code cells ran. 21,577 dated articles across 237 buckets. Crude oil near the Persian Gulf matched 38 articles within 500 km.
- **Known limitations** Modal points can hide ambiguity. Labels and extracted mentions have different meanings. One missing publication date.

## Phase 10

- [x] 10 — REST API and User Interface
  - [x] Expose autocomplete, ranked search, top places and daily counts through FastAPI.
  - [x] Connect a simple web page or notebook to all four services.

**Status** Accepted by the user.

**Acceptance** Demonstrate each Task 5 example through the client and include the results in the report.

- **Implementation notes** [Phase 10 handoff](handoffs/phase-10.md) covers FastAPI, the single-page client and live demonstration.
- **Tests and results** 172 tests passed. Live HTTP verified all four services, Q1–Q5, 237 days and 38 crude oil matches near the Persian Gulf.
- **Known limitations** Browser automation unavailable. Interactive and responsive layout checks remain open.

## Phase 11

- [ ] 11 — Evaluation and Error Analysis (10 points)
  - [x] 11-A — Measure country precision, recall and F1 against PLACES on 500 randomly sampled articles.
  - [x] 11-B — Manually review suggested annotations for 50 articles and count temporal detections and correct normalizations.
  - [x] 11-C — Review the four Phase 08 training queries and freeze weights and scales before held-out evaluation.
  - [x] 11-D — Run 15 fixed tuples including Q1–Q5 and pool the top 20 per variant per query.
  - [x] Record team-approved grades for each unique query/article pair from 0 (irrelevant) through 1 (partial) to 2 (fully relevant).
  - [x] 11-E — Compare A (BM25), B (BM25 + semantic), C (BM25 + recency + localization) and D (all four).

**Status** Evaluation runs and analysis complete, pending final review of the assisted annotation method. The team approved 573/573 grades. The selected temporal set was manually checked with answers visible. Independent annotation from scratch is unverified. See the [final audit](FINAL_AUDIT.md) before signing off Task 6.

**Acceptance** Report Precision@10, MAP and nDCG@10 for each variant. Explain D’s gains and losses against A and analyze three failed queries.

- **Implementation notes** [Phase 11 handoff](handoffs/phase-11.md) and [executed notebook](../notebooks/10_extraction_evaluation.ipynb). Seed 42, resolved title and body mentions only.
- **Tests and results** 500 unique articles, TP 275, FP 120, FN 296. Precision / recall / F1 were 69.62% / 48.16% / 56.94% micro and 34.95% / 36.61% / 34.80% article macro. 21 geographic and related tests and repository Ruff passed. Index counters unchanged.
- **Known limitations** PLACES captures editorial subjects. Historical labels can lack modern equivalents. Undefined article scores count as zero.

- **11-B** [Manual workflow](handoffs/phase-11.md#annotation-guide) and [CSV](../evaluation/temporal_annotations.csv). Manually reviewed 71 expressions in 50 selected short articles. Detection F1 was 98.57% on this set only. See the [review limitations](handoffs/phase-11.md#temporal-review-update).

- **11-C** The user approved the [bonus profile](../evaluation/ranking_freeze.json) before retrieval in bcaba21. All 12 training lists reproduced. No optional manual grades (0/29) or quantitative calibration comparison.
- **11-D** [Notebook 11](../notebooks/11_retrieval_evaluation.ipynb) returned 1,160 ranked hits across 58 applicable lists. Q5 A/B were empty. The [judgment CSV](../evaluation/relevance_judgments.csv) has 573 pairs across 570 NEWIDs. [Execution record](handoffs/phase-11.md#held-out-run).
- **11-E** [Notebook 12](../notebooks/12_error_analysis.ipynb) reports 15-query D means of 0.9533 P@10, 0.5364 pooled MAP and 0.8720 nDCG@10. Three documented failures cover Q1, Q8 and Q15. All 206 tests passed.
- **Integration** The frozen replay matched the ordered ranking checksum and all 573 pairs. The private backup contains the local replay. See the [integration record](handoffs/phase-11.md#integration-verification) for the full-file checksum difference.

## Phase 12

- [ ] 12 — Documentation and Submission (5 points)
  - [x] 12-A — Deliver the [10-slide presentation PDF](Presentation.pdf) with Arabic presenter notes and a three-minute website demonstration plan.
  - [ ] Provide the Git repository, README commands to rebuild from raw SGML and separate mapping/settings JSON. Review code quality.
  - [x] Write the [12-page report](Report.pdf) covering design, extractors and errors, analyzer output, service examples, ranking formula and weights, evaluation tables, error analysis and individual contributions.
  - [x] Cite Reuters-21578, Distribution 1.0, libraries and pretrained models. Disclose AI assistance. Prepare slides and a live demo.

**Status** Presentation and report complete. A clean rebuild and timed team rehearsal remain open.

- **Report checks** All 15 hybrid top-20 lists reproduced on the existing index. Verified 50 printed article IDs, 204 retrieval metrics, ten geographic counts with article totals and six score breakdowns. Inspected all 12 report pages. 167 targeted tests passed with one NVML warning. See the [verification record](handoffs/phase-12.md#course-report).

**Acceptance** Verify a clean rebuild and rehearse a 10-minute presentation. Every member can explain the code.

- **Implementation notes** [Phase 12 handoff](handoffs/phase-12.md) records evidence, checks and AI assistance. Arabic PDF comments allocate seven minutes to slides and three minutes to the website. The suggested split gives Noor and Omar five minutes each, including demo time. Slide 10 includes the demo sequence and a notebook fallback.
- **Tests and results** Parser validation passed. Both extraction evaluations and all 24 retrieval means matched the saved results. Verified 1,160 scores and six error-analysis examples. 51 targeted tests passed with one NVML warning. Checked the demo in headless Chromium on Linux and ran the terminal fallback. For the original PDF, inspected 13 pages, verified the charts and tables, replayed the embedded fallback and passed 47 relevant tests with one NVML warning. For the shortened PDF, inspected all 10 pages, checked the Gaussian curve and both tables, verified `ir open` and `ir check`, and passed 50 relevant tests with one NVML warning.
- **Known limitations** The timings are targets. The assisted annotation caveat in Phase 11 remains open. No fresh rebuild or cross-platform rehearsal in 12-A.
- **[Project refactoring](handoffs/phase-12.md#cross-project-code-review-against-5dc303c)** Both passes implemented locally, pending review. Physical code lines fell from 7,276 to 6,165 including wrapping changes. All 209 tests passed before and after. Ruff, whitespace checks and frozen ranking comparisons passed on Windows.
