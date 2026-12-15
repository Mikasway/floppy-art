"""Re-encode the copied set as WebP (quality 90, size kept) and write Floppy's indexes.

usage: python -I convert.py SET_DIR OUT_DIR
OUT_DIR/files/xx/<sha1>.webp, named by the SHA-1 of the source file (stable, resumable), and per platform:
  OUT_DIR/<PLATFORM>.json  CRC32 (or Neo Geo set name) -> {"support-texture": path, "wheel": path,
                           "region": r}  (Floppy's art index form; first label, first logo)
"""
import hashlib
import io
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image

PLATFORMS = ('GB', 'GBC', 'GBA', 'NES', 'SNES', 'MD', 'SMS', 'GG', 'NEOGEO')
LABELS = ('support-texture', 'support-2D')


def encode(args):
    src, out = args
    sha = Path(src).stem
    rel = f'files/{sha[:2]}/{sha}.webp'
    dest = Path(out) / rel
    if dest.exists():
        return rel
    with Image.open(src) as im:
        im.load()
        alpha = 'A' in im.getbands() or 'transparency' in im.info
        im = im.convert('RGBA' if alpha else 'RGB')
        if alpha and im.getchannel('A').getextrema()[0] == 255:
            im = im.convert('RGB')
    buf = io.BytesIO()
    im.save(buf, 'WEBP', quality=90, method=4)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix('.part')
    tmp.write_bytes(buf.getvalue())
    tmp.replace(dest)
    return rel


def main(src, out):
    src, out = Path(src), Path(out)
    rels = [l for l in (src / 'files.txt').read_text().split('\n') if l]
    with ProcessPoolExecutor() as pool:
        new = {}
        for i, (r, rel) in enumerate(zip(rels, pool.map(encode, [(src / r, out) for r in rels], chunksize=32)), 1):
            new[r] = rel
            if i % 2000 == 0:
                print(i, 'of', len(rels), flush=True)
    for p in PLATFORMS:
        index = json.loads((src / f'{p}.json').read_text(encoding='utf-8'))
        floppy = {}
        for key, entries in index.items():
            e = {}
            for t, region, f in (x[:3] for x in entries if len(x) >= 3):
                if t in LABELS and 'support-texture' not in e:
                    e['support-texture'], e['region'] = new[f], region
                elif t == 'wheel' and 'wheel' not in e:
                    e['wheel'] = new[f]
            if e:
                floppy[key] = e
        (out / f'{p}.json').write_text(json.dumps(floppy, sort_keys=True, separators=(',', ':')),
                                       encoding='utf-8')
        print(p, len(floppy), 'dumps with art', flush=True)
    print(len(set(new.values())), 'files written', flush=True)


if __name__ == '__main__':
    main(*sys.argv[1:3])
