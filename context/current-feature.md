# Current Feature: todays-date

<!-- Loaded by /feature load -->

## Status

In Progress

## Goals

Spec: `context/specs/25-todays-date-and-upcoming-exams.md` (roadmap 4.6). Branch: `feature/todays-date`.

**Deliverables**

1. `src/study_buddy/agent.py`: `Agent.__init__` takes a required `today: date` and never reads the clock. The `system` text of every model call ends with `Today's date is YYYY-MM-DD.`, with or without a profile.
2. `src/study_buddy/profile.py`: `build_profile` takes `today`. A fact with an `event_date` shows it, and a date before today adds `(past)`.
3. Same file: within `exam_date`, today and later come first (soonest first), then past ones (newest date first), then undated ones. Other categories stay newest first. Past facts stay active and searchable.
4. Tests: `tests/test_profile.py` and `tests/test_agent.py`.

**Key signatures**

```python
def build_profile(
    store: MemoryStore, max_facts: int, max_chars: int, max_per_category: int, today: date
) -> str | None: ...

Agent(llm, registry, *, system_prompt: str, max_iterations: int,
      max_observation_chars: int, today: date, profile: str | None = None)
```

Profile line: `[3] exam_date 2026-12-10 (past): Chemistry exam`. A fact with no date keeps `[id] category: text`.

**Errors**: no new `StudyBuddyError` subclass and no new tool schema.

**Test scenarios**

- Exams dated yesterday, today and tomorrow: only yesterday is marked `(past)`; today counts as upcoming.
- Several upcoming exams come soonest first, saved in a different order from their dates.
- Several past exams follow the upcoming ones, newest date first.
- An `exam_date` fact with no date is listed after the dated ones.
- The per-category cap keeps the soonest exams, not the newest saved.
- Other categories stay newest first; a past exam is still returned by `store.active()`.
- With a fixed date, every `FakeLLM` call's `system` ends with the date line, including the calls after a tool result.

## Notes

- `build_profile` already has `max_per_category` (spec 13), which the spec's interface leaves out. Keep it.
- The order must be applied before the two-pass cap selection and again in the final grouping sort, so use one sort key for both.
- Only the app's `today` goes into `system`, never stored text. The profile stays in the first user message.
- A chat that runs past midnight keeps the date from session start.
- Nothing in `src/` calls `Agent` or `build_profile` yet, so only tests need updating: the `Agent` helpers in `test_agent.py`, `test_agent_guards.py`, `test_agent_observations.py` and `test_logging.py`, and the `build_profile` calls in `test_profile.py`.
- Same-date exams: newest saved first (inferred).
- Open (spec section 10): past exams stay inside the `exam_date` group, ahead of weak spots, and can use up profile places. The spec recommends moving them to the end of the whole order, but keeps them in the group until decided.
- Spec section 10 calls soonest-first unconfirmed. `.claude/rules/python-standards.md` already states it, so follow it.

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `structured-logging` (2026-12-28): added structured `key=value` logs across `src/study_buddy/agent.py` (quoted/sanitized tool names via `_log_tool_name`, `step`/`requested_tools`, `tool_call` with `duration_ms`/`ok`/`result_chars`/`error`, `LLMError`, `MaxIterationsError`, reworked `observation_truncated` warning), `src/study_buddy/tools/save_memory.py` (`save_refused`, `memory_saved` with optional `replaced`), and `src/study_buddy/tools/search_memory.py` (`memory_search` with IDs/count and empty WARNING) with no private text logged; added `tests/test_logging.py` and updated `tests/test_agent_observations.py`; 12 targeted tests passed, ruff/format/mypy clean. Spec: `context/specs/24-structured-logging.md`.
- `bounded-observations` (2026-12-28): bounded every tool observation (including `Error:` observations) in `src/study_buddy/agent.py` to `max_observation_chars` with the `... [truncated, N more characters]` marker counted inside the limit, validated the minimum limit (`_MIN_OBSERVATION_CHARS` from `sys.maxsize`) in `Agent.__init__`, and logged a single `WARNING` per truncation with `safe_log_text(tool_name)` and the dropped count (never the text); updated `test_limits_of_one_are_accepted` in `tests/test_agent.py` and added `tests/test_agent_observations.py` (7 tests); 42 targeted agent tests passed, ruff/format/mypy clean. Spec: `context/specs/23-bounded-observations.md`.
- `loop-guards` (2026-12-28): bounded `Agent.run` in `src/study_buddy/agent.py` to `max_iterations` (raising `MaxIterationsError` with history kept including last tool results), caught `ToolError` around `registry.execute` to return `Error: <message>` observations without retrying or stopping sibling calls, and rolled back `self._history` on `LLMError` while letting `ConfigError` propagate unchanged; added `tests/test_agent_guards.py` (11 tests); 553 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/22-loop-guards-and-error-handling.md`.
- `agent-loop-core` (2026-12-28): added `Agent` class in `src/study_buddy/agent.py` (validation of `system_prompt`, `max_iterations`, `max_observation_chars`, and blank input; read-only `history` tuple snapshot; send-time profile prefixing on the first user message only; sequential tool execution; atomic append of assistant tool requests + tool results; `start_turn()` once per user message); added `tests/test_agent.py` (18 tests with `FakeLLM` and `assert_history_valid`), ruff/format/mypy clean. Spec: `context/specs/21-agent-loop-core.md`.
- `llm-client` (2026-12-28): pinned `httpx==0.29.0` in `requirements.txt`; added `MAX_LLM_RESPONSE_BYTES` (5 MiB) in `src/study_buddy/config.py`; added `LLMClient`, `build_llm_client`, `quiet_http_client_loggers`, and `_GeminiLLMClient` in `src/study_buddy/llm.py` (trailing-slash stripping, `Accept-Encoding: identity`, `follow_redirects=False`, thought signature replay, surrogate replacement, strict reply parsing, duplicate/oversized ID rejection, invalid/`NaN`/huge/deep argument JSON kept raw, bounded streaming read, capped backoff/`Retry-After` retries, unchained errors); added `tests/test_llm.py` (17 tests), `docs/llm-provider.md`, and proxy note in `README.md`; ruff/format/mypy clean. Spec: `context/specs/20-llm-client.md`.
