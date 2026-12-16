"""PiiMaskerPort adapter: Microsoft Presidio (analyzer) with numbered, reversible tokens."""

from __future__ import annotations

import asyncio

from presidio_analyzer import AnalyzerEngine, RecognizerResult

from src.applications.ports import MaskedText


class PresidioMasker:
    def __init__(self, *, entities: list[str], language: str, score_threshold: float) -> None:
        # Loads the spaCy model installed in the image (see Dockerfile): once per process, at startup.
        self._analyzer = AnalyzerEngine()
        self._entities = entities
        self._language = language
        self._score_threshold = score_threshold

    async def mask(self, text: str, *, known_tokens: dict[str, str]) -> MaskedText:
        findings = await asyncio.to_thread(self._analyze, text)
        # TODO: replace each finding, right to left, with a numbered token (<PERSON_1>, <PERSON_2>, ...);
        # reuse known_tokens for values already seen; return the new PiiEntity values with the text.
        raise NotImplementedError

    async def find_entity_types(self, text: str) -> tuple[str, ...]:
        findings = await asyncio.to_thread(self._analyze, text)
        return tuple(sorted({finding.entity_type for finding in findings}))

    def _analyze(self, text: str) -> list[RecognizerResult]:
        # CPU-bound: in a worker thread. If it limits throughput, move it to a process pool.
        return self._analyzer.analyze(
            text=text,
            entities=self._entities,
            language=self._language,
            score_threshold=self._score_threshold,
        )
