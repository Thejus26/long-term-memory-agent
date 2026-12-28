"""Factory for the save_memory tool."""

from __future__ import annotations

import logging
import re
from datetime import date
from typing import Any

from study_buddy.errors import (
    EmbeddingError,
    InvalidArgumentsError,
    MemoryStoreError,
    ToolExecutionError,
)
from study_buddy.models import Category, Memory, ToolSchema
from study_buddy.privacy import find_sensitive
from study_buddy.store import MemoryStore
from study_buddy.tools._text import clean_text
from study_buddy.tools.registry import ToolFunction

logger = logging.getLogger(__name__)

_TOOL_NAME = "save_memory"
_STORE_ERROR_MESSAGE = "Failed to save memory due to a storage error."
_DATE_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_CATEGORIES: list[str] = [category.value for category in Category]

_DESCRIPTION = (
    "Save a durable study fact about the user (goal, exam_date, weak_spot, subject, or "
    "preference). Never save one-off chat, passwords, keys, ID or payment numbers, or health "
    "or other sensitive details. "
    "Include event_date (YYYY-MM-DD) for exam_date facts. "
    "Search existing memories first and pass replaces_id when updating an older fact. "
    'Example: {"text": "Physics exam", "category": "exam_date", "event_date": "2027-01-14"}'
)

_PARAMETERS: dict[str, Any] = {
    "type": "object",
    "properties": {
        "text": {
            "type": "string",
            "description": "The durable study fact to remember.",
        },
        "category": {
            "type": "string",
            "enum": _CATEGORIES,
            "description": "The category that best fits the fact.",
        },
        "replaces_id": {
            "type": "integer",
            "minimum": 1,
            "description": "Optional ID of an active memory that this fact replaces.",
        },
        "event_date": {
            "type": "string",
            "description": "Date as YYYY-MM-DD. Required for exam_date.",
        },
    },
    "required": ["text", "category"],
    "additionalProperties": False,
}


def _parse_event_date(category: str, event_date: str | None) -> date | None:
    """Validate and parse an optional event date string (required for exam_date)."""
    if event_date is None:
        if category == Category.EXAM_DATE.value:
            raise InvalidArgumentsError("event_date is required for exam_date memories.")
        return None
    # Regex guard is needed because Python 3.11+ fromisoformat accepts compact/week formats.
    if _DATE_RE.fullmatch(event_date) is None:
        raise InvalidArgumentsError("event_date must be a valid YYYY-MM-DD date.")
    try:
        return date.fromisoformat(event_date)
    except ValueError:
        raise InvalidArgumentsError("event_date must be a valid YYYY-MM-DD date.") from None


def make_save_memory(store: MemoryStore, max_chars: int, max_saves: int) -> ToolFunction:
    """Create the ``save_memory`` tool bound to ``store`` with per-turn save limits."""
    saves_this_turn = 0

    def _on_new_turn() -> None:
        nonlocal saves_this_turn
        saves_this_turn = 0

    def _handle_save(
        text: str,
        category: str,
        replaces_id: int | None = None,
        event_date: str | None = None,
    ) -> str:
        nonlocal saves_this_turn

        # Pass len(text) so clean_text normalizes without truncating.
        cleaned = clean_text(text, len(text))
        if not cleaned:
            raise InvalidArgumentsError("Memory text must not be empty.")
        if len(cleaned) > max_chars:
            raise InvalidArgumentsError(
                f"Memory text is too long ({len(cleaned)} characters; max is {max_chars})."
            )

        parsed_date = _parse_event_date(category, event_date)

        sensitive_label = find_sensitive(cleaned)
        if sensitive_label is not None:
            logger.warning("save_refused reason=%s", sensitive_label)
            return f"Not saved: this looks like {sensitive_label}. Do not save it."

        # JSON Schema "integer" also accepts integral floats like 3.0.
        replaces_id_int = int(replaces_id) if replaces_id is not None else None

        try:
            if replaces_id_int is not None:
                active_ids = {memory.id for memory in store.active()}
                if replaces_id_int not in active_ids:
                    raise InvalidArgumentsError(
                        f"Memory {replaces_id_int} is not an active memory and cannot be replaced."
                    )

            existing: Memory | None = store.find_active_by_text(cleaned)
            if existing is not None:
                if existing.event_date == parsed_date:
                    if replaces_id_int is not None and existing.id != replaces_id_int:
                        return (
                            f"Already saved as memory {existing.id}. "
                            f"Nothing changed; memory {replaces_id_int} was not replaced."
                        )
                    return f"Already saved as memory {existing.id}. Nothing changed."
                # A missing date is not a moved date: replacing would silently drop the stored one.
                if parsed_date is None and existing.event_date is not None:
                    kept = existing.event_date.isoformat()
                    return (
                        f"Not saved: memory {existing.id} has this text with date {kept}. "
                        f"Pass event_date={kept} to keep it, or a new event_date with "
                        f"replaces_id={existing.id} if it moved."
                    )
                if replaces_id_int != existing.id:
                    old_date = (
                        f"date {existing.event_date.isoformat()}"
                        if existing.event_date is not None
                        else "no date"
                    )
                    return (
                        f"Not saved: memory {existing.id} has this text with {old_date}. "
                        f"Pass replaces_id={existing.id} if it moved, or use different wording."
                    )

            if saves_this_turn >= max_saves:
                return f"Not saved: the limit of {max_saves} saves for this message is reached."

            saved = store.save(
                cleaned,
                Category(category),
                replaces_id=replaces_id_int,
                event_date=parsed_date,
            )
        except (MemoryStoreError, EmbeddingError):
            raise ToolExecutionError(_STORE_ERROR_MESSAGE) from None

        saves_this_turn += 1
        if replaces_id_int is not None:
            logger.info("memory_saved id=%d replaced=%d", saved.id, replaces_id_int)
            return (
                f"Saved memory {saved.id} ({saved.category.value}). "
                f"Memory {replaces_id_int} is now outdated: do not use its value."
            )
        logger.info("memory_saved id=%d", saved.id)
        return f"Saved memory {saved.id} ({saved.category.value})."

    schema = ToolSchema(
        name=_TOOL_NAME,
        description=_DESCRIPTION,
        parameters=_PARAMETERS,
    )
    return ToolFunction(schema=schema, handler=_handle_save, on_new_turn=_on_new_turn)
