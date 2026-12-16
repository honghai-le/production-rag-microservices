"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_an_infected_file_goes_to_quarantine_and_never_starts_the_workflow() -> None: ...


def test_a_failed_scan_is_treated_like_an_infected_file() -> None: ...


def test_a_clean_file_is_copied_to_raw_and_starts_one_execution() -> None: ...
