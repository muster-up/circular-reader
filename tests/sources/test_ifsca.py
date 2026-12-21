"""Reading IFSCA's list of circulars and saving their PDFs, without the internet."""

import datetime as dt
import io
import json
import urllib.error
import urllib.request
from importlib.metadata import version
from pathlib import Path

import pytest

from circular_reader.sources import ifsca
from circular_reader.sources.ifsca import (
    Listing,
    SourceError,
    download,
    list_circulars,
    pdf_path,
    read_list,
)

CERT_IN = Listing(
    ifsca_id=978,
    title=(
        "Adherence to advisories and vulnerability notes issued by the Indian Computer "
        "Emergency Response Team (CERT-In)"
    ),
    published=dt.date(2026, 11, 25),
    file_id="fc2cfb582037f82d92801abc770f5f9e",
    file_name=(
        "Adherence_to_advisories_and_vulnerability_notes_issued_by_the_Indian_Computer_"
        "Emergency_Response_Team__CERT_In__20261125_0641.pdf"
    ),
)


def test_lists_every_circular_newest_first(ifsca_site: list[str]) -> None:
    listings = list_circulars()

    assert [listing.published for listing in listings] == [
        dt.date(2026, 12, 11),
        dt.date(2026, 11, 27),
        dt.date(2026, 11, 25),
        dt.date(2026, 5, 20),
    ]
    assert listings[2] == CERT_IN


def test_asks_for_the_whole_list_in_one_request(ifsca_site: list[str]) -> None:
    list_circulars()

    assert ifsca_site == [ifsca.LIST_URL]
    assert "EncryptedId=wF6kttc1JR8%3D" in ifsca.LIST_URL  # the Circulars category
    assert "PageSize=1000" in ifsca.LIST_URL  # IFSCA had 424 in December 2026


def test_tidies_titles_with_extra_spaces_or_line_breaks(saved_list: bytes) -> None:
    titles = [listing.title for listing in read_list(json.loads(saved_list))]

    assert (
        "Guidelines on critical issues to be discussed during the meetings of Public Interest "
        "Directors of the Market Infrastructure Institutions"
    ) in titles


def test_links_to_the_pdf_on_ifscas_site() -> None:
    assert CERT_IN.pdf_url == (
        "https://ifsca.gov.in/CommonDirect/DownloadFile?id=fc2cfb582037f82d92801abc770f5f9e"
        f"&fileName={CERT_IN.file_name}"
    )
    odd = Listing(1, "Odd", dt.date(2026, 1, 1), "1", "A & B.pdf")
    assert odd.pdf_url.endswith("&fileName=A%20%26%20B.pdf")


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"data": []},
        {"data": {"LegalMasterModelList": [{"Title": "No date or file"}]}},
        {
            "data": {
                "LegalMasterModelList": [
                    {
                        "Title": "A date the other way round",
                        "PublishDate": "2026-11-25",
                        "PhotoFileID": "1",
                        "PhotoFileName": "a.pdf",
                    }
                ]
            }
        },
    ],
)
def test_says_when_the_list_has_changed_shape(data: object) -> None:
    with pytest.raises(SourceError, match="The site may have changed"):
        read_list(data)


def test_says_when_the_list_isnt_json(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ifsca, "get", lambda url: b"<html>Under maintenance</html>")

    with pytest.raises(SourceError, match="The site may have changed"):
        list_circulars()


def test_downloads_a_pdf_into_a_new_folder(
    ifsca_site: list[str], a_pdf: bytes, tmp_path: Path
) -> None:
    path = pdf_path(CERT_IN, tmp_path / "pdfs")

    download(CERT_IN, path)

    assert path.read_bytes() == a_pdf
    assert ifsca_site == [CERT_IN.pdf_url]
    assert [p.name for p in path.parent.iterdir()] == [path.name]  # no half-written file left


def test_refuses_a_download_that_isnt_a_pdf(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(ifsca, "get", lambda url: b"<html>Error</html>")
    monkeypatch.setattr(ifsca, "PAUSE", 0)
    path = pdf_path(CERT_IN, tmp_path)

    with pytest.raises(SourceError, match="didn't send a PDF"):
        download(CERT_IN, path)
    assert list(tmp_path.iterdir()) == []


def test_waits_a_second_before_each_download(
    monkeypatch: pytest.MonkeyPatch, a_pdf: bytes, tmp_path: Path
) -> None:
    waits: list[float] = []
    monkeypatch.setattr(ifsca, "get", lambda url: a_pdf)
    monkeypatch.setattr(ifsca.time, "sleep", waits.append)

    download(CERT_IN, tmp_path / "a.pdf")
    download(CERT_IN, tmp_path / "b.pdf")

    assert waits == [1.0, 1.0]


@pytest.mark.parametrize(
    ("file_name", "saved_as"),
    [
        ("../../outside.pdf", "outside.pdf"),
        ("folder/inside.pdf", "inside.pdf"),
        ("with space & more.pdf", "with_space___more.pdf"),
        ("no_extension", "no_extension.pdf"),
    ],
)
def test_keeps_saved_files_inside_the_folder(file_name: str, saved_as: str, tmp_path: Path) -> None:
    listing = Listing(1, "A circular", dt.date(2026, 1, 1), "1", file_name)
    assert pdf_path(listing, tmp_path) == tmp_path / saved_as


def test_names_itself_when_it_asks_ifscas_site(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[str | None] = []

    def urlopen(request: urllib.request.Request, timeout: float) -> io.BytesIO:
        sent.append(request.get_header("User-agent"))
        return io.BytesIO(b"{}")

    monkeypatch.setattr(ifsca.urllib.request, "urlopen", urlopen)
    ifsca.get(ifsca.LIST_URL)

    assert sent == [
        f"circular-reader/{version('circular-reader')} "
        "(+https://github.com/muster-up/circular-reader)"
    ]


@pytest.mark.parametrize(
    ("failure", "message"),
    [
        (urllib.error.URLError("no route"), "Can't reach ifsca.gov.in. Check your connection"),
        (TimeoutError(), "Can't reach ifsca.gov.in. Check your connection"),
        (
            urllib.error.HTTPError(ifsca.LIST_URL, 503, "Busy", None, None),
            r"answered with an error \(503\). Try again later.",
        ),
    ],
)
def test_explains_when_ifscas_site_fails(
    monkeypatch: pytest.MonkeyPatch, failure: Exception, message: str
) -> None:
    def urlopen(request: urllib.request.Request, timeout: float) -> io.BytesIO:
        raise failure

    monkeypatch.setattr(ifsca.urllib.request, "urlopen", urlopen)

    with pytest.raises(SourceError, match=message):
        ifsca.get(ifsca.LIST_URL)


@pytest.mark.network
def test_reads_ifscas_real_list_and_saves_a_real_pdf(tmp_path: Path) -> None:
    listings = list_circulars()

    assert len(listings) >= 424  # how many IFSCA had on 21 December 2026
    assert CERT_IN in listings
    assert listings == sorted(listings, key=lambda listing: listing.published, reverse=True)

    path = pdf_path(CERT_IN, tmp_path)
    download(CERT_IN, path)
    assert path.read_bytes().startswith(b"%PDF")
