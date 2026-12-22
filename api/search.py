"""Finds the passages that answer a question: keyword search and meaning search, merged.

The reader's role filters both searches before anything is ranked, so an internal passage can never
reach a citizen, even as a near miss.
"""

import os
import json
import re
from functools import cache

import numpy as np

from .knowledge import ROOT

MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
CANDIDATES = 20
# Reciprocal rank fusion: each list adds 1 / (RRF_K + rank), so agreeing lists win without tuning score scales.
RRF_K = 60


@cache
def embedder():
    from fastembed import TextEmbedding  # Slow to import, so only when search is first built.

    return TextEmbedding(MODEL, cache_dir=os.environ.get("MODEL_DIR", str(ROOT / "data" / "models")))


def embed(texts):
    vectors = np.array(list(embedder().embed(texts)), dtype=np.float32)
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


def audiences_for(role):
    return ("public", "internal") if role == "officer" else ("public",)


class Search:
    # shortcut: vectors are rebuilt in memory on every start (about 2 s for 100 passages); store them if the library grows past a few thousand.
    def __init__(self, db):
        self.db = db
        rows = db.execute(
            """SELECT passage_id, document_id, passages.title, heading, text, audience, source, reviewed, publisher
               FROM passages JOIN documents ON documents.id = document_id ORDER BY passages.rowid"""
        ).fetchall()
        self.passages = {row["passage_id"]: dict(row) for row in rows}
        self.ids = list(self.passages)
        self.audience = np.array([self.passages[i]["audience"] for i in self.ids])
        self.vectors = embed([f"{p['title']}. {p['heading']}. {p['text']}" for p in self.passages.values()])

    def keyword_ranking(self, question, audiences):
        words = re.findall(r"\w+", question.lower())
        if not words:
            return []
        # Every word is quoted, so nothing the user types is read as FTS5 syntax.
        match = " OR ".join(f'"{word}"' for word in words)
        rows = self.db.execute(
            """SELECT passage_id FROM passages JOIN documents ON documents.id = document_id
               WHERE passages MATCH ? AND audience IN (SELECT value FROM json_each(?))
               ORDER BY bm25(passages, 0, 0, 2.0, 2.0, 1.0) LIMIT ?""",
            (match, json.dumps(audiences), CANDIDATES),
        )
        return [row[0] for row in rows]

    def meaning_ranking(self, question, audiences):
        scores = self.vectors @ embed([question])[0]
        scores[~np.isin(self.audience, audiences)] = -np.inf
        best = np.argsort(-scores)[:CANDIDATES]
        return [self.ids[i] for i in best if np.isfinite(scores[i])]

    def find(self, question, role, limit=5):
        audiences = audiences_for(role)
        scores = {}
        for ranking in (self.keyword_ranking(question, audiences), self.meaning_ranking(question, audiences)):
            for rank, passage_id in enumerate(ranking):
                scores[passage_id] = scores.get(passage_id, 0) + 1 / (RRF_K + rank + 1)
        best = sorted(scores, key=scores.get, reverse=True)[:limit]
        return [{**self.passages[passage_id], "passage_id": passage_id} for passage_id in best]

    def document(self, document_id, role, limit=15):
        """The passages of one document, in order, if this role may read it."""
        found = [p for p in self.passages.values() if p["document_id"] == document_id and p["audience"] in audiences_for(role)]
        return found[:limit]

    def get(self, passage_id, role):
        """A passage by id, only if this role may read it. Used to check what the model cites."""
        passage = self.passages.get(passage_id)
        return passage if passage and passage["audience"] in audiences_for(role) else None
