# Integration audit · Phases 01–08 · 14 December 2026

Ready for Phase 09. No critical blocker or missing core implementation found.
Acceptance covers the two Python services. Formal evaluation remains open.

| Git input | Commit |
|---|---|
| Accepted main | 83e76537162d081b1623b209081336a7bde16317 |
| Title autocomplete | 215f078d9d9cab3298e1911c8235862ad118c5f7 |
| Search and ranking | 348982a338452e7670e1d6e8895db3af021da6ee |
| Integration merge before audit changes | c26ab0ff8bb0eb4d9228823992d41d0c1c2f74b1 |

Both branches shared the accepted main. The temporary branch fast-forwarded
to 07 and merged 08. Progress entries merged cleanly. Both test sets survived.

## Handout sections 2–5 and implementation responsibilities

Verified means implemented and checked. Limited means implemented with the
stated qualification. Deferred items belong to planned phases.

| Task and requirement | Status | Evidence |
|---|---|---|
| 1 · tolerant Latin-1 parsing, entities, controls, NEWID, eight fields and counts | Verified | parser.py, scripts/parse_dataset.py and corpus tests. 22 files. Missing source title/body/dateline counts 737/2,535/2,535. |
| 1 · BRIEF, UNPROC, bylines and dates | Limited | All IDs retained, 1,798 BRIEF and 736 recovered UNPROC texts plus one empty. 875 articles with bylines, split names and null emails. Irregular names are heuristic. Two date exceptions below. |
| 2 · title and body extraction, surface forms, partial and relative dates | Limited | extraction.py batches spaCy via nlp.py. temporal.py uses dateparser and article time, preserves ranges and uncertainty. Unanchored relative inputs can remain unresolved. |
| 2 · GPE/LOC/FAC coordinates, caching and ambiguity | Limited | geographic.py and geocoding.py use the permitted offline atlas and SQLite candidate cache. Context supports Salvador in Brazil. Bare Georgia, facilities and small localities can lack coordinates. |
| 3 · explicit fields, nested authors/dates/places, labels, geo_point, dates, vectors and analyzers | Verified | config/index_mapping.json, notebook 04 and live checks below. Extra provenance and range fields support auditing and queries. |
| 4 · repeatable bulk load, failure logging, final count and ID checks | Verified | scripts/index_documents.py and indexing.py use streaming_bulk with default 500, require explicit rebuild and concrete owned index. Disposable rebuild tests passed. Phase 06 recorded zero load failures. |
| 4 · priority and missing dates | Limited | Dateline city, most frequent resolved body point, first PLACES country centroid, then none. Median of resolved exact days requires evidence. |
| 5a · third character, typo and multiword top ten | Verified | autocomplete.py uses title.autocomplete, exact prefixes before AUTO edits, collapse and ID ties. Returns up to ten unique titles. Exact multiword hits suppress fuzzy fill. Words beyond 15 characters need correct spelling for wildcard verification. |
| 5b · optional tuple and shared extraction | Verified | query_processing.process_query reuses Task 2, embeddings.py and optional reference_date. No implicit today. Omitted signals are inactive, all empty gives [], unresolved supplied signals raise at ranking. |
| 5b · lexical, semantic, time, distance and weighted ranking | Verified | search.py exposes lexical_search, semantic_search, temporal_search, spatial_search and hybrid_search. Live A–D checks and notebook 08 below. Optional nested date decay omitted. |
| 5b · Q1–Q5 ten results and ranking explanation | Verified | See IDs below and [scores](handoffs/phase-08.md). For Q2, 8610 rose from B rank 44 in the handoff to D rank 1 with time 1 and spatial 0.69966. |
| 5b · training and parameter freeze | Limited | Four separate training examples compared in notebook 08. Human judgments and final freeze pending. No Q1–Q5 tuning. |
| 5c/d, HTTP and display, evaluation, submission | Deferred | Phases 09–12 respectively. |

## Read-only production audit

Scanned every reuters21578 source and compared string _id and id against
NEWID attributes independently read from all 22 SGML files. 21,578 documents,
21,578 unique IDs, zero duplicate, missing or extra IDs. Primary store
210,518,714 bytes. UUID btb4VvUDSxqxHk4TJzod5w and max sequence 21,577
unchanged across checks. One active primary, one unassigned replica on a
single node (yellow). Searches succeeded. No cluster/index blocks and
index.blocks.write=false indicate write availability. No write probe or
permission test against production.

- Strict mapping matched declared properties after accounting for the extra
  Elasticsearch int8_hnsw vector options. Nested queries matched 16,157
  articles with temporal records and 11,232 with geographic records.
- All 49,139 temporal records passed seven-key, resolution, precision, calendar
  and ordered interval checks. 35,988 resolved. Zero malformed values under
  yyyy-MM-dd||yyyy-MM||yyyy. 21,577 publication dates. Uncertain 15370 retained
  1987-04-09T00:00:00. Invalid 17192 had no temporal records and stayed null.
- 47,556 georeferences, 38,798 resolved. Zero out-of-range coordinates across
  mentions and 19,463 article points. Sources dateline_city 16,174, body 1,271,
  country_centroid 2,018, none 2,115.
- 21,577 finite 384-dimensional vectors with norms 0.99999989–1.00000015.
  Only textless 12793 lacked a vector.
- Live _analyze on “Showers continued throughout the week in <b>Bahia</b>”
  returned shower, continu, throughout, week, bahia. HTML stripping, standard
  tokenization, lowercase, English stops, minimum length three and Porter
  stemming configured. COCOA gave coc/coco/cocoa at index time (3–15),
  cocoa under title_search and English title analysis.

## Reproducibility

Windows x64 Python 3.15.2. Compose single-node Elasticsearch 8.15.5,
loopback 9200, 1 GiB heap, security disabled for local use. Python client
8.19.3. Environment smoke check and pip check passed.

| Component | Observed version or data |
|---|---|
| Parser and dates | beautifulsoup4 4.15.0, dateparser 1.5.1 |
| NLP | spaCy 3.8.21, en_core_web_lg 3.8.0 |
| CPU encoder | sentence-transformers 5.7.0, transformers 5.27.1, torch 2.15.0, sentence-transformers/all-MiniLM-L6-v2 cached revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41 |
| Geography | PyWorldAtlas 0.13.1, pycountry 26.2.16, Shapely 2.2.0, pyproj 3.8.0, geopy 2.5.0 |
| Atlas places index | places-c8af3aa327c2b184643d-v2.sqlite3, 20,094,976 bytes, SHA-256 e2e65ea16fdd49bda2b2c5a8b6a2b44f9eec7e2f06389d5f1b1ecc76445c6888 |
| Natural Earth 50m v5.1.2 | cache/ne50.geojson SHA-256 3e458fc036ad0a66411f2c1e6cac49c5d7bfb81cb1123bc513b22511a2b7fdeb matched indexing.py |
| Runtime | numpy 2.5.5, more-itertools 11.2.1, psutil 7.2.2, fastapi 0.168.0, uvicorn 0.56.0 |
| Tools | pytest 8.4.2, Ruff 0.17.7, ipykernel 7.4.0, jupyter-client 8.10.0 |

**Medium · geographic reproducibility.** [Phase 07](handoffs/phase-07.md)
recorded 2,135 missing, 20 more than this index. Same indexing code, client,
boundary release and pinned atlas dependency. The teammate used OMP_NUM_THREADS=4
and OPENBLAS_NUM_THREADS=1. Their resolved package/model versions, atlas hash
and missing ID list were unavailable. Replaying the first 100 iter_articles
records through extract_articles_entities and select_geopoint using local
caches matched stored mentions, points and sources exactly (78 city, 21
centroid, 1 none). This confirms local repeatability only. Cause unknown.
Compare missing-ID symmetric differences, datelines, extracted mentions,
cache candidates and model snapshots on both machines before attributing drift.

## Execution and performance

From the project root with .venv activated and models cached:

```powershell
$env:HF_HUB_OFFLINE='1'
docker compose ps
python -m pip check
python scripts/check_environment.py
python -m pytest -q --tb=short --disable-warnings
python -m ruff check .
git diff --check
```

160 passed twice (38.14 and 36.88 s), six warnings per run, zero skips or
failures. Ruff passed. Inspected notebook writes first, then ran every code
cell with jupyter_client.manager.run_kernel and execute_interactive in a
fresh verified .venv kernel per file, in order. 02 extraction 5, 04 mapping
5, 05 embeddings 4, 06 indexing 4, 07 autocomplete 4, 08 ranking 11.
33/33 succeeded. UUID demo indices in 04 and 06 were removed. Only production
remained under reuters21578*. No production embeddings regenerated. IPython
history was read-only and local TCP transport warned. Historical timings
differed as expected. Preserved saved demonstrations without adding run
output to previously empty cells.

One shared local client, sequential wall-clock milliseconds. First model
loads in a fresh process with disk caches took 1,104.50 ms for get_nlp and
4,383.76 ms for get_model. Python RSS after queries was 1,235 MiB.
Autocomplete used 20 warm calls each. Hybrid D used five warm calls per
tuple including processing. Prior 07 values are medians, prior 08 values
single runs. Hardware, caches and runs differ, so no regression inference.

| Input | Count and first ID | Median ms | Min–max | Prior ms |
|---|---|---:|---|---:|
| co | 0 | 0.0001 | 0.0001–0.0014 | 0.0003 |
| coc | 10 · 1 | 5.37 | 4.70–6.58 | 7.33 |
| cocao | 10 · 1 | 10.54 | 8.15–13.88 | 11.11 |
| opec | 10 · 19556 | 9.03 | 4.40–10.41 | 7.48 |
| opec oil | 9 · 19560 | 7.63 | 6.08–10.90 | 7.23 |

Selecting BAHIA COCOA REVIEW from coc and submitting it as text alone
returned ID 1 first. Repeated lists matched. Suggestions expose id/title.
Hybrid hits include id, title, content, date, geopoint, score and component
scores. No full vectors in results. Tests cover single signals, missing
fields, unresolved inputs, tie ordering, country and city cases and winners
outside individual shortlists.

| Query | First IDs A/B/C/D | D median ms | Min–max | Prior ms |
|---|---|---:|---|---:|
| Q1 cocoa harvest · February 1987 · Brazil | 15095/1/1/1 | 102.24 | 94.22–133.68 | 123.01 |
| Q2 oil prices OPEC · last week of March 1987 · Persian Gulf | 19285/19285/8610/8610 | 61.22 | 53.88–76.99 | 81.70 |
| Q3 interest rates · Tokyo | 17063/322/322/322 | 49.51 | 38.86–58.25 | 63.81 |
| Q4 grain exports · April 1987 | 13179/14716/13179/14716 | 42.84 | 40.83–44.57 | 64.20 |
| Q5 15 June 1987 · London | empty/empty/18395/18395 | 35.27 | 29.54–38.68 | 46.37 |

D top ten in rank order:

```text
Q1 1 4470 17568 11459 1842 9919 15106 15653 2436 1582
Q2 8610 8672 6348 10632 5167 6996 13236 5273 6208 6177
Q3 322 7538 221 16074 225 17448 17883 17943 17077 8103
Q4 14716 12428 13179 11065 11316 13173 13861 15500 12361 15914
Q5 18395 18396 18435 18438 18446 18474 18483 18495 18497 18499
```

A uses BM25 over title^3 and content, B adds cosine, C adds time and place
to A, D uses all. Provisional weights 0.35 lexical, 0.35 semantic, 0.15 time,
0.15 place. BM25 b/(b+10), cosine (cos+1)/2. Gaussian distance from inclusive
date interval and great-circle distance use sigma 7 days and 500 km.
Country membership rewards article points, with a 0.05 degree coastal margin
requiring resolved corroboration. Centroid fallback is excluded from the
membership bonus. Salvador scored 1 for Brazil. Mentions alone cannot award
membership. Active weights renormalize, missing evidence contributes zero.
All returned A–D components were in [0,1] and totals agreed within 1e-5.
The union of scoring clauses avoids preselecting by text.

## Code review and next phases

- Low · Five import-order findings corrected in scripts/setup.py,
  scripts/check_environment.py and notebooks 02/05. Three scoped Ruff
  exceptions document deliberate interpreter guards and reporting every
  smoke-check failure. No algorithm, defaults or dependency changes.
- Low · No blocking import cycle, dead utility, leaked production writer
  or duplicate ranking path identified. Setup, diagnostics, parsing and
  indexing CLIs remain useful. Geopy is checked but offline resolution uses
  PyWorldAtlas. FastAPI and Uvicorn are reserved for Phase 10. Private atlas
  APIs and search's import of indexing._boundaries couple versions. Keep
  snapshots for reproducibility. Model loading is lazy, exact scoring cost
  grows with corpus size. Close clients at shutdown. Local timings are
  single-user only.
- 09 ready · Use nested georeferences.text terms and reverse_nested distinct
  article counts, plus a date histogram. Reuse query normalization. Aggregate
  over the full matching set, never just the ten displayed hits.
- 10 ready for adapter work · Share a client, validate input, distinguish
  ValueError from backend failure, expose only public result fields.
- 11 pending human calibration · Freeze weights and scales before formal
  A–D evaluation. Exclude PLACES-derived fallbacks from extractor predictions.
  No relevance judgments or effectiveness metrics inferred here.
- 12 deferred · Retain analyzer evidence, limitations and measured examples.
  Cite Reuters-21578, Distribution 1.0 (research and teaching only), tools
  and models. Disclose Codex assistance with integration, checks and documentation.
