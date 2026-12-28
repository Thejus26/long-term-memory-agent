# Current Feature

<!-- Loaded by /feature load -->

## Status

Not Started

## Goals

<!-- Measurable criteria and deliverables -->

## Notes

<!-- Design constraints, module boundaries, API behavior, or tool-schema requirements -->

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `todays-date` (2026-12-28): added required keyword-only `today: date` to `Agent.__init__` in `src/study_buddy/agent.py` so every model call's `system` prompt ends with `Today's date is YYYY-MM-DD.`; added `today: date` to `build_profile` in `src/study_buddy/profile.py` with `_profile_sort_key` (upcoming `exam_date` soonest first, past newest date first, undated last; `-memory.id` ties; other categories newest first) and `_format_profile_line` (`(past)` marker when before `today`); updated `Agent`/`build_profile` test calls and added date/ordering tests in `tests/test_agent.py` and `tests/test_profile.py`; 88 targeted tests passed, ruff/format/mypy clean. Spec: `context/specs/25-todays-date-and-upcoming-exams.md`.
- `structured-logging` (2026-12-28): added structured `key=value` logs across `src/study_buddy/agent.py` (quoted/sanitized tool names via `_log_tool_name`, `step`/`requested_tools`, `tool_call` with `duration_ms`/`ok`/`result_chars`/`error`, `LLMError`, `MaxIterationsError`, reworked `observation_truncated` warning), `src/study_buddy/tools/save_memory.py` (`save_refused`, `memory_saved` with optional `replaced`), and `src/study_buddy/tools/search_memory.py` (`memory_search` with IDs/count and empty WARNING) with no private text logged; added `tests/test_logging.py` and updated `tests/test_agent_observations.py`; 12 targeted tests passed, ruff/format/mypy clean. Spec: `context/specs/24-structured-logging.md`.
- `bounded-observations` (2026-12-28): bounded every tool observation (including `Error:` observations) in `src/study_buddy/agent.py` to `max_observation_chars` with the `... [truncated, N more characters]` marker counted inside the limit, validated the minimum limit (`_MIN_OBSERVATION_CHARS` from `sys.maxsize`) in `Agent.__init__`, and logged a single `WARNING` per truncation with `safe_log_text(tool_name)` and the dropped count (never the text); updated `test_limits_of_one_are_accepted` in `tests/test_agent.py` and added `tests/test_agent_observations.py` (7 tests); 42 targeted agent tests passed, ruff/format/mypy clean. Spec: `context/specs/23-bounded-observations.md`.
- `loop-guards` (2026-12-28): bounded `Agent.run` in `src/study_buddy/agent.py` to `max_iterations` (raising `MaxIterationsError` with history kept including last tool results), caught `ToolError` around `registry.execute` to return `Error: <message>` observations without retrying or stopping sibling calls, and rolled back `self._history` on `LLMError` while letting `ConfigError` propagate unchanged; added `tests/test_agent_guards.py` (11 tests); 553 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/22-loop-guards-and-error-handling.md`.
- `agent-loop-core` (2026-12-28): added `Agent` class in `src/study_buddy/agent.py` (validation of `system_prompt`, `max_iterations`, `max_observation_chars`, and blank input; read-only `history` tuple snapshot; send-time profile prefixing on the first user message only; sequential tool execution; atomic append of assistant tool requests + tool results; `start_turn()` once per user message); added `tests/test_agent.py` (18 tests with `FakeLLM` and `assert_history_valid`), ruff/format/mypy clean. Spec: `context/specs/21-agent-loop-core.md`.
