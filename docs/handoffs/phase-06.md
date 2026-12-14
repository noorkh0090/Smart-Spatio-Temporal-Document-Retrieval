# Phase 06 handoff

Append future updates below this entry.

## 2026-12-13 — 06-A implemented, pending review

Branch phase-06-embeddings from origin/main 6881981d5945c2004ff61f03331a404a68b9559d.
No branch merges. Codex assisted with src/embeddings.py (46 lines), notebook 05,
tests/test_embeddings.py, tests/integration/test_embeddings_model.py and documentation.
Declared already installed ipykernel 7.4.0 in requirements.txt for reproducible notebook setup.

### Contract for 05-B and 06-B

Sentence Transformers 5.7.0 on CPU. Cite [sentence-transformers/all-MiniLM-L6-v2,
Apache-2.0](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)
and Reimers & Gurevych (2019), [Sentence-BERT](https://aclanthology.org/D19-1410/).
Observed cache revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41.
No fine-tuning. Library disk cache plus lazy process reuse via get_model().

- `embedding_dimension() -> int` returned 384.
- `encode_article(article: dict) -> Vector | None`
- `encode_articles(articles: list[dict], batch_size: int = 8) -> list[Vector | None]`
- `encode_query(query: str) -> Vector | None`

Vector means list[float], normalized to unit length by the same encoder for both paths.
Pass bounded lists. Results retain position without changing parser dictionaries.
Title precedes content with a newline. Either field alone works. Blank input returns
None. Omit content_vector for these records and skip semantic scoring for empty queries.
The model truncates at 256 tokens including special tokens (article 1 had 699).
Later details can be lost. No chunking or retrieval evaluation attempted.

05-B should map content_vector as `{"type":"dense_vector","dims":384,"index":true,"similarity":"cosine"}`.
After accepted 04 and 05-B, 06-B still needs bounded encoding, location/date
fallbacks, project-only rebuild, bulk ingestion, error reporting and count verification.

### Evidence and reproduction

All four notebook code cells ran in the project IPython kernel via jupyter_client.
Outputs kept out of Git. Cached load including imports took 9.11 s. Warm single
passes on the first 32 Reuters articles produced shape (32, 384). RSS is process
memory after each pass, not peak usage.

| Batch | Seconds | Articles/s | RSS MiB |
|---:|---:|---:|---:|
| 4 | 0.651 | 49.19 | 597 |
| 8 | 0.587 | 54.54 | 603 |
| 16 | 0.588 | 54.43 | 652 |

Use 8 as a starting point. Timings vary across runs. For "Brazilian cocoa harvest",
cosine was 0.8846 for "Brazil cocoa production" and 0.0704 for "Airline ticket sales".
Top sample IDs were 1, 6 and 19. No full corpus encoding.
Ruff passed. Two lightweight tests and one real model test passed in 10.06 s with
three dependency deprecation warnings. Windows warned about limited symlink
support and IPython history permissions. Neither prevented execution.

PowerShell from repository root. First populate the cache online, then verify offline.

```powershell
.\.venv\Scripts\python.exe -c "from src.embeddings import embedding_dimension; print(embedding_dimension())"
$env:HF_HUB_OFFLINE='1'
.\.venv\Scripts\python.exe -m ruff check src/embeddings.py tests/test_embeddings.py tests/integration/test_embeddings_model.py
.\.venv\Scripts\python.exe -m pytest -q tests/test_embeddings.py tests/integration/test_embeddings_model.py
@'
import json,pathlib
from jupyter_client.manager import run_kernel
nb=json.loads(pathlib.Path("notebooks/05_semantic_embeddings.ipynb").read_text("utf8"))
with run_kernel() as k:
    for c in nb["cells"]:
        if c["cell_type"]=="code":
            r=k.execute_interactive("".join(c["source"]),timeout=150)
            assert r["content"]["status"]=="ok"
'@ | .\.venv\Scripts\python.exe -
Remove-Item Env:HF_HUB_OFFLINE
```

## 2026-12-14 — 06-B implemented, pending review

Branch phase-06, accepted base c903070818d126b132e007b4cc26ea29875f07a5.
Codex assisted with src/indexing.py (228 lines), scripts/index_documents.py
(17 lines), tests/test_indexing.py, tests/integration/test_index_rebuild.py,
notebook 06, mapping, requirements, README and tracking. Existing parser,
extraction, geocoding and embedding implementations unchanged.

### Interface and policies

- `country_centroid(label)` uses pycountry and aliases (UK, Turkey, UAE, Ivory Coast,
  Burma, Zaire and Trinidad-Tobago) to look up the first PLACES country in
  [Natural Earth 5.1.2](https://github.com/nvkelso/natural-earth-vector/tree/v5.1.2).
  Shapely computes the polygon centroid after pyproj transforms to a local Lambert
  azimuthal equal-area projection. These are approximate modern 1:50m boundaries.
  A centroid can fall offshore. No capital or representative-point substitution.
  Unmatched historic states such as the USSR stay unresolved.
- `select_geopoint(article)` tries the dateline prefix before the first comma with
  contextual offline resolution, accepting only resolved cities. Then count resolved
  body coordinates, combining identical points and breaking ties by first occurrence.
  Then try the first PLACES centroid. Return (point, source) or (None, "none").
  Never include these fallbacks in georeference evaluation.
- `prepare_document(article, vector)` copies the enriched dictionary. It preserves
  the parser timestamp, including the uncertain 15370 date. Only a missing date
  permits median estimation, using resolved, non-approximate day values at midnight.
  Even counts use the midpoint. Exclude ranges, partial dates and unknowns.
  Log the ID, inputs and estimate. No estimates occurred. ID 17192 had an empty
  temporal array and retained null. Omit a missing vector (12793).
- `index_articles(es, index="reuters21578", *, rebuild=False, limit=None,
  bulk_size=500, embedding_batch_size=8)` returns counters after refresh,
  count and ID verification. more-itertools bounds each input batch.
  Only an exact project name carrying the project mapping metadata can be rebuilt.
  Explicit rebuild deletes that index before processing. Failures can leave a
  partial index. Review stderr for IDs and errors. CLI exceptions exit nonzero.

### Elasticsearch 8.15.5 results

The first disposable 100-record test failed on ID 27. The existing extractor
returned year "1" for "1986 year". Appending ||y to temporal_expressions.value
accepts unpadded years without changing _source or disabling strict validation.
The second disposable run verified 100/100 in 14.66 s. Both test indices removed.
A post-build scan found 417 short values in 281 articles. Treat these as suspect
for temporal retrieval and review upstream before interpreting them.

CPU run, default batches 500/8, 1,368.53 s (22 min 49 s), 15.77 articles/s.
Parsed and indexed 21,578, failed zero. Independent scan verified every _id
against id and the set 1–21578. 21,577 vectors and 21,577 publication dates.
19,463 points (16,174 dateline_city, 1,271 body, 2,018 country_centroid),
2,115 none. Coverage does not measure accuracy. Primary store 210,483,010 bytes
at inspection. Observed Python peak working set 1,522,020,352 bytes near 19,500
documents. Single-node yellow health with active primary and one unassigned replica.

Strict schema retains all parser fields and both nested arrays. The indexer adds
mapping _meta.project=reuters21578 for ownership. Phase 07 can use title.autocomplete
and title.keyword. Phase 08 should use the same normalized 384-d MiniLM query vectors
and handle missing content_vector, date and geopoint. Phase 09 should aggregate
nested georeferences.text with parent counts and use publication date for the
histogram. Account for nulls and distinguish article points from extracted mentions.

### Reproduction

Follow README setup and boundary download before testing. With cached models,
the initial full run used the first Windows command below. The second command is
an alternative that replaces an existing owned index. Production was built once.
Repeatability was tested on a disposable index (27 records then 2).

```powershell
.\.venv\Scripts\python.exe -m scripts.index_documents
.\.venv\Scripts\python.exe -m scripts.index_documents --index reuters21578 --rebuild --bulk-size 500 --embedding-batch-size 8
```

```bash
.venv/bin/python -m scripts.index_documents
.venv/bin/python -m scripts.index_documents --index reuters21578 --rebuild --bulk-size 500 --embedding-batch-size 8
```

Initial pytest collection hit duplicate test filenames. Renamed the new integration
file. Final suite passed 97 tests with 6 warnings in 50.85 s. Ruff and pip check
passed. All four notebook code cells executed via the project kernel. The notebook
created and removed a 30-record sample and only read the production index.
No disposable project indices remained.

```powershell
$env:HF_HUB_OFFLINE='1'
.\.venv\Scripts\python.exe -m pytest -q --tb=short --disable-warnings
.\.venv\Scripts\python.exe -m ruff check src tests scripts/index_documents.py notebooks/06_document_indexing.ipynb
.\.venv\Scripts\python.exe -m pip check
@'
import json,pathlib
from jupyter_client.manager import run_kernel
nb=json.loads(pathlib.Path("notebooks/06_document_indexing.ipynb").read_text("utf8"))
with run_kernel() as k:
    for c in nb["cells"]:
        if c["cell_type"]=="code":
            r=k.execute_interactive("".join(c["source"]),timeout=150)
            assert r["content"]["status"]=="ok"
'@ | .\.venv\Scripts\python.exe -
@'
from elasticsearch import Elasticsearch
from elasticsearch.helpers import scan
from collections import Counter
es=Elasticsearch("http://127.0.0.1:9200", request_timeout=120)
index="reuters21578"
ids=set()
sources=Counter()
short_years=[]
for hit in scan(es,index=index,query={"_source":["id","geopoint_source","temporal_expressions.value"]}):
    d=hit["_source"]
    assert hit["_id"]==d["id"]
    ids.add(d["id"])
    sources[d["geopoint_source"]]+=1
    for t in d.get("temporal_expressions",[]):
        if t.get("value") and len(t["value"]) < 4:
            short_years.append(d["id"])
print("Unique",len(ids),"mismatches",len(ids^{str(i) for i in range(1,21579)}),sources)
print("Short year values",len(short_years),"articles",len(set(short_years)))
for key in ["1","12793","15370","17192"]:
    d=es.get(index=index,id=key)["_source"]
    print(key,d["date"],d["geopoint_source"],len(d.get("content_vector",[])))
    if key=="17192":print(d["temporal_expressions"])
print(es.cat.indices(index=index,bytes="b",h="health,index,pri.store.size"))
'@ | .\.venv\Scripts\python.exe -
```

## 2026-12-14 — Temporal integrity correction on phase-06

Supersedes the short-year workaround above. Codex updated src/temporal.py,
config/index_mapping.json and tests/test_temporal.py. Restored the exact date
format yyyy-MM-dd||yyyy-MM||yyyy. The seven temporal keys are unchanged.

The full source scan found 417 short values across 281 articles. Reproduced
dateparser subtracting 1986 years from 1987 for "1986 year" (ID 27).
Explicit year labels now take priority. Recovered 78 references to 1986 and
31 to 1985. The other 308 were 288 ambiguous zero-leading numbers (0600 in
20861, currency fraction 0575 in 14216), seven GMT times and thirteen market
quotes. Multilingual parsing interpreted "1550L 1543" (13937) as a duration
yielding 437. Reject these quote and clock spans and leave unsupported short
year results unresolved. The same patterns caught another 19 previously
resolved values of valid length. No arbitrary century pivot or padding.

Re-normalized affected candidates from original text and publication reference.
Scanned 49,139 records. Changed 436 records in 290 articles. 327 became
unresolved, reducing resolved records from 36,315 to 35,988. No malformed
values remain. This verifies representation, not semantic accuracy of all
four-digit numbers. Bare early years can be ambiguous without historical context.

Tested migration and cloning on eight disposable documents. Since the existing
date format cannot be narrowed in place, streamed complete sources into a new
strict index. Verified IDs, per-document hashes, fields, dates, range order
and nested queries before replacement. Confirmed original sequence number
unchanged, blocked writes and cloned a rollback copy. Replaced the concrete
index from the verified candidate and rechecked every hash. Compared the
rollback copy directly with production by ID. All 21,578 non-temporal records
matched exactly including vectors, coordinates, geography and publication dates.
All temporal texts and ordering matched. Zero failed documents. Nested year
1986 found ID 27 and range end 1987-02-22 found ID 1. Production writable.
Removed only temporary copies after verification. Single-node yellow persists.

PowerShell verification with cached models and the project service running:

```powershell
$env:HF_HUB_OFFLINE='1'
.\.venv\Scripts\python.exe -m pytest -q --tb=short --disable-warnings
.\.venv\Scripts\python.exe -m ruff check src tests
```

110 passed with six warnings in 79.72 s. Ruff passed. The full ID scan above
can be repeated and should now report zero short years.
