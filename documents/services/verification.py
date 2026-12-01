"""Source verification module - Section 7.8.

Checks that every citation points to a real retrieved passage and that each answer sentence is
reasonably covered by the passages it cites. This shows what an answer is based on; it does NOT prove
the underlying document is factually correct.
"""
import re
from dataclasses import dataclass, field

from .chunker import split_sentences
from .embeddings import tokens

CITE = re.compile(r"\[(\d+)\]")
MIN_SENTENCE_SUPPORT = 0.4


@dataclass
class Verification:
    text: str
    status: str                       # supported | partial | insufficient
    valid: list = field(default_factory=list)    # passage numbers really cited
    invalid: list = field(default_factory=list)  # citation numbers that do not exist
    notes: list = field(default_factory=list)


def verify(answer_text, passages):
    """passages: list of passage texts, numbered 1..n in the same order they were shown to the model."""
    n = len(passages)
    cited = [int(c) for c in CITE.findall(answer_text)]
    invalid = sorted({c for c in cited if c < 1 or c > n})
    valid = sorted({c for c in cited if 1 <= c <= n})
    notes = []

    clean = CITE.sub(lambda m: "" if int(m.group(1)) in invalid else m.group(0), answer_text)
    clean = re.sub(r"\s{2,}", " ", clean).strip()
    if invalid:
        notes.append("Removed citation(s) that do not match any retrieved passage: "
                     + ", ".join(f"[{c}]" for c in invalid) + ".")

    if not valid:
        notes.append("The generated answer had no valid source citation, so it is not shown.")
        return Verification("", "insufficient", [], invalid, notes)

    # claim-level check (lightweight): content words of each sentence vs the passages it cites
    weak = False
    # "fact. [2]" and "fact [2]." both mean sentence -> citation 2; move citations before the full stop
    attached = re.sub(r"([.!?])((?:\s*\[\d+\])+)", r"\2\1", clean)
    for sentence in split_sentences(attached):
        refs = {int(c) for c in CITE.findall(sentence)} & set(valid) or set(valid)
        words = set(tokens(CITE.sub("", sentence)))
        if not words:
            continue
        support = set()
        for r in refs:
            support |= set(tokens(passages[r - 1]))
        if len(words & support) / len(words) < MIN_SENTENCE_SUPPORT:
            weak = True
    if weak:
        notes.append("Part of the answer is only loosely matched by the cited passages. Please read them.")

    status = "partial" if (invalid or weak) else "supported"
    return Verification(clean, status, valid, invalid, notes)
