"""Tests for study_buddy.config."""

from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from study_buddy.config import (
    DEFAULT_EMBEDDING_MODEL,
    DEFAULT_LLM_MAX_RETRIES,
    DEFAULT_LLM_TIMEOUT_SECONDS,
    DEFAULT_MAX_HISTORY_TURNS,
    DEFAULT_MAX_ITERATIONS,
    DEFAULT_MAX_PROFILE_FACTS,
    DEFAULT_MAX_PROFILE_FACTS_PER_CATEGORY,
    DEFAULT_TOP_K,
    MAX_LLM_MAX_RETRIES,
    MAX_LLM_TIMEOUT_SECONDS,
    MAX_MAX_HISTORY_TURNS,
    MAX_MAX_ITERATIONS,
    MAX_MAX_PROFILE_FACTS,
    MAX_MAX_PROFILE_FACTS_PER_CATEGORY,
    MAX_MEMORY_CHARS,
    MAX_OBSERVATION_CHARS,
    MAX_SAVES_PER_TURN,
    MAX_TOP_K,
    load_settings,
)
from study_buddy.errors import ConfigError

REQUIRED_ENV = {
    "LLM_API_KEY": "fake-key-12345",
    "LLM_BASE_URL": "https://api.example.com/v1",
    "MODEL_NAME": "fake-model",
}


def _clear_known_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in (
        "LLM_API_KEY",
        "LLM_BASE_URL",
        "MODEL_NAME",
        "EMBEDDING_MODEL",
        "MEMORY_DB",
        "MAX_ITERATIONS",
        "MAX_HISTORY_TURNS",
        "TOP_K",
        "MAX_PROFILE_FACTS",
        "MAX_PROFILE_FACTS_PER_CATEGORY",
        "LLM_TIMEOUT_SECONDS",
        "LLM_MAX_RETRIES",
    ):
        monkeypatch.delenv(key, raising=False)


def _write_env(path: Path, values: dict[str, str], *, encoding: str = "utf-8") -> Path:
    lines = [f"{k}={v}" for k, v in values.items()]
    path.write_text("\n".join(lines) + "\n", encoding=encoding)
    return path


def _assert_unchained(error: BaseException) -> None:
    """The original exception may hold the bad value, so nothing may be chained."""
    assert error.__cause__ is None
    assert error.__context__ is None


def test_defaults_with_required_keys_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_known_env(monkeypatch)
    env_file = _write_env(tmp_path / ".env", REQUIRED_ENV)

    settings = load_settings(env_file)

    assert settings.llm_api_key == "fake-key-12345"
    assert settings.llm_base_url == "https://api.example.com/v1"
    assert settings.model_name == "fake-model"
    assert settings.embedding_model == DEFAULT_EMBEDDING_MODEL
    assert settings.memory_db == (Path.cwd() / "data/memory.db").resolve()
    assert settings.max_iterations == DEFAULT_MAX_ITERATIONS
    assert settings.max_history_turns == DEFAULT_MAX_HISTORY_TURNS == 10
    assert settings.top_k == DEFAULT_TOP_K
    assert settings.max_profile_facts == DEFAULT_MAX_PROFILE_FACTS
    assert settings.max_profile_facts_per_category == DEFAULT_MAX_PROFILE_FACTS_PER_CATEGORY
    assert settings.llm_timeout_seconds == DEFAULT_LLM_TIMEOUT_SECONDS
    assert settings.llm_max_retries == DEFAULT_LLM_MAX_RETRIES
    assert settings.max_observation_chars == MAX_OBSERVATION_CHARS
    assert settings.max_memory_chars == MAX_MEMORY_CHARS
    assert settings.max_saves_per_turn == MAX_SAVES_PER_TURN


def test_env_overrides_file_and_works_without_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_known_env(monkeypatch)
    for key, value in REQUIRED_ENV.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("MODEL_NAME", "from-env")

    missing_file = tmp_path / "does-not-exist.env"
    settings = load_settings(missing_file)
    assert settings.model_name == "from-env"

    env_file = _write_env(tmp_path / ".env", {**REQUIRED_ENV, "MODEL_NAME": "from-file"})
    settings = load_settings(env_file)
    assert settings.model_name == "from-env"


def test_utf8_bom_env_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Behaviour test only: python-dotenv also strips a BOM, so this does not prove
    # that reading with utf-8-sig is required.
    _clear_known_env(monkeypatch)
    env_file = _write_env(tmp_path / ".env", REQUIRED_ENV, encoding="utf-8-sig")

    settings = load_settings(env_file)
    assert settings.llm_api_key == "fake-key-12345"


@pytest.mark.parametrize("missing_key", ["LLM_API_KEY", "LLM_BASE_URL", "MODEL_NAME"])
def test_missing_or_blank_required_key_raises(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    missing_key: str,
) -> None:
    _clear_known_env(monkeypatch)
    values = {k: v for k, v in REQUIRED_ENV.items() if k != missing_key}
    env_file = _write_env(tmp_path / ".env", values)

    with pytest.raises(ConfigError, match=missing_key):
        load_settings(env_file)

    values[missing_key] = "   "
    _write_env(env_file, values)
    with pytest.raises(ConfigError, match=missing_key):
        load_settings(env_file)


@pytest.mark.parametrize(
    ("key", "bad_value"),
    [
        ("MAX_ITERATIONS", "abc"),
        ("MAX_ITERATIONS", "0"),
        ("MAX_ITERATIONS", "-1"),
        ("MAX_HISTORY_TURNS", "abc"),
        ("MAX_HISTORY_TURNS", "0"),
        ("MAX_HISTORY_TURNS", "-1"),
        ("TOP_K", "abc"),
        ("TOP_K", "0"),
        ("TOP_K", "-2"),
        ("MAX_PROFILE_FACTS", "xyz"),
        ("MAX_PROFILE_FACTS", "0"),
        ("MAX_PROFILE_FACTS", "-3"),
        ("LLM_TIMEOUT_SECONDS", "not-a-float"),
        ("LLM_TIMEOUT_SECONDS", "0"),
        ("LLM_TIMEOUT_SECONDS", "-5"),
        ("LLM_TIMEOUT_SECONDS", "nan"),
        ("LLM_TIMEOUT_SECONDS", "inf"),
        ("LLM_TIMEOUT_SECONDS", str(MAX_LLM_TIMEOUT_SECONDS + 1)),
        ("LLM_MAX_RETRIES", "abc"),
        ("LLM_MAX_RETRIES", "-1"),
        ("LLM_MAX_RETRIES", str(MAX_LLM_MAX_RETRIES + 1)),
        ("MAX_ITERATIONS", str(MAX_MAX_ITERATIONS + 1)),
        ("MAX_HISTORY_TURNS", str(MAX_MAX_HISTORY_TURNS + 1)),
        ("TOP_K", str(MAX_TOP_K + 1)),
        ("MAX_PROFILE_FACTS", str(MAX_MAX_PROFILE_FACTS + 1)),
        ("MAX_PROFILE_FACTS_PER_CATEGORY", "0"),
        ("MAX_PROFILE_FACTS_PER_CATEGORY", "-1"),
        ("MAX_PROFILE_FACTS_PER_CATEGORY", "abc"),
        ("MAX_PROFILE_FACTS_PER_CATEGORY", "1.5"),
        ("MAX_PROFILE_FACTS_PER_CATEGORY", str(MAX_MAX_PROFILE_FACTS_PER_CATEGORY + 1)),
    ],
)
def test_invalid_limits_raise_without_leaking_value(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    key: str,
    bad_value: str,
) -> None:
    _clear_known_env(monkeypatch)
    env_file = _write_env(tmp_path / ".env", {**REQUIRED_ENV, key: bad_value})

    with pytest.raises(ConfigError) as exc_info:
        load_settings(env_file)

    message = str(exc_info.value)
    assert key in message
    if len(bad_value) > 1:
        assert bad_value not in message
    _assert_unchained(exc_info.value)


def test_zero_retries_accepted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_known_env(monkeypatch)
    env_file = _write_env(tmp_path / ".env", {**REQUIRED_ENV, "LLM_MAX_RETRIES": "0"})

    settings = load_settings(env_file)
    assert settings.llm_max_retries == 0


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://api.example.com/v1",
        "https:///no-host",
        "https://user:secret-pass@api.example.com/v1",
        "https://api.example.com/v1?key=secret",
        "https://api.example.com/v1#frag",
        "https://api.example.com:notaport/v1",
        "https://api.example.com/v1?",
        "https://api.example.com/v1#",
        "https://api.exa mple.com/v1",
        "https://api.example.com\\v1",
    ],
)
def test_unsafe_base_url_rejected_without_leaking_value(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    bad_url: str,
) -> None:
    _clear_known_env(monkeypatch)
    env_file = _write_env(tmp_path / ".env", {**REQUIRED_ENV, "LLM_BASE_URL": bad_url})

    with pytest.raises(ConfigError) as exc_info:
        load_settings(env_file)

    message = str(exc_info.value)
    assert "LLM_BASE_URL" in message
    assert bad_url not in message
    assert "secret-pass" not in message
    _assert_unchained(exc_info.value)


def _load_with(tmp_path: Path, values: dict[str, str]) -> ConfigError:
    """Load settings that must be refused and return the error."""
    env_file = _write_env(tmp_path / ".env", {**REQUIRED_ENV, **values})
    with pytest.raises(ConfigError) as exc_info:
        load_settings(env_file)
    _assert_unchained(exc_info.value)
    return exc_info.value


def test_directory_and_root_database_paths_rejected(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_known_env(monkeypatch)

    error = _load_with(tmp_path, {"MEMORY_DB": str(tmp_path)})
    assert "directory or device" in str(error)

    error = _load_with(tmp_path, {"MEMORY_DB": tmp_path.anchor})
    assert "filesystem root" in str(error)


def test_home_database_path_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_known_env(monkeypatch)
    # A home folder that does not exist, so only the home check can refuse it.
    fake_home = tmp_path / "home"
    monkeypatch.setattr(Path, "home", lambda: fake_home)

    error = _load_with(tmp_path, {"MEMORY_DB": str(fake_home)})
    assert "home directory" in str(error)


@pytest.mark.parametrize(
    "bad_path",
    [
        "~",
        "~/memory.db",
        "%USERPROFILE%\\memory.db",
        "newdir\\",
        "newdir/",
        "NUL",
        "CON",
        "data/aux",
        "nul.db",
        "CONIN$",
        "CONOUT$",
        "COM\u00b9",
        "LPT\u00b2",
        "data/notes:memory",
        "C:\\Users\\someone:memory",
    ],
)
def test_misleading_database_paths_rejected(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    bad_path: str,
) -> None:
    _clear_known_env(monkeypatch)

    error = _load_with(tmp_path, {"MEMORY_DB": bad_path})
    assert "MEMORY_DB" in str(error)


@pytest.mark.parametrize(
    "share",
    [
        "\\\\server\\share\\memory.db",
        "//server/share/memory.db",
        "\\/server\\share\\memory.db",
        "/\\server\\share\\memory.db",
    ],
)
def test_network_share_refused_without_resolving(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    share: str,
) -> None:
    _clear_known_env(monkeypatch)
    # pytest.fail is not an OSError, so load_settings cannot swallow it.
    monkeypatch.setattr(Path, "resolve", lambda self, strict=False: pytest.fail("contacted share"))

    error = _load_with(tmp_path, {"MEMORY_DB": share})
    assert "network share" in str(error)


def test_mapped_network_drive_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_known_env(monkeypatch)
    share = Path("\\\\server\\share\\memory.db")
    monkeypatch.setattr(Path, "resolve", lambda self, strict=False: share)

    error = _load_with(tmp_path, {"MEMORY_DB": "Z:\\memory.db"})
    assert "network share" in str(error)


def test_unusable_database_path_hides_os_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_known_env(monkeypatch)

    def _deny(self: Path, strict: bool = False) -> Path:
        raise PermissionError(13, "denied", "secret-host-path")

    monkeypatch.setattr(Path, "resolve", _deny)

    error = _load_with(tmp_path, {})
    assert str(error) == "MEMORY_DB is not a usable path."


@pytest.mark.parametrize(
    ("key", "raw_value"),
    [
        ("MEMORY_DB", '"D:\\temp\\new\\memory.db"'),
        ("LLM_BASE_URL", '"https://api.exa\\nmple.com/v1"'),
        ("LLM_API_KEY", '"abc\\ndef"'),
        ("LLM_API_KEY", "abc\u00e9def"),
        ("MEMORY_DB", "a\x00b"),
    ],
)
def test_unsupported_characters_rejected(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    key: str,
    raw_value: str,
) -> None:
    _clear_known_env(monkeypatch)

    message = str(_load_with(tmp_path, {key: raw_value}))
    assert key in message
    assert "abc" not in message
    assert "temp" not in message


def test_undecodable_env_file_rejected_without_chaining(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_known_env(monkeypatch)
    env_file = _write_env(tmp_path / ".env", REQUIRED_ENV, encoding="utf-16")

    with pytest.raises(ConfigError) as exc_info:
        load_settings(env_file)

    assert str(tmp_path) not in str(exc_info.value)
    _assert_unchained(exc_info.value)


def test_placeholders_are_not_expanded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_known_env(monkeypatch)
    key = "ab${MODEL_NAME}cd"
    env_file = _write_env(tmp_path / ".env", {**REQUIRED_ENV, "LLM_API_KEY": key})

    assert load_settings(env_file).llm_api_key == key


def test_optional_overrides_are_applied(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_known_env(monkeypatch)
    overrides = {
        "EMBEDDING_MODEL": "other-model",
        "MEMORY_DB": "other/memory.db",
        "MAX_ITERATIONS": "3",
        "MAX_HISTORY_TURNS": "7",
        "TOP_K": "4",
        "MAX_PROFILE_FACTS": "6",
        "MAX_PROFILE_FACTS_PER_CATEGORY": "3",
        "LLM_TIMEOUT_SECONDS": "12.5",
        "LLM_MAX_RETRIES": "1",
    }
    env_file = _write_env(tmp_path / ".env", {**REQUIRED_ENV, **overrides})

    settings = load_settings(env_file)

    assert settings.embedding_model == "other-model"
    assert settings.memory_db == (Path.cwd() / "other/memory.db").resolve()
    assert settings.max_iterations == 3
    assert settings.max_history_turns == 7
    assert settings.top_k == 4
    assert settings.max_profile_facts == 6
    assert settings.max_profile_facts_per_category == 3
    assert settings.llm_timeout_seconds == 12.5
    assert settings.llm_max_retries == 1


def test_blank_optional_values_use_defaults(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_known_env(monkeypatch)
    blanks = {"EMBEDDING_MODEL": "", "MEMORY_DB": "", "TOP_K": "   "}
    env_file = _write_env(tmp_path / ".env", {**REQUIRED_ENV, **blanks})

    settings = load_settings(env_file)

    assert settings.embedding_model == DEFAULT_EMBEDDING_MODEL
    assert settings.memory_db == (Path.cwd() / "data/memory.db").resolve()
    assert settings.top_k == DEFAULT_TOP_K


@pytest.mark.parametrize(
    ("key", "value", "attribute"),
    [
        ("MAX_ITERATIONS", 1, "max_iterations"),
        ("MAX_ITERATIONS", MAX_MAX_ITERATIONS, "max_iterations"),
        ("MAX_HISTORY_TURNS", 1, "max_history_turns"),
        ("MAX_HISTORY_TURNS", MAX_MAX_HISTORY_TURNS, "max_history_turns"),
        ("TOP_K", 1, "top_k"),
        ("TOP_K", MAX_TOP_K, "top_k"),
        ("MAX_PROFILE_FACTS", 1, "max_profile_facts"),
        ("MAX_PROFILE_FACTS", MAX_MAX_PROFILE_FACTS, "max_profile_facts"),
        ("MAX_PROFILE_FACTS_PER_CATEGORY", 1, "max_profile_facts_per_category"),
        (
            "MAX_PROFILE_FACTS_PER_CATEGORY",
            MAX_MAX_PROFILE_FACTS_PER_CATEGORY,
            "max_profile_facts_per_category",
        ),
        ("LLM_TIMEOUT_SECONDS", MAX_LLM_TIMEOUT_SECONDS, "llm_timeout_seconds"),
        ("LLM_MAX_RETRIES", MAX_LLM_MAX_RETRIES, "llm_max_retries"),
    ],
)
def test_limit_boundaries_accepted(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    key: str,
    value: float,
    attribute: str,
) -> None:
    _clear_known_env(monkeypatch)
    env_file = _write_env(tmp_path / ".env", {**REQUIRED_ENV, key: str(value)})

    assert getattr(load_settings(env_file), attribute) == value


def test_api_key_redacted_and_settings_frozen(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_known_env(monkeypatch)
    env_file = _write_env(tmp_path / ".env", REQUIRED_ENV)

    settings = load_settings(env_file)
    assert "fake-key-12345" not in repr(settings)
    assert settings.llm_base_url not in repr(settings)
    assert "memory.db" not in repr(settings)

    with pytest.raises(FrozenInstanceError):
        settings.model_name = "other"  # type: ignore[misc]


def test_loading_creates_nothing_on_disk(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_known_env(monkeypatch)
    db_path = tmp_path / "nested" / "memory.db"
    env_file = _write_env(tmp_path / ".env", {**REQUIRED_ENV, "MEMORY_DB": str(db_path)})

    settings = load_settings(env_file)
    assert settings.memory_db == db_path.resolve()
    assert not db_path.exists()
    assert not db_path.parent.exists()


def test_llm_settings_optional_when_not_required(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clear_known_env(monkeypatch)

    settings = load_settings(tmp_path / ".env", require_llm=False)

    assert (settings.llm_api_key, settings.llm_base_url, settings.model_name) == ("", "", "")
