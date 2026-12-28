"""Tests for bounded tool observations in Agent."""

from __future__ import annotations

import logging
import re
from datetime import date

import pytest

from study_buddy.agent import _MIN_OBSERVATION_CHARS, Agent
from study_buddy.errors import ToolError
from study_buddy.models import LLMResponse, ToolRequest, ToolSchema
from study_buddy.tools.registry import ToolFunction, ToolRegistry
from tests.fakes import FakeLLM, assert_history_valid

_MARKER_RE = re.compile(r"\.\.\. \[truncated, (\d+) more characters\]$")


def _make_registry(result: str, *, raise_error: bool = False) -> ToolRegistry:
    registry = ToolRegistry()

    def big_tool() -> str:
        if raise_error:
            raise ToolError(result)
        return result

    registry.register(
        ToolFunction(
            schema=ToolSchema(
                name="big_tool",
                description="Return a string or raise ToolError.",
                parameters={
                    "type": "object",
                    "properties": {},
                    "required": [],
                    "additionalProperties": False,
                },
            ),
            handler=big_tool,
        )
    )
    return registry


def _run_once(
    result: str,
    *,
    limit: int = 100,
    raise_error: bool = False,
) -> tuple[Agent, FakeLLM]:
    llm = FakeLLM(
        [
            LLMResponse(
                text="",
                tool_requests=(ToolRequest(id="c1", name="big_tool", arguments={}),),
            ),
            LLMResponse(text="Done."),
        ]
    )
    agent = Agent(
        llm,
        _make_registry(result, raise_error=raise_error),
        system_prompt="You are a study buddy.",
        max_iterations=5,
        max_observation_chars=limit,
        max_history_turns=10,
        today=date(2026, 12, 28),
    )
    agent.run("Go")
    assert_history_valid(agent.history)
    return agent, llm


def test_under_and_exact_limit_unchanged_without_warning(
    caplog: pytest.LogCaptureFixture,
) -> None:
    limit = 100
    for text in ("short", "x" * limit):
        caplog.clear()
        with caplog.at_level(logging.WARNING):
            agent, llm = _run_once(text, limit=limit)
        tool_msg = agent.history[2]
        assert tool_msg.role == "tool"
        assert tool_msg.content == text
        assert llm.calls[1].messages[2].content == text
        assert caplog.records == []


def test_one_over_limit_is_truncated_with_exact_count() -> None:
    limit = 100
    text = "a" * (limit + 1)
    agent, llm = _run_once(text, limit=limit)
    content = agent.history[2].content
    assert len(content) == limit
    match = _MARKER_RE.search(content)
    assert match is not None
    dropped = int(match.group(1))
    kept_len = len(content) - len(match.group(0))
    assert kept_len + dropped == len(text)
    assert content.startswith(text[:kept_len])
    assert llm.calls[1].messages[2].content == content


def test_very_long_result_adjusts_for_digit_count() -> None:
    limit = 100
    # The count grows from 5 to 6 digits while the marker is being sized.
    text = "b" * 100_070
    agent, llm = _run_once(text, limit=limit)
    content = agent.history[2].content
    assert len(content) == limit
    match = _MARKER_RE.search(content)
    assert match is not None
    dropped = int(match.group(1))
    kept_len = len(content) - len(match.group(0))
    assert kept_len + dropped == len(text)
    assert content.startswith(text[:kept_len])
    assert llm.calls[1].messages[2].content == content


def test_line_breaks_survive_in_kept_part() -> None:
    limit = 100
    text = "line1\nline2\n" + ("c" * 200)
    agent, _ = _run_once(text, limit=limit)
    content = agent.history[2].content
    assert content.startswith("line1\nline2\n")


def test_long_error_observation_is_truncated() -> None:
    limit = 100
    err_text = "e" * 200
    agent, llm = _run_once(err_text, limit=limit, raise_error=True)
    content = agent.history[2].content
    assert content.startswith("Error: ")
    assert len(content) == limit
    match = _MARKER_RE.search(content)
    assert match is not None
    dropped = int(match.group(1))
    kept_len = len(content) - len(match.group(0))
    full_error = f"Error: {err_text}"
    assert kept_len + dropped == len(full_error)
    assert llm.calls[1].messages[2].content == content


def test_warning_logs_tool_name_and_count_without_text(
    caplog: pytest.LogCaptureFixture,
) -> None:
    secret = "UNIQUE_SECRET_MARKER_" * 10
    with caplog.at_level(logging.WARNING):
        agent, _ = _run_once(secret, limit=100)
    content = agent.history[2].content
    match = _MARKER_RE.search(content)
    assert match is not None
    dropped = match.group(1)
    assert len(caplog.records) == 1
    record = caplog.records[0]
    assert record.levelno == logging.WARNING
    # Compare the whole message so that even a short preview of the result fails.
    assert record.getMessage() == (
        f"observation_truncated name=big_tool error=Truncation dropped_chars={dropped}"
    )


def test_min_observation_chars_boundary() -> None:
    with pytest.raises(ValueError):
        Agent(
            FakeLLM([]),
            _make_registry("ok"),
            system_prompt="You are a study buddy.",
            max_iterations=1,
            max_observation_chars=_MIN_OBSERVATION_CHARS - 1,
            max_history_turns=10,
            today=date(2026, 12, 28),
        )

    agent, _ = _run_once("z" * (_MIN_OBSERVATION_CHARS + 5), limit=_MIN_OBSERVATION_CHARS)
    content = agent.history[2].content
    assert len(content) == _MIN_OBSERVATION_CHARS
    assert _MARKER_RE.search(content) is not None
