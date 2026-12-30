"""Dense search over the document sections."""

from collections.abc import Sequence

import numpy as np

from voicedesk.company import Passage
from voicedesk.llm import Embedder


def _unit(vectors: Sequence[Sequence[float]]) -> np.ndarray:
    matrix = np.asarray(vectors, dtype=np.float32)
    normed: np.ndarray = matrix / np.linalg.norm(matrix, axis=1, keepdims=True)
    return normed


class Search:
    """Cosine similarity in memory, which is enough for a handbook."""

    def __init__(self, passages: Sequence[Passage], embedder: Embedder) -> None:
        self._passages = list(passages)
        self._embedder = embedder
        self._matrix = _unit(embedder.embed([f"{p.title}\n{p.text}" for p in passages]))

    def top(self, query: str, k: int) -> list[Passage]:
        """The ``k`` sections closest to ``query``."""
        scores = self._matrix @ _unit(self._embedder.embed([query]))[0]
        return [self._passages[i] for i in np.argsort(-scores, kind="stable")[:k]]
