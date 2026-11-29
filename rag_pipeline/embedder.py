"""Embedding model wrapper with lazy loading."""

from __future__ import annotations

from typing import Any, Sequence


# Default model required by the project README.
DEFAULT_EMBEDDING_MODEL = (
    "sentence-transformers/all-MiniLM-L6-v2"
)


class Embedder:
    """Create text embeddings using Sentence Transformers."""

    def __init__(
        self,
        model_name: str = DEFAULT_EMBEDDING_MODEL,
    ) -> None:
        """Initialize the embedder without loading the model yet."""
        self.model_name = model_name
        self._model: Any = None

    def _load(self) -> Any:
        """Load the embedding model only when it is needed."""
        if self._model is None:
            try:
                from sentence_transformers import (
                    SentenceTransformer,
                )
            except ImportError as exc:
                raise RuntimeError(
                    "sentence-transformers is required. "
                    "Install it with: "
                    "pip install sentence-transformers"
                ) from exc

            self._model = SentenceTransformer(
                self.model_name
            )

        return self._model

    def embed(
        self,
        texts: Sequence[str],
    ) -> list[list[float]]:
        """Return embedding vectors for multiple text values."""
        if not texts:
            return []

        # Encode the text using the selected model.
        vectors = self._load().encode(
            list(texts),
            normalize_embeddings=True,
        )

        # Convert NumPy output into normal Python lists.
        return vectors.tolist()

    def embed_one(
        self,
        text: str,
    ) -> list[float]:
        """Return one embedding vector for a query string."""
        if not text or not text.strip():
            raise ValueError(
                "text must not be empty"
            )

        return self.embed([text])[0]
