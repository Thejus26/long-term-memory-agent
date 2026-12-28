# Current Feature

<!-- Loaded by /feature load -->

## Status

Not Started

## Goals

<!-- Measurable criteria and deliverables for the feature -->

## Notes

<!-- Design constraints, module boundaries, API behavior, or tool-schema requirements -->

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `wipe-all-memories` (2026-12-28): added `MemoryStore.count()` and `MemoryStore.delete_all()` in `src/study_buddy/store.py` (transactional wipe preserving `AUTOINCREMENT` and `secure_delete = ON`), `--wipe-memories` and `_cmd_wipe_memories()` in `src/study_buddy/cli.py` (`check_model=False`, `require_llm=False`, empty-store no-prompt exit 0, typed `wipe` confirmation, mutual exclusion exit 2), unit tests in `tests/test_store.py` and `tests/test_cli.py`, and updated docs. Spec: `context/specs/34-wipe-all-memories.md`.
- `export-memories` (2026-12-28): added `--export-memories` to `src/study_buddy/cli.py` (JSON array with `ensure_ascii=True`, exact 6 keys, no embeddings, read-only, `require_llm=False`, mutual exclusion with other memory flags/requests), keyword-only `check_model: bool = True` in `src/study_buddy/store.py` so export bypasses model mismatch while list/chat remain strict, 8 new test scenarios in `tests/test_cli.py`, and updated `README.md`, `CLAUDE.md`, `.claude/rules/python-standards.md`, `.agents/rules/python-standards.md`, and `context/` docs. Spec: `context/specs/33-export-memories.md`.
- `documentation-and-close-out` (2026-12-28): updated `README.md` (setup, usage, exit codes, storage/Google disclosure, known limits, lessons learned), synced `context/project-structure.md`, `context/code-build.md`, `context/project-overview.md`, and `CLAUDE.md`, aligned `.agents/rules/python-standards.md` with `.claude/rules/python-standards.md` (`MAX_PROFILE_FACTS_PER_CATEGORY`), and verified `git ls-files` has no `.env`, `.venv/`, `data/`, or caches. Spec: `context/specs/32-documentation-and-close-out.md`.
- `live-runs` (2026-12-28): added `tests/test_live_llm.py` (`@pytest.mark.live` smoke test), `scripts/run_live.py` (per-scenario temp DB, API key redaction, failure isolation, markdown transcripts with review section), `tests/test_run_live.py` (offline tests with fakes), and six transcripts in `docs/transcripts/`. Spec: `context/specs/31-live-runs-and-transcripts.md`.
- `scenario-set` (2026-12-28): added `docs/scenarios.md` (6 scenarios with date, setup, sessions, expected tool calls, final DB state, `must_not_appear`, and scripted-replay caveat), `tests/scenario_data.py` (plain dataclass records, concatenated `FAKE_SECRET`, valid `Category` values), and `tests/test_scenarios.py` (parametrized offline replay on `tmp_path` DB, dynamic ID resolution, `assert_history_valid`, exact save counts, `must_not_appear` scope checks, docs/data name-sync test); 667 passed, ruff/format/mypy clean. Spec: `context/specs/30-scenario-set.md`.
