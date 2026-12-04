from functools import lru_cache
from sentence_transformers import SentenceTransformer

from app.config.settings import settings


MODEL_NAME = settings.EMBEDDING_MODEL


@lru_cache(maxsize=1)
def get_embedding_model() -> SentenceTransformer:
    """Load the embedding model once and reuse it."""
    return SentenceTransformer(MODEL_NAME)


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Generate normalized E5 passage embeddings."""
    if not texts:
        return []
    prepared = [f"passage: {text}" for text in texts]
    vectors = get_embedding_model().encode(
        prepared, normalize_embeddings=True, show_progress_bar=False
    )
    if vectors.shape[-1] != 384:
        raise ValueError(
            f"Embedding dimension {vectors.shape[-1]} does not match pgvector Vector(384)."
        )
    return vectors.tolist()


def embed_query(question: str) -> list[float]:
    """Generate a normalized E5 query embedding."""
    vector = get_embedding_model().encode(
        [f"query: {question.strip()}"],
        normalize_embeddings=True,
        show_progress_bar=False,
    )[0]
    if len(vector) != 384:
        raise ValueError(
            f"Embedding dimension {len(vector)} does not match pgvector Vector(384)."
        )
    return vector.tolist()
