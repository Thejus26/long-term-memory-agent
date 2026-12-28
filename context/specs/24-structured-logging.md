# 24. Structured Logging

- **Roadmap source**: `spec-roadmap.md`, Sprint 4 > Task 4.5 (subtasks 4.5.1 to 4.5.2)
- **Branch**: `feature/structured-logging`
- **Estimate**: 3 h
- **Status**: Not started

## 1. Overview

This task adds log lines for each step and tool call, and tests that private text never reaches them.

Business value: you can see what was saved and why something was refused, without your facts ending up in a log.

Relation to the roadmap: fifth task of Sprint 4. It needs specs 22 and 04. The CLI (roadmap task 5.2) sets the log level.

## 2. Goals and Non-Goals

**Goals**
- One line per step and per tool call.
- Refusals and failures at WARNING.
- No memory text, messages, argument values, keys or host paths.

**Non-goals**
- Configuring handlers (the CLI).
- Writing log files or tracing services.
- The client's attempt lines (spec 20).

## 3. Functional Requirements

**Lines (subtask 4.5.1)**

1. The agent logs at INFO: the step number and requested tool names, and for each call the name, duration, outcome and result length.
2. `save_memory` logs the saved ID and any replaced ID. A refusal logs the never-store label at WARNING.
3. `search_memory` logs the result IDs and count. An empty result is a WARNING.
4. Tool failures, hitting the bound and truncation are WARNING with the error type. API failures are ERROR.
5. Argument values are never logged.
6. Model-written names go through `safe_log_text` and are quoted when they hold spaces or `=`, so they cannot forge a field.
7. Messages use lazy `%s` formatting, and no module configures logging.

**Tests (subtask 4.5.2)**

8. `tests/test_logging.py` uses `caplog` at DEBUG and covers: a save, a refusal, a search, a failure, an API error and a hostile tool name. It asserts that fact text, message text, a fake key and absolute paths never appear.

## 4. Non-Functional Requirements

- **Privacy**: requirement 8 holds at every level.
- **Clarity**: lines use `key=value`.

## 5. User Stories

**US-1: See a save**
- Given `-v`
- When a fact is saved
- Then the log shows its ID only.

**US-2: See a refusal**
- Given a fake secret
- When it is refused
- Then the log shows the kind, not the text.

**US-3: Hostile name**
- Given a tool name with a newline
- When it is logged
- Then it stays on one line.

## 6. Dependencies

- Spec 22: the guarded loop. Spec 04: `safe_log_text`. It also changes the tools from specs 15 and 16.
- Libraries: standard library (`logging`).
- External: none.

## 7. Data Model and Key Entities

No new types. Files changed: `agent.py`, `tools/save_memory.py`, `tools/search_memory.py`, `tests/test_logging.py`.

## 8. Interface Contracts

```text
step=1 requested_tools=save_memory
memory_saved id=8 replaced=3
tool_call name=save_memory duration_ms=12 ok=true result_chars=74
save_refused reason=api_key
```

The format is inferred.

## 9. Edge Cases and Error Handling

- **Exceptions**: only the type name is logged, never `str(exc)` or a traceback.
- **Library loggers**: `httpx` is quieted by spec 20. `fastembed` may log download paths at INFO, which `-v` would show. Check and quiet it if so.

## 10. Open Questions and Assumptions

- **Contradiction flagged**: `coding-standards.md` section 7 logs memory IDs in the agent's line, but the agent only gets text back from a tool. The tools log the IDs instead.
- **Assumption**: the line format.
- **Changed after review**: requirement 6 is replaced. Only registered tool names are logged; any other is `unknown`, because a made-up name could hold a key or a fact. No quoting is needed.

## 11. Milestones

1. **M1** (1.5 h): log lines (4.5.1).
2. **M2** (1 h): privacy tests (4.5.2).
3. **M3** (0.5 h): hostile-name and library-logger checks (4.5.2).
