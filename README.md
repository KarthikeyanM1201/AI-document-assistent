# AI Document Assistant with Source Verification

Django project implementing the documentation: upload PDF/DOCX/TXT files, ask questions, get answers
with the exact supporting passages (document, page, relevance score), and an explicit
"Not enough evidence" result when the documents do not contain the answer.

## Run it

```bash
python -m venv venv
venv\Scripts\activate          # Windows   (Linux/macOS: source venv/bin/activate)
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```
Open http://127.0.0.1:8000/ , click **Register**, then upload `sample/solar_energy_notes.pdf` and ask
*"What are the benefits of solar energy?"* and *"What was the exact installation cost of the solar panels?"*

Run the tests (TC01-TC10, TC12): `python manage.py test tests`

## Two optional upgrades (recommended before your demo)

| What | Without it (works out of the box) | With it |
|---|---|---|
| `pip install sentence-transformers` | keyword-overlap retriever (`lexical-hash`) | real semantic search (all-MiniLM-L6-v2, downloads ~90 MB once) |
| Install [Ollama](https://ollama.com), run `ollama pull llama3.2` | answers are quoted sentences from the best passages | a local LLM writes the answer, citing `[1]`, `[2]` |

The app detects both automatically. The answer page shows which generator and retriever were used.
Settings (thresholds, model names, chunk size) are at the bottom of `config/settings.py`.
If answers to good questions say "not enough evidence" with sentence-transformers, lower `ST_THRESHOLD` (0.35).

## How it maps to your documentation

| Chapter | Code |
|---|---|
| 7.1 User management | Django auth, `views.register`, `login_required` |
| 7.2 Upload | `forms.UploadForm`, `views.upload` |
| 7.3 Extraction | `services/parser.py` |
| 7.4 Chunking | `services/chunker.py` |
| 7.5 Embeddings | `services/embeddings.py` |
| 7.6 Semantic search | `services/retrieval.py` |
| 7.7 Generation | `services/generation.py` |
| 7.8 Verification | `services/verification.py` |
| 7.9 Display | `templates/answer.html` |
| 8 Database | `documents/models.py` |
| 11 Screens | `templates/*.html` |
| 12 Tests | `tests/test_pipeline.py` |

## Known limits (state these honestly in your report)

* Scanned PDFs without selectable text fail (OCR is a listed future enhancement).
* TC11 (conflicting statements across documents) is not implemented.
* Vectors are stored in SQLite and compared with NumPy; swap in FAISS/Chroma in `retrieval.py` for large collections.
* Processing runs inside the upload request; large files make the page wait.
* Source verification shows what an answer is based on; it does not prove the document is true.
* Chapter 11 figures are mockups: replace them with screenshots of this running app.
