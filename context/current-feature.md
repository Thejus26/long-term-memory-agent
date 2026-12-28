# Current Feature

## Status

Not Started

## Goals

<!-- Measurable criteria and deliverables for the active feature. -->

## Notes

<!-- Design constraints, module boundaries, API behavior, or tool-schema requirements. -->

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `loop-guards` (2026-12-28): bounded `Agent.run` in `src/study_buddy/agent.py` to `max_iterations` (raising `MaxIterationsError` with history kept including last tool results), caught `ToolError` around `registry.execute` to return `Error: <message>` observations without retrying or stopping sibling calls, and rolled back `self._history` on `LLMError` while letting `ConfigError` propagate unchanged; added `tests/test_agent_guards.py` (11 tests); 553 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/22-loop-guards-and-error-handling.md`.
- `agent-loop-core` (2026-12-28): added `Agent` class in `src/study_buddy/agent.py` (validation of `system_prompt`, `max_iterations`, `max_observation_chars`, and blank input; read-only `history` tuple snapshot; send-time profile prefixing on the first user message only; sequential tool execution; atomic append of assistant tool requests + tool results; `start_turn()` once per user message); added `tests/test_agent.py` (18 tests with `FakeLLM` and `assert_history_valid`), ruff/format/mypy clean. Spec: `context/specs/21-agent-loop-core.md`.
- `llm-client` (2026-12-28): pinned `httpx==0.29.0` in `requirements.txt`; added `MAX_LLM_RESPONSE_BYTES` (5 MiB) in `src/study_buddy/config.py`; added `LLMClient`, `build_llm_client`, `quiet_http_client_loggers`, and `_GeminiLLMClient` in `src/study_buddy/llm.py` (trailing-slash stripping, `Accept-Encoding: identity`, `follow_redirects=False`, thought signature replay, surrogate replacement, strict reply parsing, duplicate/oversized ID rejection, invalid/`NaN`/huge/deep argument JSON kept raw, bounded streaming read, capped backoff/`Retry-After` retries, unchained errors); added `tests/test_llm.py` (17 tests), `docs/llm-provider.md`, and proxy note in `README.md`; ruff/format/mypy clean. Spec: `context/specs/20-llm-client.md`.
- `replacement-notice` (2026-12-28): updated `src/study_buddy/tools/save_memory.py` so a save with `replaces_id` replies `Saved memory {new_id} ({category}). Memory {old_id} is now outdated: do not use its value.` without echoing either memory's text; updated 3 exact-reply asserts in `tests/test_save_memory.py` (44 passed), ruff/format/mypy clean. Spec: `context/specs/19-replacement-notice.md`.
- `dates-in-memory-tools` (2026-12-28): added `event_date` (`YYYY-MM-DD`, required for `exam_date`) validation and moved-date refusal/supersede handling in `src/study_buddy/tools/save_memory.py`; formatted dated lines in `src/study_buddy/tools/search_memory.py` as `[id] category YYYY-MM-DD (saved YYYY-MM-DD): text`; updated and added tests in `tests/test_save_memory.py` and `tests/test_search_memory.py`; 458 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/18-dates-in-the-memory-tools.md`.
