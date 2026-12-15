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

### Local verification · 2026-12-15

The existing remote branch at 8f241a0 already contained Phase 10 acceptance
and the 11-A implementation based on c1897b7. Reran all four notebook cells
from the notebooks directory in the Windows project kernel (Python 3.15.2)
and saved the outputs. The run reproduced the counts, scores, exclusions
and five examples above. The notebook now prints the SHA-256 of the ordered
comma-separated NEWIDs and checks that all 500 pairs remain in evaluation.
The seed-42 digest was
`038accc28952919ad0155c99ac5f49a354506e771ece40b5d9dabb67c0f0fb1d`.
The 571 reference and 395 predicted article-country pairs independently
matched TP + FN and TP + FP. The sample includes 41 both-empty articles.

| NEWID | Expected ISO codes | Predicted ISO codes |
|---|---|---|
| 20953 | US | ∅ |
| 7315 | US | US |
| 3359 | ∅ | ∅ |
| 17871 | US | DE, JP, US |
| 8686 | ∅ (unmapped ussr) | US |

From the root with the project environment activated:

```powershell
python -m pytest -q tests/test_geographic_evaluation.py tests/test_indexing.py tests/test_analytics.py tests/test_geocoding.py tests/test_geographic.py --tb=short --disable-warnings
python -m ruff check .
git diff --check
```

56 passed in 6.21 s, including the hand-calculated micro and macro example,
deduplication, absent labels, unresolved mentions and centroid exclusion.
Ruff and whitespace checks passed. Jupyter issued local TCP and Windows
event-loop warnings. Before and after, local index btb4VvUDSxqxHk4TJzod5w
had 21,578 documents, max sequence number and both checkpoints 21,577,
and zero primary index and delete operations in the current stats window.

## 11-B · Manual temporal evaluation

Continued on phase-11 from f96c4f7. Phase 11-A reviewed and accepted.
The preceding notebook cells and outputs match that commit byte for byte.
Codex assisted with the workflow, synthetic tests and documentation. No
human labels were generated. No new dependencies. Reuters-21578, Distribution
1.0 is for research and teaching only.

### Annotation guide

1. Start the existing populated Elasticsearch service. In notebook 10 use the
   project kernel and run just the two Phase 11-B code cells in order. The
   first cell uses Python Random(1102) to sample without replacement from
   the validated NEWID range 1–21,578. It requests only ID, publication
   date, title and content. It regenerates the ignored local reading copy
   `data/temporal_articles.txt`. Keep notes in the CSV, which is never rewritten.
2. Open that file alongside `evaluation/temporal_annotations.csv` and follow
   the NEWIDs in order. Import every column as text to preserve ISO precision.
   Save as UTF-8 CSV, quoting phrases or notes containing commas.
3. Read both title and body without consulting predictions. Leave an
   unreviewed article as one `pending` row. For no expressions use one `none`
   row with blank expression, value, endpoints and precision. Otherwise
   replace the placeholder with one `done` row per distinct expression and
   meaning, repeating article_id. Finish the whole article before marking
   it done. The software cannot verify human completeness.
4. Copy the whole phrase, including modifiers, with original case. For a
   single interval annotate the entire phrase once, without separately
   counting nested dates. Resolve relative dates using publication and
   context. Record day, month or year in `precision` with `expected_value`
   in YYYY-MM-DD, YYYY-MM or YYYY. Leave endpoints empty. For `range`, use
   two inclusive ISO days and no value. The handout's week ended February 22
   on 26 February 1987 spans 1987-02-16 through 1987-02-22. For genuinely
   ambiguous expressions use `unknown` with all date fields blank. Explain
   ambiguity and approximations in notes.
5. Rerun the last cell to check progress. Missing or pending articles block
   scoring. Invalid dates, conflicting statuses and absent surface text
   raise validation errors. Finalize the human file before inspecting the
   completed summary and examples. Preserve it for reproducibility.

### Matching and denominators

The article pipeline deduplicates identical records and stores no offsets.
Within each NEWID the evaluator collapses whitespace, preserves case and
counts identical surface and normalization pairs once. It reserves exact
matches first and pairs remaining identical surfaces one-to-one in sorted
order. Partial spans yield a miss and a false detection. Matching cannot
identify separate occurrences with identical text and meaning.

Pool detections across articles for precision, recall and F1. A reviewed
empty article can still contribute false detections. Compare precision
and exact value or both range endpoints. Approximation flags are descriptive.
Unknown human targets count in detection only. Unresolved predictions for
known targets count as incorrect matches. Divide correct normalizations by
matched known targets for matched accuracy and by all known targets for
end-to-end accuracy. Undefined ratios display N/A. The notebook displays up
to two examples per error type after completion.

### Verification and current status

Both new cells ran independently with the project kernel. Verified all 50
titles, bodies and publication dates against the reading copy and every
template row against the ordered sample. All 50 reviews remain pending,
starting at NEWID 12031. No sample predictions or temporal scores were
produced by the evaluation. Only synthetic fixtures exercised scoring.

From the repository root on Linux with the existing populated service, run
the two notebook cells as above and use these checks.

```bash
source .venv/bin/activate
HF_HUB_OFFLINE=1 python -m pytest -q --tb=short
python -m pytest -q tests/test_temporal_evaluation.py
python -m ruff check .
git diff --check
curl -fsS localhost:9200/reuters21578/_count
curl -fsS 'localhost:9200/reuters21578/_stats?level=shards&filter_path=indices.*.uuid,indices.*.shards.*.seq_no,indices.*.primaries.indexing.index_total,indices.*.primaries.indexing.delete_total'
```

Full suite passed 188 tests in 75.17 s, with one NVML warning and three
Shapely deprecation warnings. No skipped tests. Initial Ruff reported three
C408 findings in new test fixtures. Converted dict calls to literals.
All 12 focused tests passed on rerun and repository Ruff passed.
The kernel reported a local TCP transport warning. Production stayed at
21,578 articles, UUID cVgF219hR7C94yh3mDuKRQ, max sequence number and both
checkpoints 21,577, 21,578 primary indexing operations and zero deletions.
The integration suite used disposable indices for write tests.
