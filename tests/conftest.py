from pathlib import Path

import pytest

from circular_reader.sources import ifsca


@pytest.fixture
def saved_list() -> bytes:
    """4 real rows from IFSCA's list of circulars, December 2026, with the fields the
    reader uses. They're out of date order on purpose, and one title has a line break."""
    return (Path(__file__).parent / "sources" / "ifsca_list.json").read_bytes()


@pytest.fixture
def a_pdf() -> bytes:
    """A stand-in for a circular's PDF. Only its first bytes matter."""
    return b"%PDF-1.7\n% a stand-in for a circular's PDF\n"


@pytest.fixture
def ifsca_site(monkeypatch: pytest.MonkeyPatch, saved_list: bytes, a_pdf: bytes) -> list[str]:
    """A stand-in for ifsca.gov.in, so tests never touch the internet.

    It serves the saved list and the stand-in PDF, skips the pause between
    downloads, and gives back every URL asked for, in order.
    """
    asked: list[str] = []

    def get(url: str) -> bytes:
        asked.append(url)
        return saved_list if url == ifsca.LIST_URL else a_pdf

    monkeypatch.setattr(ifsca, "get", get)
    monkeypatch.setattr(ifsca, "PAUSE", 0)
    return asked
