"""Running `circular-reader`, the way you would in a terminal."""

import json
from pathlib import Path
from textwrap import dedent

import pytest
from pypdf import PdfWriter

from circular_reader.cli import main
from circular_reader.pdf import clean_lines

CIRCULAR = """
    CIRCULAR
    IFSCA-CSD/MSC/05/2026-DCS November 25, 2026
    To,
    All Regulated Entities in the IFSCs
    Dear Madam/Sir,
    Sub: Adherence to CERT-In advisories
    1. CERT-In regularly issues advisories.
    2. All REs shall:
    a) Put in place a mechanism for the timely receipt of advisories.
    b) Assess each advisory.
    3. This Circular shall come into force with immediate effect.
    4. REs shall put in place the mechanism within thirty (30) days from the date of this circular.
    Yours faithfully
    """


@pytest.fixture
def a_circular(monkeypatch: pytest.MonkeyPatch) -> None:
    """Any PDF the command opens reads as the excerpt above."""
    monkeypatch.setattr(
        "circular_reader.cli.command.read_lines", lambda path: clean_lines(dedent(CIRCULAR))
    )


def test_read_shows_the_circular(a_circular, capsys) -> None:
    assert main(["read", "cert-in.pdf"]) == 0
    shown = capsys.readouterr().out

    assert "Adherence to CERT-In advisories" in shown
    assert "IFSCA-CSD/MSC/05/2026-DCS" in shown
    assert "cert-in.pdf" in shown
    assert "25 December 2026" in shown  # paragraph 4's deadline


def test_read_full_shows_every_paragraph_whole(a_circular, capsys) -> None:
    assert main(["read", "cert-in.pdf", "--full"]) == 0
    shown = capsys.readouterr().out

    assert "a) Put in place a mechanism for the timely receipt of advisories." in shown
    assert "Add --full" not in shown


def test_read_has_no_colour_codes_when_saved_to_a_file(a_circular, capsys) -> None:
    # Under pytest the output isn't a terminal, just like `circular-reader read x.pdf > out.txt`.
    main(["read", "cert-in.pdf"])
    assert "\033[" not in capsys.readouterr().out


def test_read_json_gives_plain_values_for_code(a_circular, capsys) -> None:
    assert main(["read", "cert-in.pdf", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)

    assert data == {
        "number": "IFSCA-CSD/MSC/05/2026-DCS",
        "date": "2026-11-25",
        "to": ["All Regulated Entities in the IFSCs"],
        "subject": "Adherence to CERT-In advisories",
        "in_force": "with immediate effect",
        "paragraphs": [
            {"number": "1", "text": "CERT-In regularly issues advisories."},
            {
                "number": "2",
                "text": "All REs shall: a) Put in place a mechanism for the timely receipt "
                "of advisories. b) Assess each advisory.",
            },
            {
                "number": "3",
                "text": "This Circular shall come into force with immediate effect.",
            },
            {
                "number": "4",
                "text": "REs shall put in place the mechanism within thirty (30) days from "
                "the date of this circular.",
            },
        ],
        "deadlines": [
            {
                "paragraph": "4",
                "words": "within thirty (30) days from the date of this circular",
                "due": "2026-12-25",
                "rule": "30 days after the circular's date, 25 November 2026.",
            }
        ],
        "missing": {},
    }


def test_a_file_that_does_not_exist(capsys) -> None:
    assert main(["read", "nope.pdf"]) == 1
    assert capsys.readouterr().err == "Error  Can't find nope.pdf.\n"


def test_a_scanned_pdf(tmp_path: Path, capsys, narrow_terminal) -> None:
    # A blank page stands in for a scan: there's no text in it to read.
    scan = tmp_path / "scan.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=595, height=842)
    writer.write(scan)

    assert main(["read", str(scan)]) == 1
    assert capsys.readouterr().err == (
        "Error  scan.pdf has no text to read. It's probably a scanned image.\n"
    )


def test_a_file_that_is_not_a_pdf(tmp_path: Path, capsys, caplog, narrow_terminal) -> None:
    notes = tmp_path / "notes.pdf"
    notes.write_text("just some notes")

    assert main(["read", str(notes)]) == 1
    # One whole line, even with a long path in a narrow terminal.
    assert capsys.readouterr().err == f"Error  Can't open {notes}. It doesn't look like a PDF.\n"
    # pypdf's own warnings about the file stay quiet, so the one error is all you see.
    assert [record for record in caplog.records if record.name.startswith("pypdf")] == []


def test_version(capsys) -> None:
    with pytest.raises(SystemExit) as stop:
        main(["--version"])

    assert stop.value.code == 0
    assert capsys.readouterr().out.strip() == "0.0.1"


def test_says_what_is_missing_when_no_command_is_given(capsys) -> None:
    with pytest.raises(SystemExit) as stop:
        main([])

    assert stop.value.code == 2
    assert "the following arguments are required: command" in capsys.readouterr().err
