# Current Feature

<!-- Loaded by /feature load -->

## Status

Not Started

## Goals

<!-- Define measurable goals for the current feature -->

## Notes

<!-- Design constraints, module boundaries, API behavior, or tool-schema requirements -->

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `export-memories` (2026-12-28): added `--export-memories` to `src/study_buddy/cli.py` (JSON array with `ensure_ascii=True`, exact 6 keys, no embeddings, read-only, `require_llm=False`, mutual exclusion with other memory flags/requests), keyword-only `check_model: bool = True` in `src/study_buddy/store.py` so export bypasses model mismatch while list/chat remain strict, 8 new test scenarios in `tests/test_cli.py`, and updated `README.md`, `CLAUDE.md`, `.claude/rules/python-standards.md`, `.agents/rules/python-standards.md`, and `context/` docs. Spec: `context/specs/33-export-memories.md`.
- `documentation-and-close-out` (2026-12-28): updated `README.md` (setup, usage, exit codes, storage/Google disclosure, known limits, lessons learned), synced `context/project-structure.md`, `context/code-build.md`, `context/project-overview.md`, and `CLAUDE.md`, aligned `.agents/rules/python-standards.md` with `.claude/rules/python-standards.md` (`MAX_PROFILE_FACTS_PER_CATEGORY`), and verified `git ls-files` has no `.env`, `.venv/`, `data/`, or caches. Spec: `context/specs/32-documentation-and-close-out.md`.
- `live-runs` (2026-12-28): added `tests/test_live_llm.py` (`@pytest.mark.live` smoke test), `scripts/run_live.py` (per-scenario temp DB, API key redaction, failure isolation, markdown transcripts with review section), `tests/test_run_live.py` (offline tests with fakes), and six transcripts in `docs/transcripts/`. Spec: `context/specs/31-live-runs-and-transcripts.md`.
- `scenario-set` (2026-12-28): added `docs/scenarios.md` (6 scenarios with date, setup, sessions, expected tool calls, final DB state, `must_not_appear`, and scripted-replay caveat), `tests/scenario_data.py` (plain dataclass records, concatenated `FAKE_SECRET`, valid `Category` values), and `tests/test_scenarios.py` (parametrized offline replay on `tmp_path` DB, dynamic ID resolution, `assert_history_valid`, exact save counts, `must_not_appear` scope checks, docs/data name-sync test); 667 passed, ruff/format/mypy clean. Spec: `context/specs/30-scenario-set.md`.
- `offline-cross-session-tests` (2026-12-28): added `tests/test_cross_session.py` (7 offline tests covering profile recall, search recall, superseded exam date absence, deleted memory absence, refused secret not stored, injection confinement to `<stored_memories>`/tool results, and no extra writes/tool changes) using real `MemoryStore`, `build_profile`, `build_default_registry`, and `Agent` with `FakeEmbedder`/`FakeLLM`; 7 passed, ruff/format clean. Spec: `context/specs/29-offline-cross-session-tests.md`.
- `cli` (2026-12-28): added `src/study_buddy/cli.py` (`main(argv=None) -> int`, single/interactive chat, logging with `-v`/`-vv` and `quiet_http_client_loggers()`, line-preserving answer cleaning, narrow-console encoding fallback, `--list-memories`, `--delete-memory` with confirmation chain, exit codes 0/1/2/3/4/5/130), `src/study_buddy/__main__.py`, keyword-only `require_llm: bool = True` in `src/study_buddy/config.py`, and `tests/test_cli.py` (25 offline tests); ruff, format, mypy clean. Spec: `context/specs/28-cli.md`.
