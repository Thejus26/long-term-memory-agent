# 08. Never-Store Filter

- **Roadmap source**: `spec-roadmap.md`, Sprint 2 > Task 2.3 (subtasks 2.3.1 to 2.3.3)
- **Branch**: `feature/never-store-filter`
- **Estimate**: 5 h
- **Status**: Not started

## 1. Overview

This task decides what the code treats as a secret or sensitive detail, then builds `privacy.py` to detect it before a fact is saved.

Business value: anything saved comes back in later sessions and is sent to the model again, so some things must never be written.

Relation to the roadmap: third task of Sprint 2. It needs only spec 01. The `save_memory` tool (roadmap task 3.2) calls it.

## 2. Goals and Non-Goals

**Goals**
- A written list of patterns, with its known gaps.
- Recognizable secrets are detected.
- Ordinary study facts pass.
- The refusal reason never repeats the matched text.

**Non-goals**
- Stopping what the user types from reaching the provider. The filter only controls storage.
- Catching every sensitive sentence.
- The prompt instruction not to save such details (roadmap task 5.1).
- Calling another model or service to classify text.

## 3. Functional Requirements

**Decision (subtask 2.3.1)**

1. Assumed outcome, to confirm with the user:

| Kind | Detected by |
|---|---|
| API keys and tokens | known prefixes such as `sk-`, `gsk_`, `AIza`, `ghp_` followed by a long token, and private key blocks |
| Passwords | "password", "passcode" or "PIN" followed by "is", ":" or "=" and a value |
| Payment numbers | 13 to 19 digits, spaces or dashes allowed, passing the Luhn check |
| ID numbers | formats for the countries the user names. None until then |
| Health and other sensitive details | a short list of first-person statements, such as "I was diagnosed with" |

2. If the user drops health wording, only the prompt guards it, and the README says so. If the user adds an ID format, it gets its own tests.
3. The confirmed list and its gaps are written into `coding-standards.md` section 4.5.

**Filter (subtask 2.3.2)**

4. `find_sensitive(text)` returns a short label for the first match, or `None`.
5. The label names the kind only, never the matched text.
6. Matching ignores case.
7. `privacy.py` imports only the standard library and logs nothing.

**Tests (subtask 2.3.3)**

8. `tests/test_privacy.py` uses fake secrets and covers one or more matches per kind.
9. It also proves these pass: an exam date, chapter and page numbers, a score, a long physics constant, and study topics such as "I keep mixing up the symptoms of diabetes in biology".

## 4. Non-Functional Requirements

- **Privacy**: no matched text leaves the function.
- **Safety**: a long or odd input cannot make matching run for a very long time.
- **Honesty**: the documents call the check best-effort.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Refuse a key**
- Given a text holding a fake API key
- When it is checked
- Then the label says it looks like a key and does not show it.

**US-2: Keep study facts**
- Given "My exam is on 14 January"
- When it is checked
- Then nothing is found.

**US-3: Card number with spaces**
- Given a test card number written in groups of four
- When it is checked
- Then it is detected.

## 6. Dependencies

- Spec 01: the environment and the package.
- Libraries: standard library (`re`).
- External: none.

## 7. Data Model and Key Entities

The pattern table in `privacy.py`. Files: `src/study_buddy/privacy.py`, `tests/test_privacy.py`, and a change to `context/coding-standards.md`.

## 8. Interface Contracts

```python
def find_sensitive(text: str) -> str | None: ...
```

## 9. Edge Cases and Error Handling

- **Empty text**: returns `None`.
- **Disguised secrets** (spelled out, split across two facts, encoded): not detected. A known limit in `README.md`.
- **A study fact about passwords** ("revise password hashing"): must pass, because no value follows.
- **A random number that passes Luhn**: refused. The tool's observation says why.
- **Text in another language**: word-based patterns miss it. A known limit.

## 10. Open Questions and Assumptions

- **Open** (roadmap question 5): the pattern list in requirement 1. Decide it in subtask 2.3.1.
- **Open**: which countries' ID numbers to detect. Nothing is assumed about where you are.
- **Assumption**: health wording is limited to first-person statements, because a broad keyword list would refuse biology study facts.
- **Assumption**: the function name `find_sensitive`.

## 11. Milestones

1. **M1** (1 h): patterns agreed and recorded (2.3.1).
2. **M2** (2.5 h): `privacy.py` (2.3.2).
3. **M3** (1.5 h): tests, including false positives (2.3.3).
