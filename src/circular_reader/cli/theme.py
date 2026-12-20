"""The command's colours, kept in one place so the look stays the same everywhere.

They come from Muster's palette (https://musterup.in). Most terminals are dark and
some are light, so every colour used for text is a middle shade that stays
readable on both. Muster's own navy is too dark for text on a dark terminal, so
it only appears as a background, behind white.
"""

from rich.style import Style

# Muster's colours
NAVY = "#0f2f73"  # the logo's tile
MINT = "#4fd08b"  # the logo's tick
BLUE = "#4677d6"  # Muster's navy, lifted so it shows on dark terminals too
GREEN = "#1e8a4f"  # Muster's green
AMBER = "#b25e00"  # Muster's "patch" colour, for things that need a look
RED = "#d03b2b"

# The card around the facts
FRAME = Style(color=BLUE)
BADGE_TICK = Style(color=MINT, bgcolor=NAVY, bold=True)
BADGE_TEXT = Style(color="#ffffff", bgcolor=NAVY, bold=True)
LABEL = Style(color=GREEN)
SUBJECT = Style(bold=True)
NUMBER = Style(bold=True)
IN_FORCE = Style(color=GREEN)

# The paragraphs
RULE = Style(color=BLUE, dim=True)
PARAGRAPH_NUMBER = Style(color=BLUE, bold=True)
POINT = Style(color=BLUE)
DATE = Style(color=AMBER)
REFERENCE = Style(color=BLUE, underline=True)

# The deadlines
DUE = Style(color=AMBER, bold=True)

# What the reader couldn't find, and why
NOT_FOUND = Style(color=AMBER, bold=True)
REASON = Style(dim=True)
NOTE = Style(color=AMBER)

QUIET = Style(dim=True)
ERROR = Style(color=RED, bold=True)
