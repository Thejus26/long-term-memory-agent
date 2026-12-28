# Current Feature: schema-version

## Status

In Progress

## Goals

Spec: `context/specs/12-database-schema-version.md` (roadmap task 2.7.1, estimate 1.5 h). Branch: `feature/schema-version`.

**Deliverables**

1. `src/study_buddy/store.py`: a version constant `_SCHEMA_VERSION = 1`, stored in new databases with `PRAGMA user_version`.
2. `src/study_buddy/store.py`: on open, refuse a database whose version differs, or that has tables but no version, with `MemoryStoreError("the memory database has an unsupported version")`.
3. The check runs before any statement that writes. A refused file is unchanged byte for byte.
4. `tests/test_store.py`: the scenarios below.

**Key signatures** (no new public methods)

- `MemoryStore.__init__(self, path: Path, embedder: EmbeddingClient) -> None`
- `MemoryStore._open_and_init(self, path: Path, model_name: str) -> sqlite3.Connection`
- `_classify_sqlite_error(exc: sqlite3.Error) -> str`, `_raise_store_error(message: str, exc_type: str) -> NoReturn`

**Errors**

- Version mismatch: `MemoryStoreError` with a new fixed message constant, no path, not chained, raised to the caller. The spec's wording is lower case and has no full stop, unlike the other store messages; decide at `start` (suggested: match the existing style).
- A damaged header or a file that is not a database keeps the current corrupt-store message.

**Test scenarios** (`tmp_path` databases, fake embedder)

- A new file records version 1.
- Reopening it works and keeps its memories.
- An empty existing file is treated as new.
- A higher version is refused, bytes unchanged.
- A lower version is refused, bytes unchanged.
- Tables without a version (another program's database, or a spec 07 database) are refused, bytes unchanged.
- The same refusal for a database in WAL mode, bytes unchanged.
- The error message contains no path.

No tool schema: this is not a tool feature.

## Notes

- Scope: `store.py` and `tests/test_store.py` only. No migration, repair, backups or table layout change. No new dependency.
- Order in `_open_and_init`: today `PRAGMA journal_mode = DELETE`, `executescript(_SCHEMA_SQL)` and the `meta` insert all write. The version check must come before all three; `journal_mode` alone rewrites the header of a WAL database.
- WAL: a normal connection can checkpoint into the main file when it closes, so the check may need a read-only connection (`mode=ro` URI). Verify with the WAL test.
- "New" means version 0 and no objects in `sqlite_master`.
- Creation race: two processes may create the same file. The check, the table creation and setting the version should share one `BEGIN IMMEDIATE` transaction. `executescript` commits first, so it cannot be used inside that transaction.
- Existing development databases in `data/` have no version and will be refused; delete them by hand.
- The spec assumes the CLI reports this with exit code 5. That is CLI work, not part of this feature.
- `mypy --strict` must pass.

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `dated-facts` (2026-12-28): added optional `event_date: date | None = None` to `Memory` in `src/study_buddy/models.py` and nullable `event_date TEXT` (`YYYY-MM-DD`) column in `src/study_buddy/store.py` (`_SCHEMA_SQL`, `save`, `_VERSIONS_SQL`, `find_active_by_text`, `search`, `active`, `list_all`, `_row_to_memory`); bad stored values map to `MemoryStoreError` with the fixed corrupt-store message; added tests in `tests/test_models.py` and `tests/test_store.py`; 328 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/11-dated-facts-in-the-store.md`.
- `recall-check` (2026-12-24): added `docs/recall-check.md` (10 made-up facts across all 5 categories, 10 pre-written questions including 5 paraphrases without shared key words and 1 unrelated question, settings, results, and decision to keep `TOP_K = 5`) and `tests/test_live_recall.py` (`@pytest.mark.live` test using `FastEmbedClient` and `tmp_path`); live run hit 9/9 in-scope questions at rank 1 (`0.6541`–`0.8531`) vs. unrelated Q10 (`0.3895`–`0.4330`); 324 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/10-recall-check-with-real-embeddings.md`.
- `startup-profile` (2026-12-24): added `src/study_buddy/profile.py` (`OPEN_DELIMITER`, `CLOSE_DELIMITER`, `PROFILE_LABEL`, and `build_profile(store, max_facts, max_chars)` ordering active facts by category then newest first, cleaning via `clean_text` before case-insensitive delimiter neutralization while keeping other `<` signs, skipping empty facts, returning `None` when empty, letting `MemoryStoreError` propagate) and `tests/test_profile.py` (10 tests); 324 passed (1 deselected), ruff/format/mypy clean. Spec: `context/specs/09-startup-profile.md`.
- `never-store-filter` (2026-12-24): added `src/study_buddy/privacy.py` (`find_sensitive` using only `re`, bounded regexes with word-boundary key prefixes, private key blocks, password/passcode/PIN patterns, first-person health statements, and Luhn payment-number check excluding decimal digits; returns kind label only), `tests/test_privacy.py` (27 tests with fake secrets and false-positive cases), updated `context/coding-standards.md` section 4.5 with confirmed patterns and known gaps, and documented the best-effort scope in `README.md`; 253 passed (1 deselected), ruff/format/mypy clean. Spec: `context/specs/08-never-store-filter.md`.
- `memory-store` (2026-12-24): added `src/study_buddy/store.py` (`MemoryStore` with SQLite `memories` and `meta` tables, `PRAGMA secure_delete = ON`, `PRAGMA journal_mode = DELETE`, `AUTOINCREMENT` IDs, model mismatch check on open, atomic `replaces_id` superseding, cosine similarity search with ties newest first and zero-vector handling, recursive CTE `versions()` and atomic chain `delete()`, unchained `MemoryStoreError` with fixed messages), `tests/test_store.py`, and documented the `data/` backup limit in `README.md`; 196 tests passing, ruff/format/mypy clean. Spec: `context/specs/07-memory-store.md`.
