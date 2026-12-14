import json

import numpy as np

from src.embeddings import (
    embedding_dimension,
    encode_article,
    encode_articles,
    encode_query,
)


def test_pretrained_vectors():
    articles = [{"title": "Oil prices"}, {}, {"content": "Coffee exports"}]
    vectors = encode_articles(articles, batch_size=2)
    assert len(vectors) == 3 and vectors[1] is None
    assert embedding_dimension() == 384
    for i in (0, 2):
        v = vectors[i]
        assert len(v) == 384 and np.isfinite(v).all()
        np.testing.assert_allclose(np.linalg.norm(v), 1, atol=1e-5)
        np.testing.assert_allclose(v, encode_article(articles[i]), atol=1e-5)
    np.testing.assert_allclose(vectors[0], encode_query("Oil prices"), atol=1e-5)
    assert json.loads(json.dumps(vectors, allow_nan=False)) == vectors
