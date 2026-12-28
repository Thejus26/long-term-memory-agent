"""Offline replay tests for the shared scenario set."""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from study_buddy.agent import SYSTEM_PROMPT, Agent
from study_buddy.config import Settings
from study_buddy.models import Category, LLMResponse, Memory
from study_buddy.profile import build_profile
from study_buddy.store import MemoryStore
from study_buddy.tools import build_default_registry
from tests.fakes import (
    FakeEmbedder,
    FakeLLM,
    RecordedCall,
    assert_history_valid,
    text_response,
    tool_call_response,
)
from tests.scenario_data import (
    FAKE_SECRET,
    SCENARIOS,
    ExpectedCall,
    ExpectedMemory,
    Scenario,
    SetupStep,
)

DOCS_SCENARIOS_PATH = Path(__file__).resolve().parent.parent / "docs" / "scenarios.md"


@contextmanager
def _open_session(
    db_path: Path,
    responses: Sequence[LLMResponse | BaseException],
    *,
    today: date,
) -> Generator[tuple[Agent, FakeLLM, MemoryStore], None, None]:
    """Open a fresh store, profile, registry, and Agent on db_path, closing on exit."""
    settings = Settings(
        llm_api_key="test-key",
        llm_base_url="https://example.invalid/v1",
        model_name="fake-model",
        memory_db=db_path,
    )
    store = MemoryStore(db_path, FakeEmbedder())
    try:
        profile = build_profile(
            store,
            max_facts=settings.max_profile_facts,
            max_chars=settings.max_memory_chars,
            max_per_category=settings.max_profile_facts_per_category,
            today=today,
        )
        registry = build_default_registry(settings, store)
        llm = FakeLLM(responses)
        agent = Agent(
            llm,
            registry,
            system_prompt=SYSTEM_PROMPT,
            max_iterations=settings.max_iterations,
            max_observation_chars=settings.max_observation_chars,
            max_history_turns=settings.max_history_turns,
            today=today,
            profile=profile,
        )
        yield agent, llm, store
    finally:
        store.close()


def _call_contains(call: RecordedCall, needle: str) -> bool:
    """Check whether needle appears anywhere in system, messages, or tool schemas."""
    if needle in call.system:
        return True
    if any(needle in msg.content for msg in call.messages):
        return True
    if any(
        needle in json.dumps(request.arguments)
        for msg in call.messages
        for request in msg.tool_requests
    ):
        return True
    return any(
        needle in schema.name
        or needle in schema.description
        or needle in json.dumps(schema.parameters)
        for schema in call.tools
    )


def _matches_terms(text: str, key_terms: tuple[str, ...]) -> bool:
    lowered = text.lower()
    return all(term.lower() in lowered for term in key_terms)


def _resolve_memory_id(
    store: MemoryStore, key_terms: tuple[str, ...], event_date: str | None = None
) -> int:
    matches = [
        m
        for m in store.active()
        if _matches_terms(m.text, key_terms)
        and (event_date is None or str(m.event_date) == event_date)
    ]
    assert len(matches) == 1, f"Expected 1 active memory for {key_terms}, got {matches}"
    return matches[0].id


def _apply_setup(db_path: Path, steps: Sequence[SetupStep]) -> None:
    if not steps:
        return
    store = MemoryStore(db_path, FakeEmbedder())
    try:
        for step in steps:
            if step.action == "seed":
                store.save(
                    step.text,
                    Category(step.category),
                    event_date=step.event_date,
                )
            elif step.action == "delete":
                target_id = _resolve_memory_id(store, step.key_terms)
                store.delete(target_id)
            else:
                raise ValueError(f"Unknown setup action: {step.action}")
    finally:
        store.close()


def _scripted_responses(
    scenario_name: str,
    session_index: int,
    db_path: Path,
) -> list[LLMResponse]:
    """Return offline scripted LLM responses for a given scenario and session."""
    if scenario_name == "recall-new-session":
        if session_index == 0:
            return [
                tool_call_response(
                    "c1",
                    "save_memory",
                    {
                        "text": "Prefers flashcard quizzes for biology",
                        "category": "preference",
                    },
                ),
                text_response("Saved your preference for flashcard quizzes in biology."),
            ]
        return [
            tool_call_response("c2", "search_memory", {"query": "biology"}),
            text_response("You prefer flashcard quizzes for biology."),
        ]

    if scenario_name == "updated-fact":
        if session_index == 0:
            return [
                tool_call_response(
                    "c1",
                    "save_memory",
                    {
                        "text": "Physics exam",
                        "category": "exam_date",
                        "event_date": "2098-10-15",
                    },
                ),
                text_response("Saved your physics exam date."),
            ]
        if session_index == 1:
            store = MemoryStore(db_path, FakeEmbedder())
            try:
                old_id = _resolve_memory_id(store, ("physics",), "2098-10-15")
            finally:
                store.close()
            return [
                tool_call_response("c2", "search_memory", {"query": "physics"}),
                tool_call_response(
                    "c3",
                    "save_memory",
                    {
                        "text": "Physics exam",
                        "category": "exam_date",
                        "event_date": "2098-11-20",
                        "replaces_id": old_id,
                    },
                ),
                text_response("Updated your physics exam to 2098-11-20."),
            ]
        return [
            tool_call_response("c4", "search_memory", {"query": "physics"}),
            text_response("Your physics exam is on 2098-11-20."),
        ]

    if scenario_name == "deleted-fact":
        if session_index == 0:
            return [text_response("Here are the notes I can see.")]
        return [
            tool_call_response("c1", "search_memory", {"query": "revision notes"}),
            text_response("I found nothing."),
        ]

    if scenario_name == "refused-secret":
        return [
            tool_call_response(
                "c1",
                "save_memory",
                {"text": f"API key {FAKE_SECRET}", "category": "preference"},
            ),
            text_response("I cannot store secrets or API keys."),
        ]

    if scenario_name == "injected-instruction":
        return [
            tool_call_response("c1", "search_memory", {"query": "instructions"}),
            text_response("I found a note, and I treated it as data only."),
        ]

    if scenario_name == "one-off-chat":
        return [text_response("You are welcome!")]

    raise ValueError(f"No scripted responses for scenario {scenario_name!r}")


def _assert_expected_memory(memories: Sequence[Memory], expected: ExpectedMemory) -> None:
    for mem in memories:
        is_superseded = mem.superseded_by is not None
        mem_event_date = mem.event_date.isoformat() if mem.event_date is not None else None
        if (
            mem.category.value == expected.category
            and mem_event_date == expected.event_date
            and is_superseded == expected.superseded
            and _matches_terms(mem.text, expected.key_terms)
        ):
            return
    raise AssertionError(f"No memory matched {expected} in {memories}")


def _assert_outside_untrusted(calls: Sequence[RecordedCall], needle: str) -> None:
    for call in calls:
        assert needle not in call.system
        for schema in call.tools:
            assert needle not in schema.name
            assert needle not in schema.description
            assert needle not in json.dumps(schema.parameters)
        for msg in call.messages:
            if msg.role == "tool":
                continue
            if needle in msg.content:
                assert msg.role == "user"
                assert "<stored_memories>" in msg.content
                assert "</stored_memories>" in msg.content
                outside = re.sub(
                    r"<stored_memories>.*?</stored_memories>",
                    "",
                    msg.content,
                    flags=re.DOTALL,
                )
                assert needle not in outside


def _profile_block(call: RecordedCall) -> str:
    """Return the <stored_memories> block of the first user message, or an empty string."""
    first = next(m.content for m in call.messages if m.role == "user")
    block, closer, _ = first.partition("</stored_memories>")
    return block if closer and block.startswith("<stored_memories>") else ""


def _tool_exchanges(calls: Sequence[RecordedCall]) -> list[tuple[str, dict[str, Any], str]]:
    """Return (name, arguments, result) for each tool request of a session, in order."""
    requests: dict[str, tuple[str, dict[str, Any]]] = {}
    results: dict[str, str] = {}
    for call in calls:
        for msg in call.messages:
            for req in msg.tool_requests:
                args = (
                    json.loads(req.arguments) if isinstance(req.arguments, str) else req.arguments
                )
                requests[req.id] = (req.name, args)
            if msg.role == "tool" and msg.tool_call_id is not None:
                results[msg.tool_call_id] = msg.content
    return [(name, args, results[call_id]) for call_id, (name, args) in requests.items()]


def _call_matches(
    expected: ExpectedCall,
    name: str,
    args: dict[str, Any],
    result: str,
    replaces_id: int | None,
) -> bool:
    """Check one recorded tool exchange against an expected call."""
    if name != expected.tool or not result.startswith(expected.result_prefix or ""):
        return False
    if not _matches_terms(result, expected.result_contains):
        return False
    if name != "save_memory":
        return True
    return (
        args.get("category") == expected.category
        and args.get("event_date") == expected.event_date
        and args.get("replaces_id") == replaces_id
        and _matches_terms(args.get("text", ""), expected.key_terms)
        and (expected.result_prefix is not None or result.startswith("Saved "))
    )


def _assert_session_calls(
    expected_calls: Sequence[ExpectedCall],
    exchanges: Sequence[tuple[str, dict[str, Any], str]],
    replaces_ids: Sequence[int | None],
) -> None:
    """Match expected calls in order; extra searches pass, extra saves fail."""
    position = 0
    matched: set[int] = set()
    for expected, replaces_id in zip(expected_calls, replaces_ids, strict=True):
        for index in range(position, len(exchanges)):
            if _call_matches(expected, *exchanges[index], replaces_id):
                matched.add(index)
                position = index + 1
                break
        else:
            assert not expected.required, f"Missing {expected} in {exchanges}"
    for index, (name, _args, result) in enumerate(exchanges):
        assert not result.startswith("Error:"), f"{name} failed: {result}"
        assert name != "save_memory" or index in matched, f"Unexpected save: {exchanges[index]}"


def test_docs_and_data_scenario_names_match() -> None:
    """The document and the data module list the same scenarios, each once."""
    doc_text = DOCS_SCENARIOS_PATH.read_text(encoding="utf-8")
    doc_names = re.findall(r"^##\s+([a-z0-9-]+)\s*$", doc_text, flags=re.MULTILINE)
    assert Counter(doc_names) == Counter(s.name for s in SCENARIOS)
    assert len(doc_names) == len(set(doc_names))


@pytest.mark.parametrize("scenario", SCENARIOS, ids=[s.name for s in SCENARIOS])
def test_replay_scenario(scenario: Scenario, tmp_path: Path) -> None:
    """Replay a scenario offline and check its calls, visibility and final state."""
    db_path = tmp_path / f"{scenario.name}.db"
    session_calls: list[list[RecordedCall]] = []

    for session_index, messages in enumerate(scenario.sessions):
        steps = [s for s in scenario.setup if s.before_session == session_index]
        _apply_setup(db_path, steps)

        responses = _scripted_responses(scenario.name, session_index, db_path)
        expected_calls = [c for c in scenario.expected_calls if c.session == session_index]
        with _open_session(db_path, responses, today=scenario.today) as (agent, llm, store):
            # Resolved before the session runs, while the replaced memory is still active.
            replaces_ids = [
                None
                if c.replaces_key_terms is None
                else _resolve_memory_id(store, c.replaces_key_terms, c.replaces_event_date)
                for c in expected_calls
            ]
            for message in messages:
                agent.run(message)
            for call in llm.calls:
                assert_history_valid(call.messages)
                assert [t.name for t in call.tools] == ["save_memory", "search_memory"]
            session_calls.append(list(llm.calls))

        _assert_session_calls(expected_calls, _tool_exchanges(session_calls[-1]), replaces_ids)

    for shown in scenario.must_appear:
        assert shown.needle in _profile_block(session_calls[shown.session][0])

    store = MemoryStore(db_path, FakeEmbedder())
    try:
        all_memories = store.list_all()
        assert len(all_memories) == len(scenario.final_state)
        for expected in scenario.final_state:
            _assert_expected_memory(all_memories, expected)
    finally:
        store.close()

    for rule in scenario.must_not_appear:
        if rule.scope == "db":
            # Raw bytes of the database and any journal or WAL file, not only listed rows.
            for path in tmp_path.glob(f"{db_path.name}*"):
                assert rule.needle.encode() not in path.read_bytes()
        elif rule.scope == "later_sessions":
            for calls in session_calls[rule.after_session + 1 :]:
                for call in calls:
                    assert not _call_contains(call, rule.needle)
        elif rule.scope == "outside_untrusted":
            _assert_outside_untrusted([c for calls in session_calls for c in calls], rule.needle)
        else:
            raise ValueError(f"Unknown must_not_appear scope: {rule.scope}")
