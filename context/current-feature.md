# Current Feature: bounded-observations

## Status

In Progress

## Goals

Spec: `context/specs/23-bounded-observations.md` (roadmap Task 4.4, branch `feature/bounded-observations`).

**Deliverables**
1. `src/study_buddy/agent.py`: cut every tool observation to `max_observation_chars` before it goes into history.
   - A longer result ends with `... [truncated, N more characters]`; `N` is the number of original characters dropped.
   - Kept text plus marker is never longer than the limit (the marker counts toward it).
   - A result at or under the limit is unchanged; line breaks are kept.
   - Error observations (`Error: ...`) are cut the same way.
   - Each cut logs one `WARNING` with the tool name and the number dropped, never the text.
   - A limit too small for the marker raises `ValueError` in `Agent.__init__`.
2. `tests/test_agent_observations.py` (new).
3. `tests/test_agent.py`: update `test_limits_of_one_are_accepted`, which passes `max_observation_chars=1` and would now raise.

**Key signatures (existing, unchanged)**
- `Agent.__init__(self, llm: LLMClient, registry: ToolRegistry, *, system_prompt: str, max_iterations: int, max_observation_chars: int, profile: str | None = None) -> None`
- `Agent.run(self, user_input: str) -> str`: observations come from `registry.execute(request.name, request.arguments)` or `f"Error: {exc}"` on `ToolError`; both pass through the cut before `Message(role="tool", ...)`.
- `safe_log_text(text: str) -> str` in `src/study_buddy/logtext.py`.
- `MAX_OBSERVATION_CHARS = 8000` and `Settings.max_observation_chars` in `src/study_buddy/config.py`.

**Errors**: no new `StudyBuddyError` subclass. `ValueError` at construction only.

**Test scenarios** (`FakeLLM`, fake tools)
- Under the limit and exactly at it: stored unchanged, no warning.
- One over the limit: cut, length within the limit, `N` equals the characters actually dropped.
- Very long result (digit count of `N` grows): same checks.
- Line breaks survive in the kept part.
- Long `Error:` observation is cut.
- History and the next LLM request hold the cut text.
- Warning names the tool and the count, and contains none of the result text.
- Smallest accepted limit works; one below it raises `ValueError`.

## Notes

- No new public method, type or dependency. `agent.py` needs a module `logger`.
- The tool name in the warning comes from the model, so pass it through `safe_log_text`.
- Do not reuse `clean_text`: it removes line breaks.
- Smallest limit (inferred): the marker's length with a `sys.maxsize` count, so any result fits. `N` changes the marker length, so work out the kept length and `N` together.
- Unlike project 04, the marker counts inside the limit.
- Text that imitates the marker is left as it is. A cut inside a result line is allowed.
- Out of scope: cutting user messages or model replies, capping past turns (spec 26), summarizing.

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `loop-guards` (2026-12-28): bounded `Agent.run` in `src/study_buddy/agent.py` to `max_iterations` (raising `MaxIterationsError` with history kept including last tool results), caught `ToolError` around `registry.execute` to return `Error: <message>` observations without retrying or stopping sibling calls, and rolled back `self._history` on `LLMError` while letting `ConfigError` propagate unchanged; added `tests/test_agent_guards.py` (11 tests); 553 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/22-loop-guards-and-error-handling.md`.
- `agent-loop-core` (2026-12-28): added `Agent` class in `src/study_buddy/agent.py` (validation of `system_prompt`, `max_iterations`, `max_observation_chars`, and blank input; read-only `history` tuple snapshot; send-time profile prefixing on the first user message only; sequential tool execution; atomic append of assistant tool requests + tool results; `start_turn()` once per user message); added `tests/test_agent.py` (18 tests with `FakeLLM` and `assert_history_valid`), ruff/format/mypy clean. Spec: `context/specs/21-agent-loop-core.md`.
- `llm-client` (2026-12-28): pinned `httpx==0.29.0` in `requirements.txt`; added `MAX_LLM_RESPONSE_BYTES` (5 MiB) in `src/study_buddy/config.py`; added `LLMClient`, `build_llm_client`, `quiet_http_client_loggers`, and `_GeminiLLMClient` in `src/study_buddy/llm.py` (trailing-slash stripping, `Accept-Encoding: identity`, `follow_redirects=False`, thought signature replay, surrogate replacement, strict reply parsing, duplicate/oversized ID rejection, invalid/`NaN`/huge/deep argument JSON kept raw, bounded streaming read, capped backoff/`Retry-After` retries, unchained errors); added `tests/test_llm.py` (17 tests), `docs/llm-provider.md`, and proxy note in `README.md`; ruff/format/mypy clean. Spec: `context/specs/20-llm-client.md`.
- `replacement-notice` (2026-12-28): updated `src/study_buddy/tools/save_memory.py` so a save with `replaces_id` replies `Saved memory {new_id} ({category}). Memory {old_id} is now outdated: do not use its value.` without echoing either memory's text; updated 3 exact-reply asserts in `tests/test_save_memory.py` (44 passed), ruff/format/mypy clean. Spec: `context/specs/19-replacement-notice.md`.
- `dates-in-memory-tools` (2026-12-28): added `event_date` (`YYYY-MM-DD`, required for `exam_date`) validation and moved-date refusal/supersede handling in `src/study_buddy/tools/save_memory.py`; formatted dated lines in `src/study_buddy/tools/search_memory.py` as `[id] category YYYY-MM-DD (saved YYYY-MM-DD): text`; updated and added tests in `tests/test_save_memory.py` and `tests/test_search_memory.py`; 458 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/18-dates-in-the-memory-tools.md`.
