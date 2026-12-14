"""Separate text rankings for processed Reuters queries."""

from elasticsearch import Elasticsearch


def _hits(es, index, query, limit):
    if not 1 <= limit <= 10_000:
        raise ValueError("limit must be between 1 and 10000")
    response = es.search(
        index=index,
        query=query,
        size=limit,
        sort=[{"_score": "desc"}, {"id": "asc"}],
        source=["title"],
        allow_partial_search_results=False,
    )
    return [
        {"id": hit["_id"], "title": hit["_source"]["title"], "score": hit["_score"]}
        for hit in response["hits"]["hits"]
    ]


def lexical_search(
    es: Elasticsearch, query: dict, limit: int = 10, *, index="reuters21578"
) -> list[dict]:
    """Return native BM25 scores, boosting title matches."""
    if not query["text"]:
        return []
    match = {"query": query["text"], "fields": ["title^3", "content"]}
    return _hits(es, index, {"multi_match": match}, limit)


def semantic_search(
    es: Elasticsearch, query: dict, limit: int = 10, *, index="reuters21578"
) -> list[dict]:
    """Exact cosine ranking. Subtract one from the raw ES score to recover cosine."""
    if not query["text"] or query["embedding"] is None:
        return []
    scoring = {
        "query": {"exists": {"field": "content_vector"}},
        "script": {
            "source": "cosineSimilarity(params.q, 'content_vector') + 1.0",
            "params": {"q": query["embedding"]},
        },
    }
    return _hits(es, index, {"script_score": scoring}, limit)
