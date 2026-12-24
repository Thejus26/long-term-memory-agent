# 18. Dates in the Memory Tools

- **Roadmap source**: `spec-roadmap.md`, Sprint 3 > Task 3.5 (subtasks 3.5.1 to 3.5.3)
- **Branch**: `feature/dates-in-memory-tools`
- **Estimate**: 3.5 h
- **Status**: Not started

## 1. Overview

This task lets `save_memory` record an exam's date and lets `search_memory` show it.

Business value: stale exam dates are the main risk you named. A real date can be compared with today.

Relation to the roadmap: fifth task of Sprint 3. It needs specs 11, 15 and 16. Roadmap tasks 4.6 and 5.9 use the dates.

## 2. Goals and Non-Goals

**Goals**
- An `exam_date` fact always has a valid date.
- A moved date is never mistaken for a duplicate.
- Search results show the date.

**Non-goals**
- Giving the model today's date and "(past)" marks (roadmap task 4.6).
- Reading a date out of the fact text.
- Reminders, times or expiry.

## 3. Functional Requirements

**Schema (subtask 3.5.1)**

1. `save_memory` gains `event_date` (string, `YYYY-MM-DD`).
2. It is required when `category` is `exam_date`, and allowed for the others.
3. A missing, badly shaped or impossible date raises `InvalidArgumentsError` and writes nothing.

**Same text, new date (subtask 3.5.2)**

4. "Already saved" needs the same text and the same date.
5. With `replaces_id`, the same text with a new date is saved and replaces the old memory.
6. Without `replaces_id`, when active text matches but the date differs, nothing is written. The reply names the existing ID and date and asks for `replaces_id` if the exam moved, or different wording if it is another exam (assumed, see section 10).

**Results (subtask 3.5.3)**

7. A dated result line shows the date. An undated line is unchanged.
8. `find_sensitive` does not refuse a dated fact.
9. `tests/test_save_memory.py` adds: exam without a date, `2027-02-30`, another date format, a moved date with and without `replaces_id`, and the same text and date. `tests/test_search_memory.py` adds dated and undated lines.

## 4. Non-Functional Requirements

- **Safety**: the date is parsed, never used as raw text in a query.
- **Honesty**: the model is told when nothing was written.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Save an exam**
- Given an exam on 14 January 2027
- When it is saved with its date
- Then search shows the date.

**US-2: Exam moved**
- Given that memory
- When the same text is saved with a new date and its ID
- Then only the new date is recalled.

**US-3: Missing date**
- Given an `exam_date` call with no date
- When it runs
- Then nothing is written.

## 6. Dependencies

- Spec 11: `event_date` in the store. Spec 15 and spec 16: the tools.
- Libraries: standard library (`datetime`).
- External: none.

## 7. Data Model and Key Entities

No new types. Files changed: `tools/save_memory.py`, `tools/search_memory.py` and their tests.

## 8. Interface Contracts

Example call: `{"text": "Physics exam", "category": "exam_date", "event_date": "2027-01-14"}`.

| Outcome | Reply (inferred wording) |
|---|---|
| Same text, new date, no ID | `Not saved: memory 3 has this text with date 2027-01-14. Pass replaces_id=3 if it moved, or use different wording.` |
| Dated result | `[8] exam_date 2027-01-21 (saved 2026-12-24): Physics exam` |

## 9. Edge Cases and Error Handling

- **A past date**: accepted. It is kept and marked later.
- **A date without a year in chat**: the model must choose the year. It needs today's date (task 4.6).
- **Two exams with the same wording**: refused by requirement 6 until the wording differs.
- **A leap day in a common year**: impossible date, refused.

## 10. Open Questions and Assumptions

- **Open**: requirement 6 is my proposal. Subtask 3.5.2 only says to treat a new date as an update. Replacing automatically could silently hide a second exam, and saving both could leave a stale date active.
- **Assumption**: `find_active_by_text` returns at most one match, which requirement 6 keeps true.

## 11. Milestones

1. **M1** (1.5 h): schema and validation (3.5.1).
2. **M2** (1 h): same text with a new date (3.5.2).
3. **M3** (1 h): results and tests (3.5.3).
