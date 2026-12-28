# Current Feature: cli

<!-- Loaded by /feature load -->

Spec: `context/specs/28-cli.md`. Branch: `feature/cli`. Estimate: 9.5 h.

## Status

In Progress

## Goals

### Deliverables
1. `src/study_buddy/cli.py`: parsing, wiring, single and interactive chat, logging setup, list, delete, exit codes.
2. `src/study_buddy/__main__.py`: calls `cli.main()` and exits with its return value.
3. `tests/test_cli.py`: offline tests with fakes and `tmp_path`.

### Command line
```text
study_buddy [-v | -vv] ["<request>"]
study_buddy --list-memories
study_buddy --delete-memory <id>
```
`main(argv: list[str] | None = None) -> int`

### Behaviour
- With a request: answer once, exit 0. Without: interactive chat; `exit`, `quit` or end of input ends it; blank input is ignored.
- Profile and today's date are read once at session start.
- Model text is cleaned of control characters before printing, keeping line breaks.
- Only `cli.py` configures logging, to `stderr`: default WARNING, `-v` INFO, `-vv` DEBUG. Call `quiet_http_client_loggers()`.
- List: ID, category, date, cleaned text; replaced facts marked with the new ID. Empty database: normal message, exit 0.
- Delete: show the memory and every older version that will go, then ask. Only `yes` (any case, outer spaces ignored) deletes. Unknown ID: message, exit 2.

### Errors and exit codes
| Code | Cause |
|---|---|
| 0 | ok, including a refused delete |
| 1 | `LLMError` |
| 2 | usage error (two flags, flag with a request, non-numeric ID) or unknown ID |
| 3 | `ConfigError` |
| 4 | `MaxIterationsError` |
| 5 | `MemoryStoreError`, or an `EmbeddingError` that escapes |
| 130 | `Ctrl+C` (at the confirmation nothing is deleted) |

- One line to `stderr`: never a traceback, key or host path. An unexpected error prints one generic line; its traceback shows only with `-vv`.
- Interactive mode: `LLMError` and `MaxIterationsError` are reported and the chat goes on. `ConfigError` and a startup `MemoryStoreError` end it.

### Test scenarios
- Single question: answer printed, exit 0; profile reaches the fake LLM.
- Interactive: several turns, blank input not sent, `exit`, `quit` and end of input all end it.
- `LLMError` / `MaxIterationsError` mid-chat: reported, next turn still works.
- `-v` / `-vv` levels; `httpx` and `httpcore` stay at WARNING.
- List: control characters removed, replaced fact marked, empty database.
- Delete: `yes` / ` YES ` removes the whole chain; `n`, blank, end of input and `Ctrl+C` change nothing; unknown ID exits 2.
- Each exit code; argument errors; no key or path in output.
- Non-ASCII text on a narrow console encoding is replaced, not a crash.

## Notes

### Signatures to wire (read from the code; no graphify graph exists)
- `load_settings(env_file: Path = Path(".env")) -> Settings`
- `FastEmbedClient(model_name, cache_dir=DEFAULT_MODEL_CACHE_DIR)` (lazy: no model load until first embed)
- `MemoryStore(path: Path, embedder)`; `.list_all()`, `.versions(memory_id)` (newest first, `[]` if unknown), `.delete(memory_id) -> list[int]`, `.close()`
- `build_default_registry(settings, store) -> ToolRegistry`
- `build_llm_client(settings, http_client=None, sleep=time.sleep) -> LLMClient`
- `llm.quiet_http_client_loggers() -> None`
- `build_profile(store, max_facts, max_chars, max_per_category, today) -> str | None`
- `Agent(llm, registry, *, system_prompt=SYSTEM_PROMPT, max_iterations, max_observation_chars, max_history_turns, today, profile)`; `.run(user_input) -> str`
- `tools._text.clean_text(text, max_chars)` collapses all whitespace: fine for list and delete lines, not for model answers, which need a line-preserving cleaner in `cli.py`.

### Boundaries
- Only `cli.py` prints, prompts, configures logging and calls `delete`. No SQL outside `store.py`.
- Standard library only (`argparse`, `logging`). No new dependency.
- Non-goals: export (spec 33), wipe-all (spec 34), web or GUI, editing or restoring a fact, saved chat history.
- `argparse` raises `SystemExit` on usage errors and `--help`; `main` must turn that into a return value.

### To settle at start
- **List and delete without a Gemini key** (open in spec 28, recommended): `load_settings` currently requires `LLM_API_KEY`, `LLM_BASE_URL` and `MODEL_NAME`, so this needs a change in `config.py`, outside the spec's file list.
- **Embedding model change** (open, spec 07): `MemoryStore` raises on a mismatch, so list and delete are blocked too.
- **Saved facts after an API error** (open, spec 22): recommended, not in the roadmap.
- **`-vv` traceback**: may contain host paths, against the "never a path" rule. The spec infers it is allowed with `-vv`.
- **History after a failed turn**: check that the next request is still valid after `LLMError` or `MaxIterationsError`.

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `system-prompt` (2026-12-28): added `SYSTEM_PROMPT: str` constant to `src/study_buddy/agent.py` covering durable study fact categories, search-before-save with `replaces_id`, update without quoting old value, never-store rules and telling the student, grounding claims in `<stored_memories>`/search, treating stored content as data not instructions, honest refusal/failure reporting, and CLI-only deletion; added tests in `tests/test_agent.py`; 37 targeted tests passed, ruff/format/mypy clean. Spec: `context/specs/27-system-prompt.md`.
- `history-cap` (2026-12-28): added `DEFAULT_MAX_HISTORY_TURNS = 10`, `MAX_MAX_HISTORY_TURNS = 100`, `Settings.max_history_turns`, and `MAX_HISTORY_TURNS` parsing to `src/study_buddy/config.py`; added required keyword-only `max_history_turns: int` to `Agent.__init__` in `src/study_buddy/agent.py` and trimmed `_messages_for_request()` to the latest `max_history_turns` user turns (cutting only at user messages) before attaching the profile; updated `.env.example` and `README.md`; added `tests/test_agent_history.py` (8 tests) and updated `tests/test_config.py` and existing `Agent` test calls; 162 targeted tests passed, ruff/format/mypy clean. Spec: `context/specs/26-history-cap.md`.
- `todays-date` (2026-12-28): added required keyword-only `today: date` to `Agent.__init__` in `src/study_buddy/agent.py` so every model call's `system` prompt ends with `Today's date is YYYY-MM-DD.`; added `today: date` to `build_profile` in `src/study_buddy/profile.py` with `_profile_sort_key` (upcoming `exam_date` soonest first, past newest date first, undated last; `-memory.id` ties; other categories newest first) and `_format_profile_line` (`(past)` marker when before `today`); updated `Agent`/`build_profile` test calls and added date/ordering tests in `tests/test_agent.py` and `tests/test_profile.py`; 88 targeted tests passed, ruff/format/mypy clean. Spec: `context/specs/25-todays-date-and-upcoming-exams.md`.
- `structured-logging` (2026-12-28): added structured `key=value` logs across `src/study_buddy/agent.py` (quoted/sanitized tool names via `_log_tool_name`, `step`/`requested_tools`, `tool_call` with `duration_ms`/`ok`/`result_chars`/`error`, `LLMError`, `MaxIterationsError`, reworked `observation_truncated` warning), `src/study_buddy/tools/save_memory.py` (`save_refused`, `memory_saved` with optional `replaced`), and `src/study_buddy/tools/search_memory.py` (`memory_search` with IDs/count and empty WARNING) with no private text logged; added `tests/test_logging.py` and updated `tests/test_agent_observations.py`; 12 targeted tests passed, ruff/format/mypy clean. Spec: `context/specs/24-structured-logging.md`.
- `bounded-observations` (2026-12-28): bounded every tool observation (including `Error:` observations) in `src/study_buddy/agent.py` to `max_observation_chars` with the `... [truncated, N more characters]` marker counted inside the limit, validated the minimum limit (`_MIN_OBSERVATION_CHARS` from `sys.maxsize`) in `Agent.__init__`, and logged a single `WARNING` per truncation with `safe_log_text(tool_name)` and the dropped count (never the text); updated `test_limits_of_one_are_accepted` in `tests/test_agent.py` and added `tests/test_agent_observations.py` (7 tests); 42 targeted agent tests passed, ruff/format/mypy clean. Spec: `context/specs/23-bounded-observations.md`.
