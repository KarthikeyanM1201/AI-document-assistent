from django.contrib import admin
from .models import Answer, Chunk, Citation, Document, Question

for m in (Document, Chunk, Question, Answer, Citation):
    admin.site.register(m)
