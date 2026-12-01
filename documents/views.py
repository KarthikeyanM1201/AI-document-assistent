import os

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import AskForm, UploadForm
from .models import Answer, Document, Question
from .services.pipeline import answer_question, process_document


def home(request):
    return redirect("dashboard" if request.user.is_authenticated else "login")


def register(request):
    form = UserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.save())
        return redirect("dashboard")
    return render(request, "registration/register.html", {"form": form})


@login_required
def dashboard(request):
    docs = Document.objects.filter(owner=request.user)
    questions = Question.objects.filter(user=request.user)
    activity = [(d.created_at, f"Uploaded {d.title}") for d in docs[:5]]
    activity += [(q.created_at, f"Asked “{q.question_text[:70]}”") for q in questions[:5]]
    activity.sort(key=lambda row: row[0], reverse=True)
    return render(request, "dashboard.html", {
        "doc_count": docs.count(),
        "question_count": questions.count(),
        "sourced_count": Answer.objects.filter(question__user=request.user,
                                               evidence_status__in=["supported", "partial"]).count(),
        "activity": activity[:5],
    })


@login_required
def upload(request):
    form = UploadForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        f = form.cleaned_data["file"]
        title = os.path.basename(f.name)[:255]
        doc = Document.objects.create(owner=request.user, title=title, file=f,
                                      file_type=os.path.splitext(title)[1].lower().lstrip("."))
        process_document(doc)
        if doc.status == "ready":
            messages.success(request, f"“{doc.title}” is ready. You can now ask questions about it.")
        else:
            messages.error(request, f"“{doc.title}” could not be processed: {doc.error_message}")
        return redirect("documents")
    return render(request, "upload.html", {"form": form})


@login_required
def documents(request):
    return render(request, "documents.html", {"docs": Document.objects.filter(owner=request.user)})


@login_required
@require_POST
def document_delete(request, pk):
    doc = get_object_or_404(Document, pk=pk, owner=request.user)  # TC08: only your own
    title = doc.title
    doc.delete()  # removes file, chunks and index entries (TC09)
    messages.success(request, f"“{title}” and its search-index entries were deleted.")
    return redirect("documents")


@login_required
def ask(request):
    initial = {}
    if request.GET.get("doc", "").isdigit():
        initial["document"] = request.GET["doc"]
    form = AskForm(request.user, request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        answer = answer_question(request.user, form.cleaned_data["question"], form.cleaned_data["document"])
        return redirect("answer", pk=answer.pk)
    recent = Question.objects.filter(user=request.user).prefetch_related("answers")[:5]
    return render(request, "ask_question.html", {
        "form": form, "recent": recent,
        "has_docs": Document.objects.filter(owner=request.user, status="ready").exists()})


@login_required
def answer_detail(request, pk):
    answer = get_object_or_404(Answer.objects.select_related("question"), pk=pk, question__user=request.user)
    citations = answer.citations.select_related("chunk__document")
    return render(request, "answer.html", {"answer": answer, "citations": citations})
