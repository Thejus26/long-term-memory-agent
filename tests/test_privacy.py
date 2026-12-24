"""Tests for study_buddy.privacy.

All secrets and card numbers below are fake test values.
"""

import time

import pytest

from study_buddy.privacy import find_sensitive

TOKEN = "0123456789abcdef"  # 16 characters, the minimum token length


@pytest.mark.parametrize(
    "text",
    [
        f"My key is sk-{TOKEN * 2}",
        f"key: gsk_{TOKEN * 2}",
        "AIzaSyFakeKeyValueForTestingOnly012345",
        f"token=ghp_{TOKEN * 2}",
        f"SK-{TOKEN.upper()}",
        "sk-" + "a" * 129,
        f"OPENAI_KEY_sk-{TOKEN}",
    ],
)
def test_api_key_prefixes_detected(text: str) -> None:
    assert find_sensitive(text) == "api_key"


@pytest.mark.parametrize(
    "header",
    [
        "PRIVATE KEY",
        "RSA PRIVATE KEY",
        "OPENSSH PRIVATE KEY",
        "ENCRYPTED PRIVATE KEY",
        "PGP PRIVATE KEY BLOCK",
    ],
)
def test_private_key_block_detected(header: str) -> None:
    assert find_sensitive(f"-----BEGIN {header}-----\nMIIEfake") == "private_key"


@pytest.mark.parametrize(
    "text",
    [
        "my password is NotARealPassword1",
        "Passcode: 482910",
        "PIN=1234",
        "PASSWORD IS secretvalue",
        "DB_PASSWORD=hunter2",
        '"password": "hunter2"',
        "my password's hunter2",
        "My PIN\u2019s 4821",
    ],
)
def test_passwords_detected_case_insensitive(text: str) -> None:
    assert find_sensitive(text) == "password"


@pytest.mark.parametrize(
    "text",
    [
        "card 4111111111111111",
        "card 4111 1111 1111 1111",
        "card 4111-1111-1111-1111",
        "4111 - 1111 - 1111 - 1111",
        "4111 1111 1111 1111 123",
        "4111 1111 1111 1111 12/27",
        "room 12 4111 1111 1111 1111",
        "card no.4111111111111111",
        "Card.4111 1111 1111 1111",
        "4222222222222",  # 13 digits, the shortest
        "6011000000000000001",  # 19 digits, the longest
        "3782 822463 10005",  # 4-6-5 grouping
    ],
)
def test_luhn_payment_numbers_detected(text: str) -> None:
    assert find_sensitive(text) == "payment_number"


@pytest.mark.parametrize(
    "text",
    [
        "I was diagnosed with dyslexia last year",
        "I have been diagnosed with ADHD",
        "I've been diagnosed with ADHD",
        "I have a diagnosis of dyslexia",
        "I have depression",
        "i have anxiety before exams",
        "I have diabetes",
        "I have ADHD",
        "I have asthma",
        "I have epilepsy",
        "I have cancer",
        "I have bipolar disorder",
        "I have PTSD",
        "I take medication for migraines",
        "I take medicine for migraines",
        "I take meds for migraines",
        "I take pills for migraines",
        "My diagnosis is recent",
        "My medical condition is chronic",
        "My health condition is chronic",
        "My prescription is new",
        "My medication is new",
    ],
)
def test_first_person_health_statements_detected(text: str) -> None:
    assert find_sensitive(text) == "health_detail"


@pytest.mark.parametrize(
    "text",
    [
        "",
        "My exam is on 14 January",
        "Read chapter 4, pages 120 to 145",
        "I scored 92 out of 100 on the mock test",
        "My scores were 90 85 70 95 80 75 60",
        "pi is approximately 3.14159265358979",
        "ratio 0.4111111111111111",  # passes Luhn, but is decimals
        "revise password hashing before Friday",
        "Revise password issues before Friday",
        "I need to review password isolation",
        "password isn't covered in the exam",
        "A password's strength depends on its length",
        "I keep mixing up the symptoms of diabetes in biology",
        "I have cancer biology on Monday",
        "I have a diabetes quiz tomorrow",
        "I have bipolar junction transistors to revise",
        "4111111111111112",
        "411111111117",  # 12 digits, passes Luhn but too short
        "41111111111111111115",  # 20 digits, passes Luhn but too long
        f"task-{TOKEN * 2}",
        f"sk-{TOKEN[:15]}",
    ],
)
def test_non_sensitive_returns_none(text: str) -> None:
    assert find_sensitive(text) is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("-----BEGIN" + " " * 20_000, None),
        ("1" * 20_000, None),
        ("1 " * 20_000, None),
        ("1111 - " * 5_000 + "x", None),
        ("-" * 20_000, None),
        ("password" + " " * 20_000, None),
        ("I have" + " " * 20_000, None),
        ("sk-" + "a" * 20_000, "api_key"),
    ],
    ids=["key-header", "digits", "digit-groups", "dashed", "dashes", "password", "health", "token"],
)
def test_long_odd_input_returns_quickly(text: str, expected: str | None) -> None:
    start = time.monotonic()
    result = find_sensitive(text)
    elapsed = time.monotonic() - start
    assert result == expected
    assert elapsed < 1.0
