"""Live recall check using the real local FastEmbed embedding model."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from study_buddy.config import (
    DEFAULT_EMBEDDING_MODEL,
    DEFAULT_MODEL_CACHE_DIR,
    DEFAULT_TOP_K,
)
from study_buddy.embeddings import FastEmbedClient
from study_buddy.models import Category
from study_buddy.store import MemoryStore

logger = logging.getLogger(__name__)

FACTS: tuple[tuple[str, Category, str], ...] = (
    (
        "F1",
        Category.GOAL,
        "Wants to pass the introductory calculus final with at least 85 percent.",
    ),
    (
        "F2",
        Category.GOAL,
        "Aims to finish reading the first six chapters of the organic chemistry "
        "textbook before spring break.",
    ),
    (
        "F3",
        Category.EXAM_DATE,
        "Has a linear algebra midterm scheduled for 2027-02-14.",
    ),
    (
        "F4",
        Category.EXAM_DATE,
        "Has a European history essay exam on 2027-03-08.",
    ),
    (
        "F5",
        Category.WEAK_SPOT,
        "Struggles with integration by parts when trigonometric functions are involved.",
    ),
    (
        "F6",
        Category.WEAK_SPOT,
        "Frequently mixes up mitosis and meiosis stages during cell division quizzes.",
    ),
    (
        "F7",
        Category.SUBJECT,
        "Currently enrolled in an introductory macroeconomics course focused on fiscal policy.",
    ),
    (
        "F8",
        Category.SUBJECT,
        "Taking a beginner Spanish conversation class twice a week.",
    ),
    (
        "F9",
        Category.PREFERENCE,
        "Prefers concise bullet-point summaries over long paragraphs when reviewing notes.",
    ),
    (
        "F10",
        Category.PREFERENCE,
        "Studies best in 25-minute Pomodoro blocks with short breaks in between.",
    ),
)

QUESTIONS: tuple[tuple[str, str | None, str], ...] = (
    ("Q1", "F1", "What score am I targeting on my calculus final?"),
    (
        "Q2",
        "F2",
        "How much of the carbon-compounds book should I get through before the holiday?",
    ),
    ("Q3", "F3", "When is my linear algebra midterm?"),
    ("Q4", "F4", "What date is the written test on the past events of the continent?"),
    (
        "Q5",
        "F5",
        "Which calculus technique involving sine and cosine gives me the most trouble?",
    ),
    ("Q6", "F6", "What do I confuse in cell division?"),
    ("Q7", "F7", "Which class covers government spending and the broader economy?"),
    ("Q8", "F8", "What language course am I taking?"),
    ("Q9", "F9", "How do I like my revision material formatted?"),
    ("Q10", None, "What is the best recipe for homemade sourdough bread?"),
)


@pytest.mark.live
def test_live_recall_check(tmp_path: Path) -> None:
    """Save 10 made-up facts and log recall position and score for 10 questions."""
    assert len(FACTS) > DEFAULT_TOP_K, "Need more facts than TOP_K to test retrieval."

    embedder = FastEmbedClient(
        model_name=DEFAULT_EMBEDDING_MODEL,
        cache_dir=DEFAULT_MODEL_CACHE_DIR,
    )
    store = MemoryStore(tmp_path / "recall_check.db", embedder=embedder)

    try:
        id_to_label: dict[int, str] = {}
        for label, category, text in FACTS:
            memory = store.save(text, category)
            id_to_label[memory.id] = label

        hits = 0
        for q_label, expected_label, question in QUESTIONS:
            results = store.search(question, top_k=DEFAULT_TOP_K)
            # More facts than TOP_K are active, so fewer results means search is broken.
            assert len(results) == DEFAULT_TOP_K, f"{q_label}: {len(results)} results"
            formatted = [f"{id_to_label[memory.id]}:{score:.4f}" for memory, score in results]
            if expected_label is None:
                logger.info(
                    "%s expected=None scores=[%s]",
                    q_label,
                    ", ".join(formatted),
                )
                continue

            position: int | None = None
            matched_score: float | None = None
            for idx, (memory, score) in enumerate(results, start=1):
                if id_to_label[memory.id] == expected_label:
                    position = idx
                    matched_score = score
                    break

            if position is not None and matched_score is not None:
                hits += 1
                logger.info(
                    "%s HIT expected=%s rank=%d score=%.4f top_k=[%s]",
                    q_label,
                    expected_label,
                    position,
                    matched_score,
                    ", ".join(formatted),
                )
            else:
                logger.info(
                    "%s MISS expected=%s rank=None score=None top_k=[%s]",
                    q_label,
                    expected_label,
                    ", ".join(formatted),
                )

        in_scope_total = sum(1 for _, expected, _ in QUESTIONS if expected is not None)
        logger.info(
            "Summary: %d/%d in-scope questions returned within top_k=%d (model=%s)",
            hits,
            in_scope_total,
            DEFAULT_TOP_K,
            DEFAULT_EMBEDDING_MODEL,
        )
    finally:
        store.close()
