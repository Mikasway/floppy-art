# Floppy art

Cartridge label scans and game logos for [Floppy](https://github.com/Mikasway/floppy), the cart-shelf
frontend for 3:2 handhelds: Game Boy, Game Boy Color, Game Boy Advance, NES, Super Nintendo,
Mega Drive, Master System, Game Gear and Neo Geo; and, for a small set of games only, Nintendo DS,
PlayStation, PSP and Dreamcast. PlayStation and Dreamcast games also have the front of their box.

## Layout

- `<PLATFORM>.json`, one per system: a dump's CRC32 (Neo Geo: the set name, in lower case, such as
  `mslug`) mapped to its art:
  `{"support-texture": "files/ab/<sha1>.webp", "wheel": "files/cd/<sha1>.webp", "region": "us"}`.
  `support-texture` is the label scan, `wheel` the game's logo; either may be missing.
- `NDS.json`, `PS1.json`, `PSP.json`, `DC.json`: the same form, with no `wheel`. In `PS1.json` and
  `DC.json`, `box` is the front of the game's box; the label or the box may be missing. NDS is
  keyed by the ROM's CRC32 (whole file), PS1, PSP and Dreamcast (DC) by the game's file name without
  extension, as is (a `.m3u` gives its own name). The pictures are already cropped and sized the way
  Floppy shows them (NDS 1024×1104 cartridge sticker, PS1 1024×1024 disc, PSP 1280×661 whole disc
  cut out and centred, DC 1024×1024 whole disc cut out and centred, transparent corners; the newer
  PS1 and DC discs are 512×512), and named by the SHA-1 of the cropped PNG.
- `fronts/PS1.json`, `fronts/DC.json`: for each game, which picture of libretro-thumbnails is the front
  of its box. No picture is kept there: see *Box cards*.
- `files/`: the pictures, WebP (quality 90, original size), named by the SHA-1 of the scan they
  were made from.
- `tools/`: the scripts that built this set (filter, download, conversion; `crop_labels.py` and
  `import_local.py` for NDS, PS1, PSP and DC; `dc_games.txt`, the Dreamcast games to fetch first),
  and `check_art.py`, which checks it.
- `sources.json`: where each picture comes from.

## Adding a picture

- An official picture first: a scan of the real label, disc or box. A remade one is accepted only
  when no good scan exists, and it is marked `remade` in `sources.json`.
- Never enlarged, not blurred, not cut, no empty band; a disc is centred, with transparent corners.
- At most 2048 pixels a side and 2 MB: Floppy refuses more. The usual sizes and shapes of each
  system are at the top of `tools/check_art.py`.
- The first 8 digits of its file name go in `sources.json`, in the group that has its source, its
  licence and its kind: `official`, `remade`, or `unknown` when nothing proves it. Today every
  picture is `unknown`: nobody has sorted the scans from the remade ones yet.

Then run the check (Python and Pillow), on the whole set or on some systems only:

```sh
python tools/check_art.py .
python tools/check_art.py . PS1 DC
```

`REFUSE` lines are certain faults (exit code 1); `LOOK` lines are suspicions, to look at by eye.

## Box cards

A card names a picture instead of copying it: Floppy downloads it from
[libretro-thumbnails](https://github.com/libretro-thumbnails), at the `commit` written at the top of
the file, and refuses it when its SHA-256 or its size is not the one of the card.

- `ok`: looked at by eye; a real front, upright, the right game, no sticker or watermark. `region` is
  the region of the box: the game's own first, then France, Europe, America. `crop` is x, y, width and
  height in the picture; `fit` is the size to keep, 512 at most, never enlarged.
- `refused`: there is one, but not good enough; `why` is `flyer`, `fake`, `sticker`, `damaged` or `small`.
- `absent`: libretro has none.

```sh
python tools/fronts.py PS1 DC --cache some/folder   # finds and measures the new games, as `todo`
python tools/fronts.py --check                      # refuses a `todo`, and any wrong card
```

Look at each `todo` picture in that folder before writing `ok`.

## Sources and licence

The pictures come from [ScreenScraper](https://www.screenscraper.fr/) and its communities
(ScreenScraper, The Cover Project and others they credit), published under
**Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International**
([CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)). They were gathered from
the label set that slot. for Android's harvester builds from ScreenScraper, then re-encoded as
WebP: that change is the only one, save for 37 NES labels cut out of their scan and one logo made
smaller, and this set is shared under the same licence (see `LICENSE`).

The NDS, PS1 and PSP labels come from ScreenScraper too (fetched with Skyscraper, same licence),
then cropped locally to the label area (`tools/crop_labels.py`) and re-encoded as WebP. They cover
only the games of one personal library (NDS 49, PS1 100, PSP 79), ROM hacks left out; 7 of the PS1 ones have since been replaced.

**Not from ScreenScraper**, and not covered by the licence above: the 123 box fronts (PS1 101,
Dreamcast 22) and 55 disc pictures (PS1 43, Dreamcast 12) added on 2027-01-01. They come from the
[LaunchBox Games Database](https://gamesdb.launchbox-app.com/) and
[libretro-thumbnails](https://github.com/libretro-thumbnails), cropped to the front of the box or
to the disc. This set gives no licence for them: they stay the property of their respective owners.
French boxes come first, then European ones; the American box is used for the three games never
released in Europe. For games on several discs, each disc has its own picture, checked by eye.

`tools/dc_games.txt` lists the Dreamcast games to fetch next.

Game CRC32s and names: [libretro-database](https://github.com/libretro/libretro-database)
(CC BY-SA 4.0).

Not included, because their authors gave them to other projects personally or under no stated
licence: ROM hack labels, the labels of slot. original's own art set, and community-contributed
manual labels.

Non-commercial use only. Game titles, logos and label artwork remain the property of their
respective owners; this set is offered for personal use with games you own.
