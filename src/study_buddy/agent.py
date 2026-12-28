"""Core agent loop for Study Buddy."""

from __future__ import annotations

import logging
import sys
from copy import deepcopy

from study_buddy.errors import LLMError, MaxIterationsError, ToolError
from study_buddy.llm import LLMClient
from study_buddy.logtext import safe_log_text
from study_buddy.models import Message
from study_buddy.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)

_TRUNCATION_TEMPLATE = "... [truncated, {dropped} more characters]"
_MIN_OBSERVATION_CHARS = len(_TRUNCATION_TEMPLATE.format(dropped=sys.maxsize))


class Agent:
    """Runs the tool-calling loop for a single user conversation."""

    def __init__(
        self,
        llm: LLMClient,
        registry: ToolRegistry,
        *,
        system_prompt: str,
        max_iterations: int,
        max_observation_chars: int,
        profile: str | None = None,
    ) -> None:
        if not system_prompt.strip():
            raise ValueError("system_prompt must not be empty.")
        if max_iterations < 1:
            raise ValueError("max_iterations must be at least 1.")
        if max_observation_chars < _MIN_OBSERVATION_CHARS:
            raise ValueError(f"max_observation_chars must be at least {_MIN_OBSERVATION_CHARS}.")

        self._llm = llm
        self._registry = registry
        self._system_prompt = system_prompt
        self._max_iterations = max_iterations
        self._max_observation_chars = max_observation_chars
        self._profile = profile
        self._history: list[Message] = []

    @property
    def history(self) -> tuple[Message, ...]:
        """Return a read-only snapshot of the conversation history."""
        # Tool arguments are mutable dicts, so copy to keep callers out of the replayed history.
        return tuple(deepcopy(self._history))

    def _truncate_observation(self, text: str, tool_name: str) -> str:
        """Cut an observation to ``max_observation_chars``, counting the marker inside the limit."""
        if len(text) <= self._max_observation_chars:
            return text

        kept = self._max_observation_chars
        while True:
            dropped = len(text) - kept
            marker = _TRUNCATION_TEMPLATE.format(dropped=dropped)
            new_kept = self._max_observation_chars - len(marker)
            if new_kept >= kept:
                break
            kept = new_kept

        logger.warning(
            "Truncated tool observation from %s (%d characters dropped).",
            safe_log_text(tool_name),
            dropped,
        )
        return f"{text[:kept]}{marker}"

    def _messages_for_request(self) -> list[Message]:
        """Build the message list to send, prepending the profile to the first user message."""
        if not self._profile or not self._history:
            return list(self._history)

        first = self._history[0]
        if first.role != "user":
            return list(self._history)

        # Keep the profile out of history and system prompt; attach it as labelled data on send.
        prefixed = Message(role="user", content=f"{self._profile}\n\n{first.content}")
        return [prefixed, *self._history[1:]]

    def run(self, user_input: str) -> str:
        """Process one user message through the LLM and tools, returning the final reply text."""
        if not user_input.strip():
            raise ValueError("user_input must not be blank.")

        self._registry.start_turn()
        history_len = len(self._history)
        self._history.append(Message(role="user", content=user_input))

        tools = self._registry.schemas()
        for _ in range(self._max_iterations):
            try:
                response = self._llm.send(self._messages_for_request(), tools, self._system_prompt)
            except LLMError:
                del self._history[history_len:]
                raise

            if not response.tool_requests:
                self._history.append(Message(role="assistant", content=response.text))
                return response.text

            tool_messages: list[Message] = []
            for request in response.tool_requests:
                try:
                    observation = self._registry.execute(request.name, request.arguments)
                except ToolError as exc:
                    observation = f"Error: {exc}"
                observation = self._truncate_observation(observation, request.name)
                tool_messages.append(
                    Message(role="tool", content=observation, tool_call_id=request.id)
                )

            # Append assistant tool request turn and results together so an interrupted tool
            # never leaves a half turn in history.
            self._history.append(
                Message(
                    role="assistant",
                    content=response.text,
                    tool_requests=response.tool_requests,
                )
            )
            self._history.extend(tool_messages)

        raise MaxIterationsError(self._max_iterations)
