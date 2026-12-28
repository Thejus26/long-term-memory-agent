"""Configuration defaults, validation, and loading for study_buddy."""

from __future__ import annotations

import contextlib
import math
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import SplitResult, urlsplit

from dotenv import dotenv_values

from study_buddy.errors import ConfigError

DEFAULT_EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
DEFAULT_MODEL_CACHE_DIR = Path("data/models")
DEFAULT_MEMORY_DB = Path("data/memory.db")
DEFAULT_MAX_ITERATIONS = 10
DEFAULT_MAX_HISTORY_TURNS = 10
DEFAULT_TOP_K = 5
DEFAULT_MAX_PROFILE_FACTS = 10
DEFAULT_MAX_PROFILE_FACTS_PER_CATEGORY = 2
DEFAULT_LLM_TIMEOUT_SECONDS = 30.0
DEFAULT_LLM_MAX_RETRIES = 2

MAX_OBSERVATION_CHARS = 8000
MAX_MEMORY_CHARS = 500
MAX_SAVES_PER_TURN = 5
MAX_LLM_RESPONSE_BYTES = 5 * 1024 * 1024

MAX_LLM_TIMEOUT_SECONDS = 120.0
MAX_LLM_MAX_RETRIES = 5
MAX_MAX_ITERATIONS = 50
MAX_MAX_HISTORY_TURNS = 100
MAX_TOP_K = 50
MAX_MAX_PROFILE_FACTS = 50
MAX_MAX_PROFILE_FACTS_PER_CATEGORY = 50

_WINDOWS_DEVICE_NAMES = frozenset(
    {"CON", "CONIN$", "CONOUT$", "PRN", "AUX", "NUL"}
    # Windows also reserves the superscript digits one to three.
    | {
        f"{prefix}{number}"
        for prefix in ("COM", "LPT")
        for number in "0123456789\u00b9\u00b2\u00b3"
    }
)
_VARIABLE_PATTERN = re.compile(r"%[^%\\/]+%")


@dataclass(frozen=True)
class Settings:
    """Validated runtime settings loaded from environment variables and `.env`."""

    llm_api_key: str = field(repr=False)
    llm_base_url: str = field(repr=False)
    model_name: str
    embedding_model: str = DEFAULT_EMBEDDING_MODEL
    memory_db: Path = field(default=DEFAULT_MEMORY_DB, repr=False)
    max_iterations: int = DEFAULT_MAX_ITERATIONS
    max_history_turns: int = DEFAULT_MAX_HISTORY_TURNS
    top_k: int = DEFAULT_TOP_K
    max_profile_facts: int = DEFAULT_MAX_PROFILE_FACTS
    max_profile_facts_per_category: int = DEFAULT_MAX_PROFILE_FACTS_PER_CATEGORY
    llm_timeout_seconds: float = DEFAULT_LLM_TIMEOUT_SECONDS
    llm_max_retries: int = DEFAULT_LLM_MAX_RETRIES
    max_observation_chars: int = MAX_OBSERVATION_CHARS
    max_memory_chars: int = MAX_MEMORY_CHARS
    max_saves_per_turn: int = MAX_SAVES_PER_TURN


def _read_env_file(env_file: Path) -> dict[str, str | None]:
    """Read key-value pairs from a dotenv file without expanding placeholders."""
    # Errors are raised outside the suppress block so they are not kept in __context__:
    # a decode error holds the file's bytes, including the API key.
    with contextlib.suppress(OSError, ValueError):
        if not env_file.exists():
            return {}
        return dict(dotenv_values(env_file, encoding="utf-8-sig", interpolate=False))
    raise ConfigError("Could not read the environment file; check that it is UTF-8 text.")


def _get_raw(
    key: str,
    file_values: Mapping[str, str | None],
    env: Mapping[str, str],
) -> str | None:
    """Return a trimmed value from env (preferred) or file, or None if missing/blank."""
    raw = env.get(key) if key in env else file_values.get(key)
    if raw is None:
        return None
    stripped = raw.strip()
    if not stripped.isprintable() and stripped:
        raise ConfigError(f"{key} contains unsupported control characters.")
    return stripped if stripped else None


def _require_str(
    key: str,
    file_values: Mapping[str, str | None],
    env: Mapping[str, str],
) -> str:
    value = _get_raw(key, file_values, env)
    if value is None:
        raise ConfigError(f"{key} is required and cannot be blank.")
    return value


def _parse_int(
    key: str,
    file_values: Mapping[str, str | None],
    env: Mapping[str, str],
    *,
    default: int,
    minimum: int,
    maximum: int,
) -> int:
    raw = _get_raw(key, file_values, env)
    if raw is None:
        return default
    value: int | None = None
    with contextlib.suppress(ValueError):
        value = int(raw)
    if value is None:
        raise ConfigError(f"{key} must be an integer.")
    if value < minimum:
        raise ConfigError(f"{key} must be at least {minimum}.")
    if value > maximum:
        raise ConfigError(f"{key} must be at most {maximum}.")
    return value


def _parse_float(
    key: str,
    file_values: Mapping[str, str | None],
    env: Mapping[str, str],
    *,
    default: float,
    maximum: float,
) -> float:
    raw = _get_raw(key, file_values, env)
    if raw is None:
        return default
    value: float | None = None
    with contextlib.suppress(ValueError):
        value = float(raw)
    if value is None:
        raise ConfigError(f"{key} must be a number.")
    if not math.isfinite(value):
        raise ConfigError(f"{key} must be a finite number.")
    if value <= 0:
        raise ConfigError(f"{key} must be greater than 0.")
    if value > maximum:
        raise ConfigError(f"{key} must be at most {maximum}.")
    return value


def _validate_base_url(url: str) -> str:
    """Validate that LLM_BASE_URL is a clean HTTPS URL with no credentials, query, or fragment."""
    if "\\" in url or any(char.isspace() for char in url):
        raise ConfigError("LLM_BASE_URL must not contain spaces or backslashes.")

    parsed: SplitResult | None = None
    with contextlib.suppress(ValueError):
        candidate = urlsplit(url)
        _ = candidate.port  # raises ValueError for a bad port
        parsed = candidate
    if parsed is None:
        raise ConfigError("LLM_BASE_URL is not a valid URL.")

    if parsed.scheme.lower() != "https":
        raise ConfigError("LLM_BASE_URL must use https.")
    if not parsed.hostname:
        raise ConfigError("LLM_BASE_URL must include a host.")
    if parsed.username is not None or parsed.password is not None:
        raise ConfigError("LLM_BASE_URL must not contain credentials.")
    # Check the characters: urlsplit reports an empty query or fragment as absent.
    if "?" in url:
        raise ConfigError("LLM_BASE_URL must not contain a query string.")
    if "#" in url:
        raise ConfigError("LLM_BASE_URL must not contain a fragment.")
    return url


def _inspect_memory_db(raw_path: str) -> tuple[Path, str | None]:
    """Resolve the database path and return it with the reason to refuse it, if any."""
    candidate = Path(raw_path)
    if raw_path.startswith("~") or _VARIABLE_PATTERN.search(raw_path):
        return candidate, "must be a literal path, without ~ or %VARIABLE%"
    if any(
        part.split(".")[0].rstrip().upper() in _WINDOWS_DEVICE_NAMES for part in candidate.parts
    ):
        return candidate, "must not use a reserved device name"
    # Checked before resolving, so a share is refused without contacting it.
    # str(candidate) also catches mixed separators, which Path turns into backslashes.
    if raw_path.startswith("//") or str(candidate).startswith("\\\\"):
        return candidate, "must not be on a network share"
    if any(":" in part for part in candidate.parts[1 if candidate.anchor else 0 :]):
        return candidate, "must not name an alternate data stream"

    resolved = (Path.cwd() / candidate).resolve()
    if resolved.drive.startswith("\\\\"):  # a mapped drive resolves to its share
        return resolved, "must not be on a network share"
    if resolved == resolved.parent:
        return resolved, "must not be a filesystem root"
    if resolved == Path.home().resolve():
        return resolved, "must not be the home directory"
    if raw_path.endswith(("/", "\\")):
        return resolved, "must name a file, not end with a path separator"
    if resolved.exists() and not resolved.is_file():
        return resolved, "must not be a directory or device"
    return resolved, None


def _validate_memory_db(raw_path: str | None) -> Path:
    """Validate the SQLite database path without creating anything."""
    inspected: tuple[Path, str | None] | None = None
    with contextlib.suppress(OSError, ValueError, RuntimeError):
        inspected = _inspect_memory_db(raw_path or str(DEFAULT_MEMORY_DB))
    if inspected is None:
        raise ConfigError("MEMORY_DB is not a usable path.")

    resolved, problem = inspected
    if problem is not None:
        raise ConfigError(f"MEMORY_DB {problem}.")
    return resolved


def load_settings(env_file: Path = Path(".env"), *, require_llm: bool = True) -> Settings:
    """Load and validate Settings from `.env` and process environment variables.

    When ``require_llm`` is False, ``LLM_API_KEY``, ``LLM_BASE_URL``, and
    ``MODEL_NAME`` are optional (used by local memory-only CLI commands).
    """
    file_values = _read_env_file(env_file)
    env = os.environ

    if require_llm:
        llm_api_key = _require_str("LLM_API_KEY", file_values, env)
        if not llm_api_key.isascii():
            raise ConfigError("LLM_API_KEY must contain only ASCII characters.")
        llm_base_url = _validate_base_url(_require_str("LLM_BASE_URL", file_values, env))
        model_name = _require_str("MODEL_NAME", file_values, env)
    else:
        llm_api_key = ""
        llm_base_url = ""
        model_name = ""

    embedding_model = _get_raw("EMBEDDING_MODEL", file_values, env) or DEFAULT_EMBEDDING_MODEL
    memory_db = _validate_memory_db(_get_raw("MEMORY_DB", file_values, env))

    max_iterations = _parse_int(
        "MAX_ITERATIONS",
        file_values,
        env,
        default=DEFAULT_MAX_ITERATIONS,
        minimum=1,
        maximum=MAX_MAX_ITERATIONS,
    )
    max_history_turns = _parse_int(
        "MAX_HISTORY_TURNS",
        file_values,
        env,
        default=DEFAULT_MAX_HISTORY_TURNS,
        minimum=1,
        maximum=MAX_MAX_HISTORY_TURNS,
    )
    top_k = _parse_int(
        "TOP_K",
        file_values,
        env,
        default=DEFAULT_TOP_K,
        minimum=1,
        maximum=MAX_TOP_K,
    )
    max_profile_facts = _parse_int(
        "MAX_PROFILE_FACTS",
        file_values,
        env,
        default=DEFAULT_MAX_PROFILE_FACTS,
        minimum=1,
        maximum=MAX_MAX_PROFILE_FACTS,
    )
    max_profile_facts_per_category = _parse_int(
        "MAX_PROFILE_FACTS_PER_CATEGORY",
        file_values,
        env,
        default=DEFAULT_MAX_PROFILE_FACTS_PER_CATEGORY,
        minimum=1,
        maximum=MAX_MAX_PROFILE_FACTS_PER_CATEGORY,
    )
    llm_timeout_seconds = _parse_float(
        "LLM_TIMEOUT_SECONDS",
        file_values,
        env,
        default=DEFAULT_LLM_TIMEOUT_SECONDS,
        maximum=MAX_LLM_TIMEOUT_SECONDS,
    )
    llm_max_retries = _parse_int(
        "LLM_MAX_RETRIES",
        file_values,
        env,
        default=DEFAULT_LLM_MAX_RETRIES,
        minimum=0,
        maximum=MAX_LLM_MAX_RETRIES,
    )

    return Settings(
        llm_api_key=llm_api_key,
        llm_base_url=llm_base_url,
        model_name=model_name,
        embedding_model=embedding_model,
        memory_db=memory_db,
        max_iterations=max_iterations,
        max_history_turns=max_history_turns,
        top_k=top_k,
        max_profile_facts=max_profile_facts,
        max_profile_facts_per_category=max_profile_facts_per_category,
        llm_timeout_seconds=llm_timeout_seconds,
        llm_max_retries=llm_max_retries,
    )
