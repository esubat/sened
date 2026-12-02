import threading
from collections.abc import Sequence

from sentence_transformers import SentenceTransformer

from app.models.document_chunk import EMBEDDING_DIMENSIONS

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

_model: SentenceTransformer | None = None
_model_lock = threading.Lock()


def _get_model() -> SentenceTransformer:
    """Load and cache the sentence-transformers model (thread-safe, local-cache-first)."""
    global _model
    if _model is not None:
        return _model

    with _model_lock:
        if _model is not None:
            return _model

        try:
            model = SentenceTransformer(MODEL_NAME, local_files_only=True)
        except OSError:
            model = SentenceTransformer(MODEL_NAME)

        dimensions = model.get_embedding_dimension()
        if dimensions != EMBEDDING_DIMENSIONS:
            raise RuntimeError(
                f"{MODEL_NAME} produces {dimensions}-dim embeddings, but the "
                f"document_chunks.embedding column is {EMBEDDING_DIMENSIONS}-dim"
            )
        _model = model
        return _model


def embed_texts(texts: Sequence[str]) -> list[list[float]]:
    """Embed a list of texts using the sentence-transformers model."""
    if not texts:
        return []
    model = _get_model()
    embeddings = model.encode(
        list(texts),
        batch_size=32,
        show_progress_bar=False,
        normalize_embeddings=True,
        convert_to_numpy=True,
    )
    return embeddings.tolist()


def embed_text(text: str) -> list[float]:
    """Embed a single text, e.g. a search query."""
    return embed_texts([text])[0]
