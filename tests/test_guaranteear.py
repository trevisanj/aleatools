"""Aspect-ratio padding contracts using temporary images."""

from fractions import Fraction
from pathlib import Path
from shutil import copytree
import subprocess
import sys
import tempfile
import unittest

from PIL import Image


SCRIPTS = Path(__file__).resolve().parents[1] / 'aleatools' / 'scripts'
SCRIPT = SCRIPTS / 'guaranteear.py'
OUTPUT_ENDING = f'_{SCRIPT.stem}.png'
sys.path.insert(0, str(SCRIPTS))

from _aspect_bands import band_layout, render_bands


class GuaranteeAspectRatioTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        self.source = self.root / 'photo.png'
        self.destination = self.root / f'photo{OUTPUT_ENDING}'
        with Image.new('RGBA', (3, 2)) as photo:
            photo.putdata([
                (255, 0, 0, 255), (0, 255, 0, 100), (0, 0, 255, 0),
                (255, 255, 0, 150), (0, 255, 255, 255), (255, 0, 255, 200),
            ])
            photo.save(self.source)
        self.original = self.source.read_bytes()

    def run_command(self, *args, script=SCRIPT):
        return subprocess.run([sys.executable, str(script), *map(str, args)],
                              cwd=self.root, capture_output=True, text=True, timeout=10)

    def test_solid_bands_and_glob_output(self):
        output = self.root / 'converted'
        completed = self.run_command('*.png', self.source, '--aspect-ratio', '3:1', '-o', output,
                                     '--prefix', 'copy-', '--color', 'ffffff')
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn('1 written', completed.stdout)
        with Image.open(output / f'copy-photo{OUTPUT_ENDING}') as padded, Image.open(self.source) as original:
            self.assertEqual(padded.size, (6, 2))
            self.assertEqual(padded.crop((1, 0, 4, 2)).tobytes(), original.tobytes())
            for x in (0, 4, 5):
                self.assertEqual(padded.getpixel((x, 1)), (255, 255, 255, 255))
        self.assertEqual(self.source.read_bytes(), self.original)

    def test_edge_rule_copies_complete_rows_and_columns_with_alpha(self):
        cases = [('4:1', (8, 2), (2, 0)), ('1:2', (3, 6), (0, 2))]
        for ratio, size, (left, top) in cases:
            with self.subTest(ratio=ratio):
                completed = self.run_command(self.source, '-r', ratio, '--band', 'edge', '--prefix', size[0])
                self.assertEqual(completed.returncode, 0, completed.stderr)
                with Image.open(self.root / f'{size[0]}photo{OUTPUT_ENDING}') as padded, Image.open(self.source) as original:
                    self.assertEqual(padded.size, size)
                    for y in range(padded.height):
                        for x in range(padded.width):
                            source_pixel = (min(max(x - left, 0), 2), min(max(y - top, 0), 1))
                            self.assertEqual(padded.getpixel((x, y)), original.getpixel(source_pixel))

    def test_new_rules_receive_the_previous_generation_on_each_side(self):
        def brighten(line):
            return line.point(lambda value: min(value + 10, 255))

        with Image.new('RGB', (1, 2), (20, 20, 20)) as photo:
            result = render_bands(photo, band_layout(photo.size, Fraction(5, 2)), '#000000', brighten)
        try:
            self.assertEqual([result.getpixel((x, 1))[0] for x in range(5)], [40, 30, 20, 30, 40])
        finally:
            result.close()

    def test_rounding_dry_run_and_default_black(self):
        completed = self.run_command(self.source, '-r', '1.1', '--dry-run', '--color', '#ffffff')
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn('3x2 -> 3x3', completed.stdout)
        self.assertFalse(self.destination.exists())

        completed = self.run_command(self.source, '-r', '1.1')
        self.assertEqual(completed.returncode, 0, completed.stderr)
        with Image.open(self.destination) as padded:
            self.assertEqual(padded.size, (3, 3))
            self.assertEqual(padded.getpixel((1, 2)), (0, 0, 0, 255))

    def test_default_aspect_ratio_is_four_by_five(self):
        source = self.root / 'wide.png'
        with Image.new('RGB', (8, 2)) as photo:
            photo.save(source)
        completed = self.run_command(source)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        with Image.open(self.root / f'wide{OUTPUT_ENDING}') as padded:
            self.assertEqual(padded.size, (8, 10))

    def test_output_suffix_follows_script_filename(self):
        scripts = copytree(SCRIPTS, self.root / 'scripts')
        renamed = (scripts / SCRIPT.name).rename(scripts / 'reframe.py')
        completed = self.run_command(self.source, script=renamed)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertTrue((self.root / 'photo_reframe.png').is_file())

    def test_invalid_arguments_fail_before_writing(self):
        for args in [('-r', '0:9'), ('-r', '1:0'), ('-r', '1:1', '--color', '#fff')]:
            with self.subTest(args=args):
                completed = self.run_command(self.source, *args)
                self.assertEqual(completed.returncode, 2, completed.stderr)
                self.assertFalse(self.destination.exists())
