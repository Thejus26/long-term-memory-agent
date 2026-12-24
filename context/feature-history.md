# Feature History

Older completed feature entries archived from `context/current-feature.md`.

<!-- Newest first. Format: - `feature-name` (YYYY-MM-DD): what was added or changed, key files, and the spec it came from. -->

- `record-planning-decisions` (2026-12-24): updated `context/project-overview.md`, `context/coding-standards.md`, `context/project-structure.md`, `context/code-build.md`, `context/ai-interaction.md`, `CLAUDE.md`, `AGENTS.md`, and git-ignored `.claude/`/`.agents/` rules and `code-scanner` files to record `event_date` (`YYYY-MM-DD`, required for `exam_date`), today's date and `"(past)"` exams ordered soonest first, `MAX_HISTORY_TURNS` (10), `--export-memories`, `--wipe-memories` (second confirmed delete path), replaced facts reported as outdated, new out-of-scope items, and success measures (8/10 search, 3/3 live runs); twin `python-standards.md` copies verified identical. Spec: `context/specs/05-record-planning-decisions.md`.
- `text-cleaning-and-log-sanitization` (2026-12-24): added `src/study_buddy/tools/__init__.py`, `src/study_buddy/tools/_text.py` (`clean_text` stripping `Cc`/`Cf`/`Cs`/`Co`, collapsing whitespace, iterative truncation marker with `ValueError` for too-small `max_chars`), `src/study_buddy/logtext.py` (`MAX_LOG_CHARS = 200`, `safe_log_text`), `tests/test_text.py`, and `tests/test_logtext.py`; documented zero-width joiner shaping limit in `README.md`; 158 tests passing, ruff/format/mypy clean. Spec: `context/specs/04-text-cleaning-and-log-sanitization.md`.
