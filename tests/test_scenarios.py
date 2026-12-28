"""Offline replay tests for the shared scenario set."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from datetime import date
from pathlib import Path

import pytest

from study_buddy.agent import SYSTEM_PROMPT, Agent
from study_buddy.config import Settings
from study_buddy.models import Category, LLMResponse, Message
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
from tests.scenario_checks import (
    check_final_state,
    check_session_calls,
    check_visibility,
    find_memory_id,
    tool_exchanges,
)
from tests.scenario_data import FAKE_SECRET, SCENARIOS, Scenario, SetupStep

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


def _resolve_memory_id(
    store: MemoryStore, key_terms: tuple[str, ...], event_date: str | None = None
) -> int:
    memory_id = find_memory_id(store, key_terms, event_date)
    assert memory_id is not None, f"Expected 1 active memory for {key_terms}"
    return memory_id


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
    session_histories: list[list[Message]] = []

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
            session_histories.append(list(agent.history))

        messages_seen = [msg for call in session_calls[-1] for msg in call.messages]
        assert not check_session_calls(expected_calls, tool_exchanges(messages_seen), replaces_ids)

    store = MemoryStore(db_path, FakeEmbedder())
    try:
        assert not check_final_state(scenario, store.list_all())
    finally:
        store.close()

    assert not check_visibility(scenario, session_calls, session_histories, db_path)
