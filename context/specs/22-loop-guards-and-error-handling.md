# 22. Loop Guards and Error Handling

- **Roadmap source**: `spec-roadmap.md`, Sprint 4 > Task 4.3 (subtasks 4.3.1 to 4.3.4)
- **Branch**: `feature/loop-guards`
- **Estimate**: 5 h
- **Status**: Not started

## 1. Overview

This task makes the loop always end and stops tool failures from crashing it.

Business value: a confused model cannot loop forever on your free quota, and a database error does not end the chat.

Relation to the roadmap: third task of Sprint 4. It needs spec 21. Logging (spec 24) builds on it, and the CLI maps the escaping errors to exit codes.

## 2. Goals and Non-Goals

**Goals**
- At most `MAX_ITERATIONS` model calls per message.
- Tool failures become observations.
- Model and setup failures reach the caller with a valid history.

**Non-goals**
- Retrying model calls (spec 20 does that).
- Exit codes and messages for the user (roadmap task 5.2).
- Undoing memory writes.

## 3. Functional Requirements

**Bound (subtask 4.3.1)**

1. After `MAX_ITERATIONS` model calls without a final answer, `run` raises `MaxIterationsError` with the count. The history keeps the messages so far.

**Tool errors (subtask 4.3.2)**

2. A `ToolError` becomes a tool result `Error: <message>`, and the loop continues.
3. Other requests in the same reply still run.
4. A failed call counts toward the bound and is not retried by the loop.

**Escaping errors (subtask 4.3.3)**

5. On `LLMError`, the history returns to what it was before this `run`, then the error is raised unchanged.
6. `ConfigError` passes through unchanged.
7. An LLM retry never runs a tool again.

**Tests (subtask 4.3.4)**

8. `tests/test_agent_guards.py` covers: a model that never stops, a tool raising, an unknown tool, malformed and schema-invalid arguments, an API error on the first and on a later call, the profile still sent after a rolled-back first message, and a valid history each time.

## 4. Non-Functional Requirements

- **Boundedness**: every `run` ends.
- **Safety**: no bare `except`.
- **Privacy**: error observations are the fixed tool messages.

## 5. User Stories

**US-1: Endless searcher**
- Given a model that only asks to search
- When `run` is called
- Then it stops after ten calls.

**US-2: Broken database**
- Given a tool that fails
- When the model calls it
- Then it receives `Error:` and can answer.

**US-3: API down**
- Given an API error
- When `run` is called
- Then the error is raised and the history is unchanged.

## 6. Dependencies

- Spec 21: the agent. Through it, specs 14 and 20.
- Libraries: standard library.
- External: none.

## 7. Data Model and Key Entities

No new types. Files: changes to `agent.py`, new `tests/test_agent_guards.py`.

## 8. Interface Contracts

`run` raises `MaxIterationsError`, `LLMError` and `ConfigError`. It does not raise `ToolError`.

## 9. Edge Cases and Error Handling

- **A memory saved before an API error**: it stays in the database, but the history forgets the call. Saying it again replies "already saved".
- **Stopped at the bound**: tools from the last reply have run, including saves.
- **A non-tool bug inside a handler**: the registry turns it into `ToolExecutionError`.
- **`Ctrl+C` during a tool**: not caught, and no half turn is stored.

## 10. Open Questions and Assumptions

- **Open**: after an API error, should the app tell you which facts were already saved? Recommended: yes, one line in the CLI (roadmap task 5.2). Not in this task.
- **Contradiction flagged**: `coding-standards.md` says the history is kept when the bound is hit. It says nothing about API errors. Requirement 5 follows project 04, which rolls back.

## 11. Milestones

1. **M1** (1 h): the bound (4.3.1).
2. **M2** (1.5 h): tool errors (4.3.2).
3. **M3** (1 h): escaping errors (4.3.3).
4. **M4** (1.5 h): tests (4.3.4).
