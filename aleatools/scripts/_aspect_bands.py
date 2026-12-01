"""Compute a centered canvas and fill its bands."""

from dataclasses import dataclass
from fractions import Fraction

from PIL import Image


@dataclass(frozen=True)
class BandLayout:
    size: tuple
    offset: tuple


def band_layout(size, ratio):
    width, height = size
    if Fraction(width, height) < ratio:
        width = int(height * ratio + Fraction(1, 2))
    else:
        height = int(width / ratio + Fraction(1, 2))
    return BandLayout((width, height), ((width - size[0]) // 2, (height - size[1]) // 2))


def repeat_edge(line):
    """The identity rule keeps every cell of the previous line."""
    return line


EDGE_RULES = {'edge': repeat_edge}


def grow_band(canvas, edge, positions, *, across_width, rule):
    """Evolve a source edge outward, one generation per row or column."""
    if not positions:
        return
    box = (edge, 0, edge + 1, canvas.height) if across_width else (0, edge, canvas.width, edge + 1)
    line = canvas.crop(box)
    try:
        for index in positions:
            # Rules treat the current line as read-only and return a line of the
            # same shape and mode. Pixel order follows the source edge.
            next_line = rule(line)
            if next_line is not line:
                line.close()
                line = next_line
            canvas.paste(line, (index, 0) if across_width else (0, index))
    finally:
        line.close()


def fill_edges(canvas, source_size, offset, rule):
    across_width = canvas.width != source_size[0]
    axis = 0 if across_width else 1
    first = offset[axis]
    last = first + source_size[axis] - 1
    grow_band(canvas, first, range(first - 1, -1, -1), across_width=across_width, rule=rule)
    grow_band(canvas, last, range(last + 1, canvas.size[axis]), across_width=across_width, rule=rule)


def render_bands(photo, layout, color, rule):
    mode = 'RGBA' if 'A' in photo.getbands() or 'transparency' in photo.info else 'RGB'
    canvas = Image.new(mode, layout.size, color)
    try:
        canvas.paste(photo, layout.offset)
        if rule is not None and layout.size != photo.size:
            fill_edges(canvas, photo.size, layout.offset, rule)
    except BaseException:
        canvas.close()
        raise
    return canvas
