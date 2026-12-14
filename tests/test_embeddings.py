import numpy as np

from src import embeddings


def test_blank(monkeypatch):
    monkeypatch.setattr(embeddings, "get_model", lambda: None)
    assert embeddings.encode_articles([]) == []
    assert embeddings.encode_article({"title": " ", "content": ""}) is None
    assert embeddings.encode_query(" ") is None


def test_order(monkeypatch):
    class Encoder:
        def encode(self, texts, **kwargs):
            assert texts == ["A", "B", "C\nD"]
            assert kwargs["normalize_embeddings"] and kwargs["batch_size"] == 2
            return np.eye(3)

    monkeypatch.setattr(embeddings, "get_model", Encoder)
    articles = [{"title": "A"}, {}, {"content": "B"}, {"title": "C", "content": "D"}]
    a, b, c = np.eye(3).tolist()
    assert embeddings.encode_articles(articles, 2) == [a, None, b, c]
