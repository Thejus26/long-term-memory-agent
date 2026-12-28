"""Tests for shared immutable data models."""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from datetime import datetime, timezone

import pytest

from study_buddy.models import (
    Category,
    LLMResponse,
    Memory,
    Message,
    ToolRequest,
    ToolResult,
    ToolSchema,
)


def test_category_values_and_unknown_raises() -> None:
    assert Category("goal") is Category.GOAL
    assert Category("exam_date") is Category.EXAM_DATE
    assert Category("weak_spot") is Category.WEAK_SPOT
    assert Category("subject") is Category.SUBJECT
    assert Category("preference") is Category.PREFERENCE
    with pytest.raises(ValueError):
        Category("unknown")


def test_memory_construction_equality_and_frozen() -> None:
    created = datetime(2026, 12, 24, 12, 0, tzinfo=timezone.utc)
    m1 = Memory(id=1, text="Studying physics", category=Category.SUBJECT, created_at=created)
    m2 = Memory(
        id=1,
        text="Studying physics",
        category=Category.SUBJECT,
        created_at=created,
        superseded_by=None,
    )
    assert m1 == m2
    assert m1.superseded_by is None
    assert m1.event_date is None
    with pytest.raises(FrozenInstanceError):
        m1.text = "Changed"  # type: ignore[misc]


def test_tool_request_and_raw_string_arguments() -> None:
    req = ToolRequest(id="c1", name="save_memory", arguments="{not json", thought_signature="sig")
    assert req.arguments == "{not json"
    assert req.thought_signature == "sig"
    with pytest.raises(FrozenInstanceError):
        req.name = "other"  # type: ignore[misc]


def test_message_tool_result_schema_and_response() -> None:
    req = ToolRequest(id="c1", name="search_memory", arguments={"query": "torque"})
    msg = Message(role="assistant", content="", tool_requests=(req,))
    assert msg.tool_requests == (req,)
    assert msg.tool_call_id is None

    res = ToolResult(tool_call_id="c1", content="found")
    assert res.tool_call_id == "c1"

    schema = ToolSchema(
        name="search_memory",
        description="Search stored memories",
        parameters={"type": "object", "properties": {"query": {"type": "string"}}},
    )
    assert schema.name == "search_memory"

    with pytest.raises(FrozenInstanceError):
        msg.content = "Nope"  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        res.content = "Nope"  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        schema.name = "Nope"  # type: ignore[misc]

    resp = LLMResponse(text="Done.")
    assert resp.tool_requests == ()
    with pytest.raises(FrozenInstanceError):
        resp.text = "Nope"  # type: ignore[misc]
