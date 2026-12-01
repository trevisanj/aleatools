#!/usr/bin/env python3
"""Center JPEG and PNG photos on a canvas with a specified aspect ratio."""

import argparse
from fractions import Fraction
from pathlib import Path
import re
import sys

from _cli_common import make_console

try:
    from _aspect_bands import EDGE_RULES, band_layout, render_bands
    from _photo_cli import add_photo_arguments, run_photo_batch
except ModuleNotFoundError as exc:
    if exc.name == 'PIL':
        raise SystemExit('Pillow is required: install aleatools[photos]') from exc
    raise


SCRIPT_NAME = Path(__file__).stem
console = make_console(SCRIPT_NAME)


def aspect_ratio(value):
    try:
        ratio = Fraction(value.replace(':', '/'))
        if ratio <= 0:
            raise ValueError
    except (ValueError, ZeroDivisionError) as exc:
        raise argparse.ArgumentTypeError('use a positive width:height ratio, e.g. 16:9') from exc
    return ratio


def band_color(value):
    digits = value.removeprefix('#')
    if not re.fullmatch(r'[0-9a-fA-F]{6}', digits):
        raise argparse.ArgumentTypeError('use a six-digit RGB hex color, e.g. ffffff')
    return f'#{digits}'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    add_photo_arguments(parser, 'Report canvas sizes and output paths without writing')
    parser.add_argument('-r', '--aspect-ratio', type=aspect_ratio, default='4:5', metavar='W:H',
                        help='Target width:height ratio, e.g. 16:9 or 1.5')
    parser.add_argument('--band', choices=('solid', *EDGE_RULES), default='solid', help='Band fill rule')
    parser.add_argument('--color', type=band_color, default='000000', help='Solid band RGB hex color, optionally with #')
    args = parser.parse_args(argv)
    rule = EDGE_RULES.get(args.band)

    def prepare(photo, destination):
        layout = band_layout(photo.size, args.aspect_ratio)
        console.write0(f'{photo.width}x{photo.height} -> {layout.size[0]}x{layout.size[1]} -> {destination}\n')
        return layout

    def render(photo, layout):
        return render_bands(photo, layout, args.color, rule)

    return run_photo_batch(parser, args, console, suffix=f'_{SCRIPT_NAME}', prepare=prepare,
                           render=render, render_label='Rendering bands')


if __name__ == '__main__':
    sys.exit(main())
