"""Embedding client protocol and lazy-loading fastembed implementation."""

from __future__ import annotations

import importlib
import logging
import os
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

from study_buddy.config import DEFAULT_EMBEDDING_MODEL, DEFAULT_MODEL_CACHE_DIR
from study_buddy.errors import EmbeddingError

logger = logging.getLogger(__name__)

_LOAD_ERROR_MESSAGE = "Failed to load the embedding model."
_EMBED_ERROR_MESSAGE = "Failed to embed text."


@runtime_checkable
class EmbeddingClient(Protocol):
    """Protocol for text embedding clients."""

    @property
    def model_name(self) -> str:
        """Return the configured embedding model name."""
        ...

    def embed_passage(self, text: str) -> list[float]:
        """Embed a document/fact passage for storage."""
        ...

    def embed_query(self, text: str) -> list[float]:
        """Embed a search query for retrieval."""
        ...


def _load_text_embedding(model_name: str, cache_dir: Path) -> Any:
    """Import fastembed with telemetry and path-printing output off, then build the model."""
    # huggingface_hub reads these when first imported, so set them before importing fastembed.
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

    from fastembed import TextEmbedding
    from loguru import logger as library_logger

    # Official Windows builds of onnxruntime have telemetry on by default.
    importlib.import_module("onnxruntime").disable_telemetry_events()
    # Both libraries can print absolute cache paths. Set after the import, which resets levels.
    library_logger.disable("fastembed")
    logging.getLogger("huggingface_hub").setLevel(logging.CRITICAL)

    return TextEmbedding(model_name=model_name, cache_dir=str(cache_dir))


class FastEmbedClient:
    """Lazy-loading local embedding client backed by fastembed."""

    def __init__(
        self,
        model_name: str = DEFAULT_EMBEDDING_MODEL,
        cache_dir: Path = DEFAULT_MODEL_CACHE_DIR,
    ) -> None:
        self._model_name = model_name
        self._cache_dir = cache_dir
        self._model: Any | None = None

    @property
    def model_name(self) -> str:
        """Return the configured embedding model name without loading the model."""
        return self._model_name

    def embed_passage(self, text: str) -> list[float]:
        """Embed a fact for storage."""
        return self._embed(self._get_model().passage_embed, text, "passage")

    def embed_query(self, text: str) -> list[float]:
        """Embed a search query. The default model treats it the same as a passage."""
        return self._embed(self._get_model().query_embed, text, "query")

    # Both methods below raise EmbeddingError outside the except block: library errors can
    # hold cache paths or the input text, and `from None` would keep them in __context__.
    # Only the exception class name is logged, for the same reason.

    def _get_model(self) -> Any:
        if self._model is None:
            failure = ""
            try:
                self._model = _load_text_embedding(self._model_name, self._cache_dir)
            except Exception as exc:
                failure = type(exc).__name__
            if failure:
                logger.error("Embedding model load failed for %s: %s", self._model_name, failure)
                raise EmbeddingError(_LOAD_ERROR_MESSAGE)
        return self._model

    def _embed(
        self, embed: Callable[[list[str]], Iterable[Any]], text: str, kind: str
    ) -> list[float]:
        vector: list[float] = []
        failure = "EmptyResult"
        try:
            for raw in embed([text]):
                vector = [float(value) for value in raw]
        except Exception as exc:
            vector = []
            failure = type(exc).__name__
        if not vector:
            logger.error("Embedding %s failed for %s: %s", kind, self._model_name, failure)
            raise EmbeddingError(_EMBED_ERROR_MESSAGE)
        return vector


if TYPE_CHECKING:
    # Lets `mypy src` check that the implementation satisfies the protocol.
    _conforms: type[EmbeddingClient] = FastEmbedClient
