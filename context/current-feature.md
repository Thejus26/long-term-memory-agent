# Current Feature: record-planning-decisions

## Status

In Progress

## Goals

Spec: `context/specs/05-record-planning-decisions.md` (roadmap task 1.5). Branch: `docs/record-planning-decisions`. Estimate: 2.5 h. Documents only.

**M1: overview (1.5.1)**, `context/project-overview.md`. Each item appears once.

- [ ] In scope: `event_date` (required for `exam_date` facts); today's date given to the model, past exams marked "(past)" but kept; at most `MAX_HISTORY_TURNS` (10) user turns sent to the model; `--export-memories` (JSON to standard output); `--wipe-memories` (after a typed confirmation); a replaced fact reported to the model as outdated.
- [ ] Out of scope: web or GUI, voice, multiple users, sync, quizzes, study-plan generation, editing a fact, restoring a replaced fact, memory on/off comparison.
- [ ] Success measures: the right fact in search results for 8 of 10 questions; every cross-session scenario passes 3 of 3 live runs.
- [ ] Profile orders upcoming exams soonest first.

**M2: context docs and agent guides (1.5.2)**

- [ ] `context/coding-standards.md`: `event_date` in 4.1 and 4.2; profile date rules in 4.4; history cap in section 6; wipe-all as the second confirmed delete path in sections 3 and 4.6.
- [ ] `context/project-structure.md`: date field, today's date passed into the agent, history trimming, the two new flags.
- [ ] `context/code-build.md`: `--export-memories`, `--wipe-memories`, `MAX_HISTORY_TURNS`.
- [ ] `CLAUDE.md` and `AGENTS.md`: scope lines and principles match the overview, including the second delete path.

**M3: agent rules and checks (1.5.2)**

- [ ] `.claude/rules/python-standards.md` and `.agents/rules/python-standards.md`: same rules, still identical.
- [ ] `.claude/agents/code-scanner.md` and `.agents/agents/code-scanner/agent.md`: delete and wipe methods allowed only from `cli.py` with a confirmation (inferred).
- [ ] `context/ai-interaction.md`: review checklist matches the new rules (inferred).
- [ ] Search check: each added name is in the documents that own it; no sentence says only one command may delete; the two `python-standards.md` copies show no difference.

## Notes

- **Names and limits** (same in every document): `event_date` = `YYYY-MM-DD`, required when category is `exam_date`; `MAX_HISTORY_TURNS` = user turns sent to the model, default 10; `--export-memories` = all memories as JSON, without embeddings; `--wipe-memories` = delete every memory after a typed confirmation.
- **Honesty**: behaviors not built yet are described as planned.
- **Traceability**: each change matches a "Planning Answers" line or an added task in `context/specs/spec-roadmap.md`. Do not reword decisions that no answer changed.
- **Non-goals**: no code or tests; no per-category profile cap (task 2.8); no `README.md` changes (tasks 5.6, 5.12); no roadmap rewrite.
- Read each document before editing and keep the user's changes.
- `.claude/` and `.agents/` are git-ignored, so their changes will not appear in the commit. Say so when reporting.
- Errors, tool schema, signatures and pytest cases: not applicable. Verification is by search.
- **Unconfirmed**: soonest first for `exam_date` replaces "newest first" for that category only (past exams after upcoming ones, assumed). Confirm before building task 2.4; it is recorded here as the spec says.

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `text-cleaning-and-log-sanitization` (2026-12-24): added `src/study_buddy/tools/__init__.py`, `src/study_buddy/tools/_text.py` (`clean_text` stripping `Cc`/`Cf`/`Cs`/`Co`, collapsing whitespace, iterative truncation marker with `ValueError` for too-small `max_chars`), `src/study_buddy/logtext.py` (`MAX_LOG_CHARS = 200`, `safe_log_text`), `tests/test_text.py`, and `tests/test_logtext.py`; documented zero-width joiner shaping limit in `README.md`; 158 tests passing, ruff/format/mypy clean. Spec: `context/specs/04-text-cleaning-and-log-sanitization.md`.
- `shared-types-and-test-harness` (2026-12-24): added `src/study_buddy/models.py` (`Category(str, Enum)` and frozen dataclasses `Memory`, `ToolRequest`, `Message`, `ToolResult`, `ToolSchema`, `LLMResponse`), `tests/test_models.py`, `tests/fakes.py` (`RecordedCall`, response builders, `FakeLLM` with deep-copy recording, `FakeEmbedder` with `hashlib.sha256`, `assert_history_valid`), `tests/test_fakes.py`, and `tests/conftest.py` (`db_path`, `sample_facts`, `outside_file`, `assert_outside_unchanged`); 108 tests passing, ruff/format/mypy clean. Spec: `context/specs/03-shared-types-and-test-harness.md`.
- `errors-and-configuration` (2026-12-24): added `src/study_buddy/errors.py` (exception tree with `MaxIterationsError.iterations`), `src/study_buddy/config.py` (defaults, limit constants, frozen `Settings`, `load_settings()` with `dotenv_values(..., encoding="utf-8-sig", interpolate=False)` and strict URL/path/limit validation), `tests/test_errors.py`, and `tests/test_config.py` (52 tests passing, ruff/format/mypy clean); documented relative `MEMORY_DB` limit in `README.md`. Spec: `context/specs/02-errors-and-configuration.md`.
- `environment-and-tooling` (2026-12-24): created `.venv/` (Python 3.10+), pinned `requirements.txt` and `requirements-dev.txt`, added `pyproject.toml`, `src/study_buddy/__init__.py`, `.env.example`, `tests/test_package.py`, and `data/`; initialized own git repo on `main`, updated repo-location notes, and created/pushed `origin` (`Thejus26/long-term-memory-agent`). Spec: `context/specs/01-environment-and-tooling.md`.
