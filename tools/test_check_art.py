"""usage: python tools/test_check_art.py   (pictures made here, in a temporary folder)"""
import hashlib
import io
import json
import random
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).parent))
import check_art


def scan(w, h, seed=1):
    """A made-up label: shapes with sharp edges, and a printed grain."""
    rnd = random.Random(seed)
    im = Image.frombytes('L', (w, h), rnd.randbytes(w * h)).point(lambda v: 100 + v // 5).convert('RGB')
    draw = ImageDraw.Draw(im)
    for _ in range(w * h // 400):
        x, y = rnd.randrange(-8, w), rnd.randrange(-8, h)
        draw.rectangle((x, y, x + rnd.randrange(3, 20), y + rnd.randrange(3, 20)),
                       fill=tuple(rnd.randrange(256) for _ in range(3)))
    return im


def disc(size, shift=0, corners=0):
    im = scan(size, size).convert('RGBA')
    mask = Image.new('L', im.size, corners)
    ImageDraw.Draw(mask).ellipse((shift, shift, size - 1, size - 1), fill=255)
    im.putalpha(mask)
    return im


class CheckArt(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.index = {}
        self.named = []

    def add(self, im, console='GB', key='0006612D', kind='support-texture', region='us', named=True):
        """Puts a picture (or raw bytes) in the set and in its index; returns its path."""
        if isinstance(im, Image.Image):
            buf = io.BytesIO()
            im.save(buf, 'WEBP', quality=90)
            im = buf.getvalue()
        sha = hashlib.sha1(im).hexdigest()
        path = f'files/{sha[:2]}/{sha}.webp'
        (self.repo / path).parent.mkdir(parents=True, exist_ok=True)
        (self.repo / path).write_bytes(im)
        self.use(path, console, key, kind, region)
        if named and sha[:8] not in self.named:
            self.named.append(sha[:8])
        return path

    def use(self, path, console, key, kind='support-texture', region='us'):
        entry = self.index.setdefault(console, {}).setdefault(key, {})
        entry[kind] = path
        if region:
            entry['region'] = region

    def found(self):
        for console, index in self.index.items():
            (self.repo / f'{console}.json').write_text(json.dumps(index), encoding='utf-8')
        group = {'source': 'here', 'licence': 'none', 'kind': 'unknown', 'pictures': self.named}
        (self.repo / 'sources.json').write_text(json.dumps([group]), encoding='utf-8')
        return {f'{f[0]} {f[3]}' for f in check_art.check(self.repo, tuple(self.index))}

    def test_good_pictures_pass(self):
        self.add(scan(600, 528))
        logo = Image.new('RGBA', (600, 300))
        logo.paste(scan(500, 200), (50, 50))
        self.add(logo, key='00000001', kind='wheel', region=None)
        self.add(disc(512), 'DC', 'A Game (Europe) (Disc 1)')
        self.add(scan(1000, 992), 'DC', 'A Game (Europe) (Disc 1)', 'box')
        self.assertEqual(self.found(), set())
        with redirect_stdout(io.StringIO()):
            self.assertEqual(check_art.main(self.repo, 'GB', 'DC'), 0)

    def test_unreadable(self):
        buf = io.BytesIO()
        scan(600, 528).save(buf, 'WEBP')
        self.add(buf.getvalue()[:2000])
        self.assertIn('REFUSE unreadable', self.found())
        with redirect_stdout(io.StringIO()):
            self.assertEqual(check_art.main(self.repo, 'GB'), 1)

    def test_missing(self):
        (self.repo / self.add(scan(600, 528))).unlink()
        self.assertEqual(self.found(), {'REFUSE missing'})

    def test_too_many_pixels(self):
        self.add(scan(2100, 1842))
        self.assertEqual(self.found(), {'REFUSE size'})

    def test_too_many_bytes(self):
        buf = io.BytesIO()
        scan(600, 528).save(buf, 'WEBP')
        self.add(buf.getvalue() + bytes(check_art.MAX_BYTES))
        self.assertEqual(self.found(), {'REFUSE size'})

    def test_wrong_size_for_a_disc(self):
        self.add(disc(600), 'PS1', 'A Game (Europe)')
        self.assertEqual(self.found(), {'REFUSE size'})

    def test_unusual_shape(self):
        self.add(scan(600, 300))
        self.add(scan(600, 400), 'DC', 'A Game (Europe)', 'box')
        self.assertEqual(self.found(), {'LOOK shape'})

    def test_small(self):
        self.add(scan(200, 176))
        self.assertEqual(self.found(), {'LOOK small'})

    def test_enlarged(self):
        self.add(scan(250, 220).resize((600, 528), Image.LANCZOS))
        self.assertEqual(self.found(), {'LOOK soft'})

    def test_blurred(self):
        self.add(scan(600, 528).filter(ImageFilter.GaussianBlur(3)))
        self.assertEqual(self.found(), {'LOOK soft'})

    def test_band(self):
        im = scan(600, 528)
        im.paste((0, 0, 0), (0, 0, 600, 60))
        self.add(im)
        self.assertEqual(self.found(), {'LOOK band'})

    def test_disc_off_centre(self):
        self.add(disc(512, shift=20), 'PS1', 'A Game (Europe)')
        self.assertEqual(self.found(), {'LOOK centre'})

    def test_opaque_corners(self):
        self.add(disc(512, corners=255), 'DC', 'A Game (Europe)')
        self.add(disc(512, corners=255), 'PS1', 'A Game (Europe)')
        self.assertEqual(self.found(), {'REFUSE corners', 'LOOK corners'})

    def test_logo_used_as_label(self):
        logo = Image.new('RGBA', (600, 528))
        logo.paste(scan(600, 300), (0, 0))
        logo.paste(scan(600, 20), (0, 508))
        self.add(logo)
        self.assertEqual(self.found(), {'LOOK holes'})

    def test_opaque_logo(self):
        self.add(scan(600, 300), kind='wheel', region=None)
        self.assertEqual(self.found(), {'LOOK opaque'})

    def test_one_picture_for_two_games(self):
        path = self.add(disc(512), 'PS1', 'A Game (Europe) (Disc 1)')
        self.use(path, 'PS1', 'A Game (France) (Disc 1)')
        self.assertEqual(self.found(), set())
        self.use(path, 'PS1', 'Another Game (Europe)')
        self.assertEqual(self.found(), {'LOOK same'})

    def test_region_missing(self):
        self.add(scan(600, 528), region=None)
        self.assertEqual(self.found(), {'REFUSE region'})

    def test_source_missing(self):
        self.add(scan(600, 528), named=False)
        self.assertEqual(self.found(), {'REFUSE source'})

    def test_bad_index(self):
        self.add(scan(600, 528), kind='cover')
        self.assertIn('REFUSE index', self.found())


if __name__ == '__main__':
    unittest.main()
