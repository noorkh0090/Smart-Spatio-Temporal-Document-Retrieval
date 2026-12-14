# Phase 07 — Title autocomplete (Task 5a)

## Interface and ranking

Call `src.autocomplete.autocomplete(es, query: str, index: str = "reuters21578") -> list[dict]`
with the shared Elasticsearch client. The result contains zero to ten objects such as
`{"id": "1", "title": "BAHIA COCOA REVIEW"}`. The string ID is the Reuters NEWID
from Elasticsearch metadata. Only the original title is requested from _source.

- Strip outer whitespace. Below three characters, return an empty list without a request.
- Use Elasticsearch 8.15.5 match queries on the existing title.autocomplete field.
  Indexing stores lowercase word prefixes of length 3–15. Search lowercases without
  expanding. This supports typo correction without a new completion field or dependency.
- Require all terms in any order. Run exact prefixes first. Within each pass, sort
  by score with a bonus for matches on the English title field, then by keyword
  id ascending (lexicographic). Separate passes keep every exact hit ahead of fuzzy hits.
- For single words with room left, or multiword input without exact hits, use AUTO.
  Elasticsearch chooses edit tolerance by word length and counts adjacent transpositions
  such as the last two letters of cocao. Keeping exact multiword results alone avoids
  filling an OPEC oil search with near matches such as operating profit.
- Collapse on title.keyword before limiting hits. Skip blank titles and keep the first
  occurrence of each original title across passes. Case variants remain distinct.
- For longer words, look up the first 15 characters and require the full typed sequence
  in title.keyword with a case-insensitive wildcard. This also handles unfinished words
  whose English stem differs from the complete word.

## Limitations and integration

A prefix can have several meanings. AUTO applies per token, so more than one word
can change. Tokens shorter than three lack indexed prefixes even in longer queries.
The long-word check costs extra, matches substrings and requires correct spelling
of the long word. No custom edit distance or mapping changes.

Phase 10 can expose GET /autocomplete?q=... with a string query parameter.
Pass the shared client and q to autocomplete, keep the index server-side and return
the list as JSON, including [] for short or unmatched queries. Keep service failures
distinct from empty results. No HTTP route or UI was added here.

## Environment and reproduction

Branch phase-07 started at accepted origin/main 83e7653. The local index returned
404, so the README build ran from the original Reuters-21578, Distribution 1.0
files without --rebuild. No changes to the mapping or indexing pipeline.
Codex assisted with implementation, tests, notebook and documentation.
Cite Elasticsearch 8.15.5 and its Python client 8.19.3 alongside the dataset.

From the repository root, with the complete local index, run the checks below.
Open notebooks/07_title_autocomplete.ipynb in the project Python kernel and run
all cells to regenerate the displayed results and timings.

```bash
docker compose up -d --wait
.venv/bin/python -m pip check
curl -s http://127.0.0.1:9200/reuters21578/_count
.venv/bin/python -m pytest -q tests/test_autocomplete.py tests/integration/test_title_autocomplete.py
.venv/bin/python -m ruff check src/autocomplete.py tests/test_autocomplete.py tests/integration/test_title_autocomplete.py notebooks/07_title_autocomplete.ipynb
wc -l src/autocomplete.py
```

## 2026-12-14 — Implemented, pending review

The one-time build used the following commands after fetching origin, switching
to phase-07, checking ancestry and installing requirements. Do not rerun on a
valid index.

```bash
git fetch origin
git switch --track origin/phase-07
git merge-base --is-ancestor origin/main HEAD
.venv/bin/python -m pip install -r requirements.txt --quiet
curl -fLsS https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/ne_50m_admin_0_countries.geojson -o cache/ne50.geojson
OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 .venv/bin/python -u -m scripts.index_documents
```

21,578 unique IDs verified in 2,183.34 s with zero failures. The separate count
agreed. Known date warnings for 15370 and 17192 persisted. Local missing geopoints
numbered 2,135 compared with 2,115 in the Phase 06 handoff. Cause unverified.
Autocomplete does not read geography. No changes made to upstream processing.

54 lines in src/autocomplete.py. Pip check passed. 7 unit and 12 live tests
passed in 0.52 s with no skips. Scoped Ruff initially flagged notebook import
order and an unused noqa. Both fixed with
`.venv/bin/python -m ruff check --fix notebooks/07_title_autocomplete.ipynb`.
Final scoped Ruff passed. Unrelated suites were outside this check.
All four code cells ran via jupyter_client.run_kernel with the project .venv
verified. IPython warned of unencrypted local TCP transport.

The notebook preserves the full lists. Median elapsed milliseconds across
20 warm sequential calls per input include client overhead. No load test.

| Input | Count | First result | Median ms |
|---|---:|---|---:|
| co | 0 | No Elasticsearch call | 0.0003 |
| coc | 10 | 1 · BAHIA COCOA REVIEW | 7.3325 |
| cocao | 10 | 1 · BAHIA COCOA REVIEW | 11.1096 |
| opec | 10 | 19556 · EXTRACTS FROM OPEC COMMUNIQUE | 7.4761 |
| opec oil | 9 | 19560 · IRAQ REJECTS NEW OPEC OIL QUOTA | 7.2345 |

Eight coc titles contained COCOA. All ten cocao titles did. The second
opec oil title was 19285 · U.S. OIL PRICES STRONG AHEAD OF OPEC MEETING.
