# 11. Dated Facts in the Store

- **Roadmap source**: `spec-roadmap.md`, Sprint 2 > Task 2.6 (subtasks 2.6.1 to 2.6.2)
- **Branch**: `feature/dated-facts`
- **Estimate**: 3 h
- **Status**: Not started

## 1. Overview

This task adds an optional real date, `event_date`, to a memory and its database row.

Business value: the study buddy can tell an upcoming exam from a past one and put the next one first.

Relation to the roadmap: sixth task of Sprint 2. It needs specs 03, 07 and 05. The tools (roadmap task 3.5), the profile dates (4.6) and export (5.7) use it. Best built together with spec 07.

## 2. Goals and Non-Goals

**Goals**
- A date survives closing and reopening.
- Search and list return it.
- Facts without a date still work.

**Non-goals**
- Requiring a date for `exam_date` facts (roadmap task 3.5).
- Today's date, "(past)" marks and ordering (roadmap task 4.6).
- Reading dates out of fact text.
- Times, time zones, reminders or expiry.

## 3. Functional Requirements

**Field (subtask 2.6.1)**

1. `Memory` has `event_date: date | None`, defaulting to `None`.
2. The `memories` table has a nullable column holding `YYYY-MM-DD`.
3. `save` accepts `event_date`. A date and no date both come back unchanged.
4. A stored value that is not a valid date raises `MemoryStoreError` (inferred).

**Results (subtask 2.6.2)**

5. `search`, `active`, `list_all` and `versions` return `event_date`.
6. A replaced fact's date is never returned by `search` or `active`.
7. `tests/test_store.py` adds: both round trips, a past and a future date, a replaced dated fact and a bad stored value. `tests/test_models.py` adds the default.

## 4. Non-Functional Requirements

- **Safety**: the column is written with bound parameters.
- **Isolation**: tests use `tmp_path`.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Keep an exam date**
- Given a fact saved with 2027-01-14
- When the database is reopened
- Then search returns that date.

**US-2: Undated fact**
- Given a preference with no date
- When it is read
- Then the date is `None`.

**US-3: Moved exam**
- Given a new date that replaces an old one
- When searching
- Then only the new date appears.

## 6. Dependencies

- Spec 03: `Memory`. Spec 07: the store. Spec 05: the documented rule.
- Libraries: standard library (`datetime`).
- External: none.

## 7. Data Model and Key Entities

`Memory.event_date` and one column. Files changed: `models.py`, `store.py`, `tests/test_store.py`, `tests/test_models.py`.

## 8. Interface Contracts

```python
def save(
    self,
    text: str,
    category: Category,
    replaces_id: int | None = None,
    event_date: date | None = None,
) -> Memory: ...
```

## 9. Edge Cases and Error Handling

- **Impossible date** (30 February): cannot be built as a `date`. The tool rejects the text before the store is called.
- **A database made before this column**: not upgraded. Delete the development database (no migration is in scope).
- **Same text, different date**: `find_active_by_text` still finds the old one. Roadmap subtask 3.5.2 makes the tool compare the date too.

## 10. Open Questions and Assumptions

- **Assumption**: one date per fact. An exam over several days stores its first day.
- **Assumption**: any category may carry a date. Only `exam_date` will require one.
- **Assumption**: no real database exists yet, so no upgrade path is needed.

## 11. Milestones

1. **M1** (1.5 h): field, column and round trip (2.6.1).
2. **M2** (1 h): dates in results (2.6.2).
3. **M3** (0.5 h): remaining tests (2.6.2).
