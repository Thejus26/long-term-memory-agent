# Feature History

Older completed feature entries archived from `context/current-feature.md`.

<!-- Newest first. Format: - `feature-name` (YYYY-MM-DD): what was added or changed, key files, and the spec it came from. -->

- `text-cleaning-and-log-sanitization` (2026-12-24): added `src/study_buddy/tools/__init__.py`, `src/study_buddy/tools/_text.py` (`clean_text` stripping `Cc`/`Cf`/`Cs`/`Co`, collapsing whitespace, iterative truncation marker with `ValueError` for too-small `max_chars`), `src/study_buddy/logtext.py` (`MAX_LOG_CHARS = 200`, `safe_log_text`), `tests/test_text.py`, and `tests/test_logtext.py`; documented zero-width joiner shaping limit in `README.md`; 158 tests passing, ruff/format/mypy clean. Spec: `context/specs/04-text-cleaning-and-log-sanitization.md`.
