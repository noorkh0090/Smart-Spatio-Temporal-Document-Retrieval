# Phase 12 handoff

## 2026-12-16 · 12-A · Presentation content

Started from main `9db1477` and fast-forwarded to `a489527` when the new launcher landed. Updated the demonstration to use the single `ir open` command. Added [presentation content](../PRESENTATION_CONTENT.md), two Reuters Archive screenshots under `docs/assets/phase-12/` and a [progress entry](../PROGRESS.md). The presentation follows NEWID 1 from parsing to retrieval and uses Q5 to explain active weights. All 13 slides have English copy, visual specifications, Arabic notes, timing and sources. The live demo includes terminal and offline alternatives.

Used the course handout, README, audits, Phase 03–11 handoffs, progress for 01–02, implementation, tests and notebook evidence. Used names supplied by the team in the order of the requested Git author labels and cited specific commits. Codex assisted with content, translation, source checks, verification and capturing the local UI. Retain the coding and evaluation disclosures in the report. Reuters-21578, Distribution 1.0 is for research and teaching only.

### Checks from the repository root

```sh
.venv/bin/python scripts/ir.py help
.venv/bin/python scripts/ir.py check
.venv/bin/python -m scripts.parse_dataset --sample 0
HF_HUB_OFFLINE=1 .venv/bin/python -m pytest -q tests/test_ir.py tests/test_retrieval_evaluation.py tests/test_error_analysis.py tests/test_geographic_evaluation.py tests/test_temporal_evaluation.py tests/test_hybrid.py tests/test_decay.py tests/integration/test_archive_http.py
git diff --cached --check
```

- Environment and corpus validation passed. 21,578 unique NEWIDs. The parser warned about 15370 and 17192 as expected. Pytest reported 50 passed in 18.00 seconds on the initial base and 51 passed in 20.64 seconds on a489527 with the added launcher test. Both runs had no skips and one PyTorch NVML warning. Scope was documentation, ranking, evaluation, launcher and live HTTP checks. The full suite and rebuild were outside this task.
- Checked the approved freeze, ordered checksum, 573 grades and 24 averages against notebook 12. Reconstructed all 1,160 scores within 1e-7 and checked ranks, grades, scores and contributions for all six slide 12 examples. The private ranking snapshot stayed untracked. The checksum verifies order only. See the [Phase 11 replay note](phase-11.md#integration-verification).
- Read-only extraction checks returned geographic TP/FP/FN 275/120/296 and temporal detection 69/71 with 67/69 correct normalizations. Reproduced the slide 7 analyzer tokens. Confirmed the Singapore dateline for 15424 and its body-derived geopoint. The local index has 2,135 missing points, matching Phase 07. The [integration audit](../INTEGRATION_AUDIT.md) records 2,115 elsewhere. Cause unverified, so the slides give the fallback order without asserting a universal count.
- Checked slide numbering, required sections, local links and contiguous 420 + 180 second schedule. Previewed both diagrams with Mermaid 11.12.0 in headless Chromium and adjusted the pipeline layout. No runtime dependencies added.

### Read-only numerical verification

The following checks require the existing local snapshot, populated index and project environment. They do not regenerate rankings or write annotations.

```sh
.venv/bin/python - <<'PY'
from pathlib import Path
from collections import Counter
import json
from elasticsearch import Elasticsearch
from src import geographic_evaluation as geo, temporal_evaluation as temporal
from src import retrieval_evaluation as ev
from src.error_analysis import compare, contributions

with Elasticsearch("http://127.0.0.1:9200") as es:
    articles = geo.sample_articles(es)
    countries = geo.evaluate([geo.country_sets(a, Counter()) for a in articles])
    print(countries["counts"], countries["micro"])
    rows = temporal.fetch(es, ["title", "content"])
    sheet = Path("evaluation/temporal_annotations.csv")
    print(temporal.review_results(es, sheet, rows))
    text = "Showers continued throughout the week in <b>Bahia</b>"
    tokens = es.indices.analyze(index="reuters21578", analyzer="article_content", text=text)
    print([t["token"] for t in tokens["tokens"]])

saved = json.loads(Path("data/retrieval_runs.json").read_text())
runs = ev.held_out_runs(None, Path("."))
sheet = Path("evaluation/relevance_judgments.csv")
assert len(sheet.read_text().splitlines()) == 574
grades = ev.judgments(sheet, ev.pool(runs))
results, changes = compare(runs, grades)
slides = Path("docs/PRESENTATION_CONTENT.md").read_text()
for comparable in (False, True):
    for variant, means in ev.averages(results, comparable).items():
        row = " | ".join([variant] + [f"{value:.4f}" for value in means])
        assert row in slides, row
print(Counter((d > 0) - (d < 0) for _, _, d in changes.values()))
weights = saved["protocol"]["settings"]["weights"]
errors = []
for q, lists in runs.items():
    for variant, ids in lists.items():
        for key in ids:
            hit = saved["evidence"][q]["hits"][variant][key]
            parts = contributions(hit, weights)
            errors.append(abs(sum(parts.values()) - hit["score"]))
assert len(errors) == 1160 and max(errors) < 1e-7
print(len(grades), len(errors), max(errors))
PY
```

### Demo verification and limits

With the existing local Docker Engine and Elasticsearch running, used Bash in Terminal 1. For this check only, the BROWSER override requested the URL with curl. Omit the override during the presentation.

```sh
source scripts/ir.sh
export HF_HUB_OFFLINE=1
export BROWSER='curl -fsS -o /dev/null %s'
ir open
```

The launcher confirmed Compose health, started Uvicorn and returned HTTP 200 on /openapi.json and /. Repeated `ir open` in a second terminal with the same BROWSER override and verified site reuse. An early manual probe before server readiness failed to connect. Wait for the launcher. Cold Docker Desktop startup was outside this check.

Follow the [demo sequence](../PRESENTATION_CONTENT.md#live-demo--7001000) at http://127.0.0.1:8000/. A temporary Playwright harness initially failed to locate the module. Retried with the installed CLI's bundled package. Headless Chromium 159 on Linux at 1280 × 1000 verified `coc` and `cocao`, Q1 and Q5 presets, expanded breakdowns, Geography and the Gulf timeline. Captured the geography table with its map and the filtered timeline directly from the page. Replayed the same walkthrough after the launcher change and verified byte-identical screenshots. The browser requested a missing favicon (404). Demo service requests succeeded. Used Ctrl+C to stop the temporary server. No native desktop launcher, other platforms, projector or timed spoken rehearsal tested.

To replay the document's terminal fallback from Terminal 2 while the server is running, use Bash.

```sh
sed -n '/^```python$/,/^```$/p' docs/PRESENTATION_CONTENT.md | sed '1d;$d' | .venv/bin/python
```

The fallback returned BAHIA COCOA REVIEW, leaders 1 and 18395, U.S. 7,114 mentions in 3,277 articles, and 237 days with 38 Gulf matches. No PPTX, final PDF, course report, application changes or evaluation changes in 12-A. The team still needs to rehearse, and acceptance of assisted temporal review remains open.
