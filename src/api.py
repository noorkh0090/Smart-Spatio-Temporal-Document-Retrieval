"""Local Reuters Archive HTTP services."""

from contextlib import asynccontextmanager
from functools import cache
from pathlib import Path
from typing import Annotated

from elastic_transport import TransportError
from elasticsearch import ApiError, Elasticsearch
from fastapi import FastAPI, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from shapely.geometry import shape

from src.analytics import (
    country_counts,
    daily_histogram,
    location_counts,
    top_georeferences,
)
from src.autocomplete import autocomplete
from src.indexing import _boundaries
from src.query_processing import process_query
from src.search import hybrid_search


@asynccontextmanager
async def lifespan(app):
    with Elasticsearch("http://127.0.0.1:9200", request_timeout=30) as es:
        app.state.es = es
        yield


app = FastAPI(title="Reuters Archive", lifespan=lifespan)
Topic = Annotated[str, Query(max_length=512)]
Expression = Annotated[str, Query(max_length=120)]


@app.exception_handler(TransportError)
@app.exception_handler(ApiError)
@app.exception_handler(OSError)
@app.exception_handler(RuntimeError)
async def unavailable(request, exc):
    return JSONResponse(
        {"detail": "Archive unavailable. Check the local services and data."}, 503
    )


@app.exception_handler(ValueError)
async def invalid(request, exc):
    return JSONResponse(
        {
            "detail": "Enter one recognizable date or period and one recognizable place, or leave either blank."
        },
        422,
    )


@app.get("/")
def home():
    return FileResponse(Path(__file__).resolve().parents[1] / "web/index.html")


@app.get("/api/autocomplete")
def titles(request: Request, q: Topic):
    return autocomplete(request.app.state.es, q)


@app.get("/api/search")
def search(
    request: Request, text: Topic = "", time: Expression = "", place: Expression = ""
):
    query = process_query((text, time, place))
    return hybrid_search(request.app.state.es, query)


@app.get("/api/analytics/geo")
def geography(request: Request):
    es = request.app.state.es
    return {**top_georeferences(es), **country_counts(es)}


@app.get("/api/analytics/locations")
def locations(request: Request):
    return location_counts(request.app.state.es)


@app.get("/api/analytics/timeline")
def timeline(
    request: Request, text: Topic = "", time: Expression = "", place: Expression = ""
):
    return daily_histogram(request.app.state.es, (text, time, place))


@app.get("/api/outlines")
@cache
def outlines():
    """Simplified Natural Earth exterior rings for the small world map."""
    rings = []
    for geometry in _boundaries().values():
        land = shape(geometry).simplify(0.8)
        for polygon in getattr(land, "geoms", [land]):
            if polygon.area >= 3:
                rings.append(
                    [(round(x, 1), round(y, 1)) for x, y in polygon.exterior.coords]
                )
    return rings
