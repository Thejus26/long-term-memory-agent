# 04. Text Cleaning and Log Sanitization

- **Roadmap source**: `spec-roadmap.md`, Sprint 1 > Task 1.4 (subtasks 1.4.1 to 1.4.3)
- **Branch**: `feature/text-cleaning-and-log-sanitization`
- **Estimate**: 4 h
- **Status**: Not started

## 1. Overview

This task builds two small helpers. `clean_text` in `tools/_text.py` prepares stored text before the model sees it. `safe_log_text` in `logtext.py` makes an untrusted string safe to write to a log line.

Business value: a saved memory comes back in every later session, so hidden characters or fake line breaks in it must be removed.

Relation to the roadmap: fourth task of Sprint 1. It needs spec 01. The profile (task 2.4), both tools (3.2, 3.3) and logging (4.5) use it.

## 2. Goals and Non-Goals

**Goals**
- Stored text reaches the model as one clean, capped line.
- A log entry cannot be split or disguised by its content.
- Both helpers use only the standard library.

**Non-goals**
- Detecting secrets (`privacy.py`, roadmap task 2.3).
- Detecting injected instructions. Stored text is treated as data, not filtered by meaning.
- Observation truncation in the agent (roadmap task 4.4).
- Logging setup (the CLI).

## 3. Functional Requirements

**`clean_text` (subtask 1.4.1)**

1. `clean_text(text, max_chars)` turns every run of whitespace, including newlines and tabs, into one space and strips the ends.
2. It removes control characters and invisible format characters, including zero-width and bidirectional controls.
3. If the result is longer than `max_chars`, it is cut and ends with `... [truncated, N more characters]`, where `N` counts the dropped characters. The whole result fits within `max_chars` (inferred).
4. A `max_chars` too small to hold the marker raises `ValueError` (inferred).
5. `tools/_text.py` imports only the standard library.
6. `tools/__init__.py` exists and imports nothing yet.

**`safe_log_text` (subtask 1.4.2)**

7. `safe_log_text(text)` returns one line, with control and format characters removed and a fixed length bound.
8. `logtext.py` imports only the standard library and nothing from `tools`, as `project-structure.md` requires.

**Tests (subtask 1.4.3)**

9. `tests/test_text.py` and `tests/test_logtext.py` cover normal, empty, whitespace-only, control-character, zero-width, bidirectional, lone surrogate, non-English and over-length input, and a text with a newline followed by a fake log line.

## 4. Non-Functional Requirements

- **Safety**: no input makes either function raise, apart from requirement 4.
- **Boundedness**: output length is always limited.
- **Clarity**: cleaning a cleaned string changes nothing when it is under the limit.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Clean a stored fact**
- Given a fact with newlines and zero-width characters
- When it is cleaned
- Then it is one readable line.

**US-2: Keep the log honest**
- Given a query holding a newline and `ERROR: ...`
- When it is logged through `safe_log_text`
- Then it stays on one line.

**US-3: Cap a long text**
- Given a text longer than the limit
- When it is cleaned
- Then the result fits the limit and says how much was dropped.

## 6. Dependencies

- Spec 01: the environment and the package.
- Libraries: standard library (`unicodedata`).
- External: none.

## 7. Data Model and Key Entities

One constant for the log length bound, chosen at implementation and recorded in `logtext.py`. Files: `src/study_buddy/tools/__init__.py`, `src/study_buddy/tools/_text.py`, `src/study_buddy/logtext.py`, `tests/test_text.py`, `tests/test_logtext.py`.

## 8. Interface Contracts

```python
def clean_text(text: str, max_chars: int) -> str: ...


def safe_log_text(text: str) -> str: ...
```

## 9. Edge Cases and Error Handling

- **Empty or all-invisible input**: returns an empty string. Callers decide whether to refuse it.
- **Huge input**: handled in one pass.
- **Lone surrogates**: removed, so a later request can always be encoded.
- **Zero-width joiners**: they change how emoji and some scripts, including Indian ones, are shaped. Removing them is accepted and recorded in `README.md` as a known limit.
- **Text that looks like the truncation marker**: left as it is. The marker is information, not a security boundary.

## 10. Open Questions and Assumptions

- **Assumption**: the marker text is the one `coding-standards.md` section 6 uses for observations.
- **Assumption**: "invisible" means the Unicode control, format, surrogate and private-use categories.
- **Open**: `profile.py` imports `tools._text`, which also runs `tools/__init__.py`. Once that file imports the tool modules, this could cause an import cycle. Project 04 hit one and moved its helper to a top-level `text.py`. If it happens here, do the same and update `project-structure.md`.

## 11. Milestones

1. **M1** (1.5 h): `clean_text` (1.4.1).
2. **M2** (1 h): `safe_log_text` (1.4.2).
3. **M3** (1.5 h): both test modules (1.4.3).
