"""Basic package sanity tests."""

import study_buddy


def test_package_has_docstring() -> None:
    assert study_buddy.__doc__ is not None
    assert study_buddy.__doc__.strip() != ""
