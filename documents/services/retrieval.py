"""Semantic search module - Section 7.6 and evidence retrieval - Section 9.6.

Vectors are stored with each Chunk and compared with NumPy. For large collections this is the place
to swap in FAISS or Chroma; nothing else in the project needs to change.
"""
from dataclasses import dataclass

import numpy as np
from django.conf import settings

from ..models import Chunk
from .embeddings import get_backend


@dataclass
class Hit:
    chunk: Chunk
    score: float


def ensure_embeddings(chunks, backend):
    """(Re)index chunks that have no vector, or one made by a different backend."""
    prefix = backend.name + ":"
    stale = [c for c in chunks if not c.embedding or not c.embedding_key.startswith(prefix)]
    if not stale:
        return
    vectors = backend.encode([c.chunk_text for c in stale])
    for chunk, vec in zip(stale, vectors):
        chunk.embedding = vec.astype("float32").tobytes()
        chunk.embedding_key = f"{prefix}{chunk.pk}"
    Chunk.objects.bulk_update(stale, ["embedding", "embedding_key"])


def retrieve(user, question, document=None, top_k=None):
    """Return (hits sorted best-first, backend). Only the user's own ready documents are searched."""
    backend = get_backend()
    qs = Chunk.objects.filter(document__owner=user, document__status="ready").select_related("document")
    if document is not None:
        qs = qs.filter(document=document)
    chunks = list(qs)
    if not chunks:
        return [], backend
    ensure_embeddings(chunks, backend)
    matrix = np.vstack([np.frombuffer(c.embedding, dtype="float32") for c in chunks])
    scores = backend.score(backend.encode([question])[0], matrix)
    order = np.argsort(-scores, kind="stable")[: top_k or settings.TOP_K]
    return [Hit(chunks[i], float(scores[i])) for i in order], backend
