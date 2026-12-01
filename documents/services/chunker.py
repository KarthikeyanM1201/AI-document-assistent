"""Text chunking module - Section 7.4. Sentence-aware chunks with a small overlap."""
import re

_SPLIT = re.compile(r"(?<=[.!?])\s+|\n{2,}")


def _mark_headings(text):
    """PDF text often has headings on their own line with no full stop. Make each one its own 'sentence'."""
    lines = text.split("\n")
    for i in range(len(lines) - 1):
        line, nxt = lines[i].strip(), lines[i + 1].strip()
        if line and nxt and len(line.split()) <= 8 and line[-1] not in ".!?:;," and nxt[0].isupper():
            lines[i] = line + ".\n"
    return "\n".join(lines)


def split_sentences(text):
    text = _mark_headings(text)
    parts = (re.sub(r"\s+", " ", s).strip() for s in _SPLIT.split(text))
    return [s for s in parts if s]


def chunk_text(text, max_chars=600, overlap=1):
    sentences = []
    for s in split_sentences(text):
        # hard-split absurdly long "sentences" (tables, code, no punctuation)
        while len(s) > max_chars * 2:
            sentences.append(s[:max_chars * 2])
            s = s[max_chars * 2:]
        sentences.append(s)

    chunks, current, size = [], [], 0
    for s in sentences:
        if current and size + len(s) + 1 > max_chars:
            chunks.append(" ".join(current))
            current = current[-overlap:] if overlap else []
            size = sum(len(x) + 1 for x in current)
        current.append(s)
        size += len(s) + 1
    if current:
        chunks.append(" ".join(current))
    return chunks
