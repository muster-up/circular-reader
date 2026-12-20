"""Find dates written the ways IFSCA circulars write them."""

import datetime as dt
import re
from typing import NamedTuple

MONTHS = (
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
)
_MONTH = "|".join(MONTHS)

_PATTERNS = (
    # November 25, 2026
    re.compile(
        rf"\b(?P<month>{_MONTH})\s+(?P<day>\d{{1,2}})(?:st|nd|rd|th)?,?\s+(?P<year>\d{{4}})\b",
        re.IGNORECASE,
    ),
    # 12th November 2026, 27 October 2026
    re.compile(
        rf"\b(?P<day>\d{{1,2}})(?:st|nd|rd|th)?\s+(?P<month>{_MONTH}),?\s+(?P<year>\d{{4}})\b",
        re.IGNORECASE,
    ),
    # 26.10.2026, with the day first as in India. The lookarounds stop part of a
    # reference like "257/03/2026-GST" from reading as a date.
    re.compile(
        r"(?<![\d./-])(?P<day>\d{1,2})[./-](?P<month>\d{1,2})[./-](?P<year>\d{4})(?![\d/]|\.\d)"
    ),
)


class FoundDate(NamedTuple):
    """A date and where it sits in the text."""

    value: dt.date
    start: int
    end: int


def find_dates(text: str) -> list[FoundDate]:
    """Every real date in the text, in the order they appear."""
    found: list[FoundDate] = []
    for pattern in _PATTERNS:
        for match in pattern.finditer(text):
            value = _to_date(match)
            if value is not None:
                found.append(FoundDate(value, match.start(), match.end()))
    found.sort(key=lambda f: f.start)

    # Two patterns could match overlapping text. Keep the first one.
    kept: list[FoundDate] = []
    for date in found:
        if not kept or date.start >= kept[-1].end:
            kept.append(date)
    return kept


def _to_date(match: re.Match[str]) -> dt.date | None:
    month = match["month"]
    month_number = int(month) if month.isdigit() else MONTHS.index(month.lower()) + 1
    try:
        return dt.date(int(match["year"]), month_number, int(match["day"]))
    except ValueError:
        # Not a real day, like 31.02.2026.
        return None


def long_date(date: dt.date) -> str:
    """The date the way people say it, like "25 November 2026"."""
    return f"{date.day} {date:%B %Y}"
