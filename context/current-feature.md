# Current Feature: structured-logging

Spec: `context/specs/24-structured-logging.md` (roadmap Task 4.5). Branch: `feature/structured-logging`.

## Status

In Progress

## Goals

One `key=value` log line per agent step and per tool call, with no private text in any of them.

**Deliverables**

1. `src/study_buddy/agent.py`
   - INFO per model reply: `step=<n> requested_tools=<names>` (`none` for a final answer).
   - Per tool call: `tool_call name=<n> duration_ms=<int> ok=<true|false> result_chars=<int>`; INFO when ok.
   - `ToolError`: WARNING with `ok=false error=<type name>`.
   - `LLMError`: ERROR with `error=<type name>`, then the existing history rollback and re-raise.
   - Iteration bound: WARNING `error=MaxIterationsError iterations=<n>` before raising.
   - Truncation: keep one WARNING, reworked to `key=value` with an error type (for example `observation_truncated name=<n> error=Truncation dropped_chars=<n>`).
2. `src/study_buddy/tools/save_memory.py`
   - After a successful `store.save`: INFO `memory_saved id=<new>` plus ` replaced=<old>` only when replacing.
   - Never-store refusal: WARNING `save_refused reason=<label from find_sensitive>`.
3. `src/study_buddy/tools/search_memory.py`
   - INFO `memory_search ids=3,8 count=2`; empty result: WARNING `memory_search ids=none count=0`.
4. `tests/test_logging.py` (new), and update the exact truncation message asserted in `tests/test_agent_observations.py`.

**Key signatures (unchanged)**

- `Agent.run(self, user_input: str) -> str`, `Agent._truncate_observation(self, text: str, tool_name: str) -> str`
- `ToolRegistry.execute(name: str, arguments: dict[str, Any] | str) -> str`
- `make_save_memory(store, max_chars, max_saves) -> ToolFunction`, `make_search_memory(store, top_k, max_chars) -> ToolFunction`
- `safe_log_text(text: str) -> str`, `find_sensitive(text: str) -> str | None`
- `store.search(query, top_k)` returns `(Memory, score)` pairs; `store.save(...)` returns a `Memory` with `.id`

**Errors**: no new types and no change to how errors are surfaced. Log only `type(exc).__name__`, never `str(exc)`, `exc_info` or a traceback.

**Test scenarios** (`caplog` at DEBUG, `FakeLLM`, `FakeEmbedder`, `tmp_path` store)

- Save and replacement: IDs logged, fact text absent.
- Refusal of a fake key: `save_refused reason=api_key` at WARNING, key absent.
- Search with results and with none: IDs and count; empty is WARNING; query and fact text absent.
- Tool failure (`ok=false`, error type), API error (ERROR), iteration bound and truncation (WARNING).
- Hostile tool name (newline, spaces and `=`, a fake key, a fact): one line, logged as `unknown`.
- Across all of the above: no fact text, message text, argument values, fake key or absolute path in any record (check the fully formatted output, including `tmp_path`).

## Notes

- Argument values, `request.id`, queries and fact text are never logged.
- Tool names are model-written: only a registered name is logged (through `safe_log_text`); any other is logged as `unknown`. Replaces the quoting rule of spec requirement 6 (user decision after review, 2026-12-28): a made-up name could hold a key or a fact.
- Lazy `%s` formatting; no handlers, levels or `basicConfig` in any touched module (CLI is roadmap 5.2).
- `result_chars` is the length of the observation appended to history (after truncation). Inferred.
- `duration_ms` from `time.perf_counter()`.
- IDs are logged by the tools, not the agent (spec section 10, contradiction with coding-standards section 7).
- Only never-store refusals get `save_refused`. Duplicate, moved-date and save-limit replies show only as `tool_call` lines (spec requirement 2). Inferred.
- Library loggers: `embeddings.py` already disables `fastembed` (loguru) and sets `huggingface_hub` to CRITICAL; `llm.quiet_http_client_loggers` covers `httpx`. Verify, no change expected.

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `bounded-observations` (2026-12-28): bounded every tool observation (including `Error:` observations) in `src/study_buddy/agent.py` to `max_observation_chars` with the `... [truncated, N more characters]` marker counted inside the limit, validated the minimum limit (`_MIN_OBSERVATION_CHARS` from `sys.maxsize`) in `Agent.__init__`, and logged a single `WARNING` per truncation with `safe_log_text(tool_name)` and the dropped count (never the text); updated `test_limits_of_one_are_accepted` in `tests/test_agent.py` and added `tests/test_agent_observations.py` (7 tests); 42 targeted agent tests passed, ruff/format/mypy clean. Spec: `context/specs/23-bounded-observations.md`.
- `loop-guards` (2026-12-28): bounded `Agent.run` in `src/study_buddy/agent.py` to `max_iterations` (raising `MaxIterationsError` with history kept including last tool results), caught `ToolError` around `registry.execute` to return `Error: <message>` observations without retrying or stopping sibling calls, and rolled back `self._history` on `LLMError` while letting `ConfigError` propagate unchanged; added `tests/test_agent_guards.py` (11 tests); 553 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/22-loop-guards-and-error-handling.md`.
- `agent-loop-core` (2026-12-28): added `Agent` class in `src/study_buddy/agent.py` (validation of `system_prompt`, `max_iterations`, `max_observation_chars`, and blank input; read-only `history` tuple snapshot; send-time profile prefixing on the first user message only; sequential tool execution; atomic append of assistant tool requests + tool results; `start_turn()` once per user message); added `tests/test_agent.py` (18 tests with `FakeLLM` and `assert_history_valid`), ruff/format/mypy clean. Spec: `context/specs/21-agent-loop-core.md`.
- `llm-client` (2026-12-28): pinned `httpx==0.29.0` in `requirements.txt`; added `MAX_LLM_RESPONSE_BYTES` (5 MiB) in `src/study_buddy/config.py`; added `LLMClient`, `build_llm_client`, `quiet_http_client_loggers`, and `_GeminiLLMClient` in `src/study_buddy/llm.py` (trailing-slash stripping, `Accept-Encoding: identity`, `follow_redirects=False`, thought signature replay, surrogate replacement, strict reply parsing, duplicate/oversized ID rejection, invalid/`NaN`/huge/deep argument JSON kept raw, bounded streaming read, capped backoff/`Retry-After` retries, unchained errors); added `tests/test_llm.py` (17 tests), `docs/llm-provider.md`, and proxy note in `README.md`; ruff/format/mypy clean. Spec: `context/specs/20-llm-client.md`.
- `replacement-notice` (2026-12-28): updated `src/study_buddy/tools/save_memory.py` so a save with `replaces_id` replies `Saved memory {new_id} ({category}). Memory {old_id} is now outdated: do not use its value.` without echoing either memory's text; updated 3 exact-reply asserts in `tests/test_save_memory.py` (44 passed), ruff/format/mypy clean. Spec: `context/specs/19-replacement-notice.md`.
