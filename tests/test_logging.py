"""Tests for structured key=value logging across the agent loop and memory tools."""

from __future__ import annotations

import logging
import re
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest

from study_buddy.agent import Agent
from study_buddy.errors import EmbeddingError, LLMError, MaxIterationsError, ToolError
from study_buddy.models import Category, LLMResponse, ToolSchema
from study_buddy.store import MemoryStore
from study_buddy.tools.registry import ToolFunction, ToolRegistry
from study_buddy.tools.save_memory import make_save_memory
from study_buddy.tools.search_memory import make_search_memory
from tests.fakes import FakeEmbedder, FakeLLM, text_response, tool_call_response

# Each private value starts with a short marker, so that logging even a slice of it fails.
_MARKERS = ("zqFACT", "zqNEW", "zqQUERY", "zqUSER", "zqREPLY", "zqSYSTEM", "zqRESULT", "zqERROR")
_FAKE_KEY = "sk-zqKEY1234567890abcdef1234567890"
_FACT = "zqFACT I struggle with eigenvalues"
_NEW_FACT = "zqNEW I now feel confident with eigenvalues"
_QUERY = "zqQUERY eigenvalues"
_USER = "zqUSER please remember this"
_REPLY = "zqREPLY done"


@pytest.fixture(autouse=True)
def _capture_debug(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)


@pytest.fixture
def store(tmp_path: Path) -> Iterator[MemoryStore]:
    memory_store = MemoryStore(tmp_path / "mem.db", FakeEmbedder())
    yield memory_store
    memory_store.close()


def _agent(
    llm: FakeLLM,
    store: MemoryStore,
    *extra_tools: ToolFunction,
    max_iterations: int = 5,
    max_observation_chars: int = 200,
) -> Agent:
    registry = ToolRegistry()
    registry.register(make_save_memory(store, max_chars=200, max_saves=5))
    registry.register(make_search_memory(store, top_k=5, max_chars=200))
    for tool in extra_tools:
        registry.register(tool)
    return Agent(
        llm,
        registry,
        system_prompt="zqSYSTEM you are a study buddy.",
        max_iterations=max_iterations,
        max_observation_chars=max_observation_chars,
        max_history_turns=10,
        today=date(2026, 12, 28),
    )


def _call(name: str, arguments: dict[str, object]) -> LLMResponse:
    return tool_call_response("zqCALLID", name, arguments)


def _run(store: MemoryStore, name: str, arguments: dict[str, object], *tools: ToolFunction) -> None:
    llm = FakeLLM([_call(name, arguments), text_response(_REPLY)])
    _agent(llm, store, *tools).run(_USER)


def _tool(name: str, result: str = "", error: str = "") -> ToolFunction:
    def handler() -> str:
        if error:
            raise ToolError(error)
        return result

    parameters = {"type": "object", "properties": {}, "additionalProperties": False}
    schema = ToolSchema(name=name, description="Test tool.", parameters=parameters)
    return ToolFunction(schema=schema, handler=handler)


def _lines(caplog: pytest.LogCaptureFixture, level: int) -> list[str]:
    return [record.getMessage() for record in caplog.records if record.levelno == level]


def _has_line(caplog: pytest.LogCaptureFixture, level: int, pattern: str) -> bool:
    return any(re.fullmatch(pattern, line) for line in _lines(caplog, level))


def _assert_private(caplog: pytest.LogCaptureFixture, tmp_path: Path) -> None:
    # A traceback or stack is not part of getMessage(), so forbid both and check the full text.
    assert all(not r.exc_info and not r.stack_info for r in caplog.records)
    rendered = "\n".join([caplog.text, *(r.getMessage() for r in caplog.records)])
    # %r doubles Windows backslashes, so check the escaped path too.
    paths = (str(tmp_path), repr(str(tmp_path))[1:-1])
    for private in (*_MARKERS, "zqKEY", "zqCALLID", *paths):
        assert private not in rendered


def test_save_and_replace_log_ids(
    store: MemoryStore, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    _run(store, "save_memory", {"text": _FACT, "category": "weak_spot"})

    assert "step=1 requested_tools=save_memory" in _lines(caplog, logging.INFO)
    assert "step=2 requested_tools=none" in _lines(caplog, logging.INFO)
    assert "memory_saved id=1" in _lines(caplog, logging.INFO)
    assert _has_line(
        caplog,
        logging.INFO,
        r"tool_call name=save_memory duration_ms=\d+ ok=true result_chars=\d+",
    )

    _run(store, "save_memory", {"text": _NEW_FACT, "category": "subject", "replaces_id": 1})

    assert "memory_saved id=2 replaced=1" in _lines(caplog, logging.INFO)
    _assert_private(caplog, tmp_path)


def test_refused_key_logs_only_the_kind(
    store: MemoryStore, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    _run(store, "save_memory", {"text": f"{_FAKE_KEY} is my key", "category": "goal"})

    assert "save_refused reason=api_key" in _lines(caplog, logging.WARNING)
    _assert_private(caplog, tmp_path)


def test_search_logs_ids_and_warns_when_empty(
    store: MemoryStore, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    _run(store, "search_memory", {"query": _QUERY})

    assert "memory_search ids=none count=0" in _lines(caplog, logging.WARNING)

    store.save(_FACT, Category.WEAK_SPOT)
    _run(store, "search_memory", {"query": _QUERY})

    assert "memory_search ids=1 count=1" in _lines(caplog, logging.INFO)
    _assert_private(caplog, tmp_path)


def test_invalid_arguments_log_the_error_type_only(
    store: MemoryStore, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    # An exam_date without event_date is rejected after the schema check.
    _run(store, "save_memory", {"text": _FACT, "category": "exam_date"})

    assert _has_line(
        caplog,
        logging.WARNING,
        r"tool_call name=save_memory duration_ms=\d+ ok=false "
        r"error=InvalidArgumentsError result_chars=\d+",
    )
    _assert_private(caplog, tmp_path)


def test_storage_failure_logs_the_error_type_only(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    class FailingEmbedder(FakeEmbedder):
        def embed_passage(self, text: str) -> list[float]:
            raise EmbeddingError(f"zqERROR {text} {tmp_path}")

    store = MemoryStore(tmp_path / "mem.db", FailingEmbedder())
    try:
        _run(store, "save_memory", {"text": _FACT, "category": "weak_spot"})
    finally:
        store.close()

    assert _has_line(
        caplog,
        logging.WARNING,
        r"tool_call name=save_memory duration_ms=\d+ ok=false "
        r"error=ToolExecutionError result_chars=\d+",
    )
    _assert_private(caplog, tmp_path)


def test_tool_error_text_is_not_logged(
    store: MemoryStore, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    _run(store, "failing_tool", {}, _tool("failing_tool", error="zqERROR detail"))

    assert _has_line(
        caplog,
        logging.WARNING,
        r"tool_call name=failing_tool duration_ms=\d+ ok=false error=ToolError result_chars=\d+",
    )
    _assert_private(caplog, tmp_path)


def test_api_error_is_logged_as_error(
    store: MemoryStore, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    agent = _agent(FakeLLM([LLMError("zqERROR detail")]), store)

    with pytest.raises(LLMError):
        agent.run(_USER)

    assert "error=LLMError" in _lines(caplog, logging.ERROR)
    _assert_private(caplog, tmp_path)


def test_iteration_bound_is_logged_as_warning(
    store: MemoryStore, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    llm = FakeLLM([_call("search_memory", {"query": _QUERY})])

    with pytest.raises(MaxIterationsError):
        _agent(llm, store, max_iterations=1).run(_USER)

    assert "error=MaxIterationsError iterations=1" in _lines(caplog, logging.WARNING)
    _assert_private(caplog, tmp_path)


def test_truncation_is_logged_without_the_result(
    store: MemoryStore, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    _run(store, "big_tool", {}, _tool("big_tool", result="zqRESULT " * 50))

    assert _has_line(
        caplog,
        logging.WARNING,
        r"observation_truncated name=big_tool error=Truncation dropped_chars=\d+",
    )
    _assert_private(caplog, tmp_path)


@pytest.mark.parametrize(
    "name",
    [
        "bad\nname forged=true",
        "bad\u2028name",
        "save_memory ",
        "save_\u200bmemory",
        "none",
        "",
        "x" * 300,
        _FAKE_KEY,
        _FACT,
    ],
    ids=["newline", "u2028", "padded", "zero_width", "none", "empty", "long", "key", "fact"],
)
def test_unregistered_tool_name_is_logged_as_unknown(
    name: str, store: MemoryStore, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    _run(store, name, {})

    assert "step=1 requested_tools=unknown" in _lines(caplog, logging.INFO)
    assert _has_line(
        caplog,
        logging.WARNING,
        r"tool_call name=unknown duration_ms=\d+ ok=false "
        r"error=UnknownToolError result_chars=\d+",
    )
    assert all(len(record.getMessage().splitlines()) == 1 for record in caplog.records)
    _assert_private(caplog, tmp_path)
