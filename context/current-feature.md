# Current Feature: environment-and-tooling

## Status

In Progress

## Goals

Spec: [`specs/01-environment-and-tooling.md`](specs/01-environment-and-tooling.md) (roadmap Task 1.1, subtasks 1.1.1 to 1.1.6, estimate 5 h).

**Deliverables**

1. `.venv/`, created with `python -m venv .venv` (Python 3.10+).
2. `requirements.txt`: `python-dotenv==1.2.4`, `jsonschema==4.26.0`, nothing else.
3. `requirements-dev.txt`: `pytest==9.2.0`, `ruff==0.17.8`, `mypy==2.5.0`, `types-jsonschema==4.26.0.20261220`.
4. `pyproject.toml`: matches the block in `code-build.md` section 4.
5. `src/study_buddy/__init__.py`: module docstring only.
6. `.env.example`:
   - `LLM_API_KEY=your-key-here`
   - `LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai`
   - `MODEL_NAME=gemini-3.5-flash-lite`
   - Commented, no values: `EMBEDDING_MODEL`, `MEMORY_DB`, `MAX_ITERATIONS`, `TOP_K`, `MAX_PROFILE_FACTS`, `LLM_TIMEOUT_SECONDS`, `LLM_MAX_RETRIES`.
   - A comment saying Gemini's free tier uses submitted content to improve Google's products.
7. `tests/__init__.py` and `tests/test_package.py`.
8. `data/`: local, empty of real or personal data.
9. The git repository decision, recorded in `context/ai-interaction.md`.

**Done when**

- [x] Both requirements files and `pip install -e .` exit 0 in a new `.venv`.
- [x] `python -c "import study_buddy"` (through `.venv`) exits 0.
- [x] `pytest -q` shows 1 passed; `ruff check .`, `ruff format --check .` and `mypy src` exit 0.
- [x] `git check-ignore .env .venv/pyvenv.cfg data/memory.db` prints all three; `git check-ignore .env.example` prints nothing.
- [x] `git status` shows nothing from `data/`.
- [x] The user has chosen an own or series repository (and remote or not).
- [ ] After the first approved commit, the fresh-clone check passes.

**Key signatures**: none. No application code in this task.

**Errors**: none. `errors.py` belongs to spec 02.

**Tool schema**: none.

**Test scenarios**

- `tests/test_package.py`, one case: `study_buddy` imports and has a docstring.
- Everything else is checked with the commands in spec section 8.

## Notes

**Boundaries**

- Non-goals: `config.py`, `errors.py`, `load_settings()`, `fastembed`, `numpy`, `httpx`, temp-database fixtures, the planning-answer doc updates (task 1.5), CI, Docker.
- `.gitignore` already exists: check it, do not rewrite it.
- Copy `.env.example` to `.env` only when `.env` is missing. Never overwrite it.
- If a pinned version does not install, report it and ask before picking another.
- If Git identity is not configured, stop and tell the user.

**Git decision (ask before any git write)**

- Own repository (spec recommends, as project 04 has): work is the first commit on `main`; run `git init -b main` in this folder only. Then fix the "enclosing repository is rooted above" lines in `CLAUDE.md`, `AGENTS.md`, `ai-interaction.md` and both copies of `build.md`.
- Series repository: branch `feature/environment-and-tooling`.
- No answer: initialize nothing and leave the item open.
- Ask again before the first commit and show the file list. A push needs separate approval.

**Found while loading (2026-12-24)**

- Project 04 has its own repository with an `origin` remote.
- Project 05 has no `.git` of its own. The series repository already tracks `README.md` and `context/project-overview.md` here (the latter has uncommitted changes). With an own repository, the series repository keeps tracking those two files unless they are removed from its index, which the spec does not cover.
- Global Python is 3.10.7, which meets `requires-python`.
- No knowledge graph yet (`graphify-out/` absent).
- Commit messages: `ai-interaction.md` forbids AI attribution lines, so add none.

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
