"""CPU embeddings shared by Reuters documents and search queries."""

from functools import cache

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
Vector = list[float]


@cache
def get_model():
    """Load pretrained weights once per process, using the library cache."""
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(MODEL_NAME, device="cpu")


def embedding_dimension() -> int:
    model = get_model()
    if hasattr(model, "get_embedding_dimension"):
        return model.get_embedding_dimension()
    return model.get_sentence_embedding_dimension()  # Sentence Transformers 3/4


def encode_articles(articles: list[dict], batch_size: int = 8) -> list[Vector | None]:
    """Encode one bounded sample in order. Leave textless positions empty."""
    texts = [
        "\n".join((a.get("title") or "", a.get("content") or "")).strip()
        for a in articles
    ]
    usable = [text for text in texts if text]
    if not usable:
        return [None] * len(texts)
    vectors = get_model().encode(
        usable, batch_size=batch_size, normalize_embeddings=True, show_progress_bar=False
    )
    rows = iter(vectors.tolist())
    return [next(rows) if text else None for text in texts]


def encode_article(article: dict) -> Vector | None:
    return encode_articles([article])[0]


def encode_query(query: str) -> Vector | None:
    """Use the same encoder and empty-text policy as documents."""
    return encode_article({"content": query})
