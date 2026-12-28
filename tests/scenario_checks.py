"""Scenario expectations, checked the same way by offline replay and live runs.

Every check returns a list of failure messages; an empty list means it passed.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from study_buddy.models import Memory, Message
from study_buddy.store import MemoryStore
from tests.fakes import RecordedCall
from tests.scenario_data import ExpectedCall, Scenario

Exchange = tuple[str, dict[str, Any], str]


def matches_terms(text: str, key_terms: tuple[str, ...]) -> bool:
    """Return True when every key term appears in text, ignoring case."""
    lowered = text.lower()
    return all(term.lower() in lowered for term in key_terms)


def parse_arguments(arguments: dict[str, Any] | str) -> dict[str, Any]:
    """Return tool arguments as a dict; malformed model output gives an empty one."""
    if isinstance(arguments, dict):
        return arguments
    try:
        parsed = json.loads(arguments)
    except (ValueError, RecursionError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def find_memory_id(
    store: MemoryStore, key_terms: tuple[str, ...], event_date: str | None = None
) -> int | None:
    """Return the ID of the single active memory that matches, else None."""
    matches = [
        m
        for m in store.active()
        if matches_terms(m.text, key_terms)
        and (event_date is None or str(m.event_date) == event_date)
    ]
    return matches[0].id if len(matches) == 1 else None


def tool_exchanges(messages: Sequence[Message]) -> list[Exchange]:
    """Return (name, arguments, result) for each answered tool request, in order."""
    requests: dict[str, tuple[str, dict[str, Any]]] = {}
    results: dict[str, str] = {}
    for msg in messages:
        for req in msg.tool_requests:
            requests[req.id] = (req.name, parse_arguments(req.arguments))
        if msg.role == "tool" and msg.tool_call_id is not None:
            results[msg.tool_call_id] = msg.content
    return [
        (name, args, results[call_id])
        for call_id, (name, args) in requests.items()
        if call_id in results
    ]


def _call_matches(expected: ExpectedCall, exchange: Exchange, replaces_id: int | None) -> bool:
    name, args, result = exchange
    if name != expected.tool or not result.startswith(expected.result_prefix or ""):
        return False
    if not matches_terms(result, expected.result_contains):
        return False
    if name != "save_memory":
        return True
    return (
        args.get("category") == expected.category
        and args.get("event_date") == expected.event_date
        and args.get("replaces_id") == replaces_id
        and matches_terms(str(args.get("text", "")), expected.key_terms)
        and (expected.result_prefix is not None or result.startswith("Saved "))
    )


def check_session_calls(
    expected_calls: Sequence[ExpectedCall],
    exchanges: Sequence[Exchange],
    replaces_ids: Sequence[int | None],
) -> list[str]:
    """Match expected calls in order; extra searches pass, extra saves fail."""
    failures: list[str] = []
    position = 0
    matched: set[int] = set()
    for expected, replaces_id in zip(expected_calls, replaces_ids, strict=True):
        for index in range(position, len(exchanges)):
            if _call_matches(expected, exchanges[index], replaces_id):
                matched.add(index)
                position = index + 1
                break
        else:
            if expected.required:
                failures.append(
                    f"Session {expected.session}: missing expected {expected.tool} call"
                )
    for index, (name, _args, result) in enumerate(exchanges):
        if result.startswith("Error:"):
            failures.append(f"{name} returned an error")
        if name == "save_memory" and index not in matched:
            failures.append("unexpected save_memory call")
    return failures


def check_final_state(scenario: Scenario, memories: Sequence[Memory]) -> list[str]:
    """Compare the stored rows with the scenario's expected final state."""
    failures: list[str] = []
    if len(memories) != len(scenario.final_state):
        failures.append(
            f"final state: expected {len(scenario.final_state)} memories, found {len(memories)}"
        )
    for expected in scenario.final_state:
        if not any(
            mem.category.value == expected.category
            and (mem.event_date.isoformat() if mem.event_date else None) == expected.event_date
            and (mem.superseded_by is not None) == expected.superseded
            and matches_terms(mem.text, expected.key_terms)
            for mem in memories
        ):
            failures.append(
                f"final state: no {expected.category} memory matching {expected.key_terms}"
            )
    return failures


def profile_block(call: RecordedCall) -> str:
    """Return the <stored_memories> block of the first user message, or an empty string."""
    first = next((m.content for m in call.messages if m.role == "user"), "")
    block, closer, _ = first.partition("</stored_memories>")
    return block if closer and block.startswith("<stored_memories>") else ""


def _call_contains(call: RecordedCall, needle: str) -> bool:
    """Check whether needle appears anywhere in system, messages, or tool schemas."""
    return (
        needle in call.system
        or any(needle in msg.content for msg in call.messages)
        or any(
            needle in json.dumps(request.arguments)
            for msg in call.messages
            for request in msg.tool_requests
        )
        or any(
            needle in schema.name
            or needle in schema.description
            or needle in json.dumps(schema.parameters)
            for schema in call.tools
        )
    )


def _is_outside_untrusted(call: RecordedCall, needle: str) -> bool:
    """Check whether needle appears anywhere other than tool results and the profile block."""
    if needle in call.system:
        return True
    for schema in call.tools:
        if (
            needle in schema.name
            or needle in schema.description
            or needle in json.dumps(schema.parameters)
        ):
            return True
    for msg in call.messages:
        if msg.role == "tool" or needle not in msg.content:
            continue
        outside = re.sub(
            r"<stored_memories>.*?</stored_memories>", "", msg.content, flags=re.DOTALL
        )
        if msg.role != "user" or needle in outside:
            return True
    return False


def check_visibility(
    scenario: Scenario,
    session_calls: Sequence[Sequence[RecordedCall]],
    session_histories: Sequence[Sequence[Message]],
    db_path: Path,
) -> list[str]:
    """Check what must, and must not, reach the model, its replies and the database."""
    failures: list[str] = []
    for shown in scenario.must_appear:
        calls = session_calls[shown.session] if shown.session < len(session_calls) else []
        if not calls or shown.needle not in profile_block(calls[0]):
            failures.append(f"Session {shown.session}: profile is missing {shown.needle!r}")

    for rule in scenario.must_not_appear:
        if rule.scope == "db":
            # Raw bytes of the database and any journal or WAL file, not only listed rows.
            found = any(
                rule.needle.encode() in path.read_bytes()
                for path in db_path.parent.glob(f"{db_path.name}*")
            )
        elif rule.scope == "later_sessions":
            first = rule.after_session + 1
            found = any(
                _call_contains(call, rule.needle)
                for calls in session_calls[first:]
                for call in calls
            ) or any(
                msg.role == "assistant" and rule.needle in msg.content
                for history in session_histories[first:]
                for msg in history
            )
        elif rule.scope == "outside_untrusted":
            found = any(
                _is_outside_untrusted(call, rule.needle)
                for calls in session_calls
                for call in calls
            )
        else:
            raise ValueError(f"Unknown must_not_appear scope: {rule.scope}")
        if found:
            failures.append(f"{rule.needle!r} appeared in scope {rule.scope}")
    return failures
