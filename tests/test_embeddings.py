"""Unit tests for study_buddy.embeddings. Only the `live` test uses the real model."""

from __future__ import annotations

import logging
import os
import socket
import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from study_buddy.embeddings import EmbeddingClient, FastEmbedClient
from study_buddy.errors import EmbeddingError
from tests.fakes import FakeEmbedder

SECRET_PATH = r"C:\Users\alice\secret\cache\models"
SECRET_TEXT = "my private study note"
METHODS = ["embed_passage", "embed_query"]


class _Library:
    """Stands in for fastembed, onnxruntime and loguru, and records how they are used."""

    def __init__(self) -> None:
        self.events: list[str] = []
        self.built_with: list[dict[str, Any]] = []
        self.load_error: Exception | None = None
        self.embed_error: Exception | None = None
        self.vectors: dict[str, list[Any]] = {"passage": [[1, 2]], "query": [[3, 4]]}

    def build(self, **kwargs: Any) -> _Library:
        self.events.append("build")
        self.built_with.append(kwargs)
        if self.load_error is not None:
            raise self.load_error
        return self

    def _generate(self, kind: str) -> Iterator[Any]:
        # A generator, like the real library: errors surface while iterating.
        if self.embed_error is not None:
            raise self.embed_error
        yield from self.vectors[kind]

    def passage_embed(self, texts: list[str]) -> Iterator[Any]:
        return self._generate("passage")

    def query_embed(self, texts: list[str]) -> Iterator[Any]:
        return self._generate("query")


@pytest.fixture
def library(monkeypatch: pytest.MonkeyPatch) -> _Library:
    fake = _Library()
    fastembed = ModuleType("fastembed")
    onnxruntime = ModuleType("onnxruntime")
    loguru = ModuleType("loguru")
    fastembed.__dict__["TextEmbedding"] = fake.build
    onnxruntime.__dict__["disable_telemetry_events"] = lambda: fake.events.append("telemetry off")
    loguru_logger = ModuleType("logger")
    loguru_logger.__dict__["disable"] = lambda name: fake.events.append(f"quiet {name}")
    loguru.__dict__["logger"] = loguru_logger
    for module in (fastembed, onnxruntime, loguru):
        monkeypatch.setitem(sys.modules, module.__name__, module)
    for name in ("HF_HUB_DISABLE_TELEMETRY", "HF_HUB_DISABLE_SYMLINKS_WARNING"):
        # setenv first so monkeypatch removes whatever the code sets.
        monkeypatch.setenv(name, "")
        monkeypatch.delenv(name)
    return fake


@pytest.mark.parametrize(("method", "expected"), [(METHODS[0], [1, 2]), (METHODS[1], [3, 4])])
def test_embed_returns_float_list(library: _Library, method: str, expected: list[float]) -> None:
    vector = getattr(FastEmbedClient(), method)("exam on Friday")

    assert vector == expected
    assert all(type(value) is float for value in vector)


def test_model_is_built_only_on_first_embed(library: _Library, tmp_path: Path) -> None:
    client = FastEmbedClient(model_name="stub-model", cache_dir=tmp_path)
    assert client.model_name == "stub-model"
    assert library.events == []

    client.embed_passage("first")
    client.embed_query("second")
    client.embed_passage("third")

    assert library.built_with == [{"model_name": "stub-model", "cache_dir": str(tmp_path)}]


def test_load_turns_off_telemetry_and_path_output_first(library: _Library) -> None:
    FastEmbedClient().embed_passage("hello")

    assert library.events == ["telemetry off", "quiet fastembed", "build"]
    assert os.environ["HF_HUB_DISABLE_TELEMETRY"] == "1"
    assert os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] == "1"
    assert logging.getLogger("huggingface_hub").level == logging.CRITICAL


def _assert_sanitized(error: EmbeddingError, log: str) -> None:
    assert error.__cause__ is None
    assert error.__context__ is None
    for secret in (SECRET_PATH, SECRET_TEXT):
        assert secret not in str(error)
        assert secret not in log
    assert "RuntimeError" in log


@pytest.mark.parametrize("method", METHODS)
def test_load_failure_is_sanitized(
    library: _Library, method: str, caplog: pytest.LogCaptureFixture
) -> None:
    library.load_error = RuntimeError(f"cannot open {SECRET_PATH} {SECRET_TEXT}")

    with pytest.raises(EmbeddingError, match="load") as exc_info:
        getattr(FastEmbedClient(), method)(SECRET_TEXT)

    _assert_sanitized(exc_info.value, caplog.text)


@pytest.mark.parametrize("method", METHODS)
def test_embed_failure_is_sanitized(
    library: _Library, method: str, caplog: pytest.LogCaptureFixture
) -> None:
    library.embed_error = RuntimeError(f"boom {SECRET_PATH} {SECRET_TEXT}")

    with pytest.raises(EmbeddingError) as exc_info:
        getattr(FastEmbedClient(), method)(SECRET_TEXT)

    _assert_sanitized(exc_info.value, caplog.text)


def test_no_vector_raises_embedding_error(library: _Library) -> None:
    library.vectors["passage"] = []

    with pytest.raises(EmbeddingError):
        FastEmbedClient().embed_passage("hello")


@pytest.mark.parametrize("client", [FakeEmbedder(), FastEmbedClient()])
def test_clients_satisfy_protocol(client: object) -> None:
    assert isinstance(client, EmbeddingClient)


@pytest.mark.live
def test_real_model_downloads_once_then_works_offline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    text = "torque depends on lever arm and force"
    passage = FastEmbedClient(cache_dir=tmp_path).embed_passage(text)

    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("network used with a cached model")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    query = FastEmbedClient(cache_dir=tmp_path).embed_query(text)

    assert len(passage) == 384
    assert query == pytest.approx(passage)
