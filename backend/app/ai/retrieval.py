"""BM25 ranking over chunks (pure Python; works for any script, Urdu included)."""

from __future__ import annotations

import math
import re
from collections import Counter

from app.ai.document import Chunk

_WORD = re.compile(r"\w+", re.UNICODE)
_STOP = frozenset(["a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have", "in", "is", "it", "its", "of", "on", "or", "that", "the", "this", "to", "was", "were", "will", "with", "what", "which", "who", "how", "why", "when", "where", "does", "do", "did", "can", "could", "should", "would", "about", "into", "than", "then", "there", "these", "those"])


def tokenize(text: str) -> list[str]:
    return [w for w in (m.group().casefold() for m in _WORD.finditer(text)) if w not in _STOP and len(w) > 1]


class BM25:
    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75) -> None:
        self.chunks = chunks
        self.k1, self.b = k1, b
        self.docs = [Counter(tokenize(c.text)) for c in chunks]
        self.lengths = [sum(d.values()) for d in self.docs]
        self.avg = (sum(self.lengths) / len(self.lengths)) if self.lengths else 0.0
        df: Counter[str] = Counter()
        for d in self.docs:
            df.update(d.keys())
        n = len(chunks)
        self.idf = {term: math.log(1 + (n - f + 0.5) / (f + 0.5)) for term, f in df.items()}

    def top(self, query: str, k: int = 6) -> list[Chunk]:
        terms = tokenize(query)
        scores = []
        for i, doc in enumerate(self.docs):
            score = 0.0
            for term in terms:
                tf = doc.get(term, 0)
                if tf:
                    denom = tf + self.k1 * (1 - self.b + self.b * self.lengths[i] / (self.avg or 1))
                    score += self.idf.get(term, 0.0) * tf * (self.k1 + 1) / denom
            scores.append((score, i))
        ranked = [i for s, i in sorted(scores, key=lambda x: (-x[0], x[1])) if s > 0][:k]
        if not ranked:  # nothing matched: start of the document is the best guess
            ranked = list(range(min(k, len(self.chunks))))
        return [self.chunks[i] for i in sorted(ranked)]  # keep document order for reading
