"""Writing a circular as a file for ifsca-circulars."""

import datetime as dt
from importlib.metadata import version
from pathlib import Path
from textwrap import dedent

import pytest
import yaml

from circular_reader.circular import Circular
from circular_reader.parse import parse
from circular_reader.pdf import clean_lines
from circular_reader.sources.ifsca import Listing
from circular_reader.write import file_path, render, write

EXCERPT = """
    CIRCULAR
    IFSCA-CSD/MSC/05/2026-DCS November 25, 2026
    To,
    All Regulated Entities in the IFSCs
    Dear Madam/Sir,
    Sub: Adherence to CERT-In advisories
    1. CERT-In regularly issues advisories.
    2. REs shall put in place the mechanism within thirty (30) days from the date of this circular.
    3. REs shall answer within 7 days from receipt of a query from IFSCA.
    4. This Circular shall come into force with immediate effect.
    Yours faithfully
    """
LISTING = Listing(
    ifsca_id=978,
    title="Adherence to advisories and vulnerability notes issued by CERT-In",
    published=dt.date(2026, 11, 25),
    file_id="fc2cfb58",
    file_name="cert_in.pdf",
)
PDF = "https://ifsca.gov.in/CommonDirect/DownloadFile?id=fc2cfb58&fileName=cert_in.pdf"
SCANNED = "The PDF has no text to read. It's probably a scanned image."


def a_circular(excerpt: str = EXCERPT) -> Circular:
    return parse(clean_lines(dedent(excerpt)))


def facts(text: str) -> dict:
    """The YAML between the first two "---" lines, the way code reading the file sees it."""
    _, front, _ = text.split("---\n", 2)
    return yaml.safe_load(front)


def test_names_the_file_by_date_title_and_ifscas_id() -> None:
    assert file_path(LISTING, Path("data")) == Path(
        "data/2026/2026-11-25-adherence-to-advisories-and-vulnerability-notes-978.md"
    )


@pytest.mark.parametrize(
    ("title", "name"),
    [
        (
            "Amendment to the ‘Framework for Finance Company/Finance Unit’",
            "amendment-to-the-framework-for-finance-company",
        ),
        ("Fee structure: IBUs (2026)", "fee-structure-ibus-2026"),
        ("“”", "circular"),
    ],
)
def test_keeps_the_name_short_and_plain(title: str, name: str) -> None:
    listing = Listing(1, title, dt.date(2025, 6, 9), "1", "a.pdf")
    assert file_path(listing, Path(".")).name == f"2025-06-09-{name}-1.md"


def test_writes_the_facts_then_a_page_for_people() -> None:
    assert render(LISTING, a_circular()) == dedent(f"""\
        ---
        ifsca_id: 978
        title: "Adherence to advisories and vulnerability notes issued by CERT-In"
        published: 2026-11-25
        pdf: "{PDF}"
        number: "IFSCA-CSD/MSC/05/2026-DCS"
        date: 2026-11-25
        subject: "Adherence to CERT-In advisories"
        for:
          - "All Regulated Entities in the IFSCs"
        in_force: "with immediate effect"
        deadlines:
          - paragraph: "2"
            due: 2026-12-25
            words: "within thirty (30) days from the date of this circular"
            rule: "30 days after the circular's date, 25 November 2026."
          - paragraph: "3"
            due: null
            words: "within 7 days from receipt of a query from IFSCA"
            rule: "Counts from an event, so there's no fixed date."
        missing: {{}}
        reader: "{version("circular-reader")}"
        ---

        # Adherence to CERT-In advisories

        - **Number** IFSCA-CSD/MSC/05/2026-DCS
        - **Date** 25 November 2026
        - **For** All Regulated Entities in the IFSCs
        - **In force** with immediate effect

        ## Deadlines

        - **25 December 2026**. Paragraph 2 says "within thirty (30) days from the date of this circular". 30 days after the circular's date, 25 November 2026.
        - **No fixed date**. Paragraph 3 says "within 7 days from receipt of a query from IFSCA". Counts from an event, so there's no fixed date.

        [Read the circular on IFSCA's site]({PDF})
        """)  # noqa: E501 - the expected file, line for line


def test_facts_read_back_as_real_values() -> None:
    read_back = facts(render(LISTING, a_circular()))

    assert read_back["date"] == dt.date(2026, 11, 25)
    assert read_back["for"] == ["All Regulated Entities in the IFSCs"]
    assert read_back["deadlines"][0]["due"] == dt.date(2026, 12, 25)
    assert read_back["deadlines"][1]["due"] is None
    assert read_back["missing"] == {}


def test_never_copies_the_paragraphs() -> None:
    # The data repo links to IFSCA's PDF instead of copying the circular's text.
    assert "regularly issues advisories" not in render(LISTING, a_circular())


def test_text_with_quotes_colons_and_markdown_stays_exact() -> None:
    tricky = 'Sub: Fees: "Category *1*" [IBU] #2 \\ under_score'
    circular = a_circular(EXCERPT.replace("Sub: Adherence to CERT-In advisories", tricky))
    text = render(LISTING, circular)

    assert facts(text)["subject"] == 'Fees: "Category *1*" [IBU] #2 \\ under_score'
    assert '# Fees: "Category \\*1\\*" \\[IBU\\] #2 \\\\ under\\_score' in text


def test_says_what_it_couldnt_find() -> None:
    circular = a_circular(EXCERPT.replace("Sub: Adherence to CERT-In advisories\n", ""))
    text = render(LISTING, circular)

    assert facts(text)["subject"] is None
    assert facts(text)["missing"]["subject"] == circular.missing["subject"]
    assert f"# {LISTING.title}" in text  # IFSCA's own title stands in


def test_a_pdf_with_no_text_still_gets_a_file() -> None:
    text = render(LISTING, Circular.unread(SCANNED))

    assert facts(text) == {
        "ifsca_id": 978,
        "title": LISTING.title,
        "published": dt.date(2026, 11, 25),
        "pdf": PDF,
        "number": None,
        "date": None,
        "subject": None,
        "for": [],
        "in_force": None,
        "deadlines": [],
        "missing": {"text": SCANNED},
        "reader": version("circular-reader"),
    }
    assert text.endswith(
        f"# {LISTING.title}\n\n{SCANNED}\n\n[Read the circular on IFSCA's site]({PDF})\n"
    )


def test_writing_twice_gives_the_same_bytes(tmp_path: Path) -> None:
    path = write(LISTING, a_circular(), tmp_path)
    first = path.read_bytes()

    assert write(LISTING, a_circular(), tmp_path) == path
    assert path.read_bytes() == first
    assert path == tmp_path / "2026" / path.name
