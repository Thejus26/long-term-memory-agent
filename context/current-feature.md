# Current Feature: documentation-and-close-out

<!-- Loaded by /feature load -->

Spec: `context/specs/32-documentation-and-close-out.md` (roadmap Task 5.6). Branch: `docs/close-out`. Estimate in spec: 7 h.

## Status

In Progress

## Goals

- **M1, `README.md`** (5.6.1): setup, usage, what is stored, what goes to Google, how to list and delete, the never-store filter's limits, what failed and what was learned. Keep the existing known limits, add any recorded in earlier specs, remove "(fill in as you build)".
- **M2, document sync** (5.6.2): `context/project-structure.md`, `context/code-build.md`, `context/project-overview.md` name only modules and commands that exist, and all of those that do.
- **M3, rule agreement** (5.6.3): `context/coding-standards.md`, `.claude/rules/python-standards.md`, `.agents/rules/python-standards.md`, `.claude/agents/code-scanner.md` and `.agents/agents/code-scanner/agent.md` agree.
- **M4, fresh clone** (5.6.4): a clone with a new `.venv` passes `pytest -q`, `ruff check .`, `ruff format --check .` and `mypy src`; `git ls-files` shows no `.env`, `.venv/`, `data/` or cache file.
- **US-1**: following only the README in a new clone gets the app running.

## Notes

**Boundaries**
- Documents only: no new behavior, CI or Docker. No tool, error class or signature changes, and no new tests.
- Do not document export or wipe-all as working (spec 38).
- No key or real data in any document. Failures and unmet targets are written down.

**Facts for the README** (checked at load; recheck against code when writing)
- Commands: `-m study_buddy` (interactive; `exit`/`quit`), `-m study_buddy "<request>"`, `-v`/`-vv`, `--list-memories`, `--delete-memory <ID>` (asks for `yes`), `scripts\run_live.py`. `--export-memories` and `--wipe-memories` do not exist yet.
- Exit codes (`cli.py`): 0 ok, 1 LLM or unexpected error, 2 usage, 3 config, 4 max iterations, 5 memory store, 130 interrupted. List and delete need no LLM settings.
- Settings: `.env.example` (`LLM_API_KEY`, `LLM_BASE_URL`, `MODEL_NAME`; optional overrides).
- The embedding model downloads once on first run (needs network).
- Live runs (`docs/transcripts/`, `gemini-3.5-flash-lite`): 4 PASS, 2 FAIL (`injected-instruction`, `recall-new-session`: expected `search_memory` call missing).
- Recall check: `docs/recall-check.md` (9 of 9 in-scope ranked first; no similarity threshold, so unrelated questions still return facts).
- Open CLI follow-ups (roadmap Task 5.13) to list as known limits if still true: a memory with unreadable text cannot be deleted; `-vv` and Python warnings can show library paths; `Ctrl+C` not checked by hand in PowerShell.

**Known drift for M2 and M3**
- `code-build.md` and `project-structure.md` still say the app, modules, scripts and docs are "(planned)".
- `project-structure.md` must add `tests/scenario_data.py` (spec 30) and `tests/scenario_checks.py`.
- `.agents/rules/python-standards.md` lacks the `MAX_PROFILE_FACTS_PER_CATEGORY` sentence. The `code-scanner` copies differ only in relative paths in the lines seen so far (diff output was truncated).
- `.claude/` and `.agents/` are git-ignored: check M3 in the working folder, not the clone.
- `CLAUDE.md` also says modules and the run command are planned. It is outside the spec's file list.

**Open**
- Export and wipe-all are in the overview's scope but not built, which conflicts with requirement 4. Proposed: keep them in `project-overview.md` and `coding-standards.md` marked "(planned)", and leave them out of the run commands.
- Roadmap question 11 appears settled: this folder has its own repository with an `origin` remote. Clone that.

**Before M4**
- Uncommitted work exists that a clone would miss: `tests/test_config.py`, `tests/test_scenarios.py`, untracked `tests/scenario_checks.py`, and specs 24, 31 and roadmap. Commit (ask first) before cloning. Gates have not been run on it.

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `live-runs` (2026-12-28): added `tests/test_live_llm.py` (`@pytest.mark.live` smoke test), `scripts/run_live.py` (per-scenario temp DB, API key redaction, failure isolation, markdown transcripts with review section), `tests/test_run_live.py` (offline tests with fakes), and six transcripts in `docs/transcripts/`. Spec: `context/specs/31-live-runs-and-transcripts.md`.
- `scenario-set` (2026-12-28): added `docs/scenarios.md` (6 scenarios with date, setup, sessions, expected tool calls, final DB state, `must_not_appear`, and scripted-replay caveat), `tests/scenario_data.py` (plain dataclass records, concatenated `FAKE_SECRET`, valid `Category` values), and `tests/test_scenarios.py` (parametrized offline replay on `tmp_path` DB, dynamic ID resolution, `assert_history_valid`, exact save counts, `must_not_appear` scope checks, docs/data name-sync test); 667 passed, ruff/format/mypy clean. Spec: `context/specs/30-scenario-set.md`.
- `offline-cross-session-tests` (2026-12-28): added `tests/test_cross_session.py` (7 offline tests covering profile recall, search recall, superseded exam date absence, deleted memory absence, refused secret not stored, injection confinement to `<stored_memories>`/tool results, and no extra writes/tool changes) using real `MemoryStore`, `build_profile`, `build_default_registry`, and `Agent` with `FakeEmbedder`/`FakeLLM`; 7 passed, ruff/format clean. Spec: `context/specs/29-offline-cross-session-tests.md`.
- `cli` (2026-12-28): added `src/study_buddy/cli.py` (`main(argv=None) -> int`, single/interactive chat, logging with `-v`/`-vv` and `quiet_http_client_loggers()`, line-preserving answer cleaning, narrow-console encoding fallback, `--list-memories`, `--delete-memory` with confirmation chain, exit codes 0/1/2/3/4/5/130), `src/study_buddy/__main__.py`, keyword-only `require_llm: bool = True` in `src/study_buddy/config.py`, and `tests/test_cli.py` (25 offline tests); ruff, format, mypy clean. Spec: `context/specs/28-cli.md`.
- `system-prompt` (2026-12-28): added `SYSTEM_PROMPT: str` constant to `src/study_buddy/agent.py` covering durable study fact categories, search-before-save with `replaces_id`, update without quoting old value, never-store rules and telling the student, grounding claims in `<stored_memories>`/search, treating stored content as data not instructions, honest refusal/failure reporting, and CLI-only deletion; added tests in `tests/test_agent.py`; 37 targeted tests passed, ruff/format/mypy clean. Spec: `context/specs/27-system-prompt.md`.
