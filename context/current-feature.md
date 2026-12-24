# Current Feature: recall-check

## Status

In Progress

## Goals

Spec: `context/specs/10-recall-check-with-real-embeddings.md` (roadmap task 2.5). Measure whether search with the real embedding model finds the right memory.

**Deliverables**
1. `docs/recall-check.md` with headings `Facts`, `Questions`, `Settings`, `Results`, `Decision`:
   - Exactly ten made-up facts (more than `TOP_K` = 5) and ten questions, each with its expected fact.
   - Paraphrases that share no key words, and one question that matches nothing.
2. `tests/test_live_recall.py`, marked `@pytest.mark.live`: saves the facts into a `tmp_path` database with `FastEmbedClient`, searches each question with `DEFAULT_TOP_K`, and logs per question whether the expected fact was returned, its position and score.
3. Results in `docs/recall-check.md`: hits and misses, date, model, `TOP_K`, the unrelated question's scores, and the reasoned decision to keep or change `TOP_K`.

**Done when**
- `.\.venv\Scripts\python.exe -m pytest -q` passes and skips the recall test.
- `.\.venv\Scripts\python.exe -m pytest -q -m live tests\test_live_recall.py --log-cli-level=INFO` reports each question and exits 0.
- ruff check, ruff format check and mypy are clean.

**Key signatures**
- `FastEmbedClient(model_name: str = DEFAULT_EMBEDDING_MODEL, cache_dir: Path = DEFAULT_MODEL_CACHE_DIR)` (`embeddings.py`)
- `MemoryStore(path: Path, embedder: EmbeddingClient)` (`store.py`)
- `MemoryStore.save(text: str, category: Category, replaces_id: int | None = None) -> Memory`
- `MemoryStore.search(query: str, top_k: int) -> list[tuple[Memory, float]]` (best first, ties newest first)
- `DEFAULT_TOP_K = 5` (`config.py`)

**Errors**
- `EmbeddingError` (model cannot download) and `MemoryStoreError` are left to fail the live test. If no run is possible, the doc records that no result exists.

**Tool schema**
- None: this feature adds no tool.

**Test scenarios**
- Default run: the recall test is deselected.
- Live run: all facts saved, ten questions searched, one log line each; the unrelated question logs its scores.
- A missed question does not fail the test; only a broken run does.

## Notes

- **Non-goals**: meeting 8 in 10 (roadmap task 5.11), testing what the model saves or whether it searches, comparing embedding models, adding a similarity threshold.
- **No `src/` change** unless `TOP_K` changes. Ask first; a change then updates `config.py`, `coding-standards.md` and the other documents that state it.
- **No LLM**: only the local embedder runs. The only network use is the model download.
- **Isolation**: database in `tmp_path`, nothing written to `data/memory.db`; the model cache stays at `data/models` (run from the project root). All facts are made up.
- **Logging, not print** (ruff `T20`). The spec's command `pytest -q -m live` hides logs from passing tests, so the report needs `--log-cli-level=INFO`.
- **Honest results**: write the questions before the first run and do not reword them to turn misses into hits.
- **Inferred by the spec**: the test module name, and "about ten" meaning exactly ten.
- **Open**: whether a score threshold is needed; decide after seeing the scores (no threshold in this feature).

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `startup-profile` (2026-12-24): added `src/study_buddy/profile.py` (`OPEN_DELIMITER`, `CLOSE_DELIMITER`, `PROFILE_LABEL`, and `build_profile(store, max_facts, max_chars)` ordering active facts by category then newest first, cleaning via `clean_text` before case-insensitive delimiter neutralization while keeping other `<` signs, skipping empty facts, returning `None` when empty, letting `MemoryStoreError` propagate) and `tests/test_profile.py` (10 tests); 324 passed (1 deselected), ruff/format/mypy clean. Spec: `context/specs/09-startup-profile.md`.
- `never-store-filter` (2026-12-24): added `src/study_buddy/privacy.py` (`find_sensitive` using only `re`, bounded regexes with word-boundary key prefixes, private key blocks, password/passcode/PIN patterns, first-person health statements, and Luhn payment-number check excluding decimal digits; returns kind label only), `tests/test_privacy.py` (27 tests with fake secrets and false-positive cases), updated `context/coding-standards.md` section 4.5 with confirmed patterns and known gaps, and documented the best-effort scope in `README.md`; 253 passed (1 deselected), ruff/format/mypy clean. Spec: `context/specs/08-never-store-filter.md`.
- `memory-store` (2026-12-24): added `src/study_buddy/store.py` (`MemoryStore` with SQLite `memories` and `meta` tables, `PRAGMA secure_delete = ON`, `PRAGMA journal_mode = DELETE`, `AUTOINCREMENT` IDs, model mismatch check on open, atomic `replaces_id` superseding, cosine similarity search with ties newest first and zero-vector handling, recursive CTE `versions()` and atomic chain `delete()`, unchained `MemoryStoreError` with fixed messages), `tests/test_store.py`, and documented the `data/` backup limit in `README.md`; 196 tests passing, ruff/format/mypy clean. Spec: `context/specs/07-memory-store.md`.
- `embedding-client` (2026-12-24): added `docs/embeddings.md` (fastembed `0.9.1`, `BAAI/bge-small-en-v1.5`, 384-dim, 512-token limit vs. 500-char `MAX_MEMORY_CHARS`, `data/models` cache, `query_embed` vs. `passage_embed`), pinned `fastembed==0.9.1` and `numpy==2.2.6` in `requirements.txt`, added `DEFAULT_MODEL_CACHE_DIR` in `src/study_buddy/config.py`, added `EmbeddingClient` protocol and lazy-loading `FastEmbedClient` in `src/study_buddy/embeddings.py` (unchained `EmbeddingError` without paths or input text), updated `FakeEmbedder` and `tests/test_fakes.py`, added `tests/test_embeddings.py`, and documented the English-only model limit in `README.md`; 179 tests passing, ruff/format/mypy clean. Spec: `context/specs/06-embedding-client.md`.
- `record-planning-decisions` (2026-12-24): updated `context/project-overview.md`, `context/coding-standards.md`, `context/project-structure.md`, `context/code-build.md`, `context/ai-interaction.md`, `CLAUDE.md`, `AGENTS.md`, and git-ignored `.claude/`/`.agents/` rules and `code-scanner` files to record `event_date` (`YYYY-MM-DD`, required for `exam_date`), today's date and `"(past)"` exams ordered soonest first, `MAX_HISTORY_TURNS` (10), `--export-memories`, `--wipe-memories` (second confirmed delete path), replaced facts reported as outdated, new out-of-scope items, and success measures (8/10 search, 3/3 live runs); twin `python-standards.md` copies verified identical. Spec: `context/specs/05-record-planning-decisions.md`.
