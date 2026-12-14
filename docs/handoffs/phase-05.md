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

## 2026-12-14 — Phase 05-B implemented, pending review

On phase-05 from a5e9676, merged origin/main fa68f9a as 4e23b2c, then
origin/phase-06-embeddings 61d3761 as 3f87ff9. Both clean local merges.
No push or merge into main. Codex assisted with config/index_mapping.json,
tests/integration/test_mapping.py, notebook 04, requirements, README and progress.
The commands below supersede the earlier Python-only demo for the integrated notebook.

### Strict mapping and live results

Preserved base analyzers and fields. Both new arrays are nested.
Temporal text is analyzed. Date value accepts yyyy-MM-dd, yyyy-MM and yyyy.
Use original _source and keyword precision (day/month/year/range/unknown)
rather than inferring precision from Elasticsearch's internal date instant.
Resolved and approximate are booleans. Ranges have null value and inclusive
day dates range_start and range_end. Test both boundaries within one nested
query. Article 1 matched Feb 22 at the end of Feb 16–22, 1987. Its 1986,
1987-03, full dates and unresolved nulls round-tripped.

Geographic text is keyword with a search text subfield. Label, country,
coordinate_basis and source are keywords. Location is geo_point and resolved
is boolean. Preserve nullable country and coordinates independently. Sources
are title/content/query. Observed city, country_representative, admin_region,
natural_feature, landmark and null. The Persian Gulf probe resolved without a country.

MiniLM reported 384 dimensions. Indexed normalized cosine dense_vector.
Elasticsearch 8.15.5 returned unchanged enriched IDs 1, 3, 4, 30, 49, 59, 99,
12793, 15370 and 17192. ID 12793 had empty arrays and no vector. ID 17192
retained null date. Strict rejection, analyzer checks, nested date, Bahia distance
and kNN self-match passed. Only UUID test indices were created and removed.
Notebook 04 ran all five code cells via the project kernel. Article 1 returned
for nested and vector checks (scores 1.3397743 and 0.999887).

### Phase 04 offline verification

Pinned PyWorldAtlas 0.13.1 because the resolver uses private _normalization,
_db.connection and _places(). Installed the wheel, no extra packs. First use
requires writable cache/pyworldatlas. Its SQLite file measured 20,094,976 bytes.
A second Python process with socket connections blocked and a fresh candidate
cache resolved Brazil from local data. Code MIT, GeoNames places CC BY 4.0.
Package metadata also lists Unicode-3.0 and CC0-1.0. See bundled notices.
Declared direct notebook dependencies numpy and psutil. pip check passed.

First 100 records in parser order, spaCy preloaded, socket connections blocked.
Cold 13.786 s (7.25 articles/s), 73 candidate misses and 37 hits. Warm 4.626 s
(21.62 articles/s), 110 hits and zero misses. Both runs completed without
exceptions and resolved 163/259 temporal records (94 day, 38 year, 27 month,
4 range, 96 unknown) and 145/173 geographic records (75 country, 61 city,
5 region, 3 natural, 1 landmark, 28 unresolved). Coverage only. Harris County
had US but no coordinates. "late this year" remained unresolved. No extraction
code changed. The known guesswork and invalid dates still produce warnings.

Combined pytest passed 86 tests in 62.05 s with three warnings. Scoped Ruff
passed. Whole-repo Ruff reports eight inherited findings in notebooks 02/05
and scripts/setup.py and scripts/check_environment.py. No unrelated edits.
06-B should consume the reviewed mapping, preserve all nested fields, omit
absent vectors, compute article geopoint and provenance separately, and verify
bulk failures and counts on a reproducible rebuild. No corpus indexing here.

### PowerShell verification

With Docker running and models installed (unset HF_HUB_OFFLINE for first download):

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m ruff check src tests notebooks/04_mapping_analyzers.ipynb
.\.venv\Scripts\python.exe -m ruff check . --statistics
$env:HF_HUB_OFFLINE='1'
.\.venv\Scripts\python.exe -m pytest -q --tb=short --disable-warnings
@'
import json,pathlib
from jupyter_client.manager import run_kernel
nb=json.loads(pathlib.Path("notebooks/04_mapping_analyzers.ipynb").read_text("utf8"))
with run_kernel() as k:
    for c in nb["cells"]:
        if c["cell_type"]=="code":
            r=k.execute_interactive("".join(c["source"]),timeout=150)
            assert r["content"]["status"]=="ok"
'@ | .\.venv\Scripts\python.exe -
@'
import logging,time,tempfile,socket
from collections import Counter
from itertools import islice
from pathlib import Path
from unittest.mock import patch
from src.parser import iter_articles
from src.extraction import extract_articles_entities
from src.nlp import get_nlp
rows=list(islice(iter_articles("data-project-IR"),100))
get_nlp()
log=logging.getLogger("src.geocoding")
log.setLevel(logging.DEBUG)
with tempfile.TemporaryDirectory() as d, patch.object(socket.socket,"connect",side_effect=AssertionError("network")), patch.object(log,"debug") as debug:
    for _ in range(2):
        debug.reset_mock()
        start=time.perf_counter()
        data=list(extract_articles_entities(rows,cache_path=Path(d)/"sample.db"))
        elapsed=time.perf_counter()-start
        print(len(data),elapsed,len(data)/elapsed,Counter(c.args[0] for c in debug.call_args_list))
        for k in ["temporal_expressions","georeferences"]:
            values=[v for a in data for v in a[k]]
            print(k,len(values),sum(v["resolved"] for v in values),Counter(v.get("coordinate_basis",v.get("precision")) for v in values))
'@ | .\.venv\Scripts\python.exe -
```
