"""Import locally cropped NDS, PS1, PSP and DC labels into this set, or check their indexes.

usage: python -I import_local.py LABELS_DIR OUT_DIR NDS_CRC_LIST
       python -I import_local.py --check OUT_DIR
  LABELS_DIR    holds NDS/, PS1/, PSP/ and DC/ (any may be missing), each <rom stem>.png,
                already cropped (crop_labels.py); and Boxes/PS1/, Boxes/DC/ (any may be missing),
                each <game stem>.front.png, the front of the game's box
  OUT_DIR       this repository: writes files/xx/<sha1>.webp and merges NDS.json, PS1.json, PSP.json,
                DC.json
  NDS_CRC_LIST  one "<rom file name>\t<crc32 hex>" line per NDS ROM; the key of an NDS label is
                the CRC32 of the ROM whose stem it bears (whole file), 8 upper-case hex digits
                (an empty file when there is no NDS label)
PS1, PSP and DC labels and boxes are keyed by the stem itself, unchanged; a box is the "box" of
its game's entry, which may have no label. A label already there keeps its game's box. Pictures are re-encoded by convert.py's
encode (WebP quality 90, size kept), named by the SHA-1 of the PNG they come from.
ROM hacks are left out (a "(Hack)" or "[h…]" tag, or "hack" as a word of its own; ".hack//…" stays),
and so are the EXCLUDED labels below.
--check reads the four indexes back: every key unique and well formed (PS1/PSP/DC: a bare file stem),
every region one of REGION_CODES, every label present at a size Floppy shows, every box present and not too big, no logo,
no EXCLUDED label, transparent corners around a DC disc; then lists the orphan pictures
of files/, referenced by no index of the set (a warning: reported, never deleted, not a fault); prints the count per platform and exits 1
on any fault.
"""
import hashlib
import importlib.util
import json
import re
import shutil
import sys
import tempfile
from collections import Counter
from pathlib import Path

from PIL import Image

PLATFORMS = ('NDS', 'PS1', 'PSP', 'DC')
SIZES = {'NDS': {(1024, 1104)}, 'PS1': {(1024, 1024), (512, 512)}, 'PSP': {(1280, 661)},
         'DC': {(1024, 1024), (512, 512)}}
BOXES = ('PS1', 'DC')
# Floppy refuses a wider or taller picture.
MAX_SIDE = 2048
REGIONS = {'usa': 'us', 'europe': 'eu', 'eu': 'eu', 'japan': 'jp', 'world': 'wor', 'france': 'fr',
           'fr': 'fr', 'germany': 'de', 'spain': 'sp', 'italy': 'it', 'australia': 'au'}
# The region codes the indexes of the set use.
REGION_CODES = {'au', 'cn', 'de', 'eu', 'fr', 'it', 'jp', 'kr', 'sp', 'uk', 'us', 'wor'}
# Labels whose picture shows another game: left out until a right one is found. Their pictures
# stay in files/, as other games of the set use them. None today.
EXCLUDED = {}
MAX_LABELS = 5000
TEXTURE = re.compile(r'files/([0-9a-f]{2})/([0-9a-f]{40})\.webp')
CRC = re.compile(r'[0-9A-F]{8}')
HACK = re.compile(r'\[h(?:[0-9A-Z][^\]]*)?\]|(?<![\w.])(?i:hack(?:ed)?)(?!\w)')
DISC_EXT = ('.m3u', '.chd', '.cue', '.iso', '.pbp', '.cso', '.cdi', '.gdi')


def encoder():
    spec = importlib.util.spec_from_file_location('convert', Path(__file__).with_name('convert.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.encode


def region(stem):
    """The first region named by a (…) or […] tag of the stem; a French fan translation is fr."""
    for tag in re.findall(r'[(\[]([^)\]]*)[)\]]', stem):
        if tag.lower().startswith('traduit en fr'):
            return 'fr'
        for word in tag.split(','):
            r = REGIONS.get(word.strip().lower())
            if r:
                return r
    return 'wor'


def nds_crcs(path):
    crcs = {}
    for line in Path(path).read_text(encoding='utf-8-sig').splitlines():
        name, _, crc = line.partition('\t')
        crc = crc.strip().upper()
        if not CRC.fullmatch(crc):
            sys.exit(f'bad CRC line: {line!r}')
        crcs[Path(name).stem] = crc
    return crcs


def write_index(path, index):
    path.write_text(json.dumps(index, sort_keys=True, separators=(',', ':')), encoding='utf-8')


def picture(png, tmp, out, encode):
    """Its path in the set, once encoded there."""
    named = Path(tmp) / f'{hashlib.sha1(png.read_bytes()).hexdigest()}.png'
    shutil.copyfile(png, named)
    path = encode((named, out))
    named.unlink()
    return path


def run(labels, out, crc_list):
    labels, out = Path(labels), Path(out)
    encode, crcs = encoder(), nds_crcs(crc_list)
    with tempfile.TemporaryDirectory() as tmp:
        for p in PLATFORMS:
            pngs = sorted((labels / p).glob('*.png'))
            if len(pngs) > MAX_LABELS:
                sys.exit(f'{p}: {len(pngs)} labels, more than {MAX_LABELS}')
            path = out / f'{p}.json'
            index = json.loads(path.read_text(encoding='utf-8-sig')) if path.exists() else {}
            for png in pngs:
                stem = png.stem
                if HACK.search(stem):
                    print(p, 'ROM hack left out:', stem, flush=True)
                    continue
                if stem in EXCLUDED.get(p, ()):
                    print(p, 'excluded label left out:', stem, flush=True)
                    continue
                key = crcs.get(stem) if p == 'NDS' else stem
                if key is None:
                    sys.exit(f'NDS: no CRC for {stem!r}')
                index.setdefault(key, {}).update({'region': region(stem),
                                                  'support-texture': picture(png, tmp, out, encode)})
            for png in sorted((labels / 'Boxes' / p).glob('*.front.png')) if p in BOXES else ():
                stem = png.name.removesuffix('.front.png')
                if HACK.search(stem):
                    print(p, 'ROM hack left out:', stem, flush=True)
                    continue
                index.setdefault(stem, {'region': region(stem)})['box'] = picture(png, tmp, out, encode)
            write_index(path, index)
            print(p, len(index), 'labels', flush=True)


def no_duplicates(pairs):
    dup = {k for k, n in Counter(k for k, _ in pairs).items() if n > 1}
    if dup:
        raise ValueError(f'duplicate keys: {sorted(dup)}')
    return dict(pairs)


def picture_faults(out, p, kind, path):
    m = TEXTURE.fullmatch(str(path))
    if not m or m[1] != m[2][:2]:
        return [f'bad {kind} path']
    if not (out / m[0]).is_file():
        return [f'missing {m[0]}']
    with Image.open(out / m[0]) as im:
        if kind == 'box':
            return [f'box size {im.size}'] if max(im.size) > MAX_SIDE else []
        if im.size not in SIZES[p]:
            return [f'size {im.size}, expected one of {sorted(SIZES[p])}']
        end = im.width - 1
        if p == 'DC' and any(im.convert('RGBA').getpixel((x, y))[3] for x in (0, end) for y in (0, end)):
            return ['corners are not transparent']
    return []


def check(out):
    out, faults = Path(out), 0
    for p in PLATFORMS:
        try:
            index = json.loads((out / f'{p}.json').read_text(encoding='utf-8'),
                               object_pairs_hook=no_duplicates)
        except (OSError, ValueError) as e:
            print(p, 'unreadable index:', e)
            faults += 1
            continue
        if not isinstance(index, dict):
            print(p, 'index is not an object')
            faults += 1
            continue
        for key, e in index.items():
            if not isinstance(e, dict):
                print(p, key, 'entry is not an object')
                faults += 1
                continue
            bad = []
            if p == 'NDS' and not CRC.fullmatch(key):
                bad.append('key is not an upper-case CRC32')
            if p != 'NDS' and (not key.strip() or '/' in key or '\\' in key
                               or key.lower().endswith(DISC_EXT)):
                bad.append('key is not a bare file stem')
            if key in EXCLUDED.get(p, ()):
                bad.append('excluded label')
            kinds = set(e) - {'region'}
            if not kinds or not kinds <= ({'support-texture', 'box'} if p in BOXES else {'support-texture'}):
                bad.append(f'fields {sorted(e)}')
            if not isinstance(e.get('region'), str) or e['region'] not in REGION_CODES:
                bad.append(f'region {e.get("region")!r}')
            for kind in sorted(kinds & {'support-texture', 'box'}):
                bad += picture_faults(out, p, kind, e[kind])
            for b in bad:
                print(p, key, b)
            faults += len(bad)
        print(p, len(index))
    return faults + orphans(out)


def orphans(out):
    """Pictures of files/ that no index of the set (every <system>.json at the root) references."""
    used = set()
    for path in sorted(out.glob('*.json')):
        try:
            index = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError) as e:
            print(path.name, 'unreadable index:', e)
            return 1
        for e in (index.values() if isinstance(index, dict) else ()):
            if isinstance(e, dict):
                used.update(v for k, v in e.items() if k != 'region' and isinstance(v, str))
    found = sorted(f.relative_to(out).as_posix() for f in (out / 'files').rglob('*') if f.is_file())
    lost = [f for f in found if f not in used]
    for f in lost:
        print('orphan', f)
    print('orphans (warning)', len(lost))
    return 0


if __name__ == '__main__':
    if sys.argv[1:2] == ['--check'] and len(sys.argv) == 3:
        sys.exit(1 if check(sys.argv[2]) else 0)
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    run(*sys.argv[1:4])
