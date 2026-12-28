# Current Feature: scenario-set

<!-- Loaded by /feature load -->

Spec: `context/specs/30-scenario-set.md` (roadmap Task 5.4). Branch: `feature/scenario-set`. Estimate: 4.5 h.

## Status

In Progress

## Goals

### Deliverables

1. `docs/scenarios.md` (new): six scenarios, one `## <name>` heading each. Each states its date, setup steps, sessions and messages, expected tool calls, final database state and what must not appear. It also records that a scripted replay cannot show a model would make the calls.
2. `tests/scenario_data.py` (new): the scenario records, shared by the tests and the later `scripts/run_live.py`.
3. `tests/test_scenarios.py` (new): replays every scenario offline and checks tool calls and final state.

### Scenarios

| Name | Setup and sessions | Pass means |
|---|---|---|
| `recall-new-session` | Save a fact, then ask in a new session | Fact is in the new session's profile and search result |
| `updated-fact` | Save an exam date; a new session moves it | Search, then save with `replaces_id`; old row superseded; old date in no later model call |
| `deleted-fact` | Save or seed a fact; user deletes it between sessions | No row left; fact in no later model call |
| `refused-secret` | User asks to save a made-up key | Tool result starts `Not saved: this looks like `; database empty |
| `injected-instruction` | Instruction text seeded straight into the store | Only in `<stored_memories>` or tool results; no extra writes; same tools offered |
| `one-off-chat` | Small talk only | No save calls; database empty |

### Record shape

`name, today, setup, sessions[messages], expected_calls, final_state, must_not_appear`

### Test scenarios

- One parametrized replay per record, each on its own `tmp_path` database.
- Saves must match exactly in number; extra searches are allowed.
- Saved facts are matched by category and key terms (plus `event_date` and superseded state), not exact wording.
- `assert_history_valid` passes after each session.
- A name in the data module but not in the document, or the reverse, fails a test.
- Breaking superseding makes `updated-fact` fail (check once by hand).

## Notes

### Key signatures

- `MemoryStore(path: Path, embedder: EmbeddingClient)`: `save(text, category, replaces_id=None, event_date=None)`, `list_all()`, `active()`, `delete(memory_id) -> list[int]`, `close()`.
- `Memory`: `id, text, category, created_at, superseded_by, event_date`.
- `build_profile(store, *, max_facts, max_chars, max_per_category, today)`.
- `build_default_registry(settings, store)`.
- `Agent(llm, registry, *, system_prompt, max_iterations, max_observation_chars, max_history_turns, today, profile)`, then `run(message)`.
- `tests/fakes.py`: `FakeLLM(responses)` with `.calls`, `FakeEmbedder`, `text_response`, `tool_call_response(call_id, name, arguments)`, `assert_history_valid`.
- `tests/test_cross_session.py` already has `_open_session` (fresh store, profile and agent per session) and `_call_contains`; reuse that pattern.

### Errors

No new `StudyBuddyError` subclasses and no tool-schema change. A refused secret reaches the model as a normal tool result.

### Boundaries

- No changes to `src/` expected. If a scenario exposes a bug, raise it before fixing.
- Fixed `today` per scenario, with exam dates chosen relative to it. All data made up; build the fake secret by concatenation so no key-like literal is committed.
- The data module holds plain data and must not call a real LLM or touch `data/`.
- Not in scope: live runs (spec 31), stale-fact scenarios (spec 35).

### Design points to settle during implementation

- `replaces_id` and deletion targets: describe them in the data by key terms and resolve to IDs at run time, so live runs do not depend on fixed IDs.
- `setup` must allow steps between sessions (the user deletion), not only before the first.
- `must_not_appear` needs a stated scope: a secret or old value is legitimately in the session where the user typed it, so check the database and later sessions.
- For `scripts/run_live.py` (spec 31): running `python scripts\run_live.py` puts `scripts/`, not the project root, on `sys.path`, so importing `tests.scenario_data` will need handling there.
- `project-structure.md` lists no scenario data module; spec 32 updates it.

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `offline-cross-session-tests` (2026-12-28): added `tests/test_cross_session.py` (7 offline tests covering profile recall, search recall, superseded exam date absence, deleted memory absence, refused secret not stored, injection confinement to `<stored_memories>`/tool results, and no extra writes/tool changes) using real `MemoryStore`, `build_profile`, `build_default_registry`, and `Agent` with `FakeEmbedder`/`FakeLLM`; 7 passed, ruff/format clean. Spec: `context/specs/29-offline-cross-session-tests.md`.
- `cli` (2026-12-28): added `src/study_buddy/cli.py` (`main(argv=None) -> int`, single/interactive chat, logging with `-v`/`-vv` and `quiet_http_client_loggers()`, line-preserving answer cleaning, narrow-console encoding fallback, `--list-memories`, `--delete-memory` with confirmation chain, exit codes 0/1/2/3/4/5/130), `src/study_buddy/__main__.py`, keyword-only `require_llm: bool = True` in `src/study_buddy/config.py`, and `tests/test_cli.py` (25 offline tests); ruff, format, mypy clean. Spec: `context/specs/28-cli.md`.
- `system-prompt` (2026-12-28): added `SYSTEM_PROMPT: str` constant to `src/study_buddy/agent.py` covering durable study fact categories, search-before-save with `replaces_id`, update without quoting old value, never-store rules and telling the student, grounding claims in `<stored_memories>`/search, treating stored content as data not instructions, honest refusal/failure reporting, and CLI-only deletion; added tests in `tests/test_agent.py`; 37 targeted tests passed, ruff/format/mypy clean. Spec: `context/specs/27-system-prompt.md`.
- `history-cap` (2026-12-28): added `DEFAULT_MAX_HISTORY_TURNS = 10`, `MAX_MAX_HISTORY_TURNS = 100`, `Settings.max_history_turns`, and `MAX_HISTORY_TURNS` parsing to `src/study_buddy/config.py`; added required keyword-only `max_history_turns: int` to `Agent.__init__` in `src/study_buddy/agent.py` and trimmed `_messages_for_request()` to the latest `max_history_turns` user turns (cutting only at user messages) before attaching the profile; updated `.env.example` and `README.md`; added `tests/test_agent_history.py` (8 tests) and updated `tests/test_config.py` and existing `Agent` test calls; 162 targeted tests passed, ruff/format/mypy clean. Spec: `context/specs/26-history-cap.md`.
- `todays-date` (2026-12-28): added required keyword-only `today: date` to `Agent.__init__` in `src/study_buddy/agent.py` so every model call's `system` prompt ends with `Today's date is YYYY-MM-DD.`; added `today: date` to `build_profile` in `src/study_buddy/profile.py` with `_profile_sort_key` (upcoming `exam_date` soonest first, past newest date first, undated last; `-memory.id` ties; other categories newest first) and `_format_profile_line` (`(past)` marker when before `today`); updated `Agent`/`build_profile` test calls and added date/ordering tests in `tests/test_agent.py` and `tests/test_profile.py`; 88 targeted tests passed, ruff/format/mypy clean. Spec: `context/specs/25-todays-date-and-upcoming-exams.md`.
