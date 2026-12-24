# 01. Environment and Tooling

- **Roadmap source**: `spec-roadmap.md`, Sprint 1 > Task 1.1 (subtasks 1.1.1 to 1.1.6)
- **Branch**: `feature/environment-and-tooling` if the project stays in the series repository. If it gets its own repository, the work becomes the first commit on `main` (see requirement 12).
- **Estimate**: 5 h
- **Status**: Not started

## 1. Overview

This task creates the project's own Python environment, its pinned requirements, the tool settings in `pyproject.toml`, an empty `study_buddy` package, a safe `.env.example` and a throwaway `data/` folder. It ends by asking where the project's git history should live.

Business value: every later spec needs a setup that can be repeated and four gates that already pass, so that a later failure points at new code and not at the environment.

Relation to the roadmap: first task of Sprint 1. Every other task depends on it, directly or through another task. Spec 02 (errors and configuration) reads the keys that `.env.example` lists.

## 2. Goals and Non-Goals

**Goals**
- The setup commands in `code-build.md` work in a clean environment.
- Runtime and dev requirements are pinned.
- The four quality gates exit 0 on an empty package.
- Secrets, the environment and local data stay out of git.
- The user has decided which git repository holds the project.

**Non-goals**
- Any application code beyond `src/study_buddy/__init__.py`.
- `errors.py`, `config.py` and `load_settings()` (spec 02).
- Adding `fastembed`, `numpy` or `httpx` (the tasks that first use them add them).
- Updating the context docs for the 2026-12-24 planning answers (roadmap task 1.5).
- The test fixtures for temporary databases (roadmap task 1.3).
- CI, Docker and publishing a package.

## 3. Functional Requirements

**Environment (subtask 1.1.1)**

1. `python -m venv .venv` creates the environment on Python 3.10 or newer. This is the only global Python command.
2. `requirements.txt` pins `python-dotenv` and `jsonschema` with `==`, and nothing else.
3. `requirements-dev.txt` pins `pytest`, `ruff`, `mypy` and `types-jsonschema` with `==`.
4. Both files install into a new `.venv` with exit code 0.

**Package (subtask 1.1.2)**

5. `pyproject.toml` matches the block in `code-build.md` section 4: project name `study-buddy`, `requires-python = ">=3.10"`, packages found under `src`, ruff (line length 100, rules `E, F, I, B, UP, S, T20`, `.claude` and `.agents` excluded, Markdown not formatted), strict mypy, and pytest with the `live` marker deselected by default.
6. `src/study_buddy/__init__.py` exists with a module docstring.
7. `.\.venv\Scripts\python.exe -m pip install -e .` succeeds and `.\.venv\Scripts\python.exe -c "import study_buddy"` exits 0.

**Settings template and ignore rules (subtask 1.1.3)**

8. `.env.example` has these three lines, with a placeholder for the key and the two public defaults from `code-build.md`:
   - `LLM_API_KEY=your-key-here`
   - `LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai`
   - `MODEL_NAME=gemini-3.5-flash-lite`

   It lists these optional keys as comments with no values: `EMBEDDING_MODEL`, `MEMORY_DB`, `MAX_ITERATIONS`, `TOP_K`, `MAX_PROFILE_FACTS`, `LLM_TIMEOUT_SECONDS`, `LLM_MAX_RETRIES`. A comment states that Gemini's free tier uses submitted content to improve Google's products.
9. The existing `.gitignore` is checked, not rewritten. `git check-ignore .env .venv/pyvenv.cfg data/memory.db` prints all three paths, and `git check-ignore .env.example` prints nothing.

**Baseline (subtasks 1.1.4 and 1.1.5)**

10. `tests/__init__.py` and `tests/test_package.py` exist. The test imports `study_buddy` and asserts that it has a docstring. Then `pytest -q`, `ruff check .`, `ruff format --check .` and `mypy src` all exit 0.
11. The `data/` folder exists, holds no real or personal data, and `git status` shows nothing from it.

**Git repository (subtask 1.1.6, inferred)**

12. Before any git write, the user is asked whether the project gets its own repository or stays in the series repository, and whether an own repository gets a remote. The recommendation is an own repository, as project 04 has. Asking at the start of the task is preferred, because the answer decides the branch (inferred). If there is no answer, nothing is initialized and the item stays open.
13. For an own repository: `git init -b main` runs in the project folder only, and `git rev-parse --show-toplevel` then prints the project folder. No remote is created unless the user asked for one. Visibility is the user's choice.
14. The choice is recorded in `context/ai-interaction.md`. For an own repository, the lines saying that the enclosing repository is rooted above this folder are corrected in `CLAUDE.md`, `AGENTS.md`, `ai-interaction.md` and both copies of `build.md`.
15. The user is asked again before the first commit and shown the file list. Only explicit paths inside this project are staged. A push needs its own approval.
16. The test module is `tests/test_package.py` with one case: the package imports and has a docstring. The other requirements are verified with the commands in section 8.

## 4. Non-Functional Requirements

- **Reproducibility**: a new `.venv` built from the two requirements files gets the same versions each time.
- **Privacy**: no committed file holds a secret or personal data.
- **Safety**: git commands never stage `.venv/`, `.env`, `data/` or caches, never rewrite history and never force-push.
- **Typing**: `mypy src` passes in strict mode.
- **Portability**: commands are PowerShell on Windows 11.

## 5. User Stories

**US-1: Set up from scratch**
- Given the project files and Python 3.10 or newer
- When the developer runs the setup commands in `code-build.md` section 2
- Then `.venv` exists, both requirement files are installed and `study_buddy` imports.

**US-2: Secrets stay out of git**
- Given a `.env` with a real key and a database in `data/`
- When the developer runs `git status`
- Then neither appears.

**US-3: The user decides about git**
- Given a finished baseline
- When the repository step runs
- Then nothing is initialized, committed or pushed without the user's answer.

## 6. Dependencies

- No other specs.
- Libraries: `python-dotenv`, `jsonschema`, `pytest`, `ruff`, `mypy`, `types-jsonschema`.
- External: Python 3.10 or newer, PyPI access during install, `git`. A GitHub account and a logged-in `gh` only if the user wants a remote.

## 7. Data Model and Key Entities

No types or constants. Files created: `requirements.txt`, `requirements-dev.txt`, `pyproject.toml`, `.env.example`, `src/study_buddy/__init__.py`, `tests/__init__.py`, `tests/test_package.py`, the local `data/` folder, and `.git/` if the user chooses an own repository. `.gitignore` already exists.

## 8. Interface Contracts

| Command (PowerShell, project root) | Expected result |
|---|---|
| `python -m venv .venv` | `.venv\Scripts\python.exe` exists |
| `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` | exit 0 |
| `.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt` | exit 0 |
| `.\.venv\Scripts\python.exe -m pip install -e .` | exit 0 |
| `.\.venv\Scripts\python.exe -c "import study_buddy"` | exit 0 |
| `.\.venv\Scripts\python.exe -m pytest -q` | 1 passed |
| `.\.venv\Scripts\python.exe -m ruff check .` | exit 0 |
| `.\.venv\Scripts\python.exe -m ruff format --check .` | exit 0 |
| `.\.venv\Scripts\python.exe -m mypy src` | exit 0 |
| `git check-ignore .env .venv/pyvenv.cfg data/memory.db` | prints all three paths |
| `New-Item -ItemType Directory -Force data` | `data\` exists |

## 9. Edge Cases and Error Handling

- **Existing `.env`**: it is never overwritten. Copy `.env.example` only when `.env` is missing.
- **Python older than 3.10**: the editable install fails on `requires-python`. Stop and tell the user.
- **A pinned version does not install**: report the error and ask before choosing another version.
- **No tests collected**: pytest exits 5. `test_package.py` prevents this.
- **`data/` on a fresh clone**: git does not keep it, so setup recreates it. No code may assume it exists.
- **A `.git` folder already exists here**: do not initialize again. Report it and ask.
- **Git identity not configured**: stop and tell the user. Do not set one.
- **`gh` missing or logged out** (remote chosen): the user installs it or logs in. No token passes through any step.

## 10. Open Questions and Assumptions

- **Open** (roadmap question 11): own repository or series repository. Settled by requirement 12.
- **Contradiction flagged**: `build.md` says to add a package only when the current feature needs it, but subtask 1.1.1 adds `python-dotenv` and `jsonschema` before any code uses them. This spec follows the roadmap, which names both for this task.
- **Contradiction flagged**: `code-build.md` section 2 runs `Copy-Item .env.example .env` unconditionally, which would overwrite a filled-in `.env`. This spec copies only when `.env` is missing.
- **Contradiction flagged**: the task's "Done when" says "on a fresh clone", but nothing is committed until the user approves it in subtask 1.1.6. Until then, verify with a newly created `.venv`. Run the fresh-clone check after the first commit (inferred). Task 5.6.4 repeats it at the end.
- **Assumption** (inferred): start from the versions project 04 pinned, which were installed on this machine: `python-dotenv==1.2.4`, `jsonschema==4.26.0`, `pytest==9.2.0`, `ruff==0.17.8`, `mypy==2.5.0`, `types-jsonschema==4.26.0.20261220`.
- **Assumption** (inferred): the Gemini base URL and model name in `.env.example` are public defaults, not "real values" in the sense of subtask 1.1.3. Roadmap subtask 4.1.1 may change the model after reading the provider docs.
- **Assumption**: `.env.example` gains `MAX_HISTORY_TURNS` with task 4.7, not here.

## 11. Milestones

1. **M1** (1 h): venv and both requirements files installed (1.1.1).
2. **M2** (1.5 h): `pyproject.toml`, package and editable install (1.1.2).
3. **M3** (1 h): `.env.example`, ignore check, test and four green gates (1.1.3, 1.1.4).
4. **M4** (1.5 h): `data/` folder and the git decision (1.1.5, 1.1.6).
