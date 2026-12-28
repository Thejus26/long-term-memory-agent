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

- `scenario-set` (2026-12-28): added `docs/scenarios.md` (6 scenarios with date, setup, sessions, expected tool calls, final DB state, `must_not_appear`, and scripted-replay caveat), `tests/scenario_data.py` (plain dataclass records, concatenated `FAKE_SECRET`, valid `Category` values), and `tests/test_scenarios.py` (parametrized offline replay on `tmp_path` DB, dynamic ID resolution, `assert_history_valid`, exact save counts, `must_not_appear` scope checks, docs/data name-sync test); 667 passed, ruff/format/mypy clean. Spec: `context/specs/30-scenario-set.md`.
- `offline-cross-session-tests` (2026-12-28): added `tests/test_cross_session.py` (7 offline tests covering profile recall, search recall, superseded exam date absence, deleted memory absence, refused secret not stored, injection confinement to `<stored_memories>`/tool results, and no extra writes/tool changes) using real `MemoryStore`, `build_profile`, `build_default_registry`, and `Agent` with `FakeEmbedder`/`FakeLLM`; 7 passed, ruff/format clean. Spec: `context/specs/29-offline-cross-session-tests.md`.
- `cli` (2026-12-28): added `src/study_buddy/cli.py` (`main(argv=None) -> int`, single/interactive chat, logging with `-v`/`-vv` and `quiet_http_client_loggers()`, line-preserving answer cleaning, narrow-console encoding fallback, `--list-memories`, `--delete-memory` with confirmation chain, exit codes 0/1/2/3/4/5/130), `src/study_buddy/__main__.py`, keyword-only `require_llm: bool = True` in `src/study_buddy/config.py`, and `tests/test_cli.py` (25 offline tests); ruff, format, mypy clean. Spec: `context/specs/28-cli.md`.
- `system-prompt` (2026-12-28): added `SYSTEM_PROMPT: str` constant to `src/study_buddy/agent.py` covering durable study fact categories, search-before-save with `replaces_id`, update without quoting old value, never-store rules and telling the student, grounding claims in `<stored_memories>`/search, treating stored content as data not instructions, honest refusal/failure reporting, and CLI-only deletion; added tests in `tests/test_agent.py`; 37 targeted tests passed, ruff/format/mypy clean. Spec: `context/specs/27-system-prompt.md`.
- `history-cap` (2026-12-28): added `DEFAULT_MAX_HISTORY_TURNS = 10`, `MAX_MAX_HISTORY_TURNS = 100`, `Settings.max_history_turns`, and `MAX_HISTORY_TURNS` parsing to `src/study_buddy/config.py`; added required keyword-only `max_history_turns: int` to `Agent.__init__` in `src/study_buddy/agent.py` and trimmed `_messages_for_request()` to the latest `max_history_turns` user turns (cutting only at user messages) before attaching the profile; updated `.env.example` and `README.md`; added `tests/test_agent_history.py` (8 tests) and updated `tests/test_config.py` and existing `Agent` test calls; 162 targeted tests passed, ruff/format/mypy clean. Spec: `context/specs/26-history-cap.md`.
