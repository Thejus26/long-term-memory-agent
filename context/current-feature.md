# Current Feature

## Status

Not Started

## Goals

<!-- Run /feature load <spec-path-or-description> to populate -->

## Notes

<!-- Design constraints, module boundaries, API behavior, or tool-schema requirements -->

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `tool-registry` (2026-12-28): added `ToolFunction` and `ToolRegistry` in `src/study_buddy/tools/registry.py` (`register` checks duplicate names, JSON object schema, `additionalProperties: false`, and `Draft202012Validator.check_schema`; `schemas` keeps registration order; `execute` validates arguments before calling the handler, bounds unknown names with `safe_log_text`, formats validation errors without quoting rejected values or extra key names, passes `ToolError` through unchanged, wraps other `Exception`s in `ToolExecutionError` with cause chained, and never catches `KeyboardInterrupt`/`SystemExit`; `start_turn` runs every `on_new_turn` callback and propagates errors); added `tests/test_registry.py` (17 tests); updated `context/project-structure.md`; 392 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/14-tool-registry.md`.
- `profile-category-cap` (2026-12-28): added `DEFAULT_MAX_PROFILE_FACTS_PER_CATEGORY = 2`, `MAX_MAX_PROFILE_FACTS_PER_CATEGORY = 50`, `Settings.max_profile_facts_per_category`, and `MAX_PROFILE_FACTS_PER_CATEGORY` validation in `src/study_buddy/config.py`; updated `build_profile(store, max_facts, max_chars, max_per_category=2)` in `src/study_buddy/profile.py` to use a two-pass selection (capping each category in the first pass without counting empty cleaned facts, filling remaining slots from leftovers, and keeping selected facts grouped by category, newest first); added tests in `tests/test_profile.py` and `tests/test_config.py`; updated `.env.example` and docs; 359 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/13-profile-category-cap.md`.
- `schema-version` (2026-12-28): added `_SCHEMA_VERSION = 1` and `_VERSION_MISMATCH_ERROR_MESSAGE` in `src/study_buddy/store.py`; `_open_and_init` checks `PRAGMA user_version` and `sqlite_master` on a read-only URI connection (`?mode=ro`) before any write statement (preserving refused files including WAL databases byte for byte), and runs creation + `PRAGMA user_version = 1` + `meta` insert inside a single `BEGIN IMMEDIATE` transaction; updated `test_concurrent_first_open` and added schema version tests in `tests/test_store.py`; 337 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/12-database-schema-version.md`.
- `dated-facts` (2026-12-28): added optional `event_date: date | None = None` to `Memory` in `src/study_buddy/models.py` and nullable `event_date TEXT` (`YYYY-MM-DD`) column in `src/study_buddy/store.py` (`_SCHEMA_SQL`, `save`, `_VERSIONS_SQL`, `find_active_by_text`, `search`, `active`, `list_all`, `_row_to_memory`); bad stored values map to `MemoryStoreError` with the fixed corrupt-store message; added tests in `tests/test_models.py` and `tests/test_store.py`; 328 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/11-dated-facts-in-the-store.md`.
- `recall-check` (2026-12-24): added `docs/recall-check.md` (10 made-up facts across all 5 categories, 10 pre-written questions including 5 paraphrases without shared key words and 1 unrelated question, settings, results, and decision to keep `TOP_K = 5`) and `tests/test_live_recall.py` (`@pytest.mark.live` test using `FastEmbedClient` and `tmp_path`); live run hit 9/9 in-scope questions at rank 1 (`0.6541`–`0.8531`) vs. unrelated Q10 (`0.3895`–`0.4330`); 324 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/10-recall-check-with-real-embeddings.md`.
