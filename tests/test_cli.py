"""Offline tests for the study_buddy CLI."""

from __future__ import annotations

import io
import json
import logging
import sqlite3
from collections.abc import Sequence
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import pytest

from study_buddy import cli
from study_buddy.config import Settings
from study_buddy.errors import (
    ConfigError,
    EmbeddingError,
    LLMError,
    MaxIterationsError,
    MemoryStoreError,
)
from study_buddy.models import (
    Category,
    LLMResponse,
    Memory,
    Message,
    ToolRequest,
    ToolSchema,
)
from study_buddy.store import MemoryStore
from tests.fakes import FakeEmbedder


class _FakeLLM:
    def __init__(self, responses: list[LLMResponse | Exception]) -> None:
        self._responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    def send(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSchema],
        system: str,
    ) -> LLMResponse:
        self.calls.append({"messages": messages, "tools": tools, "system": system})
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class _FakeStore:
    def __init__(self, memories: list[Memory] | None = None) -> None:
        self._memories: dict[int, Memory] = {m.id: m for m in (memories or [])}
        self.deleted: list[int] = []
        self.closed = False

    def list_all(self) -> list[Memory]:
        return list(self._memories.values())

    def versions(self, memory_id: int) -> list[Memory]:
        if memory_id not in self._memories:
            return []
        chain = [self._memories[memory_id]]
        for mem in self._memories.values():
            if mem.superseded_by == memory_id:
                chain.append(mem)
        return chain

    def delete(self, memory_id: int) -> list[int]:
        ids = [m.id for m in self.versions(memory_id)]
        for mid in ids:
            self._memories.pop(mid, None)
        self.deleted.extend(ids)
        return ids

    def active(self) -> list[Memory]:
        return [m for m in self._memories.values() if m.superseded_by is None]

    def close(self) -> None:
        self.closed = True


def _make_settings(tmp_path: Path, *, api_key: str = "secret-key-123") -> Settings:
    return Settings(
        llm_api_key=api_key,
        llm_base_url="https://example.invalid",
        model_name="fake-model",
        memory_db=tmp_path / "memory.db",
    )


def _make_memory(
    memory_id: int = 1,
    text: str = "Exam on Friday",
    category: Category = Category.EXAM_DATE,
    event_date: date | None = date(2027, 1, 15),
    superseded_by: int | None = None,
) -> Memory:
    return Memory(
        id=memory_id,
        text=text,
        category=category,
        event_date=event_date,
        superseded_by=superseded_by,
        created_at=datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc),
    )


def test_single_question_prints_answer_and_passes_profile(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    store = _FakeStore([_make_memory(1, "Math exam soon")])
    llm = _FakeLLM([LLMResponse(text="Hello\nWorld\x07!")])

    monkeypatch.setattr(cli, "load_settings", lambda **_: _make_settings(tmp_path))
    monkeypatch.setattr(cli, "_open_store", lambda _: store)
    monkeypatch.setattr(cli, "build_llm_client", lambda _: llm)

    code = cli.main(["Hi there"])
    assert code == 0
    captured = capsys.readouterr()
    assert captured.out == "Hello\nWorld!\n"
    assert store.closed
    assert llm.calls[0]["system"] is not None
    assert any("Math exam soon" in (msg.content or "") for msg in llm.calls[0]["messages"])


@pytest.mark.parametrize("exit_cmd", ["exit", "quit", "EXIT"])
def test_interactive_turns_blank_ignored_and_exit_command(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    exit_cmd: str,
) -> None:
    store = _FakeStore()
    llm = _FakeLLM([LLMResponse(text="Reply 1"), LLMResponse(text="Reply 2")])
    inputs = iter(["   ", "first", "second", exit_cmd])

    monkeypatch.setattr(cli, "load_settings", lambda **_: _make_settings(tmp_path))
    monkeypatch.setattr(cli, "_open_store", lambda _: store)
    monkeypatch.setattr(cli, "build_llm_client", lambda _: llm)
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    code = cli.main([])
    assert code == 0
    assert len(llm.calls) == 2
    out = capsys.readouterr().out
    assert "Reply 1" in out
    assert "Reply 2" in out


def test_interactive_eof_ends_chat(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    store = _FakeStore()
    llm = _FakeLLM([])

    def _eof(_: str) -> str:
        raise EOFError

    monkeypatch.setattr(cli, "load_settings", lambda **_: _make_settings(tmp_path))
    monkeypatch.setattr(cli, "_open_store", lambda _: store)
    monkeypatch.setattr(cli, "build_llm_client", lambda _: llm)
    monkeypatch.setattr("builtins.input", _eof)

    assert cli.main([]) == 0


def test_interactive_recovers_after_llm_and_max_iterations_errors(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    store = _FakeStore()
    llm = _FakeLLM(
        [
            LLMError("boom"),
            MaxIterationsError(10),
            LLMResponse(text="Still works"),
        ]
    )
    inputs = iter(["q1", "q2", "q3", "quit"])

    monkeypatch.setattr(cli, "load_settings", lambda **_: _make_settings(tmp_path))
    monkeypatch.setattr(cli, "_open_store", lambda _: store)
    monkeypatch.setattr(cli, "build_llm_client", lambda _: llm)
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    code = cli.main([])
    assert code == 0
    captured = capsys.readouterr()
    assert "Still works" in captured.out
    assert "Error: LLM request failed." in captured.err
    assert "stopped after 10 iterations" in captured.err


def test_verbosity_levels_and_http_loggers_quiet(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    store = _FakeStore()
    monkeypatch.setattr(cli, "load_settings", lambda **_: _make_settings(tmp_path))
    monkeypatch.setattr(cli, "_open_store", lambda _: store)

    cli.main(["-v", "--list-memories"])
    assert logging.getLogger().level == logging.INFO
    assert logging.getLogger("httpx").level == logging.WARNING
    assert logging.getLogger("httpcore").level == logging.WARNING

    cli.main(["-vv", "--list-memories"])
    assert logging.getLogger().level == logging.DEBUG
    assert logging.getLogger("httpx").level == logging.WARNING
    assert logging.getLogger("httpcore").level == logging.WARNING


def test_list_memories_empty_and_populated(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    empty_store = _FakeStore()
    monkeypatch.setattr(cli, "load_settings", lambda **kw: _make_settings(tmp_path, api_key=""))
    monkeypatch.setattr(cli, "_open_store", lambda _: empty_store)

    assert cli.main(["--list-memories"]) == 0
    assert "No memories stored." in capsys.readouterr().out

    store = _FakeStore(
        [
            _make_memory(1, "old\x00fact", superseded_by=2),
            _make_memory(2, "new fact"),
        ]
    )
    monkeypatch.setattr(cli, "_open_store", lambda _: store)

    assert cli.main(["--list-memories"]) == 0
    out = capsys.readouterr().out
    assert "oldfact" in out
    assert "[replaced by #2]" in out
    assert "new fact" in out


@pytest.mark.parametrize("reply", ["yes", " YES "])
def test_delete_memory_confirmed_removes_chain(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    reply: str,
) -> None:
    store = _FakeStore(
        [
            _make_memory(1, "old", superseded_by=2),
            _make_memory(2, "new"),
        ]
    )
    monkeypatch.setattr(cli, "load_settings", lambda **_: _make_settings(tmp_path))
    monkeypatch.setattr(cli, "_open_store", lambda _: store)
    monkeypatch.setattr("builtins.input", lambda _: reply)

    assert cli.main(["--delete-memory", "2"]) == 0
    assert set(store.deleted) == {1, 2}
    assert "Deleted 2 memory record(s)." in capsys.readouterr().out


@pytest.mark.parametrize("reply", ["n", "", EOFError(), KeyboardInterrupt()])
def test_delete_memory_cancelled_changes_nothing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    reply: str | BaseException,
) -> None:
    store = _FakeStore([_make_memory(1, "keep me")])
    monkeypatch.setattr(cli, "load_settings", lambda **_: _make_settings(tmp_path))
    monkeypatch.setattr(cli, "_open_store", lambda _: store)

    def _prompt(_: str) -> str:
        if isinstance(reply, BaseException):
            raise reply
        return reply

    monkeypatch.setattr("builtins.input", _prompt)
    code = cli.main(["--delete-memory", "1"])
    expected = 130 if isinstance(reply, KeyboardInterrupt) else 0
    assert code == expected
    assert store.deleted == []


def test_delete_unknown_id_exits_2(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    store = _FakeStore()
    monkeypatch.setattr(cli, "load_settings", lambda **_: _make_settings(tmp_path))
    monkeypatch.setattr(cli, "_open_store", lambda _: store)

    assert cli.main(["--delete-memory", "99"]) == 2
    assert "not found" in capsys.readouterr().err


@pytest.mark.parametrize(
    "argv",
    [
        ["--list-memories", "--delete-memory", "1"],
        ["--list-memories", "hello"],
        ["--delete-memory", "abc"],
        ["--delete-memory", "\u00b2"],
        ["--delete-memory", "9" * 5000],
        ["--delete-memory", "1", "hello"],
        [""],
        ["   "],
    ],
)
def test_usage_errors_exit_2(argv: list[str]) -> None:
    assert cli.main(argv) == 2


@pytest.mark.parametrize(
    ("exc", "expected"),
    [
        (ConfigError("MODEL_NAME is required and cannot be blank."), 3),
        (LLMError("secret-key-123"), 1),
        (MaxIterationsError(10), 4),
        (MemoryStoreError("C:\\private\\path\\memory.db"), 5),
        (EmbeddingError("model fail"), 5),
        (KeyboardInterrupt(), 130),
    ],
)
def test_exit_codes_and_no_secrets_or_paths(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    exc: BaseException,
    expected: int,
) -> None:
    def _boom(**_: Any) -> Settings:
        raise exc

    monkeypatch.setattr(cli, "load_settings", _boom)
    assert cli.main(["hello"]) == expected
    err = capsys.readouterr().err
    assert "secret-key-123" not in err
    assert "C:\\private" not in err
    assert "Traceback" not in err


def test_non_ascii_on_narrow_console_encoding() -> None:
    raw = io.BytesIO()
    wrapper = io.TextIOWrapper(raw, encoding="ascii", errors="strict")
    cli._write_line("caf\u00e9 \u2603", wrapper)
    assert raw.getvalue().replace(b"\r\n", b"\n") == b"caf? ?\n"


_SETTING_NAMES = (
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
)


def _use_real_settings_without_llm(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Run the real ``load_settings`` and ``MemoryStore`` in ``tmp_path`` with no LLM settings."""
    for name in _SETTING_NAMES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "FastEmbedClient", lambda *_, **__: FakeEmbedder())


def _seed_chain(tmp_path: Path) -> None:
    """Store a three-version chain (#1, #2, #3) and one unrelated fact (#4)."""
    store = MemoryStore(tmp_path / "data" / "memory.db", FakeEmbedder())
    try:
        first = store.save("first version", Category.GOAL)
        second = store.save("second version", Category.GOAL, replaces_id=first.id)
        store.save("third version", Category.GOAL, replaces_id=second.id)
        store.save("unrelated fact", Category.SUBJECT)
    finally:
        store.close()


def test_list_and_delete_work_without_llm_settings(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _use_real_settings_without_llm(monkeypatch, tmp_path)
    _seed_chain(tmp_path)
    shown: list[str] = []

    def _confirm(_: str) -> str:
        shown.append(capsys.readouterr().out)
        return "yes"

    monkeypatch.setattr("builtins.input", _confirm)

    assert cli.main(["--list-memories"]) == 0
    assert "[replaced by #2]" in capsys.readouterr().out

    assert cli.main(["--delete-memory", "3"]) == 0
    for text in ("first version", "second version", "third version"):
        assert text in shown[0]
    assert "unrelated fact" not in shown[0]
    assert "Deleted 3 memory record(s)." in capsys.readouterr().out

    assert cli.main(["--list-memories"]) == 0
    out = capsys.readouterr().out
    assert "unrelated fact" in out
    assert "version" not in out


def test_chat_without_api_key_names_the_missing_setting(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _use_real_settings_without_llm(monkeypatch, tmp_path)

    assert cli.main(["hello"]) == 3
    assert "LLM_API_KEY" in capsys.readouterr().err


def test_profile_fact_is_capped_at_memory_limit(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    llm = _FakeLLM([LLMResponse(text="ok")])
    monkeypatch.setattr(cli, "load_settings", lambda **_: _make_settings(tmp_path))
    monkeypatch.setattr(cli, "_open_store", lambda _: _FakeStore([_make_memory(1, "x" * 2000)]))
    monkeypatch.setattr(cli, "build_llm_client", lambda _: llm)

    assert cli.main(["hi"]) == 0
    sent = "".join(msg.content or "" for msg in llm.calls[0]["messages"])
    assert "truncated" in sent
    assert "x" * 501 not in sent


def test_answer_control_characters_do_not_reach_terminal(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    llm = _FakeLLM([LLMResponse(text="a\r\nb\rc\x1b[2Jd\u202ee")])
    monkeypatch.setattr(cli, "load_settings", lambda **_: _make_settings(tmp_path))
    monkeypatch.setattr(cli, "_open_store", lambda _: _FakeStore())
    monkeypatch.setattr(cli, "build_llm_client", lambda _: llm)

    assert cli.main(["hi"]) == 0
    assert capsys.readouterr().out == "a\nb\nc[2Jde\n"


def test_history_stays_valid_after_failed_turns(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    tool_call = ToolRequest(id="call-1", name="no_such_tool", arguments={})
    llm = _FakeLLM(
        [
            LLMError("boom"),
            LLMResponse(text="", tool_requests=(tool_call,)),
            LLMResponse(text="Still works"),
        ]
    )
    settings = Settings(
        llm_api_key="secret-key-123",
        llm_base_url="https://example.invalid",
        model_name="fake-model",
        memory_db=tmp_path / "memory.db",
        max_iterations=1,
    )
    inputs = iter(["q1", "q2", "q3", "quit"])
    monkeypatch.setattr(cli, "load_settings", lambda **_: settings)
    monkeypatch.setattr(cli, "_open_store", lambda _: _FakeStore())
    monkeypatch.setattr(cli, "build_llm_client", lambda _: llm)
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    assert cli.main([]) == 0
    captured = capsys.readouterr()
    assert "stopped after 1 iterations" in captured.err
    assert "Still works" in captured.out

    messages = llm.calls[-1]["messages"]
    requested = [req.id for msg in messages for req in msg.tool_requests]
    answered = [msg.tool_call_id for msg in messages if msg.tool_call_id is not None]
    assert requested == answered == ["call-1"]


def test_ctrl_c_during_chat_exits_130(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    store = _FakeStore()

    def _interrupt(_: str) -> str:
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, "load_settings", lambda **_: _make_settings(tmp_path))
    monkeypatch.setattr(cli, "_open_store", lambda _: store)
    monkeypatch.setattr(cli, "build_llm_client", lambda _: _FakeLLM([]))
    monkeypatch.setattr("builtins.input", _interrupt)

    assert cli.main([]) == 130
    assert store.closed


@pytest.mark.parametrize(
    ("flags", "traceback_shown"),
    [([], False), (["-v"], False), (["-vv"], True)],
)
def test_unexpected_error_shows_traceback_only_at_debug(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    flags: list[str],
    traceback_shown: bool,
) -> None:
    llm = _FakeLLM([RuntimeError("boom")])
    monkeypatch.setattr(cli, "load_settings", lambda **_: _make_settings(tmp_path))
    monkeypatch.setattr(cli, "_open_store", lambda _: _FakeStore())
    monkeypatch.setattr(cli, "build_llm_client", lambda _: llm)

    assert cli.main([*flags, "hello"]) == 1
    captured = capsys.readouterr()
    assert "Error: an unexpected error occurred." in captured.err
    assert ("Traceback" in captured.err) is traceback_shown
    assert "secret-key-123" not in captured.out + captured.err


_EXPORT_KEYS = frozenset({"id", "text", "category", "created_at", "event_date", "superseded_by"})


def _snapshot(path: Path) -> tuple[list[Any], list[Any]]:
    """Every column of every row, including embeddings and ``meta``."""
    conn = sqlite3.connect(path)
    try:
        return (
            conn.execute("SELECT * FROM memories ORDER BY id").fetchall(),
            conn.execute("SELECT * FROM meta ORDER BY key").fetchall(),
        )
    finally:
        conn.close()


def _run_sql(path: Path, sql: str) -> None:
    conn = sqlite3.connect(path)
    try:
        with conn:
            conn.execute(sql)
    finally:
        conn.close()


def test_export_memories_empty_db(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    settings = _make_settings(tmp_path)
    monkeypatch.setattr(cli, "load_settings", lambda **_: settings)
    monkeypatch.setattr(
        cli,
        "FastEmbedClient",
        lambda *_args, **_kwargs: FakeEmbedder(),
    )

    assert cli.main(["--export-memories"]) == 0
    captured = capsys.readouterr()
    assert json.loads(captured.out) == []
    assert captured.out.strip() == "[]"


def test_export_memories_replaced_dated_and_exact_keys(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    settings = _make_settings(tmp_path)
    embedder = FakeEmbedder()
    store = MemoryStore(settings.memory_db, embedder)
    first = store.save("Biology exam soon", Category.EXAM_DATE, event_date=date(2026, 5, 1))
    second = store.save(
        "Biology exam moved",
        Category.EXAM_DATE,
        event_date=date(2026, 5, 10),
        replaces_id=first.id,
    )
    store.close()
    rows_before = _snapshot(settings.memory_db)

    monkeypatch.setattr(cli, "load_settings", lambda **_: settings)
    monkeypatch.setattr(cli, "FastEmbedClient", lambda *_args, **_kwargs: embedder)

    assert cli.main(["--export-memories"]) == 0
    captured = capsys.readouterr()
    data = json.loads(captured.out)
    assert [item["id"] for item in data] == [first.id, second.id]
    assert all(set(item.keys()) == _EXPORT_KEYS for item in data)
    assert data[0]["superseded_by"] == second.id
    assert data[0]["event_date"] == "2026-05-01"
    assert data[0]["category"] == "exam_date"
    assert data[1]["superseded_by"] is None
    assert data[1]["event_date"] == "2026-05-10"

    assert _snapshot(settings.memory_db) == rows_before


def test_export_memories_ascii_escapes_and_raw_text(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    settings = _make_settings(tmp_path)
    raw_text = "Café résumé 日本語\x07\nline2"
    embedder = FakeEmbedder()
    store = MemoryStore(settings.memory_db, embedder)
    store.save(raw_text, Category.PREFERENCE)
    store.close()

    monkeypatch.setattr(cli, "load_settings", lambda **_: settings)
    monkeypatch.setattr(cli, "FastEmbedClient", lambda *_args, **_kwargs: embedder)

    assert cli.main(["--export-memories"]) == 0
    captured = capsys.readouterr()
    assert captured.out.isascii()
    data = json.loads(captured.out)
    assert data[0]["text"] == raw_text


def test_export_memories_parses_json_with_vv(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    settings = _make_settings(tmp_path)
    monkeypatch.setattr(cli, "load_settings", lambda **_: settings)
    monkeypatch.setattr(cli, "FastEmbedClient", lambda *_args, **_kwargs: FakeEmbedder())
    original_list_all = MemoryStore.list_all

    def _logging_list_all(self: MemoryStore) -> list[Memory]:
        logging.getLogger("study_buddy.store").debug("probe-log")
        return original_list_all(self)

    monkeypatch.setattr(MemoryStore, "list_all", _logging_list_all)

    assert cli.main(["-vv", "--export-memories"]) == 0
    captured = capsys.readouterr()
    assert json.loads(captured.out) == []
    assert "probe-log" in captured.err


def test_export_memories_without_gemini_key(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _use_real_settings_without_llm(monkeypatch, tmp_path)

    assert cli.main(["--export-memories"]) == 0
    assert json.loads(capsys.readouterr().out) == []


def test_export_memories_allows_model_mismatch_but_list_refuses(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    settings = _make_settings(tmp_path)
    other_embedder = FakeEmbedder(model_name="other-model")
    store = MemoryStore(settings.memory_db, other_embedder)
    store.save("Saved under old model", Category.PREFERENCE)
    store.close()

    current_embedder = FakeEmbedder(model_name=settings.embedding_model)
    monkeypatch.setattr(cli, "load_settings", lambda **_: settings)
    monkeypatch.setattr(cli, "FastEmbedClient", lambda *_args, **_kwargs: current_embedder)

    assert cli.main(["--export-memories"]) == 0
    export_out = capsys.readouterr().out
    assert json.loads(export_out)[0]["text"] == "Saved under old model"

    assert cli.main(["--list-memories"]) == 5
    list_captured = capsys.readouterr()
    assert list_captured.out == ""
    assert "Error: memory store operation failed." in list_captured.err

    monkeypatch.setattr(cli, "build_llm_client", lambda _: _FakeLLM([]))
    assert cli.main(["hi"]) == 5
    assert capsys.readouterr().out == ""


def test_export_memories_damaged_db_exits_5(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    settings = _make_settings(tmp_path)
    settings.memory_db.write_bytes(b"not a sqlite database")

    monkeypatch.setattr(cli, "load_settings", lambda **_: settings)
    monkeypatch.setattr(cli, "FastEmbedClient", lambda *_args, **_kwargs: FakeEmbedder())

    assert cli.main(["--export-memories"]) == 5
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Error: memory store operation failed." in captured.err


def test_export_memories_bad_row_exits_5_without_partial_output(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    settings = _make_settings(tmp_path)
    store = MemoryStore(settings.memory_db, FakeEmbedder())
    store.save("Good fact", Category.GOAL)
    store.save("Bad fact", Category.PREFERENCE)
    store.close()
    _run_sql(settings.memory_db, "UPDATE memories SET category = 'bogus' WHERE id = 2")

    monkeypatch.setattr(cli, "load_settings", lambda **_: settings)
    monkeypatch.setattr(cli, "FastEmbedClient", lambda *_args, **_kwargs: FakeEmbedder())

    assert cli.main(["--export-memories"]) == 5
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Error: memory store operation failed." in captured.err


def test_export_memories_does_not_record_missing_model_name(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    settings = _make_settings(tmp_path)
    store = MemoryStore(settings.memory_db, FakeEmbedder())
    store.save("Kept fact", Category.GOAL)
    store.close()
    _run_sql(settings.memory_db, "DELETE FROM meta WHERE key = 'embedding_model'")
    before = _snapshot(settings.memory_db)

    monkeypatch.setattr(cli, "load_settings", lambda **_: settings)
    monkeypatch.setattr(cli, "FastEmbedClient", lambda *_args, **_kwargs: FakeEmbedder())

    assert cli.main(["--export-memories"]) == 0
    assert json.loads(capsys.readouterr().out)[0]["text"] == "Kept fact"
    assert _snapshot(settings.memory_db) == before


@pytest.mark.parametrize(
    "argv",
    [
        ["--export-memories", "--list-memories"],
        ["--export-memories", "--delete-memory", "1"],
        ["--export-memories", "hello"],
    ],
)
def test_export_memories_invalid_flag_combinations(
    argv: list[str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli.main(argv) == 2
    assert capsys.readouterr().out == ""


def test_wipe_memories_confirmed_deletes_all(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    settings = _make_settings(tmp_path)
    store = MemoryStore(settings.memory_db, FakeEmbedder())
    old = store.save("Old fact", Category.GOAL)
    store.save("New fact", Category.GOAL, replaces_id=old.id)
    store.close()

    seen_require_llm: list[bool] = []

    def fake_load_settings(*, require_llm: bool = True) -> Settings:
        seen_require_llm.append(require_llm)
        return settings

    monkeypatch.setattr(cli, "load_settings", fake_load_settings)
    monkeypatch.setattr(cli, "FastEmbedClient", lambda *_args, **_kwargs: FakeEmbedder())
    monkeypatch.setattr("builtins.input", lambda _: "wipe")

    assert cli.main(["--wipe-memories"]) == 0
    assert seen_require_llm == [False]
    out = capsys.readouterr().out
    assert "This will permanently delete all 2 memory record(s)." in out
    assert "Deleted 2 memory record(s)." in out

    check = MemoryStore(settings.memory_db, FakeEmbedder())
    try:
        assert check.count() == 0
    finally:
        check.close()


@pytest.mark.parametrize("answer", ["yes", "", "   ", None])
def test_wipe_memories_declined_or_eof_changes_nothing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    answer: str | None,
) -> None:
    settings = _make_settings(tmp_path)
    store = MemoryStore(settings.memory_db, FakeEmbedder())
    store.save("Kept fact", Category.GOAL)
    store.close()

    def fake_input(_prompt: str) -> str:
        if answer is None:
            raise EOFError
        return answer

    monkeypatch.setattr(cli, "load_settings", lambda **_: settings)
    monkeypatch.setattr(cli, "FastEmbedClient", lambda *_args, **_kwargs: FakeEmbedder())
    monkeypatch.setattr("builtins.input", fake_input)

    assert cli.main(["--wipe-memories"]) == 0
    assert "Wipe cancelled." in capsys.readouterr().out

    check = MemoryStore(settings.memory_db, FakeEmbedder())
    try:
        assert check.count() == 1
    finally:
        check.close()


def test_wipe_memories_empty_store_asks_nothing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    settings = _make_settings(tmp_path)
    MemoryStore(settings.memory_db, FakeEmbedder()).close()

    def fail_input(_prompt: str) -> str:
        raise AssertionError("input() should not be called on an empty store")

    monkeypatch.setattr(cli, "load_settings", lambda **_: settings)
    monkeypatch.setattr(cli, "FastEmbedClient", lambda *_args, **_kwargs: FakeEmbedder())
    monkeypatch.setattr("builtins.input", fail_input)

    assert cli.main(["--wipe-memories"]) == 0
    assert "No memories to delete." in capsys.readouterr().out


def test_wipe_memories_allows_model_mismatch(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    settings = _make_settings(tmp_path)
    store = MemoryStore(settings.memory_db, FakeEmbedder(model_name="model-a"))
    store.save("Fact from old model", Category.GOAL)
    store.close()

    monkeypatch.setattr(cli, "load_settings", lambda **_: settings)
    monkeypatch.setattr(
        cli, "FastEmbedClient", lambda *_args, **_kwargs: FakeEmbedder(model_name="model-b")
    )
    monkeypatch.setattr("builtins.input", lambda _: "wipe")

    assert cli.main(["--wipe-memories"]) == 0
    assert "Deleted 1 memory record(s)." in capsys.readouterr().out


@pytest.mark.parametrize(
    "argv",
    [
        ["--wipe-memories", "--list-memories"],
        ["--wipe-memories", "--export-memories"],
        ["--wipe-memories", "--delete-memory", "1"],
        ["--wipe-memories", "hello"],
    ],
)
def test_wipe_memories_invalid_flag_combinations(
    argv: list[str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # If the guard regressed, loading real settings would open the real database.
    loaded: list[bool] = []

    def refuse_load_settings(**_: object) -> Settings:
        loaded.append(True)
        raise AssertionError("settings must not be loaded")

    monkeypatch.setattr(cli, "load_settings", refuse_load_settings)

    assert cli.main(argv) == 2
    assert loaded == []
    assert capsys.readouterr().out == ""


def test_wipe_memories_removes_an_unreadable_row(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    settings = _make_settings(tmp_path)
    store = MemoryStore(settings.memory_db, FakeEmbedder())
    store.save("Damaged fact", Category.GOAL)
    store.close()
    conn = sqlite3.connect(str(settings.memory_db))
    with conn:
        conn.execute("UPDATE memories SET category = 'bogus'")
    conn.close()

    monkeypatch.setattr(cli, "load_settings", lambda **_: settings)
    monkeypatch.setattr(cli, "FastEmbedClient", lambda *_args, **_kwargs: FakeEmbedder())
    monkeypatch.setattr("builtins.input", lambda _: "wipe")

    assert cli.main(["--wipe-memories"]) == 0
    assert "Deleted 1 memory record(s)." in capsys.readouterr().out

    check = MemoryStore(settings.memory_db, FakeEmbedder())
    try:
        assert check.count() == 0
    finally:
        check.close()


def test_registered_tools_cannot_delete_or_wipe(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from study_buddy.tools import build_default_registry

    settings = _make_settings(tmp_path)
    store = MemoryStore(settings.memory_db, FakeEmbedder())
    deletions: list[str] = []
    monkeypatch.setattr(store, "delete", lambda *_: deletions.append("delete"))
    monkeypatch.setattr(store, "delete_all", lambda: deletions.append("delete_all"))
    try:
        registry = build_default_registry(settings, store)
        assert {schema.name for schema in registry.schemas()} == {"save_memory", "search_memory"}

        registry.execute("save_memory", {"text": "Wants to pass algebra", "category": "goal"})
        old_id = store.active()[0].id
        registry.execute(
            "save_memory",
            {"text": "Wants to ace algebra", "category": "goal", "replaces_id": old_id},
        )
        registry.execute("search_memory", {"query": "algebra"})

        # Both saves ran, so the handlers were really exercised.
        assert store.count() == 2
        assert deletions == []
    finally:
        store.close()
