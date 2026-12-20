"""What `circular-reader read` shows on screen.

`screen()` prints a circular the way the command does, without colours, so the
tests can read it like a person would.
"""

import io
from textwrap import dedent

from rich.console import Console

from circular_reader.circular import Circular
from circular_reader.cli import theme
from circular_reader.cli.view import highlight, show_circular
from circular_reader.parse import parse
from circular_reader.pdf import clean_lines

# A short excerpt in the layout of the CERT-In circular of November 25, 2026.
CERT_IN = """
    CIRCULAR
    IFSCA-CSD/MSC/05/2026-DCS November 25, 2026
    To,
    All Regulated Entities in the IFSCs
    Dear Madam/Sir,
    Sub: Adherence to CERT-In advisories
    1. As amended vide circular IFSCA-CSD/MSC/1/2026-DCS dated March 10, 2026.
    2. All REs shall:
    a) Put in place a mechanism for the timely receipt of advisories.
    b) Assess each advisory.
    3. This Circular shall come into force with immediate effect.
    Yours faithfully
    """


def read(text: str) -> Circular:
    return parse(clean_lines(dedent(text)))


def screen(circular: Circular, width: int = 64, full: bool = False) -> str:
    console = Console(file=io.StringIO(), width=width, color_system=None)
    console.print(show_circular(circular, source="cert-in.pdf", full=full))
    return "\n".join(line.rstrip() for line in console.file.getvalue().splitlines())


def test_shows_a_card_of_facts_then_one_line_per_paragraph() -> None:
    # Long paragraphs are cut to fit and end in "…". --full shows the rest.
    assert screen(read(CERT_IN)) == dedent("""\
        ╭─  ✓ IFSCA circular  ─────────────────────────────────────────╮
        │                                                              │
        │  Adherence to CERT-In advisories                             │
        │                                                              │
        │  Number    IFSCA-CSD/MSC/05/2026-DCS                         │
        │  Date      25 November 2026                                  │
        │  For       All Regulated Entities in the IFSCs               │
        │  In force  ✓ with immediate effect                           │
        │                                                              │
        ╰──────────────────────────────────────────────── cert-in.pdf ─╯

        3 paragraphs ───────────────────────────────────────────────────

        1  As amended vide circular IFSCA-CSD/MSC/1/2026-DCS dated Marc…
        2  All REs shall: a) Put in place a mechanism for the timely re…
        3  This Circular shall come into force with immediate effect.

        Add --full to read every paragraph.""")


def test_full_shows_every_paragraph_whole() -> None:
    # Each point gets its own line, and long lines wrap under their own text.
    assert screen(read(CERT_IN), full=True) == dedent("""\
        ╭─  ✓ IFSCA circular  ─────────────────────────────────────────╮
        │                                                              │
        │  Adherence to CERT-In advisories                             │
        │                                                              │
        │  Number    IFSCA-CSD/MSC/05/2026-DCS                         │
        │  Date      25 November 2026                                  │
        │  For       All Regulated Entities in the IFSCs               │
        │  In force  ✓ with immediate effect                           │
        │                                                              │
        ╰──────────────────────────────────────────────── cert-in.pdf ─╯

        3 paragraphs ───────────────────────────────────────────────────

        1  As amended vide circular IFSCA-CSD/MSC/1/2026-DCS dated March
           10, 2026.

        2  All REs shall:
           a) Put in place a mechanism for the timely receipt of
              advisories.
           b) Assess each advisory.

        3  This Circular shall come into force with immediate effect.""")


# Two kinds of deadline: one counts from an event, one from the circular's date.
WITH_DEADLINES = """
    CIRCULAR
    IFSCA-CSD/MSC/05/2026-DCS November 25, 2026
    To,
    All Regulated Entities in the IFSCs
    Dear Madam/Sir,
    Sub: Adherence to CERT-In advisories
    1. REs shall report to the Authority within 45 days from the end of each quarter.
    2. REs shall put in place the mechanism referred to in para 4(a) above within
    thirty (30) days from the date of this circular.
    Yours faithfully
    """


def deadlines_block(shown: str) -> str:
    """Just the deadlines, from their heading to the paragraphs' heading."""
    lines = shown.splitlines()
    start = next(at for at, line in enumerate(lines) if "deadlines ─" in line)
    end = next(at for at, line in enumerate(lines) if "paragraphs ─" in line)
    return "\n".join(lines[start:end]).rstrip()


def test_shows_each_deadline_with_its_date_above_the_paragraphs() -> None:
    assert deadlines_block(screen(read(WITH_DEADLINES))) == dedent("""\
        2 deadlines ────────────────────────────────────────────────────

        1  No fixed date     within 45 days from the end of each quarter
        2  25 December 2026  within thirty (30) days from the date of t…""")


def test_full_says_how_each_date_was_worked_out() -> None:
    assert deadlines_block(screen(read(WITH_DEADLINES), full=True)) == dedent("""\
        2 deadlines ────────────────────────────────────────────────────

        1  No fixed date     within 45 days from the end of each quarter
                             Counts from an event, so there's no fixed
                             date.

        2  25 December 2026  within thirty (30) days from the date of
                             this circular
                             30 days after the circular's date, 25
                             November 2026.""")


def test_leaves_out_the_deadlines_when_there_are_none() -> None:
    assert "deadline" not in screen(read(CERT_IN))


def test_says_not_found_and_why() -> None:
    circular = read("""
        CIRCULAR
        F. No. 496/IFSCA/FC/SLF/2022-23/001 August 16, 2022
        Framework for Ship Leasing
        """)
    shown = screen(circular, width=120)

    assert "No subject found  There's no 'Subject' label" in shown
    assert "For       Not found  There's no 'To' line" in shown
    assert "In force  Not found  There's no line saying when it comes into force." in shown
    assert "No paragraphs" in shown
    assert "Add --full" not in shown  # there's nothing more to show


def test_shows_a_note_when_paragraph_one_has_no_number() -> None:
    circular = read("""
        Sub: Framework for Ship Leasing
        2. As per the Finance Company Regulations, ship leasing is permitted.
        """)
    assert "Note  Paragraph 1 isn't numbered" in screen(circular, width=120)


def test_lists_each_recipient_when_there_are_several() -> None:
    circular = read("""
        To,
        All Stock Exchanges in the IFSC;
        All Clearing Corporations in the IFSC;
        The Depository in the IFSC
        Madam/Sir,
        """)
    shown = screen(circular)

    assert "For       • All Stock Exchanges in the IFSC" in shown
    assert "          • All Clearing Corporations in the IFSC" in shown
    assert "          • The Depository in the IFSC" in shown


def test_prints_square_brackets_exactly_as_written() -> None:
    # rich would read "[bold]" as a style. Text from a circular must never be read that way.
    circular = read("""
        Sub: Changes to [Annexure I] and [bold] text
        1. Refer to [para 3] above.
        """)
    shown = screen(circular, full=True)

    assert "Changes to [Annexure I] and [bold] text" in shown
    assert "Refer to [para 3] above." in shown


def test_colours_dates_and_references() -> None:
    text = highlight("vide circular IFSCA-CSD/MSC/1/2026-DCS dated March 10, 2026.")
    coloured = {(text.plain[span.start : span.end], span.style) for span in text.spans}

    assert coloured == {
        ("IFSCA-CSD/MSC/1/2026-DCS", theme.REFERENCE),
        ("March 10, 2026", theme.DATE),
    }
