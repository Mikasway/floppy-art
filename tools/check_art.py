"""Check every picture the indexes of this set name, and the indexes themselves.

usage: python tools/check_art.py REPO [CONSOLE ...]
  REPO     this repository
  CONSOLE  check only these indexes (PS1 DC ...); all of them by default

One line per fault, then a count per console. Two levels:
  REFUSE  certain: the picture or its entry must not enter the set. Exits 1 if there is any.
  LOOK    a suspicion, for someone to look at. Does not change the exit code.
The path, size and corner rules of NDS, PS1, PSP and DC are import_local.py's own. Reads only.

What it can not see: a picture enlarged by less than about 1.5 times (the PSP discs are, by 1.25),
a soft or cut logo, a label with its edge cut off, a disc off centre on an opaque picture, and, for
the systems keyed by CRC32 or set name, a label put on the wrong game.
"""
import importlib.util
import io
import json
import re
import sys
from collections import Counter, defaultdict
from multiprocessing import Pool
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter, ImageStat

spec = importlib.util.spec_from_file_location('import_local', Path(__file__).with_name('import_local.py'))
rules = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rules)

CONSOLES = ('GB', 'GBC', 'GBA', 'NES', 'SNES', 'MD', 'SMS', 'GG', 'NEOGEO', 'NDS', 'PS1', 'PSP', 'DC')
KINDS = {'support-texture': 'label', 'wheel': 'logo', 'box': 'box'}
DISCS = ('PS1', 'PSP', 'DC')
MAX_BYTES = 2 * 1024 * 1024  # Floppy's MAX_CUT_BYTES; its MAX_CUT_SIDE is import_local's MAX_SIDE
WORKERS = 2  # a picture each: the whole set never sits in memory

# The thresholds below were measured on this set on 2027-01-01.
# Width / height of the usual labels (lowest, highest): each maker had its own cartridge on some
# systems. The discs and the DS have exact sizes in import_local.
SHAPES = {'GB': ((1.05, 1.24),), 'GBC': ((1.05, 1.24),), 'GBA': ((1.85, 2.06),),
          'NES': ((0.58, 1.05), (2, 2.5)), 'SNES': ((2.2, 3.05),), 'MD': ((0.88, 2.05),),
          'SMS': ((1.15, 1.3), (6.4, 7.4)), 'GG': ((0.75, 0.85), (1.3, 1.48)),
          'NEOGEO': ((1.3, 1.52),)}
LOGO_SHAPE = (0.9, 9)
BOX_SHAPE = (0.95, 1.05)
SMALL = {'label': 400, 'logo': 300, 'box': 500}  # longest side
# On the scans the DS, PS1 and PSP labels were cut from, against those labels: 0.15 finds all the DS
# ones and 88% of the PS1 ones (enlarged 2.4 and 1.7 times), none of the PSP ones (1.25), and flags
# 1% of the scans. Cartridge labels start to look sharp from 0.12.
SOFT_CUT, SOFT = 0.15, 0.12
BAND, SIDE_BAND = 0.05, 0.1  # above or below; left or right, where many labels do have a plain strip
HOLES = 0.8  # a label less opaque than this is a logo or a cut-out object
OFF_CENTRE = 0.01


def margins(mask):
    """Empty share of the picture left, above, right and below what the mask shows."""
    w, h = mask.size
    box = mask.getbbox() or (w, h, w, h)
    return box[0] / w, box[1] / h, 1 - box[2] / w, 1 - box[3] / h


def differs(rgb, corner):
    """Mask of the pixels that are not the colour of that corner."""
    plain = Image.new('RGB', rgb.size, rgb.getpixel(corner))
    r, g, b = ImageChops.difference(rgb, plain).split()
    return ImageChops.lighter(ImageChops.lighter(r, g), b).point(lambda v: 255 * (v > 24))


def bands(rgb):
    """Plain bands along the sides (left, top, right, bottom) that end on a straight edge.

    A label with a plain background also has an empty margin: there, what comes next is only the
    tip of a letter, not a whole line."""
    w, h = rgb.size
    found = [0.0] * 4
    for corner in ((0, 0), (w - 1, h - 1)):
        mask = differs(rgb, corner)
        x0, y0, x1, y1 = mask.getbbox() or (0, 0, w, h)
        lines = ((x0, y0, min(x0 + 4, x1), y1), (x0, y0, x1, min(y0 + 4, y1)),
                 (max(x1 - 4, x0), y0, x1, y1), (x0, max(y1 - 4, y0), x1, y1))
        for i, (empty, line) in enumerate(zip(margins(mask), lines)):
            if ImageStat.Stat(mask.crop(line)).mean[0] > 0.7 * 255:
                found[i] = max(found[i], empty)
    return found


def softness(rgb, alpha):
    """Detail finer than 0.8 of the size, over detail finer than 0.42: near 0 when the picture has
    more pixels than detail (enlarged, or blurred). None when there is too little to measure.

    Each is what shrinking and growing back loses, less the noise of WebP quality 90 (about 1)."""
    w, h = rgb.size
    mask = None
    if alpha:  # the inside only: the cut itself is always sharp
        mask = alpha.resize((max(1, w // 8), max(1, h // 8)), Image.BOX).point(lambda v: 255 * (v == 255))
        mask = mask.filter(ImageFilter.MinFilter(3)).resize((w, h), Image.NEAREST)
        if not mask.getbbox():
            return None
    grey = rgb.convert('L')

    def lost(scale):
        small = grey.resize((max(1, round(w * scale)), max(1, round(h * scale))), Image.LANCZOS)
        back = small.resize((w, h), Image.LANCZOS)
        return max(ImageStat.Stat(ImageChops.difference(grey, back), mask).rms[0] ** 2 - 1, 0) ** 0.5
    coarse = lost(0.42)
    if coarse:
        return lost(0.8) / coarse
    return 0.0 if ImageStat.Stat(grey, mask).stddev[0] > 10 else None


def picture(job):
    """(level, code, detail) for each fault of one picture, as one console shows it."""
    repo, console, kind, path = job
    repo = Path(repo)
    try:
        # A cartridge picture has no exact size: only the path and the longest side are checked.
        faults = rules.picture_faults(repo, console, kind if console in rules.SIZES else 'box', path)
        if faults:
            return [('REFUSE', 'missing' if 'missing' in f or 'path' in f else
                     'corners' if 'corners' in f else 'size', f) for f in faults]
        raw = (repo / path).read_bytes()
        if len(raw) > MAX_BYTES:
            return [('REFUSE', 'size', f'{len(raw)} bytes')]
        with Image.open(io.BytesIO(raw)) as im:
            im.load()
            alpha = im.getchannel('A') if 'A' in im.getbands() else None
            rgb = im.convert('RGB')
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as e:
        return [('REFUSE', 'unreadable', str(e))]
    return looks(console, KINDS[kind], rgb, alpha)


def looks(console, what, rgb, alpha):
    found = []
    w, h = rgb.size
    look = lambda code, detail: found.append(('LOOK', code, detail))
    shape = w / h
    if what == 'logo':
        usual = LOGO_SHAPE[0] <= shape <= LOGO_SHAPE[1]
    elif what == 'box':
        usual = BOX_SHAPE[0] <= shape <= BOX_SHAPE[1]
    else:
        usual = console not in SHAPES or any(low <= shape <= high for low, high in SHAPES[console])
    if not usual:
        look('shape', f'{w}x{h}')
    if max(w, h) < SMALL[what]:
        look('small', f'{w}x{h}')
    if what == 'logo':
        if alpha is None:
            look('opaque', 'logo with no transparency')
        return found
    soft = softness(rgb, alpha)
    if soft is not None and soft < (SOFT_CUT if console in rules.SIZES else SOFT):
        look('soft', f'{soft:.3f}')
    shown = margins(alpha.point(lambda v: 255 * (v >= 16))) if alpha else None
    if what == 'label' and console in DISCS:
        if alpha is None or any(alpha.getpixel(p) for p in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1))):
            look('corners', 'not transparent around the disc')
        if shown:  # a dark disc on a black square shows no edge to measure
            left, top, right, bottom = shown
            if max(abs(left - right), abs(top - bottom)) > OFF_CENTRE:
                look('centre', f'margins {left:.3f} {top:.3f} {right:.3f} {bottom:.3f}')
        return found
    if alpha and ImageStat.Stat(alpha).mean[0] < HOLES * 255:
        look('holes', 'a logo or an object, not a label')
    left, top, right, bottom = shown or bands(rgb)
    if console in ('GB', 'GBC'):
        left = right = 0  # their labels have a grey strip on each side
    if max(top, bottom) > BAND or max(left, right) > SIDE_BAND:
        look('band', f'{left:.3f} {top:.3f} {right:.3f} {bottom:.3f}')
    return found


def title(stem):
    """The game's name alone: no region, language or disc number."""
    return re.sub(r'[^0-9a-z]', '', re.split(r'[(\[]', stem)[0].lower())


def sources(repo):
    """First 8 digits of each picture's name -> its source group, and the faults of sources.json."""
    known, bad = {}, []
    try:
        groups = json.loads((repo / 'sources.json').read_text(encoding='utf-8'))
        for g in groups:
            if g['kind'] not in ('official', 'remade', 'unknown') or not g['source'] or not g['licence']:
                bad.append(f'bad group {g["source"]!r}')
            for p in g['pictures']:
                if p in known:
                    bad.append(f'{p} is named twice')
                known[p] = g
    except (OSError, ValueError, KeyError, TypeError) as e:
        bad.append(f'unreadable: {e!r}')
    return known, bad


def check(repo, consoles=CONSOLES):
    """[(level, console, kind, code, path, keys, detail)], the refusals first."""
    repo, found, uses = Path(repo), [], defaultdict(list)
    known, bad = sources(repo)
    found += [('REFUSE', '-', '-', 'source', 'sources.json', [], b) for b in bad]
    for c in consoles:
        try:
            index = json.loads((repo / f'{c}.json').read_text(encoding='utf-8'),
                               object_pairs_hook=rules.no_duplicates)
            entries = [(key, dict(e)) for key, e in index.items()]
        except (OSError, ValueError, TypeError, AttributeError) as e:
            found.append(('REFUSE', c, '-', 'index', f'{c}.json', [], str(e)))
            continue
        for key, e in entries:
            region = e.pop('region', None)
            # An entry with only a logo has no region: convert.py writes it with the label.
            if region not in rules.REGION_CODES and (region is not None or set(e) != {'wheel'}):
                found.append(('REFUSE', c, '-', 'region', f'{c}.json', [key], f'region {region!r}'))
            for kind, path in e.items():
                if kind in KINDS:
                    uses[c, kind, str(path)].append(key)
                else:
                    found.append(('REFUSE', c, '-', 'index', f'{c}.json', [key], f'field {kind!r}'))
    for (c, kind, path), keys in uses.items():
        if Path(path).stem[:8] not in known:
            found.append(('REFUSE', c, KINDS[kind], 'source', path, keys, 'not in sources.json'))
        # Keys that are names tell two games apart; a CRC32 does not.
        if c in DISCS and len({title(k) for k in keys}) > 1:
            found.append(('LOOK', c, KINDS[kind], 'same', path, keys, 'one picture, several games'))
    jobs = [(str(repo), *use) for use in uses]
    if len(jobs) > 50:
        with Pool(WORKERS) as pool:
            results = pool.map(picture, jobs, chunksize=16)
    else:
        results = map(picture, jobs)  # starting processes would take longer
    for (_, c, kind, path), faults in zip(jobs, results):
        found += [(level, c, KINDS[kind], code, path, uses[c, kind, path], d) for level, code, d in faults]
    return sorted(found, key=lambda f: f[0], reverse=True)


def main(repo, *consoles):
    if set(consoles) - set(CONSOLES):
        sys.exit(__doc__)
    found = check(repo, consoles or CONSOLES)
    for level, c, what, code, path, keys, detail in found:
        print(level, c, what, code, path, detail, '|', ', '.join(keys[:3]), '...' if len(keys) > 3 else '')
    for level in ('REFUSE', 'LOOK'):
        for c in ('-', *(consoles or CONSOLES)):
            n = Counter(f'{f[2]} {f[3]}' for f in found if f[:2] == (level, c))
            if n:
                print(level, c, sum(n.values()), dict(n.most_common()))
    return 1 if any(f[0] == 'REFUSE' for f in found) else 0


if __name__ == '__main__':
    if len(sys.argv) < 2 or sys.argv[1].startswith('-'):
        sys.exit(__doc__)
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main(*sys.argv[1:]))
