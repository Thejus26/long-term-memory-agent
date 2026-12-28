"""Live smoke test for the configured Gemini LLM client.

Deselected by default (``-m 'not live'``). Run explicitly with:
``python -m pytest -m live tests/test_live_llm.py``
"""

from __future__ import annotations

import pytest

from study_buddy.config import load_settings
from study_buddy.errors import ConfigError
from study_buddy.llm import build_llm_client
from study_buddy.models import Message


@pytest.mark.live
def test_live_llm_single_call() -> None:
    """Make one real LLM call via build_llm_client(load_settings())."""
    try:
        settings = load_settings()
    except ConfigError as exc:
        pytest.skip(f"Live LLM test skipped: {exc}")

    client = build_llm_client(settings)
    response = client.send(
        [Message(role="user", content="Say OK.")],
        [],
        "You are a concise test assistant. Reply with the single word OK.",
    )
    assert response.text.strip() != ""
