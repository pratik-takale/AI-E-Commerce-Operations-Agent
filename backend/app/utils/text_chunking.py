"""Text cleaning and chunking. Pure Python: no database, no network."""
import re
import unicodedata

# Control characters except tab, line feed, vertical tab, form feed and carriage return
_CONTROL_RE = re.compile(r"[\x00-\x08\x0e-\x1f\x7f]")
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n{2,}")


def clean_text(text: str) -> str:
    """Normalize extracted text. Keeps paragraph breaks (blank lines)."""
    text = unicodedata.normalize("NFKC", text)        # also turns ligatures such as "fi" into "fi"
    text = _CONTROL_RE.sub("", text)                  # PostgreSQL cannot store NUL characters
    text = re.sub(r"(?<=[a-z])-\n(?=[a-z])", "", text)  # join words hyphenated across lines
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[^\S\n]+", " ", text)             # collapse spaces and tabs
    text = re.sub(r" ?\n ?", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _split_units(text: str, max_chars: int) -> list[str]:
    """Split text into sentences/paragraphs. Units longer than max_chars are cut at spaces."""
    units: list[str] = []
    for part in _SENTENCE_SPLIT.split(text):
        part = " ".join(part.split())
        if not part:
            continue
        while len(part) > max_chars:
            cut = part.rfind(" ", 0, max_chars)
            if cut <= 0:
                cut = max_chars
            units.append(part[:cut])
            part = part[cut:].strip()
        if part:
            units.append(part)
    return units


def _overlap_tail(units: list[str], overlap_chars: int) -> tuple[list[str], int]:
    """Take whole units from the end of a chunk to repeat at the start of the next one."""
    tail: list[str] = []
    size = 0
    for unit in reversed(units):
        added = len(unit) + (1 if tail else 0)
        if size + added > overlap_chars:
            break
        tail.insert(0, unit)
        size += added
    return tail, size


def chunk_text(text: str, max_chars: int = 800, overlap_chars: int = 120) -> list[str]:
    """Pack sentences into chunks of at most max_chars. Neighbouring chunks share a small
    overlap so an answer that sits on a boundary is not lost."""
    chunks: list[str] = []
    current: list[str] = []
    size = 0
    for unit in _split_units(text, max_chars):
        added = len(unit) + (1 if current else 0)
        if current and size + added > max_chars:
            chunks.append(" ".join(current))
            current, size = _overlap_tail(current, overlap_chars)
            if current and size + len(unit) + 1 > max_chars:
                current, size = [], 0            # the overlap does not fit with this unit
        added = len(unit) + (1 if current else 0)
        current.append(unit)
        size += added
    if current:
        chunks.append(" ".join(current))
    return chunks