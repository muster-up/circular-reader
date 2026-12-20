"""How a circular looks in the terminal.

A card with the facts comes first, then the deadlines, then the paragraphs. Each
deadline and paragraph gets one line, cut short to fit. With `full=True`, they're
shown whole instead: each deadline with how its date was worked out, and each
paragraph with its lettered points on lines of their own.
"""

import re

from rich import box
from rich.console import Group, RenderableType
from rich.constrain import Constrain
from rich.panel import Panel
from rich.rule import Rule
from rich.table import Table
from rich.text import Text

from circular_reader.circular import Circular, Deadline, Paragraph, join_lines
from circular_reader.cli import theme
from circular_reader.dates import find_dates, long_date
from circular_reader.parse import POINT

# Lines longer than this get hard to read, even in a wide terminal.
MAX_WIDTH = 100

# Only used to colour references. Finding which circulars a circular refers to is
# a step of its own, planned in mentions.py.
_REFERENCE = re.compile(r"IFSCA[-/][\w/().-]*\w")


def show_circular(
    circular: Circular, source: str | None = None, full: bool = False
) -> RenderableType:
    """Everything the reader found, ready to print.

    `source` is the file it came from, shown in the corner of the card. `full`
    shows every paragraph whole, instead of one line each.
    """
    parts: list[RenderableType] = [_card(circular, source), Text()]
    if circular.deadlines:
        parts += [_deadlines(circular, full), Text()]
    parts.append(_paragraphs(circular, full))
    if circular.paragraphs and not full:
        parts += [Text(), Text("Add --full to read every paragraph.", style=theme.QUIET)]
    return Constrain(Group(*parts), width=MAX_WIDTH)


def highlight(text: str) -> Text:
    """The text with its dates and IFSCA references coloured, so they're easy to spot."""
    result = Text(text)
    for found in find_dates(text):
        result.stylize(theme.DATE, found.start, found.end)
    for reference in _REFERENCE.finditer(text):
        result.stylize(theme.REFERENCE, reference.start(), reference.end())
    return result


def _card(circular: Circular, source: str | None) -> Panel:
    if circular.subject:
        heading = Text(circular.subject, style=theme.SUBJECT)
    else:
        heading = _not_found(circular.missing.get("subject"), label="No subject found")

    # A small badge in Muster's colours: the mint tick on the navy tile.
    badge = Text.assemble((" ✓ ", theme.BADGE_TICK), ("IFSCA circular ", theme.BADGE_TEXT))
    return Panel(
        Group(heading, Text(), _facts(circular)),
        title=badge,
        title_align="left",
        subtitle=Text(source, style=theme.QUIET) if source else None,
        subtitle_align="right",
        border_style=theme.FRAME,
        box=box.ROUNDED,
        padding=(1, 2),
    )


def _facts(circular: Circular) -> Table:
    """The facts in two columns, with a label on the left."""
    number = Text(circular.number, style=theme.NUMBER) if circular.number else None
    date = Text(long_date(circular.date)) if circular.date else None
    to = _recipients(circular.to) if circular.to else None
    in_force = Text(f"✓ {circular.in_force}", style=theme.IN_FORCE) if circular.in_force else None

    table = Table.grid(padding=(0, 2))
    table.add_column(style=theme.LABEL, no_wrap=True)
    table.add_column()
    for label, value, name in [
        ("Number", number, "number"),
        ("Date", date, "date"),
        ("For", to, "to"),
        ("In force", in_force, "in_force"),
    ]:
        table.add_row(label, value if value is not None else _not_found(circular.missing.get(name)))
    return table


def _recipients(names: tuple[str, ...]) -> RenderableType:
    """One name as it is. Several names as a list, so you can see where each one ends."""
    if len(names) == 1:
        return Text(names[0])
    table = Table.grid(padding=(0, 1))
    table.add_column(style=theme.QUIET, no_wrap=True)
    table.add_column()
    for name in names:
        table.add_row("•", Text(name))
    return table


def _paragraphs(circular: Circular, full: bool) -> RenderableType:
    count = len(circular.paragraphs)
    heading = "No paragraphs" if count == 0 else f"{count} paragraph{'' if count == 1 else 's'}"
    parts: list[RenderableType] = [
        Rule(Text(heading, style=theme.QUIET), align="left", style=theme.RULE)
    ]

    note = circular.missing.get("paragraphs")
    if note:
        parts.append(Text.assemble(("Note  ", theme.NOTE), note))

    table = _numbered_grid(circular)
    if full:
        table.add_column(ratio=1)
        for paragraph in circular.paragraphs:
            table.add_row("", "")  # a blank line above each paragraph
            table.add_row(paragraph.number, _paragraph_text(paragraph))
    else:
        # One line each. Text that doesn't fit ends in "…".
        table.add_column(ratio=1, no_wrap=True, overflow="ellipsis")
        if circular.paragraphs:
            table.add_row("", "")
        for paragraph in circular.paragraphs:
            table.add_row(paragraph.number, highlight(paragraph.text))
    parts.append(table)
    return Group(*parts)


def _deadlines(circular: Circular, full: bool) -> RenderableType:
    """Each deadline: its paragraph, its date if there is one, and the circular's words."""
    count = len(circular.deadlines)
    heading = f"{count} deadline{'' if count == 1 else 's'}"

    table = _numbered_grid(circular)
    table.add_column(no_wrap=True)
    if full:
        # The rule under each one says how its date was worked out, or why there isn't one.
        table.add_column(ratio=1)
        for deadline in circular.deadlines:
            table.add_row("", "", "")
            words = Group(highlight(deadline.words), Text(deadline.rule, style=theme.QUIET))
            table.add_row(deadline.paragraph, _due(deadline), words)
    else:
        table.add_column(ratio=1, no_wrap=True, overflow="ellipsis")
        table.add_row("", "", "")
        for deadline in circular.deadlines:
            table.add_row(deadline.paragraph, _due(deadline), highlight(deadline.words))
    return Group(Rule(Text(heading, style=theme.QUIET), align="left", style=theme.RULE), table)


def _due(deadline: Deadline) -> Text:
    if deadline.due is None:
        return Text("No fixed date", style=theme.QUIET)
    return Text(long_date(deadline.due), style=theme.DUE)


def _numbered_grid(circular: Circular) -> Table:
    """A grid that starts with a column of paragraph numbers.

    The column is as wide as the widest number, so the deadlines and the
    paragraphs line up. The last column takes the room that's left.
    """
    number_width = max((len(p.number) for p in circular.paragraphs), default=1)
    table = Table.grid(padding=(0, 2), expand=True)
    table.add_column(
        justify="right", style=theme.PARAGRAPH_NUMBER, no_wrap=True, min_width=number_width
    )
    return table


def _paragraph_text(paragraph: Paragraph) -> RenderableType:
    """The paragraph's text, with each lettered point on a line of its own."""
    lead, *points = _split_at_points(paragraph.lines)
    if not points:
        return highlight(lead)

    table = Table.grid(padding=(0, 1))
    table.add_column(style=theme.POINT, no_wrap=True)
    table.add_column()
    for point in points:
        marker = POINT.match(point)
        end = marker.end() if marker else 0
        table.add_row(point[:end].rstrip(), highlight(point[end:]))
    return Group(highlight(lead), table)


def _split_at_points(lines: tuple[str, ...]) -> list[str]:
    """The paragraph as running text, split where a point like "a)" or "(iv)" starts."""
    parts: list[list[str]] = []
    for line in lines:
        if parts and not POINT.match(line):
            parts[-1].append(line)
        else:
            parts.append([line])
    return [join_lines(part) for part in parts]


def _not_found(reason: str | None, label: str = "Not found") -> Text:
    return Text.assemble((label, theme.NOT_FOUND), (f"  {reason}" if reason else "", theme.REASON))
