# Phase 10 · Reuters Archive

Implemented, pending review on phase-10 from 9e9e113. Reuters-21578,
Distribution 1.0. Codex assisted with implementation, tests and documentation.

## Run and demonstrate

From the project root with the populated index, cached encoder and
cache/ne50.geojson available, activate .venv and run:

```powershell
docker compose up -d --wait
python -m uvicorn src.api:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/ and http://127.0.0.1:8000/docs. Use Ctrl+C to stop.
The interface requires no build or external map service. Keep this unauthenticated
demo on loopback. The separate FastAPI Swagger documentation uses its default
external assets.

1. Type co, coc and cocao. Use the arrow keys and Enter to select a title.
   Press Enter again to run the search. Repeat with a mouse and try opec oil.
2. Select Q1–Q5 in turn, press Search and expand a ranking score. Q5 omits
   text. Clear, then try an unrecognized place to see validation feedback.
3. Open Geography. Compare mentions with distinct articles. Numbers link
   markers to ranks. Nearby markers share a label. Missing locations remain
   in the table. Country comparisons cover six selected Reuters labels.
4. Open Timeline. Compare the full period with Crude oil near Persian Gulf.
   Enter March 1987 and apply filters. Reset and switch back to Search to
   check retained state. Repeat at a narrow width. The chart scrolls horizontally.

## Service contract

src/api.py (96 lines) uses FastAPI lifespan to share and close one local
Elasticsearch client per worker. All routes are GET. The index stays server-side.
web/index.html (327 lines) contains the HTML, CSS, JavaScript and SVG drawing
logic. It renders text with textContent, debounces suggestions by 250 ms and
aborts stale requests. Sections retain independent state. No ranking or
aggregation code was copied into the page.

- / serves the page. /api/outlines returns 174 simplified exterior rings from
  the cached Natural Earth boundaries, as arrays of longitude/latitude pairs.
  Small polygons and holes are omitted for display only.
- /api/autocomplete?q=cocao returns an array beginning with
  `{"id":"1","title":"BAHIA COCOA REVIEW"}`. q is required, up to 512 characters.
- /api/search?text=cocoa%20harvest&time=February%201987&place=Brazil
  calls process_query and hybrid_search with default D. Each hit includes
  id, title, content, date, geopoint, score and active scores. First hit
  excerpt of fields: `{"id":"1","score":0.84627056}`. The page limits displayed
  text to 340 characters. Scores are ranking signals, not probabilities.
- /api/analytics/geo combines top_georeferences and country_counts. The
  response includes places, mention_error, labels and countries. First place
  excerpt: `{"name":"U.S.","mentions":7114,"articles":3277}`.
- /api/analytics/timeline?text=crude%20oil&place=Persian%20Gulf returns
  237 date/count objects. The unfiltered series starts with
  `{"date":"1987-02-26","count":229}`. daily_histogram applies all hard
  filters over the corpus with default 500 km radius for point locations.
- Search and timeline accept optional text (512), time and place (120 each).
  Empty search returns HTTP 200 and []. Empty timeline selects all dated
  articles. Invalid lengths or unresolved expressions return 422 with detail.
  Transport, Elasticsearch and runtime failures return 503 with a generic
  message. First model use can delay requests. No vectors are returned.

## Verification

Live requests to Uvicorn returned HTTP 200 for the page, docs and all four
services. co, coc, cocao, opec and opec oil yielded 0, 10, 10, 10 and 9
suggestions. All five examples returned ten hits each.

| Query | Leading ID | Ranking score |
|---|---|---:|
| Q1 | 1 | 0.84627056 |
| Q2 | 8610 | 0.7913174 |
| Q3 | 322 | 0.8555501 |
| Q4 | 14716 | 0.8618911 |
| Q5 | 18395 | 1.0 |

Text-only oil, time-only March 1987 and place-only London each yielded ten
hits. Empty search yielded []. Unknown place zzzzqqxx returned 422.
Timeline totals were 21,577 and 38 for the full and Gulf examples.
Production retained 21,578 documents and max sequence number 21,577.

tests/test_api.py (27 lines) mocks a connection failure and checks 503,
parameter validation and client lifetime. tests/integration/test_archive_http.py
(62 lines) uses FastAPI TestClient against the real index, including top-ten
coordinates, input errors, JSON and bounds. The installed Starlette client used
httpx2 2.18.1. No new packages installed.

```powershell
$env:HF_HUB_OFFLINE='1'
python -m pytest -q --tb=short --disable-warnings
python -m ruff check .
git diff --check
```

172 passed, six warnings in 50.03 s. Ruff and whitespace checks passed.
Browser access host and Windows native pipe were unavailable on two attempts.
HTTP checks do not verify rendering, keyboard or pointer actions, layout,
loading indicators or visible error states. Use the walkthrough above for
those checks before acceptance.
