# Current Feature

## Status

Not Started

## Goals

<!-- Populated by /feature load -->

## Notes

<!-- Populated by /feature load -->

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `schema-version` (2026-12-28): added `_SCHEMA_VERSION = 1` and `_VERSION_MISMATCH_ERROR_MESSAGE` in `src/study_buddy/store.py`; `_open_and_init` checks `PRAGMA user_version` and `sqlite_master` on a read-only URI connection (`?mode=ro`) before any write statement (preserving refused files including WAL databases byte for byte), and runs creation + `PRAGMA user_version = 1` + `meta` insert inside a single `BEGIN IMMEDIATE` transaction; updated `test_concurrent_first_open` and added schema version tests in `tests/test_store.py`; 337 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/12-database-schema-version.md`.

- `dated-facts` (2026-12-28): added optional `event_date: date | None = None` to `Memory` in `src/study_buddy/models.py` and nullable `event_date TEXT` (`YYYY-MM-DD`) column in `src/study_buddy/store.py` (`_SCHEMA_SQL`, `save`, `_VERSIONS_SQL`, `find_active_by_text`, `search`, `active`, `list_all`, `_row_to_memory`); bad stored values map to `MemoryStoreError` with the fixed corrupt-store message; added tests in `tests/test_models.py` and `tests/test_store.py`; 328 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/11-dated-facts-in-the-store.md`.
- `recall-check` (2026-12-24): added `docs/recall-check.md` (10 made-up facts across all 5 categories, 10 pre-written questions including 5 paraphrases without shared key words and 1 unrelated question, settings, results, and decision to keep `TOP_K = 5`) and `tests/test_live_recall.py` (`@pytest.mark.live` test using `FastEmbedClient` and `tmp_path`); live run hit 9/9 in-scope questions at rank 1 (`0.6541`–`0.8531`) vs. unrelated Q10 (`0.3895`–`0.4330`); 324 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/10-recall-check-with-real-embeddings.md`.
- `startup-profile` (2026-12-24): added `src/study_buddy/profile.py` (`OPEN_DELIMITER`, `CLOSE_DELIMITER`, `PROFILE_LABEL`, and `build_profile(store, max_facts, max_chars)` ordering active facts by category then newest first, cleaning via `clean_text` before case-insensitive delimiter neutralization while keeping other `<` signs, skipping empty facts, returning `None` when empty, letting `MemoryStoreError` propagate) and `tests/test_profile.py` (10 tests); 324 passed (1 deselected), ruff/format/mypy clean. Spec: `context/specs/09-startup-profile.md`.
- `never-store-filter` (2026-12-24): added `src/study_buddy/privacy.py` (`find_sensitive` using only `re`, bounded regexes with word-boundary key prefixes, private key blocks, password/passcode/PIN patterns, first-person health statements, and Luhn payment-number check excluding decimal digits; returns kind label only), `tests/test_privacy.py` (27 tests with fake secrets and false-positive cases), updated `context/coding-standards.md` section 4.5 with confirmed patterns and known gaps, and documented the best-effort scope in `README.md`; 253 passed (1 deselected), ruff/format/mypy clean. Spec: `context/specs/08-never-store-filter.md`.
- `memory-store` (2026-12-24): added `src/study_buddy/store.py` (`MemoryStore` with SQLite `memories` and `meta` tables, `PRAGMA secure_delete = ON`, `PRAGMA journal_mode = DELETE`, `AUTOINCREMENT` IDs, model mismatch check on open, atomic `replaces_id` superseding, cosine similarity search with ties newest first and zero-vector handling, recursive CTE `versions()` and atomic chain `delete()`, unchained `MemoryStoreError` with fixed messages), `tests/test_store.py`, and documented the `data/` backup limit in `README.md`; 196 tests passing, ruff/format/mypy clean. Spec: `context/specs/07-memory-store.md`.
