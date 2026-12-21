"""How IFSCA's list of circulars, and the PDFs saved from it, look in the terminal."""

import datetime as dt
from pathlib import Path

from rich.console import Group, RenderableType
from rich.constrain import Constrain
from rich.rule import Rule
from rich.table import Table
from rich.text import Text

from circular_reader.cli import theme
from circular_reader.cli.view import MAX_WIDTH
from circular_reader.dates import long_date
from circular_reader.sources.ifsca import Listing


def show_listings(listings: list[Listing], total: int, since: dt.date | None) -> RenderableType:
    """The circulars, newest first, one line each: the date, then the title."""
    parts: list[RenderableType] = [
        Rule(Text("IFSCA circulars", style=theme.QUIET), align="left", style=theme.RULE),
        Text(),
    ]
    if listings:
        table = Table.grid(padding=(0, 2), expand=True)
        table.add_column(style=theme.LABEL, no_wrap=True)
        table.add_column(ratio=1, no_wrap=True, overflow="ellipsis")
        for listing in listings:
            table.add_row(long_date(listing.published), listing.title)
        parts += [table, Text()]

    if since is None:
        footer = (
            f"The {len(listings)} newest of {total}. "
            "--since shows older ones, --download saves the PDFs."
        )
    elif listings:
        footer = f"{_count(len(listings))} since {long_date(since)}, out of {total}."
    else:
        footer = f"No circulars since {long_date(since)}."
    parts.append(Text(footer, style=theme.QUIET))
    return Constrain(Group(*parts), width=MAX_WIDTH)


def show_saved(listing: Listing) -> RenderableType:
    """One line for each PDF as it's saved, with the circular's title cut to fit."""
    line = Table.grid(padding=(0, 2), expand=True)
    line.add_column(no_wrap=True)
    line.add_column(ratio=1, no_wrap=True, overflow="ellipsis")
    line.add_row(Text.assemble(("✓ ", theme.IN_FORCE), "Saved"), listing.title)
    return Constrain(line, width=MAX_WIDTH)


def show_download_summary(saved: int, already_there: int, folder: Path) -> Text:
    """One line at the end: how many PDFs were saved, and how many were there already."""
    if saved == 0 and already_there == 1:
        return Text(f"Nothing new. The PDF was already in {folder}.")
    if saved == 0:
        return Text(f"Nothing new. All {already_there} PDFs were already in {folder}.")
    message = f"Saved {saved} new PDF{'' if saved == 1 else 's'} in {folder}."
    if already_there:
        message += f" {already_there} {'was' if already_there == 1 else 'were'} already there."
    return Text(message)


def _count(n: int) -> str:
    return f"{n} circular" if n == 1 else f"{n} circulars"
