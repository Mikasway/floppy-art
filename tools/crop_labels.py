"""Crop the label area of Skyscraper textures per platform and fit it to Floppy's Label::full size.

usage: python -I crop_labels.py CACHE PLATFORM OUT_DIR [SKIP_LIST]
  CACHE      a Skyscraper cache of one platform (db.xml, quickid.xml, textures/)
  PLATFORM   GBA, SNES, MD, NDS, PSP, PS1 or DC
  OUT_DIR    writes OUT_DIR/<PLATFORM>/<rom stem>.png
  SKIP_LIST  optional file, one ROM file name per line to leave out

Provenance: the script that produced the NDS, PS1 and PSP labels of this set (Floppy's
target/art-check/labels-preview2), copied as is; this docstring and DC were added.
"""
# Recadrage zone etiquette par plateforme, puis mise au format Floppy (taille Label::full).
import sys, os, re, html, statistics
from PIL import Image, ImageDraw
Image.MAX_IMAGE_PIXELS = 4_000_000  # bound, never disabled (textures are ~600x600)
SIZE = {'GBA': (1280, 661), 'SNES': (1280, 661), 'PSP': (1280, 661), 'MD': (1024, 1024), 'PS1': (1024, 1024), 'DC': (1024, 1024), 'NDS': (1024, 1104)}
BOX = {('GBA', (600, 355)): (85, 72, 522, 322),
       ('SNES', (600, 420)): (45, 22, 555, 200), ('SNES', (600, 390)): (125, 10, 475, 165),
       ('MD', (763, 600)): (135, 38, 632, 512),
       ('NDS', (571, 600)): (72, 48, 498, 508),
       ('PSP', (600, 597)): (35, 33, 565, 563)}
DISC = ('PSP', 'DC')  # the disc alone, cut out: these keep their alpha
cache, plat, out = sys.argv[1], sys.argv[2], sys.argv[3]
skip = {l.strip() for l in open(sys.argv[4], encoding='utf-8') if l.strip()} if len(sys.argv) > 4 else set()
q = open(os.path.join(cache, 'quickid.xml'), encoding='utf-8').read()
tex = dict(re.findall(r'<resource id="([0-9a-f]+)" type="texture"[^>]*>([^<]+)<', open(os.path.join(cache, 'db.xml'), encoding='utf-8').read()))
W, H = SIZE[plat]; ok = 0
def flat(im):
    bg = Image.new('RGBA', im.size, (0, 0, 0, 255)); bg.alpha_composite(im); return bg.convert('RGB')
for fp, i in re.findall(r'filepath="([^"]+)"[^>]*id="([0-9a-f]+)"', q):
    base = html.unescape(fp).replace('\\', '/').split('/')[-1]
    if '/Games/' in fp and fp.split('/Games/')[1].count('/') > 1: continue  # sous-dossier (ex. PS1/SBI)
    if base in skip or i not in tex: continue
    stem = os.path.splitext(base)[0]
    im = Image.open(os.path.join(cache, tex[i])).convert('RGBA')
    box = BOX.get((plat, im.size))
    if plat == 'PS1': box = (0, 0) + im.size
    if plat == 'DC':  # the scan's own transparency says where the disc is; anything else is left out, to look at by hand
        a = im.getchannel('A').point(lambda v: 255 if v >= 16 else 0); box = a.getbbox()
        w, h = (box[2] - box[0], box[3] - box[1]) if box else (0, 0)
        if min(w, h) < 200 or abs(w - h) > 0.02 * max(w, h) or any(a.getpixel(p) for p in ((box[0], box[1]), (box[2] - 1, box[1]), (box[0], box[3] - 1), (box[2] - 1, box[3] - 1))):
            print('PAS UN DISQUE DETOURE', plat, im.size, stem); continue
    if box is None: print('FORMAT INCONNU', plat, im.size, stem); continue
    im = im.crop(box)
    if plat in DISC:  # disque seul : masque circulaire
        m = Image.new('L', im.size, 0); ImageDraw.Draw(m).ellipse((0, 0) + im.size, fill=255)
        im.putalpha(Image.composite(im.getchannel('A'), m, m))
    if plat not in DISC: im = flat(im)  # PSP and DC keep their alpha: the corners around the disc stay transparent
    cw, ch = im.size
    edge = [im.getpixel((x, y)) for x in range(cw) for y in (0, ch - 1)] + [im.getpixel((x, y)) for y in range(ch) for x in (0, cw - 1)] if plat not in DISC else []
    pad = (0, 0, 0, 0) if plat in DISC else (0, 0, 0) if plat in ('PS1', 'SNES') else tuple(int(statistics.median(p[c] for p in edge)) for c in range(3))
    s = min(W / cw, H / ch); nw, nh = round(cw * s), round(ch * s)
    canvas = Image.new('RGBA' if plat in DISC else 'RGB', (W, H), pad)
    canvas.paste(im.resize((nw, nh), Image.LANCZOS), ((W - nw) // 2, (H - nh) // 2))  # RGBA paste without mask copies alpha as is
    os.makedirs(os.path.join(out, plat), exist_ok=True)
    canvas.save(os.path.join(out, plat, stem + '.png')); ok += 1
print(plat, ok)
