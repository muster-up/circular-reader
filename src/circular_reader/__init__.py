"""Read IFSCA circulars into clean data you can check.

from circular_reader import parse, read_lines

circular = parse(read_lines("circular.pdf"))
"""

from circular_reader.circular import Circular, Deadline, Paragraph
from circular_reader.parse import parse
from circular_reader.pdf import NoTextError, read_lines

__all__ = ["Circular", "Deadline", "NoTextError", "Paragraph", "parse", "read_lines"]
