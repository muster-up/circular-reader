"""Read a circular's PDF into clean lines."""

import re
from pathlib import Path

from pypdf import PdfReader

# Page numbers in headers and footers, like "Page 2 of 4" or "14 | P a g e".
_PAGE_NUMBER = re.compile(r"page \d+ of \d+|\d+ ?\| ?p ?a ?g ?e", re.IGNORECASE)


class NoTextError(ValueError):
    """The PDF has no text to read, which usually means it's a scanned image."""


def read_lines(path: Path | str) -> list[str]:
    """The text of every page, as clean lines."""
    path = Path(path)
    reader = PdfReader(path)
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    lines = clean_lines(text)
    if not lines:
        raise NoTextError(f"{path.name} has no text to read. It's probably a scanned image.")
    return lines


def clean_lines(text: str) -> list[str]:
    """Tidy extracted text into lines.

    Spaces are squeezed, page numbers are dropped, and each run of blank lines
    becomes one empty string. The blanks stay because they show where a block,
    like the subject, ends.
    """
    lines: list[str] = []
    for raw in text.splitlines():
        line = " ".join(raw.split())
        if _PAGE_NUMBER.fullmatch(line):
            continue
        if line or (lines and lines[-1]):
            lines.append(line)
    if lines and not lines[-1]:
        lines.pop()
    return lines
