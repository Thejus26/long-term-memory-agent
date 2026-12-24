# 03. Shared Types and Offline Test Harness

- **Roadmap source**: `spec-roadmap.md`, Sprint 1 > Task 1.3 (subtasks 1.3.1 to 1.3.5)
- **Branch**: `feature/shared-types-and-test-harness`
- **Estimate**: 7.5 h
- **Status**: Not started

## 1. Overview

This task builds `models.py`, the data types the modules pass around, and the test tools: a scripted fake LLM, a deterministic fake embedder, a history checker and temporary-folder fixtures.

Business value: memory behavior across sessions can then be tested offline, for free and with the same result every run.

Relation to the roadmap: third task of Sprint 1. It needs spec 01. The embedding, store, registry, LLM client and agent tasks use it.

## 2. Goals and Non-Goals

**Goals**
- Shared, immutable types with no dependencies.
- A fake LLM that replays a script and records every call.
- A fake embedder whose rankings are predictable.
- A check that catches a broken message history.
- Fixtures that make a write outside the temporary database detectable.

**Non-goals**
- The `LLMClient` protocol (roadmap subtask 4.1.2) and `EmbeddingClient` protocol (2.1.2).
- `run_scripted`, which needs the `Agent` (roadmap task 4.2).
- `event_date` on `Memory` (roadmap task 2.6).
- Any storage or network code.

## 3. Functional Requirements

**Types (subtask 1.3.1)**

1. `models.py` defines `Category` with the values `goal`, `exam_date`, `weak_spot`, `subject` and `preference`.
2. `models.py` defines the frozen dataclasses in section 7: `Memory`, `Message`, `ToolRequest`, `ToolResult`, `ToolSchema` and `LLMResponse`.
3. `ToolRequest` has an optional `thought_signature`, kept unchanged for Gemini.
4. `models.py` imports only the standard library.

**Type tests (subtask 1.3.2)**

5. `tests/test_models.py` covers construction, equality, frozen fields and an unknown category raising `ValueError`.

**Fakes (subtask 1.3.3)**

6. `FakeLLM` returns its scripted `LLMResponse` objects in order and records the messages, tools and `system` text of every call as copies.
7. `FakeLLM` fails the test clearly when called after the script is used up (inferred).
8. A scripted entry may be an exception, which `FakeLLM` raises, so API errors can be tested (inferred).
9. `tests/fakes.py` has builders for a final answer, one tool request and several tool requests in one turn.
10. `FakeEmbedder` maps text to a fixed-length vector from a hashed bag of words. It uses `hashlib`, not `hash()`, which changes between Python runs.
11. `tests/test_fakes.py` shows the order and the recording, and that a related text scores higher than an unrelated one.

**History check (subtask 1.3.4)**

12. `assert_history_valid(messages)` fails when a tool request has no result, a result has a wrong ID, results are in a wrong order, a result has no request, or another message comes between a request and its results.
13. It has one test for each of those failures and one for a valid history.

**Fixtures (subtask 1.3.5)**

14. `tests/conftest.py` gives a database path inside `tmp_path` and a list of made-up study facts.
15. It creates an "outside" file beside the database folder and offers a way to assert it is unchanged.

## 4. Non-Functional Requirements

- **Isolation**: no network, no API key and no access to `data/`.
- **Reproducibility**: the same input gives the same fake output in every run.
- **Privacy**: all sample facts are made up.
- **Typing**: `mypy --strict` passes on `models.py`.

## 5. User Stories

**US-1: Script a conversation**
- Given a `FakeLLM` with a tool request then a final answer
- When a test calls it twice
- Then it gets both in order and can read what was sent.

**US-2: Catch a broken history**
- Given a history with two requests and one result
- When `assert_history_valid` runs
- Then the test fails and names the missing ID.

**US-3: Predictable ranking**
- Given facts about torque and about biology
- When they are compared with a torque question
- Then the torque fact scores higher.

## 6. Dependencies

- Spec 01: the environment and the package.
- Libraries: standard library, `pytest`.
- External: none.

## 7. Data Model and Key Entities

| Type | Fields |
|---|---|
| `Memory` | `id: int`, `text: str`, `category: Category`, `created_at: datetime`, `superseded_by: int \| None` |
| `Message` | `role` (`user`, `assistant`, `tool`), `content: str`, `tool_requests: tuple[ToolRequest, ...]`, `tool_call_id: str \| None` |
| `ToolRequest` | `id: str`, `name: str`, `arguments: dict[str, Any] \| str`, `thought_signature: str \| None` |
| `ToolResult` | `tool_call_id: str`, `content: str` |
| `ToolSchema` | `name: str`, `description: str`, `parameters: dict[str, Any]` |
| `LLMResponse` | `text: str`, `tool_requests: tuple[ToolRequest, ...]` |

The field names and types are inferred, except the category values and `thought_signature`. `arguments` stays a raw string when the model sends invalid JSON, so the registry can report it.

Files: `src/study_buddy/models.py`, `tests/fakes.py`, `tests/conftest.py`, `tests/test_models.py`, `tests/test_fakes.py`.

## 8. Interface Contracts

```python
class FakeLLM:
    calls: list[RecordedCall]

    def send(
        self, messages: Sequence[Message], tools: Sequence[ToolSchema], system: str
    ) -> LLMResponse: ...


class FakeEmbedder:
    def embed(self, text: str) -> list[float]: ...


def assert_history_valid(messages: Sequence[Message]) -> None: ...  # raises AssertionError
```

The `send` and `embed` signatures are assumed. Roadmap subtasks 4.1.2 and 2.1.2 own the protocols and update the fakes if they differ.

## 9. Edge Cases and Error Handling

- **Empty text**: `FakeEmbedder` returns a zero vector. The store must not divide by zero on it (noted for roadmap subtask 2.2.3).
- **Caller changes a list after a call**: the recorded call does not change.
- **Duplicate tool call IDs**: `assert_history_valid` fails.
- **Two texts with the same words**: they get the same vector, which gives a tie to test.

## 10. Open Questions and Assumptions

- **Assumption**: memory IDs are integers, matching `--delete-memory <id>` and SQLite.
- **Assumption**: `Memory` holds no embedding, because `models.py` is standard library only. The vector stays in `store.py`. `coding-standards.md` section 4.1 lists the embedding as part of a memory, which describes the stored row.
- **Assumption**: `created_at` is timezone-aware UTC.
- **Contradiction flagged**: `project-structure.md` lists `run_scripted` and `helpers.py` in the test folder, but no subtask of this task creates them. They are added when a test first needs them.

## 11. Milestones

1. **M1** (2.5 h): `models.py` and its tests (1.3.1, 1.3.2).
2. **M2** (2.5 h): fakes and builders (1.3.3).
3. **M3** (1.5 h): `assert_history_valid` (1.3.4).
4. **M4** (1 h): fixtures (1.3.5).
