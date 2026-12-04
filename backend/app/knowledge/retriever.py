"""In-memory BM25 retrieval over the Northwind knowledge base.

Small corpus (a handful of documents), so a dependency-free BM25 is the right tool:
deterministic, inspectable, and fast enough to rebuild on startup.
"""

import math
import re
from collections import Counter
from pathlib import Path

from app.knowledge.loader import chunk_document, load_documents
from app.knowledge.models import Chunk, Document, RetrievedChunk

STOPWORDS = set(
    """a an and are as at be but by can could do does for from has have how i if in into is it its
    me my of on or our so that the their them then there these this to was we were what when where
    which who will with would you your just want get got im it's i'm right ok also""".split()
)

# Map common variants onto one term so that "deploying", "deployment" and "deploy" match.
SYNONYMS = {
    "deploy": "deploy", "deployment": "deploy", "deployments": "deploy", "deploying": "deploy",
    "deployed": "deploy", "release": "release", "releases": "release", "releasing": "release",
    "ship": "release", "shipping": "release", "prod": "production", "oncall": "on-call",
    "secret": "secret", "secrets": "secret", "key": "key", "keys": "key", "credential": "credential",
    "credentials": "credential", "approve": "approval", "approved": "approval", "approval": "approval",
    "merge": "merge", "merging": "merge", "merged": "merge", "rollback": "rollback", "revert": "rollback",
}


def tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9][a-z0-9\-/]*", text.lower())
    out = []
    for tok in tokens:
        tok = tok.strip("-/")
        if len(tok) < 2 or tok in STOPWORDS:
            continue
        if tok in SYNONYMS:
            tok = SYNONYMS[tok]
        elif len(tok) > 4 and tok.endswith("s") and not tok.endswith("ss"):
            tok = tok[:-1]
        out.append(tok)
    return out


class KnowledgeBase:
    def __init__(self, documents: list[Document], k1: float = 1.4, b: float = 0.75):
        self.documents = {d.id: d for d in documents}
        self.chunks: list[Chunk] = [c for d in documents for c in chunk_document(d)]
        self._k1, self._b = k1, b
        self._tfs = [Counter(tokenize(f"{c.doc_title} {c.heading} {c.text}")) for c in self.chunks]
        self._lens = [sum(tf.values()) for tf in self._tfs]
        self._avg_len = (sum(self._lens) / len(self._lens)) if self._lens else 0.0
        df: Counter[str] = Counter()
        for tf in self._tfs:
            df.update(tf.keys())
        n = len(self.chunks)
        self._idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    @classmethod
    def from_directory(cls, directory: Path) -> "KnowledgeBase":
        return cls(load_documents(directory))

    def search(self, query: str, k: int = 5, kinds: set[str] | None = None,
               min_terms: int = 1) -> list[RetrievedChunk]:
        """BM25 search. `min_terms` requires a chunk to match that many distinct query terms
        (capped at the number of query terms), which filters out single-word coincidences."""
        q_terms = set(tokenize(query))
        if not q_terms:
            return []
        min_terms = min(min_terms, len(q_terms))
        scored: list[RetrievedChunk] = []
        for i, chunk in enumerate(self.chunks):
            if kinds and self.documents[chunk.doc_id].kind not in kinds:
                continue
            tf, length = self._tfs[i], self._lens[i]
            score, matched = 0.0, 0
            for term in q_terms:
                f = tf.get(term)
                if not f:
                    continue
                matched += 1
                norm = f * (self._k1 + 1) / (f + self._k1 * (1 - self._b + self._b * length / self._avg_len))
                score += self._idf.get(term, 0.0) * norm
            if score > 0 and matched >= min_terms:
                scored.append(RetrievedChunk(chunk=chunk, score=round(score, 3)))
        scored.sort(key=lambda r: r.score, reverse=True)
        return scored[:k]

    def find_clause(self, doc_id: str, clause: str) -> Chunk | None:
        """Return the chunk containing an exact policy clause, or None if it does not exist."""
        for chunk in self.chunks:
            if chunk.doc_id == doc_id and clause in chunk.text:
                return chunk
        return None
