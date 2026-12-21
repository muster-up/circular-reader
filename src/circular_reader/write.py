"""Write circulars into the ifsca-circulars folder.

Each circular gets a page for people, a Markdown file in a folder for its year.
Every circular's facts go in one file for code, circulars.json, newest first.
Neither holds the circular's paragraphs: both link to IFSCA's PDF instead.

The files depend only on the circulars, so writing them twice gives the same bytes.
That keeps git quiet when nothing changed, and shows exactly what a fix changed.
"""

import datetime as dt
import json
import re
from importlib.metadata import version
from pathlib import Path
from typing import Any

from circular_reader.circular import Circular
from circular_reader.dates import long_date
from circular_reader.sources.ifsca import Listing

# The file with every circular's facts, at the top of the folder.
INDEX = "circulars.json"
# How long the words from the title in a file's name may get, in characters.
_NAME_LENGTH = 50
# Characters that mean something in Markdown, like "*", "[" or a table's "|".
_MARKDOWN = re.compile(r"([\\`*_\[\]<>|])")


class DataFolder:
    """The ifsca-circulars folder: a page for each circular, and circulars.json."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._facts = _read_index(path / INDEX)

    def has(self, listing: Listing) -> bool:
        """Whether the circular already has its page and its facts."""
        return listing.ifsca_id in self._facts and file_path(listing, self.path).exists()

    def write(self, listing: Listing, circular: Circular) -> Path:
        """Write the circular's page, save its facts, and give back where the page went."""
        path = file_path(listing, self.path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(page(listing, circular), encoding="utf-8")

        self._facts[listing.ifsca_id] = facts(listing, circular)
        newest_first = sorted(
            self._facts.values(), key=lambda f: (f["published"], f["ifsca_id"]), reverse=True
        )
        text = json.dumps(newest_first, ensure_ascii=False, indent=2) + "\n"
        (self.path / INDEX).write_text(text, encoding="utf-8")
        return path


def file_path(listing: Listing, folder: Path) -> Path:
    """Where the circular's page goes, like 2026/2026-11-25-adherence-to-advisories-978.md.

    The date and title are for people. IFSCA's id at the end keeps every name
    unique, even for the circulars IFSCA posted twice on the same day.
    """
    published = listing.published
    return (
        folder
        / str(published.year)
        / f"{published}-{_title_words(listing.title)}-{listing.ifsca_id}.md"
    )


def facts(listing: Listing, circular: Circular) -> dict[str, Any]:
    """The circular's entry in circulars.json. Dates are written like 2026-11-25."""
    return {
        "ifsca_id": listing.ifsca_id,
        "title": listing.title,
        "published": listing.published.isoformat(),
        "number": circular.number,
        "date": _iso(circular.date),
        "subject": circular.subject,
        "for": list(circular.to),
        "in_force": circular.in_force,
        "deadlines": [
            {
                "paragraph": deadline.paragraph,
                "due": _iso(deadline.due),
                "words": deadline.words,
                "rule": deadline.rule,
            }
            for deadline in circular.deadlines
        ],
        "missing": dict(circular.missing),
        "file": file_path(listing, Path()).as_posix(),
        "pdf": listing.pdf_url,
        "reader": version("circular-reader"),
    }


def page(listing: Listing, circular: Circular) -> str:
    """The circular's page for people: its facts, who it's for, its deadlines, and the PDF."""
    lines = [f"# {_markdown(circular.subject or listing.title)}", ""]
    if "text" in circular.missing:
        lines += [_markdown(circular.missing["text"]), ""]
    else:
        lines += [
            "| | |",
            "| --- | --- |",
            _fact("Number", circular.number, circular, "number"),
            _fact("Date", circular.date and long_date(circular.date), circular, "date"),
            _fact("In force", circular.in_force, circular, "in_force"),
            "",
            "## Who it's for",
            "",
            *_who(circular),
            "",
            "## Deadlines",
            "",
            *_deadlines(circular),
            "",
        ]
    lines.append(f"[Download the PDF]({listing.pdf_url})")
    return "\n".join(lines) + "\n"


def _read_index(path: Path) -> dict[int, dict[str, Any]]:
    """The facts already in circulars.json, by IFSCA's id. Empty if there's no file yet."""
    if not path.exists():
        return {}
    try:
        return {entry["ifsca_id"]: entry for entry in json.loads(path.read_text("utf-8"))}
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise ValueError(f"Can't read {path}. Remove it and run update with --rewrite.") from error


def _fact(label: str, value: str | None, circular: Circular, field: str) -> str:
    found = value or f"Not found. {circular.missing.get(field, '')}".rstrip()
    return f"| **{label}** | {_markdown(found)} |"


def _who(circular: Circular) -> list[str]:
    if not circular.to:
        return [_markdown(f"Not found. {circular.missing.get('to', '')}".rstrip())]
    return [f"- {_markdown(name)}" for name in circular.to]


def _deadlines(circular: Circular) -> list[str]:
    if not circular.deadlines:
        return ["The reader found none."]
    lines = [
        "| Due | Paragraph | The circular says | How the date was worked out |",
        "| --- | --- | --- | --- |",
    ]
    for deadline in circular.deadlines:
        due = long_date(deadline.due) if deadline.due else "No fixed date"
        cells = [due, deadline.paragraph, f'"{deadline.words}"', deadline.rule]
        lines.append("| " + " | ".join(_markdown(cell) for cell in cells) + " |")
    return lines


def _iso(day: dt.date | None) -> str | None:
    return day.isoformat() if day else None


def _markdown(text: str) -> str:
    """Text that shows as written in Markdown, on one line, so "*" or "|" don't turn
    into styling or break a table."""
    return _MARKDOWN.sub(r"\\\1", " ".join(text.split()))


def _title_words(title: str) -> str:
    """The title's first words, in lowercase joined by "-", up to _NAME_LENGTH characters."""
    name = ""
    for word in re.findall(r"[a-z0-9]+", title.lower()):
        longer = f"{name}-{word}" if name else word
        if len(longer) > _NAME_LENGTH:
            break
        name = longer
    return name or "circular"
