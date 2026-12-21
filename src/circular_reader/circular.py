"""What the reader knows about one circular."""

import datetime as dt
import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Paragraph:
    """One numbered paragraph, kept as the lines it was printed on."""

    number: str
    lines: tuple[str, ...]

    @property
    def text(self) -> str:
        return join_lines(self.lines)


@dataclass(frozen=True)
class Deadline:
    """A time limit set by one paragraph.

    `words` is the circular's own wording, so you can find it in the PDF. `due`
    is the date, when it can be worked out, and `rule` says how, or why not.
    """

    paragraph: str
    words: str
    due: dt.date | None
    rule: str


@dataclass(frozen=True)
class Circular:
    """The facts read from a circular.

    A field the reader couldn't find is left empty, and `missing` says why,
    keyed by the field's name. A blank is better than a wrong answer.
    """

    number: str | None
    date: dt.date | None
    to: tuple[str, ...]
    subject: str | None
    paragraphs: tuple[Paragraph, ...]
    # When the circular starts to apply, in its own words, like "with immediate effect".
    in_force: str | None
    deadlines: tuple[Deadline, ...] = ()
    missing: dict[str, str] = field(default_factory=dict, hash=False)

    @classmethod
    def unread(cls, reason: str) -> "Circular":
        """A circular whose PDF couldn't be read: every field empty, and `missing` says why."""
        return cls(None, None, (), None, (), None, missing={"text": reason})

    def as_dict(self) -> dict[str, object]:
        """The facts as plain values, ready to save as JSON."""
        return {
            "number": self.number,
            "date": self.date.isoformat() if self.date else None,
            "to": list(self.to),
            "subject": self.subject,
            "in_force": self.in_force,
            "paragraphs": [{"number": p.number, "text": p.text} for p in self.paragraphs],
            "deadlines": [
                {
                    "paragraph": d.paragraph,
                    "words": d.words,
                    "due": d.due.isoformat() if d.due else None,
                    "rule": d.rule,
                }
                for d in self.deadlines
            ],
            "missing": dict(self.missing),
        }


# A line that ends in the middle of a hyphenated word, like "IFSCA-" before "CSD/MSC/1/2026".
_BROKEN_AT_HYPHEN = re.compile(r"\w-$")


def join_lines(lines: tuple[str, ...] | list[str]) -> str:
    """Join printed lines back into running text."""
    text = ""
    for line in lines:
        if not text:
            text = line
        elif _BROKEN_AT_HYPHEN.search(text):
            text += line
        else:
            text += " " + line
    return text
