"""Tests for the default tool registry factory."""

from __future__ import annotations

from contextlib import closing
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from study_buddy.config import Settings
from study_buddy.errors import InvalidArgumentsError
from study_buddy.models import Category
from study_buddy.store import MemoryStore
from study_buddy.tools import build_default_registry
from tests.fakes import FakeEmbedder


def _make_settings(
    tmp_path: Path,
    *,
    max_memory_chars: int = 120,
    max_saves_per_turn: int = 2,
    top_k: int = 2,
) -> Settings:
    return Settings(
        llm_api_key="test-key",
        llm_base_url="https://example.invalid",
        model_name="gemini-test",
        embedding_model="fake-embedder",
        memory_db=tmp_path / "memories.db",
        top_k=top_k,
        max_memory_chars=max_memory_chars,
        max_saves_per_turn=max_saves_per_turn,
    )


def _open_store(settings: Settings) -> MemoryStore:
    return MemoryStore(settings.memory_db, FakeEmbedder())


def test_registers_only_save_and_search_in_order(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    with closing(_open_store(settings)) as store:
        registry = build_default_registry(settings, store)
        names = [schema.name for schema in registry.schemas()]

    assert set(names) == {"save_memory", "search_memory"}
    assert names == ["save_memory", "search_memory"]


def test_schemas_are_valid_and_disallow_additional_properties(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    with closing(_open_store(settings)) as store:
        registry = build_default_registry(settings, store)
        schemas = registry.schemas()

    for schema in schemas:
        Draft202012Validator.check_schema(schema.parameters)
        assert schema.parameters.get("additionalProperties") is False


def test_registries_have_independent_save_counters(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path, max_saves_per_turn=1)
    with closing(_open_store(settings)) as store:
        first = build_default_registry(settings, store)
        second = build_default_registry(settings, store)

        first.execute("save_memory", {"text": "First fact", "category": "goal"})
        limited = first.execute("save_memory", {"text": "Second fact", "category": "goal"})
        assert "Not saved:" in limited and "limit of 1" in limited

        result = second.execute("save_memory", {"text": "Third fact", "category": "goal"})
        assert result.startswith("Saved memory ")


def test_settings_limits_reach_tools(tmp_path: Path) -> None:
    settings = _make_settings(
        tmp_path,
        max_memory_chars=25,
        max_saves_per_turn=2,
        top_k=1,
    )
    with closing(_open_store(settings)) as store:
        registry = build_default_registry(settings, store)

        # max_memory_chars reaches save_memory
        with pytest.raises(InvalidArgumentsError):
            registry.execute("save_memory", {"text": "x" * 26, "category": "goal"})

        # max_saves_per_turn reaches save_memory
        registry.execute("save_memory", {"text": "Goal one", "category": "goal"})
        registry.execute("save_memory", {"text": "Goal two", "category": "goal"})
        limited = registry.execute("save_memory", {"text": "Goal three", "category": "goal"})
        assert "Not saved:" in limited and "limit of 2" in limited

        # top_k reaches search_memory
        result = registry.execute("search_memory", {"query": "Goal"})
        lines = [line for line in result.splitlines() if line.startswith("[")]
        assert len(lines) == 1


def test_max_memory_chars_reaches_search(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path, max_memory_chars=60)
    with closing(_open_store(settings)) as store:
        # Saved through the store, so the save tool's length check does not apply.
        store.save("word " * 40, Category.GOAL)
        registry = build_default_registry(settings, store)
        result = registry.execute("search_memory", {"query": "word"})

    assert "[truncated," in result
    assert "word " * 13 not in result
