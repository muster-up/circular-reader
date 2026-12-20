"""Turn a circular's clean lines into its facts.

IFSCA circulars share one shape, top to bottom:

    CIRCULAR
    IFSCA-CSD/MSC/05/2026-DCS      November 25, 2026     number and date
    To,
    All Regulated Entities in the ...                    who it's for
    Dear Madam/Sir,
    Sub: Adherence to advisories ...                     subject
    1. IFSCA, vide circular dated ...                    numbered paragraphs
    2. ...
    Yours faithfully                                     sign-off, where the paragraphs end

Any part can be missing or written a little differently. Each function below
finds one part, and says why when it can't.
"""

import datetime as dt
import re
from collections.abc import Callable

from circular_reader.circular import Circular, Paragraph, join_lines
from circular_reader.dates import find_dates
from circular_reader.deadlines import find_deadlines

# Lines that mark the parts of a circular. Each is matched against a whole line.
_TO = re.compile(r"to ?[,:]?", re.IGNORECASE)
_GREETING = re.compile(r"(dear )?(sir|madam)( ?/ ?(sir|madam))?,?", re.IGNORECASE)
_SIGN_OFF = re.compile(r"yours? (faithfully|sincerely|truly)\b.*|sd ?/ ?-?", re.IGNORECASE)
_ANNEXURE = re.compile(r"annex(ure)?[ \-–:]*[A-Z0-9]{0,4}", re.IGNORECASE)
# A signing officer's name in brackets, like "(Officer Name)". Used only when
# a circular has no "Yours faithfully", because it's the weakest sign.
_NAME_IN_BRACKETS = re.compile(r"\([A-Z][A-Za-z.]*(?: [A-Z][A-Za-z.]*){1,5}\)")

# These are matched against the start of a line.
_SUBJECT_LABEL = re.compile(r"(subject|sub) ?\.? ?: ?(?P<rest>.*)", re.IGNORECASE)
_NUMBER_LABEL = re.compile(r"(circular no\.?|e?\.? ?f\. ?no\.?) ?:? ?", re.IGNORECASE)
_IFSCA_REFERENCE = re.compile(r"IFSCA[-/]")
# "1. Text", "1.Text" or "(1). Text". The (?!\d) keeps "3.8.2" from reading as paragraph 3.
_PARAGRAPH = re.compile(
    r"(?:(?P<plain>\d{1,3})\.(?!\d)|\((?P<bracketed>\d{1,3})\)\.?) ?(?P<rest>\S.*)"
)
_RECIPIENT_NUMBER = re.compile(r"\d{1,2}[.)] ?(?P<rest>.*)")
# A lettered or roman point inside a paragraph, like "a)" or "(iv)". The command
# line uses it too, to start each point on its own line.
POINT = re.compile(r"\(?[a-z]{1,4}\) ")

# Found anywhere in a line.
_DATE_LABEL = re.compile(r"\bdated? ?:", re.IGNORECASE)
_TRAILING_DATE_LABEL = re.compile(r"\s*\bdated? ?:?\s*$", re.IGNORECASE)
# A recipient's line that can't be the end of a name, so the next line carries on.
# Most often the long name "International Financial Services Centres" wraps.
_UNFINISHED = re.compile(r"\b(the|in|of|and|for|to|by|on|at|International|Financial|Services)$")
_IN_FORCE = re.compile(
    r"shall come into (?:force|effect),? "
    r"(?P<when>with immediate effect|(?:with effect )?(?:from|on) [^.;]+)",
    re.IGNORECASE,
)

_MAX_SUBJECT_LINES = 5


def parse(lines: list[str]) -> Circular:
    """Read the facts out of a circular's clean lines."""
    missing: dict[str, str] = {}

    # Annexures can hold their own letters, with their own "Sub:" and "Dear Sir",
    # so look for the parts only above the sign-off.
    lines = lines[: _end_of_letter(lines)]

    to_at = _first(lines, _TO.fullmatch)
    greeting_at = _first(lines, _GREETING.fullmatch)
    subject_at = _first(lines, _SUBJECT_LABEL.match)
    marks = [at for at in (to_at, greeting_at, subject_at) if at is not None]
    first_paragraph_at = _first(lines, _PARAGRAPH.match)
    if marks:
        top_ends = min(marks)
    else:
        top_ends = len(lines) if first_paragraph_at is None else first_paragraph_at

    number, date = _number_and_date(lines[:top_ends], missing)

    to: tuple[str, ...] = ()
    after_to = top_ends
    if to_at is None:
        missing["to"] = "There's no 'To' line, so the reader can't tell who it's for."
    else:
        to, after_to = _recipients(lines, to_at)
        if not to:
            missing["to"] = "The 'To' line has nothing under it."

    subject, body_starts = _subject(lines, subject_at, greeting_at, after_to, missing)

    paragraphs = _paragraphs(lines[body_starts:], missing)
    in_force = _in_force(paragraphs, missing)

    return Circular(
        number=number,
        date=date,
        to=to,
        subject=subject,
        paragraphs=paragraphs,
        in_force=in_force,
        deadlines=find_deadlines(paragraphs, date),
        missing=missing,
    )


def _end_of_letter(lines: list[str]) -> int:
    """Where the letter ends: at the sign-off, or at the first annexure."""
    end = _first(lines, lambda line: _SIGN_OFF.fullmatch(line) or _ANNEXURE.fullmatch(line))
    if end is None:
        end = _first(lines, _NAME_IN_BRACKETS.fullmatch)
    return len(lines) if end is None else end


def _number_and_date(top: list[str], missing: dict[str, str]) -> tuple[str | None, dt.date | None]:
    """The circular's number and date, from the lines above the recipients.

    The date is the one printed beside the number. Failing that, a line
    labelled "Dated:", or a line that holds nothing but a date.
    """
    number = date = None

    number_line = next(
        (line for line in top if _NUMBER_LABEL.match(line) or _IFSCA_REFERENCE.match(line)), None
    )
    if number_line is None:
        missing["number"] = "There's no line like 'F. No.' or 'IFSCA-...' above the recipients."
    else:
        label = _NUMBER_LABEL.match(number_line)
        reference = number_line[label.end() :] if label else number_line
        dates = find_dates(reference)
        if dates:
            date = dates[0].value
            reference = reference[: dates[0].start]
        number = _TRAILING_DATE_LABEL.sub("", reference).rstrip(" ,") or None
        if number is None:
            missing["number"] = "The number line holds a label but no number."

    if date is None:
        for line in top:
            label = _DATE_LABEL.search(line)
            dates = find_dates(line[label.end() :]) if label else []
            if dates:
                date = dates[0].value
                break
            dates = find_dates(line)
            if len(dates) == 1 and dates[0].start == 0 and dates[0].end == len(line):
                date = dates[0].value
                break
        else:
            missing["date"] = "There's no date beside the number, and no line labelled 'Dated'."

    return number, date


def _recipients(lines: list[str], to_at: int) -> tuple[tuple[str, ...], int]:
    """Who the circular is for, and the line just after the list.

    The list runs from the "To" line to the greeting, the subject, or a blank line.
    """
    found: list[str] = []
    at = to_at + 1
    while at < len(lines):
        line = lines[at]
        if _GREETING.fullmatch(line) or _SUBJECT_LABEL.match(line):
            break
        if line:
            found.append(line)
        elif found:
            break
        at += 1
    return _split_recipients(found), at


def _split_recipients(lines: list[str]) -> tuple[str, ...]:
    """Turn the printed lines of the list into one entry per recipient.

    Numbered lists split at the numbers and lists ending in ";" split there.
    Otherwise each line is a recipient, unless it plainly carries on the line
    before it.
    """
    items: list[list[str]] = []
    numbered = bool(lines) and _RECIPIENT_NUMBER.match(lines[0]) is not None
    semicolons = any(line.endswith(";") for line in lines)

    for line in lines:
        number = _RECIPIENT_NUMBER.match(line) if numbered else None
        if number:
            items.append([number["rest"]])
        elif items and _carries_on(items[-1][-1], line, numbered, semicolons):
            items[-1].append(line)
        else:
            items.append([line])

    # In a list punctuated with ";", the last entry often ends with "." instead.
    trailing = ";." if semicolons else ";"
    return tuple(join_lines(item).rstrip(trailing).strip() for item in items)


def _carries_on(previous: str, line: str, numbered: bool, semicolons: bool) -> bool:
    if numbered:
        return True
    if semicolons:
        return not previous.endswith(";")
    return line.startswith("(") or line[0].islower() or _UNFINISHED.search(previous) is not None


def _subject(
    lines: list[str],
    subject_at: int | None,
    greeting_at: int | None,
    after_to: int,
    missing: dict[str, str],
) -> tuple[str | None, int]:
    """The subject, and the line where the paragraphs start.

    A subject labelled "Subject:" or "Sub:" runs to a blank line, the first
    paragraph, or a full stop at the end of a line. Without a label, the subject
    is the short block just after the greeting.
    """
    if subject_at is not None:
        first = _SUBJECT_LABEL.match(lines[subject_at])["rest"]
        if first.endswith("."):
            return first, subject_at + 1
        rest, body_starts = _block(lines, subject_at + 1)
        found = [first, *rest] if first else rest
        if len(found) > _MAX_SUBJECT_LINES:
            missing["subject"] = "The subject runs on too long to tell where it ends."
            return None, subject_at + 1
        return join_lines(found) or None, body_starts

    if greeting_at is None:
        missing["subject"] = "There's no 'Subject' label, and no greeting to find it after."
        return None, after_to

    start = greeting_at + 1
    while start < len(lines) and not lines[start]:
        start += 1
    found, body_starts = _block(lines, start)
    if not found or len(found) > 3:
        missing["subject"] = (
            "There's no 'Subject' label, and the text after the greeting doesn't look like one."
        )
        return None, greeting_at + 1
    return join_lines(found), body_starts


def _block(lines: list[str], start: int) -> tuple[list[str], int]:
    """A subject's lines from start, and where they stopped.

    The block ends before a blank line or a paragraph, or just after a line that
    ends with a full stop.
    """
    at = start
    while (
        at < len(lines)
        and lines[at]
        and not _PARAGRAPH.match(lines[at])
        and not POINT.match(lines[at])
    ):
        at += 1
        if lines[at - 1].endswith("."):
            break
    return lines[start:at], at


def _paragraphs(body: list[str], missing: dict[str, str]) -> tuple[Paragraph, ...]:
    """The numbered paragraphs, in order.

    A line starts a paragraph only if it carries the next number, so a list
    inside a paragraph doesn't split it. Some circulars leave paragraph 1
    unnumbered and start numbering at 2. Then the text before "2." is
    paragraph 1.
    """
    found: list[tuple[str, list[str]]] = []
    before_first: list[str] = []
    expected = 1

    for line in body:
        if not line:
            continue
        match = _PARAGRAPH.match(line)
        number = int(match["plain"] or match["bracketed"]) if match else None
        unnumbered_first = expected == 1 and number == 2
        if number == expected or unnumbered_first:
            if unnumbered_first:
                if before_first:
                    found.append(("1", before_first))
                else:
                    missing["paragraphs"] = (
                        "Paragraph 1 isn't numbered, and the reader couldn't tell where it starts."
                    )
            found.append((str(number), [match["rest"]]))
            expected = number + 1
        elif found:
            found[-1][1].append(line)
        else:
            before_first.append(line)

    if not found:
        missing["paragraphs"] = "There are no numbered paragraphs."
    return tuple(Paragraph(number, tuple(lines)) for number, lines in found)


def _in_force(paragraphs: tuple[Paragraph, ...], missing: dict[str, str]) -> str | None:
    """When the circular applies from, in its own words."""
    found: list[str] = []
    for paragraph in paragraphs:
        for match in _IN_FORCE.finditer(paragraph.text):
            when = " ".join(match["when"].split())
            if when.lower() not in (f.lower() for f in found):
                found.append(when)

    if not found:
        missing["in_force"] = "There's no line saying when it comes into force."
        return None
    if len(found) > 1:
        missing["in_force"] = "It says it comes into force in more than one way: " + "; ".join(
            found
        )
        return None
    return found[0]


def _first(lines: list[str], test: Callable[[str], object]) -> int | None:
    """The index of the first line that passes the test."""
    return next((at for at, line in enumerate(lines) if test(line)), None)
