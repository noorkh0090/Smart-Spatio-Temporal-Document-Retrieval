# Smart Spatio-Temporal Document Retrieval

IR course project using Reuters-21578, Distribution 1.0.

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

Alternatively use `make setup` and `make services`.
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
Index rebuild instructions will be added when the indexing pipeline is implemented.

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
from src.geographic import extract_georeferences
from src.geocoding import geocode_mentions
from src.parser import iter_articles
from src.temporal import extract_temporal_expressions

article = next(iter_articles("data-project-IR"))
temporal_expressions = (
    extract_temporal_expressions(article["title"], article["date"])
    + extract_temporal_expressions(article["content"], article["date"])
)
geographic_mentions = (
    extract_georeferences(article["title"])
    + extract_georeferences(article["content"])
)
georeferences = geocode_mentions(
    geographic_mentions,
    title=article["title"],
    content=article["content"],
    dateline=article["dateline"],
)
```

Temporal results preserve precision, unresolved values, approximations and inclusive range
bounds. Each georeference has `text`, `label`, `location` (`{"lat": float, "lon": float}`
or `null`), `country` (ISO 3166-1 alpha-2 or `null`), `resolved`, and `coordinate_basis`.
The basis is `city`, `country_capital`, or `nominatim`; country coordinates are capital
points, not country centroids. Ambiguous or unsupported places keep a null location and
`resolved: false`.

The offline resolver uses GeoNamesCache's bundled countries and cities with population
5,000 or more. It does not send network requests. Candidate results, including valid empty
results, are cached in SQLite at `cache/geocoding.sqlite3` (ignored by Git); remove that
file to clear the cache. Coverage is incomplete: some regions, `LOC` mentions, and
facilities are not resolvable offline.

An explicitly called `geocode_mention_online()` can look up one place with public
Nominatim, including facilities where available. Do not use it to process Reuters articles
in bulk. The public service requires at most one request per second, an identifying
User-Agent, caching, and OpenStreetMap attribution; its data is ODbL. See the [Nominatim
usage policy](https://operations.osmfoundation.org/policies/nominatim/) and
[OpenStreetMap copyright and attribution](https://www.openstreetmap.org/copyright).
GeoNamesCache is MIT-licensed; its bundled GeoNames data is CC-BY and GeoNames should be
credited ([GeoNames terms](https://www.geonames.org/export/)).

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

## Phase 05-A mapping demo

The integration suite now requires local Elasticsearch 8.15.5. Run `docker compose up -d --wait`
and `python -m pytest -q tests/integration/test_mapping.py` in the project environment.
Open `notebooks/04_mapping_analyzers.ipynb` in a Jupyter kernel with the project
client installed or use the [PowerShell demo](docs/handoffs/phase-05.md).
Both use disposable indices. The strict base mapping is incomplete until Phase 05-B.
