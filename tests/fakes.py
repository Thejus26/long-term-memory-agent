"""Offline fakes and assertion helpers for Study Buddy tests."""

from __future__ import annotations

import copy
import hashlib
import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from study_buddy.models import LLMResponse, Message, ToolRequest, ToolSchema

_TOKEN_RE = re.compile(r"[^\W_]+")


@dataclass(frozen=True)
class RecordedCall:
    """Deep-copied snapshot of a single call to FakeLLM.send."""

    messages: tuple[Message, ...]
    tools: tuple[ToolSchema, ...]
    system: str


def text_response(text: str) -> LLMResponse:
    """Build a final-answer LLMResponse with no tool requests."""
    return LLMResponse(text=text, tool_requests=())


def tool_call_response(
    call_id: str,
    name: str,
    arguments: dict[str, Any] | str,
    *,
    thought_signature: str | None = None,
    text: str = "",
) -> LLMResponse:
    """Build an LLMResponse requesting a single tool call."""
    req = ToolRequest(
        id=call_id,
        name=name,
        arguments=arguments,
        thought_signature=thought_signature,
    )
    return LLMResponse(text=text, tool_requests=(req,))


def tool_calls_response(
    requests: Sequence[ToolRequest],
    *,
    text: str = "",
) -> LLMResponse:
    """Build an LLMResponse requesting multiple tool calls in one turn."""
    return LLMResponse(text=text, tool_requests=tuple(requests))


class FakeLLM:
    """Scripted offline LLM double that records deep-copied calls."""

    def __init__(self, responses: Sequence[LLMResponse | BaseException]) -> None:
        self._responses: list[LLMResponse | BaseException] = list(responses)
        self._index: int = 0
        self.calls: list[RecordedCall] = []

    def send(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSchema],
        system: str,
    ) -> LLMResponse:
        """Record the call, then return or raise the next scripted entry."""
        # Deep-copy so mutating caller lists or nested dicts does not alter recorded history.
        self.calls.append(
            RecordedCall(
                messages=tuple(copy.deepcopy(m) for m in messages),
                tools=tuple(copy.deepcopy(t) for t in tools),
                system=system,
            )
        )
        if self._index >= len(self._responses):
            raise AssertionError(
                f"FakeLLM script exhausted after {len(self._responses)} response(s)."
            )
        entry = self._responses[self._index]
        self._index += 1
        if isinstance(entry, BaseException):
            raise entry
        return copy.deepcopy(entry)


class FakeEmbedder:
    """Deterministic bag-of-words hashed embedder using hashlib (never hash())."""

    def __init__(self, dim: int = 64, model_name: str = "fake-embedder") -> None:
        if dim <= 0:
            raise ValueError("dim must be positive")
        self.dim = dim
        self._model_name = model_name

    @property
    def model_name(self) -> str:
        """Return the configured fake model name."""
        return self._model_name

    def _embed(self, text: str) -> list[float]:
        """Return a unit-length bag-of-words vector, or all zeros for text with no words."""
        tokens = _TOKEN_RE.findall(text.casefold())
        if not tokens:
            return [0.0] * self.dim
        vec = [0.0] * self.dim
        for token in tokens:
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            bucket = int.from_bytes(digest[:4], "big") % self.dim
            vec[bucket] += 1.0
        norm = math.sqrt(sum(v * v for v in vec))
        if norm == 0.0:
            return vec
        return [v / norm for v in vec]

    def embed_passage(self, text: str) -> list[float]:
        """Embed a passage deterministically."""
        return self._embed(text)

    def embed_query(self, text: str) -> list[float]:
        """Embed a query deterministically."""
        return self._embed(text)


def assert_history_valid(messages: Sequence[Message]) -> None:
    """Validate assistant tool_requests / tool result pairing in a message history."""
    seen_ids: set[str] = set()
    pending_ids: list[str] = []

    for msg in messages:
        if msg.tool_requests and msg.role != "assistant":
            raise AssertionError(f"{msg.role!r} message must not carry tool requests.")
        if msg.tool_call_id is not None and msg.role != "tool":
            raise AssertionError(f"{msg.role!r} message must not carry tool_call_id.")

        if pending_ids:
            if msg.role != "tool":
                raise AssertionError(
                    f"Expected tool result for {pending_ids[0]!r}, "
                    f"got {msg.role!r} message before results completed."
                )
            if msg.tool_call_id is None:
                raise AssertionError(
                    f"Tool result is missing tool_call_id while expecting {pending_ids[0]!r}."
                )
            expected = pending_ids[0]
            if msg.tool_call_id != expected:
                if msg.tool_call_id in pending_ids:
                    raise AssertionError(
                        f"Tool result {msg.tool_call_id!r} out of order; expected {expected!r}."
                    )
                raise AssertionError(
                    f"Unexpected tool result id {msg.tool_call_id!r}; expected {expected!r}."
                )
            pending_ids.pop(0)
            continue

        if msg.role == "tool":
            raise AssertionError(
                f"Tool result for {msg.tool_call_id!r} has no matching preceding tool request."
            )

        if msg.tool_requests:
            for req in msg.tool_requests:
                if req.id in seen_ids:
                    raise AssertionError(f"Duplicate tool call id {req.id!r}.")
                seen_ids.add(req.id)
                pending_ids.append(req.id)

    if pending_ids:
        raise AssertionError(f"Missing tool result(s) for id(s): {', '.join(pending_ids)}.")
