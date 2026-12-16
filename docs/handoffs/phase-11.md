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

## 11-B · Manual temporal evaluation

Continued on phase-11 from f96c4f7. Phase 11-A reviewed and accepted.
The geographic cells and outputs are from 8f241a0. The temporal section and
its saved outputs are from a9191e6.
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

## 11-C · Ranking weight calibration

Continued from cleaned phase-11 commit c086a31. Phase 11-A remains accepted
with its saved geographic outputs. Phase 11-B has a working annotation
workflow but all 50 rows still say pending. Its saved output agrees. Neither
extraction result nor the temporal CSV changed. Codex assisted with the
training replay, tests and documentation. No new dependencies. Use
Reuters-21578, Distribution 1.0 only for research and teaching.

### Prior evidence and replay

Task 5b calls for choosing weights and scales on training queries and keeping
them fixed for evaluation. Phase 08 compared OR and an all-term bonus, then
heavier text weights and broader decay. The bonus moved April report 16760
ahead of March report 10680. The later country correction moved Johannesburg
report 8757 from third to first. No human grades were recorded.

[Notebook 11](../../notebooks/11_retrieval_evaluation.ipynb) replays only
the three existing bonus profiles with current country scoring. No additional
grid or OR control was needed. It calls process_query once per tuple and
hybrid_search with variant D, reward_all=True and limit=5 for each profile.
All 12 ordered top fives matched the saved Phase 08 training output. No
evaluation queries were run for tuning.

| Profile | BM25 | Semantic | Time | Place | Days | km |
|---|---:|---:|---:|---:|---:|---:|
| bonus | 0.35 | 0.35 | 0.15 | 0.15 | 7 | 500 |
| text | 0.40 | 0.40 | 0.10 | 0.10 | 7 | 500 |
| wide | 0.35 | 0.35 | 0.15 | 0.15 | 14 | 1000 |

Publication dates inside the requested month among each top five follow.
The last column counts distinct review candidates across the three lists.

| Training tuple | bonus | text | wide | Pairs |
|---|---:|---:|---:|---:|
| T1 coffee production / March 1987 / Colombia | 5 | 5 | 3 | 9 |
| T2 car exports / April 1987 / Japan | 3 | 3 | 3 | 6 |
| T3 gold mining / June 1987 / South Africa | 2 | 2 | 2 | 5 |
| T4 bank profits / March 1987 / New York | 5 | 5 | 4 | 9 |

**Pending human review. No freeze.** Retain bonus as the provisional
candidate. It avoids two April 8 coffee stories returned by wide and two
production reports on Madagascar and Indonesia returned by text. It places
New York Citicorp report 9048 second versus fifth and third. Counterexample
for cars at rank five: bonus returns car phone imports in Japan (13295)
while both alternatives return Hyundai exports from Seoul (13546).
The gold lists agree completely despite a March leader for June. Month
counts and datelines alone cannot determine subject or event location.
Both scales move together in wide, so individual effects are uncertain.

### Training review

1. Run the first two cells of notebook 11 in the project kernel. They read
   the populated local index and regenerate ignored `data/calibration_articles.txt`
   with the tuples, publication dates, datelines, titles and full bodies.
   The CSV is created only if absent. Existing grades are preserved.
2. Give reviewers just this file and `evaluation/calibration_review.csv`.
   Both use query ID and numeric NEWID order without ranks or scores. Review
   each pair once. Use 0 / 1 / 2 for each column independently.
   Text means unrelated / incidental / central topic. Time means outside
   without clear link / outside but covering the requested month / published
   inside. Location means unrelated / indirect or reporting-only / substantive
   coverage. Leave unfinished fields blank and note ambiguity.
3. Run the final cells after review. Missing, duplicate or unexpected pairs
   and malformed grades fail validation. Only complete reviews allow the
   per-profile means over 20 positions. These means give equal weight to
   queries and positions. Inspect individual rank changes as well.
4. Record the human evidence and selection rationale here. Commit the
   selected weights, both scales and bonus setting before held-out evaluation.
   No human grades were available for this run. No selection is automatic.

### Verification

From the repository root with the populated service and cached models:

```bash
source .venv/bin/activate
HF_HUB_OFFLINE=1 python -m pytest -q tests/test_calibration.py tests/test_hybrid.py tests/test_decay.py tests/test_geographic_evaluation.py tests/test_temporal_evaluation.py --tb=short
python -m ruff check .
git diff --check
git diff --exit-code c086a31 -- notebooks/10_extraction_evaluation.ipynb evaluation/temporal_annotations.csv src/geographic_evaluation.py src/temporal_evaluation.py
```

All four notebook cells ran via jupyter_client. Independently compared saved
ordered IDs to notebook 08 and checked that the 29 blank CSV keys exactly
match their union by query. 44 tests passed in 5.02 s with one NVML warning.
Ruff initially flagged notebook import order. Fixed and reran successfully.
Local kernel transport and optional progress widget warnings were nonfatal.
Production UUID, sequence numbers, checkpoints and write counters matched
before and after. No reindex. The broader suite includes held-out examples
and was outside this calibration run.

## 11-D · Retrieval evaluation infrastructure

On phase-11 at d72361b, all 29 expected training pairs were present and
zero had complete grades. No profile means, approval or freeze exist.
Held-out retrieval has not run. The judgments CSV contains only the header.
Phase 11-A and 11-B files and all earlier notebook 11 cells and outputs are
unchanged. Codex assisted with query design, infrastructure, tests and
documentation. No additional dependencies. Reuters-21578, Distribution 1.0
remains restricted to research and teaching.

### Retrieval protocol

1. Complete Phase 11-C first. Use the training-only summary and obtain
   explicit human approval for one reviewed profile. Record the evidence,
   approver and decision in this handoff. The notebook never grants approval.
   After approval, store `evaluation/ranking_freeze.json` with top-level
   `approved` (boolean true), `approved_by` (approver name), `profile`
   (bonus, text or wide) and `settings`. The settings object must contain
   that profile's `weights` (lexical, semantic, temporal, spatial),
   `sigma_days`, `sigma_km` and `reward_all` (true for all three profiles).
   Keep the approved record under version control before evaluation. The
   code checks the sorted training pair digest, grades and settings. The
   team is responsible for authenticating the approval.
2. Run only the Phase 11-D cells of [notebook 11](../../notebooks/11_retrieval_evaluation.ipynb)
   in the project kernel with the populated local index and cached models.
   The fixed tuples in `src/retrieval_evaluation.py` include the handout's
   Q1–Q5 and ten additional topics across commodities, trade, finance,
   transport and corporate news. Missing dimensions are empty strings.
   The four training tuples are excluded. Never tune using these queries.
3. After the gate opens, process each tuple once and call `hybrid_search`
   at depth 20 for A (BM25), B (BM25 and semantic), C (BM25 and both
   decays) and D (all available signals). All use the approved weights,
   scales and all-term bonus. The ranker normalizes active weights.
   Preserve the private local `data/retrieval_runs.json` snapshot. It stores
   queries, settings and ordered NEWIDs by variant. Reruns reuse the snapshot
   and reject changes to queries or settings. Keep it with the experiment
   records. It is ignored by Git and required to reproduce the exact ranks.
4. Share only `data/relevance_articles.txt` and
   `evaluation/relevance_judgments.csv` with reviewers. Each query has the
   union of its four top twenties in numeric NEWID order. The same article
   can receive different judgments for different queries. The reader shows
   the tuple, title, full body, date and dateline. Both files hide scores,
   ranks and variant identities.
5. Judge the supplied dimensions together. Use 0 for irrelevant, 1 for
   partial relevance and 2 for full relevance. Consider publication date
   and substantive geographic coverage. Ignore omitted dimensions. Leave
   unfinished grades blank and record optional notes. Only a header-only
   template is populated. Existing rows are never overwritten. Missing,
   duplicate, stale or invalid rows stop evaluation. Rerun the report cell
   after all judgments are complete.

### Metrics

Grades 1 and 2 count as binary hits. P@10 divides hits in the first ten by
10 even for short lists. AP sums precision at each relevant rank through
20 and divides by the number of relevant articles across that query's
judged pool. MAP averages AP equally across queries. Relevant documents
outside the pool remain unknown. This estimate depends on the four systems
and cutoff and cannot establish full-corpus AP.

For nDCG@10 use gain (2^grade − 1) divided by log2(rank + 1), starting at
rank one. Ideal DCG uses the best ten pooled grades. Missing ranks earn no
gain. No relevant documents or zero ideal gain yields zero. A missing
judgment blocks the report. A missing ranking is an error.

The per-query table reports P@10, AP and nDCG@10. Tables and bar charts
show overall means for all 15 and the 14 comparable queries. Q5 has no text.
A and B are inapplicable empty lists, scored zero for the all-query view.
C and D use time and location. The comparable view removes Q5 for every
variant to avoid penalizing missing capabilities in that comparison.

### Verification

From the repository root with the project environment active:

```bash
source .venv/bin/activate
HF_HUB_OFFLINE=1 python -m pytest -q tests/test_retrieval_evaluation.py tests/test_calibration.py tests/test_hybrid.py tests/test_decay.py tests/test_geographic_evaluation.py tests/test_temporal_evaluation.py --tb=short
python -m ruff check .
git diff --check
```

51 tests passed in 5.56 s with one NVML warning. Ruff passed. The seven
new tests cover the review and approval gates, snapshot reuse, mocked search
calls, blind pooling, CSV preservation, cutoffs, zero denominators and Q5.
A synthetic check with hits at ranks 1 and 3 and three relevant pooled
articles expects P@10 of 0.2 and AP of (1 + 2/3) / 3. The graded example
uses retrieved grades 1, 0, 2 against ideal grades 2, 2, 1.

Executed both new cells through jupyter_client with the gate closed. A local
TCP transport warning was nonfatal. A separate in-memory synthetic check
verified partial review suppression and completed table and chart rendering.
No synthetic outputs were saved in the notebook or review CSV. Live retrieval,
held-out query resolution, production pooling, real judgments and metrics
remain unverified pending calibration and approval. The full integration
suite includes held-out searches and was deliberately excluded.

## 11-E · Approval before held-out execution · 2026-12-15

The project user explicitly approved freezing the bonus profile and running
all 15 queries. This decision supersedes the earlier requirement to complete
29 calibration reviews. The [freeze record](../../evaluation/ranking_freeze.json)
sets BM25 0.35, semantic 0.35, temporal 0.15, spatial 0.15, 7 days, 500 km
and reward_all true. The gate accepts the recorded Phase 08 and 11-C evidence
for this profile only, with explicit approval and exact settings.

All 12 training lists reproduced in 11-C. The bonus kept the April vehicle
report above the March one, avoided the wider profile's two April coffee
stories and kept the New York Citicorp report higher. The car phone result
and the March gold leader show remaining tradeoffs. Zero of 29 optional
manual reviews were complete. This is a qualitative selection without a
graded comparison or evidence of optimality. No held-out results informed it.
The separate human relevance judgments for Task 6 remain mandatory.

### Held-out run

Commit bcaba21 recorded the user-approved freeze before the run. The 15
unchanged tuples ran through process_query and hybrid_search for A–D.
58 lists returned 20 results each. Q5 A and B returned empty lists because
there was no query text. The 1,160 ranked hits yielded 573 distinct pairs
and 570 distinct NEWIDs. No held-out results were used to adjust settings.

| Query | Pairs | Query | Pairs | Query | Pairs |
|---|---:|---|---:|---|---:|
| Q1 | 42 | Q6 | 47 | Q11 | 36 |
| Q2 | 45 | Q7 | 30 | Q12 | 49 |
| Q3 | 50 | Q8 | 47 | Q13 | 29 |
| Q4 | 30 | Q9 | 45 | Q14 | 25 |
| Q5 | 20 | Q10 | 43 | Q15 | 35 |

Keep the original local `data/retrieval_runs.json` private. It records the
frozen settings, tuples, exact ranking order, query extractions, final
scores and individual signals. The committed `evaluation/retrieval_rankings.sha256`
covers the ordered ID lists serialized with sorted object keys and compact
JSON separators. The reader checks this digest before accepting cached or
regenerated rankings. A mismatch stops execution. Preserve the original
snapshot and investigate the environment if a rerun differs. Its full file
SHA-256 was `c95b1f0590d3cd6d9586582f77a5ce1d7d223bf15c36e35f1d691e761203e6cc`.

Give reviewers only the local `data/relevance_articles.txt` and
[relevance_judgments.csv](../../evaluation/relevance_judgments.csv).
Follow the 11-D grading rules above. Of the 570 unique articles, 9 lack
titles, 23 lack bodies and 32 lack datelines. Every article has a publication
date. The reader marks missing fields and keeps all records. Both generated
local files stay outside Git. On a fresh checkout run the 11-D cells in
notebook 11 to regenerate them and verify the rankings.

### Final analysis workflow

All 573 human grade cells remain blank. No effectiveness scores, wins,
losses or real failure examples can be reported yet. Complete the CSV, run
the final 11-D report cell and then run [notebook 12](../../notebooks/12_error_analysis.ipynb).
It compares D minus A for P@10, pooled AP and nDCG@10 on 14 comparable
queries, rounding differences to 12 decimals for tie handling. It shows
overall tables with and without Q5. The saved workload chart shows review
coverage only.

Inspect up to three distinct comparable queries in ascending D nDCG@10
order. Require a grade-zero D top-ten result above a higher-graded pooled
article. Prefer full matches, then candidates with recorded D signals.
A low score with no relevant pooled alternative is insufficient evidence.
The notebook shows original query extraction, document text and metadata,
ranks, individual scores and active-weight contributions. Check extraction,
semantic, temporal, spatial and ranking explanations against those records.
Human interpretation is still needed to identify causes and write the final
three case analyses. Do not adjust the frozen settings.

### Checks for 11-E

From the project root with the populated service, cached models and boundaries:

```bash
source .venv/bin/activate
python -m pytest -q tests/test_retrieval_evaluation.py::test_gate_and_snapshot tests/test_calibration.py
HF_HUB_OFFLINE=1 python -m pytest -q --tb=short
python -m ruff check .
git diff --check
```

Eight approval and calibration tests passed before the run. Full suite
passed 205 tests in 77.47 s, with one NVML warning and three Shapely
deprecation warnings. No tests skipped. Ruff and whitespace checks passed.
Executed the updated calibration summary, 11-D cells and all three code
cells of notebook 12 via jupyter_client. A local kernel TCP warning was
nonfatal. Synthetic examples exercised the gated charts and three paired
inspections in memory. No synthetic judgments were persisted.

Verified every pooled NEWID against the index and blind reader, exact CSV
keys and blank grades. Reconstructed all 1,160 scores from saved signals
within 0.0000001. A cached replay left the reader, CSV and snapshot byte
identical. Production stayed at 21,578 articles, UUID cVgF219hR7C94yh3mDuKRQ,
max sequence and checkpoints 21,577, 21,578 indexing operations and zero
deletes. The integration suite used disposable indices. No new dependencies.
Codex assisted with code, notebooks, verification and documentation for
Reuters-21578, Distribution 1.0 (research and teaching only).

### Integration verification

2026-12-15 · Evaluation implementation accepted. Task 6 stays open.
The 50 distinct temporal IDs match seed 1102 and all are pending. All 573
unique query/article pairs across 15 queries and 570 articles have blank
grades. Every referenced article was found. Complete both human reviews
before reporting final temporal and retrieval metrics or interpreting failures.

Before the documentation commit, eb815b6 was eight commits ahead of
c1897b7 and zero behind. The freeze is unchanged since bcaba21. The approved
bonus profile uses lexical/semantic/temporal/spatial weights 0.35/0.35/0.15/0.15,
7 days, 500 km and reward_all enabled. No parameters changed.

The original private file was absent on this checkout. Following the documented
fresh-checkout workflow, held_out_runs regenerated data/retrieval_runs.json.
The ordered-ID SHA-256 matched evaluation/retrieval_rankings.sha256 exactly:
`7743b589ab73a06fd068af55ee0f0d71af507018b1f57645d9f668a28f46d2cf`.
The pool matched the CSV in order. Reconstructed all 1,160 scores across 58
nonempty lists from the saved signals with absolute errors below 1e-7.

The byte-verified private backup outside Git contains the regenerated file
(SHA-256 `ddca87c838704effe70e83307268d9771663514caea938dda9385a92ba5f8bf9`).
Its full hash differs from the original recorded above even after normalizing
line endings. The original file was unavailable for a field-level comparison.
Preserve it on the source machine. Ordered IDs are verified, while equivalence
of all evidence fields across machines is unconfirmed.

In the Windows project environment, with HF_HUB_OFFLINE=1, ran
`python -m pytest -q --tb=short` (205 passed, six deprecation warnings,
44.62 s), `python -m ruff check .` and `git diff --check` (both passed).
The local production UUID btb4VvUDSxqxHk4TJzod5w, 21,578 documents,
max sequence and both checkpoints 21,577, and zero primary indexing and
deletion counters were unchanged. Codex assisted with integration checks.

## Temporal review update

This supersedes the seed 1102 sample and pending status above. The reviewer
confirmed manual review of all 50 articles and their proposed answers.
AI assisted with selection and drafting. The comparison included indexed
predictions and article 2208 was revised after comparison. This was not
blind annotation. The fixed NEWIDs in src/temporal_evaluation.py select short
Reuters-21578, Distribution 1.0 articles with explicit dates. Results cannot
be generalized to the corpus.

Both temporal cells ran in the project Python environment. Of 71 reviewed
expressions, 69 matched, two were missed and none were extra. Detection
precision was 100%, recall 97.18% and F1 98.57%. Of 69 resolvable expressions,
67 normalized correctly. Two intervals remained unresolved. The two missed
phrases had unknown values. Reproduce with the last two code cells in
notebook 10. Run python -m pytest -q tests/test_temporal_evaluation.py
(12 passed). Ruff flagged SIM905, corrected by using a list of IDs.

## 2026-12-16 | Team approval and final verification

This entry supersedes earlier pending counts. All 573 pairs matched the frozen
pool and the approved worksheet. Preserved the grade and assigned reviewer
in evaluation/relevance_judgments.csv (287 and 286). The earlier worksheet
used AI-assisted rule-based suggestions and the team approved the grades.
No new grades were generated. Do not describe these as independent blind
ratings. The optional training review remains empty. The 50 temporal articles
were reviewed with suggested answers visible. Confirm that method meets the
course requirement before signing off Phase 11.

Notebooks 10-12 ran in the project environment. Geographic micro P/R/F1 was
69.62/48.16/56.94 percent and macro was 34.95/36.61/34.80 percent.
Temporal detection was 69/71 with 67 correct normalizations. Each retrieval
cell gives P@10 / pooled MAP through 20 / nDCG@10.

| Set | A | B | C | D |
|---|---|---|---|---|
| All 15 | 0.9000 / 0.5014 / 0.5599 | 0.9333 / 0.5328 / 0.6010 | 0.9400 / 0.5183 / 0.8579 | 0.9533 / 0.5364 / 0.8720 |
| Comparable 14 | 0.9643 / 0.5372 / 0.5999 | 1.0000 / 0.5709 / 0.6439 | 0.9357 / 0.4839 / 0.8478 | 0.9500 / 0.5033 / 0.8628 |

D won/lost/tied 1/2/11 on precision, 1/6/7 on AP and 11/1/2 on nDCG
excluding textless Q5. The strict zero-grade screen found Q1 and Q8.
Q15 was a separate graded inversion. See the [audit](../FINAL_AUDIT.md)
for per-query evidence, exact commands, disclosures and remaining risks.

Live replay matched the original ordered SHA-256. The production index kept
21,578 unique IDs and zero write/delete counters. The timeout handling fix
preserved successful rankings. All 206 tests passed with six warnings,
91% statement coverage across src and scripts, Ruff and whitespace checks
passed. Browser access was unavailable. Retain only local copies of generated
readers and the private run. No change to the evaluation configuration.
