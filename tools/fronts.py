"""Front-of-box cards: fronts/<CONSOLE>.json says which libretro picture is a game's box.

No picture is kept here: Floppy downloads it, checks it against the card, then sizes it.

usage: python tools/fronts.py PS1 DC --cache DIR   find and measure the games still to judge
       python tools/fronts.py --check              check every card (offline)
       python tools/fronts.py --selftest

A new game is written `todo`, or `absent` when libretro has no French, European or American box
under its title. Look at the picture (in DIR), then put `ok`, or `refused` and its `why`.
Another picture, or a crop: set `file` or `crop` in a `todo` card, and run again.
"""
import hashlib
import json
import re
import struct
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPOS = {'PS1': 'Sony_-_PlayStation', 'DC': 'Sega_-_Dreamcast'}
RAW = 'https://raw.githubusercontent.com/libretro-thumbnails/'
API = 'https://api.github.com/repos/libretro-thumbnails/'
PNG = b'\x89PNG\r\n\x1a\n'
MAX_CARDS, MAX_BYTES, MAX_SIDE, FIT = 4 << 20, 2 << 20, 2048, 512
WHY = ('flyer', 'fake', 'sticker', 'damaged', 'small')
REGIONS = ('fr', 'eu', 'us')
OK_KEYS = {'verdict', 'region', 'file', 'sha256', 'bytes', 'size', 'crop', 'fit'}


def get(url):
    time.sleep(1)
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read((32 << 20) + 1)


def region(name):
    for tag in re.findall(r'\(([^)]*)\)', name):
        places = tag.split(', ')
        for place, code in (('France', 'fr'), ('Europe', 'eu'), ('EU', 'eu'), ('USA', 'us')):
            if place in places:
                return code
    return None


def title(name):
    name = re.sub(r'^(.*?), (The|Les|La|Le)\b', r'\2 \1', name.split(' (')[0])
    return re.sub(r'[\W_]+', ' ', name).strip().casefold()


def pick(game, names):
    """The picture of that game: same name, else same title, in its region first."""
    exact = re.sub(r'[&*/:`<>?\\|"]', '_', game)
    if exact in names:
        return exact
    order = [region(game)] + list(REGIONS)
    disc = re.search(r'\(Disc \d\)', game)

    def rank(name):
        return (order.index(region(name)), bool(re.search(r'\((Demo|Beta|Proto|The Making)', name)),
                '(Disc' in name and not (disc and disc[0] in name), len(name), name)
    same = [n for n in names if title(n) == title(game) and region(n) in REGIONS]
    return min(same, key=rank, default=None)


def safe(file):
    return (isinstance(file, str) and file.endswith('.png') and len(file.encode()) <= 255
            and not re.search(r'[/\\\x00-\x1f\x7f-\x9f]|\.\.', file))


def follow(file, fetch):
    """The real file behind a link (libretro's links come as a short text), and its bytes."""
    for _ in range(5):
        if not safe(file):
            raise ValueError(f'bad file name: {file!r}')
        body = fetch(file)
        if body.startswith(PNG) or len(body) > 255:
            return file, body
        file = body.decode('utf-8').strip().removeprefix('./')
    raise ValueError(f'too many links: {file!r}')


def fitted(w, h):
    side = max(w, h, FIT)
    return [max(1, (v * FIT * 2 + side) // (side * 2)) if side > FIT else v for v in (w, h)]


def measure(file, body, crop=None):
    if not body.startswith(PNG) or len(body) < 24:
        raise ValueError(f'not a PNG: {file}')
    size = list(struct.unpack('>II', body[16:24]))
    crop = crop or [0, 0, *size]
    return {'verdict': 'todo', 'region': region(file), 'file': file,
            'sha256': hashlib.sha256(body).hexdigest(), 'bytes': len(body), 'size': size,
            'crop': crop, 'fit': fitted(*crop[2:])}


def ints(value, n):
    return isinstance(value, list) and len(value) == n and all(type(v) is int for v in value)


def faults(card):
    """What is wrong with one card, in words."""
    if not isinstance(card, dict):
        return ['not an object']
    verdict = card.get('verdict')
    if verdict == 'absent':
        return [] if set(card) == {'verdict'} else ['absent: nothing but the verdict']
    if verdict == 'refused':
        good = set(card) == {'verdict', 'why'} and card['why'] in WHY
        return [] if good else [f'refused: only a why, one of {", ".join(WHY)}']
    if verdict != 'ok':
        return [f'verdict {verdict!r}: not judged']
    if set(card) != OK_KEYS:
        return [f'keys: {sorted(set(card) ^ OK_KEYS)}']
    out = []
    if card['region'] not in REGIONS:
        out.append('region')
    if not safe(card['file']):
        out.append('file')
    if not (isinstance(card['sha256'], str) and re.fullmatch('[0-9a-f]{64}', card['sha256'])):
        out.append('sha256')
    if type(card['bytes']) is not int or not 0 < card['bytes'] <= MAX_BYTES:
        out.append('bytes')
    size, crop = card['size'], card['crop']
    if not ints(size, 2) or not all(0 < v <= MAX_SIDE for v in size):
        return out + ['size']
    if not ints(crop, 4) or min(crop[:2]) < 0 or min(crop[2:]) < 1 \
            or crop[0] + crop[2] > size[0] or crop[1] + crop[3] > size[1]:
        return out + ['crop']
    if card['fit'] != fitted(*crop[2:]):
        out.append('fit')
    return out


def check(root):
    bad = 0
    for path in sorted((root / 'fronts').iterdir()):
        raw, found = path.read_bytes(), []
        try:
            data = json.loads(raw)
            index = json.loads((root / path.name).read_text('utf-8'))
            if len(raw) > MAX_CARDS or set(data) != {'version', 'commit', 'games'} \
                    or type(data['version']) is not int or data['version'] != 1 \
                    or not re.fullmatch('[0-9a-f]{40}', data['commit']):
                found.append('head of the file')
            for game, card in data['games'].items():
                found += [f'{game}: {f}' for f in faults(card)]
                if game not in index:
                    found.append(f'{game}: not in {path.name}')
            count = {}
            for card in data['games'].values():
                count[card['verdict']] = count.get(card['verdict'], 0) + 1
            print(path.stem, count, 'without a card:', len(set(index) - set(data['games'])))
        except (ValueError, OSError, KeyError, TypeError, AttributeError) as e:
            found.append(f'unreadable: {e!r}')
        for f in found:
            print('REFUSE', path.name, f)
        bad += len(found)
    return bad


def fill(console, cache):
    repo, path = REPOS[console], ROOT / 'fronts' / f'{console}.json'
    if path.exists():
        data = json.loads(path.read_text('utf-8'))
    else:
        commit = json.loads(get(f'{API}{repo}/commits/HEAD'))['sha']
        data = {'version': 1, 'commit': commit, 'games': {}}
    cache = cache / console / data['commit']
    cache.mkdir(parents=True, exist_ok=True)

    def cached(name, url):
        kept = cache / name
        if not kept.exists():
            body = get(url)
            kept.with_name('part').write_bytes(body)
            kept.with_name('part').replace(kept)
        return kept.read_bytes()

    tree = json.loads(cached('tree.json', f'{API}{repo}/git/trees/{data["commit"]}:Named_Boxarts'))
    if tree['truncated']:
        raise ValueError('list of pictures cut short')
    names = {t['path'][:-4] for t in tree['tree'] if t['path'].endswith('.png')}

    def fetch(file):
        return cached(file, f'{RAW}{repo}/{data["commit"]}/Named_Boxarts/{urllib.parse.quote(file)}')

    for game in json.loads((ROOT / f'{console}.json').read_text('utf-8')):
        card = data['games'].get(game, {'verdict': 'todo'})
        if card['verdict'] == 'todo':
            found = card.get('file') or (f'{name}.png' if (name := pick(game, names)) else None)
            card = measure(*follow(found, fetch), card.get('crop')) if found else {'verdict': 'absent'}
            if found:
                print(console, game, '<-', card['file'], card['size'], card['bytes'], flush=True)
            else:
                print(console, game, '<- nothing', flush=True)
        data['games'][game] = card
    save(path, data)


def save(path, data):
    """One game a line, in the order of their names."""
    line = ',\n'.join(f'  {json.dumps(g, ensure_ascii=False)}: {json.dumps(c, ensure_ascii=False)}'
                      for g, c in sorted(data['games'].items()))
    path.parent.mkdir(exist_ok=True)
    path.write_text(f'{{"version": 1,\n "commit": "{data["commit"]}",\n "games": {{\n{line}}}}}\n',
                    'utf-8', newline='\n')


def selftest():
    names = {'Jeu (Europe)', 'Jeu (France)', 'Jeu (Germany)', 'Jeu (USA)', 'A _ B (USA)',
             'Duo (Europe) (Disc 2)', 'Duo (Europe) (Disc 1)', 'Seul (Japan)', 'Legend, The (USA)'}
    assert pick('Jeu (Europe)', names) == 'Jeu (Europe)'
    assert pick('Jeu (Europe) (En,Fr)', names) == 'Jeu (Europe)'
    assert pick('Jeu (France) (Rev 1)', names) == 'Jeu (France)'
    assert pick('Jeu', names) == 'Jeu (France)'
    assert pick('A & B (USA)', names) == 'A _ B (USA)'
    assert pick('Duo (Europe) (Disc 2) (Rev 1)', names) == 'Duo (Europe) (Disc 2)'
    assert pick('The Legend (France)', names) == 'Legend, The (USA)'
    assert pick('Seul (Europe)', names) is None
    png = PNG + b'\0\0\0\rIHDR' + struct.pack('>II', 1000, 800) + b'x' * 300
    files = {'a.png': b'b.png', 'b.png': b'./c (USA).png\n', 'c (USA).png': png,
             'loop.png': b'loop.png', 'out.png': b'../../x.png', 'url.png': b'https://x/y.png'}
    file, body = follow('a.png', files.__getitem__)
    assert (file, body) == ('c (USA).png', png)
    for name in ('loop.png', 'out.png', 'url.png'):
        try:
            follow(name, files.__getitem__)
        except ValueError:
            continue
        raise AssertionError(name)
    card = measure(file, body)
    assert card['size'] == [1000, 800] and card['fit'] == [512, 410] and card['region'] == 'us'
    assert fitted(300, 200) == [300, 200] and fitted(2048, 1) == [512, 1]
    assert faults(card) and not faults(good := {**card, 'verdict': 'ok'})
    for key, value in (('file', '../a.png'), ('file', 'a/b.png'), ('file', 'a\\b.png'), ('file', 'a.jpg'),
                       ('file', 'é' * 126 + '.png'), ('sha256', 'A' * 64), ('bytes', MAX_BYTES + 1),
                       ('bytes', True), ('size', [1000, 2049]), ('crop', [1, 0, 1000, 800]),
                       ('crop', [0, 0, 0, 800]), ('fit', [513, 410]), ('fit', [0, 1]), ('region', 'jp'),
                       ('url', 'x'), ('why', 'small')):
        assert faults({**good, key: value}), (key, value)
    assert not faults({'verdict': 'absent'}) and not faults({'verdict': 'refused', 'why': 'flyer'})
    assert faults({'verdict': 'refused', 'why': 'ugly'}) and faults({'verdict': 'absent', 'why': 'x'})
    assert faults([]) and faults({})
    print('selftest: ok')


if __name__ == '__main__':
    args = sys.argv[1:]
    if args == ['--selftest']:
        selftest()
    elif args == ['--check']:
        sys.exit(1 if check(ROOT) else 0)
    elif len(args) > 2 and args[-2] == '--cache' and set(args[:-2]) <= set(REPOS):
        for console in args[:-2]:
            fill(console, Path(args[-1]))
    else:
        sys.exit(__doc__)
