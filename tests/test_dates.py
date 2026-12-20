import datetime as dt

import pytest

from circular_reader.dates import find_dates


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("November 25, 2026", dt.date(2026, 11, 25)),
        ("June 04, 2026", dt.date(2026, 6, 4)),
        ("12th November 2026", dt.date(2026, 11, 12)),
        ("27 October 2026", dt.date(2026, 10, 27)),
        ("1st August, 2025", dt.date(2025, 8, 1)),
        ("NOVEMBER 25, 2026", dt.date(2026, 11, 25)),
        ("Dated: 26.10.2026", dt.date(2026, 10, 26)),
        ("on 05/06/2026.", dt.date(2026, 6, 5)),
    ],
)
def test_reads_each_way_circulars_write_dates(text: str, expected: dt.date) -> None:
    assert [found.value for found in find_dates(text)] == [expected]


def test_finds_every_date_in_order() -> None:
    text = "vide circular dated March 10, 2025, as amended on 10th March 2026"
    assert [found.value for found in find_dates(text)] == [
        dt.date(2025, 3, 10),
        dt.date(2026, 3, 10),
    ]


def test_gives_where_each_date_sits() -> None:
    text = "IFSCA-CSD/MSC/05/2026-DCS November 25, 2026"
    [found] = find_dates(text)
    assert text[found.start : found.end] == "November 25, 2026"


@pytest.mark.parametrize(
    "text",
    [
        "IFSCA-CSD/MSC/05/2026-DCS",  # a circular number, not a date
        "Circular No. 257/03/2026-GST",
        "IFSCA/CMD-DMIIT/ALGO/2026-27/01",
        "31.02.2026",  # there's no 31st of February
        "November 2026",  # no day
    ],
)
def test_ignores_things_that_are_not_dates(text: str) -> None:
    assert find_dates(text) == []
