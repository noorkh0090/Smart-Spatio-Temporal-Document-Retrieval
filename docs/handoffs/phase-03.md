# Phase 03 handoff

Append a dated entry after each implementation or correction. Preserve earlier entries.

## 2026-12-13 — 03-A core parser, awaiting review

Phase 02 accepted. Phase 03 remains open. Codex assisted with implementation, tests and documentation.
Created src/__init__.py, src/parser.py, tests/test_parser.py and this handoff.
Updated AGENTS.md for handoffs, README.md for usage and docs/PROGRESS.md for status.
Uses existing BeautifulSoup (beautifulsoup4 4.15.0 locally) and Python's html.parser. No models required.

### Phase 04 contract

```python
from src.parser import iter_articles

for article in iter_articles("data-project-IR"):
    print(article["id"], article["date"])
```

`iter_articles(data_dir: str | Path) -> Iterator[dict]` accepts a directory containing
latin-1 *.sgm files directly. Use all 22 reut2-000.sgm through reut2-021.sgm for the corpus.
Subsets work for tests. Import performs no dataset I/O. Each dictionary has exactly these keys.

| Key | Type | Meaning |
|---|---|---|
| id | str | NEWID, unchanged digits. Missing ID logs a warning and yields an empty string. |
| title | str | TITLE or empty string |
| content | str | BODY, recovered UNPROC text or empty string |
| date | str or None | Publication time YYYY-MM-DDTHH:MM:SS without timezone or fractions |
| dateline | str | DATELINE without the trailing separator, or empty string |
| places | list[str] | Original PLACES labels in order, default [] |
| topics | list[str] | Original TOPICS labels in order, default [] |
| authors | list[dict] | first_name and last_name are strings, email is None. Default [] |

Use title and content directly. Retain id for joins. Leave relative expressions unresolved
when date is None. Keep Reuters labels out of extraction predictions. Flag any proposed
breaking change here for review before changing the interface.

### Raw inspection and decisions

- Inspected latin-1 blocks, tag pairs, date suffixes, bylines and control codes with inline
  Python (pathlib, re and collections.Counter). Files contain adjacent REUTERS elements.
  OLDID differs from NEWID (5544 vs 1). Read one file at a time in filename order,
  splitting at opening tags to isolate damage. No TITLE, BODY or DATELINE pair count
  mismatches observed. A synthetic unclosed block exercises recovery. An empty directory,
  a file without blocks or an unexpected parser exception raises an error.
- NEWID 2 contains `&lt;SRD>` in the source. Decode once through
  BeautifulSoup to retain ticker brackets. Encoded controls include `&#2;`, `&#3;` and
  `&#127;`. Raw C0 characters observed were newlines and tabs. Collapse whitespace,
  retain capitalization, punctuation, numbers and terminal Reuter wording.
- 30 has BRIEF title, empty PLACES and filler "Blah blah blah." outside TITLE.
  Ignore filler. 99 has unstructured UNPROC text with no BODY. Recover TEXT after
  excluding metadata. Keep title empty. Whitespace normalization loses table alignment.
  DEBUG logs from src.parser report source TITLE/BODY/DATELINE presence and recovery
  separately. Never infer original BODY presence from output content.
- Dates include padded days, extra spaces, one or two fractional digits and trailing
  wire codes after three ENQ characters (10279 gives 1987-03-27T00:02:59).
  Explicit English month lookup avoids locale dependence. Validate with datetime.
- 875 AUTHOR tags include By/by/BY, Reuter or Reuters suffixes, apostrophes,
  joint bylines joined by "and" and a missing comma in 6922. Strip agency credits,
  skip common agencies and incomplete names, split at the first space. Multi-part
  names can be ambiguous and unfamiliar agency names may escape the filter.

### Actual output

Complete article 30 as JSON.

```json
{"id":"30","title":"ASSETS OF MONEY MARKET MUTUAL FUNDS ROSE 720.4 MLN DLRS IN LATEST WEEK","content":"","date":"1987-02-26T15:41:56","dateline":"","places":[],"topics":["money-supply"],"authors":[]}
```

Selected fields from other streamed records (content excerpts only).

- 1 — BAHIA COCOA REVIEW, 1987-02-26T15:01:01, SALVADOR, Feb 26.
  Content begins "Showers continued throughout the week in the Bahia cocoa zone".
  Places ["el-salvador", "usa", "uruguay"], topics ["cocoa"], authors [].
- 4 — TALKING POINT/BANKAMERICA <BAC> EQUITY OFFER.
  Authors [{"first_name":"Janie","last_name":"Gabbett","email":null}].
- 99 — Empty title and dateline. Content starts "FEDERAL RESERVE WEEKLY REPORT 1 - FEB 26".
- 261 — Empty content, dateline, places, topics and authors. Title starts "Qantas Airways".

### Commands and evidence

PowerShell from the repository root. Initial pytest passed 10 cases. Ruff initially
reported eight findings. Applied the reviewed fixes (including itertools.pairwise),
formatted again and reran checks. Final pytest passed 10 in 0.19 s and Ruff passed.
The full stream check before and after lint fixes returned 21,578 articles,
21,578 unique IDs and two missing dates. All schema assertions passed.

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_parser.py
.\.venv\Scripts\python.exe -m ruff check src tests/test_parser.py
@'
from src.parser import iter_articles
ids = set()
missing = []
count = 0
for a in iter_articles("data-project-IR"):
    count += 1
    assert set(a) == set("id title content date dateline places topics authors".split())
    assert all(isinstance(a[k], str) for k in ("id","title","content","dateline"))
    assert a["id"] and a["id"] not in ids
    ids.add(a["id"])
    for k in ("places","topics","authors"):
        assert isinstance(a[k], list)
    assert all(isinstance(v,str) for v in a["places"] + a["topics"])
    for author in a["authors"]:
        assert set(author) == {"first_name","last_name","email"}
        assert author["email"] is None
        assert all(isinstance(author[k],str) for k in ("first_name","last_name"))
    if a["date"] is None:
        missing.append(a["id"])
    else:
        from datetime import datetime
        assert datetime.fromisoformat(a["date"]).isoformat() == a["date"]
    if a["id"] in {"1","4","30","99","261","17192","10279"}:
        print(dict(a, content=a["content"][:80]))
print(count, len(ids), missing[:10], len(missing))
'@ | .\.venv\Scripts\python.exe -
```

### Review and next steps

- Confirm the conservative None policy for 15370 (source explicitly calls the timestamp
  "guesswork") and 17192 (impossible hour in 31-MAR-1987 605:12:19.12).
  Both log warnings with IDs and retain the articles. The handout assumes all dates are valid.
- Review multipart author splits. No known failure on the tested examples.
- After review, 03-B should add the statistics CLI, verify completeness across files,
  count missing and empty source fields separately from recovered content, and document
  final results. No CLI, extraction or indexing was run or implemented here.

## 2026-12-13 — 03-B implemented, pending final review

03-A accepted. Codex assisted with src/parser.py, new scripts/parse_dataset.py,
new tests/test_parse_dataset.py and tests/integration/test_corpus.py, README.md,
docs/PROGRESS.md and this append-only update. Original tests retained.

### Review and Phase 04 contract

- 15370 raw DATE is `9-APR-1987 00:00:00.00    # date added by S Finch as guesswork `.
  Supersedes 03-A. Recognize this specific source note, validate the timestamp and
  retain 1987-04-09T00:00:00 with a warning and uncertainty count. No confidence
  key is added. Phase 04 should flag this ID when interpreting relative dates.
- 17192 raw DATE is `31-MAR-1987 605:12:19.12`. Keep None and warn. Only this exact
  ID/value pair is a known invalid date for validation. Leave approximation to indexing.
- Reviewed bylines including "By Colin Brinsden, Reuters." and "By Cal Mankowski, Reutersd".
  Existing comma handling removes both credits. No demonstrated correction needed.
  Multipart names remain ambiguous.
- Continue using `from src.parser import iter_articles` and `iter_articles(data_dir)`.
  The eight keys, types and empty defaults in the 03-A table remain stable.
  Optional keyword `stats=ParseStats()` collects counts and distinct IDs in one pass.
  Count source tags before recovery. Malformed records count REUTERS blocks with
  missing or extra closing tags. This is not general SGML conformance checking.

### Complete run

| Metric | Observed | Handout |
|---|---:|---:|
| Files | 22 | 22 |
| Articles | 21578 | 21578 |
| TITLE | 20841 | 20841 |
| BODY | 19043 | 19043 |
| DATELINE | 19043 | 19043 |
| Nonempty PLACES | 18798 | 18798 |
| Nonempty TOPICS | 11367 | 11367 |
| AUTHOR | 875 | 875 |
| BRIEF | 1798 | 1798 |
| UNPROC | 737 | 737 |

All 21,578 raw blocks yielded articles with unique IDs 1–21578. Zero duplicate
or missing IDs, malformed records, parsing errors or schema failures. Missing
TITLE/BODY/DATELINE/AUTHOR counts were 737/2535/2535/20703. Present but empty
counts were zero for each. 875 articles have parsed authors. Zero missing source
dates, one invalid and one uncertain. Recovered 736 UNPROC articles. NEWID 12793
contains only `&#2;`, `&#3;` and whitespace in TEXT. It accounts for the extra
empty result beyond the 1,798 BRIEF articles (1,799 empty final contents).
SHA-256 values of all 22 SGML files matched before and after.

### PowerShell verification from repository root

```powershell
(Get-FileHash data-project-IR/*.sgm).Hash
.\.venv\Scripts\python.exe -m pytest -q tests/test_parser.py tests/test_parse_dataset.py
.\.venv\Scripts\python.exe -m pytest -q tests/integration
.\.venv\Scripts\python.exe -m ruff check src scripts/parse_dataset.py tests
.\.venv\Scripts\python.exe -m scripts.parse_dataset
(Get-FileHash data-project-IR/*.sgm).Hash
```

Final pytest times were 0.22 s for 14 fixture tests and 13.25 s for one corpus
test. Scoped Ruff passed in 0.26 s and CLI validation exited 0 in 13.58 s
(wall times). UTF-8 export was tested with a temporary fixture only.
Broader `.\.venv\Scripts\python.exe -m ruff check src scripts tests --output-format concise`
exited 1 in 0.26 s with five unrelated findings in scripts/setup.py and
scripts/check_environment.py (I001, UP036 and BLE001). Left those files unchanged.
Reviewer should confirm the uncertainty policy before final acceptance.
