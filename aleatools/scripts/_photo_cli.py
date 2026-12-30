"""Shared argument handling and batch processing for photo commands."""

from contextlib import contextmanager
from pathlib import Path
import sys
from threading import Event, Thread

from a107 import yesno
from PIL.Image import DecompressionBombError

from _flux_files import SUPPORTED_FORMATS, open_photo, plan_jobs, save_photo


def jpeg_quality(value):
    quality = int(value)
    if not 1 <= quality <= 100:
        raise ValueError('must be between 1 and 100')
    return quality


def add_photo_arguments(parser, dry_run_help, *, formats=SUPPORTED_FORMATS):
    parser.add_argument('inputs', nargs='+', help='Input filenames or quoted wildcard patterns')
    parser.add_argument('-o', '--output-directory', type=Path, help='Directory for copies; otherwise beside each source photo')
    parser.add_argument('--prefix', default='', help='Prefix for output filenames')
    if 'JPEG' in formats:
        parser.add_argument('--quality', type=jpeg_quality, default=95, help='JPEG output quality, 1 to 100')
    parser.add_argument('--dry-run', action='store_true', help=dry_run_help)


@contextmanager
def progress(console, label):
    console.write0(label + '\n')
    stopped = Event()

    def heartbeat():
        while not stopped.wait(10):
            console.write0(label + ' (still working)\n')

    thread = Thread(target=heartbeat, daemon=True)
    thread.start()
    try:
        yield
    finally:
        stopped.set()
        thread.join()


def run_photo_batch(parser, args, console, *, suffix, prepare, render, render_label,
                    formats=SUPPORTED_FORMATS):
    """Prepare each photo and, unless previewing, write the rendered copy."""
    try:
        jobs = plan_jobs(args.inputs, args.output_directory, args.prefix, suffix=suffix)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))

    succeeded = failed = skipped = 0
    try:
        for index, job in enumerate(jobs, 1):
            photo = result = None
            try:
                with progress(console, f'[{index}/{len(jobs)}] Reading {job.source}'):
                    photo, container = open_photo(job.source, formats=formats)
                    prepared = prepare(photo, job.destination)
                if not args.dry_run:
                    overwrite = job.destination.exists()
                    if overwrite and not yesno(f"ATTENTION: File '{job.destination}' already exists. Overwrite it?", default=True):
                        console.write0('output not overwritten.\n')
                        skipped += 1
                        continue
                    with progress(console, render_label):
                        result = render(photo, prepared)
                    with progress(console, f'Writing {job.destination}'):
                        save_photo(result, photo, container, job.destination, getattr(args, 'quality', None),
                                   overwrite=overwrite)
                succeeded += 1
            except (ValueError, OSError, OverflowError, SyntaxError, EOFError, DecompressionBombError) as exc:
                failed += 1
                print(f'[{console.script_name}] Failed {job.source}: {exc}', file=sys.stderr, flush=True)
            finally:
                if result is not None:
                    result.close()
                if photo is not None:
                    photo.close()
    except KeyboardInterrupt:
        console.write0(f'Cancelled; {succeeded} completed, {failed} failed. Completed copies remain.\n')
        return 130
    console.write0(f'{succeeded} {"validated" if args.dry_run else "written"}, {failed} failed, {skipped} skipped.\n')
    return 1 if failed else 0
