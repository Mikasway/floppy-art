"""Build Floppy's copy of the slot. for Android label set, minus what is not ours to rehost.

Kept: ScreenScraper scans and renders (CC BY-NC-SA 4.0), cleaned copies of them (label-fixes).
Dropped: the ROM hack labels (HACKS*.json and their reserved keys in GB/GBC/GBA, HACKS.extra),
slot. original's labels imported with Brandon Kowalski's personal permission (OLDSET.json),
and the community-contributed manual labels (no licence stated).

usage: python -I filter.py RAW_DIR OUT_DIR
Writes OUT_DIR/<PLATFORM>.json and OUT_DIR/files.txt (one file path per line).
"""
import json
import sys
from pathlib import Path

PLATFORMS = ('GB', 'GBC', 'GBA', 'NES', 'SNES', 'MD', 'SMS', 'GG', 'NEOGEO')


def main(raw, out):
    raw, out = Path(raw), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    old = json.loads((raw / 'OLDSET.json').read_text(encoding='utf-8'))
    banned = set(old.get('crc', {}).values())
    for v in old.get('hacks', {}).values():
        if isinstance(v, dict) and isinstance(v.get('rel'), str):
            banned.add(v['rel'])
    hacks = json.loads((raw / 'HACKS.json').read_text(encoding='utf-8'))
    for entries in hacks.values():
        banned.update(e[2] for e in entries if isinstance(e, list) and len(e) >= 3)
    manual = json.loads((raw / 'manual.json').read_text(encoding='utf-8'))
    banned_sha = {m['sha1'] for m in manual}
    extra = json.loads((raw / 'HACKS.extra.json').read_text(encoding='utf-8'))

    files, dropped = set(), 0
    for p in PLATFORMS:
        index = json.loads((raw / f'{p}.json').read_text(encoding='utf-8'))
        skip_keys = set(extra.get(p, []))
        kept = {}
        for key, entries in index.items():
            if key in skip_keys:
                dropped += len(entries)
                continue
            good = []
            for e in entries:
                f = e[2] if len(e) >= 3 else ''
                if f in banned or Path(f).stem in banned_sha:
                    dropped += 1
                    continue
                good.append(e)
                files.add(f)
            kept[key] = good
        (out / f'{p}.json').write_text(json.dumps(kept, sort_keys=True, separators=(',', ':')),
                                       encoding='utf-8')
        print(p, len(kept), 'dumps')
    (out / 'files.txt').write_text('\n'.join(sorted(files)) + '\n', encoding='utf-8')
    print(len(files), 'files kept,', dropped, 'entries dropped')


if __name__ == '__main__':
    main(*sys.argv[1:3])
