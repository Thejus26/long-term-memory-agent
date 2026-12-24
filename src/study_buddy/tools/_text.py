"""Text cleaning and bounded truncation helpers for tool inputs and outputs."""

import unicodedata

_BLOCKED_CATEGORIES = frozenset({"Cc", "Cf", "Cs", "Co"})


def _marker(dropped: int) -> str:
    return f"... [truncated, {dropped} more characters]"


def _truncate(text: str, max_chars: int) -> str:
    total = len(text)
    if total <= max_chars:
        return text

    # The marker length depends on the digit count of N, which depends on the
    # marker length. Iterate until the dropped count stabilizes.
    dropped = total - max_chars
    while True:
        suffix = _marker(dropped)
        keep = max_chars - len(suffix)
        if keep < 0:
            raise ValueError(
                f"max_chars={max_chars} is too small for the truncation marker "
                f"({len(suffix)} characters required)."
            )
        new_dropped = total - keep
        if new_dropped == dropped:
            return text[:keep] + suffix
        dropped = new_dropped


def clean_text(text: str, max_chars: int) -> str:
    """Clean untrusted text and truncate it to fit within ``max_chars``.

    Removes Unicode control, format, surrogate, and private-use characters
    (categories ``Cc``, ``Cf``, ``Cs``, ``Co``), collapses all whitespace runs
    to a single space, and strips leading and trailing whitespace.

    Whitespace is kept during category filtering (because ``\\n`` and ``\\t``
    are in ``Cc``) so words are not glued together when whitespace is collapsed.

    Args:
        text: Input string to clean.
        max_chars: Maximum length of the returned string, including any
            truncation marker.

    Returns:
        The cleaned string, truncated with ``... [truncated, N more characters]``
        if it exceeds ``max_chars``.

    Raises:
        ValueError: If truncation is required and ``max_chars`` is too small to
            hold the truncation marker.
    """
    filtered = "".join(
        ch for ch in text if ch.isspace() or unicodedata.category(ch) not in _BLOCKED_CATEGORIES
    )
    collapsed = " ".join(filtered.split())
    return _truncate(collapsed, max_chars)
