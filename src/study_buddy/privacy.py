"""Best-effort detection of sensitive text that should never be stored."""

import re

# Words that turn "I have <condition>" into a study topic ("I have cancer biology on Monday").
_STUDY_WORDS = "junction|biology|research|quiz|exam|test|essay|lecture|chapter|module|homework"

_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "private_key",
        # Every repeat is bounded and followed by fixed text, so matching stays linear.
        re.compile(
            r"-----begin[a-z0-9 \t]{0,40}private[ \t]{1,5}key(?: block)?-----",
            re.IGNORECASE,
        ),
    ),
    (
        "api_key",
        # Only a minimum length: real keys can be long. "task-..." is excluded by the lookbehind.
        re.compile(r"(?<![a-z0-9])(?:sk-|gsk_|aiza|ghp_)[a-z0-9_-]{16}", re.IGNORECASE),
    ),
    (
        "password",
        # The lookbehind allows DB_PASSWORD=x; the optional quote allows "password": "x".
        re.compile(
            r"(?<![a-z0-9])(?:password|passcode|pin)(?![a-z0-9_])[\"']?\s*"
            r"(?:is(?![a-z0-9'\u2019])|[:=])\s*\S"
            r"|\bmy\s+(?:password|passcode|pin)['\u2019]s\s+\S",
            re.IGNORECASE,
        ),
    ),
    (
        "health_detail",
        re.compile(
            r"\b(?:"
            r"i(?:\s+was|\s+have\s+been|['\u2019]ve\s+been)\s+diagnosed\s+with"
            r"|i\s+have\s+(?:a\s+)?(?:diagnosis\s+of|depression|anxiety|diabetes"
            r"|adhd|asthma|epilepsy|cancer|bipolar|ptsd)"
            rf"(?!\s+(?:{_STUDY_WORDS})\b)"
            r"|i\s+take\s+(?:medication|medicine|meds|pills)\s+for"
            r"|my\s+(?:diagnosis|medical\s+condition|health\s+condition"
            r"|prescription|medication)\s+is"
            r")\b",
            re.IGNORECASE,
        ),
    ),
)

# Digit groups separated by 1-3 spaces or a dash. A period after a digit marks decimals.
_DIGIT_RUN = re.compile(r"(?<!\d)(?<!\d\.)\d+(?:(?: {1,3}| ?- ?)\d+)*")
_DIGIT_GROUP = re.compile(r"\d+")


def _passes_luhn(digits: str) -> bool:
    """Return True if a string of decimal digits passes the Luhn checksum."""
    total = 0
    for idx, ch in enumerate(reversed(digits)):
        value = int(ch)
        if idx % 2 == 1:
            value *= 2
            if value > 9:
                value -= 9
        total += value
    return total % 10 == 0


def _has_card_number(text: str) -> bool:
    """Return True if any window of whole digit groups looks like a card number.

    Checking windows finds a card next to a CVV or expiry date. Every group before
    the last must hold 4 to 6 digits, so a list of scores is not glued into a card.
    """
    for run in _DIGIT_RUN.finditer(text):
        groups = _DIGIT_GROUP.findall(run.group())
        for start in range(len(groups)):
            digits = ""
            for index in range(start, len(groups)):  # no slicing: it would be quadratic
                group = groups[index]
                digits += group
                if len(digits) > 19:
                    break
                if len(digits) >= 13 and _passes_luhn(digits):
                    return True
                if not 4 <= len(group) <= 6:
                    break
    return False


def find_sensitive(text: str) -> str | None:
    """Return a short kind label for the first sensitive match, or None.

    Matching is case-insensitive and bounded. The returned label names the
    kind only and never contains the matched text.
    """
    for label, pattern in _PATTERNS:
        if pattern.search(text) is not None:
            return label

    if _has_card_number(text):
        return "payment_number"

    return None
