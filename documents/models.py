"""Database design - Chapter 8."""
import os
import uuid

from django.conf import settings
from django.db import models


def upload_path(instance, filename):
    # Never trust the user's filename as a storage path (Section 14.2).
    ext = os.path.splitext(filename)[1].lower()
    return f"documents/{instance.owner_id}/{uuid.uuid4().hex}{ext}"


class Document(models.Model):  # 8.3
    STATUS = [("processing", "Processing"), ("ready", "Ready"), ("failed", "Failed")]
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="documents")
    title = models.CharField(max_length=255)
    file = models.FileField(upload_to=upload_path)
    file_type = models.CharField(max_length=8)
    status = models.CharField(max_length=12, choices=STATUS, default="processing")
    error_message = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    def delete(self, *args, **kwargs):
        storage, name = self.file.storage, self.file.name
        result = super().delete(*args, **kwargs)  # cascades to chunks, citations (TC09)
        if name:
            storage.delete(name)
        return result


class Chunk(models.Model):  # 8.4
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="chunks")
    chunk_index = models.PositiveIntegerField()
    chunk_text = models.TextField()
    page_number = models.PositiveIntegerField(null=True, blank=True)
    section = models.CharField(max_length=255, blank=True)
    embedding = models.BinaryField(null=True, blank=True)       # float32 vector
    embedding_key = models.CharField(max_length=128, blank=True)  # "<backend>:<chunk id>"

    class Meta:
        ordering = ["document_id", "chunk_index"]

    def location(self):
        if self.page_number:
            return f"Page {self.page_number}"
        return self.section or "Document"


class Question(models.Model):  # 8.5
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="questions")
    document = models.ForeignKey(Document, null=True, blank=True, on_delete=models.SET_NULL)
    question_text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class Answer(models.Model):  # 8.6
    EVIDENCE = [("supported", "Supported by evidence"),
                ("partial", "Partly supported - check the sources"),
                ("insufficient", "Not enough evidence")]
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name="answers")
    answer_text = models.TextField()
    model_name = models.CharField(max_length=128)
    evidence_status = models.CharField(max_length=16, choices=EVIDENCE)
    notes = models.TextField(blank=True)  # verification notes, one per line
    created_at = models.DateTimeField(auto_now_add=True)

    def note_list(self):
        return [n for n in self.notes.splitlines() if n]


class Citation(models.Model):  # 8.7
    answer = models.ForeignKey(Answer, on_delete=models.CASCADE, related_name="citations")
    chunk = models.ForeignKey(Chunk, on_delete=models.CASCADE)
    relevance_score = models.FloatField()
    rank = models.PositiveIntegerField()

    class Meta:
        ordering = ["rank"]
