"""Turns a token stream into whole sentences, so each one can be checked before it is sent."""

from __future__ import annotations

import re

CITATION = re.compile(r"\[S(\d+)\]")


class SentenceBuffer:
    """Collects streamed text and releases complete sentences.

    A sentence is never cut inside a citation marker or a masking token such as <PERSON_1>.
    """

    def __init__(self) -> None:
        self._buffer = ""

    def feed(self, text: str) -> list[str]:
        # TODO: split on sentence ends (. ! ? and CJK full stops, then whitespace or end),
        # keep trailing citation markers with their sentence, hold back an unfinished token.
        raise NotImplementedError

    def flush(self) -> list[str]:
        """Whatever is left when the stream ends."""
        rest, self._buffer = self._buffer.strip(), ""
        return [rest] if rest else []


def cited_markers(sentence: str) -> list[int]:
    """Passage numbers cited in a sentence: "... [S1][S3]" -> [1, 3]."""
    return [int(number) for number in CITATION.findall(sentence)]
