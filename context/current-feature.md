# Current Feature: profile-category-cap

## Status

In Progress

## Goals

Spec: `context/specs/13-profile-category-cap.md` (roadmap task 2.8, nice-to-have, needs spec 09). Branch: `feature/profile-category-cap`.

Stop one category from filling the whole startup profile. Today, ten saved goals hide an exam date.

### Deliverables

1. **Decision first (2.8.1), made by the user**: show a case with more than ten goals and the options, then record the answer (and the cap number) in `context/project-overview.md`.
   - Cap each category (recommended by the spec).
   - Reserve places for exam dates.
   - Keep the current rule: `profile.py` does not change; only the test is added.
2. **Change (2.8.2), if a cap is chosen**:
   - `src/study_buddy/profile.py`: a first pass takes up to the cap from each category in category order; a second pass fills the remaining places from the leftover facts in the same order.
   - `src/study_buddy/config.py`: cap constant and `Settings` field, validated at load.
3. `tests/test_profile.py`: cases below.
4. Keep docs in step: `.env.example`, `context/code-build.md`, `context/coding-standards.md` section on the profile, and `tests/test_config.py` if a setting is added (not in the spec's file list, but they describe `MAX_PROFILE_FACTS`).

### Key signatures

- Now: `build_profile(store: MemoryStore, max_facts: int, max_chars: int) -> str | None` in `profile.py`; sorts `store.active()` by `(_CATEGORY_ORDER[category], -id)`.
- With a cap: `build_profile(store, max_facts, max_chars, max_per_category: int)` (name inferred). No caller exists yet outside the tests.
- Config: `_parse_int(..., default=..., minimum=1, maximum=...)`, as for `max_profile_facts` (`DEFAULT_MAX_PROFILE_FACTS = 10`, maximum 50). Env name such as `MAX_PROFILE_FACTS_PER_CATEGORY` (inferred).

### Errors

- Cap of zero or less (or not an integer): `ConfigError` when settings load.
- `MemoryStoreError` still propagates from `build_profile`.

### Tool schema

Not a tool feature.

### Test scenarios (offline, `tmp_path`, `FakeEmbedder`)

- More than ten goals plus one exam date: the exam date is in the block (or, with no cap chosen, is shown to drop out).
- Only goals: ten places are still used.
- Empty categories: no wasted places.
- Never more than `max_facts` facts.
- Cap times five below `max_facts`: the second pass fills the rest.
- Fewer facts than places: all are shown.
- Same database gives the same block.
- Cap of 0 or negative raises `ConfigError` (in `tests/test_config.py`).

## Notes

- Non-goals: changing `MAX_PROFILE_FACTS`, ranking by meaning or recall count, date ordering (task 4.6).
- **Decided (2026-12-28, by the user)**: cap each category at 2; the same cap for every category. Recorded in `project-overview.md`, so deliverable 1 is done.
- With `max_facts = 10`, a cap guarantees every category a place only if the cap is 2 or less (5 x cap <= 10). At 3 or 4, the later categories can still be crowded out in the first pass.
- Facts that `clean_text` empties must not use up a category's places.
- Open detail: whether second-pass facts stay grouped with their category in the block (suggested) or are appended after the first pass.
- Keep the module boundary: `profile.py` imports `store`, `models`, `tools._text`; the cap is passed in, not read from config there.
- `mypy --strict` passes; the block stays bounded and reproducible.

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `schema-version` (2026-12-28): added `_SCHEMA_VERSION = 1` and `_VERSION_MISMATCH_ERROR_MESSAGE` in `src/study_buddy/store.py`; `_open_and_init` checks `PRAGMA user_version` and `sqlite_master` on a read-only URI connection (`?mode=ro`) before any write statement (preserving refused files including WAL databases byte for byte), and runs creation + `PRAGMA user_version = 1` + `meta` insert inside a single `BEGIN IMMEDIATE` transaction; updated `test_concurrent_first_open` and added schema version tests in `tests/test_store.py`; 337 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/12-database-schema-version.md`.

- `dated-facts` (2026-12-28): added optional `event_date: date | None = None` to `Memory` in `src/study_buddy/models.py` and nullable `event_date TEXT` (`YYYY-MM-DD`) column in `src/study_buddy/store.py` (`_SCHEMA_SQL`, `save`, `_VERSIONS_SQL`, `find_active_by_text`, `search`, `active`, `list_all`, `_row_to_memory`); bad stored values map to `MemoryStoreError` with the fixed corrupt-store message; added tests in `tests/test_models.py` and `tests/test_store.py`; 328 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/11-dated-facts-in-the-store.md`.
- `recall-check` (2026-12-24): added `docs/recall-check.md` (10 made-up facts across all 5 categories, 10 pre-written questions including 5 paraphrases without shared key words and 1 unrelated question, settings, results, and decision to keep `TOP_K = 5`) and `tests/test_live_recall.py` (`@pytest.mark.live` test using `FastEmbedClient` and `tmp_path`); live run hit 9/9 in-scope questions at rank 1 (`0.6541`–`0.8531`) vs. unrelated Q10 (`0.3895`–`0.4330`); 324 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/10-recall-check-with-real-embeddings.md`.
- `startup-profile` (2026-12-24): added `src/study_buddy/profile.py` (`OPEN_DELIMITER`, `CLOSE_DELIMITER`, `PROFILE_LABEL`, and `build_profile(store, max_facts, max_chars)` ordering active facts by category then newest first, cleaning via `clean_text` before case-insensitive delimiter neutralization while keeping other `<` signs, skipping empty facts, returning `None` when empty, letting `MemoryStoreError` propagate) and `tests/test_profile.py` (10 tests); 324 passed (1 deselected), ruff/format/mypy clean. Spec: `context/specs/09-startup-profile.md`.
- `never-store-filter` (2026-12-24): added `src/study_buddy/privacy.py` (`find_sensitive` using only `re`, bounded regexes with word-boundary key prefixes, private key blocks, password/passcode/PIN patterns, first-person health statements, and Luhn payment-number check excluding decimal digits; returns kind label only), `tests/test_privacy.py` (27 tests with fake secrets and false-positive cases), updated `context/coding-standards.md` section 4.5 with confirmed patterns and known gaps, and documented the best-effort scope in `README.md`; 253 passed (1 deselected), ruff/format/mypy clean. Spec: `context/specs/08-never-store-filter.md`.
- `memory-store` (2026-12-24): added `src/study_buddy/store.py` (`MemoryStore` with SQLite `memories` and `meta` tables, `PRAGMA secure_delete = ON`, `PRAGMA journal_mode = DELETE`, `AUTOINCREMENT` IDs, model mismatch check on open, atomic `replaces_id` superseding, cosine similarity search with ties newest first and zero-vector handling, recursive CTE `versions()` and atomic chain `delete()`, unchained `MemoryStoreError` with fixed messages), `tests/test_store.py`, and documented the `data/` backup limit in `README.md`; 196 tests passing, ruff/format/mypy clean. Spec: `context/specs/07-memory-store.md`.
