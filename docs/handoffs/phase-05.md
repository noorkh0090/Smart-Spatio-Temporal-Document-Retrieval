# Phase 05 handoff

Append future decisions and results below this entry.

## 2026-12-13 — 05-A implemented, pending review

Branch phase-05 from origin/main f3fc74f32cf40661c5efb01587d4538a249143c9.
This base already includes temporal code. No Phase 04 changes or merges.
Codex assisted with config/index_mapping.json, notebooks/04_mapping_analyzers.ipynb,
tests/integration/test_mapping.py and this handoff (new), plus AGENTS.md, README.md
and docs/PROGRESS.md (updated). No added dependencies.

### Incomplete base mapping

Strict dynamic mode rejects unknown keys. Keyword fields preserve exact id, places,
topics, geopoint_source and title.keyword. Title uses English text analysis.
Authors are nested with first_name and last_name text and email keyword.
Date accepts yyyy-MM-dd'T'HH:mm:ss and null. Dateline is text and geopoint is geo_point.
Content uses html_strip, standard tokenization, lowercase, English stops, minimum
length 3 and Porter stemming in that order. Title autocomplete uses standard tokens,
lowercase and edge prefixes 3–15 (max_ngram_diff 12). Search skips prefix expansion.

### Live Elasticsearch 8.15.5 results

Actual _analyze outputs from the notebook cells:

- English "BAHIA COCOA REVIEWS" → bahia, cocoa, review
- Content "Showers continued throughout the week in <b>Bahia</b>" → shower, continu, throughout, week, bahia (exact handout match)
- Content "THE US Banks RUNNING in NY" → bank, run
- Prefix "Internationalization" → int, inte, inter, intern, interna, internat, internati, internatio, internation, internationa, international, internationali, internationaliz
- Search "Internationalization" → internationalization

Ruff passed. One integration test passed in 11.80 s. Verified live types, unknown
field rejection, analyzer behavior and unchanged round trips of IDs 1, 4, 30, 99,
15370 and 17192 (null date). Each run creates and removes its own UUID index.
All three notebook code cells ran sequentially in Python. Demo deletion acknowledged.
No Jupyter kernel installed in the project environment, so interactive rendering
was not tested. Use an existing Jupyter kernel with the official project client
or run the following from the repository root with the local service running.

```powershell
.\.venv\Scripts\python.exe -m ruff check tests/integration/test_mapping.py
.\.venv\Scripts\python.exe -m pytest -q tests/integration/test_mapping.py
.\.venv\Scripts\python.exe -c "import json,pathlib; nb=json.loads(pathlib.Path('notebooks/04_mapping_analyzers.ipynb').read_text(encoding='utf8')); [exec(''.join(c['source']),globals()) for c in nb['cells'] if c['cell_type']=='code']"
```

### Integration order

Review 05-A independently. Wait for accepted Phase 04 on main before updating
phase-05 from main with authorization. Confirm temporal_expressions date precision,
ranges and nulls, georeferences names and coordinate structure, and the chosen
embedding model and dimensions for content_vector. Add and validate these three
fields in 05-B before indexing. No services or production indices created.
