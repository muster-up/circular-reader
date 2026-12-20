from pathlib import Path

import pytest
from pypdf import PdfWriter

from circular_reader.pdf import NoTextError, clean_lines, read_lines


def test_squeezes_spaces_and_trims_each_line() -> None:
    text = "  F. No.  IFSCA-CMIR/63/2026-CMIR          December 11, 2026  "
    assert clean_lines(text) == ["F. No. IFSCA-CMIR/63/2026-CMIR December 11, 2026"]


def test_drops_page_numbers_even_mid_paragraph() -> None:
    text = "\n".join(
        [
            "Page 1 of 4",
            "CIRCULAR",
            "3. The Guidelines require the MIIs to",
            "",
            "Page 2 of 4",
            "",
            "report cyber incidents to CERT-In.",
            "14 | P a g e",
            "4. Accordingly,",
        ]
    )
    assert clean_lines(text) == [
        "CIRCULAR",
        "3. The Guidelines require the MIIs to",
        "",
        "report cyber incidents to CERT-In.",
        "4. Accordingly,",
    ]


def test_keeps_one_blank_line_between_blocks() -> None:
    text = "\n\nTo\n\n\n\nAll Regulated Entities\n \n\n"
    assert clean_lines(text) == ["To", "", "All Regulated Entities"]


def test_a_pdf_without_text_says_so(tmp_path: Path) -> None:
    # A blank page stands in for a scanned circular: there's no text layer to read.
    path = tmp_path / "scan.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=595, height=842)
    writer.write(path)

    with pytest.raises(NoTextError, match="scanned image"):
        read_lines(path)
