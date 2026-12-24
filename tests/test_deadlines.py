"""The wording in these tests comes from real IFSCA circulars, cut short."""

import datetime as dt

import pytest

from circular_reader.circular import Deadline, Paragraph
from circular_reader.deadlines import find_deadlines

# The CERT-In circular's date.
NOV_25 = dt.date(2026, 11, 25)


def deadlines(text: str, issued: dt.date | None = NOV_25) -> tuple[Deadline, ...]:
    return find_deadlines((Paragraph("9", (text,)),), issued)


def test_works_out_a_date_from_the_circulars_date() -> None:
    # Paragraph 9 of the CERT-In circular of November 25, 2026.
    text = (
        "REs shall put in place the mechanism referred to in para 4(a) above within "
        "thirty (30) days from the date of this circular."
    )

    assert deadlines(text) == (
        Deadline(
            paragraph="9",
            words="within thirty (30) days from the date of this circular",
            due=dt.date(2026, 12, 25),
            rule="30 days after the circular's date, 25 November 2026.",
        ),
    )


@pytest.mark.parametrize(
    "words",
    [
        "within 6 months from the date of the issuance of this circular",
        "within a period of six months from the date of issuance of this Circular",
        "within six (6) months of this circular",
        "not later than six months from the date of this circular",
    ],
)
def test_reads_each_way_of_saying_the_circulars_date(words: str) -> None:
    (deadline,) = deadlines(f"Every PSO shall comply {words}, and thereafter every year.")

    assert deadline.words == words
    assert deadline.due == dt.date(2027, 5, 25)


@pytest.mark.parametrize(
    ("length", "due"),
    [
        ("thirty (30) days", dt.date(2026, 12, 25)),
        ("forty-five days", dt.date(2027, 1, 9)),
        ("twenty one days", dt.date(2026, 12, 16)),
        ("07 days", dt.date(2026, 12, 2)),
        ("two weeks", dt.date(2026, 12, 9)),
        ("a month", dt.date(2026, 12, 25)),
        ("one year", dt.date(2027, 11, 25)),
    ],
)
def test_reads_numbers_written_as_words_or_digits(length: str, due: dt.date) -> None:
    (deadline,) = deadlines(f"REs shall comply within {length} from the date of this circular.")
    assert deadline.due == due


def test_trusts_the_digits_when_the_words_disagree() -> None:
    (deadline,) = deadlines("within thirty (31) days from the date of this circular")
    assert deadline.due == dt.date(2026, 12, 26)


def test_a_month_that_is_too_short_ends_on_its_last_day() -> None:
    (deadline,) = deadlines(
        "within 6 months from the date of this circular", issued=dt.date(2026, 8, 31)
    )

    assert deadline.due == dt.date(2027, 2, 28)
    assert deadline.rule == (
        "6 months after the circular's date, 31 August 2026. "
        "February is shorter, so it's the last day of February."
    )


def test_a_count_from_an_event_has_no_date() -> None:
    (deadline,) = deadlines(
        "submit a report to the Authority on a quarterly basis within 45 days from the end "
        "of the quarter in a manner specified by the Authority."
    )

    assert deadline.words == "within 45 days from the end of the quarter"
    assert deadline.due is None
    assert deadline.rule == "Counts from an event, so there's no fixed date."


def test_not_later_than_works_like_within() -> None:
    (deadline,) = deadlines(
        "submit the report immediately upon completion of the audit, and in any case not "
        "later than one month from the date of such completion."
    )

    assert deadline.words == "not later than one month from the date of such completion"
    assert deadline.due is None


def test_finds_every_deadline_in_a_paragraph_in_order() -> None:
    found = deadlines(
        "shall obtain the certification within six (6) months from the date on which the "
        "examination goes live, or within six (6) months from the date of their appointment "
        "to such role, whichever is later."
    )

    assert [d.words for d in found] == [
        "within six (6) months from the date on which the examination goes live",
        "within six (6) months from the date of their appointment to such role",
    ]


def test_working_days_wait_for_the_holiday_list() -> None:
    (deadline,) = deadlines("within 7 working days from the date of this circular")

    assert deadline.due is None
    assert "holiday list" in deadline.rule


def test_says_when_a_count_has_no_start() -> None:
    (deadline,) = deadlines("IFSCA shall grant the approval within 3 working days.")

    assert deadline.words == "within 3 working days"
    assert deadline.due is None
    assert deadline.rule == "Doesn't say when the count starts."


def test_a_date_written_out() -> None:
    (deadline,) = deadlines("REs shall submit the first report on or before March 31, 2027.")

    assert deadline.words == "on or before March 31, 2027"
    assert deadline.due == dt.date(2027, 3, 31)


@pytest.mark.parametrize(
    "words",
    [
        "on or before the thirtieth day of September of each year",
        "by 30th September every year",
        "latest by the 30th of September of each year",
    ],
)
def test_a_deadline_every_year_starts_after_the_circular(words: str) -> None:
    (deadline,) = deadlines(f"submit a certificate from its statutory auditor {words}.")

    assert deadline.words == words
    assert deadline.due == dt.date(2027, 9, 30)  # the circular is from November 2026


def test_without_the_circulars_date_there_is_no_date_to_count_from() -> None:
    (deadline,) = deadlines("within thirty (30) days from the date of this circular", issued=None)

    assert deadline.due is None
    assert deadline.rule == "Counts from the circular's date, which the reader couldn't find."


@pytest.mark.parametrize(
    "text",
    [
        "within any rolling thirty-day period, the Stock Exchange may halt trading",
        "within the timelines specified by the Authority",
        "as amended vide circular dated March 10, 2026",
        "This Circular shall come into force with effect from January 1, 2027.",
    ],
)
def test_ignores_time_and_dates_that_are_not_deadlines(text: str) -> None:
    assert deadlines(text) == ()


def test_an_extension_gives_the_new_date_and_drops_the_old_one() -> None:
    # Paragraphs 2 to 4 of the ISIN extension circular of December 24, 2026.
    paragraphs = (
        Paragraph(
            "2",
            (
                "The ISIN Circular was extended and directed vide ISIN Extension Circular that "
                "the units in IFSC obtain new ISINs from a depository recognised by the IFSCA, "
                "by December 31, 2026.",
            ),
        ),
        Paragraph(
            "3",
            ("It has been decided to extend the above-mentioned timeline till March 31, 2027.",),
        ),
        Paragraph(
            "4",
            (
                "Consequently, the date to submit the compliance report to IFSCA stands "
                "extended to April 30, 2027.",
            ),
        ),
    )

    old, new, report = find_deadlines(paragraphs, dt.date(2026, 12, 24))

    assert old.words == "by December 31, 2026"
    assert old.due is None
    assert old.rule == "The old date. Paragraph 3 extends it to 31 March 2027."
    assert new.words == "extend the above-mentioned timeline till March 31, 2027"
    assert new.due == dt.date(2027, 3, 31)
    assert report.words == "extended to April 30, 2027"
    assert report.due == dt.date(2027, 4, 30)


def test_an_extension_leaves_other_deadlines_alone() -> None:
    # It doesn't point back at the first deadline, so both are real.
    report, extension = deadlines(
        "The report shall be submitted by January 15, 2027. The last date for the "
        "certification course is extended to March 31, 2027."
    )

    assert report.due == dt.date(2027, 1, 15)
    assert extension.due == dt.date(2027, 3, 31)


def test_an_extension_made_by_an_older_circular_is_not_a_deadline() -> None:
    assert deadlines("The timeline was extended till August 31, 2026 vide that circular.") == ()
