# Phase 12 handoff

## 2026-12-16 · 12-A · Presentation content

Started from main `9db1477` and fast-forwarded to `a489527` when the new launcher landed. Updated the demonstration to use the single `ir open` command. Added [presentation content](https://github.com/noorkh0090/Smart-Spatio-Temporal-Document-Retrieval/blob/b6b34e1/docs/PRESENTATION_CONTENT.md), two Reuters Archive screenshots under `docs/assets/phase-12/` and a [progress entry](../PROGRESS.md). The presentation follows NEWID 1 from parsing to retrieval and uses Q5 to explain active weights. All 13 slides have English copy, visual specifications, Arabic notes, timing and sources. The live demo includes terminal and offline alternatives.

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

The following checks require the existing local snapshot, populated index, project environment and Poppler for PDF text extraction. They do not regenerate rankings or write annotations.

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
from subprocess import check_output
slides = check_output(["pdftotext", "-layout", "-f", "11", "-l", "11", "docs/Presentation.pdf", "-"], text=True)
slides = " ".join(slides.split())
for comparable in (False, True):
    for variant, means in ev.averages(results, comparable).items():
        row = " ".join([variant] + [f"{value:.4f}" for value in means])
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

Follow the [demo sequence](../Presentation.pdf#page=13) at http://127.0.0.1:8000/. A temporary Playwright harness initially failed to locate the module. Retried with the installed CLI's bundled package. Headless Chromium 159 on Linux at 1280 × 1000 verified `coc` and `cocao`, Q1 and Q5 presets, expanded breakdowns, Geography and the Gulf timeline. Captured the geography table with its map and the filtered timeline directly from the page. Replayed the same walkthrough after the launcher change and verified byte-identical screenshots. The browser requested a missing favicon (404). Demo service requests succeeded. Used Ctrl+C to stop the temporary server. No native desktop launcher, other platforms, projector or timed spoken rehearsal tested.

To replay the terminal fallback in Bash, use the original content in Git history while the server is running. The same Python block is in the PDF comment on slide 13.

```sh
git show b6b34e1:docs/PRESENTATION_CONTENT.md | sed -n '/^```python$/,/^```$/p' | sed '1d;$d' | .venv/bin/python
```

The fallback returned BAHIA COCOA REVIEW, leaders 1 and 18395, U.S. 7,114 mentions in 3,277 articles, and 237 days with 38 Gulf matches. No PPTX, final PDF, course report, application changes or evaluation changes in 12-A. The team still needs to rehearse, and acceptance of assisted temporal review remains open.

## 2026-12-16 · 12-A · Final presentation PDF

[Presentation.pdf](../Presentation.pdf) supersedes the Markdown draft from b6b34e1. This completes the slide deliverable only. The PDF has 13 landscape pages at 1280 × 720 points, a 16:9 aspect ratio. Project the English slides with comments closed. Use a PDF reader with a comments pane to read the Arabic notes, durations and sources. Slide 1 includes the reference list and slide 13 includes the live sequence and backup. The planned split is 420 seconds of slides and 180 seconds of demonstration. A spoken rehearsal is still pending.

Codex prepared the slide layout, diagrams and verification. The globe uses the cached Natural Earth boundaries. Slide 9 frames genuine screenshots and uses larger chart labels. A temporary ReportLab and PyMuPDF environment produced the PDF without adding runtime dependencies. Removed the draft, generation scripts and temporary renders after verification. No changes to application code, evaluation files or notebooks.

- Rendered and visually inspected all pages. Corrected missing mathematical symbols, the API return path, timeline tick labels and the Python keyword arguments in the backup comment. Re-rendered and compared the final pages with the inspected versions. Confirmed 13 bookmarks, 13 note comments, English slide text and 50 link targets. External network availability was not part of this check.
- Validated all 301 Gaussian curve points, all six extraction bar lengths, all 237 Gulf histogram bins against notebook 09, the D versus A outcome counts, all 24 retrieval averages and the paired rankings, grades and weighted contributions. The original 1,160 scores matched within 1e-7. The Python fallback extracted from the slide 13 comment matched the original and returned Q1 and Q5 leaders 1 and 18395 and 38 Gulf results.
- All 47 targeted tests passed in 7.11 seconds with no skips and one PyTorch NVML warning. Full-suite, fresh rebuild, cross-platform and projector checks were outside this PDF task. The assisted evaluation limitations in the audit still apply.

Git initially treated the PDF as text and flagged whitespace in its binary data. Recompressed the PDF using qpdf object streams. Git recognized the binary, the whitespace and PDF structure checks passed, and all 13 page renders remained pixel-identical.

From the repository root, with Poppler and qpdf installed, inspect the file and repeat the checks above.

```sh
pdfinfo docs/Presentation.pdf
qpdf --check docs/Presentation.pdf
pdftotext -layout -f 11 -l 12 docs/Presentation.pdf -
HF_HUB_OFFLINE=1 .venv/bin/python -m pytest -q tests/test_retrieval_evaluation.py tests/test_error_analysis.py tests/test_temporal_evaluation.py tests/test_geographic_evaluation.py tests/test_hybrid.py tests/test_decay.py
git diff --cached --check
```
