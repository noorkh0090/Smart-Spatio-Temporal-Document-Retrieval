# Smart Spatio-Temporal Document Retrieval

IR course project using Reuters-21578, Distribution 1.0.

## Shared terminal shortcuts

Open the repository root as a trusted folder in VS Code and create a **new**
terminal. The workspace selects Reuters PowerShell on Windows or Reuters Bash
on Linux. Existing terminals keep their settings. Run `ir help` on either
system. Bare `test` and `help` retain their shell meanings.

| Command | Action |
|---|---|
| `ir setup` | First installation using the current Python 3.10+ and scripts/setup.py |
| `ir open` | Start Docker Compose, wait for Elasticsearch, serve the archive and open the browser |
| `ir check` | Check the environment and Elasticsearch |
| `ir docs` | Open API docs from a second terminal |
| `ir test -q` | Run pytest, optionally followed by a test path |
| `ir lint` | Run Ruff checks |
| `ir stop` | Stop Compose, preserving the data volume |

Keep the serving terminal open. Press Ctrl+C there before `ir stop`.
Repeating `ir open` reuses the running site. If the engine is offline,
the launcher tries Docker Desktop. On Linux with standalone Docker Engine,
start the daemon first. For a fresh installation follow the boundary download and indexing steps
below before serving. Commands run from the project root. The launcher needs
`python` on Windows or `python3` on Linux. It uses the native interpreter
inside the project's .venv first, then an activated VIRTUAL_ENV. Keep separate
checkouts and environments for each OS. No global profile or PATH edits.
PowerShell uses RemoteSigned for this terminal process only. Bash loads
scripts/ir.sh as its interactive startup file. No Make installation is required.
Without the workspace profile, run `python scripts/ir.py help` from the root
(use `python3` on Linux). Browser commands also print the URL for headless hosts.

## Run Reuters Archive locally

From the repository root, activate the project environment. Use the existing
populated index, cached MiniLM weights and Natural Earth boundaries. For a first
installation, follow the environment and indexing instructions below first.

```powershell
.\.venv\Scripts\Activate.ps1
docker compose up -d --wait
python -m uvicorn src.api:app --host 127.0.0.1 --port 8000
```

On Linux or macOS activate with `source .venv/bin/activate` instead.
Open [Reuters Archive](http://127.0.0.1:8000/) or the
[API documentation](http://127.0.0.1:8000/docs). Stop with Ctrl+C.
Choose a search example and press Search. Geography shows the most mentioned
names and country comparisons. Timeline filters the full set of dated articles.
See the [Phase 10 handoff](docs/handoffs/phase-10.md) for examples and checks.

Phases 01–10 are accepted. [Final audit and Phase 11 results](docs/FINAL_AUDIT.md) include the handout checklist, per-query metrics, limitations and three failures. See the [Phases 01–08 integration audit](docs/INTEGRATION_AUDIT.md)
for verified versions, index checks, timings and historical evaluation plans.
With the existing index running, use one client for both services.

```python
from elasticsearch import Elasticsearch
from src.autocomplete import autocomplete
from src.query_processing import process_query
from src.search import hybrid_search

with Elasticsearch("http://127.0.0.1:9200") as es:
    titles = autocomplete(es, "coc")
    if titles:
        query = process_query((titles[0]["title"], "February 1987", "Brazil"))
        print(hybrid_search(es, query)[0:1])
```

Run the [autocomplete](notebooks/07_title_autocomplete.ipynb) and
[ranking](notebooks/08_search_ranking.ipynb) notebooks in the project kernel.
The [approved bonus profile](evaluation/ranking_freeze.json) was frozen before held-out retrieval.

## Geographic and temporal analytics

Run this example from the repository root with the project environment active
and the existing Elasticsearch index running.

```python
from elasticsearch import Elasticsearch
from src.analytics import country_counts, daily_histogram, top_georeferences

with Elasticsearch("http://127.0.0.1:9200") as es:
    for place in top_georeferences(es)["places"]:
        print(place["name"], place["mentions"], place["articles"])
    counts = country_counts(es)
    print(counts["labels"]["usa"], counts["countries"]["US"])
    days = daily_histogram(es, ("crude oil", "", "Persian Gulf"), radius_km=500)
    print(sum(day["count"] for day in days))  # 38 articles
```

Omit the query for the full timeline. Each supplied text, time or place filter
must match. The histogram includes zero-count days and excludes undated articles.
Open [09_analytics.ipynb](notebooks/09_analytics.ipynb), select the project
`.venv` Python kernel and run all cells in order to display the map, Reuters
label comparison and daily charts. The map needs the cached Natural Earth
boundaries described below. See the [Phase 09 handoff](docs/handoffs/phase-09.md)
for coordinate selection and filter details.

## Geographic extraction evaluation

With the populated local index running, select the project `.venv` kernel in
[notebook 10](notebooks/10_extraction_evaluation.ipynb) and run all cells.
This read-only evaluation compares 500 sampled articles with Reuters PLACES.
See the [Phase 11 handoff](docs/handoffs/phase-11.md) for scoring and verification.

## Manual temporal evaluation

With the populated index running, execute the two Phase 11-B cells in
[notebook 10](notebooks/10_extraction_evaluation.ipynb) using the project kernel.
Open the generated local `data/temporal_articles.txt` alongside
[temporal_annotations.csv](evaluation/temporal_annotations.csv). Review each
title and full body by hand. Use `done` for expression rows, `none` for a
reviewed article without expressions and `pending` for unfinished articles.
Keep ISO values as text. The last cell checks progress and loads predictions
only after all 50 reviews. See the [annotation guide](docs/handoffs/phase-11.md#annotation-guide).

## Training-only ranking calibration

Run [notebook 11](notebooks/11_retrieval_evaluation.ipynb) in the project kernel
with the populated index, cached MiniLM weights and Natural Earth boundaries.
For blind review, share only the generated local `data/calibration_articles.txt`
and [review CSV](evaluation/calibration_review.csv) with the reviewer. The
[Phase 11 handoff](docs/handoffs/phase-11.md#training-review) explains the
three grade columns. These 29 reviews are optional. The user approved the bonus
profile based on the Phase 08 and 11-C training observations.

## Held-out retrieval evaluation

Run the Phase 11-D section of [notebook 11](notebooks/11_retrieval_evaluation.ipynb)
in the project kernel with the populated index and cached models. It reuses the
private local `data/retrieval_runs.json` or regenerates it using the approved
freeze and checks the ordered rankings against the recorded SHA-256.

The team approved 573 grades in [the judgment CSV](evaluation/relevance_judgments.csv).
The notes preserve assigned reviewer numbers. Run all of notebook 11 before
[notebook 12](notebooks/12_error_analysis.ipynb). Generated readers and the
ranking snapshot stay local under data/. Keep the approved files intact.
For an independent replication use separate blank forms without grades or predictions.

AI assisted with code, short-article selection, proposed dates and initial
rule-based relevance suggestions. The reviewer confirmed checking all 50
temporal articles with suggested answers visible. Team approval of retrieval
grades does not establish independent blind annotation. Disclose this in
the course report. Use Reuters-21578, Distribution 1.0 for research and
teaching only.

## Recover the reviewed articles by NEWID

Use the populated local index and the project kernel in the repository root.
The CSV files are the manifest. Do not resample, rerank or use row numbers
as article IDs. The following read-only lookup recovers the original titles,
dates, datelines and bodies in CSV order. It leaves all local files intact.

```python
import csv
from pathlib import Path
from elasticsearch import Elasticsearch

reviewed = {}
for sheet in ("temporal_annotations", "relevance_judgments", "calibration_review"):
    with Path(f"evaluation/{sheet}.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    pairs = list(dict.fromkeys((r.get("query_id", ""), r["article_id"]) for r in rows))
    ids = list(dict.fromkeys(key for _, key in pairs))
    with Elasticsearch("http://127.0.0.1:9200") as es:
        docs = es.mget(index="reuters21578", ids=ids,
                       source_includes=["id", "date", "dateline", "title", "content"])["docs"]
    articles = {d["_id"]: d["_source"] for d in docs}
    assert all(articles[key]["id"] == key for key in ids)
    print(sheet, len(pairs), len(articles))
    reviewed[sheet] = [(query, articles[key]) for query, key in pairs]
```

Expect 50 temporal articles, 573 relevance pairs across 570 articles and
29 optional training pairs. Multiple temporal expressions share one article.
Keep repeated articles across different queries. To recreate missing readers,
run the temporal reader cell in notebook 10 and the training and held-out
reader sections of notebook 11. These cells write local text files, so keep
any preferred formatting separately. The comparison text is a local review
aid. Notebook 10 recomputes the comparison from approved annotations and
indexed expressions. The private ranking snapshot is separate from the readers.

## Environment setup

Prerequisites: Python 3.10+ (3.11 recommended), Docker Desktop or Docker Engine with Compose v2, and internet access for dependency and model downloads.

### Windows (PowerShell)

From the repository root:

```powershell
py -3.11 scripts/setup.py
docker compose up -d --wait
.\.venv\Scripts\python.exe scripts/check_environment.py
```

If Python 3.11 is unavailable, use an installed compatible Python version.
Optional activation: `.venv\Scripts\Activate.ps1`. Activation is not required when using the commands above.

### Linux / macOS

```bash
python3 scripts/setup.py
docker compose up -d --wait
.venv/bin/python scripts/check_environment.py
```

Alternatively use `make setup` and, once indexed, `make open`.
The setup script installs dependencies and the spaCy English large model into a project-local virtual environment.
The first call to the semantic encoder downloads pretrained MiniLM weights into the Hugging Face cache.

### CPU embeddings (Phase 06-A)

Run `notebooks/05_semantic_embeddings.ipynb` with the project virtual environment
as the Python kernel. No Elasticsearch service is needed. From the repository root:

```sh
python -m pytest -q tests/test_embeddings.py
python -m pytest -q tests/integration/test_embeddings_model.py
```

The second test requires cached weights or network access. Use
`src.embeddings.encode_articles(sample, batch_size=8)` on bounded lists of parser
records and `encode_query(text)` for queries. Both return normalized 384-dimensional
vectors per usable input and None for blank text. Title comes first and the model
truncates at 256 tokens. See the [handoff](docs/handoffs/phase-06.md) for measurements.

### Services and checks

Elasticsearch 8.15.5 is bound to localhost:9200 with security disabled for local development only. Do not expose it publicly.
The environment check verifies dependencies, the NLP model, all 22 source files and Elasticsearch health without creating an index.
Use `--skip-elasticsearch` only for a partial offline check.
To stop services without deleting indexed data, run `docker compose down`.

Raw source files are under `data-project-IR/`. Do not modify them. Do not commit the virtual environment, model caches or generated data.

## Build the Reuters index

After setup, download [Natural Earth 1:50m country boundaries](https://www.naturalearthdata.com/)
once per workspace. The indexer checks the v5.1.2 file's SHA-256 before index creation.
All country centroid calculations run locally. Keep the file in the ignored cache.
Run from the repository root with Elasticsearch 8.15.5 running.

### Windows

```powershell
New-Item -ItemType Directory -Force cache
Invoke-WebRequest -UseBasicParsing -Uri 'https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/ne_50m_admin_0_countries.geojson' -OutFile cache/ne50.geojson
.\.venv\Scripts\python.exe -m scripts.index_documents
```

### Linux or macOS

```bash
mkdir -p cache
curl -fL 'https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/ne_50m_admin_0_countries.geojson' -o cache/ne50.geojson
.venv/bin/python -m scripts.index_documents
```

The default command creates `reuters21578` and refuses to replace it. To **delete and
recreate** that project index, append `--rebuild`. This requires the project ownership
marker and an exact concrete index name. A failed build can leave a partial index.
Check the exit code and reported IDs before using it. For a separate sample, append
`--index reuters21578-sample --limit 100`. Options include `--bulk-size 500`
(500–2000) and `--embedding-batch-size 8`. Progress prints after each bulk request.
Full builds verify all 21,578 IDs after refresh. The integration tests require
the same cached boundaries. [Notebook 06](notebooks/06_document_indexing.ipynb)
writes only a disposable sample and reads production statistics.
See the [indexing handoff](docs/handoffs/phase-06.md) for fallback rules and verification.

## Read articles from Python

From the repository root in the project environment, use the lazy iterator below.

```python
from src.parser import iter_articles

first = next(iter_articles("data-project-IR"))
print(first["id"], first["title"])
```

See the [Phase 03 handoff](docs/handoffs/phase-03.md) for field types, missing dates and verification commands.

## Extract temporal and geographic mentions

The project setup installs spaCy, `dateparser`, and the `en_core_web_lg` model. The same
extractors can be called for article fields or query strings. Geographic mentions can be
resolved against the bundled offline GeoNames subset:

```python
from src.parser import iter_articles
from src.extraction import extract_article_entities

article = extract_article_entities(next(iter_articles("data-project-IR")))
print(article["temporal_expressions"], article["georeferences"])
```

Temporal results retain partial dates, precision and inclusive ranges. Geographic
mentions retain source (title/content/query), nullable country, location and
coordinate basis. Country points are representative. See the Phase 05 handoff.

Install requirements and the spaCy English large model using the setup instructions.
PyWorldAtlas 0.13.1 builds its bundled GeoNames places database on first use in
`cache/pyworldatlas/` (allow 20 MB plus temporary space). No optional packs or
online geocoder are required. Candidate results are cached in `cache/geocoding.sqlite3`.
Credit [GeoNames](https://www.geonames.org/) (CC BY 4.0) and
[PyWorldAtlas](https://github.com/jcari-dev/pyworldatlas) (MIT code).
See the installed THIRD_PARTY_NOTICES.md for other data licenses.

The demonstration notebook is [notebooks/02_entity_extraction.ipynb](notebooks/02_entity_extraction.ipynb).
To run it interactively, install Jupyter and ipykernel in the project environment
(`python -m pip install jupyter ipykernel`) and select that environment's Python 3 kernel.

## Validate and export Reuters

Run from the root with the virtual environment activated. No Elasticsearch service is needed.

```sh
python -m scripts.parse_dataset
python -m scripts.parse_dataset --data-dir data-project-IR --limit 100 --sample 2
python -m scripts.parse_dataset --output data/reuters.jsonl
python -m pytest -q tests/test_parser.py tests/test_parse_dataset.py
python -m pytest -q tests/integration
python -m ruff check src scripts/parse_dataset.py tests
```

Without `--limit`, even an alternative directory must match the full Reuters reference.
A positive limit checks only the records read. Sampling controls printed examples only.
The optional UTF-8 JSONL export creates a new file and refuses to overwrite existing files.
Use a fresh path for each run and discard partial output after a failure (nonzero exit).
Keep exports under the ignored `data/` directory.

Two source warnings are expected. NEWID 15370 retains a timestamp marked as guesswork,
and 17192 has an invalid hour and a null date. Source tag counts precede UNPROC recovery.

## Phase 05 final mapping demo

The integration suite now requires local Elasticsearch 8.15.5. Run `docker compose up -d --wait`
and `python -m pytest -q tests/integration/test_mapping.py` in the project environment.
Open `notebooks/04_mapping_analyzers.ipynb` in a Jupyter kernel with the project
client installed or use the [PowerShell demo](docs/handoffs/phase-05.md).
Both use disposable indices. The strict mapping includes nested dates and places and a 384-dimensional cosine vector. The enriched demo needs the NLP model and cached MiniLM weights or access to download them.
