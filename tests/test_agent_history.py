"""Tests for Agent history-turn capping."""

from __future__ import annotations

from datetime import date

import pytest

from study_buddy.agent import Agent
from study_buddy.models import LLMResponse, Message, ToolRequest, ToolSchema
from study_buddy.tools.registry import ToolFunction, ToolRegistry
from tests.fakes import FakeLLM, assert_history_valid


def _make_registry() -> ToolRegistry:
    registry = ToolRegistry()

    def echo(text: str) -> str:
        return f"echo:{text}"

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
    return registry


def _make_agent(
    llm: FakeLLM,
    *,
    max_history_turns: int = 10,
    profile: str | None = None,
) -> Agent:
    return Agent(
        llm,
        _make_registry(),
        system_prompt="You are a study buddy.",
        max_iterations=5,
        max_observation_chars=500,
        max_history_turns=max_history_turns,
        today=date(2026, 12, 28),
        profile=profile,
    )


def _user_contents(messages: list[Message]) -> list[str]:
    return [m.content for m in messages if m.role == "user"]


@pytest.mark.parametrize("bad_cap", [0, -1, -10])
def test_invalid_max_history_turns_raises(bad_cap: int) -> None:
    with pytest.raises(ValueError, match="max_history_turns"):
        _make_agent(FakeLLM([]), max_history_turns=bad_cap)


def test_under_at_and_over_cap() -> None:
    llm = FakeLLM([LLMResponse(text=f"reply {i}") for i in range(5)])
    agent = _make_agent(llm, max_history_turns=3)

    for i in range(5):
        agent.run(f"msg {i}")

    assert _user_contents(llm.calls[0].messages) == ["msg 0"]
    assert _user_contents(llm.calls[1].messages) == ["msg 0", "msg 1"]
    assert _user_contents(llm.calls[2].messages) == ["msg 0", "msg 1", "msg 2"]
    assert _user_contents(llm.calls[3].messages) == ["msg 1", "msg 2", "msg 3"]
    assert _user_contents(llm.calls[4].messages) == ["msg 2", "msg 3", "msg 4"]

    for call in llm.calls:
        assert_history_valid(call.messages)
    assert _user_contents(list(agent.history)) == [f"msg {i}" for i in range(5)]


def test_cap_of_one_sends_only_current_turn() -> None:
    llm = FakeLLM([LLMResponse(text="r1"), LLMResponse(text="r2")])
    agent = _make_agent(llm, max_history_turns=1)

    agent.run("first")
    agent.run("second")

    assert llm.calls[1].messages == (Message(role="user", content="second"),)
    for call in llm.calls:
        assert_history_valid(call.messages)
    assert _user_contents(list(agent.history)) == ["first", "second"]


def test_fifteen_messages_with_cap_of_ten_sends_last_ten() -> None:
    llm = FakeLLM([LLMResponse(text=f"r{i}") for i in range(15)])
    agent = _make_agent(llm, max_history_turns=10)

    for i in range(15):
        agent.run(f"u{i}")

    last_sent = llm.calls[-1].messages
    assert _user_contents(last_sent) == [f"u{i}" for i in range(5, 15)]
    for call in llm.calls:
        assert_history_valid(call.messages)
    assert _user_contents(list(agent.history)) == [f"u{i}" for i in range(15)]


def test_tool_calls_at_cut_kept_or_dropped_together() -> None:
    llm = FakeLLM(
        [
            # Turn 0 uses a tool call.
            LLMResponse(
                text="",
                tool_requests=(ToolRequest(id="c0", name="echo", arguments={"text": "a"}),),
            ),
            LLMResponse(text="done 0"),
            # Turn 1 uses a tool call.
            LLMResponse(
                text="",
                tool_requests=(ToolRequest(id="c1", name="echo", arguments={"text": "b"}),),
            ),
            LLMResponse(text="done 1"),
            # Turn 2 has no tool call.
            LLMResponse(text="done 2"),
        ]
    )
    agent = _make_agent(llm, max_history_turns=2)

    agent.run("t0")
    agent.run("t1")
    agent.run("t2")

    # On turn 2, turn 0 (including its tool call and result) is dropped completely,
    # while turn 1 (including its tool call and result) is kept completely.
    last_sent = llm.calls[-1].messages
    for call in llm.calls:
        assert_history_valid(call.messages)
    assert _user_contents(last_sent) == ["t1", "t2"]
    assert last_sent[1].tool_requests[0].id == "c1"
    assert last_sent[2].role == "tool"
    assert last_sent[2].tool_call_id == "c1"
    assert _user_contents(list(agent.history)) == ["t0", "t1", "t2"]
    assert len(agent.history) == 10
    assert_history_valid(agent.history)


def test_profile_attached_to_first_sent_user_message_only() -> None:
    profile = "Known facts:\n- Likes calculus"
    llm = FakeLLM([LLMResponse(text=f"r{i}") for i in range(3)])
    agent = _make_agent(llm, max_history_turns=2, profile=profile)

    agent.run("u0")
    agent.run("u1")
    agent.run("u2")

    last_sent = llm.calls[-1].messages
    for call in llm.calls:
        assert_history_valid(call.messages)
    assert last_sent[0].role == "user"
    assert last_sent[0].content == f"{profile}\n\nu1"
    assert last_sent[2].role == "user"
    assert last_sent[2].content == "u2"
    # Profile is never persisted in history.
    assert all(profile not in m.content for m in agent.history)


def test_follow_up_after_tool_call_is_trimmed_and_keeps_profile() -> None:
    request = ToolRequest(id="c1", name="echo", arguments={"text": "b"})
    llm = FakeLLM(
        [
            LLMResponse(text="r0"),
            LLMResponse(text="", tool_requests=(request,)),
            LLMResponse(text="done"),
        ]
    )
    agent = _make_agent(llm, max_history_turns=1, profile="PROFILE")

    agent.run("old")
    agent.run("new")

    assert llm.calls[2].messages == (
        Message(role="user", content="PROFILE\n\nnew"),
        Message(role="assistant", content="", tool_requests=(request,)),
        Message(role="tool", content="echo:b", tool_call_id="c1"),
    )
    for call in llm.calls:
        assert_history_valid(call.messages)
