"""Unit tests for study_buddy.tools.save_memory."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from study_buddy.errors import (
    EmbeddingError,
    InvalidArgumentsError,
    MemoryStoreError,
    ToolExecutionError,
)
from study_buddy.models import Category
from study_buddy.store import MemoryStore
from study_buddy.tools.registry import ToolRegistry
from study_buddy.tools.save_memory import make_save_memory
from tests.fakes import FakeEmbedder


def _make_store(tmp_path: Path) -> MemoryStore:
    return MemoryStore(tmp_path / "memory.db", FakeEmbedder())


def test_save_returns_new_id_and_persists(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    tool = make_save_memory(store, max_chars=200, max_saves=5)

    result = tool.handler(text="Mixes up torque and momentum", category="weak_spot")

    assert result == "Saved memory 1 (weak_spot)."
    active = store.active()
    assert len(active) == 1
    assert active[0].text == "Mixes up torque and momentum"
    assert active[0].category is Category.WEAK_SPOT


def test_replace_supersedes_old_fact(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    old = store.save("Exam is on Monday", Category.EXAM_DATE)
    tool = make_save_memory(store, max_chars=200, max_saves=5)

    result = tool.handler(
        text="Exam is on Wednesday",
        category="exam_date",
        replaces_id=old.id,
    )

    assert result == f"Saved memory 2 (exam_date). It replaces memory {old.id}."
    active = store.active()
    assert [m.id for m in active] == [2]
    all_memories = {m.id: m for m in store.list_all()}
    assert all_memories[old.id].superseded_by == 2


def test_replace_accepts_integral_float_id(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    old = store.save("Exam is on Monday", Category.EXAM_DATE)
    tool = make_save_memory(store, max_chars=200, max_saves=5)

    result = tool.handler(
        text="Exam is on Friday",
        category="exam_date",
        replaces_id=float(old.id),
    )

    assert result == f"Saved memory 2 (exam_date). It replaces memory {old.id}."


def test_duplicate_without_replaces_id(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    existing = store.save("Prefers visual diagrams", Category.PREFERENCE)
    tool = make_save_memory(store, max_chars=200, max_saves=5)

    result = tool.handler(text="  Prefers   visual diagrams  ", category="preference")

    assert result == f"Already saved as memory {existing.id}. Nothing changed."
    assert len(store.list_all()) == 1


def test_duplicate_with_different_replaces_id(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    first = store.save("Fact one", Category.SUBJECT)
    second = store.save("Fact two", Category.SUBJECT)
    tool = make_save_memory(store, max_chars=200, max_saves=5)

    result = tool.handler(text="Fact two", category="subject", replaces_id=first.id)

    assert result == (
        f"Already saved as memory {second.id}. Nothing changed; memory {first.id} was not replaced."
    )
    assert [m.id for m in store.active()] == [first.id, second.id]


@pytest.mark.parametrize("bad_text", ["", "   \t\n  "])
def test_empty_or_whitespace_text_raises(tmp_path: Path, bad_text: str) -> None:
    store = _make_store(tmp_path)
    tool = make_save_memory(store, max_chars=50, max_saves=5)

    with pytest.raises(InvalidArgumentsError):
        tool.handler(text=bad_text, category="goal")

    assert store.list_all() == []


def test_over_length_text_raises_without_quoting(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    tool = make_save_memory(store, max_chars=10, max_saves=5)
    secret_like = "unique-long-text-value"

    with pytest.raises(InvalidArgumentsError) as exc_info:
        tool.handler(text=secret_like, category="goal")

    assert secret_like not in str(exc_info.value)
    assert store.list_all() == []


def test_exact_max_chars_is_saved(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    tool = make_save_memory(store, max_chars=10, max_saves=5)

    result = tool.handler(text="1234567890", category="goal")

    assert result == "Saved memory 1 (goal)."
    assert [m.text for m in store.active()] == ["1234567890"]


def test_unknown_replaces_id_raises(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    tool = make_save_memory(store, max_chars=100, max_saves=5)

    with pytest.raises(InvalidArgumentsError):
        tool.handler(text="Updated fact", category="goal", replaces_id=99)

    assert store.list_all() == []


def test_already_replaced_replaces_id_raises(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    old = store.save("Old fact", Category.GOAL)
    store.save("New fact", Category.GOAL, replaces_id=old.id)
    tool = make_save_memory(store, max_chars=100, max_saves=5)

    with pytest.raises(InvalidArgumentsError):
        tool.handler(text="Newer fact", category="goal", replaces_id=old.id)

    assert len(store.list_all()) == 2


def test_registry_rejects_bad_schema_arguments(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    registry = ToolRegistry()
    registry.register(make_save_memory(store, max_chars=100, max_saves=5))
    # A real memory 1, so that accepting "1" would visibly supersede it.
    store.save("Seed fact", Category.GOAL)
    before = store.list_all()

    with pytest.raises(InvalidArgumentsError):
        registry.execute("save_memory", {"text": "Valid", "category": "invalid_cat"})

    with pytest.raises(InvalidArgumentsError):
        registry.execute("save_memory", {"text": "Valid", "category": "goal", "replaces_id": "1"})

    with pytest.raises(InvalidArgumentsError):
        registry.execute("save_memory", {"text": "Valid", "category": "goal", "extra": "nope"})

    assert store.list_all() == before


def test_sensitive_text_is_refused_without_echo(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    tool = make_save_memory(store, max_chars=200, max_saves=5)
    secret = "sk-1234567890abcdef1234"

    result = tool.handler(text=f"My key is {secret}", category="preference")

    assert result == "Not saved: this looks like api_key. Do not save it."
    assert secret not in result
    assert store.list_all() == []


def test_secret_hidden_by_invisible_character_is_refused(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    tool = make_save_memory(store, max_chars=200, max_saves=5)

    result = tool.handler(text="My key is sk-1234\u200b567890abcdef1234", category="preference")

    assert result == "Not saved: this looks like api_key. Do not save it."
    assert store.list_all() == []


def test_replacements_count_toward_and_are_blocked_by_limit(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    first = store.save("Fact one", Category.GOAL)
    second = store.save("Fact two", Category.GOAL)
    tool = make_save_memory(store, max_chars=200, max_saves=1)

    tool.handler(text="Fact one updated", category="goal", replaces_id=first.id)
    before = store.list_all()
    result = tool.handler(text="Fact two updated", category="goal", replaces_id=second.id)

    assert result == "Not saved: the limit of 1 saves for this message is reached."
    assert store.list_all() == before


def test_replaces_id_is_checked_before_duplicate(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    store.save("Fact one", Category.GOAL)
    tool = make_save_memory(store, max_chars=200, max_saves=5)

    with pytest.raises(InvalidArgumentsError):
        tool.handler(text="Fact one", category="goal", replaces_id=99)


def test_privacy_is_checked_before_replaces_id(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    tool = make_save_memory(store, max_chars=200, max_saves=5)

    result = tool.handler(text="password is fakevalue", category="goal", replaces_id=99)

    assert result == "Not saved: this looks like password. Do not save it."


def test_duplicate_over_limit_reports_already_saved(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    tool = make_save_memory(store, max_chars=200, max_saves=1)
    tool.handler(text="Fact one", category="goal")

    result = tool.handler(text="Fact one", category="goal")

    assert result == "Already saved as memory 1. Nothing changed."


def test_length_is_measured_after_cleaning(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    tool = make_save_memory(store, max_chars=10, max_saves=5)

    result = tool.handler(text="  12345   6789  ", category="goal")

    assert result == "Saved memory 1 (goal)."


def test_duplicate_of_the_replaced_memory_itself(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    existing = store.save("Fact one", Category.GOAL)
    tool = make_save_memory(store, max_chars=200, max_saves=5)

    result = tool.handler(text="Fact one", category="goal", replaces_id=existing.id)

    assert result == f"Already saved as memory {existing.id}. Nothing changed."


def test_description_names_the_never_store_list(tmp_path: Path) -> None:
    tool = make_save_memory(_make_store(tmp_path), max_chars=200, max_saves=5)

    assert "ID or payment numbers" in tool.schema.description
    assert "other sensitive details" in tool.schema.description


def test_per_turn_limit_and_reset(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    tool = make_save_memory(store, max_chars=200, max_saves=2)

    assert tool.handler(text="Fact one", category="goal") == "Saved memory 1 (goal)."
    # Refused and duplicate calls do not count toward the limit.
    assert "Not saved: this looks like password." in tool.handler(
        text="password is fakevalue", category="preference"
    )
    assert "Already saved as memory 1." in tool.handler(text="Fact one", category="goal")
    # Failed store call does not count toward the limit.
    with (
        patch.object(store, "save", side_effect=MemoryStoreError("boom")),
        pytest.raises(ToolExecutionError),
    ):
        tool.handler(text="Fact fail", category="goal")

    assert tool.handler(text="Fact two", category="goal") == "Saved memory 2 (goal)."
    # Third valid write in the same turn hits the limit.
    assert (
        tool.handler(text="Fact three", category="goal")
        == "Not saved: the limit of 2 saves for this message is reached."
    )
    assert len(store.active()) == 2

    # Resetting the turn allows saving again.
    assert tool.on_new_turn is not None
    tool.on_new_turn()
    assert tool.handler(text="Fact three", category="goal") == "Saved memory 3 (goal)."
    assert len(store.active()) == 3


@pytest.mark.parametrize("method", ["active", "find_active_by_text", "save"])
@pytest.mark.parametrize(
    "exc",
    [MemoryStoreError("secret db detail"), EmbeddingError("secret embed detail")],
)
def test_store_failures_hide_cause(tmp_path: Path, method: str, exc: Exception) -> None:
    store = _make_store(tmp_path)
    seed = store.save("Seed fact", Category.GOAL)
    before = store.list_all()
    tool = make_save_memory(store, max_chars=200, max_saves=5)

    with (
        patch.object(store, method, side_effect=exc),
        pytest.raises(ToolExecutionError) as exc_info,
    ):
        tool.handler(text="Will fail", category="goal", replaces_id=seed.id)

    assert str(exc) not in str(exc_info.value)
    assert exc_info.value.__cause__ is None
    assert exc_info.value.__suppress_context__ is True
    assert store.list_all() == before


def test_embedder_failure_during_replace_changes_nothing(tmp_path: Path) -> None:
    embedder = FakeEmbedder()
    store = MemoryStore(tmp_path / "memory.db", embedder)
    seed = store.save("Seed fact", Category.GOAL)
    before = store.list_all()
    tool = make_save_memory(store, max_chars=200, max_saves=5)

    with (
        patch.object(embedder, "embed_passage", side_effect=EmbeddingError("boom")),
        pytest.raises(ToolExecutionError),
    ):
        tool.handler(text="Will fail", category="goal", replaces_id=seed.id)

    assert store.list_all() == before
