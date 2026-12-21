"""Write one circular as a file for ifsca-circulars.

Each file has two parts. On top, between "---" lines, the facts as YAML for code
to read. Below, a short page for people. Neither holds the circular's paragraphs:
the file links to IFSCA's PDF instead of copying it.

A file depends only on the circular, so writing it twice gives the same bytes.
That keeps git quiet when nothing changed, and shows exactly what a fix changed.
"""

import json
import re
from importlib.metadata import version
from pathlib import Path

from circular_reader.circular import Circular, Deadline
from circular_reader.dates import long_date
from circular_reader.sources.ifsca import Listing

# How long the words from the title in a file's name may get, in characters.
_NAME_LENGTH = 50
# Characters that mean something in Markdown, like "*" or "[".
_MARKDOWN = re.compile(r"([\\`*_\[\]<>])")


def file_path(listing: Listing, folder: Path) -> Path:
    """Where the circular's file goes, like 2026/2026-11-25-adherence-to-advisories-978.md.

    The date and title are for people. IFSCA's id at the end keeps every name
    unique, even for the circulars IFSCA posted twice on the same day.
    """
    published = listing.published
    return (
        folder
        / str(published.year)
        / f"{published}-{_title_words(listing.title)}-{listing.ifsca_id}.md"
    )


def write(listing: Listing, circular: Circular, folder: Path) -> Path:
    """Write the circular's file in `folder`, and give back where it went."""
    path = file_path(listing, folder)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(listing, circular), encoding="utf-8")
    return path


def render(listing: Listing, circular: Circular) -> str:
    """The whole file: the facts as YAML, then a short page for people."""
    return "\n".join([*_facts(listing, circular), "", *_page(listing, circular)]) + "\n"


def _facts(listing: Listing, circular: Circular) -> list[str]:
    lines = [
        "---",
        f"ifsca_id: {listing.ifsca_id}",
        f"title: {_text(listing.title)}",
        f"published: {listing.published}",
        f"pdf: {_text(listing.pdf_url)}",
        f"number: {_text(circular.number)}",
        f"date: {circular.date or 'null'}",
        f"subject: {_text(circular.subject)}",
    ]
    lines += _list("for", circular.to)
    lines.append(f"in_force: {_text(circular.in_force)}")
    lines += _deadline_list(circular.deadlines)
    if circular.missing:
        lines.append("missing:")
        lines += [f"  {name}: {_text(reason)}" for name, reason in circular.missing.items()]
    else:
        lines.append("missing: {}")
    lines += [f"reader: {_text(version('circular-reader'))}", "---"]
    return lines


def _page(listing: Listing, circular: Circular) -> list[str]:
    lines = [f"# {_markdown(circular.subject or listing.title)}", ""]
    if "text" in circular.missing:
        lines.append(_markdown(circular.missing["text"]))
    else:
        lines += [
            _fact("Number", circular.number, circular, "number"),
            _fact("Date", circular.date and long_date(circular.date), circular, "date"),
            _fact("For", "; ".join(circular.to), circular, "to"),
            _fact("In force", circular.in_force, circular, "in_force"),
        ]
    if circular.deadlines:
        lines += ["", "## Deadlines", ""]
        lines += [_deadline(deadline) for deadline in circular.deadlines]
    lines += ["", f"[Read the circular on IFSCA's site]({listing.pdf_url})"]
    return lines


def _fact(label: str, value: str | None, circular: Circular, field: str) -> str:
    if value:
        return f"- **{label}** {_markdown(value)}"
    reason = circular.missing.get(field, "")
    return f"- **{label}** not found. {_markdown(reason)}".rstrip()


def _deadline(deadline: Deadline) -> str:
    due = long_date(deadline.due) if deadline.due else "No fixed date"
    return (
        f"- **{due}**. Paragraph {_markdown(deadline.paragraph)} says "
        f'"{_markdown(deadline.words)}". {_markdown(deadline.rule)}'
    )


def _deadline_list(deadlines: tuple[Deadline, ...]) -> list[str]:
    if not deadlines:
        return ["deadlines: []"]
    lines = ["deadlines:"]
    for deadline in deadlines:
        lines += [
            f"  - paragraph: {_text(deadline.paragraph)}",
            f"    due: {deadline.due or 'null'}",
            f"    words: {_text(deadline.words)}",
            f"    rule: {_text(deadline.rule)}",
        ]
    return lines


def _list(name: str, items: tuple[str, ...]) -> list[str]:
    if not items:
        return [f"{name}: []"]
    return [f"{name}:", *(f"  - {_text(item)}" for item in items)]


def _text(value: str | None) -> str:
    """A YAML value. JSON's quoted strings are valid YAML too, and JSON escapes
    everything that could break the file, like quotes, colons and "#"."""
    return "null" if value is None else json.dumps(value, ensure_ascii=False)


def _markdown(text: str) -> str:
    """Text that shows as written in Markdown, so "*" or "_" don't turn into styling."""
    return _MARKDOWN.sub(r"\\\1", text)


def _title_words(title: str) -> str:
    """The title's first words, in lowercase joined by "-", up to _NAME_LENGTH characters."""
    name = ""
    for word in re.findall(r"[a-z0-9]+", title.lower()):
        longer = f"{name}-{word}" if name else word
        if len(longer) > _NAME_LENGTH:
            break
        name = longer
    return name or "circular"
