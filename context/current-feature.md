# Current Feature

## Status

Not Started

## Goals

<!-- Loaded from context/specs/ or described inline via /feature load -->

## Notes

<!-- Design constraints, module boundaries, API behavior, or tool-schema requirements -->

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `default-registry` (2026-12-28): added `build_default_registry(settings, store) -> ToolRegistry` in `src/study_buddy/tools/__init__.py` (registers `save_memory` then `search_memory` with `settings.max_memory_chars`, `settings.max_saves_per_turn`, and `settings.top_k`, and nothing else; returns a new registry with an independent save counter on each call); added `tests/test_default_registry.py` (4 tests); 442 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/17-default-registry.md`.
- `search-memory-tool` (2026-12-28): added `make_search_memory(store, top_k, max_chars) -> ToolFunction` in `src/study_buddy/tools/search_memory.py` (strict JSON Schema with `additionalProperties: false`, clean-and-slice query capping without truncation marker, blank-query `InvalidArgumentsError`, `No matching memories.` when empty, single-line cleaned results with local saved date, fixed `ToolExecutionError` on `MemoryStoreError`/`EmbeddingError` with no cause text); added `tests/test_search_memory.py` (13 tests); 434 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/16-search-memory-tool.md`.
- `save-memory-tool` (2026-12-28): added `make_save_memory(store, max_chars, max_saves) -> ToolFunction` in `src/study_buddy/tools/save_memory.py` (strict JSON Schema with `additionalProperties: false`, clean-without-cutting, empty/over-length `InvalidArgumentsError`, `find_sensitive` refusal without echo, active `replaces_id` check with `int()` conversion, duplicate detection with/without different `replaces_id`, per-turn save limit with `on_new_turn` reset closure, fixed `ToolExecutionError` on `MemoryStoreError`/`EmbeddingError` with no cause text); added `tests/test_save_memory.py` (16 tests); 421 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/15-save-memory-tool.md`.
- `tool-registry` (2026-12-28): added `ToolFunction` and `ToolRegistry` in `src/study_buddy/tools/registry.py` (`register` checks duplicate names, JSON object schema, `additionalProperties: false`, and `Draft202012Validator.check_schema`; `schemas` keeps registration order; `execute` validates arguments before calling the handler, bounds unknown names with `safe_log_text`, formats validation errors without quoting rejected values or extra key names, passes `ToolError` through unchanged, wraps other `Exception`s in `ToolExecutionError` with cause chained, and never catches `KeyboardInterrupt`/`SystemExit`; `start_turn` runs every `on_new_turn` callback and propagates errors); added `tests/test_registry.py` (17 tests); updated `context/project-structure.md`; 392 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/14-tool-registry.md`.
- `profile-category-cap` (2026-12-28): added `DEFAULT_MAX_PROFILE_FACTS_PER_CATEGORY = 2`, `MAX_MAX_PROFILE_FACTS_PER_CATEGORY = 50`, `Settings.max_profile_facts_per_category`, and `MAX_PROFILE_FACTS_PER_CATEGORY` validation in `src/study_buddy/config.py`; updated `build_profile(store, max_facts, max_chars, max_per_category=2)` in `src/study_buddy/profile.py` to use a two-pass selection (capping each category in the first pass without counting empty cleaned facts, filling remaining slots from leftovers, and keeping selected facts grouped by category, newest first); added tests in `tests/test_profile.py` and `tests/test_config.py`; updated `.env.example` and docs; 359 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/13-profile-category-cap.md`.
