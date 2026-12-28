"""SQLite-backed long-term memory store for Study Buddy."""

from __future__ import annotations

import logging
import math
import sqlite3
from collections.abc import Callable
from datetime import date, datetime, timezone
from pathlib import Path, PurePath
from typing import Any, NoReturn, TypeVar

import numpy as np
from numpy.typing import NDArray

from study_buddy.embeddings import EmbeddingClient
from study_buddy.errors import MemoryStoreError
from study_buddy.models import Category, Memory

logger = logging.getLogger(__name__)

_T = TypeVar("_T")

_META_EMBEDDING_MODEL_KEY = "embedding_model"
_SCHEMA_VERSION = 1
_MAX_ID = 2**63 - 1  # Largest integer SQLite can bind.

_OPEN_ERROR_MESSAGE = "Failed to open the memory store."
_CORRUPT_ERROR_MESSAGE = "The memory store is corrupt or not a valid database."
_LOCKED_ERROR_MESSAGE = "The memory store is locked by another process."
_DISK_FULL_ERROR_MESSAGE = "The memory store cannot be written because the disk is full."
_READONLY_ERROR_MESSAGE = "The memory store is read-only."
_MODEL_MISMATCH_ERROR_MESSAGE = "The memory store uses a different embedding model."
_VERSION_MISMATCH_ERROR_MESSAGE = "The memory database has an unsupported version."
_BAD_REPLACES_ID_ERROR_MESSAGE = "Cannot replace the requested memory."
_STORE_ERROR_MESSAGE = "Memory store operation failed."
_BAD_EVENT_DATE_ERROR_MESSAGE = "The event date must be a date without a time."

_CREATE_MEMORIES_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS memories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT NOT NULL,
    category TEXT NOT NULL,
    created_at TEXT NOT NULL,
    superseded_by INTEGER,
    event_date TEXT,
    embedding BLOB NOT NULL
)
"""

_CREATE_META_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
)
"""

_MEMORIES_COLUMNS = frozenset(
    {"id", "text", "category", "created_at", "superseded_by", "event_date", "embedding"}
)
_META_COLUMNS = frozenset({"key", "value"})

_CHAIN_CTE_SQL = """
WITH RECURSIVE chain(id) AS (
    SELECT id FROM memories WHERE id = ?
    UNION
    SELECT m.id FROM memories m JOIN chain c ON m.superseded_by = c.id
)
"""

_VERSIONS_SQL = (
    _CHAIN_CTE_SQL + "SELECT id, text, category, created_at, superseded_by, event_date"  # noqa: S608
    " FROM memories WHERE id IN (SELECT id FROM chain) ORDER BY id DESC"
)
# Reads IDs only, so a row whose text cannot be decoded can still be deleted.
_VERSION_IDS_SQL = _CHAIN_CTE_SQL + "SELECT id FROM chain"  # noqa: S608


def _classify_sqlite_error(exc: sqlite3.Error) -> str:
    """Map a SQLite error to a fixed message without leaking paths or data."""
    msg = str(exc).lower()
    # Checked first: this message quotes the stored value, which could match a later token.
    if "could not decode" in msg:
        return _CORRUPT_ERROR_MESSAGE
    if "unable to open" in msg:
        return _OPEN_ERROR_MESSAGE
    if any(token in msg for token in ("not a database", "malformed", "corrupt")):
        return _CORRUPT_ERROR_MESSAGE
    if any(token in msg for token in ("locked", "busy")):
        return _LOCKED_ERROR_MESSAGE
    if "full" in msg:
        return _DISK_FULL_ERROR_MESSAGE
    if "readonly" in msg or "read-only" in msg:
        return _READONLY_ERROR_MESSAGE
    return _STORE_ERROR_MESSAGE


def _raise_store_error(message: str, exc_type: str) -> NoReturn:
    """Log only the exception class name and raise an unchained MemoryStoreError."""
    logger.error("Memory store error (%s): %s", exc_type, message)
    raise MemoryStoreError(message) from None


def _has_columns(conn: sqlite3.Connection, table: str, columns: frozenset[str]) -> bool:
    """Report whether a table has exactly these columns (a missing table has none)."""
    rows = conn.execute("SELECT name FROM pragma_table_info(?)", (table,)).fetchall()
    return {row[0] for row in rows} == columns


def _check_schema_version(conn: sqlite3.Connection) -> bool:
    """Return True if the database is new (version 0, no objects), False if current.

    Raises MemoryStoreError if the layout is unsupported.
    """
    # One statement, so both values come from the same snapshot of the file.
    version, has_objects = conn.execute(
        "SELECT user_version, EXISTS (SELECT 1 FROM sqlite_master) FROM pragma_user_version"
    ).fetchone()
    if version == 0 and not has_objects:
        return True
    # Other programs use version 1 too, so the number alone does not identify our layout.
    if (
        version == _SCHEMA_VERSION
        and _has_columns(conn, "memories", _MEMORIES_COLUMNS)
        and _has_columns(conn, "meta", _META_COLUMNS)
    ):
        return False
    _raise_store_error(_VERSION_MISMATCH_ERROR_MESSAGE, "SchemaVersionMismatch")


def _read_only_uri(path: PurePath) -> str:
    """Build a read-only SQLite URI for an absolute path."""
    uri = path.as_uri()
    # A network path gives file://server/share, but SQLite rejects a host name there.
    if not uri.startswith("file:///"):
        uri = "file:////" + uri.removeprefix("file://")
    return f"{uri}?mode=ro"


def _preflight_schema_version(path: Path) -> None:
    """Refuse an unsupported database before any connection that could write to it.

    Closing a read-write connection can checkpoint a WAL database, so this one is read-only.
    """
    if not (path.exists() and path.stat().st_size > 0):
        return
    resolved = path.resolve()
    conn = sqlite3.connect(_read_only_uri(resolved), uri=True, timeout=5.0, isolation_level=None)
    try:
        _check_schema_version(conn)
    except sqlite3.OperationalError:
        # A journal left by an interrupted write can only be rolled back by a read-write
        # connection, which checks the version again after recovery.
        if not resolved.with_name(f"{resolved.name}-journal").exists():
            raise
    finally:
        conn.close()


def _read_model_name_row(conn: sqlite3.Connection) -> tuple[str] | None:
    """Return the recorded embedding model row, or None if none is recorded."""
    row: tuple[str] | None = conn.execute(
        "SELECT value FROM meta WHERE key = ?", (_META_EMBEDDING_MODEL_KEY,)
    ).fetchone()
    return row


def _create_or_record(conn: sqlite3.Connection, model_name: str) -> tuple[str]:
    """Create missing tables and record the model name under one write lock."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        # Checked again: another process may have created the database meanwhile.
        if _check_schema_version(conn):
            conn.execute(_CREATE_MEMORIES_TABLE_SQL)
            conn.execute(_CREATE_META_TABLE_SQL)
            conn.execute(f"PRAGMA user_version = {_SCHEMA_VERSION}")
        conn.execute(
            "INSERT OR IGNORE INTO meta (key, value) VALUES (?, ?)",
            (_META_EMBEDDING_MODEL_KEY, model_name),
        )
        row = _read_model_name_row(conn)
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise
    if row is None:
        _raise_store_error(_STORE_ERROR_MESSAGE, "MissingModelName")
    return row


def _encode_embedding(embedding: list[float]) -> bytes:
    """Serialize a float vector as compact little-endian float32 bytes."""
    return np.asarray(embedding, dtype=np.float32).tobytes()


def _decode_embedding(blob: bytes) -> NDArray[np.float32]:
    """Deserialize float32 bytes back into a 1-D numpy array."""
    return np.frombuffer(blob, dtype=np.float32)


def _cosine_similarity(
    query_vec: NDArray[np.float32], query_norm: float, doc_vec: NDArray[np.float32]
) -> float:
    """Compute cosine similarity, returning 0.0 for any zero vector."""
    if query_norm == 0.0:
        return 0.0
    doc_norm = float(np.linalg.norm(doc_vec))
    if doc_norm == 0.0:
        return 0.0
    return float(np.dot(query_vec, doc_vec) / (query_norm * doc_norm))


def _is_bindable_id(memory_id: int) -> bool:
    """Report whether an ID fits SQLite's integer range."""
    return 0 < memory_id <= _MAX_ID


def _row_to_memory(row: tuple[Any, ...]) -> Memory:
    """Convert a SQLite row tuple into a frozen Memory model."""
    memory_id, text, category_value, created_at_iso, superseded_by, event_date_iso = row
    return Memory(
        id=int(memory_id),
        text=str(text),
        category=Category(category_value),
        created_at=datetime.fromisoformat(created_at_iso),
        superseded_by=int(superseded_by) if superseded_by is not None else None,
        event_date=date.fromisoformat(event_date_iso) if event_date_iso is not None else None,
    )


class MemoryStore:
    """Persistent SQLite store for Study Buddy memories and embeddings."""

    def __init__(self, path: Path, embedder: EmbeddingClient, *, check_model: bool = True) -> None:
        self._path = path
        self._embedder = embedder
        self._conn = self._open_and_init(path, embedder.model_name, check_model=check_model)

    def _open_and_init(
        self, path: Path, model_name: str, *, check_model: bool = True
    ) -> sqlite3.Connection:
        error_msg = ""
        error_type = ""
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            error_msg = _OPEN_ERROR_MESSAGE
            error_type = type(exc).__name__
        if error_msg:
            _raise_store_error(error_msg, error_type)

        conn: sqlite3.Connection | None = None
        try:
            _preflight_schema_version(path)
            conn = sqlite3.connect(str(path), timeout=5.0, isolation_level=None)
            conn.execute("PRAGMA secure_delete = ON")
            # Must precede journal_mode, which rewrites the header of a WAL database.
            is_new = _check_schema_version(conn)
            conn.execute("PRAGMA journal_mode = DELETE")
            # An existing database is only read, so it opens while another process writes.
            row = None if is_new else _read_model_name_row(conn)
            # Without the model check (export), only a brand-new database is written to.
            if row is None and (is_new or check_model):
                row = _create_or_record(conn, model_name)

            if check_model and row is not None and row[0] != model_name:
                conn.close()
                conn = None
                error_msg = _MODEL_MISMATCH_ERROR_MESSAGE
                error_type = "ModelMismatch"
        except MemoryStoreError:
            if conn is not None:
                conn.close()
            raise
        except sqlite3.Error as exc:
            if conn is not None:
                conn.close()
            error_msg = _classify_sqlite_error(exc)
            error_type = type(exc).__name__
        except OSError as exc:
            if conn is not None:
                conn.close()
            error_msg = _OPEN_ERROR_MESSAGE
            error_type = type(exc).__name__

        if error_msg:
            _raise_store_error(error_msg, error_type)
        if conn is None:
            _raise_store_error(_OPEN_ERROR_MESSAGE, "NoConnection")
        return conn

    def save(
        self,
        text: str,
        category: Category,
        replaces_id: int | None = None,
        event_date: date | None = None,
    ) -> Memory:
        """Embed and persist a memory, optionally superseding an active memory."""
        if replaces_id is not None and not _is_bindable_id(replaces_id):
            _raise_store_error(_BAD_REPLACES_ID_ERROR_MESSAGE, "InvalidReplacesId")
        # A datetime passes the date type check, but its isoformat() cannot be read back.
        if isinstance(event_date, datetime):
            _raise_store_error(_BAD_EVENT_DATE_ERROR_MESSAGE, "InvalidEventDate")
        # Embed before opening the write transaction so a slow or failed call holds no lock.
        embedding_blob = _encode_embedding(self._embedder.embed_passage(text))
        created_at = datetime.now(timezone.utc)
        event_date_iso = event_date.isoformat() if event_date is not None else None

        def insert() -> int | None:
            self._conn.execute("BEGIN IMMEDIATE")
            if replaces_id is not None:
                row = self._conn.execute(
                    "SELECT superseded_by FROM memories WHERE id = ?",
                    (replaces_id,),
                ).fetchone()
                if row is None or row[0] is not None:
                    return None
            cursor = self._conn.execute(
                "INSERT INTO memories"
                " (text, category, created_at, superseded_by, event_date, embedding)"
                " VALUES (?, ?, ?, NULL, ?, ?)",
                (text, category.value, created_at.isoformat(), event_date_iso, embedding_blob),
            )
            if cursor.lastrowid is None:
                raise sqlite3.OperationalError("insert did not return row id")
            if replaces_id is not None:
                self._conn.execute(
                    "UPDATE memories SET superseded_by = ? WHERE id = ?",
                    (cursor.lastrowid, replaces_id),
                )
            self._conn.execute("COMMIT")
            return int(cursor.lastrowid)

        new_id = self._run(insert)
        if new_id is None:
            _raise_store_error(_BAD_REPLACES_ID_ERROR_MESSAGE, "InvalidReplacesId")
        return Memory(
            id=new_id,
            text=text,
            category=category,
            created_at=created_at,
            superseded_by=None,
            event_date=event_date,
        )

    def find_active_by_text(self, text: str) -> Memory | None:
        """Return an active memory matching the exact text (case-sensitive), if any."""
        found = self._fetch_memories(
            "SELECT id, text, category, created_at, superseded_by, event_date"
            " FROM memories WHERE text = ? AND superseded_by IS NULL"
            " ORDER BY id DESC LIMIT 1",
            (text,),
        )
        return found[0] if found else None

    def search(self, query: str, top_k: int) -> list[tuple[Memory, float]]:
        """Search active memories by cosine similarity, ties broken newest first."""
        if top_k <= 0:
            return []
        # An empty store returns without loading the embedding model.
        has_active = self._run(
            lambda: self._conn.execute(
                "SELECT 1 FROM memories WHERE superseded_by IS NULL LIMIT 1"
            ).fetchone()
        )
        if has_active is None:
            return []

        # Embed before reading rows, so a fact deleted or replaced meanwhile is not returned.
        query_vec = np.asarray(self._embedder.embed_query(query), dtype=np.float32)
        query_norm = float(np.linalg.norm(query_vec))

        def score() -> list[tuple[Memory, float]]:
            rows = self._conn.execute(
                "SELECT id, text, category, created_at, superseded_by, event_date, embedding"
                " FROM memories WHERE superseded_by IS NULL"
            ).fetchall()
            scored: list[tuple[Memory, float]] = []
            for *fields, blob in rows:
                if not isinstance(blob, bytes) or len(blob) != query_vec.nbytes:
                    raise ValueError("bad embedding")
                similarity = _cosine_similarity(query_vec, query_norm, _decode_embedding(blob))
                if not math.isfinite(similarity):
                    raise ValueError("bad embedding")
                scored.append((_row_to_memory(tuple(fields)), similarity))
            return scored

        scored = self._run(score)
        scored.sort(key=lambda item: (-item[1], -item[0].id))
        return scored[:top_k]

    def active(self) -> list[Memory]:
        """Return all active (non-superseded) memories in ID order."""
        return self._fetch_memories(
            "SELECT id, text, category, created_at, superseded_by, event_date"
            " FROM memories WHERE superseded_by IS NULL ORDER BY id ASC"
        )

    def list_all(self) -> list[Memory]:
        """Return all memories (active and superseded) in ID order."""
        return self._fetch_memories(
            "SELECT id, text, category, created_at, superseded_by, event_date"
            " FROM memories ORDER BY id ASC"
        )

    def versions(self, memory_id: int) -> list[Memory]:
        """Return the memory and every older version it replaced, newest first."""
        if not _is_bindable_id(memory_id):
            return []
        return self._fetch_memories(_VERSIONS_SQL, (memory_id,))

    def delete(self, memory_id: int) -> list[int]:
        """Delete the memory and every older version it replaced in one transaction."""
        if not _is_bindable_id(memory_id):
            return []

        def remove() -> list[int]:
            self._conn.execute("BEGIN IMMEDIATE")
            rows = self._conn.execute(_VERSION_IDS_SQL, (memory_id,)).fetchall()
            deleted_ids = [int(row[0]) for row in rows]
            if deleted_ids:
                placeholders = ", ".join("?" for _ in deleted_ids)
                self._conn.execute(
                    f"DELETE FROM memories WHERE id IN ({placeholders})",  # noqa: S608
                    deleted_ids,
                )
            self._conn.execute("COMMIT")
            return deleted_ids

        return self._run(remove)

    def count(self) -> int:
        """Return the total number of memory rows (active and superseded)."""

        def _count() -> int:
            row = self._conn.execute("SELECT COUNT(*) FROM memories").fetchone()
            return int(row[0]) if row is not None else 0

        return self._run(_count)

    def delete_all(self) -> int:
        """Delete every memory row (active and superseded) in one transaction."""

        def remove_all() -> int:
            self._conn.execute("BEGIN IMMEDIATE")
            cursor = self._conn.execute("DELETE FROM memories")
            deleted = cursor.rowcount
            self._conn.execute("COMMIT")
            return deleted if deleted >= 0 else 0

        return self._run(remove_all)

    def close(self) -> None:
        """Close the underlying SQLite connection."""
        self._conn.close()

    def _fetch_memories(self, sql: str, params: tuple[object, ...] = ()) -> list[Memory]:
        return self._run(
            lambda: [_row_to_memory(row) for row in self._conn.execute(sql, params).fetchall()]
        )

    def _run(self, operation: Callable[[], _T]) -> _T:
        """Run a database operation, turning any failure into a safe MemoryStoreError.

        The error is raised after the ``except`` blocks so that no cause or context,
        which could quote stored values or host paths, is attached to it.
        """
        try:
            return operation()
        except sqlite3.Error as exc:
            error_msg = _classify_sqlite_error(exc)
            error_type = type(exc).__name__
        except UnicodeError as exc:  # Text that cannot be stored, such as a lone surrogate.
            error_msg = _STORE_ERROR_MESSAGE
            error_type = type(exc).__name__
        except (ValueError, TypeError) as exc:  # A stored value that cannot be read back.
            error_msg = _CORRUPT_ERROR_MESSAGE
            error_type = type(exc).__name__
        finally:
            # Does nothing after a commit; otherwise releases the write lock.
            self._rollback_quietly()
        _raise_store_error(error_msg, error_type)

    def _rollback_quietly(self) -> None:
        try:
            if self._conn.in_transaction:
                self._conn.execute("ROLLBACK")
        except sqlite3.Error as exc:
            logger.warning("Memory store rollback failed (%s)", type(exc).__name__)
