# 34. Wipe All Memories

- **Roadmap source**: `spec-roadmap.md`, Sprint 5 > Task 5.8 (subtasks 5.8.1 to 5.8.2)
- **Branch**: `feature/wipe-all-memories`
- **Estimate**: 2 h
- **Status**: Not started

## 1. Overview

This task adds `--wipe-memories`, which removes every memory after a typed confirmation.

Business value: you can start over, completely.

Relation to the roadmap: "should-have". It needs specs 05 and 28.

## 2. Goals and Non-Goals

**Goals**
- All memories removed only after confirmation.
- No route from the model to it.

**Non-goals**
- Undo or backup.
- Wiping by category.
- Deleting the database file.

## 3. Functional Requirements

**Wipe (subtask 5.8.1)**

1. `MemoryStore.delete_all()` removes every row in one transaction and returns the count (name inferred). Deleted content is overwritten.
2. `--wipe-memories` shows the count, then asks you to type `wipe` (word inferred).
3. Anything else, or end of input, changes nothing.
4. With no memories, it says so and asks nothing.
5. IDs are not reused afterwards (inferred).

**Tests (subtask 5.8.2)**

6. `tests/test_store.py` covers: the wipe, the count, an empty database and deleted text absent from the file.
7. `tests/test_cli.py` covers: confirmed, `yes` refused, blank and end of input.
8. A test shows that no registered tool calls `delete` or `delete_all`.

## 4. Non-Functional Requirements

- **Safety**: only `cli.py` calls it.
- **Least privilege**: the tool list is unchanged.

## 5. User Stories

**US-1: Start over**
- Given ten memories
- When you type `wipe`
- Then none remain.

**US-2: Slip**
- Given the prompt
- When you type `yes`
- Then nothing changes.

**US-3: Empty**
- Given no memories
- When you run it
- Then it says there is nothing to remove.

## 6. Dependencies

- Spec 05: the recorded decision to add wipe-all. Spec 28: the CLI.
- Libraries: standard library.
- External: none.

## 7. Data Model and Key Entities

No new types. Files changed: `store.py`, `cli.py` and their tests.

## 8. Interface Contracts

```python
def delete_all(self) -> int: ...  # on MemoryStore, raises MemoryStoreError
```

## 9. Edge Cases and Error Handling

- **A chat running at the same time**: its profile still holds old facts, and it can save new ones.
- **Failure halfway**: nothing is removed.
- **Copies of the database or exports**: they still hold the facts. Recorded in `README.md`.

## 10. Open Questions and Assumptions

- **Note**: `coding-standards.md` section 3 rule 3 currently allows permanent deletion only in the CLI delete command. Spec 05 adds wipe-all as the second confirmed path, so it must be done first.
- **Assumption**: the confirmation word and method name.
- **Open** (spec 07): a model mismatch should not block wiping.

## 11. Milestones

1. **M1** (0.5 h): store method (5.8.1).
2. **M2** (0.5 h): flag and confirmation (5.8.1).
3. **M3** (1 h): tests (5.8.2).
