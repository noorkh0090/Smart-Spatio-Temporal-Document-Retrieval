# Phase 11 · Evaluation and error analysis

## 11-A · Geographic extraction

Branch `phase-11` from fast-forwarded main `c1897b7`. Phase 10 accepted by the
user. Task 6 geographic evaluation is ready for review. Temporal and retrieval
work remain open. Codex assisted with implementation, testing and documentation.
Cite Reuters-21578, Distribution 1.0 (research and teaching), pycountry 26.2.16,
Elasticsearch 8.15.5 and the Python client. No new dependencies or models.

### Method

[Notebook 10](../../notebooks/10_extraction_evaluation.ipynb) uses
`src/geographic_evaluation.py`. Python 3.11 Random(42) draws 500 unique NEWIDs
from the validated range 1–21,578. Count and multi-get check corpus size and
sample identity. A missing document stops the run. Only id, places and
georeferences are requested. Document geopoints, including PLACES centroids,
cannot supply predictions.

Normalize both sides with pycountry, indexing aliases and explicit modern
equivalents such as DE for East and West Germany. These approximations lose
historical distinctions. Use sets per article. Follow Phase 09 by requiring
resolved title or content mentions. Exclude 220 unresolved mentions (including
eight with country hints), 41 resolved without a country and two YU predictions.
Seven ussr and one yugoslavia labels have no unique modern successor. Exclude
those occurrences from code sets and retain all articles. Predictions against
an empty reference still count as extras.

### Observed results

50 articles lacked raw PLACES and 235 lacked mentions. After normalization,
219 had both sets populated, 230 only references, 10 only predictions and
41 neither. Pooled article-country counts were 275 TP, 120 FP and 296 FN.

| Average | Precision | Recall | F1 |
| --- | ---: | ---: | ---: |
| Micro | 69.62% | 48.16% | 56.94% |
| Article macro | 34.95% | 36.61% | 34.80% |

Micro pools counts. Both-empty articles add no counts. Macro averages each
metric separately over 500 articles, assigning zero to undefined ratios.
Either empty side yields zero for all three article scores.

US, CA and GB were missed 198, 16 and 15 times. US, GB and LU were extra
24, 14 and 8 times. PLACES represents editorial subjects. NEWID 17871 mentions
Germany and Japan but has only a US label. NEWID 8686 has only the unmapped
ussr label. The notebook shows five examples and a bar chart.

### Verification

Run from the root with the populated index. In notebook 10 select the project
kernel and run all four code cells in order. For a terminal replay use the
following with the environment activated.

```bash
source .venv/bin/activate
python -m pytest -q tests/test_geographic_evaluation.py tests/test_indexing.py tests/test_analytics.py
python -m ruff check .
python - <<'PY'
import json
from pathlib import Path
from jupyter_client import run_kernel
nb = json.loads(Path("notebooks/10_extraction_evaluation.ipynb").read_text("utf8"))
with run_kernel(cwd="notebooks") as client:
    for cell in nb["cells"]:
        if cell["cell_type"] == "code":
            reply = client.execute_interactive("".join(cell["source"]), timeout=120)
            assert reply["content"]["status"] == "ok"
PY
curl -fsS localhost:9200/reuters21578/_count
curl -fsS 'localhost:9200/reuters21578/_stats?level=shards&filter_path=indices.*.uuid,indices.*.shards.*.seq_no,indices.*.primaries.indexing.index_total,indices.*.primaries.indexing.delete_total'
git diff --check
```

21 tests passed in 5.37 s including a five-article hand calculation. Ruff
passed. The global Jupyter launcher lacked jupyter_core. Used the project
jupyter_client kernel with a stream capture hook to save outputs. Local TCP
and PyTorch NVML warnings were nonfatal. Suppressed the NVML warning on the
saved rerun to avoid embedding a local path. No rebuild or unrelated integration
tests were run. Before and after checks matched, including 21,578 articles,
UUID cVgF219hR7C94yh3mDuKRQ, max sequence number and checkpoints 21,577,
21,578 indexing operations and zero deletes.
