"""Title suggestions for Reuters-21578, Distribution 1.0."""

import re


def autocomplete(es, query: str, index: str = "reuters21578") -> list[dict]:
    """Return up to ten distinct original titles and their Reuters IDs."""
    query = query.strip()
    if len(query) < 3:
        return []

    # The edge n-grams stop at 15. Check the remaining characters against
    # the unstemmed title so a longer, unfinished word still works.
    long_words = re.findall(r"\w{16,}", query)
    prefix = re.sub(r"\w{16,}", lambda m: m[0][:15], query)
    filters = [
        {
            "wildcard": {
                "title.keyword": {"value": f"*{word}*", "case_insensitive": True}
            }
        }
        for word in long_words
    ]
    suggestions = []
    seen = set()
    # Separate passes guarantee exact prefixes win regardless of BM25 scores.
    for fuzziness in (0, "AUTO"):
        match = {"query": prefix, "operator": "and", "fuzziness": fuzziness}
        response = es.search(
            index=index,
            query={
                "bool": {
                    "must": {"match": {"title.autocomplete": match}},
                    "should": {"match": {"title": query}},
                    "filter": filters,
                }
            },
            source=["title"],
            collapse={"field": "title.keyword"},
            sort=["_score", {"id": "asc"}],
            size=10,
            track_total_hits=False,
            allow_partial_search_results=False,
        )
        if response.get("timed_out"):
            raise TimeoutError("Incomplete autocomplete response")
        for hit in response["hits"]["hits"]:
            title = hit["_source"].get("title")
            if title and title.strip() and title not in seen:
                seen.add(title)
                suggestions.append({"id": hit["_id"], "title": title})
                if len(suggestions) == 10:
                    return suggestions
        # Avoid diluting a specific multiword match with unrelated near misses.
        if suggestions and len(query.split()) > 1:
            break
    return suggestions
