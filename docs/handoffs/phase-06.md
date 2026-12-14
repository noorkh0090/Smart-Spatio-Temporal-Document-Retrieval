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
