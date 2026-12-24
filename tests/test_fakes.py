"""Tests for offline fakes and history validation helpers."""

from __future__ import annotations

import hashlib
import math
from pathlib import Path
from typing import Literal

import pytest

from study_buddy.models import Category, Message, ToolRequest, ToolSchema
from tests.conftest import OutsideFileGuard
from tests.fakes import (
    FakeEmbedder,
    FakeLLM,
    assert_history_valid,
    text_response,
    tool_call_response,
    tool_calls_response,
)

Role = Literal["user", "assistant", "tool"]


def _cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def test_fake_llm_script_order_and_recording() -> None:
    llm = FakeLLM(
        [
            tool_call_response("c1", "save_memory", {"text": "likes torque"}),
            text_response("Saved."),
        ]
    )
    messages = [Message(role="user", content="Remember I like torque")]
    tools = [
        ToolSchema(
            name="save_memory",
            description="Save a memory",
            parameters={"type": "object", "properties": {"text": {"type": "string"}}},
        )
    ]

    first = llm.send(messages, tools, system="sys")
    second = llm.send(messages, tools, system="sys")

    assert len(first.tool_requests) == 1
    assert first.tool_requests[0].id == "c1"
    assert second.text == "Saved."
    assert len(llm.calls) == 2

    # Mutating caller inputs after send() must not affect recorded calls.
    messages.append(Message(role="user", content="mutated"))
    tools[0].parameters["properties"]["extra"] = {"type": "string"}
    assert len(llm.calls[0].messages) == 1
    assert "extra" not in llm.calls[0].tools[0].parameters["properties"]


def test_fake_llm_records_nested_message_data_and_system() -> None:
    llm = FakeLLM([text_response("ok")])
    arguments = {"query": "a"}
    request = ToolRequest(id="c1", name="search_memory", arguments=arguments)
    history = [Message(role="assistant", content="", tool_requests=(request,))]

    llm.send(history, [], system="sys")
    arguments["query"] = "changed"

    assert llm.calls[0].messages[0].tool_requests[0].arguments == {"query": "a"}
    assert llm.calls[0].system == "sys"


def test_tool_call_response_keeps_thought_signature() -> None:
    response = tool_call_response("c1", "save_memory", {}, thought_signature="sig")
    assert response.tool_requests[0].thought_signature == "sig"


def test_fake_llm_builders_and_errors() -> None:
    multi = tool_calls_response(
        [
            ToolRequest(id="c1", name="search_memory", arguments={"query": "a"}),
            ToolRequest(id="c2", name="search_memory", arguments={"query": "b"}),
        ]
    )
    assert [r.id for r in multi.tool_requests] == ["c1", "c2"]

    llm = FakeLLM([RuntimeError("boom")])
    with pytest.raises(RuntimeError, match="boom"):
        llm.send([], [], system="")

    with pytest.raises(AssertionError, match="exhausted"):
        llm.send([], [], system="")


def test_fake_embedder_deterministic_and_similarity() -> None:
    embedder = FakeEmbedder()
    q = embedder.embed_query("torque rotational force physics")
    torque = embedder.embed_passage("torque depends on lever arm and force")
    bio = embedder.embed_passage("mitochondria cell respiration biology")

    assert _cosine(q, torque) > _cosine(q, bio)
    assert embedder.embed_passage("same words here") == embedder.embed_passage("here same words")
    zero = embedder.embed_query("   ")
    assert zero == [0.0] * embedder.dim
    assert math.isclose(math.sqrt(sum(v * v for v in q)), 1.0, rel_tol=1e-6)


def test_fake_embedder_bucket_is_stable_across_runs() -> None:
    bucket = int.from_bytes(hashlib.sha256(b"torque").digest()[:4], "big") % 64
    assert FakeEmbedder().embed_passage("torque")[bucket] == 1.0


def test_fake_embedder_handles_non_ascii_words() -> None:
    assert any(FakeEmbedder().embed_passage("物理"))


def test_assert_history_valid_accepts_good_history() -> None:
    history = [
        Message(role="user", content="hi"),
        Message(
            role="assistant",
            content="",
            tool_requests=(
                ToolRequest(id="c1", name="search_memory", arguments={}),
                ToolRequest(id="c2", name="save_memory", arguments={}),
            ),
        ),
        Message(role="tool", content="r1", tool_call_id="c1"),
        Message(role="tool", content="r2", tool_call_id="c2"),
        Message(role="assistant", content="done"),
    ]
    assert_history_valid(history)


def _asks(*ids: str, role: Role = "assistant") -> Message:
    requests = tuple(ToolRequest(id=i, name="search_memory", arguments={}) for i in ids)
    return Message(role=role, content="", tool_requests=requests)


def _result(call_id: str) -> Message:
    return Message(role="tool", content="r", tool_call_id=call_id)


@pytest.mark.parametrize(
    ("history", "match"),
    [
        pytest.param([_asks("c1")], "Missing.*c1", id="missing-result"),
        pytest.param([_asks("c1", "c2"), _result("c1")], "Missing.*c2", id="one-of-two"),
        pytest.param([_asks("c1"), _result("bad-id")], "Unexpected.*bad-id", id="wrong-id"),
        pytest.param(
            [_asks("c1", "c2"), _result("c2"), _result("c1")], "c2.*out of order", id="order"
        ),
        pytest.param([_result("orphan")], "orphan.*no matching", id="no-request"),
        pytest.param(
            [_asks("c1"), Message(role="user", content="x"), _result("c1")],
            "got 'user' message",
            id="interrupted",
        ),
        pytest.param([_asks("dup", "dup")], "Duplicate", id="duplicate-same-turn"),
        pytest.param(
            [_asks("dup"), _result("dup"), _asks("dup"), _result("dup")],
            "Duplicate",
            id="duplicate-later-turn",
        ),
        pytest.param(
            [_asks("c1", role="user"), _result("c1")],
            "must not carry tool requests",
            id="user-requests",
        ),
        pytest.param(
            [
                _asks("c1"),
                Message(
                    role="tool",
                    content="r",
                    tool_call_id="c1",
                    tool_requests=_asks("c9").tool_requests,
                ),
            ],
            "must not carry tool requests",
            id="tool-requests",
        ),
        pytest.param(
            [Message(role="assistant", content="done", tool_call_id="zzz")],
            "must not carry tool_call_id",
            id="assistant-call-id",
        ),
    ],
)
def test_assert_history_valid_rejects_broken_history(history: list[Message], match: str) -> None:
    with pytest.raises(AssertionError, match=match):
        assert_history_valid(history)


@pytest.mark.parametrize("name", ["outside.txt", "stray.txt"])
def test_outside_guard_detects_writes(
    tmp_path: Path, outside_file: OutsideFileGuard, name: str
) -> None:
    (tmp_path / name).write_text("changed", encoding="utf-8")
    with pytest.raises(AssertionError, match=name):
        outside_file.assert_unchanged()


def test_outside_file_unchanged_after_db_dir_write(
    db_path: Path,
    sample_facts: list[tuple[Category, str]],
    outside_file: OutsideFileGuard,
) -> None:
    assert sample_facts
    db_path.write_text("temporary db content", encoding="utf-8")
    outside_file.assert_unchanged()
