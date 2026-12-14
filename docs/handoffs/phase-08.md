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
