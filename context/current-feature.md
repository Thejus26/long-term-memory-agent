# Current Feature

## Status

Not Started

## Goals

<!-- Use `/feature load` to populate goals from a spec or inline description. -->

## Notes

<!-- Design constraints, module boundaries, API behavior, or tool-schema requirements. -->

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `text-cleaning-and-log-sanitization` (2026-12-24): added `src/study_buddy/tools/__init__.py`, `src/study_buddy/tools/_text.py` (`clean_text` stripping `Cc`/`Cf`/`Cs`/`Co`, collapsing whitespace, iterative truncation marker with `ValueError` for too-small `max_chars`), `src/study_buddy/logtext.py` (`MAX_LOG_CHARS = 200`, `safe_log_text`), `tests/test_text.py`, and `tests/test_logtext.py`; documented zero-width joiner shaping limit in `README.md`; 158 tests passing, ruff/format/mypy clean. Spec: `context/specs/04-text-cleaning-and-log-sanitization.md`.
- `shared-types-and-test-harness` (2026-12-24): added `src/study_buddy/models.py` (`Category(str, Enum)` and frozen dataclasses `Memory`, `ToolRequest`, `Message`, `ToolResult`, `ToolSchema`, `LLMResponse`), `tests/test_models.py`, `tests/fakes.py` (`RecordedCall`, response builders, `FakeLLM` with deep-copy recording, `FakeEmbedder` with `hashlib.sha256`, `assert_history_valid`), `tests/test_fakes.py`, and `tests/conftest.py` (`db_path`, `sample_facts`, `outside_file`, `assert_outside_unchanged`); 108 tests passing, ruff/format/mypy clean. Spec: `context/specs/03-shared-types-and-test-harness.md`.
- `errors-and-configuration` (2026-12-24): added `src/study_buddy/errors.py` (exception tree with `MaxIterationsError.iterations`), `src/study_buddy/config.py` (defaults, limit constants, frozen `Settings`, `load_settings()` with `dotenv_values(..., encoding="utf-8-sig", interpolate=False)` and strict URL/path/limit validation), `tests/test_errors.py`, and `tests/test_config.py` (52 tests passing, ruff/format/mypy clean); documented relative `MEMORY_DB` limit in `README.md`. Spec: `context/specs/02-errors-and-configuration.md`.
- `environment-and-tooling` (2026-12-24): created `.venv/` (Python 3.10+), pinned `requirements.txt` and `requirements-dev.txt`, added `pyproject.toml`, `src/study_buddy/__init__.py`, `.env.example`, `tests/test_package.py`, and `data/`; initialized own git repo on `main`, updated repo-location notes, and created/pushed `origin` (`Thejus26/long-term-memory-agent`). Spec: `context/specs/01-environment-and-tooling.md`.
