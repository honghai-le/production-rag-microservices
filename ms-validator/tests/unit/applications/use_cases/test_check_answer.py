"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_any_not_supported_sentence_makes_the_answer_unsupported() -> None: ...


async def test_no_claim_sentences_do_not_fail_the_answer() -> None: ...


async def test_judge_failure_counts_as_not_verified() -> None: ...
