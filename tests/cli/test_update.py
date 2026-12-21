"""Running `circular-reader update`, the way the daily job in ifsca-circulars will."""

import json
from pathlib import Path
from textwrap import dedent

import pytest

from circular_reader.cli import main
from circular_reader.pdf import NoTextError, clean_lines
from circular_reader.sources import ifsca

CIRCULAR = """
    CIRCULAR
    IFSCA/2026/01 November 25, 2026
    To,
    All Regulated Entities in the IFSCs
    Sub: A circular
    1. REs shall do this within thirty (30) days from the date of this circular.
    Yours faithfully
    """
# The two circulars in the saved list since 26 November 2026, oldest first.
GUIDELINES = "2026/2026-11-27-guidelines-on-critical-issues-to-be-discussed-979.md"
CLARIFICATION = "2026/2026-12-11-clarification-regarding-approval-requirement-on-985.md"


@pytest.fixture
def readable(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every PDF reads as the excerpt above."""
    monkeypatch.setattr(
        "circular_reader.cli.command.read_lines", lambda path: clean_lines(dedent(CIRCULAR))
    )


@pytest.fixture
def scanned(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every PDF is a scanned image, with no text."""

    def no_text(path: Path) -> list[str]:
        raise NoTextError(f"{path.name} has no text to read.")

    monkeypatch.setattr("circular_reader.cli.command.read_lines", no_text)


def files_in(folder: Path) -> list[str]:
    return sorted(str(path.relative_to(folder)) for path in folder.rglob("*.md"))


def saved_facts(folder: Path) -> dict[int, dict]:
    """circulars.json, by IFSCA's id."""
    return {
        entry["ifsca_id"]: entry for entry in json.loads((folder / "circulars.json").read_text())
    }


def downloads(asked: list[str]) -> int:
    return sum(url != ifsca.LIST_URL for url in asked)


def test_writes_a_file_for_each_circular(ifsca_site, readable, tmp_path: Path, capsys) -> None:
    assert main(["update", str(tmp_path), "--since", "2026-11-26"]) == 0
    shown = capsys.readouterr().out

    assert files_in(tmp_path) == [GUIDELINES, CLARIFICATION]
    assert "✓ Wrote  Guidelines on critical issues" in shown
    assert f"Wrote 2 files in {tmp_path}." in shown
    facts = saved_facts(tmp_path)
    assert list(facts) == [985, 979]
    assert facts[979]["file"] == GUIDELINES
    assert facts[979]["deadlines"][0]["paragraph"] == "1"


def test_downloads_only_circulars_without_a_file(
    ifsca_site, readable, tmp_path: Path, capsys
) -> None:
    main(["update", str(tmp_path), "--since", "2026-11-26"])
    (tmp_path / CLARIFICATION).unlink()
    capsys.readouterr()

    assert main(["update", str(tmp_path), "--since", "2026-11-26"]) == 0

    assert f"Wrote 1 file in {tmp_path}. 1 was already there." in capsys.readouterr().out
    assert downloads(ifsca_site) == 3  # 2 the first time, 1 the second


def test_does_nothing_when_every_file_is_there(
    ifsca_site, readable, tmp_path: Path, capsys
) -> None:
    main(["update", str(tmp_path), "--since", "2026-11-26"])
    capsys.readouterr()

    assert main(["update", str(tmp_path), "--since", "2026-11-26"]) == 0

    assert f"Nothing new. All 2 files were already in {tmp_path}." in capsys.readouterr().out
    assert downloads(ifsca_site) == 2


def test_rewrite_writes_every_file_again(ifsca_site, readable, tmp_path: Path, capsys) -> None:
    main(["update", str(tmp_path), "--since", "2026-11-26"])
    (tmp_path / GUIDELINES).write_text("an old format")
    capsys.readouterr()

    assert main(["update", str(tmp_path), "--since", "2026-11-26", "--rewrite"]) == 0

    assert f"Wrote 2 files in {tmp_path}." in capsys.readouterr().out
    assert (tmp_path / GUIDELINES).read_text().startswith("# A circular\n")
    assert downloads(ifsca_site) == 4  # without --pdfs, every PDF is downloaded again


def test_pdfs_folder_saves_downloading_them_again(ifsca_site, readable, tmp_path: Path) -> None:
    data, pdfs = tmp_path / "data", tmp_path / "pdfs"

    main(["update", str(data), "--since", "2026-11-26", "--pdfs", str(pdfs)])
    main(["update", str(data), "--since", "2026-11-26", "--pdfs", str(pdfs), "--rewrite"])

    assert len(list(pdfs.iterdir())) == 2
    assert downloads(ifsca_site) == 2


def test_a_scanned_pdf_still_gets_a_file(ifsca_site, scanned, tmp_path: Path, capsys) -> None:
    assert main(["update", str(tmp_path), "--since", "2026-12-01"]) == 0
    shown = capsys.readouterr().out

    assert "! Wrote  Clarification regarding approval requirement" in shown
    assert (
        "1 of them had no text to read, so their files hold only what IFSCA's list says." in shown
    )
    assert saved_facts(tmp_path)[985]["missing"] == {
        "text": "The PDF has no text to read. It's probably a scanned image."
    }


def test_no_circulars_since_the_date(ifsca_site, tmp_path: Path, capsys) -> None:
    assert main(["update", str(tmp_path), "--since", "2027-01-01"]) == 0
    assert capsys.readouterr().out == "No circulars since 1 January 2027.\n"
    assert files_in(tmp_path) == []


def test_needs_a_date_to_start_from(capsys) -> None:
    # Without one it would download all 424 circulars, back to 2016.
    with pytest.raises(SystemExit) as stop:
        main(["update", "data"])

    assert stop.value.code == 2
    assert "the following arguments are required: --since" in capsys.readouterr().err
