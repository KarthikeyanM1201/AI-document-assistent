"""Glue between the modules: process an uploaded document, answer a question."""
import logging
import os

from django.conf import settings
from django.db import transaction

from ..models import Answer, Chunk, Citation, Question
from . import generation, verification
from .chunker import chunk_text
from .embeddings import get_backend
from .parser import ParseError, extract_blocks
from .retrieval import ensure_embeddings, retrieve

log = logging.getLogger(__name__)
INSUFFICIENT_MESSAGE = "The uploaded documents do not provide enough information to answer this question."


def process_document(doc):
    """Validate -> extract -> chunk -> embed -> Ready (Sections 9.3, 9.4). Never raises."""
    try:
        blocks = extract_blocks(doc.file.path, doc.file_type)
        rows, index = [], 0
        for block in blocks:
            for piece in chunk_text(block.text, settings.CHUNK_MAX_CHARS, settings.CHUNK_OVERLAP_SENTENCES):
                rows.append(Chunk(document=doc, chunk_index=index, chunk_text=piece,
                                  page_number=block.page, section=block.section))
                index += 1
        with transaction.atomic():
            doc.chunks.all().delete()
            Chunk.objects.bulk_create(rows)
            ensure_embeddings(list(doc.chunks.all()), get_backend())
            doc.status, doc.error_message = "ready", ""
            doc.save(update_fields=["status", "error_message"])
    except ParseError as exc:
        doc.status, doc.error_message = "failed", str(exc)[:255]
        doc.save(update_fields=["status", "error_message"])
    except Exception as exc:
        log.exception("Processing failed for document %s", doc.pk)
        doc.status, doc.error_message = "failed", f"Processing error: {exc.__class__.__name__}"
        doc.save(update_fields=["status", "error_message"])
    return doc


def _insufficient(question, hits, backend_name, generator, notes=""):
    answer = Answer.objects.create(question=question, answer_text=INSUFFICIENT_MESSAGE,
                                   model_name=f"{generator} | {backend_name}",
                                   evidence_status="insufficient", notes=notes)
    for rank, hit in enumerate(hits[:3], start=1):
        Citation.objects.create(answer=answer, chunk=hit.chunk, relevance_score=hit.score, rank=rank)
    return answer


def answer_question(user, question_text, document=None):
    """Retrieve -> threshold check -> generate -> verify -> store (Sections 9.5 - 9.8)."""
    question = Question.objects.create(user=user, document=document, question_text=question_text)
    hits, backend = retrieve(user, question_text, document)
    relevant = [h for h in hits if h.score >= backend.threshold]

    if not relevant:  # evidence too weak: skip the AI step entirely (TC06)
        return _insufficient(question, hits, backend.name, "threshold-check")

    text, generator = generation.generate_answer(question_text, relevant)
    if text.strip().startswith(generation.INSUFFICIENT_MARKER):
        return _insufficient(question, relevant, backend.name, generator)

    result = verification.verify(text, [h.chunk.chunk_text for h in relevant])
    if result.status == "insufficient":
        return _insufficient(question, relevant, backend.name, generator, "\n".join(result.notes))

    answer = Answer.objects.create(question=question, answer_text=result.text,
                                   model_name=f"{generator} | {backend.name}",
                                   evidence_status=result.status, notes="\n".join(result.notes))
    for number in result.valid:  # rank == the [n] shown in the answer
        hit = relevant[number - 1]
        Citation.objects.create(answer=answer, chunk=hit.chunk, relevance_score=hit.score, rank=number)
    return answer
