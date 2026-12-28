"""Shared immutable data models for Study Buddy."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from enum import Enum
from typing import Any, Literal


class Category(str, Enum):
    """Supported long-term memory categories."""

    GOAL = "goal"
    EXAM_DATE = "exam_date"
    WEAK_SPOT = "weak_spot"
    SUBJECT = "subject"
    PREFERENCE = "preference"


@dataclass(frozen=True)
class Memory:
    """A single stored memory fact without its embedding vector."""

    id: int
    text: str
    category: Category
    created_at: datetime
    superseded_by: int | None = None
    event_date: date | None = None


@dataclass(frozen=True)
class ToolRequest:
    """A tool call requested by the model."""

    id: str
    name: str
    arguments: dict[str, Any] | str
    thought_signature: str | None = None


@dataclass(frozen=True)
class Message:
    """A single conversation message sent to or returned from the model."""

    role: Literal["user", "assistant", "tool"]
    content: str
    tool_requests: tuple[ToolRequest, ...] = ()
    tool_call_id: str | None = None


@dataclass(frozen=True)
class ToolResult:
    """The result returned by executing a tool call."""

    tool_call_id: str
    content: str


@dataclass(frozen=True)
class ToolSchema:
    """Schema describing a tool exposed to the model."""

    name: str
    description: str
    parameters: dict[str, Any]


@dataclass(frozen=True)
class LLMResponse:
    """Normalized response from a single LLM call."""

    text: str
    tool_requests: tuple[ToolRequest, ...] = ()
