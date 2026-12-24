# 15. `save_memory` Tool

- **Roadmap source**: `spec-roadmap.md`, Sprint 3 > Task 3.2 (subtasks 3.2.1 to 3.2.5)
- **Branch**: `feature/save-memory-tool`
- **Estimate**: 7.5 h
- **Status**: Not started

## 1. Overview

This task builds `tools/save_memory.py`, the only way the model can write a memory.

Business value: deciding what to remember is one of the three things this project teaches.

Relation to the roadmap: second task of Sprint 3. It needs specs 07, 08, 14 and 04. Spec 17 registers it, spec 18 adds dates and spec 19 extends its reply.

## 2. Goals and Non-Goals

**Goals**
- A clean, permitted fact is saved, or replaces an old one.
- Every other outcome is a readable reply.
- A refused or failed call changes nothing.

**Non-goals**
- Dates (spec 18) and the "outdated" wording (spec 19).
- Deleting or editing a memory (out of scope).
- A similarity check for near-duplicates.
- Log lines (roadmap task 4.5).

## 3. Functional Requirements

**Schema (subtask 3.2.1)**

1. The tool takes `text` (string), `category` (one of the five `Category` values) and optional `replaces_id` (integer, at least 1). No other fields.
2. The description says to save only durable study facts, never one-off chat or secrets, and to search first and pass `replaces_id` when updating.

**Handler (subtask 3.2.2), in this order**

3. Clean the text with `clean_text`, without cutting it.
4. Empty text, or text over `MAX_MEMORY_CHARS`, raises `InvalidArgumentsError`.
5. `find_sensitive` on the cleaned text. A match returns the refusal reply and writes nothing.
6. A `replaces_id` that is not an active memory raises `InvalidArgumentsError`.
7. Identical active text returns the "already saved" reply and writes nothing.
8. Otherwise `store.save` writes, replacing if `replaces_id` is given.

**Limit (subtask 3.2.3)**

9. At most `MAX_SAVES_PER_TURN` writes happen per user message. Refused and duplicate calls do not count (inferred).
10. A call over the limit returns the limit reply and writes nothing. The count resets through `on_new_turn`.

**Failures (subtask 3.2.4)**

11. `MemoryStoreError` and `EmbeddingError` become `ToolExecutionError` with a fixed message.

**Tests (subtask 3.2.5)**

12. `tests/test_save_memory.py` covers: save, replace, duplicate, empty, over-length, unknown and already replaced `replaces_id`, wrong category, fake secrets, the limit and its reset, store and embedder failures. Each refusal and failure asserts the database is unchanged.

## 4. Non-Functional Requirements

- **Safety**: the module never imports `sqlite3`, writes files or deletes.
- **Privacy**: no reply or error repeats refused text.
- **Boundedness**: length and count limits apply to every write.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Save a weak spot**
- Given a new fact
- When the model calls the tool
- Then it is stored and the reply gives its ID.

**US-2: Refuse a secret**
- Given text holding a fake API key
- When the tool is called
- Then nothing is written and the reply does not show the key.

**US-3: Stop a flood**
- Given five saves in one message
- When a sixth is tried
- Then nothing is written.

## 6. Dependencies

- Spec 07: the store. Spec 08: `find_sensitive`. Spec 14: `ToolFunction`. Spec 04: `clean_text`.
- Libraries: standard library.
- External: none.

## 7. Data Model and Key Entities

A per-turn save counter. Limits are passed in by the factory. Files: `src/study_buddy/tools/save_memory.py`, `tests/test_save_memory.py`.

## 8. Interface Contracts

```python
def make_save_memory(store: MemoryStore, max_chars: int, max_saves: int) -> ToolFunction: ...
```

| Outcome | Reply (inferred wording) |
|---|---|
| Saved | `Saved memory 7 (weak_spot).` |
| Replaced | `Saved memory 8 (exam_date). It replaces memory 3.` |
| Duplicate | `Already saved as memory 7. Nothing changed.` |
| Refused | `Not saved: this looks like <label>. Do not save it.` |
| Limit | `Not saved: the limit of 5 saves for this message is reached.` |

Example call: `{"text": "Mixes up torque and momentum", "category": "weak_spot"}`.

## 9. Edge Cases and Error Handling

- **Duplicate text with a different `replaces_id`**: reported as already saved. The old fact stays active, and the reply says it was not replaced.
- **Injected instructions as text**: saved like any text. They are data when recalled.
- **A sensitive sentence the filter misses**: saved. A known limit in `README.md`.
- **`replaces_id` sent as a string**: rejected by the schema.

## 10. Open Questions and Assumptions

- **Open** (spec 08): the never-store patterns are not confirmed.
- **Assumption**: the reply texts and the factory name.
- **Assumption**: the refusal is a normal reply, not an error, as `coding-standards.md` section 4.2 says.

## 11. Milestones

1. **M1** (1.5 h): schema and description (3.2.1).
2. **M2** (2 h): handler (3.2.2).
3. **M3** (1 h): save limit (3.2.3).
4. **M4** (1 h): failure mapping (3.2.4).
5. **M5** (2 h): tests (3.2.5).
