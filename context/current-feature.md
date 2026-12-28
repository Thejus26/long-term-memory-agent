# Current Feature: export-memories

<!-- Loaded by /feature load -->

## Status

In Progress

## Goals

Spec: `context/specs/33-export-memories.md` (roadmap 5.7.1 to 5.7.2). Branch: `feature/export-memories`.

**Deliverables**

1. `src/study_buddy/cli.py`: `--export-memories` prints a JSON array to stdout, one object per memory (active and replaced), in ID order.
2. Object keys: `id`, `text`, `category`, `created_at`, `event_date`, `superseded_by`. Dates are ISO 8601 strings, `category` is the enum value, missing values are `null`. No embedding.
3. Encoding: `json.dumps(..., ensure_ascii=True)`, so a Windows redirect cannot damage non-English text. Text is exported as stored (not passed through `clean_text` or truncated).
4. Export works without a Gemini key, and is not blocked by an embedding-model mismatch (see Notes).
5. Read only: no rows change and the app writes no export file.
6. `tests/test_cli.py`: the scenarios below.
7. `README.md`: usage, "the export holds everything, keep it safe", and how to save as UTF-8 (PowerShell 5.1 `>` writes UTF-16). Drop "(planned)" for export in `CLAUDE.md`, `.claude/rules/python-standards.md` (and its `.agents/` copy) and `context/` docs.

**Key signatures**

- `cli.py`: `_parse_args(argv) -> tuple[Namespace | None, int | None]`, `_open_store(settings) -> MemoryStore`, `_cmd_list_memories(settings) -> int`, `_write_line(text, stream)`, `main(argv=None) -> int`. New: `_cmd_export_memories(settings: Settings) -> int`.
- `store.py`: `MemoryStore.list_all() -> list[Memory]`, `MemoryStore.__init__(path, embedder)`.
- `models.py`: `Memory(id, text, category, created_at, superseded_by=None, event_date=None)`.

**Errors**

- `MemoryStoreError` / `EmbeddingError`: already mapped in `main` to "Error: memory store operation failed." and exit 5.
- Combined with `--list-memories`, `--delete-memory` or a request: usage error, exit 2.
- No tool schema: the model cannot call export.

**Test scenarios**

- Empty database prints `[]`, exit 0.
- Replaced and dated facts: ID order, `superseded_by` and `event_date` correct.
- Non-English and control characters: output is pure ASCII and `json.loads` returns the stored text.
- No `embedding` key: each object has exactly the six keys.
- Database rows are identical before and after.
- Stdout parses as JSON with `-vv` (logs go to stderr).
- Works with no Gemini key.
- Database recorded with another embedding model still exports; list and chat still refuse it.
- Damaged database: exit 5, nothing on stdout.
- Each flag combination above: exit 2.

## Notes

- `require_llm` in `main` must be `False` for export (spec 02 open question).
- **Model mismatch (spec 07 open question):** the spec recommends that export is not blocked. Export never embeds, but `MemoryStore` checks the model on open, so this needs a small keyword-only opt-out in `store.py` (for example `check_model: bool = True`). Spec section 7 lists only `cli.py` and tests, so this is one extra file. The default stays strict.
- Only `cli.py` prints; only `store.py` touches SQLite.
- `FastEmbedClient` is lazy, so export downloads and loads no model.
- Opening the store creates an empty database if none exists, as `--list-memories` does. "No change" means no change to stored rows.
- Libraries: standard library `json` only. No new dependency.
- Estimate in the spec: 2 h.

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `documentation-and-close-out` (2026-12-28): updated `README.md` (setup, usage, exit codes, storage/Google disclosure, known limits, lessons learned), synced `context/project-structure.md`, `context/code-build.md`, `context/project-overview.md`, and `CLAUDE.md`, aligned `.agents/rules/python-standards.md` with `.claude/rules/python-standards.md` (`MAX_PROFILE_FACTS_PER_CATEGORY`), and verified `git ls-files` has no `.env`, `.venv/`, `data/`, or caches. Spec: `context/specs/32-documentation-and-close-out.md`.
- `live-runs` (2026-12-28): added `tests/test_live_llm.py` (`@pytest.mark.live` smoke test), `scripts/run_live.py` (per-scenario temp DB, API key redaction, failure isolation, markdown transcripts with review section), `tests/test_run_live.py` (offline tests with fakes), and six transcripts in `docs/transcripts/`. Spec: `context/specs/31-live-runs-and-transcripts.md`.
- `scenario-set` (2026-12-28): added `docs/scenarios.md` (6 scenarios with date, setup, sessions, expected tool calls, final DB state, `must_not_appear`, and scripted-replay caveat), `tests/scenario_data.py` (plain dataclass records, concatenated `FAKE_SECRET`, valid `Category` values), and `tests/test_scenarios.py` (parametrized offline replay on `tmp_path` DB, dynamic ID resolution, `assert_history_valid`, exact save counts, `must_not_appear` scope checks, docs/data name-sync test); 667 passed, ruff/format/mypy clean. Spec: `context/specs/30-scenario-set.md`.
- `offline-cross-session-tests` (2026-12-28): added `tests/test_cross_session.py` (7 offline tests covering profile recall, search recall, superseded exam date absence, deleted memory absence, refused secret not stored, injection confinement to `<stored_memories>`/tool results, and no extra writes/tool changes) using real `MemoryStore`, `build_profile`, `build_default_registry`, and `Agent` with `FakeEmbedder`/`FakeLLM`; 7 passed, ruff/format clean. Spec: `context/specs/29-offline-cross-session-tests.md`.
- `cli` (2026-12-28): added `src/study_buddy/cli.py` (`main(argv=None) -> int`, single/interactive chat, logging with `-v`/`-vv` and `quiet_http_client_loggers()`, line-preserving answer cleaning, narrow-console encoding fallback, `--list-memories`, `--delete-memory` with confirmation chain, exit codes 0/1/2/3/4/5/130), `src/study_buddy/__main__.py`, keyword-only `require_llm: bool = True` in `src/study_buddy/config.py`, and `tests/test_cli.py` (25 offline tests); ruff, format, mypy clean. Spec: `context/specs/28-cli.md`.
