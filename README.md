# Floppy art

Cartridge label scans and game logos for [Floppy](https://github.com/Mikasway/floppy), the cart-shelf
frontend for 3:2 handhelds: Game Boy, Game Boy Color, Game Boy Advance, NES, Super Nintendo,
Mega Drive, Master System, Game Gear and Neo Geo; and, for a small set of games only, Nintendo DS,
PlayStation and PSP. Dreamcast is ready to be filled: its index holds no game yet.

## Layout

- `<PLATFORM>.json`, one per system: a dump's CRC32 (Neo Geo: the set name, in lower case, such as
  `mslug`) mapped to its art:
  `{"support-texture": "files/ab/<sha1>.webp", "wheel": "files/cd/<sha1>.webp", "region": "us"}`.
  `support-texture` is the label scan, `wheel` the game's logo; either may be missing.
- `NDS.json`, `PS1.json`, `PSP.json`, `DC.json`: the same form, label only (no `wheel`). NDS is
  keyed by the ROM's CRC32 (whole file), PS1, PSP and Dreamcast (DC) by the game's file name without
  extension, as is (a `.m3u` gives its own name). The pictures are already cropped and sized the way
  Floppy shows them (NDS 1024×1104 cartridge sticker, PS1 1024×1024 disc, PSP 1280×661 whole disc
  cut out and centred, DC 1024×1024 whole disc cut out and centred, transparent corners), and named
  by the SHA-1 of the cropped PNG.
- `files/`: the pictures, WebP (quality 90, original size), named by the SHA-1 of the scan they
  were made from.
- `tools/`: the scripts that built this set (filter, download, conversion; `crop_labels.py` and
  `import_local.py` for NDS, PS1, PSP and DC; `dc_games.txt`, the Dreamcast games to fetch first).

## Sources and licence

The pictures come from [ScreenScraper](https://www.screenscraper.fr/) and its communities
(ScreenScraper, The Cover Project and others they credit), published under
**Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International**
([CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)). They were gathered from
the label set that slot. for Android's harvester builds from ScreenScraper, then re-encoded as
WebP: that change is the only one, and this set is shared under the same licence (see `LICENSE`).

The NDS, PS1 and PSP labels come from ScreenScraper too (fetched with Skyscraper, same licence),
then cropped locally to the label area (`tools/crop_labels.py`) and re-encoded as WebP. They cover
only the games of one personal library (NDS 49, PS1 100, PSP 79), ROM hacks left out. One PS1
label whose ScreenScraper picture shows another game is left out too, until it is scraped
again (`EXCLUDED` in `tools/import_local.py`).

Dreamcast: 0 games so far. Its disc labels will come from ScreenScraper the same way, under the same
licence, starting with the well-known games listed in
`tools/dc_games.txt`; a game whose disc ScreenScraper does not have gets no entry.

Game CRC32s and names: [libretro-database](https://github.com/libretro/libretro-database)
(CC BY-SA 4.0).

Not included, because their authors gave them to other projects personally or under no stated
licence: ROM hack labels, the labels of slot. original's own art set, and community-contributed
manual labels.

Non-commercial use only. Game titles, logos and label artwork remain the property of their
respective owners; this set is offered for personal use with games you own.
