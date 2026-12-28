"""Tools exposed to the study buddy model."""

from __future__ import annotations

from study_buddy.config import Settings
from study_buddy.store import MemoryStore
from study_buddy.tools.registry import ToolRegistry
from study_buddy.tools.save_memory import make_save_memory
from study_buddy.tools.search_memory import make_search_memory

__all__ = ["build_default_registry"]


def build_default_registry(settings: Settings, store: MemoryStore) -> ToolRegistry:
    """Build a registry with only the least-privilege study memory tools."""
    registry = ToolRegistry()
    registry.register(
        make_save_memory(
            store,
            max_chars=settings.max_memory_chars,
            max_saves=settings.max_saves_per_turn,
        )
    )
    registry.register(
        make_search_memory(
            store,
            top_k=settings.top_k,
            max_chars=settings.max_memory_chars,
        )
    )
    return registry
