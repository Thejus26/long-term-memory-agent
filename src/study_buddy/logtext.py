"""Sanitization for untrusted text written to log lines."""

import unicodedata

MAX_LOG_CHARS = 200

_BLOCKED_CATEGORIES = frozenset({"Cc", "Cf", "Cs", "Co"})


def safe_log_text(text: str) -> str:
    """Return a single-line, bounded, log-safe version of ``text``.

    Removes Unicode control, format, surrogate, and private-use characters
    (categories ``Cc``, ``Cf``, ``Cs``, ``Co``), collapses whitespace runs
    (including newlines and tabs) to a single space, strips the ends, and
    bounds the output length to :data:`MAX_LOG_CHARS`.

    This module intentionally imports nothing from ``study_buddy.tools``.
    """
    filtered = "".join(
        ch for ch in text if ch.isspace() or unicodedata.category(ch) not in _BLOCKED_CATEGORIES
    )
    collapsed = " ".join(filtered.split())
    return collapsed[:MAX_LOG_CHARS].rstrip()
