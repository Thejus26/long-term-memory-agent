# 19. Say Clearly When a Fact Was Replaced

- **Roadmap source**: `spec-roadmap.md`, Sprint 3 > Task 3.6 (subtasks 3.6.1 to 3.6.1)
- **Branch**: `feature/replacement-notice`
- **Estimate**: 1 h
- **Status**: Not started

## 1. Overview

This task changes the reply `save_memory` gives after a replacement, so the model knows the old value is outdated.

Business value: the old value is still in the current chat and profile block. The model must not quote it again.

Relation to the roadmap: sixth task of Sprint 3. It needs spec 15. It is "should-have".

## 2. Goals and Non-Goals

**Goals**
- The reply names the replaced ID as outdated.

**Non-goals**
- Removing old text from the chat history or profile block.
- Repeating the old value.
- Changing the system prompt (roadmap task 5.1).

## 3. Functional Requirements

**Reply (subtask 3.6.1)**

1. After a replacement, the reply gives the new ID and category, then says the replaced ID is outdated and its value must not be used.
2. The reply does not include the old or new text.
3. A save without `replaces_id` keeps its reply from spec 15.
4. `tests/test_save_memory.py` asserts the old ID is marked outdated after a replacement, and that a plain save says nothing of the kind.

## 4. Non-Functional Requirements

- **Clarity**: one short reply.
- **Privacy**: no memory text in it.

## 5. User Stories

**US-1: Moved exam**
- Given memory 3 is replaced
- When the reply comes back
- Then it says memory 3 is outdated.

**US-2: New fact**
- Given a new fact
- When it is saved
- Then no outdated notice appears.

## 6. Dependencies

- Spec 15: `save_memory`.
- Libraries: standard library.
- External: none.

## 7. Data Model and Key Entities

No new types. Files changed: `tools/save_memory.py`, `tests/test_save_memory.py`.

## 8. Interface Contracts

`Saved memory 8 (exam_date). Memory 3 is now outdated: do not use its value.` (inferred wording)

## 9. Edge Cases and Error Handling

- **Replacement fails**: the reply is the error from spec 15, with no notice.
- **The model ignores the notice**: possible. The offline test cannot prove model behavior. Live runs check it (roadmap task 5.10).

## 10. Open Questions and Assumptions

- **Assumption**: the exact wording.
- **Note**: the roadmap's subtask range is a single subtask.

## 11. Milestones

1. **M1** (0.25 h): change the reply (3.6.1).
2. **M2** (0.5 h): tests (3.6.1).
3. **M3** (0.25 h): check the reply stays within the observation limit (3.6.1).
