"""White noise background contracts using temporary images."""

from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from PIL import Image


SCRIPT = Path(__file__).resolve().parents[1] / 'aleatools' / 'scripts' / 'whitenoise.py'


class WhiteNoiseTests(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)

    def run_command(self, *args):
        return subprocess.run([str(SCRIPT), *map(str, args)], cwd=self.root,
                              capture_output=True, text=True, timeout=10)

    def test_mixed_batch_reports_failures_and_blends_partial_alpha(self):
        source = self.root / 'photo.png'
        with Image.new('RGBA', (3, 1)) as photo:
            photo.putdata([(1, 2, 3, 255), (90, 70, 50, 0), (200, 100, 50, 128)])
            photo.save(source)
        original = source.read_bytes()
        with Image.new('RGB', (1, 1)) as photo:
            photo.save(self.root / 'photo.jpg')
            photo.save(self.root / 'solid.png')
            photo.save(self.root / 'misnamed.png', format='JPEG')
        with Image.new('RGBA', (1, 1), (1, 2, 3, 255)) as photo:
            photo.save(self.root / 'opaque.png')

        completed = self.run_command('*.png', 'photo.jpg', source, '-o', 'filled', '--prefix', 'copy-',
                                     '--brightness', '0')
        self.assertEqual(completed.returncode, 1, completed.stderr)
        self.assertIn('1 written, 4 failed', completed.stdout)
        self.assertIn('photo.jpg: unsupported format JPEG', completed.stderr)
        self.assertIn('misnamed.png: unsupported format JPEG', completed.stderr)
        self.assertIn('solid.png: PNG has no transparent pixels', completed.stderr)
        self.assertIn('opaque.png: PNG has no transparent pixels', completed.stderr)
        output = self.root / 'filled' / 'copy-photo_whitenoise.png'
        self.assertEqual(list(output.parent.iterdir()), [output])
        self.assertEqual(source.read_bytes(), original)
        with Image.open(output) as photo:
            self.assertEqual(photo.mode, 'RGB')
            self.assertEqual([photo.getpixel((x, 0)) for x in range(3)],
                             [(1, 2, 3), (0, 0, 0), (100, 50, 25)])

    def test_palette_alpha_must_be_used_by_a_pixel(self):
        with Image.new('P', (1, 1)) as photo:
            photo.putpalette([12, 34, 56, 78, 90, 12])
            photo.save(self.root / 'unused.png', transparency=1)
            photo.putpixel((0, 0), 1)
            photo.save(self.root / 'palette.png', transparency=1)

        completed = self.run_command('unused.png', 'palette.png', '--dry-run')
        self.assertEqual(completed.returncode, 1, completed.stderr)
        self.assertIn('unused.png: PNG has no transparent pixels', completed.stderr)
        self.assertIn('1 validated, 1 failed', completed.stdout)
        self.assertIn('palette_whitenoise.png', completed.stdout)
        self.assertFalse((self.root / 'palette_whitenoise.png').exists())

    def test_quantized_blocks_include_partial_edge_blocks(self):
        with Image.new('RGBA', (7, 5)) as photo:
            photo.save(self.root / 'blocks.png')

        completed = self.run_command('blocks.png', '--pixel-size', '3', '--noise-bits', '2', '--brightness', '0.6')
        self.assertEqual(completed.returncode, 0, completed.stderr)
        with Image.open(self.root / 'blocks_whitenoise.png') as photo:
            self.assertEqual(photo.size, (7, 5))
            for y in range(photo.height):
                for x in range(photo.width):
                    pixel = photo.getpixel((x, y))
                    self.assertIn(pixel, [(level,) * 3 for level in (0, 51, 102, 153)])
                    self.assertEqual(pixel, photo.getpixel((x // 3 * 3, y // 3 * 3)))
