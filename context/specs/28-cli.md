# 28. CLI

- **Roadmap source**: `spec-roadmap.md`, Sprint 5 > Task 5.2 (subtasks 5.2.1 to 5.2.6)
- **Branch**: `feature/cli`
- **Estimate**: 9.5 h
- **Status**: Not started

## 1. Overview

This task builds `cli.py` and `__main__.py`: chat, single questions, listing and deleting memories, logging setup and exit codes.

Business value: this is the app you use, and the only way to see and remove what it knows about you.

Relation to the roadmap: second task of Sprint 5. It needs specs 09, 17, 24 and 27. Specs 29, 33 and 34 build on it.

## 2. Goals and Non-Goals

**Goals**
- Single and interactive chat, with the profile loaded at start.
- List and delete, with a confirmation.
- Clear errors, fixed exit codes and no tracebacks.

**Non-goals**
- Export (spec 33) and wipe-all (spec 34).
- A web or graphical interface.
- Editing or restoring a fact.
- Saving chat history between runs.

## 3. Functional Requirements

**Modes (subtask 5.2.1)**

1. `study_buddy "<request>"` answers once. With no argument it starts an interactive chat.
2. The CLI wires settings, store, registry, LLM client and agent. The profile and today's date are read once at session start.
3. In interactive mode, `exit`, `quit` or end of input ends it, and blank input is ignored (inferred).
4. Model text is cleaned of control characters before printing, keeping line breaks (inferred).

**Logging (subtask 5.2.2)**

5. Only `cli.py` configures logging, to `stderr`. Default WARNING, `-v` INFO, `-vv` DEBUG.
6. The CLI calls the function that keeps `httpx` and `httpcore` at WARNING.

**List (subtask 5.2.3)**

7. `--list-memories` shows ID, category, date and cleaned text, and marks replaced facts with the new ID.
8. An empty database prints a normal message and exits 0.

**Delete (subtask 5.2.4)**

9. `--delete-memory <id>` shows the memory and every older version that will go, then asks.
10. Only `yes`, ignoring case and outer spaces (inferred), deletes. Anything else, or end of input, changes nothing.
11. An unknown ID prints a message and exits 2 (inferred).

**Errors (subtask 5.2.5)**

12. Exit codes follow section 8. Errors print one line to `stderr`, never a traceback, key or host path.
13. In interactive mode, `LLMError` and `MaxIterationsError` are reported and the chat goes on (inferred). `ConfigError` and a startup `MemoryStoreError` end it.

**Entry point (subtask 5.2.6)**

14. `__main__.py` calls `cli.main()`.
15. `tests/test_cli.py` covers: each mode, the flags, blank input, list with control characters and an empty database, delete confirmed, refused and unknown, each exit code, no secret in output, and non-ASCII text on a narrow console encoding.

## 4. Non-Functional Requirements

- **Safety**: only `cli.py` calls `delete`.
- **Privacy**: no key or path is printed.
- **Isolation**: tests use fakes and `tmp_path`.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Ask once**
- Given saved facts
- When you run a single question
- Then the answer prints and the program exits 0.

**US-2: Delete safely**
- Given a memory
- When you answer `n` at the prompt
- Then nothing changes.

**US-3: No key**
- Given no API key
- When you start a chat
- Then a clear message prints and it exits 3.

## 6. Dependencies

- Spec 27: the prompt. Spec 17: the registry. Spec 24: logging. Spec 09: the profile.
- Libraries: standard library (`argparse`, `logging`).
- External: a Gemini key for chat.

## 7. Data Model and Key Entities

Files: `src/study_buddy/cli.py`, `src/study_buddy/__main__.py`, `tests/test_cli.py`.

## 8. Interface Contracts

```text
study_buddy [-v | -vv] ["<request>"]
study_buddy --list-memories
study_buddy --delete-memory <id>
```

| Code | Meaning |
|---|---|
| 0 | ok, including a refused delete (inferred) |
| 1 | LLM error |
| 2 | usage error or unknown ID |
| 3 | config error |
| 4 | maximum steps reached |
| 5 | memory store error |
| 130 | `Ctrl+C` |

`main(argv: list[str] | None = None) -> int` (inferred).

## 9. Edge Cases and Error Handling

- **A character the console cannot show**: replaced, never a crash.
- **Two flags together, or a flag with a request**: usage error.
- **A non-numeric ID**: usage error.
- **`Ctrl+C` at the confirmation**: nothing is deleted, exit 130.
- **Unexpected error**: one generic line. The traceback shows only with `-vv` (inferred).

## 10. Open Questions and Assumptions

- **Open** (spec 02): list and delete should work without a Gemini key. Recommended.
- **Open** (spec 07): an embedding model change currently blocks list and delete too.
- **Open** (spec 22): after an API error, say which facts were already saved. Recommended, not in the roadmap.
- **Contradiction flagged**: `code-build.md` has no exit code for `EmbeddingError`. This spec treats one that escapes as 5 (inferred).
- **Assumption**: requirements 3, 4, 11 and 13.

## 11. Milestones

1. **M1** (2.5 h): parsing and modes (5.2.1).
2. **M2** (1 h): logging (5.2.2).
3. **M3** (3 h): list and delete (5.2.3, 5.2.4).
4. **M4** (1.5 h): exit codes (5.2.5).
5. **M5** (1.5 h): entry point and tests (5.2.6).
