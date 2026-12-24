# Current Feature

## Status

Not Started

## Goals

<!-- Run /feature load to load a feature spec -->

## Notes

<!-- Design constraints, module boundaries, API behavior, or tool-schema requirements -->

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `memory-store` (2026-12-24): added `src/study_buddy/store.py` (`MemoryStore` with SQLite `memories` and `meta` tables, `PRAGMA secure_delete = ON`, `PRAGMA journal_mode = DELETE`, `AUTOINCREMENT` IDs, model mismatch check on open, atomic `replaces_id` superseding, cosine similarity search with ties newest first and zero-vector handling, recursive CTE `versions()` and atomic chain `delete()`, unchained `MemoryStoreError` with fixed messages), `tests/test_store.py`, and documented the `data/` backup limit in `README.md`; 196 tests passing, ruff/format/mypy clean. Spec: `context/specs/07-memory-store.md`.
- `embedding-client` (2026-12-24): added `docs/embeddings.md` (fastembed `0.9.1`, `BAAI/bge-small-en-v1.5`, 384-dim, 512-token limit vs. 500-char `MAX_MEMORY_CHARS`, `data/models` cache, `query_embed` vs. `passage_embed`), pinned `fastembed==0.9.1` and `numpy==2.2.6` in `requirements.txt`, added `DEFAULT_MODEL_CACHE_DIR` in `src/study_buddy/config.py`, added `EmbeddingClient` protocol and lazy-loading `FastEmbedClient` in `src/study_buddy/embeddings.py` (unchained `EmbeddingError` without paths or input text), updated `FakeEmbedder` and `tests/test_fakes.py`, added `tests/test_embeddings.py`, and documented the English-only model limit in `README.md`; 179 tests passing, ruff/format/mypy clean. Spec: `context/specs/06-embedding-client.md`.
- `record-planning-decisions` (2026-12-24): updated `context/project-overview.md`, `context/coding-standards.md`, `context/project-structure.md`, `context/code-build.md`, `context/ai-interaction.md`, `CLAUDE.md`, `AGENTS.md`, and git-ignored `.claude/`/`.agents/` rules and `code-scanner` files to record `event_date` (`YYYY-MM-DD`, required for `exam_date`), today's date and `"(past)"` exams ordered soonest first, `MAX_HISTORY_TURNS` (10), `--export-memories`, `--wipe-memories` (second confirmed delete path), replaced facts reported as outdated, new out-of-scope items, and success measures (8/10 search, 3/3 live runs); twin `python-standards.md` copies verified identical. Spec: `context/specs/05-record-planning-decisions.md`.
- `text-cleaning-and-log-sanitization` (2026-12-24): added `src/study_buddy/tools/__init__.py`, `src/study_buddy/tools/_text.py` (`clean_text` stripping `Cc`/`Cf`/`Cs`/`Co`, collapsing whitespace, iterative truncation marker with `ValueError` for too-small `max_chars`), `src/study_buddy/logtext.py` (`MAX_LOG_CHARS = 200`, `safe_log_text`), `tests/test_text.py`, and `tests/test_logtext.py`; documented zero-width joiner shaping limit in `README.md`; 158 tests passing, ruff/format/mypy clean. Spec: `context/specs/04-text-cleaning-and-log-sanitization.md`.
- `shared-types-and-test-harness` (2026-12-24): added `src/study_buddy/models.py` (`Category(str, Enum)` and frozen dataclasses `Memory`, `ToolRequest`, `Message`, `ToolResult`, `ToolSchema`, `LLMResponse`), `tests/test_models.py`, `tests/fakes.py` (`RecordedCall`, response builders, `FakeLLM` with deep-copy recording, `FakeEmbedder` with `hashlib.sha256`, `assert_history_valid`), `tests/test_fakes.py`, and `tests/conftest.py` (`db_path`, `sample_facts`, `outside_file`, `assert_outside_unchanged`); 108 tests passing, ruff/format/mypy clean. Spec: `context/specs/03-shared-types-and-test-harness.md`.
