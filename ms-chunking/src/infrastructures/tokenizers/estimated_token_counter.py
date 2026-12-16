"""TokenCounterPort adapter. Cohere's tokenizer is not available offline, so this is an estimate.

Chunk sizes only need to be consistent, not exact; the embedder truncates as a last resort.
"""

from __future__ import annotations

import re

_WORDS = re.compile(r"\w+|[^\w\s]", re.UNICODE)


class EstimatedTokenCounter:
    def count(self, text: str) -> int:
        # About 1.3 tokens per word for English. TODO: calibrate on real documents per language.
        return round(len(_WORDS.findall(text)) * 1.3)
