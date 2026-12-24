# Current Feature: text-cleaning-and-log-sanitization

## Status

In Progress

## Goals

Spec: `context/specs/04-text-cleaning-and-log-sanitization.md` (roadmap Sprint 1, task 1.4; estimate 4 h).

### Deliverables

1. `src/study_buddy/tools/__init__.py`: new package file with a docstring and no imports.
2. `src/study_buddy/tools/_text.py`: `clean_text`.
   - Removes Unicode control, format, surrogate and private-use characters (`Cc`, `Cf`, `Cs`, `Co`), including zero-width and bidirectional controls.
   - Turns every whitespace run (newlines and tabs too) into one space and strips the ends.
   - Over `max_chars`: cuts and ends with `... [truncated, N more characters]`, where `N` is the number dropped. The whole result fits within `max_chars`.
   - `max_chars` too small to hold the marker: raises `ValueError`.
3. `src/study_buddy/logtext.py`: `safe_log_text` returns one line, control and format characters removed, bounded by one constant defined in this module.
4. `tests/test_text.py` and `tests/test_logtext.py`.
5. `README.md`: record as a known limit that removing zero-width joiners changes how some emoji and scripts (including Indian ones) are shaped.

### Key Signatures

```python
def clean_text(text: str, max_chars: int) -> str: ...

def safe_log_text(text: str) -> str: ...
```

### Errors

- No `StudyBuddyError` subclass. The only raise is `ValueError` from `clean_text` for a too-small `max_chars` (a programming error). No input text makes either function raise.

### Tool Schema

- None (not a tool feature).

### Test Scenarios

Both modules cover:

- normal, empty, whitespace-only and all-invisible input (returns `""`)
- control characters, zero-width, bidirectional controls, private-use and lone surrogates (result encodes to UTF-8)
- non-English text is kept
- over-length and huge input stays within the bound
- a newline followed by a fake `ERROR: ...` log line stays on one line

`clean_text` also:

- text exactly at the limit is unchanged; one over is truncated
- `N` is correct, including where its digit count changes (99 to 100, 999 to 1000)
- too-small `max_chars` raises `ValueError`
- cleaning a cleaned, under-limit string changes nothing
- text that already looks like the marker is left as it is

### Definition of Done

- `pytest`, `ruff check`, `ruff format --check` and `mypy src` (strict) pass through `.venv`.

## Notes

- **Imports**: `tools/_text.py` and `logtext.py` use the standard library only (`unicodedata`). `logtext.py` imports nothing from `tools`, so the two do not share a helper.
- **Order matters**: newline and tab are category `Cc`. Keep whitespace while filtering, then collapse, or words get glued together. Filtering first also avoids double spaces where an invisible character sat between two spaces.
- **Marker length**: it depends on the digit count of `N`, which depends on the marker length. Compute it until stable.
- **Choice to confirm in implementation**: `ValueError` is raised only when truncation is needed and the marker does not fit; a short text under a small limit is returned.
- **Log bound**: constant chosen at implementation (suggested: 200 characters).
- **Not in scope**: secret detection (`privacy.py`, 2.3), injection detection, observation truncation (4.4), logging setup (CLI).
- **Later users**: spec 09 (profile), specs 15 and 16 (tools), specs 21 to 24 (agent loop and logging).
- **Watch**: `profile.py` importing `tools._text` also runs `tools/__init__.py`. If that later causes an import cycle, move the helper to a top-level `text.py` and update `project-structure.md`.
- **Branch**: `feature/text-cleaning-and-log-sanitization`, from `main`.

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `shared-types-and-test-harness` (2026-12-24): added `src/study_buddy/models.py` (`Category(str, Enum)` and frozen dataclasses `Memory`, `ToolRequest`, `Message`, `ToolResult`, `ToolSchema`, `LLMResponse`), `tests/test_models.py`, `tests/fakes.py` (`RecordedCall`, response builders, `FakeLLM` with deep-copy recording, `FakeEmbedder` with `hashlib.sha256`, `assert_history_valid`), `tests/test_fakes.py`, and `tests/conftest.py` (`db_path`, `sample_facts`, `outside_file`, `assert_outside_unchanged`); 108 tests passing, ruff/format/mypy clean. Spec: `context/specs/03-shared-types-and-test-harness.md`.
- `errors-and-configuration` (2026-12-24): added `src/study_buddy/errors.py` (exception tree with `MaxIterationsError.iterations`), `src/study_buddy/config.py` (defaults, limit constants, frozen `Settings`, `load_settings()` with `dotenv_values(..., encoding="utf-8-sig", interpolate=False)` and strict URL/path/limit validation), `tests/test_errors.py`, and `tests/test_config.py` (52 tests passing, ruff/format/mypy clean); documented relative `MEMORY_DB` limit in `README.md`. Spec: `context/specs/02-errors-and-configuration.md`.
- `environment-and-tooling` (2026-12-24): created `.venv/` (Python 3.10+), pinned `requirements.txt` and `requirements-dev.txt`, added `pyproject.toml`, `src/study_buddy/__init__.py`, `.env.example`, `tests/test_package.py`, and `data/`; initialized own git repo on `main`, updated repo-location notes, and created/pushed `origin` (`Thejus26/long-term-memory-agent`). Spec: `context/specs/01-environment-and-tooling.md`.
