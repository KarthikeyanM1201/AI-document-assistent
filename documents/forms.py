import os

from django import forms
from django.conf import settings

from .models import Document

SIGNATURES = {".pdf": b"%PDF", ".docx": b"PK"}


class UploadForm(forms.Form):
    file = forms.FileField()

    def clean_file(self):
        f = self.cleaned_data["file"]
        ext = os.path.splitext(f.name)[1].lower()
        if ext not in settings.ALLOWED_EXTENSIONS:
            raise forms.ValidationError("Unsupported file type. Please upload a PDF, DOCX or TXT file.")  # TC03
        if f.size == 0:
            raise forms.ValidationError("The file is empty.")  # TC04
        if f.size > settings.MAX_UPLOAD_MB * 1024 * 1024:
            raise forms.ValidationError(f"The file is larger than {settings.MAX_UPLOAD_MB} MB.")
        head = f.read(8)
        f.seek(0)
        if ext in SIGNATURES and not head.startswith(SIGNATURES[ext]):
            raise forms.ValidationError("The file content does not match its extension.")
        return f


class AskForm(forms.Form):
    document = forms.ModelChoiceField(queryset=Document.objects.none(), required=False,
                                      empty_label="All my documents",
                                      widget=forms.Select(attrs={"class": "form-select"}))
    question = forms.CharField(max_length=500, widget=forms.Textarea(attrs={"rows": 3, "class": "form-control"}))

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["document"].queryset = Document.objects.filter(owner=user, status="ready")
