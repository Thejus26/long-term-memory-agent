# 05. Record the Planning Decisions in the Context Docs

- **Roadmap source**: `spec-roadmap.md`, Sprint 1 > Task 1.5 (subtasks 1.5.1 to 1.5.2)
- **Branch**: `docs/record-planning-decisions`
- **Estimate**: 2.5 h
- **Status**: Not started

## 1. Overview

The planning answers of 2026-12-24 added behaviors that only `spec-roadmap.md` describes. This task writes them into the context documents and agent rules.

Business value: the rules currently say to add nothing the overview does not list, so later tasks would be blocked or built against outdated documents.

Relation to the roadmap: fifth task of Sprint 1. It needs spec 01. Do it before roadmap tasks 2.6, 3.5, 4.6, 4.7, 5.7 and 5.8.

## 2. Goals and Non-Goals

**Goals**
- The overview lists every added behavior and every new exclusion.
- No standard or agent rule forbids an in-scope behavior.
- Names and limits are the same in every document.

**Non-goals**
- Any code or test.
- Deciding the per-category profile cap (roadmap task 2.8).
- Changing `README.md`, which roadmap tasks 5.6 and 5.12 write.
- Rewriting the roadmap.

## 3. Functional Requirements

**Overview (subtask 1.5.1)**

1. `project-overview.md` lists as in scope:
   - an exam's real date (`event_date`), required for `exam_date` facts
   - today's date given to the model, and past exams marked "(past)" but kept
   - at most `MAX_HISTORY_TURNS` (10) user turns sent to the model
   - `--export-memories`, printing JSON to standard output
   - `--wipe-memories`, after a typed confirmation
   - a replaced fact reported to the model as outdated
2. It lists as out of scope: web or GUI, voice, multiple users, sync, quizzes, study-plan generation, editing a fact, restoring a replaced fact and a memory on/off comparison.
3. It records the success measures: the right fact in search results for 8 of 10 questions, and every cross-session scenario passing 3 of 3 live runs.
4. It records that upcoming exams are ordered soonest first in the profile (see section 10).

**Other documents (subtask 1.5.2)**

5. `coding-standards.md`: adds `event_date` to section 4.1 and 4.2, the profile's date rules to 4.4, the history cap to section 6, and wipe-all as the second confirmed delete path in sections 3 and 4.6.
6. `project-structure.md`: adds the date field, today's date passed into the agent, the history trimming and the two new flags.
7. `code-build.md`: adds `--export-memories`, `--wipe-memories` and `MAX_HISTORY_TURNS`.
8. `CLAUDE.md` and `AGENTS.md`: the scope lines and principles match the overview, including the second delete path.
9. Both copies of `python-standards.md` carry the same rules and stay identical.
10. Both `code-scanner` files allow the delete and wipe methods only from `cli.py` with a confirmation (inferred).
11. `ai-interaction.md`: its review checklist matches the new rules (inferred).

**Verification**

12. There is no test module. Verification is by search: each added name appears in the documents that own it, no sentence says only one command may delete, and `.claude` and `.agents` copies of `python-standards.md` show no difference.

## 4. Non-Functional Requirements

- **Traceability**: each change matches a line in the roadmap's "Planning Answers" or an added task.
- **Honesty**: behaviors not built yet are described as planned.
- **Clarity**: existing decisions are not reworded unless an answer changed them.

## 5. User Stories

**US-1: Build from the docs**
- Given the updated documents
- When a developer starts the export task
- Then the overview lists export and no rule forbids it.

**US-2: Catch a forbidden delete**
- Given the updated scanner
- When it reviews code that wipes memories from a tool
- Then it reports it as critical.

## 6. Dependencies

- Spec 01: the git choice, which decides the branch.
- Libraries: none.
- External: none.

## 7. Data Model and Key Entities

Not applicable. This task changes documents only: the files named in section 3.

## 8. Interface Contracts

| Name to record | Meaning |
|---|---|
| `event_date` | `YYYY-MM-DD`, required when the category is `exam_date` |
| `MAX_HISTORY_TURNS` | user turns sent to the model, default 10 |
| `--export-memories` | print all memories as JSON, without embeddings |
| `--wipe-memories` | delete every memory after a typed confirmation |

## 9. Edge Cases and Error Handling

- **A document changed since planning**: read it before editing and keep the user's changes.
- **A behavior later cut for time**: roadmap task 5.12 records the cut. This task still lists it as planned.
- **The twin copies drift**: the search in requirement 12 catches it.
- **`.claude/` and `.agents/` are git-ignored**: their changes do not appear in a commit. Say so when reporting.

## 10. Open Questions and Assumptions

- **Contradiction flagged**: the profile decision says "newest first" within each category, and roadmap subtask 4.6.2 says upcoming exams are ordered soonest first. This spec records soonest first for `exam_date` only, because it was added later and newest first could push the next exam out. Confirm before building roadmap task 2.4.
- **Assumption**: past exams come after upcoming ones in the profile.
- **Contradiction flagged**: subtask 1.5.2 does not list the `code-scanner` files or `ai-interaction.md`, but the task's "Done when" covers all context docs and agent rules. Requirements 10 and 11 include them.
- **Open** (roadmap task 2.8): a per-category cap on profile facts is not decided and is not recorded here.

## 11. Milestones

1. **M1** (1 h): `project-overview.md` updated (1.5.1).
2. **M2** (1 h): the other context docs, `CLAUDE.md` and `AGENTS.md` (1.5.2).
3. **M3** (0.5 h): agent rules, twin check and searches (1.5.2).
