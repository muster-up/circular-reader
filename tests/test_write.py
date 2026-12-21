"""Writing a circular as a file for ifsca-circulars."""

import datetime as dt
import json
from importlib.metadata import version
from pathlib import Path
from textwrap import dedent

import pytest

from circular_reader.circular import Circular
from circular_reader.parse import parse
from circular_reader.pdf import clean_lines
from circular_reader.sources.ifsca import Listing
from circular_reader.write import INDEX, DataFolder, facts, file_path, page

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


def test_writes_a_page_for_people() -> None:
    assert page(LISTING, a_circular()) == dedent(f"""\
        # Adherence to CERT-In advisories

        | | |
        | --- | --- |
        | **Number** | IFSCA-CSD/MSC/05/2026-DCS |
        | **Date** | 25 November 2026 |
        | **In force** | with immediate effect |

        ## Who it's for

        - All Regulated Entities in the IFSCs

        ## Deadlines

        | Due | Paragraph | The circular says | How the date was worked out |
        | --- | --- | --- | --- |
        | 25 December 2026 | 2 | "within thirty (30) days from the date of this circular" | 30 days after the circular's date, 25 November 2026. |
        | No fixed date | 3 | "within 7 days from receipt of a query from IFSCA" | Counts from an event, so there's no fixed date. |

        [Download the PDF]({PDF})
        """)  # noqa: E501 - the expected page, line for line


def test_keeps_the_facts_for_code() -> None:
    assert facts(LISTING, a_circular()) == {
        "ifsca_id": 978,
        "title": LISTING.title,
        "published": "2026-11-25",
        "number": "IFSCA-CSD/MSC/05/2026-DCS",
        "date": "2026-11-25",
        "subject": "Adherence to CERT-In advisories",
        "for": ["All Regulated Entities in the IFSCs"],
        "in_force": "with immediate effect",
        "deadlines": [
            {
                "paragraph": "2",
                "due": "2026-12-25",
                "words": "within thirty (30) days from the date of this circular",
                "rule": "30 days after the circular's date, 25 November 2026.",
            },
            {
                "paragraph": "3",
                "due": None,
                "words": "within 7 days from receipt of a query from IFSCA",
                "rule": "Counts from an event, so there's no fixed date.",
            },
        ],
        "missing": {},
        "file": "2026/2026-11-25-adherence-to-advisories-and-vulnerability-notes-978.md",
        "pdf": PDF,
        "reader": version("circular-reader"),
    }


def test_never_copies_the_paragraphs(tmp_path: Path) -> None:
    # The data repo links to IFSCA's PDF instead of copying the circular's text.
    DataFolder(tmp_path).write(LISTING, a_circular())

    for path in tmp_path.rglob("*.*"):
        assert "regularly issues advisories" not in path.read_text()


def test_markdown_and_table_characters_stay_exact() -> None:
    tricky = 'Sub: Fees: "Category *1*" [IBU] | #2 \\ under_score'
    circular = a_circular(EXCERPT.replace("Sub: Adherence to CERT-In advisories", tricky))

    assert facts(LISTING, circular)["subject"] == 'Fees: "Category *1*" [IBU] | #2 \\ under_score'
    assert page(LISTING, circular).startswith(
        '# Fees: "Category \\*1\\*" \\[IBU\\] \\| #2 \\\\ under\\_score\n'
    )


def test_says_what_it_couldnt_find() -> None:
    circular = a_circular(EXCERPT.replace("Sub: Adherence to CERT-In advisories\n", ""))

    assert facts(LISTING, circular)["subject"] is None
    assert facts(LISTING, circular)["missing"]["subject"] == circular.missing["subject"]
    assert page(LISTING, circular).startswith(f"# {LISTING.title}\n")  # IFSCA's title stands in


def test_a_circular_with_no_deadlines_says_so() -> None:
    circular = a_circular(
        EXCERPT.replace(" within thirty (30) days from the date of this circular", "").replace(
            " within 7 days from receipt of a query from IFSCA", ""
        )
    )

    assert "## Deadlines\n\nThe reader found none.\n" in page(LISTING, circular)


def test_a_pdf_with_no_text_still_gets_a_page() -> None:
    unread = Circular.unread(SCANNED)

    assert page(LISTING, unread) == f"# {LISTING.title}\n\n{SCANNED}\n\n[Download the PDF]({PDF})\n"
    assert facts(LISTING, unread)["missing"] == {"text": SCANNED}
    assert facts(LISTING, unread)["deadlines"] == []


def test_keeps_every_circular_in_circulars_json_newest_first(tmp_path: Path) -> None:
    older = Listing(890, "Ship Leasing", dt.date(2026, 5, 20), "ab12", "ship.pdf")
    DataFolder(tmp_path).write(LISTING, a_circular())
    DataFolder(tmp_path).write(older, Circular.unread(SCANNED))  # a new run reads what's there

    saved = json.loads((tmp_path / INDEX).read_text())

    assert [entry["ifsca_id"] for entry in saved] == [978, 890]
    assert DataFolder(tmp_path).has(LISTING)
    assert DataFolder(tmp_path).has(older)


def test_a_page_without_its_facts_counts_as_missing(tmp_path: Path) -> None:
    file_path(LISTING, tmp_path).parent.mkdir(parents=True)
    file_path(LISTING, tmp_path).write_text("an old page")

    assert not DataFolder(tmp_path).has(LISTING)


def test_says_when_circulars_json_cant_be_read(tmp_path: Path) -> None:
    (tmp_path / INDEX).write_text("not json")

    with pytest.raises(ValueError, match="Remove it and run update with --rewrite"):
        DataFolder(tmp_path)


def test_writing_twice_gives_the_same_bytes(tmp_path: Path) -> None:
    path = DataFolder(tmp_path).write(LISTING, a_circular())
    first = path.read_bytes(), (tmp_path / INDEX).read_bytes()

    assert DataFolder(tmp_path).write(LISTING, a_circular()) == path
    assert (path.read_bytes(), (tmp_path / INDEX).read_bytes()) == first
    assert path == tmp_path / "2026" / path.name
