"""The circular-reader command: reads what you typed and runs it.

circular-reader read circular.pdf           # for a person to read
circular-reader read circular.pdf --full    # every paragraph in full
circular-reader read circular.pdf --json    # for code to use
"""

import argparse
import json
import logging
from importlib.metadata import version
from pathlib import Path

from pypdf.errors import PyPdfError
from rich.console import Console
from rich.text import Text

from circular_reader.cli import theme
from circular_reader.cli.view import show_circular
from circular_reader.parse import parse
from circular_reader.pdf import NoTextError, read_lines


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
    return parser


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
