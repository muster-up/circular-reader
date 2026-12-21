"""IFSCA's own list of circulars, from ifsca.gov.in.

IFSCA's Circulars page fills its table from one JSON request, and that request
returns every circular IFSCA has published, each with its title, date and PDF.
We ask for the list once, and download PDFs one at a time, a second apart, so we
never put load on IFSCA's site.
"""

import datetime as dt
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path
from typing import Any

# "wF6kttc1JR8=" is the Circulars category on IFSCA's Legal page. Other
# categories, like Regulations, have ids of their own.
LIST_URL = "https://ifsca.gov.in/Legal/GetLegalData?" + urllib.parse.urlencode(
    {
        "PageNumber": 1,
        "PageSize": 1000,
        "EncryptedId": "wF6kttc1JR8=",
        "SearchText": "",
        "DateFrom": "",
        "DateTo": "",
        "AIlistType": "",
    }
)
_PDF_URL = "https://ifsca.gov.in/CommonDirect/DownloadFile?id={id}&fileName={name}"

PAUSE = 1.0  # seconds between downloads
_TIMEOUT = 60  # seconds
_CHANGED = "IFSCA's list came back in a shape the reader doesn't know. The site may have changed."
# Anything that isn't safe in a file name, like "/" or a space.
_UNSAFE = re.compile(r"[^\w.-]")


class SourceError(Exception):
    """IFSCA's site couldn't be reached, or sent something unexpected."""


@dataclass(frozen=True)
class Listing:
    """One circular in IFSCA's list. `ifsca_id` is the number IFSCA's list gives it."""

    ifsca_id: int
    title: str
    published: dt.date
    file_id: str
    file_name: str

    @property
    def pdf_url(self) -> str:
        return _PDF_URL.format(
            id=urllib.parse.quote(self.file_id), name=urllib.parse.quote(self.file_name)
        )

    def as_dict(self) -> dict[str, str | int]:
        """The listing as plain values, ready to save as JSON."""
        return {
            "ifsca_id": self.ifsca_id,
            "title": self.title,
            "published": self.published.isoformat(),
            "pdf_url": self.pdf_url,
            "file_name": self.file_name,
        }


def list_circulars() -> list[Listing]:
    """Every circular IFSCA has published, newest first."""
    try:
        data = json.loads(get(LIST_URL))
    except json.JSONDecodeError as error:
        raise SourceError(_CHANGED) from error
    return read_list(data)


def read_list(data: Any) -> list[Listing]:
    """The circulars in IFSCA's JSON, newest first. `data` is the JSON as json.loads gives it."""
    try:
        rows = data["data"]["LegalMasterModelList"]
        listings = [
            Listing(
                ifsca_id=int(row["LegalId"]),
                title=" ".join(row["Title"].split()),
                published=dt.datetime.strptime(row["PublishDate"], "%d/%m/%Y").date(),
                file_id=row["PhotoFileID"],
                file_name=row["PhotoFileName"],
            )
            for row in rows
        ]
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise SourceError(_CHANGED) from error
    # IFSCA sends them newest first already. Sorting keeps that true if it ever stops.
    return sorted(listings, key=lambda listing: listing.published, reverse=True)


def pdf_path(listing: Listing, folder: Path) -> Path:
    """Where the circular's PDF goes: IFSCA's own file name, made safe to save."""
    name = _UNSAFE.sub("_", Path(listing.file_name).name)
    if not name.lower().endswith(".pdf"):
        name += ".pdf"
    return folder / name


def download(listing: Listing, path: Path) -> None:
    """Save the circular's PDF at `path`, after a short pause."""
    time.sleep(PAUSE)
    content = get(listing.pdf_url)
    if not content.startswith(b"%PDF"):
        raise SourceError(f"ifsca.gov.in didn't send a PDF for {listing.file_name}.")

    # Write to a side file first, so a broken download never looks like a finished one.
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".part")
    partial.write_bytes(content)
    partial.replace(path)


def get(url: str) -> bytes:
    """Download one URL. The tests swap this out, so they never touch the internet."""
    user_agent = (
        f"circular-reader/{version('circular-reader')} "
        "(+https://github.com/muster-up/circular-reader)"
    )
    request = urllib.request.Request(url, headers={"User-Agent": user_agent})
    try:
        with urllib.request.urlopen(request, timeout=_TIMEOUT) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        raise SourceError(
            f"ifsca.gov.in answered with an error ({error.code}). Try again later."
        ) from error
    except (urllib.error.URLError, TimeoutError) as error:
        raise SourceError(
            "Can't reach ifsca.gov.in. Check your connection and try again."
        ) from error
