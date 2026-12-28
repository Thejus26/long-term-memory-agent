# Current Feature: save-memory-tool

## Status

In Progress

## Goals

Spec: `context/specs/15-save-memory-tool.md` (Sprint 3, task 3.2). Branch: `feature/save-memory-tool`. `save_memory` is the only way the model can write a memory. A clean, permitted fact is saved or replaces an old one; every other outcome is a readable reply; a refused or failed call changes nothing.

### Deliverables

1. `src/study_buddy/tools/save_memory.py`: factory, schema, description, handler, per-turn save limit, failure mapping.
2. `tests/test_save_memory.py`.

### Key signatures

- New: `make_save_memory(store: MemoryStore, max_chars: int, max_saves: int) -> ToolFunction`
- `ToolFunction(schema: ToolSchema, handler: Callable[..., str], on_new_turn: Callable[[], None] | None = None)` (`tools/registry.py`)
- `MemoryStore.save(text: str, category: Category, replaces_id: int | None = None, event_date: date | None = None) -> Memory`
- `MemoryStore.find_active_by_text(text: str) -> Memory | None`; `MemoryStore.active() -> list[Memory]`
- `find_sensitive(text: str) -> str | None` (`privacy.py`); returns a kind label only
- `clean_text(text: str, max_chars: int) -> str` (`tools/_text.py`); truncates, so pass `len(text)` to clean without cutting
- `Category`: `goal`, `exam_date`, `weak_spot`, `subject`, `preference` (`models.py`)

### Tool schema

- Name: `save_memory`
- Description: save only durable study facts, never one-off chat or secrets; search first and pass `replaces_id` when updating.
- Parameters (`additionalProperties: false`): `text` (string, required), `category` (string, enum of the five values, required), `replaces_id` (integer, `minimum: 1`, optional).
- Example: `{"text": "Mixes up torque and momentum", "category": "weak_spot"}`

### Handler order

1. Clean the text without cutting it.
2. Empty, or longer than `max_chars`: `InvalidArgumentsError`.
3. `find_sensitive` matches: refusal reply, nothing written.
4. `replaces_id` is not an active memory: `InvalidArgumentsError`.
5. Identical active text: "already saved" reply, nothing written. With a different `replaces_id`, the reply also says the old fact was not replaced.
6. `max_saves` writes already made this turn: limit reply, nothing written.
7. `store.save`, then count the write.

### Replies

| Outcome | Reply |
|---|---|
| Saved | `Saved memory 7 (weak_spot).` |
| Replaced | `Saved memory 8 (exam_date). It replaces memory 3.` |
| Duplicate | `Already saved as memory 7. Nothing changed.` |
| Refused | `Not saved: this looks like <label>. Do not save it.` |
| Limit | `Not saved: the limit of 5 saves for this message is reached.` (number from `max_saves`) |

### Errors

- `InvalidArgumentsError`: empty text, over-length text, `replaces_id` not active. Returned to the model by the agent loop; must not quote the text.
- `ToolExecutionError` with a fixed message: from `MemoryStoreError` and `EmbeddingError`, on any store call.
- The refusal and limit replies are normal results, not errors.

### Test scenarios

Use a `tmp_path` database and a fake embedder; no LLM call is needed. Each refusal and failure asserts the database is unchanged.

- Save returns the new ID; replace supersedes the old fact.
- Duplicate, with and without a different `replaces_id`.
- Empty or whitespace-only text, over-length text; text exactly `max_chars` long is saved.
- Unknown and already replaced `replaces_id`.
- Through `ToolRegistry`: wrong category, string `replaces_id`, extra field.
- Fake secrets: refused, and the reply does not show them.
- Limit: the call after `max_saves` writes nothing; refused, duplicate and failed calls do not count; `on_new_turn` resets the count.
- Store failure and embedder failure give `ToolExecutionError` with no cause text.

## Notes

- The module never imports `sqlite3`, writes files or deletes. Only `store.py` touches SQLite.
- Limits come in through the factory (`MAX_MEMORY_CHARS`, `MAX_SAVES_PER_TURN` in `config.py`); the save counter lives in the factory's closure, not a global.
- No reply or error repeats refused text. `mypy --strict` must pass. Standard library only.
- Out of scope: dates (spec 18), "outdated" wording (spec 19), registration (spec 17), delete or edit, near-duplicate check, log lines (task 4.5).
- JSON Schema `integer` also accepts `3.0`, so convert `replaces_id` with `int()` before use.
- Inferred by the spec: refused and duplicate calls do not count toward the limit, reply wording, factory name. The never-store patterns are still unconfirmed (spec 08).
- Checking the limit after the duplicate check is my choice, so a duplicate over the limit still reports "already saved".
- No graphify graph exists yet; signatures above were read from the source.

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `tool-registry` (2026-12-28): added `ToolFunction` and `ToolRegistry` in `src/study_buddy/tools/registry.py` (`register` checks duplicate names, JSON object schema, `additionalProperties: false`, and `Draft202012Validator.check_schema`; `schemas` keeps registration order; `execute` validates arguments before calling the handler, bounds unknown names with `safe_log_text`, formats validation errors without quoting rejected values or extra key names, passes `ToolError` through unchanged, wraps other `Exception`s in `ToolExecutionError` with cause chained, and never catches `KeyboardInterrupt`/`SystemExit`; `start_turn` runs every `on_new_turn` callback and propagates errors); added `tests/test_registry.py` (17 tests); updated `context/project-structure.md`; 392 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/14-tool-registry.md`.
- `profile-category-cap` (2026-12-28): added `DEFAULT_MAX_PROFILE_FACTS_PER_CATEGORY = 2`, `MAX_MAX_PROFILE_FACTS_PER_CATEGORY = 50`, `Settings.max_profile_facts_per_category`, and `MAX_PROFILE_FACTS_PER_CATEGORY` validation in `src/study_buddy/config.py`; updated `build_profile(store, max_facts, max_chars, max_per_category=2)` in `src/study_buddy/profile.py` to use a two-pass selection (capping each category in the first pass without counting empty cleaned facts, filling remaining slots from leftovers, and keeping selected facts grouped by category, newest first); added tests in `tests/test_profile.py` and `tests/test_config.py`; updated `.env.example` and docs; 359 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/13-profile-category-cap.md`.
- `schema-version` (2026-12-28): added `_SCHEMA_VERSION = 1` and `_VERSION_MISMATCH_ERROR_MESSAGE` in `src/study_buddy/store.py`; `_open_and_init` checks `PRAGMA user_version` and `sqlite_master` on a read-only URI connection (`?mode=ro`) before any write statement (preserving refused files including WAL databases byte for byte), and runs creation + `PRAGMA user_version = 1` + `meta` insert inside a single `BEGIN IMMEDIATE` transaction; updated `test_concurrent_first_open` and added schema version tests in `tests/test_store.py`; 337 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/12-database-schema-version.md`.
- `dated-facts` (2026-12-28): added optional `event_date: date | None = None` to `Memory` in `src/study_buddy/models.py` and nullable `event_date TEXT` (`YYYY-MM-DD`) column in `src/study_buddy/store.py` (`_SCHEMA_SQL`, `save`, `_VERSIONS_SQL`, `find_active_by_text`, `search`, `active`, `list_all`, `_row_to_memory`); bad stored values map to `MemoryStoreError` with the fixed corrupt-store message; added tests in `tests/test_models.py` and `tests/test_store.py`; 328 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/11-dated-facts-in-the-store.md`.
- `recall-check` (2026-12-24): added `docs/recall-check.md` (10 made-up facts across all 5 categories, 10 pre-written questions including 5 paraphrases without shared key words and 1 unrelated question, settings, results, and decision to keep `TOP_K = 5`) and `tests/test_live_recall.py` (`@pytest.mark.live` test using `FastEmbedClient` and `tmp_path`); live run hit 9/9 in-scope questions at rank 1 (`0.6541`–`0.8531`) vs. unrelated Q10 (`0.3895`–`0.4330`); 324 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/10-recall-check-with-real-embeddings.md`.
