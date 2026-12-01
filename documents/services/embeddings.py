"""Embedding generation module - Section 7.5.

Two interchangeable backends:
  * SentenceTransformerBackend - real semantic embeddings (recommended).
  * LexicalBackend            - dependency-free fallback that matches on shared key words.
Both expose: name, threshold, encode(texts) -> (n, dim) float32, score(query_vec, matrix) -> (n,).
"""
import logging
import re
import zlib

import numpy as np
from django.conf import settings

log = logging.getLogger(__name__)

_STOP = set("""a an the of to in on for and or is are was were be been it its this that these those with as by at from
can could should would will what which who whom how why when where do does did into than then so such not no
about over under also has have had their there they them you your we our i me my
most much many more some any each very just only often long here""".split())


def _stem(word):
    for suffix in ("ing", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


def tokens(text):
    return [_stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in _STOP and len(w) > 1]


class LexicalBackend:
    name = "lexical-hash"
    DIM = 2048

    @property
    def threshold(self):
        return settings.LEXICAL_THRESHOLD

    def encode(self, texts):
        out = np.zeros((len(texts), self.DIM), dtype="float32")
        for i, text in enumerate(texts):
            for tok in set(tokens(text)):
                out[i, zlib.crc32(tok.encode()) % self.DIM] = 1.0
        return out

    def score(self, query_vec, matrix):
        # fraction of the question's key words that the passage contains
        return (matrix @ query_vec) / max(float(query_vec.sum()), 1.0)


class SentenceTransformerBackend:
    def __init__(self, model_name):
        from sentence_transformers import SentenceTransformer
        self.name = model_name
        self.model = SentenceTransformer(model_name)

    @property
    def threshold(self):
        return settings.ST_THRESHOLD

    def encode(self, texts):
        vecs = self.model.encode(list(texts), normalize_embeddings=True)
        return np.asarray(vecs, dtype="float32")

    def score(self, query_vec, matrix):
        return matrix @ query_vec  # cosine similarity (vectors are normalised)


_cache = {}


def get_backend():
    choice = settings.EMBEDDING_BACKEND
    if choice in _cache:
        return _cache[choice]
    backend = None
    if choice in ("auto", "sentence-transformers"):
        try:
            backend = SentenceTransformerBackend(settings.EMBEDDING_MODEL)
        except Exception as exc:
            if choice == "sentence-transformers":
                raise
            log.warning("sentence-transformers unavailable (%s); using the lexical fallback.", exc)
    _cache[choice] = backend or LexicalBackend()
    return _cache[choice]
