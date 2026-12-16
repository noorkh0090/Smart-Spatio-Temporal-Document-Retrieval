from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from src import api


def test_client_lifecycle_and_errors(monkeypatch):
    factory = MagicMock()
    monkeypatch.setattr(api, "Elasticsearch", factory)
    es = factory.return_value.__enter__.return_value
    es.search.side_effect = ConnectionError("private backend message")
    with TestClient(api.app) as client:
        assert client.get("/api/autocomplete").status_code == 422
        assert client.get("/api/search", params={"time": "x" * 121}).status_code == 422
        for url in [
            "/api/autocomplete?q=oil",
            "/api/analytics/geo",
            "/api/analytics/locations",
            "/api/analytics/timeline",
        ]:
            response = client.get(url)
            assert response.status_code == 503
            assert "private" not in response.json()["detail"]
        assert es.search.call_count == 4
        factory.assert_called_once()
        factory.return_value.__exit__.assert_not_called()
    factory.return_value.__exit__.assert_called_once()


def test_partial_results_are_unavailable(monkeypatch):
    factory = MagicMock()
    monkeypatch.setattr(api, "Elasticsearch", factory)
    es = factory.return_value.__enter__.return_value
    es.search.return_value = {"timed_out": True, "hits": {"hits": []}}
    monkeypatch.setattr(
        api,
        "process_query",
        lambda _: {
            "text": "oil",
            "embedding": [0.1],
            "temporal_expression": None,
            "georeference": None,
        },
    )
    with TestClient(api.app) as client:
        for url in ["/api/autocomplete?q=oil", "/api/search?text=oil"]:
            assert client.get(url).status_code == 503
            assert es.search.call_args.kwargs["allow_partial_search_results"] is False
