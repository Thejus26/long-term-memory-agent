"""Tests for study_buddy.store.MemoryStore."""

from __future__ import annotations

import logging
import random
import sqlite3
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pytest

from study_buddy.errors import EmbeddingError, MemoryStoreError
from study_buddy.models import Category, Memory
from study_buddy.store import MemoryStore
from tests.conftest import OutsideFileGuard
from tests.fakes import FakeEmbedder


class _FixedEmbedder:
    """Deterministic embedder returning caller-chosen vectors for testing."""

    def __init__(self, vectors: dict[str, list[float]], model_name: str = "fake-embedder") -> None:
        self._vectors = vectors
        self._model_name = model_name

    @property
    def model_name(self) -> str:
        return self._model_name

    def embed_passage(self, text: str) -> list[float]:
        return list(self._vectors[text])

    def embed_query(self, text: str) -> list[float]:
        return list(self._vectors[text])


class _FailingEmbedder:
    """Embedder that raises EmbeddingError on passage or query calls."""

    def __init__(self, model_name: str = "fake-embedder") -> None:
        self._model_name = model_name

    @property
    def model_name(self) -> str:
        return self._model_name

    def embed_passage(self, text: str) -> list[float]:
        raise EmbeddingError("boom")

    def embed_query(self, text: str) -> list[float]:
        raise EmbeddingError("boom")


def test_reopen_keeps_facts_and_ids_not_reused(
    db_path: Path, outside_file: OutsideFileGuard
) -> None:
    embedder = FakeEmbedder()
    store = MemoryStore(db_path, embedder)
    first = store.save("Biology exam is on Friday", Category.EXAM_DATE)
    second = store.save("I prefer morning study sessions", Category.PREFERENCE)
    store.close()

    reopened = MemoryStore(db_path, embedder)
    assert reopened.list_all() == [first, second]
    assert reopened.search(first.text, top_k=1)[0][0] == first
    assert reopened.delete(second.id) == [second.id]
    third = reopened.save("Calculus is my weak spot", Category.WEAK_SPOT)
    assert third.id > second.id
    reopened.save("Calculus is fine now", Category.WEAK_SPOT, replaces_id=third.id)
    reopened.close()
    outside_file.assert_unchanged()


def test_version_chain_only_newest_searchable_all_listed(db_path: Path) -> None:
    embedder = FakeEmbedder()
    store = MemoryStore(db_path, embedder)
    v1 = store.save("Exam is May 1", Category.EXAM_DATE)
    v2 = store.save("Exam is May 10", Category.EXAM_DATE, replaces_id=v1.id)
    v3 = store.save("Exam is May 15", Category.EXAM_DATE, replaces_id=v2.id)

    active = store.active()
    assert [m.id for m in active] == [v3.id]
    all_rows = store.list_all()
    assert [m.id for m in all_rows] == [v1.id, v2.id, v3.id]
    assert all_rows[0].superseded_by == v2.id
    assert all_rows[1].superseded_by == v3.id
    assert all_rows[2].superseded_by is None

    results = store.search("Exam", top_k=5)
    assert [m.id for m, _ in results] == [v3.id]
    store.close()


def test_replace_failure_leaves_database_unchanged(db_path: Path) -> None:
    embedder = FakeEmbedder()
    store = MemoryStore(db_path, embedder)
    v1 = store.save("Original fact", Category.GOAL)

    # Create a trigger that aborts the UPDATE after INSERT to simulate mid-transaction failure.
    store._conn.execute(  # noqa: SLF001
        "CREATE TRIGGER fail_supersede BEFORE UPDATE ON memories "
        "BEGIN SELECT RAISE(ABORT, 'simulated failure'); END"
    )

    with pytest.raises(MemoryStoreError):
        store.save("Replacement fact", Category.GOAL, replaces_id=v1.id)

    rows = store.list_all()
    assert len(rows) == 1
    assert rows[0].id == v1.id
    assert rows[0].superseded_by is None
    store.close()


def test_bad_replaces_id_writes_nothing(db_path: Path) -> None:
    embedder = FakeEmbedder()
    store = MemoryStore(db_path, embedder)
    v1 = store.save("Fact 1", Category.GOAL)
    v2 = store.save("Fact 2", Category.GOAL, replaces_id=v1.id)
    temp = store.save("Temp fact", Category.GOAL)
    store.delete(temp.id)

    for bad_id in (9999, v1.id, temp.id):
        with pytest.raises(MemoryStoreError):
            store.save("Should not persist", Category.GOAL, replaces_id=bad_id)

    assert [m.id for m in store.list_all()] == [v1.id, v2.id]
    store.close()


def test_failed_embedding_writes_nothing(db_path: Path) -> None:
    store = MemoryStore(db_path, _FailingEmbedder())
    with pytest.raises(EmbeddingError):
        store.save("Secret fact", Category.GOAL)
    assert store.list_all() == []
    store.close()


def test_search_empty_ties_topk_excluded_and_zero_vector(db_path: Path) -> None:
    vectors = {
        "a": [1.0, 0.0],
        "b": [1.0, 0.0],
        "c": [0.0, 1.0],
        "zero": [0.0, 0.0],
        "q": [1.0, 0.0],
        "q_zero": [0.0, 0.0],
    }
    store = MemoryStore(db_path, _FixedEmbedder(vectors))
    assert store.search("q", top_k=5) == []

    m_a = store.save("a", Category.GOAL)
    m_b = store.save("b", Category.GOAL)
    m_c = store.save("c", Category.GOAL)
    m_zero = store.save("zero", Category.GOAL)

    # Ties broken newest first; top_k respected.
    top_two = store.search("q", top_k=2)
    assert [m.id for m, _ in top_two] == [m_b.id, m_a.id]
    assert top_two[0][1] == pytest.approx(1.0)
    assert top_two[1][1] == pytest.approx(1.0)

    # Zero document vector scores 0.0.
    all_res = store.search("q", top_k=10)
    scores = {m.id: s for m, s in all_res}
    assert scores[m_zero.id] == 0.0
    assert scores[m_c.id] == 0.0

    # Zero query vector scores 0.0 for everything.
    zero_q = store.search("q_zero", top_k=10)
    assert all(score == 0.0 for _, score in zero_q)
    store.close()


def test_find_active_by_text_is_exact_and_case_sensitive(db_path: Path) -> None:
    store = MemoryStore(db_path, FakeEmbedder())
    v1 = store.save("Linear Algebra", Category.SUBJECT)
    assert store.find_active_by_text("Linear Algebra") == v1
    assert store.find_active_by_text("linear algebra") is None
    store.save("Multivariable Calculus", Category.SUBJECT, replaces_id=v1.id)
    assert store.find_active_by_text("Linear Algebra") is None
    store.close()


def test_delete_newest_and_middle_version(db_path: Path) -> None:
    embedder = FakeEmbedder()
    store = MemoryStore(db_path, embedder)
    v1 = store.save("v1", Category.GOAL)
    v2 = store.save("v2", Category.GOAL, replaces_id=v1.id)
    v3 = store.save("v3", Category.GOAL, replaces_id=v2.id)

    assert [m.id for m in store.versions(v3.id)] == [v3.id, v2.id, v1.id]
    assert [m.id for m in store.versions(v2.id)] == [v2.id, v1.id]
    assert store.versions(9999) == []
    assert store.delete(9999) == []

    # Delete middle version: v2 and v1 go, v3 stays.
    assert sorted(store.delete(v2.id)) == [v1.id, v2.id]
    assert [m.id for m in store.list_all()] == [v3.id]

    # Delete newest in a fresh chain: all three go.
    a = store.save("a", Category.GOAL)
    b = store.save("b", Category.GOAL, replaces_id=a.id)
    c = store.save("c", Category.GOAL, replaces_id=b.id)
    assert sorted(store.delete(c.id)) == [a.id, b.id, c.id]
    assert [m.id for m in store.list_all()] == [v3.id]
    store.close()


def test_corrupt_file_and_model_mismatch_hide_path(db_path: Path) -> None:
    db_path.write_bytes(b"not a sqlite database at all")
    with pytest.raises(MemoryStoreError) as exc_info:
        MemoryStore(db_path, FakeEmbedder())
    assert str(exc_info.value) == _CORRUPT

    good_path = db_path.parent / "good.db"
    store = MemoryStore(good_path, FakeEmbedder(model_name="model-a"))
    store.close()

    with pytest.raises(MemoryStoreError) as mismatch_info:
        MemoryStore(good_path, FakeEmbedder(model_name="model-b"))
    assert str(mismatch_info.value) == "The memory store uses a different embedding model."


def test_sql_characters_round_trip_unchanged(db_path: Path) -> None:
    text = 'Robert\'); DROP TABLE memories; -- "quoted" %_\\'
    store = MemoryStore(db_path, FakeEmbedder())
    saved = store.save(text, Category.GOAL)
    found = store.find_active_by_text(text)
    assert found is not None
    assert found.id == saved.id
    assert found.text == text
    store.close()


def test_deleted_text_absent_from_file_bytes(db_path: Path) -> None:
    secret = "UNIQUE_MARKER_TO_ERASE_987654321"
    store = MemoryStore(db_path, FakeEmbedder())
    saved = store.save(secret, Category.GOAL)
    assert secret.encode("utf-8") in db_path.read_bytes()

    assert store.delete(saved.id) == [saved.id]
    store.close()
    assert secret.encode("utf-8") not in db_path.read_bytes()
    assert not db_path.with_name(db_path.name + "-wal").exists()


def test_sqlite_error_not_chained(db_path: Path) -> None:
    db_path.write_bytes(b"corrupt")
    with pytest.raises(MemoryStoreError) as exc_info:
        MemoryStore(db_path, FakeEmbedder())
    assert exc_info.value.__cause__ is None
    assert exc_info.value.__context__ is None
    assert not isinstance(exc_info.value, sqlite3.Error)


_CORRUPT = "The memory store is corrupt or not a valid database."
_FAILED = "Memory store operation failed."
_LOCKED = "The memory store is locked by another process."
_OPEN = "Failed to open the memory store."
_BAD_REPLACES = "Cannot replace the requested memory."
_MARKER = "SECRET_MARKER_4242"


def _assert_safe_error(
    call: Callable[[], Any], message: str, caplog: pytest.LogCaptureFixture
) -> None:
    """Assert a fixed, unchained MemoryStoreError that leaks no stored text."""
    with pytest.raises(MemoryStoreError) as exc_info:
        call()
    assert str(exc_info.value) == message
    assert exc_info.value.__cause__ is None
    assert exc_info.value.__context__ is None
    assert _MARKER not in caplog.text


@pytest.mark.parametrize("bad_id", [2**63, -(2**63) - 1])
def test_out_of_range_ids_are_unknown(db_path: Path, bad_id: int) -> None:
    store = MemoryStore(db_path, FakeEmbedder())
    saved = store.save("Fact", Category.GOAL)
    with pytest.raises(MemoryStoreError, match=_BAD_REPLACES):
        store.save("Other", Category.GOAL, replaces_id=bad_id)
    assert store.versions(bad_id) == []
    assert store.delete(bad_id) == []
    assert store.list_all() == [saved]
    store.close()


def test_unstorable_text_releases_the_write_lock(
    db_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    store = MemoryStore(db_path, _FixedEmbedder({f"{_MARKER}\ud800": [1.0], "ok": [1.0]}))
    _assert_safe_error(lambda: store.save(f"{_MARKER}\ud800", Category.GOAL), _FAILED, caplog)
    assert store._conn.in_transaction is False  # noqa: SLF001
    other = MemoryStore(db_path, _FixedEmbedder({"ok": [1.0]}))
    assert other.save("ok", Category.GOAL).text == "ok"
    other.close()
    store.close()


def test_unexpected_exception_rolls_back(db_path: Path) -> None:
    store = MemoryStore(db_path, FakeEmbedder())

    def fail() -> None:
        store._conn.execute("BEGIN IMMEDIATE")  # noqa: SLF001
        raise RuntimeError("unexpected")

    with pytest.raises(RuntimeError):
        store._run(fail)  # noqa: SLF001
    assert store._conn.in_transaction is False  # noqa: SLF001
    store.close()


@pytest.mark.parametrize(
    "corruption",
    [
        "UPDATE memories SET category = 'SECRET_MARKER_4242'",
        "UPDATE memories SET created_at = 'SECRET_MARKER_4242'",
        "UPDATE memories SET embedding = x'010203'",
        "UPDATE memories SET embedding = x'01020304'",
        "UPDATE memories SET embedding = 'abcd'",
        "UPDATE memories SET text = CAST(x'ff' AS TEXT)",
    ],
)
def test_corrupt_row_raises_safe_error_and_can_be_deleted(
    db_path: Path, corruption: str, caplog: pytest.LogCaptureFixture
) -> None:
    store = MemoryStore(db_path, FakeEmbedder())
    saved = store.save("Fact", Category.GOAL)
    store._conn.execute(corruption)  # noqa: SLF001
    _assert_safe_error(lambda: store.search("Fact", top_k=5), _CORRUPT, caplog)
    assert store.delete(saved.id) == [saved.id]
    store.close()


def test_non_finite_score_is_rejected(db_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    store = MemoryStore(db_path, _FixedEmbedder({"a": [float("nan")], "q": [1.0]}))
    store.save("a", Category.GOAL)
    _assert_safe_error(lambda: store.search("q", top_k=5), _CORRUPT, caplog)
    store.close()


def test_supersede_cycle_terminates(db_path: Path) -> None:
    store = MemoryStore(db_path, FakeEmbedder())
    a = store.save("a", Category.GOAL)
    b = store.save("b", Category.GOAL, replaces_id=a.id)
    store._conn.execute(  # noqa: SLF001
        "UPDATE memories SET superseded_by = ? WHERE id = ?", (a.id, b.id)
    )
    # Abort a runaway query so a regression fails instead of hanging.
    calls: list[int] = []

    def guard() -> int:
        calls.append(1)
        return int(len(calls) > 200)

    store._conn.set_progress_handler(guard, 1000)  # noqa: SLF001
    assert sorted(m.id for m in store.versions(a.id)) == [a.id, b.id]
    assert sorted(store.delete(a.id)) == [a.id, b.id]
    store.close()


@pytest.mark.parametrize("winner", ["fake-embedder", "other-model"])
def test_concurrent_first_open(db_path: Path, monkeypatch: pytest.MonkeyPatch, winner: str) -> None:
    real_connect = sqlite3.connect

    class RacingConnection(sqlite3.Connection):
        def execute(self, sql: str, parameters: Any = (), /) -> sqlite3.Cursor:
            if "INTO meta" in sql:
                other = real_connect(db_path, isolation_level=None)
                other.execute("INSERT INTO meta VALUES ('embedding_model', ?)", (winner,))
                other.close()
            return super().execute(sql, parameters)

    def connect(*args: Any, **kwargs: Any) -> sqlite3.Connection:
        return real_connect(*args, factory=RacingConnection, **kwargs)

    monkeypatch.setattr(sqlite3, "connect", connect)
    if winner == "fake-embedder":
        MemoryStore(db_path, FakeEmbedder()).close()
    else:
        with pytest.raises(MemoryStoreError, match="different embedding model"):
            MemoryStore(db_path, FakeEmbedder())


def test_search_skips_fact_removed_while_embedding(db_path: Path) -> None:
    other = MemoryStore(db_path, FakeEmbedder())
    doomed = other.save("Doomed fact", Category.GOAL)
    kept = other.save("Kept fact", Category.GOAL)

    class DeletingEmbedder(FakeEmbedder):
        def embed_query(self, text: str) -> list[float]:
            other.delete(doomed.id)
            return super().embed_query(text)

    store = MemoryStore(db_path, DeletingEmbedder())
    assert [m for m, _ in store.search("fact", top_k=5)] == [kept]
    store.close()
    other.close()


def test_failed_query_embedding_is_raised(db_path: Path) -> None:
    writer = MemoryStore(db_path, FakeEmbedder())
    writer.save("Fact", Category.GOAL)
    writer.close()
    store = MemoryStore(db_path, _FailingEmbedder())
    with pytest.raises(EmbeddingError):
        store.search("Fact", top_k=5)
    store.close()


def test_creates_parent_folders_and_uses_rollback_journal(tmp_path: Path) -> None:
    path = tmp_path / "a" / "b" / "memory.db"
    store = MemoryStore(path, FakeEmbedder())
    assert path.is_file()
    assert store._conn.execute("PRAGMA journal_mode").fetchone()[0] == "delete"  # noqa: SLF001
    store.close()


@pytest.mark.parametrize("parent_is_file", [False, True])
def test_unopenable_path(
    tmp_path: Path, parent_is_file: bool, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / "blocker"
    if parent_is_file:
        path.write_bytes(b"")
        path = path / "memory.db"
    else:
        path.mkdir()
    _assert_safe_error(lambda: MemoryStore(path, FakeEmbedder()), _OPEN, caplog)


def _lock(store: MemoryStore, path: Path) -> sqlite3.Connection:
    holder = sqlite3.connect(path, isolation_level=None)
    holder.execute("BEGIN IMMEDIATE")
    store._conn.execute("PRAGMA busy_timeout = 50")  # noqa: SLF001
    return holder


def _make_readonly(store: MemoryStore, path: Path) -> None:
    store._conn.execute("PRAGMA query_only = ON")  # noqa: SLF001


def _fill_disk(store: MemoryStore, path: Path) -> None:
    pages = store._conn.execute("PRAGMA page_count").fetchone()[0]  # noqa: SLF001
    store._conn.execute(f"PRAGMA max_page_count = {int(pages)}")  # noqa: SLF001


@pytest.mark.parametrize(
    ("break_store", "message"),
    [
        (_lock, _LOCKED),
        (_make_readonly, "The memory store is read-only."),
        (_fill_disk, "The memory store cannot be written because the disk is full."),
    ],
)
def test_unwritable_store_writes_nothing(
    db_path: Path,
    break_store: Callable[[MemoryStore, Path], object],
    message: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    store = MemoryStore(db_path, FakeEmbedder())
    saved = store.save("Fact", Category.GOAL)
    holder = break_store(store, db_path)
    text = _MARKER + "x" * 20000
    _assert_safe_error(lambda: store.save(text, Category.GOAL), message, caplog)
    assert store.list_all() == [saved]
    if isinstance(holder, sqlite3.Connection):
        _assert_safe_error(lambda: store.delete(saved.id), message, caplog)
        holder.close()
    store.close()


def test_failed_delete_removes_nothing(db_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    store = MemoryStore(db_path, FakeEmbedder())
    old = store.save(_MARKER, Category.GOAL)
    new = store.save("new", Category.GOAL, replaces_id=old.id)
    store._conn.execute(  # noqa: SLF001
        "CREATE TRIGGER keep_old BEFORE DELETE ON memories WHEN old.superseded_by IS NOT NULL "
        "BEGIN SELECT RAISE(ABORT, 'simulated failure'); END"
    )
    _assert_safe_error(lambda: store.delete(new.id), _FAILED, caplog)
    assert [m.id for m in store.list_all()] == [old.id, new.id]
    store.close()


@pytest.mark.parametrize(
    "call",
    [
        lambda s: s.save("x", Category.GOAL),
        lambda s: s.search("x", 5),
        lambda s: s.find_active_by_text("x"),
        lambda s: s.list_all(),
        lambda s: s.delete(1),
    ],
)
def test_closed_store_raises_store_error(
    db_path: Path, call: Callable[[MemoryStore], object], caplog: pytest.LogCaptureFixture
) -> None:
    store = MemoryStore(db_path, FakeEmbedder())
    store.close()
    _assert_safe_error(lambda: call(store), _FAILED, caplog)


def test_rollback_failure_is_logged(db_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    store = MemoryStore(db_path, FakeEmbedder())
    real = store._conn  # noqa: SLF001

    class BrokenRollback:
        in_transaction = True

        def execute(self, sql: str) -> None:
            raise sqlite3.OperationalError(_MARKER)

    store._conn = BrokenRollback()  # type: ignore[assignment]  # noqa: SLF001
    with caplog.at_level(logging.WARNING):
        store._rollback_quietly()  # noqa: SLF001
    assert "rollback failed (OperationalError)" in caplog.text
    assert _MARKER not in caplog.text
    real.close()


class _DenseEmbedder(FakeEmbedder):
    """Vectors with no zero runs, so a byte search cannot match empty file space."""

    def embed_passage(self, text: str) -> list[float]:
        rng = random.Random(text)  # noqa: S311
        return [rng.uniform(0.1, 1.0) for _ in range(384)]


def test_deleted_content_absent_after_many_rows(db_path: Path) -> None:
    store = MemoryStore(db_path, _DenseEmbedder())
    saved: list[Memory] = []
    for i in range(200):
        text = f"MARK{i:04d}Z" + "q" * (i * 37 % 480)
        # Every fourth fact replaces the previous one, so deletes also cover chains.
        replaces = saved[-1].id if i % 4 == 3 else None
        saved.append(store.save(text, Category.GOAL, replaces_id=replaces))
    blobs = dict(store._conn.execute("SELECT id, embedding FROM memories"))  # noqa: SLF001

    deleted: set[int] = set()
    for memory in saved[::3] + saved[1::3]:
        deleted.update(store.delete(memory.id))
    store.close()

    data = db_path.read_bytes()
    assert len(deleted) > 100
    for memory in saved:
        if memory.id in deleted:
            assert memory.text[:9].encode() not in data
            assert blobs[memory.id] not in data


def test_event_date_round_trip_after_reopen(db_path: Path) -> None:
    past = date(2020, 1, 15)
    future = date(2030, 6, 30)
    store = MemoryStore(db_path, FakeEmbedder())
    saved_past = store.save("Past exam was done", Category.EXAM_DATE, event_date=past)
    saved_future = store.save("Future exam coming up", Category.EXAM_DATE, event_date=future)
    saved_none = store.save("Undated goal", Category.GOAL)
    store.close()

    reopened = MemoryStore(db_path, FakeEmbedder())
    try:
        items = reopened.list_all()
        assert items == [saved_past, saved_future, saved_none]
        assert items[0].event_date == past
        assert items[1].event_date == future
        assert items[2].event_date is None
    finally:
        reopened.close()


def test_event_date_returned_by_all_queries_and_replacement(db_path: Path) -> None:
    old_date = date(2027, 3, 10)
    new_date = date(2027, 3, 17)
    store = MemoryStore(db_path, FakeEmbedder())
    try:
        first = store.save("Physics midterm", Category.EXAM_DATE, event_date=old_date)
        second = store.save(
            "Physics midterm",
            Category.EXAM_DATE,
            replaces_id=first.id,
            event_date=new_date,
        )

        found = store.find_active_by_text("Physics midterm")
        assert found is not None
        assert found.id == second.id
        assert found.event_date == new_date

        active_items = store.active()
        assert len(active_items) == 1
        assert active_items[0].event_date == new_date

        search_items = store.search("Physics midterm", top_k=5)
        assert len(search_items) == 1
        assert search_items[0][0].event_date == new_date

        all_items = store.list_all()
        assert [(m.id, m.event_date) for m in all_items] == [
            (first.id, old_date),
            (second.id, new_date),
        ]

        chain = store.versions(second.id)
        assert [(m.id, m.event_date) for m in chain] == [
            (second.id, new_date),
            (first.id, old_date),
        ]
    finally:
        store.close()


def test_save_rejects_datetime_event_date(db_path: Path) -> None:
    store = MemoryStore(db_path, FakeEmbedder())
    try:
        with pytest.raises(MemoryStoreError, match="must be a date without a time"):
            store.save("Timed exam", Category.EXAM_DATE, event_date=datetime(2027, 3, 10, 9, 0))
        assert store.list_all() == []
    finally:
        store.close()


# The non-text case is a BLOB: a TEXT column would turn a number into a string.
@pytest.mark.parametrize("bad_value", ["not-a-date", b"2027-03-10"])
def test_bad_stored_event_date_raises_corrupt_store_error(
    db_path: Path, bad_value: object, caplog: pytest.LogCaptureFixture
) -> None:
    store = MemoryStore(db_path, FakeEmbedder())
    try:
        memory = store.save("Bad date row", Category.EXAM_DATE, event_date=date(2027, 3, 10))
        store._conn.execute(  # noqa: SLF001
            "UPDATE memories SET event_date = ? WHERE id = ?",
            (bad_value, memory.id),
        )
        _assert_safe_error(
            store.active,
            "The memory store is corrupt or not a valid database.",
            caplog,
        )
    finally:
        store.close()
