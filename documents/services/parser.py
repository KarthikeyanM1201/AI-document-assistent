"""Text extraction module - Section 7.3. Keeps page numbers / headings where available."""
from dataclasses import dataclass


class ParseError(Exception):
    pass


@dataclass
class Block:
    text: str
    page: int | None = None
    section: str = ""


def extract_blocks(path, file_type):
    file_type = file_type.lower().lstrip(".")
    try:
        if file_type == "pdf":
            blocks = _pdf(path)
        elif file_type == "docx":
            blocks = _docx(path)
        elif file_type == "txt":
            blocks = _txt(path)
        else:
            raise ParseError(f"Unsupported file type: {file_type}")
    except ParseError:
        raise
    except Exception as exc:  # corrupt files etc.
        raise ParseError(f"Could not read the file ({exc.__class__.__name__}).") from exc
    blocks = [b for b in blocks if b.text.strip()]
    if not blocks:
        raise ParseError("No selectable text found. Scanned documents need OCR, which is not supported yet.")
    return blocks


def _pdf(path):
    try:
        import pymupdf as fitz
    except ImportError:
        import fitz
    blocks = []
    with fitz.open(path) as pdf:
        for number, page in enumerate(pdf, start=1):
            blocks.append(Block(text=page.get_text().strip(), page=number))
    return blocks


def _docx(path):
    import docx
    blocks, section, buffer = [], "", []

    def flush():
        if buffer:
            blocks.append(Block(text="\n\n".join(buffer), section=section))
            buffer.clear()

    for p in docx.Document(path).paragraphs:
        if not p.text.strip():
            continue
        if (p.style.name or "").lower().startswith("heading"):
            flush()
            section = p.text.strip()
        else:
            buffer.append(p.text.strip())
    flush()
    return blocks


def _txt(path):
    with open(path, "rb") as fh:
        return [Block(text=fh.read().decode("utf-8", errors="replace"))]
