"""Download the files listed in SET/files.txt, resumable, each checked against its SHA-1 name.

usage: python -I fetch.py SET_DIR
"""
import hashlib
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = 'https://art.slot-android.app/'
UA = {'User-Agent': 'floppy-art-mirror'}


def one(root, rel):
    dest = root / rel
    want = Path(rel).stem
    if dest.exists() and hashlib.sha1(dest.read_bytes()).hexdigest() == want:
        return 'have'
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(BASE + rel, headers=UA), timeout=60) as r:
                body = r.read()
            if hashlib.sha1(body).hexdigest() != want:
                return 'bad'
            dest.parent.mkdir(parents=True, exist_ok=True)
            tmp = dest.with_suffix(dest.suffix + '.part')
            tmp.write_bytes(body)
            tmp.replace(dest)
            return 'got'
        except Exception:
            time.sleep(2 * (attempt + 1))
    return 'fail'


def main(root):
    root = Path(root)
    rels = [l for l in (root / 'files.txt').read_text().split('\n') if l]
    counts, failed = {}, []
    with ThreadPoolExecutor(4) as pool:
        for i, (rel, res) in enumerate(zip(rels, pool.map(lambda r: one(root, r), rels)), 1):
            counts[res] = counts.get(res, 0) + 1
            if res in ('bad', 'fail'):
                failed.append(f'{res} {rel}')
            if i % 1000 == 0:
                print(i, counts, flush=True)
    (root / 'failed.txt').write_text('\n'.join(failed) + '\n')
    print('done', counts, flush=True)


if __name__ == '__main__':
    main(sys.argv[1])
