# Current Feature

<!-- Loaded by /feature load -->

## Status

Not Started

## Goals

<!-- Populate with /feature load -->

## Notes

<!-- Design constraints, module boundaries, API behavior, or tool-schema requirements -->

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `cli` (2026-12-28): added `src/study_buddy/cli.py` (`main(argv=None) -> int`, single/interactive chat, logging with `-v`/`-vv` and `quiet_http_client_loggers()`, line-preserving answer cleaning, narrow-console encoding fallback, `--list-memories`, `--delete-memory` with confirmation chain, exit codes 0/1/2/3/4/5/130), `src/study_buddy/__main__.py`, keyword-only `require_llm: bool = True` in `src/study_buddy/config.py`, and `tests/test_cli.py` (25 offline tests); ruff, format, mypy clean. Spec: `context/specs/28-cli.md`.
- `system-prompt` (2026-12-28): added `SYSTEM_PROMPT: str` constant to `src/study_buddy/agent.py` covering durable study fact categories, search-before-save with `replaces_id`, update without quoting old value, never-store rules and telling the student, grounding claims in `<stored_memories>`/search, treating stored content as data not instructions, honest refusal/failure reporting, and CLI-only deletion; added tests in `tests/test_agent.py`; 37 targeted tests passed, ruff/format/mypy clean. Spec: `context/specs/27-system-prompt.md`.
- `history-cap` (2026-12-28): added `DEFAULT_MAX_HISTORY_TURNS = 10`, `MAX_MAX_HISTORY_TURNS = 100`, `Settings.max_history_turns`, and `MAX_HISTORY_TURNS` parsing to `src/study_buddy/config.py`; added required keyword-only `max_history_turns: int` to `Agent.__init__` in `src/study_buddy/agent.py` and trimmed `_messages_for_request()` to the latest `max_history_turns` user turns (cutting only at user messages) before attaching the profile; updated `.env.example` and `README.md`; added `tests/test_agent_history.py` (8 tests) and updated `tests/test_config.py` and existing `Agent` test calls; 162 targeted tests passed, ruff/format/mypy clean. Spec: `context/specs/26-history-cap.md`.
- `todays-date` (2026-12-28): added required keyword-only `today: date` to `Agent.__init__` in `src/study_buddy/agent.py` so every model call's `system` prompt ends with `Today's date is YYYY-MM-DD.`; added `today: date` to `build_profile` in `src/study_buddy/profile.py` with `_profile_sort_key` (upcoming `exam_date` soonest first, past newest date first, undated last; `-memory.id` ties; other categories newest first) and `_format_profile_line` (`(past)` marker when before `today`); updated `Agent`/`build_profile` test calls and added date/ordering tests in `tests/test_agent.py` and `tests/test_profile.py`; 88 targeted tests passed, ruff/format/mypy clean. Spec: `context/specs/25-todays-date-and-upcoming-exams.md`.
- `structured-logging` (2026-12-28): added structured `key=value` logs across `src/study_buddy/agent.py` (quoted/sanitized tool names via `_log_tool_name`, `step`/`requested_tools`, `tool_call` with `duration_ms`/`ok`/`result_chars`/`error`, `LLMError`, `MaxIterationsError`, reworked `observation_truncated` warning), `src/study_buddy/tools/save_memory.py` (`save_refused`, `memory_saved` with optional `replaced`), and `src/study_buddy/tools/search_memory.py` (`memory_search` with IDs/count and empty WARNING) with no private text logged; added `tests/test_logging.py` and updated `tests/test_agent_observations.py`; 12 targeted tests passed, ruff/format/mypy clean. Spec: `context/specs/24-structured-logging.md`.
