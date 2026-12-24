"""Shared pytest fixtures for offline Study Buddy tests."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest

from study_buddy.models import Category


def _snapshot(root: Path) -> dict[Path, bytes]:
    """Read every file under root, except those in the database folder."""
    db_dir = root / "db"
    return {p: p.read_bytes() for p in root.rglob("*") if p.is_file() and db_dir not in p.parents}


@dataclass(frozen=True)
class OutsideFileGuard:
    """Detects changed, removed or new files outside the temporary database folder."""

    path: Path
    root: Path
    original: dict[Path, bytes]

    def assert_unchanged(self) -> None:
        """Fail if anything under root, outside the database folder, differs from setup."""
        current = _snapshot(self.root)
        changed = sorted(
            p.name
            for p in current.keys() | self.original.keys()
            if current.get(p) != self.original.get(p)
        )
        assert not changed, f"Files changed outside the database folder: {changed}"


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    """Return a temporary SQLite database path under tmp_path."""
    db_dir = tmp_path / "db"
    db_dir.mkdir()
    return db_dir / "study_buddy.sqlite"


@pytest.fixture
def sample_facts() -> list[tuple[Category, str]]:
    """Return made-up study facts for offline tests."""
    return [
        (Category.SUBJECT, "Studying introductory classical mechanics"),
        (Category.WEAK_SPOT, "Struggles with torque and lever arm signs"),
        (Category.GOAL, "Score above 85 percent on the midterm"),
        (Category.EXAM_DATE, "Midterm exam is on 2027-02-15"),
        (Category.PREFERENCE, "Prefers concise worked examples before theory"),
    ]


@pytest.fixture
def outside_file(tmp_path: Path) -> OutsideFileGuard:
    """Create a file beside the db folder and return a guard over everything outside it."""
    path = tmp_path / "outside.txt"
    path.write_text("do not modify", encoding="utf-8")
    return OutsideFileGuard(path=path, root=tmp_path, original=_snapshot(tmp_path))
