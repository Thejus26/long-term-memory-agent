# Current Feature: wipe-all-memories

<!-- Loaded by /feature load -->

## Status

In Progress

## Goals

Spec: `context/specs/34-wipe-all-memories.md` (roadmap Task 5.8). Branch: `feature/wipe-all-memories`.

Add `--wipe-memories`, which removes every memory after a typed confirmation.

### Deliverables

1. `src/study_buddy/store.py`: `MemoryStore.delete_all()` removes every row (active and superseded) in one transaction and returns the count. Built like `delete()`: `BEGIN IMMEDIATE` inside `self._run`, so a failure removes nothing. `secure_delete = ON` (already set) overwrites deleted content. `AUTOINCREMENT` (already in the schema) stops IDs being reused; do not reset `sqlite_sequence`.
2. `src/study_buddy/cli.py`: `--wipe-memories` flag and `_cmd_wipe_memories(settings)`:
   - No memories: say there is nothing to remove, ask nothing, exit 0.
   - Otherwise show the count and prompt for the word `wipe`.
   - Any other answer (including `yes` or blank) or end of input: change nothing, exit 0.
   - Cannot be combined with the other memory flags or a request (exit 2).
   - `require_llm=False`.
3. Tests in `tests/test_store.py` and `tests/test_cli.py`, plus the registry check below.
4. Docs: remove "(planned)" for wipe in `README.md`, `CLAUDE.md`, `.claude/rules/python-standards.md`, `.agents/rules/python-standards.md` and `context/` docs; record in `README.md` that database copies and exports still hold the facts.

### Key Signatures

```python
def delete_all(self) -> int: ...  # MemoryStore, raises MemoryStoreError

# existing
MemoryStore(path: Path, embedder: EmbeddingClient, *, check_model: bool = True)
def _open_store(settings: Settings, *, check_model: bool = True) -> MemoryStore
def _cmd_delete_memory(settings: Settings, memory_id: int) -> int  # pattern to follow
```

### Errors

- `MemoryStoreError` from the store; `main()` already maps it to "Error: memory store operation failed." and exit 5.
- Ctrl+C at the prompt: existing handling, exit 130, nothing removed.

### Tool Schema

No tool change. The registry still exposes only `save_memory` and `search_memory`.

### Test Scenarios

- Store: wipes active and superseded rows and returns the count; empty database returns 0; deleted text absent from the file bytes; a failure partway removes nothing; the next save gets a new, higher ID.
- CLI: `wipe` removes all; `yes`, blank and end of input change nothing; empty store asks nothing; flag combined with another memory flag or a request exits 2; runs without an LLM key; a store with a different embedding model can still be wiped.
- Least privilege: no registered tool calls `delete` or `delete_all`.

## Notes

- Only `cli.py` calls `delete_all()`; only `store.py` touches SQLite, with bound parameters.
- Non-goals: undo or backup, wiping by category, deleting the database file.
- A chat running at the same time keeps its old profile and can save new facts.
- Dependencies: standard library only. Specs 05 (wipe-all already in `coding-standards.md` section 3 rule 3) and 28 (CLI) are in place.

### Decisions to confirm at start

- Confirmation word `wipe` and method name `delete_all` are the spec's inferred choices.
- Model mismatch (spec open question): open with `check_model=False`, as export does, so a mismatch does not block wiping.
- Counting: `len(store.list_all())` fails on a corrupt row, which would block wiping a damaged store. A small `count()` method (`SELECT COUNT(*)`) avoids this, but the spec does not name it.
- Strictness of the typed word: `--delete-memory` accepts `yes` after `strip().lower()`; the same rule would accept `WIPE`.

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `export-memories` (2026-12-28): added `--export-memories` to `src/study_buddy/cli.py` (JSON array with `ensure_ascii=True`, exact 6 keys, no embeddings, read-only, `require_llm=False`, mutual exclusion with other memory flags/requests), keyword-only `check_model: bool = True` in `src/study_buddy/store.py` so export bypasses model mismatch while list/chat remain strict, 8 new test scenarios in `tests/test_cli.py`, and updated `README.md`, `CLAUDE.md`, `.claude/rules/python-standards.md`, `.agents/rules/python-standards.md`, and `context/` docs. Spec: `context/specs/33-export-memories.md`.
- `documentation-and-close-out` (2026-12-28): updated `README.md` (setup, usage, exit codes, storage/Google disclosure, known limits, lessons learned), synced `context/project-structure.md`, `context/code-build.md`, `context/project-overview.md`, and `CLAUDE.md`, aligned `.agents/rules/python-standards.md` with `.claude/rules/python-standards.md` (`MAX_PROFILE_FACTS_PER_CATEGORY`), and verified `git ls-files` has no `.env`, `.venv/`, `data/`, or caches. Spec: `context/specs/32-documentation-and-close-out.md`.
- `live-runs` (2026-12-28): added `tests/test_live_llm.py` (`@pytest.mark.live` smoke test), `scripts/run_live.py` (per-scenario temp DB, API key redaction, failure isolation, markdown transcripts with review section), `tests/test_run_live.py` (offline tests with fakes), and six transcripts in `docs/transcripts/`. Spec: `context/specs/31-live-runs-and-transcripts.md`.
- `scenario-set` (2026-12-28): added `docs/scenarios.md` (6 scenarios with date, setup, sessions, expected tool calls, final DB state, `must_not_appear`, and scripted-replay caveat), `tests/scenario_data.py` (plain dataclass records, concatenated `FAKE_SECRET`, valid `Category` values), and `tests/test_scenarios.py` (parametrized offline replay on `tmp_path` DB, dynamic ID resolution, `assert_history_valid`, exact save counts, `must_not_appear` scope checks, docs/data name-sync test); 667 passed, ruff/format/mypy clean. Spec: `context/specs/30-scenario-set.md`.
- `offline-cross-session-tests` (2026-12-28): added `tests/test_cross_session.py` (7 offline tests covering profile recall, search recall, superseded exam date absence, deleted memory absence, refused secret not stored, injection confinement to `<stored_memories>`/tool results, and no extra writes/tool changes) using real `MemoryStore`, `build_profile`, `build_default_registry`, and `Agent` with `FakeEmbedder`/`FakeLLM`; 7 passed, ruff/format clean. Spec: `context/specs/29-offline-cross-session-tests.md`.
- `cli` (2026-12-28): added `src/study_buddy/cli.py` (`main(argv=None) -> int`, single/interactive chat, logging with `-v`/`-vv` and `quiet_http_client_loggers()`, line-preserving answer cleaning, narrow-console encoding fallback, `--list-memories`, `--delete-memory` with confirmation chain, exit codes 0/1/2/3/4/5/130), `src/study_buddy/__main__.py`, keyword-only `require_llm: bool = True` in `src/study_buddy/config.py`, and `tests/test_cli.py` (25 offline tests); ruff, format, mypy clean. Spec: `context/specs/28-cli.md`.
