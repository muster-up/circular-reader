"""Running `circular-reader`, the way you would in a terminal."""

import json
from pathlib import Path
from textwrap import dedent

import pytest
from pypdf import PdfWriter

from circular_reader.cli import main
from circular_reader.pdf import clean_lines
from circular_reader.sources.ifsca import SourceError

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


def lines(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.splitlines())


def test_fetch_lists_the_newest_circulars(ifsca_site, capsys, monkeypatch) -> None:
    monkeypatch.setenv("COLUMNS", "80")

    assert main(["fetch"]) == 0

    assert lines(capsys.readouterr().out) == dedent("""\
        IFSCA circulars ────────────────────────────────────────────────────────────────

        11 December 2026  Clarification regarding approval requirement on Overseas Dire…
        27 November 2026  Guidelines on critical issues to be discussed during the meet…
        25 November 2026  Adherence to advisories and vulnerability notes issued by the…
        20 May 2026       Framework for Ship Leasing, updated as on May 20, 2026

        The 4 newest of 4. --since shows older ones, --download saves the PDFs.""")


def test_fetch_since_a_date(ifsca_site, capsys) -> None:
    assert main(["fetch", "--since", "2026-11-26"]) == 0
    shown = capsys.readouterr().out

    assert "27 November 2026" in shown
    assert "25 November 2026" not in shown
    assert "2 circulars since 26 November 2026, out of 4." in shown


def test_fetch_since_a_date_with_nothing_new(ifsca_site, capsys) -> None:
    assert main(["fetch", "--since", "2027-01-01"]) == 0
    assert "No circulars since 1 January 2027." in capsys.readouterr().out


def test_fetch_downloads_each_pdf_only_once(ifsca_site, tmp_path: Path, capsys) -> None:
    folder = tmp_path / "pdfs"

    assert main(["fetch", "--since", "2026-11-26", "--download", str(folder)]) == 0
    first = capsys.readouterr().out
    assert main(["fetch", "--since", "2026-11-26", "--download", str(folder)]) == 0
    second = capsys.readouterr().out

    assert "✓ Saved  Clarification regarding approval requirement" in first
    assert f"Saved 2 PDFs in {folder}." in first
    assert f"Nothing new. All 2 PDFs were already in {folder}." in second
    assert len(list(folder.iterdir())) == 2
    # The list twice, and each PDF once.
    assert len(ifsca_site) == 4


def test_fetch_json_gives_plain_values_for_code(ifsca_site, capsys) -> None:
    assert main(["fetch", "--since", "2026-12-01", "--json"]) == 0

    assert json.loads(capsys.readouterr().out) == [
        {
            "ifsca_id": 985,
            "title": "Clarification regarding approval requirement on Overseas Direct Investment "
            "made in Capital Market Intermediaries",
            "published": "2026-12-11",
            "pdf_url": "https://ifsca.gov.in/CommonDirect/DownloadFile?"
            "id=fc2cfb582037f82d92801abc7778f04d&fileName=Circular_Clarification_regarding_"
            "approval_requirement_on_Overseas_Direct_Investment_made_in_Capital_Market_"
            "Intermediaries__20261211_0629.pdf",
            "file_name": "Circular_Clarification_regarding_approval_requirement_on_Overseas_"
            "Direct_Investment_made_in_Capital_Market_Intermediaries__20261211_0629.pdf",
        }
    ]


def test_fetch_when_ifscas_site_cant_be_reached(monkeypatch, capsys, narrow_terminal) -> None:
    def unreachable(url: str) -> bytes:
        raise SourceError("Can't reach ifsca.gov.in. Check your connection and try again.")

    monkeypatch.setattr("circular_reader.sources.ifsca.get", unreachable)

    assert main(["fetch"]) == 1
    assert capsys.readouterr().err == (
        "Error  Can't reach ifsca.gov.in. Check your connection and try again.\n"
    )


@pytest.mark.parametrize(
    ("argv", "says"),
    [
        (
            ["fetch", "--since", "25-11-2026"],
            "'25-11-2026' isn't a date. Write it like 2026-11-01.",
        ),
        (["fetch", "--json", "--download", "pdfs"], "not allowed with argument --json"),
    ],
)
def test_fetch_says_what_is_wrong_with_its_options(argv, says, capsys) -> None:
    with pytest.raises(SystemExit) as stop:
        main(argv)

    assert stop.value.code == 2
    assert says in capsys.readouterr().err


def test_fetch_download_with_nothing_to_save(ifsca_site, tmp_path: Path, capsys) -> None:
    folder = tmp_path / "pdfs"

    assert main(["fetch", "--since", "2027-01-01", "--download", str(folder)]) == 0

    assert "No circulars since 1 January 2027." in capsys.readouterr().out
    assert not folder.exists()
    assert len(ifsca_site) == 1  # only the list


def test_fetch_download_says_when_the_one_pdf_is_there(ifsca_site, tmp_path: Path, capsys) -> None:
    folder = tmp_path / "pdfs"
    main(["fetch", "--since", "2026-12-01", "--download", str(folder)])
    capsys.readouterr()

    main(["fetch", "--since", "2026-12-01", "--download", str(folder)])

    assert f"Nothing new. The PDF was already in {folder}." in capsys.readouterr().out
