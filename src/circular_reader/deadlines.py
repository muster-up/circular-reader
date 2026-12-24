"""Find a circular's deadlines, and work out their dates where that's possible.

Circulars write deadlines in a few ways:

    within thirty (30) days from the date of this circular     counts from the circular's date
    within 7 working days from receipt of the application      counts from an event
    on or before the thirtieth day of September of each year   comes back every year
    on or before March 31, 2027                                a date, written out
    extend the above-mentioned timeline till March 31, 2027    a new date for an old deadline

Only some of them can go in a calendar. Every one keeps the circular's words,
and its rule says how the date was worked out, or why there isn't one.
"""

import calendar
import datetime as dt
import re
from collections.abc import Iterable
from typing import NamedTuple

from circular_reader.circular import Deadline, Paragraph
from circular_reader.dates import MONTHS, find_dates, long_date


def _number_words() -> dict[str, int]:
    """Numbers written as words, from "a" and "one" up to "ninety-nine"."""
    # A string of words reads better than a list 19 lines long, so ruff's SIM905 is off here.
    ones = (  # noqa: SIM905
        "one two three four five six seven eight nine ten eleven twelve thirteen "
        "fourteen fifteen sixteen seventeen eighteen nineteen"
    ).split()
    tens = ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
    words = {word: n for n, word in enumerate(ones, start=1)}
    for t, ten in enumerate(tens, start=2):
        words[ten] = t * 10
        for n, one in enumerate(ones[:9], start=1):
            words[f"{ten}-{one}"] = words[f"{ten} {one}"] = t * 10 + n
    words["a"] = words["an"] = 1
    return words


def _day_words() -> dict[str, int]:
    """Days of the month written as words, from "first" to "thirty-first"."""
    ones = (  # noqa: SIM905
        "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth "
        "thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth"
    ).split()
    words = {word: n for n, word in enumerate(ones, start=1)}
    words["twentieth"] = 20
    for n, one in enumerate(ones[:9], start=1):
        words[f"twenty-{one}"] = words[f"twenty {one}"] = 20 + n
    words["thirtieth"] = 30
    words["thirty-first"] = words["thirty first"] = 31
    return words


_NUMBERS = _number_words()
_DAYS = _day_words()


def _any_of(words: Iterable[str]) -> str:
    """A regex that matches any of the words. Longest first, so "sixteen" wins over "six"."""
    longest_first = sorted(words, key=len, reverse=True)
    return "|".join(r"\s+".join(re.escape(part) for part in word.split()) for word in longest_first)


# "within thirty (30) days", "not later than one month", "within a period of 7 working days"
_TIME_LIMIT = re.compile(
    r"\b(?:within|not later than|no later than)\s+"
    r"(?:an?\s+(?:additional\s+|further\s+)?period\s+of\s+)?"
    r"(?:up\s+to\s+|not\s+more\s+than\s+|a\s+maximum\s+of\s+)?"
    rf"(?P<amount>\d{{1,3}}|{_any_of(_NUMBERS)})(?:\s*\(\s*(?P<digits>\d{{1,3}})\s*\))?\s+"
    r"(?P<working>(?:working|business)\s+)?(?:calendar\s+)?"
    r"(?P<unit>day|week|month|year)s?\b",
    re.IGNORECASE,
)

# What a time limit counts from: this circular, or something that happens later.
_FROM_THIS_CIRCULAR = re.compile(
    r"\s+(?:from|of|after)\s+(?:the\s+)?(?:date\s+of\s+)?(?:the\s+)?(?:issu(?:ance|e)\s+of\s+)?"
    r"this\s+circular\b",
    re.IGNORECASE,
)
_FROM_AN_EVENT = re.compile(r"\s+(?:from|of|after|following)\s+\S", re.IGNORECASE)
# An event's words end at a stop or a comma, or where a new part of the sentence starts.
_EVENT_ENDS = re.compile(
    r"[.;,:(]|\s(?:and|or|in\s+a\s+manner|in\s+the\s+manner|failing|whichever|as\s+per)\b",
    re.IGNORECASE,
)
_LONGEST_EVENT = 80  # characters

_BY = r"\b(?:on or before|not later than|no later than|latest by|by)\s+(?:the\s+)?"
# "on or before the thirtieth day of September of each year", "by 31st May every year"
_EVERY_YEAR = re.compile(
    _BY + rf"(?P<day>\d{{1,2}}|{_any_of(_DAYS)})(?:st|nd|rd|th)?(?:\s+day)?\s+(?:of\s+)?"
    rf"(?P<month>{'|'.join(MONTHS)}),?\s+(?:of\s+)?(?:each|every)\s+(?:calendar\s+)?year\b",
    re.IGNORECASE,
)
# "on or before" or "by", right before a date that's written out
_BY_A_DATE = re.compile(_BY + r"$", re.IGNORECASE)
# "extend the above-mentioned timeline till", right before the new date. "Was extended till"
# tells what an older circular did, so it doesn't count.
_EXTENDED_TO = re.compile(
    r"(?<!\bwas\s)(?<!\bwere\s)(?<!\bhad\sbeen\s)\bextend(?:s|ed|ing)?\b[^.;]{0,100}?"
    r"\b(?:till|until|up\s*to|to)\s+(?:the\s+)?$",
    re.IGNORECASE,
)
# An extension that points back at a deadline the circular has already mentioned.
_THE_ONE_ABOVE = re.compile(r"\b(?:above|aforesaid|aforementioned|said)\b", re.IGNORECASE)

_WRITTEN_OUT = "Written as a date in the circular."
_EXTENDED = "The circular extends an earlier deadline to this date."


class _Found(NamedTuple):
    start: int
    words: str
    due: dt.date | None
    rule: str


def find_deadlines(
    paragraphs: tuple[Paragraph, ...], issued: dt.date | None
) -> tuple[Deadline, ...]:
    """Every deadline in the paragraphs, in order. `issued` is the circular's date."""
    deadlines: list[Deadline] = []
    for paragraph in paragraphs:
        text = paragraph.text
        found = [
            *(_time_limit(match, text, issued) for match in _TIME_LIMIT.finditer(text)),
            *(_every_year(match, issued) for match in _EVERY_YEAR.finditer(text)),
            *_dates_written_out(text),
        ]
        for _, words, due, rule in sorted(found, key=lambda f: f.start):
            deadline = Deadline(paragraph.number, words, due, rule)
            if deadline not in deadlines:
                deadlines.append(deadline)
    return tuple(_without_replaced_dates(deadlines))


def _without_replaced_dates(deadlines: list[Deadline]) -> list[Deadline]:
    """The same deadlines, with no due date on one that a later paragraph extends.

    A circular that extends a deadline repeats the old date first. That one has to stay out
    of the calendar, or a firm would work to the wrong day.
    """
    result = list(deadlines)
    for n, new in enumerate(result):
        if new.rule != _EXTENDED or new.due is None or not _THE_ONE_ABOVE.search(new.words):
            continue
        for earlier in range(n - 1, -1, -1):
            old = result[earlier]
            if old.rule == _WRITTEN_OUT and old.due is not None and old.due < new.due:
                until = long_date(new.due)
                rule = f"The old date. Paragraph {new.paragraph} extends it to {until}."
                result[earlier] = Deadline(old.paragraph, old.words, None, rule)
                break
    return result


def _time_limit(match: re.Match[str], text: str, issued: dt.date | None) -> _Found:
    """A deadline written as a length of time, like "within 30 days from ..."."""
    if match["digits"]:
        amount = int(match["digits"])  # "thirty (30)": the digits are the clearest
    elif match["amount"].isdigit():
        amount = int(match["amount"])
    else:
        amount = _NUMBERS[" ".join(match["amount"].lower().split())]
    unit = match["unit"].lower()
    rest = text[match.end() :]

    from_circular = _FROM_THIS_CIRCULAR.match(rest)
    if from_circular:
        words = text[match.start() : match.end() + from_circular.end()]
        if match["working"]:
            return _Found(
                match.start(),
                words,
                None,
                "Counts working days, and the reader doesn't have IFSCA's holiday list yet.",
            )
        if issued is None:
            rule = "Counts from the circular's date, which the reader couldn't find."
            return _Found(match.start(), words, None, rule)
        due, moved_back = _add(issued, amount, unit)
        rule = f"{_length(amount, unit)} after the circular's date, {long_date(issued)}."
        if moved_back:
            rule += f" {due:%B} is shorter, so it's the last day of {due:%B}."
        return _Found(match.start(), words, due, rule)

    if _FROM_AN_EVENT.match(rest):
        end = _EVENT_ENDS.search(rest)
        stop = end.start() if end else len(rest)
        if stop > _LONGEST_EVENT:
            stop = rest.rfind(" ", 0, _LONGEST_EVENT)
        words = text[match.start() : match.end() + stop].rstrip()
        return _Found(match.start(), words, None, "Counts from an event, so there's no fixed date.")

    return _Found(match.start(), match[0], None, "Doesn't say when the count starts.")


def _every_year(match: re.Match[str], issued: dt.date | None) -> _Found:
    """A deadline that comes back every year, like "by 30th September of each year"."""
    day_text = " ".join(match["day"].lower().split())
    day = int(day_text) if day_text.isdigit() else _DAYS[day_text]
    month = MONTHS.index(match["month"].lower()) + 1

    if issued is None:
        rule = (
            "Comes back every year. The reader couldn't find the circular's date, "
            "so it can't pick the first one."
        )
        return _Found(match.start(), match[0], None, rule)
    due = _next_after(issued, month, day)
    if due is None:
        return _Found(match.start(), match[0], None, "That day isn't in the calendar.")
    rule = (
        "Comes back every year. This is the first one after the circular's date, "
        f"{long_date(issued)}."
    )
    return _Found(match.start(), match[0], due, rule)


def _dates_written_out(text: str) -> list[_Found]:
    """Deadlines given as a date, like "on or before March 31, 2027" or "extended to April 30"."""
    found: list[_Found] = []
    for date in find_dates(text):
        for pattern, rule in ((_BY_A_DATE, _WRITTEN_OUT), (_EXTENDED_TO, _EXTENDED)):
            before = pattern.search(text[: date.start])
            if before:
                words = text[before.start() : date.end]
                found.append(_Found(before.start(), words, date.value, rule))
                break
    return found


def _add(start: dt.date, amount: int, unit: str) -> tuple[dt.date, bool]:
    """The date `amount` units after `start`.

    Also says whether the day had to move back to fit a shorter month, like
    31 August plus 6 months, which lands on 28 February.
    """
    if unit == "day":
        return start + dt.timedelta(days=amount), False
    if unit == "week":
        return start + dt.timedelta(weeks=amount), False
    months = start.month - 1 + amount * (12 if unit == "year" else 1)
    year, month = start.year + months // 12, months % 12 + 1
    last_day = calendar.monthrange(year, month)[1]
    return dt.date(year, month, min(start.day, last_day)), start.day > last_day


def _next_after(start: dt.date, month: int, day: int) -> dt.date | None:
    """The first time this day and month comes round after `start`."""
    for year in range(start.year, start.year + 5):  # five years covers 29 February
        try:
            date = dt.date(year, month, day)
        except ValueError:
            continue
        if date > start:
            return date
    return None


def _length(amount: int, unit: str) -> str:
    return f"{amount} {unit}" if amount == 1 else f"{amount} {unit}s"
