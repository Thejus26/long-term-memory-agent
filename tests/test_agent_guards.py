"""Tests for Agent loop guards and error handling."""

from __future__ import annotations

from datetime import date

import pytest

from study_buddy.agent import Agent
from study_buddy.errors import (
    APIError,
    ConfigError,
    LLMError,
    LLMTimeoutError,
    MaxIterationsError,
    RateLimitError,
)
from study_buddy.models import LLMResponse, ToolRequest, ToolSchema
from study_buddy.tools.registry import ToolFunction, ToolRegistry
from tests.fakes import FakeLLM, assert_history_valid


def _make_registry(*, fail_echo: bool = False) -> tuple[ToolRegistry, list[str]]:
    registry = ToolRegistry()
    calls: list[str] = []

    def echo(text: str) -> str:
        calls.append(f"echo:{text}")
        if fail_echo:
            raise RuntimeError(r"C:\private\memory.db is locked")
        return f"echo:{text}"

    def search_memory(query: str) -> str:
        calls.append(f"search:{query}")
        return f"[1] note (saved 2026-05-01): {query}"

    registry.register(
        ToolFunction(
            schema=ToolSchema(
                name="echo",
                description="Echo text.",
                parameters={
                    "type": "object",
                    "properties": {"text": {"type": "string"}},
                    "required": ["text"],
                    "additionalProperties": False,
                },
            ),
            handler=echo,
        )
    )
    registry.register(
        ToolFunction(
            schema=ToolSchema(
                name="search_memory",
                description="Search memory.",
                parameters={
                    "type": "object",
                    "properties": {"query": {"type": "string"}},
                    "required": ["query"],
                    "additionalProperties": False,
                },
            ),
            handler=search_memory,
        )
    )
    return registry, calls


def _make_agent(
    llm: FakeLLM,
    registry: ToolRegistry,
    *,
    max_iterations: int = 10,
    profile: str | None = None,
) -> Agent:
    return Agent(
        llm,
        registry,
        system_prompt="You are a study buddy.",
        max_iterations=max_iterations,
        max_observation_chars=1000,
        max_history_turns=10,
        today=date(2026, 12, 28),
        profile=profile,
    )


def test_loop_stops_after_max_iterations_and_keeps_history() -> None:
    responses = [
        LLMResponse(
            text="",
            tool_requests=(
                ToolRequest(id=f"c{i}", name="search_memory", arguments={"query": f"q{i}"}),
            ),
        )
        for i in range(12)
    ]
    llm = FakeLLM(responses)
    registry, calls = _make_registry()
    agent = _make_agent(llm, registry, max_iterations=10)

    with pytest.raises(MaxIterationsError) as exc_info:
        agent.run("find everything")

    assert exc_info.value.iterations == 10
    assert len(llm.calls) == 10
    assert len(calls) == 10
    assert_history_valid(agent.history)
    # 1 user + 10 * (assistant tool request + tool result)
    assert len(agent.history) == 21
    assert agent.history[-1].role == "tool"
    assert agent.history[-1].tool_call_id == "c9"


def test_limit_of_one_makes_one_call_runs_tools_then_raises() -> None:
    llm = FakeLLM(
        [
            LLMResponse(
                text="",
                tool_requests=(
                    ToolRequest(id="c1", name="search_memory", arguments={"query": "math"}),
                ),
            ),
        ]
    )
    registry, calls = _make_registry()
    agent = _make_agent(llm, registry, max_iterations=1)

    with pytest.raises(MaxIterationsError) as exc_info:
        agent.run("check math")

    assert exc_info.value.iterations == 1
    assert len(llm.calls) == 1
    assert calls == ["search:math"]
    assert_history_valid(agent.history)
    assert len(agent.history) == 3


def test_failed_calls_count_toward_the_bound() -> None:
    llm = FakeLLM(
        [
            LLMResponse(
                text="",
                tool_requests=(ToolRequest(id=f"c{i}", name="echo", arguments={"text": "x"}),),
            )
            for i in range(3)
        ]
    )
    registry, calls = _make_registry(fail_echo=True)
    agent = _make_agent(llm, registry, max_iterations=2)

    with pytest.raises(MaxIterationsError):
        agent.run("go")

    assert len(llm.calls) == 2
    assert calls == ["echo:x", "echo:x"]
    assert_history_valid(agent.history)


def test_tool_exception_returns_error_observation_and_continues_reply() -> None:
    llm = FakeLLM(
        [
            LLMResponse(
                text="",
                tool_requests=(
                    ToolRequest(id="c1", name="echo", arguments={"text": "bad"}),
                    ToolRequest(id="c2", name="search_memory", arguments={"query": "ok"}),
                ),
            ),
            LLMResponse(text="Handled the error."),
        ]
    )
    registry, calls = _make_registry(fail_echo=True)
    agent = _make_agent(llm, registry)

    reply = agent.run("run both")

    assert reply == "Handled the error."
    assert calls == ["echo:bad", "search:ok"]
    assert_history_valid(agent.history)
    assert agent.history[2].role == "tool"
    assert agent.history[2].content == "Error: Tool execution failed."
    assert agent.history[3].role == "tool"
    assert agent.history[3].content == "[1] note (saved 2026-05-01): ok"


@pytest.mark.parametrize(
    ("request_item", "expected"),
    [
        (
            ToolRequest(id="c1", name="no_such_tool", arguments={}),
            "Error: Unknown tool: no_such_tool",
        ),
        (
            ToolRequest(id="c1", name="echo", arguments="{not json"),
            "Error: Invalid arguments: expected a JSON object.",
        ),
        (
            ToolRequest(id="c1", name="echo", arguments={"wrong": 123}),
            "Error: Invalid arguments: missing required field 'text' (rule: required).",
        ),
    ],
    ids=["unknown_tool", "malformed_raw_string", "schema_invalid"],
)
def test_registry_errors_become_error_observations(
    request_item: ToolRequest, expected: str
) -> None:
    llm = FakeLLM(
        [
            LLMResponse(text="", tool_requests=(request_item,)),
            LLMResponse(text="Recovered."),
        ]
    )
    registry, calls = _make_registry()
    agent = _make_agent(llm, registry)

    reply = agent.run("try tool")

    assert reply == "Recovered."
    assert calls == []
    assert_history_valid(agent.history)
    assert agent.history[2].role == "tool"
    assert agent.history[2].content == expected


def test_failed_tool_call_is_executed_once_only() -> None:
    llm = FakeLLM(
        [
            LLMResponse(
                text="",
                tool_requests=(ToolRequest(id="c1", name="echo", arguments={"text": "once"}),),
            ),
            LLMResponse(text="Done."),
        ]
    )
    registry, calls = _make_registry(fail_echo=True)
    agent = _make_agent(llm, registry)

    agent.run("try once")

    assert calls == ["echo:once"]
    assert_history_valid(agent.history)


def test_llm_error_on_first_call_leaves_history_empty() -> None:
    err = APIError("provider down")
    llm = FakeLLM([err])
    registry, _ = _make_registry()
    agent = _make_agent(llm, registry)

    with pytest.raises(APIError) as exc_info:
        agent.run("hello")

    assert exc_info.value is err
    assert agent.history == ()
    assert_history_valid(agent.history)


@pytest.mark.parametrize("error_type", [APIError, RateLimitError, LLMTimeoutError])
def test_llm_error_on_later_call_rolls_back_turn_and_does_not_rerun_tool(
    error_type: type[LLMError],
) -> None:
    err = error_type("provider failure")
    llm = FakeLLM(
        [
            LLMResponse(text="Hi there!"),
            LLMResponse(
                text="",
                tool_requests=(ToolRequest(id="c1", name="echo", arguments={"text": "hi"}),),
            ),
            err,
        ]
    )
    registry, calls = _make_registry()
    agent = _make_agent(llm, registry)

    assert agent.run("first") == "Hi there!"
    history_before = agent.history

    with pytest.raises(error_type) as exc_info:
        agent.run("second")

    assert exc_info.value is err
    assert agent.history == history_before
    assert calls == ["echo:hi"]
    assert_history_valid(agent.history)


def test_after_rolled_back_first_message_next_request_still_carries_profile() -> None:
    llm = FakeLLM([APIError("temporary"), LLMResponse(text="Hello!")])
    registry, _ = _make_registry()
    agent = _make_agent(llm, registry, profile="Profile: likes math")

    with pytest.raises(APIError):
        agent.run("first attempt")

    assert agent.run("second attempt") == "Hello!"
    assert_history_valid(agent.history)
    sent_messages = llm.calls[1].messages
    assert sent_messages[0].content.startswith("Profile: likes math")
    assert agent.history[0].content == "second attempt"


def test_config_error_propagates_unchanged() -> None:
    err = ConfigError("missing api key")
    llm = FakeLLM([err])
    registry, _ = _make_registry()
    agent = _make_agent(llm, registry)

    with pytest.raises(ConfigError) as exc_info:
        agent.run("hello")

    assert exc_info.value is err
    assert_history_valid(agent.history)
