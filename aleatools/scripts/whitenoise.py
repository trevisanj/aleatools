#!/usr/bin/env python3
"""Fill a transparent PNG's background with monochrome white noise."""

import argparse
import random
import sys

from _cli_common import make_console

try:
    from PIL import Image

    from _photo_cli import add_photo_arguments, run_photo_batch
except ModuleNotFoundError as exc:
    if exc.name == 'PIL':
        raise SystemExit('Pillow is required: install aleatools[photos]') from exc
    raise


PNG_FORMATS = ('PNG',)
console = make_console('whitenoise')


def positive_integer(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError('must be a positive integer')
    return number


def unit_fraction(value):
    fraction = float(value)
    if not 0 <= fraction <= 1:
        raise argparse.ArgumentTypeError('must be a fraction from 0 to 1')
    return fraction


def noise_background(size, pixel_size, noise_bits, brightness):
    """Generate noise using the Poço Azul collage's quantization and block sampling."""
    width, height = size
    columns = (width + pixel_size - 1) // pixel_size
    rows = (height + pixel_size - 1) // pixel_size
    max_level = (1 << noise_bits) - 1
    max_intensity = 255 * brightness
    levels = bytes(round(level * max_intensity / max_level) for level in range(max_level + 1))
    palette = bytes(levels[value >> (8 - noise_bits)] for value in range(256))
    samples = random.randbytes(columns * rows).translate(palette)

    # Keep full block widths and heights even when the final blocks are cropped.
    scale = 1 / pixel_size
    with Image.frombytes('L', (columns, rows), samples) as blocks:
        return blocks.transform(size, Image.Transform.AFFINE, (scale, 0, 0, 0, scale, 0))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    add_photo_arguments(parser, 'Validate transparency and report output paths without writing', formats=PNG_FORMATS)
    parser.add_argument('--pixel-size', type=positive_integer, default=1, metavar='PIXELS',
                        help='Width and height of each noise block in pixels')
    parser.add_argument('--noise-bits', type=int, choices=range(1, 9), default=8, metavar='BITS',
                        help='Bits of noise quantization, from 1 to 8')
    parser.add_argument('--brightness', type=unit_fraction, default=0.6, metavar='FRACTION',
                        help='Maximum noise intensity as a fraction of white, from 0 to 1')
    args = parser.parse_args(argv)

    def prepare(photo, destination):
        foreground = photo if photo.mode == 'RGBA' else photo.convert('RGBA')
        with foreground.getchannel('A') as alpha:
            if alpha.getextrema()[0] == 255:
                raise ValueError('PNG has no transparent pixels (requires at least one pixel with alpha below 255)')
        console.write0(f'{photo.width}x{photo.height} -> {destination}\n')
        return foreground

    def render(photo, foreground):
        with noise_background(photo.size, args.pixel_size, args.noise_bits, args.brightness) as noise:
            with noise.convert('RGBA') as background, Image.alpha_composite(background, foreground) as composite:
                return composite.convert('RGB')

    return run_photo_batch(parser, args, console, suffix=f'_{console.script_name}', prepare=prepare,
                           render=render, render_label='Compositing white noise', formats=PNG_FORMATS)


if __name__ == '__main__':
    sys.exit(main())
