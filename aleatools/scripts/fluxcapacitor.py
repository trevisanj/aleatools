#!/usr/bin/env python3
"""Stamp photo capture dates with a time-circuit display and optional flux capacitor.

JPEG and PNG inputs accept filenames or quoted wildcards. Originals are never
modified. Missing/invalid capture dates are reported, not guessed. Outputs add
_flux before the extension, beside each source photo unless -o is specified.
"""

import argparse
from dataclasses import fields
import math
import sys

try:
    from _flux_files import FLUX_SUFFIX
    from _flux_metadata import capture_time, parse_timestamp
    from _flux_render import apply_stamp, layout_stamp
    from _flux_style import StampStyle
    from _photo_cli import add_photo_arguments, run_photo_batch
except ModuleNotFoundError as exc:
    if exc.name == 'PIL':
        raise SystemExit('Pillow is required: install aleatools[photos]') from exc
    raise

from _cli_common import make_console


console = make_console('fluxcapacitor')


def finite_seconds(value):
    seconds = float(value)
    if not math.isfinite(seconds):
        raise ValueError('must be a finite number of seconds')
    return seconds


def make_parser():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    add_photo_arguments(parser, 'Validate photos, timestamps and layout without writing')
    parser.add_argument('--timestamp', type=parse_timestamp, help='Explicit ISO date/time instead of EXIF capture time')
    parser.add_argument('--time-shift', type=finite_seconds, default=0, metavar='SECONDS', help='Correct the printed time by this many seconds; metadata is unchanged')
    appearance = parser.add_argument_group('stamp appearance')
    for definition in fields(StampStyle):
        spec = definition.metadata
        kwargs = {'default': definition.default, 'help': spec['help'].replace('%', '%%')}
        if spec['boolean']:
            kwargs['action'] = argparse.BooleanOptionalAction
        elif spec['type'] is not None:
            kwargs['type'] = spec['type']
        if spec['choices'] is not None:
            kwargs['choices'] = spec['choices']
        appearance.add_argument('--' + definition.name.replace('_', '-'), **kwargs)
    return parser


def main(argv=None):
    parser = make_parser()
    args = parser.parse_args(argv)
    style = StampStyle(**{definition.name: getattr(args, definition.name) for definition in fields(StampStyle)})
    try:
        style.validate()
    except ValueError as exc:
        parser.error(str(exc))

    def prepare(photo, destination):
        selected = capture_time(photo.getexif(), args.timestamp, args.time_shift)
        layout = layout_stamp(photo.size, selected.value, style)
        console.write0(f'{selected.value.isoformat()} [{selected.source}] -> {destination}\n')
        if args.dry_run:
            console.write0(f'Dry run: {layout.pixel_size[0]}x{layout.pixel_size[1]} stamp at {layout.origin}\n')
        return layout

    def render(photo, layout):
        return apply_stamp(photo, layout, style)

    return run_photo_batch(parser, args, console, suffix=FLUX_SUFFIX, prepare=prepare,
                           render=render, render_label='Rendering stamp')


if __name__ == '__main__':
    sys.exit(main())
