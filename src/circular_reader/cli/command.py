"""The circular-reader command: reads what you typed and runs it.

circular-reader read circular.pdf           # for a person to read
circular-reader read circular.pdf --full    # every paragraph in full
circular-reader read circular.pdf --json    # for code to use

circular-reader fetch                       # IFSCA's 10 newest circulars
circular-reader fetch --since 2026-11-01    # every one from that date on
circular-reader fetch --download pdfs       # and save their PDFs in a folder

circular-reader update ../ifsca-circulars --since 2026-01-01   # a page for each new circular
"""

import argparse
import datetime as dt
import json
import logging
import tempfile
from importlib.metadata import version
from pathlib import Path

from pypdf.errors import PyPdfError
from rich.console import Console
from rich.text import Text

from circular_reader.circular import Circular
from circular_reader.cli import theme
from circular_reader.cli.listings import show_done, show_listings, show_summary
from circular_reader.cli.view import show_circular
from circular_reader.dates import long_date
from circular_reader.parse import parse
from circular_reader.pdf import NoTextError, read_lines
from circular_reader.sources.ifsca import Listing, SourceError, download, list_circulars, pdf_path
from circular_reader.write import DataFolder

# How many circulars `fetch` shows when no date is given.
_NEWEST = 10


def main(argv: list[str] | None = None) -> int:
    """Run the command and give back its exit code: 0 if it worked, 1 if it couldn't."""
    args = _arguments().parse_args(argv)
    # pypdf warns about small faults in a PDF that it reads past anyway. They'd
    # only clutter the screen, and a PDF it can't read still gets a clear error.
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    return args.run(args)


def _arguments() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="circular-reader",
        description="Read IFSCA circulars into clean data you can check.",
    )
    parser.add_argument("--version", action="version", version=version("circular-reader"))
    commands = parser.add_subparsers(title="commands", metavar="command", required=True)

    read = commands.add_parser("read", help="show what the reader finds in a circular")
    read.add_argument("pdf", type=Path, help="the circular's PDF")
    read.add_argument("--full", action="store_true", help="show every paragraph in full")
    read.add_argument("--json", action="store_true", help="print JSON instead, for code to use")
    read.set_defaults(run=_read)

    fetch = commands.add_parser("fetch", help="list IFSCA's newest circulars, and save their PDFs")
    fetch.add_argument(
        "--since", type=_date, metavar="YYYY-MM-DD", help="every circular from this date on"
    )
    output = fetch.add_mutually_exclusive_group()
    output.add_argument("--download", type=Path, metavar="FOLDER", help="save the PDFs here")
    output.add_argument("--json", action="store_true", help="print JSON instead, for code to use")
    fetch.set_defaults(run=_fetch)

    update = commands.add_parser(
        "update", help="write a page for each circular, and circulars.json, for ifsca-circulars"
    )
    update.add_argument("folder", type=Path, help="the ifsca-circulars folder")
    update.add_argument(
        "--since",
        type=_date,
        required=True,
        metavar="YYYY-MM-DD",
        help="every circular from this date on",
    )
    update.add_argument(
        "--rewrite", action="store_true", help="write every file again, after a fix to the reader"
    )
    update.add_argument(
        "--pdfs", type=Path, metavar="FOLDER", help="keep the PDFs here, and reuse the ones there"
    )
    update.set_defaults(run=_update)
    return parser


def _date(text: str) -> dt.date:
    try:
        return dt.date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"'{text}' isn't a date. Write it like 2026-11-01."
        ) from None


def _read(args: argparse.Namespace) -> int:
    try:
        circular = parse(read_lines(args.pdf))
    except FileNotFoundError:
        return _fail(f"Can't find {args.pdf}.")
    except NoTextError as error:
        return _fail(str(error))
    except (PyPdfError, OSError):
        return _fail(f"Can't open {args.pdf}. It doesn't look like a PDF.")

    if args.json:
        print(json.dumps(circular.as_dict(), indent=2, ensure_ascii=False))
    else:
        _console().print(show_circular(circular, source=args.pdf.name, full=args.full))
    return 0


def _fetch(args: argparse.Namespace) -> int:
    try:
        everything = list_circulars()
    except SourceError as error:
        return _fail(str(error))

    if args.since:
        listings = [listing for listing in everything if listing.published >= args.since]
    else:
        listings = everything[:_NEWEST]

    if args.json:
        print(json.dumps([listing.as_dict() for listing in listings], indent=2, ensure_ascii=False))
        return 0
    console = _console()
    console.print(show_listings(listings, total=len(everything), since=args.since))
    if args.download and listings:
        console.print()
        return _download(listings, args.download, console)
    return 0


def _download(listings: list[Listing], folder: Path, console: Console) -> int:
    """Save each PDF the folder doesn't have yet. Run it again and it picks up where it stopped."""
    saved = 0
    for listing in listings:
        path = pdf_path(listing, folder)
        if path.exists():
            continue
        try:
            download(listing, path)
        except SourceError as error:
            return _fail(str(error))
        except OSError:
            return _fail(f"Can't save PDFs in {folder}.")
        console.print(show_done("Saved", listing))
        saved += 1
    # Kept on one line, like errors, so the folder's path stays whole.
    summary = show_summary("Saved", "PDF", saved, len(listings) - saved, folder)
    console.print(summary, soft_wrap=True)
    return 0


def _update(args: argparse.Namespace) -> int:
    """Write a page for each circular since the date. Only circulars without one
    are downloaded, unless --rewrite asks for every file to be written again."""
    try:
        everything = list_circulars()
    except SourceError as error:
        return _fail(str(error))
    listings = [listing for listing in everything if listing.published >= args.since]
    console = _console()
    if not listings:
        console.print(f"No circulars since {long_date(args.since)}.")
        return 0
    try:
        data = DataFolder(args.folder)
    except ValueError as error:
        return _fail(str(error))

    written = unread = 0
    # The PDFs go in a folder that's deleted at the end, unless --pdfs names one to keep.
    with tempfile.TemporaryDirectory() as scratch:
        pdfs = args.pdfs or Path(scratch)
        # Oldest first, so the files appear in the order IFSCA published them.
        for listing in reversed(listings):
            if data.has(listing) and not args.rewrite:
                continue
            pdf = pdf_path(listing, pdfs)
            try:
                if not pdf.exists():
                    download(listing, pdf)
            except SourceError as error:
                return _fail(str(error))
            except OSError:
                return _fail(f"Can't save PDFs in {pdfs}.")

            circular = _read_or_explain(pdf)
            try:
                data.write(listing, circular)
            except OSError:
                return _fail(f"Can't write files in {args.folder}.")
            console.print(show_done("Wrote", listing, unread="text" in circular.missing))
            written += 1
            unread += "text" in circular.missing

    summary = show_summary("Wrote", "file", written, len(listings) - written, args.folder)
    console.print(summary, soft_wrap=True)
    if unread:
        console.print(
            f"{unread} of them had no text to read, so their files hold only "
            "what IFSCA's list says.",
            style=theme.NOTE,
        )
    return 0


def _read_or_explain(pdf: Path) -> Circular:
    """The circular in the PDF. One that can't be read comes back empty, saying why."""
    try:
        return parse(read_lines(pdf))
    except NoTextError:
        return Circular.unread("The PDF has no text to read. It's probably a scanned image.")
    except (PyPdfError, OSError):
        return Circular.unread("The PDF couldn't be opened.")


def _fail(message: str) -> int:
    # soft_wrap keeps the message on one line, however narrow the terminal or long
    # the path, so it stays whole when it's copied or saved to a log.
    _console(stderr=True).print(Text.assemble(("Error  ", theme.ERROR), message), soft_wrap=True)
    return 1


def _console(stderr: bool = False) -> Console:
    # Markup and highlighting are off, so text from a circular, like "[see para 3]",
    # prints exactly as written. rich turns colour off by itself when the output
    # goes to a file, or when NO_COLOR is set.
    return Console(stderr=stderr, markup=False, highlight=False, emoji=False)
