"""Builds every pixel-art costume for the Trash Rain Scratch game.

All costumes are PNGs saved at Scratch's "bitmapResolution 2", which means
2 image pixels = 1 Scratch stage pixel. Most art is drawn on a small grid
("art pixels") and then blown up with nearest-neighbour scaling so it stays
crisp and blocky.

Run:  python3 build_assets.py <out_dir>
It writes the PNGs plus manifest.json (costume names + rotation centres).
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = ImageFont.truetype(os.path.join(HERE, "fonts", "PressStart2P.woff"), 8)

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "build")
os.makedirs(OUT, exist_ok=True)

K = (27, 21, 34, 255)            # outline colour used everywhere
WHITE = (255, 255, 255, 255)
GOLD = (255, 214, 80, 255)

# Colours of the three bins (taken from the trash-can picture)
BIN_COL = {
    "recycle": (57, 184, 38, 255),
    "reuse": (95, 141, 208, 255),
    "reduce": (223, 37, 38, 255),
    "compost": (245, 150, 40, 255),
    "b3": (255, 120, 40, 255),
}
BIN_DARK = {
    "recycle": (30, 112, 14, 255),
    "reuse": (50, 92, 150, 255),
    "reduce": (139, 24, 26, 255),
    "compost": (175, 95, 20, 255),
    "b3": (150, 50, 20, 255),
}

manifest = {}  # sprite -> list of {name, file, cx, cy}

# Every picture with words is made twice: English, and Bahasa Indonesia with "@id" added to its name.
LANGS = [("en", ""), ("id", "@id")]
CUR = {"lang": "en", "sfx": ""}


def T(en, id_):
    """Pick the English or the Indonesian text for the language being drawn."""
    return en if CUR["lang"] == "en" else id_


def save(sprite, name, img, cx=None, cy=None, lang=False):
    """Save a costume. cx, cy = rotation centre in image pixels. lang=True adds the language suffix."""
    if lang:
        name += CUR["sfx"]
    if any(c["name"] == name for c in manifest.get(sprite, [])):
        return                       # pictures without words are only needed once
    folder = os.path.join(OUT, sprite)
    os.makedirs(folder, exist_ok=True)
    fname = name.replace(" ", "_").replace("/", "_") + ".png"
    path = os.path.join(folder, fname)
    img.save(path, optimize=True)
    w, h = img.size
    manifest.setdefault(sprite, []).append({
        "name": name,
        "file": os.path.relpath(path, OUT),
        "cx": w // 2 if cx is None else cx,
        "cy": h // 2 if cy is None else cy,
    })


# ---------------------------------------------------------------- helpers
def rgba(c, a=255):
    return (c[0], c[1], c[2], a)


def shade(c, f):
    """f > 1 lightens, f < 1 darkens."""
    if f >= 1:
        return tuple(int(v + (255 - v) * (f - 1)) for v in c[:3]) + (c[3] if len(c) > 3 else 255,)
    return tuple(int(v * f) for v in c[:3]) + (c[3] if len(c) > 3 else 255,)


def up(img, s):
    return img.resize((img.width * s, img.height * s), Image.NEAREST)


def grid(rows, pal):
    h, w = len(rows), len(rows[0])
    for r in rows:
        assert len(r) == w, (r, len(r), w)
    a = np.zeros((h, w, 4), np.uint8)
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            if ch != ".":
                a[y, x] = pal[ch]
    return Image.fromarray(a, "RGBA")


def mask_of(img):
    return np.asarray(img)[..., 3] > 0


def dilate(m, diag=True):
    out = m.copy()
    out[1:, :] |= m[:-1, :]
    out[:-1, :] |= m[1:, :]
    out[:, 1:] |= m[:, :-1]
    out[:, :-1] |= m[:, 1:]
    if diag:
        out[1:, 1:] |= m[:-1, :-1]
        out[1:, :-1] |= m[:-1, 1:]
        out[:-1, 1:] |= m[1:, :-1]
        out[:-1, :-1] |= m[1:, 1:]
    return out


def add_outline(img, col=K, diag=True, pad=1):
    """Pads by `pad` and draws a 1px outline around the opaque area."""
    img = ImageOps.expand(img, pad, (0, 0, 0, 0))
    a = np.asarray(img).copy()
    m = a[..., 3] > 0
    ring = dilate(m, diag) & ~m
    a[ring] = col
    return Image.fromarray(a, "RGBA")


def text_art(s, fg=WHITE, outline=K, shadow=None, grad=None):
    """Pixel text with 1 art pixel = 1 font pixel. Returns RGBA image."""
    w = 8 * len(s)
    m = Image.new("L", (w, 8), 0)
    d = ImageDraw.Draw(m)
    d.fontmode = "1"
    d.text((0, 0), s, font=FONT, fill=255)
    mask = np.asarray(m) > 127
    # trim the empty column at the right of the last glyph
    cols = np.where(mask.any(axis=0))[0]
    if len(cols):
        mask = mask[:, : cols.max() + 1]
    h, w = mask.shape
    pad = 1 if outline else 0
    sh = 1 if shadow else 0
    a = np.zeros((h + 2 * pad + sh, w + 2 * pad + sh, 4), np.uint8)
    full = np.zeros(a.shape[:2], bool)
    full[pad:pad + h, pad:pad + w] = mask
    if shadow:
        sm = np.zeros_like(full)
        sm[1:, 1:] = full[:-1, :-1]
        if outline:
            sm = dilate(sm)
        a[sm] = shadow
    if outline:
        ring = dilate(full)
        a[ring] = outline
    if grad:
        for y in range(a.shape[0]):
            gy = min(max(y - pad, 0), 7)
            row = full[y]
            a[y, row] = grad[gy]
    else:
        a[full] = fg
    return Image.fromarray(a, "RGBA")


def text(s, scale, fg=WHITE, outline=K, shadow=None, grad=None):
    return up(text_art(s, fg, outline, shadow, grad), scale)


def rrect(w, h, fill, border=K, hi=None, lo=None, lo_rows=2, cut=1, inner=None):
    """Rounded pixel rectangle in art pixels."""
    a = np.zeros((h, w, 4), np.uint8)
    a[:, :] = fill
    if hi:
        a[1, :] = hi
    if lo:
        a[h - 1 - lo_rows:h - 1, :] = lo
    if inner:
        a[1, 1:w - 1] = inner
        a[h - 2, 1:w - 1] = inner
        a[1:h - 1, 1] = inner
        a[1:h - 1, w - 2] = inner
    a[0, :] = border
    a[h - 1, :] = border
    a[:, 0] = border
    a[:, w - 1] = border
    # cut corners
    for (y, x) in [(0, 0), (0, w - 1), (h - 1, 0), (h - 1, w - 1)]:
        a[y, x] = (0, 0, 0, 0)
    if cut >= 2:
        for (y, x) in [(0, 1), (1, 0), (0, w - 2), (1, w - 1), (h - 1, 1), (h - 2, 0), (h - 1, w - 2), (h - 2, w - 1)]:
            a[y, x] = (0, 0, 0, 0)
        for (y, x) in [(1, 1), (1, w - 2), (h - 2, 1), (h - 2, w - 2)]:
            a[y, x] = border
    return Image.fromarray(a, "RGBA")


def paste(base, img, x, y):
    base.alpha_composite(img, (int(x), int(y)))


def paste_c(base, img, cx, y):
    """Paste horizontally centred around cx."""
    paste(base, img, int(cx - img.width / 2), y)


# ------------------------------------------------------- the 3 trash cans
def extract_cans():
    """Turns the uploaded trash-can picture into clean 23x28 pixel art."""
    a = np.asarray(Image.open(os.path.join(HERE, "source", "trash-cans.jpg")).convert("RGB")).astype(float)
    bgc = np.array([90, 109, 105.0])
    boxes = {"recycle": (118, 267, 81, 262), "reuse": (375, 524, 81, 262), "reduce": (118, 267, 370, 551),
             "compost": (378, 527, 370, 551)}
    cans = {}
    for name, (x0, x1, y0, y1) in boxes.items():
        W, H = 23, 28
        pw, ph = (x1 - x0 + 1) / W, (y1 - y0 + 1) / H
        cells = np.zeros((H, W, 3))
        for j in range(H):
            for i in range(W):
                cx, cy = x0 + (i + 0.5) * pw, y0 + (j + 0.5) * ph
                patch = a[int(cy - 1.6):int(cy + 1.6) + 1, int(cx - 1.6):int(cx + 1.6) + 1].reshape(-1, 3)
                cells[j, i] = np.median(patch, axis=0)
        pal = []
        for col in cells.reshape(-1, 3):
            for p in pal:
                if np.abs(p[0] - col).sum() < 45:
                    p[1].append(col)
                    break
            else:
                pal.append([col, [col]])
        means = [np.mean(p[1], axis=0) for p in pal]
        img = np.zeros((H, W, 4), np.uint8)
        for j in range(H):
            for i in range(W):
                m = means[int(np.argmin([np.abs(mm - cells[j, i]).sum() for mm in means]))]
                if np.abs(m - bgc).sum() < 30:
                    continue
                img[j, i] = (*[int(round(v)) for v in m], 255)
        dark = (img[..., 3] == 255) & (img[..., :3].astype(int).sum(axis=2) < 40)
        img[dark] = K
        if name in SYMBOLS:
            add_symbol(img, SYMBOLS[name])
        cans[name] = Image.fromarray(img, "RGBA")
    return cans


# Every bin gets its own symbol so colour-blind players can tell them apart
SYMBOLS = {
    "reuse": ["..WWWW.W.", ".W....WW.", "W....WWW.", "W........", "W.......W", "W.......W", ".W.....W.",
              "..WWWWW.."],
    "reduce": ["...WWW...", "...WWW...", "...WWW...", "WWWWWWWWW", ".WWWWWWW.", "..WWWWW..", "...WWW...",
               "....W...."],
    "compost": ["......WWW", "....WWWWW", "..WWWW.WW", ".WWW..WWW", ".WW..WWW.", ".W.WWWW..", "W.WWW....",
                "W........"],
}


def add_symbol(img, rows):
    """Replace the recycle arrows printed on the can with another symbol."""
    light = (img[..., :3].astype(int).min(axis=2) > 190) & (img[..., 3] > 0)
    ys, xs = np.where(light)
    body = img[14:24, 4:19].reshape(-1, 4)
    ok = (body[:, 3] > 0) & (body[:, :3].astype(int).sum(1) > 60) & (body[:, :3].min(1) < 190)
    cols, counts = np.unique(body[ok], axis=0, return_counts=True)
    main = cols[np.argmax(counts)]
    lc = img[ys[0], xs[0]].copy()
    img[light] = main
    h, w = len(rows), len(rows[0])
    cx, cy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2
    ox, oy = int(round(cx - (w - 1) / 2)), int(round(cy - (h - 1) / 2))
    for j, r in enumerate(rows):
        for i, ch in enumerate(r):
            if ch == "W":
                img[oy + j, ox + i] = lc


CANS = extract_cans()

# ---------------------------------------------------------- trash items
P = {"K": K}


def pal(**kw):
    d = dict(P)
    for k, v in kw.items():
        d[k] = rgba(v)
    return d


ITEMS = []  # (name, short tag, bin, art image)

soda = grid([
    "................",
    ".....KKKKKK.....",
    "....KSSSSSSK....",
    "....KssSSssK....",
    "....KhRRRRrK....",
    "....KhRRRRrK....",
    "....KhWWRRrK....",
    "....KhRWWRrK....",
    "....KhRRWWrK....",
    "....KhRRRWrK....",
    "....KhRRRRrK....",
    "....KhRRRRrK....",
    "....KssssssK....",
    "....KSSSSSSK....",
    ".....KKKKKK.....",
    "................",
], pal(S=(222, 228, 234), s=(150, 160, 172), R=(226, 52, 58), r=(160, 30, 42), h=(255, 140, 140), W=(255, 255, 255)))

bottle = grid([
    "......KKKK......",
    "......KBBK......",
    "......KbbK......",
    ".....KKKKKK.....",
    ".....KcwccK.....",
    "....KcwcccCK....",
    "....KcwcccCK....",
    "....KLLLLLlK....",
    "....KLWWLLlK....",
    "....KLLLLLlK....",
    "....KcwcccCK....",
    "....KcwcccCK....",
    "....KcwcccCK....",
    "....KccccCCK....",
    ".....KKKKKK.....",
    "................",
], pal(B=(50, 120, 220), b=(30, 80, 160), c=(190, 232, 245), w=(255, 255, 255), C=(130, 190, 215),
       L=(60, 170, 90), l=(40, 120, 60), W=(255, 255, 255)))

# plain wrapping paper (passes the scrunch test) with a folded corner
wrap = grid([
    "................",
    "..KKKKKKKKK.....",
    "..KRRRRRRRKK....",
    "..KRWRRRWRKwK...",
    "..KRRRRRRRKwwK..",
    "..KRRRWRRRKKKKK.",
    "..KRWRRRRRRWRrK.",
    "..KRRRRRWRRRRrK.",
    "..KRRWRRRRRWRrK.",
    "..KRRRRRRRRRRrK.",
    "..KRWRRRWRRRRrK.",
    "..KRRRRRRRRWRrK.",
    "..KRRRWRRRRRRrK.",
    "..KrrrrrrrrrrrK.",
    "..KKKKKKKKKKKKK.",
    "................",
], pal(R=(205, 45, 55), r=(150, 30, 40), W=(255, 235, 235), w=(235, 225, 205)))

xcard = grid([
    "................",
    "..KKKKKKKKKKK...",
    "..KRRRRRRRRRK...",
    "..KRWWWYWWWRKK..",
    "..KRWWGGGWWRKsK.",
    "..KRWWWGWWWRKsK.",
    "..KRWWGGGWWRKsK.",
    "..KRWGGGGGWRKsK.",
    "..KRWWWbWWWRKsK.",
    "..KRWWWWWWWRKsK.",
    "..KRWmmmmmWRKsK.",
    "..KRWWWWWWWRKsK.",
    "..KRRRRRRRRRKsK.",
    "..KKKKKKKKKKKsK.",
    "...KKKKKKKKKKKK.",
    "................",
], pal(R=(200, 45, 55), W=(250, 248, 238), Y=(255, 210, 50), G=(50, 150, 70), b=(120, 80, 40),
       m=(200, 60, 70), s=(215, 210, 195)))

giftbox = grid([
    "................",
    "....KK....KK....",
    "...KGGK..KGGK...",
    "...KGgGKKGgGK...",
    "....KGGGGGGK....",
    "..KKKKKGGKKKKK..",
    "..KRRRRGGRRRRK..",
    "..KrrrrGGrrrrK..",
    "..KKKKKGGKKKKK..",
    "...KRRRGGRRRK...",
    "...KRWRGGRRrK...",
    "...KRRRGGRRrK...",
    "...KRRRGGRRrK...",
    "...KRRRGGRRrK...",
    "...KrrrGgrrrK...",
    "...KKKKKKKKKK...",
], pal(R=(215, 50, 60), r=(160, 32, 45), W=(255, 150, 150), G=(70, 180, 80), g=(40, 120, 50)))

giftbag = grid([
    "................",
    ".....KKKKKK.....",
    "....KK....KK....",
    "....K......K....",
    "..KKKKKKKKKKKK..",
    "..KGGGGGGGGGgK..",
    "..KGGGGYGGGGgK..",
    "..KGGGYYYGGGgK..",
    "..KGGYYYYYGGgK..",
    "..KGGGYYYGGGgK..",
    "..KGGGYGYGGGgK..",
    "..KGGGGGGGGGgK..",
    "..KGGGGGGGGGgK..",
    "..KggggggggggK..",
    "..KKKKKKKKKKKK..",
    "................",
], pal(G=(45, 150, 85), g=(30, 105, 60), Y=(255, 215, 70)))

bow = grid([
    "................",
    "................",
    ".KKK........KKK.",
    "KRRRKK....KKRRRK",
    "KRWRRRK..KRRRWRK",
    "KRRRRRRKKRRRRRRK",
    "KRRRRRKRRKRRRRRK",
    ".KrRRKKRRKKRRrK.",
    "..KKKrKKKKrKKK..",
    "....KRRKKRRK....",
    "...KRRK..KRRK...",
    "...KRK....KRK...",
    "..KRK......KRK..",
    "..KKK......KKK..",
    "................",
    "................",
], pal(R=(225, 55, 70), r=(160, 35, 50), W=(255, 170, 175)))

sweater = grid([
    "................",
    "................",
    "....KKK..KKK....",
    "..KKGGGKKGGGKK..",
    ".KGGGGGGGGGGGGK.",
    "KGWGWGWGWGWGWGWK",
    "KRRRKGGGGGGKRRRK",
    ".KKKKGWGGWGKKKK.",
    "....KGGGGGGK....",
    "....KGGYGGGK....",
    "....KGYYYGGK....",
    "....KGGYGGGK....",
    "....KWGWGWGK....",
    "....KRRRRRRK....",
    "....KKKKKKKK....",
    "................",
], pal(G=(40, 140, 75), W=(250, 250, 250), R=(210, 45, 55), Y=(255, 210, 60)))

glitter = grid([
    "............W...",
    ".....KKKKK.WWW..",
    "...KKMmMMMKKW...",
    "..KMMMYMMmMMK...",
    "..KmMMMMKMMMMK..",
    ".KMMYMMKMMMYMK..",
    ".KMMMMMMMMMMMK..",
    ".KMmMKMMMYMMmK..",
    ".KMMMMMYMMMMK...",
    "..KMYMMMMmMMK...",
    "..KMMMmMMMMK....",
    "...KKMMMYKK.....",
    ".....KKKK.......",
    "..W.............",
    ".WWW............",
    "..W.............",
], pal(M=(160, 80, 200), m=(215, 160, 245), Y=(255, 225, 90), W=(255, 255, 255)))


def make_tinsel():
    a = np.zeros((16, 16, 4), np.uint8)
    for x in range(1, 15):
        yc = 8 + 3.2 * math.sin((x - 1) / 2.2)
        for dy in range(-2, 3):
            y = int(round(yc + dy))
            col = (255, 214, 80, 255) if (x + dy) % 2 == 0 else (225, 150, 35, 255)
            if abs(dy) == 2 and x % 2:
                col = (255, 248, 200, 255)
            a[y, x] = col
    m = a[..., 3] > 0
    a[dilate(m, diag=False) & ~m] = K
    return Image.fromarray(a, "RGBA")


tinsel = make_tinsel()

plate = grid([
    "................",
    "................",
    "................",
    "....KKKKKKKK....",
    "..KKRRRRRRRRKK..",
    ".KRRWWWWWWWWRRK.",
    "KRRWWWWWWWWWWRRK",
    "KRWWWWWGrWWWWWRK",
    "KRWWWWGGrrWWWWRK",
    "KRRWWWWWWWWWWRRK",
    ".KRRWWWWWWWWRRK.",
    "..KKRRRRRRRRKK..",
    "....KKKKKKKK....",
    "................",
    "................",
    "................",
], pal(R=(215, 55, 60), W=(250, 250, 246), G=(60, 150, 70), r=(235, 45, 50)))

pcup = grid([
    "................",
    "..KKKKKKKKKKKK..",
    "..KWWWWWWWWWWK..",
    "..KRRRRRRRRRrK..",
    "...KRhRRRRRrK...",
    "...KRhRRRRRrK...",
    "...KRRRRRRRrK...",
    "...KWWWWWWWWK...",
    "....KRhRRRrK....",
    "....KRhRRRrK....",
    "....KRRRRRrK....",
    "....KRRRRRrK....",
    ".....KrrrrK.....",
    ".....KKKKKK.....",
    "................",
    "................",
], pal(W=(250, 250, 250), R=(220, 45, 55), r=(160, 30, 40), h=(255, 140, 140)))

orange = grid([
    "................",
    "................",
    "................",
    "..K..........K..",
    "..KK........KK..",
    ".KOOK......KOOK.",
    ".KOwOKKKKKKOwOK.",
    ".KOwwwwwwwwwwOK.",
    ".KOOwwwwwwwwOOK.",
    "..KOOOOOOOOOOK..",
    "..KOOOOOOOOOoK..",
    "...KOOOOOOOoK...",
    "....KKooooKK....",
    "......KKKK......",
    "................",
    "................",
], pal(O=(250, 150, 35), o=(200, 105, 25), w=(255, 240, 205)))

carrot = grid([
    "................",
    "..........K.K...",
    ".........KGKGK..",
    "........KGGKGK..",
    ".......KKKGGK...",
    "......KOOOKK....",
    ".....KOOoOK.....",
    "....KOOOOOK.....",
    "...KOoOOOK......",
    "..KOOOOoK.......",
    ".KOOOOOK..KK....",
    ".KOoOOK..KOOK...",
    "KOOOK...KOoOK...",
    "KKKK.....KOK....",
    ".........KK.....",
    "................",
], pal(O=(245, 135, 40), o=(200, 95, 25), G=(80, 170, 70)))


pine_branch = grid([
    "................",
    ".......KK.......",
    "......KGGK......",
    ".....KGGGgK.....",
    "......KGgK......",
    ".....KGGGgK.....",
    "....KGGWGGgK....",
    ".....KGGGgK.....",
    "....KGGGGGgK....",
    "...KGWGGGGGgK...",
    "....KKGGGgKK....",
    "...KGGGGGWGgK...",
    "..KGGGGGGGGGgK..",
    "..KKKKKbbKKKKK..",
    "......KbbK......",
    "......KKKK......",
], pal(G=(55, 150, 75), g=(35, 110, 55), W=(245, 250, 255), b=(120, 80, 40)))


rice = grid([
    "................",
    "................",
    "................",
    "................",
    "......KKKK......",
    "....KKWWWWKK....",
    "...KWWwWWWWWK...",
    "..KWWWWWWwWWWK..",
    "..KWwWWWWWWWWK..",
    ".KKKKKKKKKKKKKK.",
    "KGGGGGGGGGGGGGGK",
    ".KGgGGGgGGGgGGK.",
    "..KKKKKKKKKKKK..",
    "................",
    "................",
    "................",
], pal(W=(252, 252, 246), w=(220, 220, 210), G=(70, 170, 70), g=(40, 120, 45)))

# ---------------------------------------------------------- B3 (hazardous) items
battery = grid([
    "................",
    ".......KK.......",
    "......KssK......",
    "....KKKKKKKK....",
    "....KCccccCK....",
    "....KCccccCK....",
    "....KkkkkkkK....",
    "....KkhkWkkK....",
    "....KkhWWWkK....",
    "....KkhkWkkK....",
    "....KkhkkkkK....",
    "....KkhkkkkK....",
    "....KkkkkkkK....",
    "....KssssssK....",
    "....KKKKKKKK....",
    "................",
], pal(s=(200, 205, 215), c=(230, 140, 60), C=(180, 100, 40), k=(45, 45, 55), h=(90, 90, 105), W=(255, 255, 255)))


def make_fairy_lights():
    a = np.zeros((16, 16, 4), np.uint8)
    wire = (40, 90, 50, 255)
    for x in range(0, 16):
        y = int(round(4 + 2.5 * math.sin(x / 2.6)))
        a[y, x] = wire
    bulbs = [(2, (235, 60, 60)), (6, (255, 210, 50)), (10, (70, 150, 240)), (14, (90, 200, 90))]
    for bx, col in bulbs:
        by = int(round(4 + 2.5 * math.sin(bx / 2.6)))
        a[by + 1, bx] = (90, 95, 100, 255)
        for yy in range(by + 2, by + 6):
            for xx in range(bx - 1, bx + 1):
                if 0 <= xx < 16 and yy < 16:
                    a[yy, xx] = (*col, 255)
        if by + 2 < 16:
            a[by + 2, bx - 1] = (255, 255, 255, 255)
    # a broken bulb: cracked and grey
    a[12:14, 6:8] = (130, 130, 140, 255)
    m = a[..., 3] > 0
    a[dilate(m, diag=False) & ~m] = K
    return Image.fromarray(a, "RGBA")


fairy_lights = make_fairy_lights()

snowspray = grid([
    "................",
    ".......KKK......",
    "......KKwK......",
    ".....KKKKKK.....",
    ".....KqqqqK.....",
    "....KKKKKKKK....",
    "....KssssssK....",
    "....KRRRRRrK....",
    "....KRRBRRrK....",
    "....KRBBBRrK....",
    "....KRRBRRrK....",
    "....KRRRRRrK....",
    "....KRRRRRrK....",
    "....KssssssK....",
    "....KKKKKKKK....",
    "................",
], pal(w=(220, 220, 220), q=(220, 50, 60), s=(200, 205, 215), R=(240, 245, 252), r=(170, 185, 210),
       B=(80, 150, 235)))

WARN = grid([
    "...K...",
    "..KYK..",
    "..KKK..",
    ".KYKYK.",
    ".KYKYK.",
    "KYYYYYK",
    "KYYKYYK",
    "KKKKKKK",
], pal(Y=(255, 210, 40)))


def with_warning(art):
    img = art.copy()
    img.alpha_composite(WARN, (9, 8))
    return img


battery, fairy_lights, snowspray = with_warning(battery), with_warning(fairy_lights), with_warning(snowspray)


# ---------------------------------------------------------- power-ups: Christmas ornaments from Santa
def orb(fill, icon_rows, icon_pal):
    a = np.zeros((16, 16, 4), np.uint8)
    cx, cy, r = 7.5, 9.0, 6.4
    for y in range(16):
        for x in range(16):
            if math.hypot(x - cx, y - cy) <= r:
                a[y, x] = shade(rgba(fill), 1.25 - 0.45 * ((y - 2) / 13))
    a[1:3, 6:10] = (230, 190, 80, 255)                  # gold cap
    a[1, 6:10] = (255, 235, 150, 255)
    m = a[..., 3] > 0
    edge = dilate(m, diag=False) & ~m
    a[edge] = K
    a[0, 7:9] = K                                       # hook
    a[5, 5] = a[5, 6] = a[6, 4] = (255, 255, 255, 255)
    img = Image.fromarray(a, "RGBA")
    icon = add_outline(grid(icon_rows, icon_pal), K, diag=False)
    img.alpha_composite(icon, ((16 - icon.width) // 2, 9 - icon.height // 2 + 1))
    return img


slow_orb = orb((110, 190, 250), ["W.W.W", ".WWW.", "WWWWW", ".WWW.", "W.W.W"], pal(W=(255, 255, 255)))
magnet_orb = orb((70, 175, 90), ["WW.WW", "RR.RR", "WW.WW", "RRRRR", ".WWW."], pal(W=(255, 255, 255), R=(230, 45, 55)))
heart_orb = orb((255, 160, 175), ["RR.RR", "RRRRR", "RRRRR", ".RRR.", "..R.."], pal(R=(225, 35, 65)))
shield_orb = orb((70, 110, 220), ["..Y..", ".YYY.", "YYYYY", ".YYY.", "Y...Y"], pal(Y=(255, 215, 60)))


# ---------------------------------------------------------- the item table
ITEMS = [
    # ---- RECYCLE
    dict(key="wrap", en="Wrapping Paper", id="Kertas Kado", ten="WRAP PAPER", tid="KERTAS KADO", bin="recycle", art=wrap,
         fen=["Plain wrapping paper can be recycled.", "Do the scrunch test: if it stays in a",
              "ball, it can go in the recycling!"],
         fid=["Kertas kado polos bisa didaur ulang.", "Coba remas: kalau tetap menggumpal,",
              "berarti bisa didaur ulang!"]),
    dict(key="soda", en="Soda Can", id="Kaleng Soda", ten="SODA CAN", tid="KALENG", bin="recycle", art=soda,
         fen=["Party drinks! Aluminum cans can be", "recycled again and again. That saves",
              "about 95% of the energy."],
         fid=["Minuman pesta! Kaleng aluminium bisa", "didaur ulang terus-menerus. Hemat",
              "sekitar 95% energi."]),
    dict(key="xcard", en="Christmas Card", id="Kartu Natal", ten="XMAS CARD", tid="KARTU NATAL", bin="recycle",
         art=xcard,
         fen=["Paper Christmas cards can be recycled -", "but not the glittery parts!"],
         fid=["Kartu Natal kertas bisa didaur ulang -", "kecuali bagian yang berglitter!"]),
    dict(key="bottle", en="Plastic Bottle", id="Botol Plastik", ten="BOTTLE", tid="BOTOL", bin="recycle", art=bottle,
         fen=["Empty it, rinse it, then recycle it.", "Recycled bottles can become new bottles",
              "or even fabric for clothes!"],
         fid=["Kosongkan, bilas, lalu daur ulang.", "Botol daur ulang bisa jadi botol baru",
              "atau bahan kain untuk baju!"]),
    # ---- REUSE
    dict(key="giftbox", en="Gift Box", id="Kotak Kado", ten="GIFT BOX", tid="KOTAK KADO", bin="reuse", art=giftbox,
         fen=["Keep gift boxes and use them again", "for next year's presents."],
         fid=["Simpan kotak kado dan pakai lagi", "untuk hadiah tahun depan."]),
    dict(key="giftbag", en="Gift Bag", id="Tas Kado", ten="GIFT BAG", tid="TAS KADO", bin="reuse", art=giftbag,
         fen=["Gift bags can be used again and again.", "Fold them and save them!"],
         fid=["Tas kado bisa dipakai berkali-kali.", "Lipat dan simpan!"]),
    dict(key="bow", en="Ribbon Bow", id="Pita Kado", ten="RIBBON", tid="PITA", bin="reuse", art=bow,
         fen=["Ribbons and bows can't go in paper", "recycling - but they're perfect to reuse!"],
         fid=["Pita tidak bisa didaur ulang bersama", "kertas - tapi bisa dipakai lagi!"]),
    dict(key="sweater", en="Old Sweater", id="Sweter Lama", ten="SWEATER", tid="SWETER", bin="reuse", art=sweater,
         fen=["Give old sweaters to someone who needs", "them, or swap clothes with friends."],
         fid=["Berikan sweter lama ke orang yang", "membutuhkan, atau tukar dengan teman."]),
    # ---- REDUCE
    dict(key="glitter", en="Glitter Paper", id="Kertas Glitter", ten="GLITTER", tid="GLITTER", bin="reduce",
         art=glitter,
         fen=["Glitter and foil paper can't be recycled.", "Choose plain paper, or wrap gifts in",
              "cloth you can use again."],
         fid=["Kertas glitter dan foil tidak bisa didaur", "ulang. Pilih kertas polos, atau bungkus",
              "kado dengan kain."]),
    dict(key="tinsel", en="Plastic Tinsel", id="Rumbai Plastik", ten="TINSEL", tid="RUMBAI", bin="reduce", art=tinsel,
         fen=["Plastic tinsel is hard to recycle.", "Buy less, and keep it for next year."],
         fid=["Rumbai plastik sulit didaur ulang.", "Kurangi, dan simpan untuk tahun depan."]),
    dict(key="plate", en="Party Plate", id="Piring Pesta", ten="PLATE", tid="PIRING", bin="reduce", art=plate,
         fen=["Paper and plastic plates are thrown away", "after one party. Use plates you can wash!"],
         fid=["Piring kertas/plastik dibuang setelah", "sekali pesta. Pakai piring yang dicuci!"]),
    dict(key="pcup", en="Party Cup", id="Gelas Pesta", ten="PARTY CUP", tid="GELAS", bin="reduce", art=pcup,
         fen=["Party cups are used once and thrown", "away. Use cups you can wash instead!"],
         fid=["Gelas pesta dipakai sekali lalu dibuang.", "Lebih baik pakai gelas yang bisa dicuci!"]),
    # ---- COMPOST
    dict(key="orange", en="Orange Peel", id="Kulit Jeruk", ten="ORANGE PEEL", tid="KULIT JERUK", bin="compost",
         art=orange,
         fen=["Orange peels rot and turn into compost -", "food for plants!"],
         fid=["Kulit jeruk membusuk dan jadi kompos -", "makanan untuk tanaman!"]),
    dict(key="carrot", en="Veggie Peels", id="Kulit Sayur", ten="VEGGIE PEEL", tid="KULIT SAYUR", bin="compost",
         art=carrot,
         fen=["Peels from cooking Christmas dinner can", "go in the compost, not the trash."],
         fid=["Kulit sayur dari memasak makan malam", "Natal bisa jadi kompos."]),
    dict(key="pine", en="Pine Branch", id="Ranting Cemara", ten="PINE", tid="CEMARA", bin="compost", art=pine_branch,
         fen=["Real Christmas trees can be chipped into", "mulch or composted after Christmas."],
         fid=["Pohon Natal asli bisa dicacah jadi", "mulsa atau kompos setelah Natal."]),
    dict(key="rice", en="Leftover Rice", id="Sisa Nasi", ten="RICE", tid="SISA NASI", bin="compost", art=rice,
         fen=["Take only what you can eat - that's", "REDUCE! Leftovers can still become",
              "compost."],
         fid=["Ambil makanan secukupnya - itu namanya", "MENGURANGI! Sisanya masih bisa jadi",
              "kompos."]),
    # ---- B3 (hazardous)
    dict(key="battery", en="Toy Battery", id="Baterai Mainan", ten="BATTERY", tid="BATERAI", bin="b3", art=battery,
         fen=["Toy batteries have harmful metals like", "lead and cadmium. Take them to a B3 /",
              "battery drop-off point, not the trash."],
         fid=["Baterai mainan mengandung logam berbahaya", "seperti timbal dan kadmium. Bawa ke",
              "tempat pengumpulan limbah B3."]),
    dict(key="lights", en="Fairy Lights", id="Lampu Hias", ten="LIGHTS", tid="LAMPU HIAS", bin="b3", art=fairy_lights,
         fen=["Broken fairy lights are e-waste. Their", "wires can jam recycling machines - take",
              "them to an e-waste drop-off."],
         fid=["Lampu hias rusak = sampah elektronik.", "Kabelnya bisa merusak mesin daur ulang.",
              "Bawa ke tempat sampah elektronik."]),
    dict(key="spray", en="Snow Spray", id="Salju Semprot", ten="SNOW SPRAY", tid="SEMPROT", bin="b3", art=snowspray,
         fen=["Fake snow spray cans are under pressure.", "Never burn them or poke holes in them -",
              "they can explode!"],
         fid=["Kaleng salju semprot bertekanan tinggi.", "Jangan dibakar atau dilubangi -",
              "bisa meledak!"]),
]
POWERS = [("slow", slow_orb), ("magnet", magnet_orb), ("heart", heart_orb), ("shield", shield_orb)]
BINS = ["recycle", "reuse", "reduce", "compost"]
N_NORMAL = 16                       # kinds 1-16 normal trash, 17-19 B3, 20-23 power-ups
SKINS = [("classic", ""), ("gold", " gold"), ("candy", " candy"), ("snowy", " snowy")]


def bin_name(key):
    return {"recycle": T("RECYCLE", "DAUR ULANG"), "reuse": T("REUSE", "PAKAI LAGI"),
            "reduce": T("REDUCE", "KURANGI"), "compost": T("COMPOST", "KOMPOS"),
            "b3": T("B3 WASTE", "SAMPAH B3")}[key]


def bin_motto(key):
    return {"recycle": T("MAKE IT NEW!", "JADI BARU!"), "reuse": T("USE IT AGAIN!", "PAKAI BERULANG!"),
            "reduce": T("USE LESS!", "KURANGI PAKAINYA!"), "compost": T("FOOD FOR PLANTS!", "PUPUK TANAMAN!"),
            "b3": T("DON'T CATCH IT!", "JANGAN DITANGKAP!")}[key]


def item_name(it):
    return T(it["en"], it["id"])


def fitw(img, maxw, what):
    assert img.width <= maxw, f"[{CUR['lang']}] {what}: {img.width}px > {maxw}px"
    return img


HINT = (180, 190, 220, 255)
SHADOW = (10, 12, 30, 255)
GEO = {}


def stage_xy(bx, by):
    """bitmap (960x720, top-left origin) -> Scratch stage coordinates"""
    return bx / 2 - 240, 180 - by / 2


# ------------------------------------------------------------ bin skins
def skinned(key, skin):
    """Same can, different lid: gold, candy-cane stripes or snow. The body colour (= bin type) never changes."""
    a = np.asarray(CANS[key]).copy()
    if skin == "classic":
        return Image.fromarray(a, "RGBA")
    for y in range(1, 8):
        for x in range(23):
            px = a[y, x]
            if px[3] == 0 or tuple(px) == K:
                continue
            lum = px[:3].astype(float).mean() / 255
            if skin == "gold":
                col = shade((255, 200, 50, 255), 0.75 + 0.6 * lum)
            elif skin == "candy":
                col = shade((230, 45, 55, 255) if ((x + y) // 2) % 2 else (250, 248, 245, 255), 0.8 + 0.3 * lum)
            else:
                col = shade((245, 250, 255, 255), 0.82 + 0.2 * lum) if y < 6 else (200, 222, 245, 255)
            a[y, x] = col
    if skin == "snowy":
        # icicles hanging from the lid
        for x in range(3, 21, 4):
            if a[8, x, 3] and tuple(a[8, x]) != K:
                a[8, x] = (215, 235, 255, 255)
                if x % 8 == 3:
                    a[9, x] = (190, 220, 250, 255)
    return Image.fromarray(a, "RGBA")


def bin_image(key, skin="classic", squash=False):
    c = up(skinned(key, skin), 6)
    if squash:
        c = c.resize((int(c.width * 1.12) // 2 * 2, int(c.height * 0.86) // 2 * 2), Image.NEAREST)
    name = bin_name(key)
    lab = text(name, 3 if len(name) <= 8 else 2, WHITE, K)
    pw, ph = lab.width + 16, lab.height + 10
    plate = up(rrect(pw // 2, ph // 2, BIN_DARK[key], K, cut=1), 2)
    paste(plate, lab, (plate.width - lab.width) // 2, (plate.height - lab.height) // 2 + 1)
    W = max(c.width, plate.width)
    img = Image.new("RGBA", (W, c.height + 4 + plate.height), (0, 0, 0, 0))
    paste(img, c, (W - c.width) // 2, 0)
    paste(img, plate, (W - plate.width) // 2, c.height + 4)
    return img, W // 2, c.height - 84


def make_bins():
    for key in BINS:
        for skin, sfx in SKINS:
            for squash in (False, True):
                img, cx, cy = bin_image(key, skin, squash)
                name = key + sfx + (" squash" if squash else "")
                save("Bin", name, img, cx, cy, lang=True)
                save("Bin 2", name, img, cx, cy, lang=True)
    GEO["bin_half_h"] = 28 * 6 / 4
    GEO["bin_half_w"] = 23 * 6 / 4


SLOT_FILL = (40, 52, 96, 255)
HUD_H = 132
BOXES = [(550, 6), (686, 6), (822, 6)]


def make_slots():
    for key in BINS:
        name = bin_name(key)
        one = text(name, 2, BIN_COL[key], K)
        lines_ = [one] if one.width <= 124 else [text(w, 2, BIN_COL[key], K) for w in name.split()]
        c = up(CANS[key], 3 if len(lines_) == 1 else 2)
        img = Image.new("RGBA", (128, 106), SLOT_FILL)
        total = c.height + 2 + sum(l.height for l in lines_)
        y = (106 - total) // 2
        paste(img, c, (128 - c.width) // 2, y)
        y += c.height + 2
        for l in lines_:
            paste(img, l, (128 - l.width) // 2, y)
            y += l.height
        arr = np.asarray(img).copy()
        arr[0:16, 0:12] = 0
        img = Image.fromarray(arr, "RGBA")
        for n in (1, 2, 3):
            save(f"Mini Bin {n}", key, img, 64, 54, lang=True)


# ----------------------------------------------------------------- HUD
SWAP_ICON = grid([
    "..K.....",
    ".KWK....",
    "KWWWWWWK",
    ".KWK....",
    "..K..K..",
    "....KWK.",
    "KWWWWWWK",
    "....KWK.",
    ".....K..",
], pal(W=(255, 255, 255)))
TEAL = (30, 165, 150, 255)
P1_COL, P2_COL = (90, 170, 255, 255), (255, 110, 110, 255)


def hud_bar():
    base = Image.new("RGBA", (960, 720), (0, 0, 0, 0))
    bar = np.zeros((HUD_H, 960, 4), np.uint8)
    bar[:, :] = (24, 30, 58, 225)
    bar[HUD_H - 8:HUD_H - 4, :] = (94, 200, 255, 255)
    bar[HUD_H - 4:, :] = K
    bar[0:4, :] = (40, 50, 90, 230)
    base.alpha_composite(Image.fromarray(bar, "RGBA"), (0, 0))
    return base


def make_hud():
    base = hud_bar()
    paste(base, text(T("SCORE", "SKOR"), 2, GOLD), 20, 12)
    GEO["score_digits"] = [stage_xy(24 + 16 + 32 * i, 60) for i in range(5)]
    no_hearts = base.copy()
    paste(base, text(T("LIVES", "NYAWA"), 2, (255, 120, 140, 255)), 200, 12)
    GEO["hearts_xy"] = stage_xy(200, 62)
    GEO["combo_xy"] = stage_xy(232, 110)
    GEO["pause_xy"] = stage_xy(440, 62)
    GEO["hud_label_xy"] = stage_xy(20, 104)
    GEO["time_digits"] = [stage_xy(20 + 96 + 16 + 32 * i, 104) for i in range(3)]
    for i, (bx, by) in enumerate(BOXES):
        frame = up(rrect(68, 57, SLOT_FILL, K, inner=(70, 90, 150, 255), cut=2), 2)
        paste(base, frame, bx, by)
        paste(no_hearts, frame, bx, by)
        GEO[f"slot{i + 1}_xy"] = stage_xy(bx + 68, by + 58)
    for nh, b in (("", base), ("_nh", no_hearts)):
        pc = b.copy()
        paste_c(pc, up(SWAP_ICON, 2), 514, 14)
        mob = b.copy()
        pad = up(rrect(16, 27, TEAL, K, hi=shade(TEAL, 1.35), lo=shade(TEAL, 0.7), lo_rows=2, cut=2), 4)
        paste_c(pad, up(SWAP_ICON, 4), pad.width / 2, 36)
        paste(mob, pad, 482, 10)
        save("HUD", "hudp" + nh, pc, 480, 360, lang=True)
        save("HUD", "hudm" + nh, mob, 480, 360, lang=True)
    pc = base.copy()
    paste_c(pc, up(SWAP_ICON, 2), 514, 14)
    GEO["hud_keys"] = {"5": stage_xy(514, 66), "7": stage_xy(BOXES[0][0] + 6, BOXES[0][1] + 10),
                       "9": stage_xy(BOXES[1][0] + 6, BOXES[1][1] + 10),
                       "11": stage_xy(BOXES[2][0] + 6, BOXES[2][1] + 10)}
    mob = base.copy()
    pad = up(rrect(16, 27, TEAL, K, hi=shade(TEAL, 1.35), lo=shade(TEAL, 0.7), lo_rows=2, cut=2), 4)
    paste_c(pad, up(SWAP_ICON, 4), pad.width / 2, 36)
    paste(mob, pad, 482, 10)
    GEO["swap_pad"] = (1, 33, 121, 175)
    save("HUD", "hudp", pc, 480, 360, lang=True)
    save("HUD", "hudm", mob, 480, 360, lang=True)
    # two players
    two = hud_bar()
    paste(two, text("P1", 3, P1_COL), 20, 8)
    paste(two, text(T("A D move  W bin", "A D gerak  W tong"), 2, HINT, None), 20, 100)
    paste(two, text("P2", 3, P2_COL), 940 - 54, 8)
    hint2 = text(T("<- -> move  ^ bin", "<- -> gerak  ^ tong"), 2, HINT, None)
    paste(two, hint2, 940 - hint2.width, 100)
    GEO["score2_digits"] = [stage_xy(776 + 16 + 32 * i, 60) for i in range(5)]
    GEO["hearts_xy_2p"] = stage_xy(380, 62)
    GEO["pause_xy_2p"] = stage_xy(640, 62)
    GEO["time_digits_2p"] = [stage_xy(432 + 16 + 32 * i, 62) for i in range(3)]
    save("HUD", "hud2p", two, 480, 360, lang=True)


def make_hud_labels():
    for name, words, col in [("easy", T("EASY", "MUDAH"), (120, 230, 90, 255)),
                             ("medium", T("MEDIUM", "SEDANG"), (255, 190, 60, 255)),
                             ("hard", T("HARD", "SULIT"), (255, 90, 90, 255)),
                             ("zen", "ZEN", (150, 230, 220, 255)),
                             ("coop", T("CO-OP", "KERJA SAMA"), (150, 200, 255, 255)),
                             ("time", T("TIME", "WAKTU"), (255, 230, 120, 255)),
                             ("tutorial", "TUTORIAL", (150, 230, 220, 255))]:
        img = text(words, 2, col)
        save("HUD Label", name, img, 0, img.height // 2, lang=True)
    # small TIME label for the 2 player bar
    img = text(T("TIME", "WAKTU"), 2, (255, 230, 120, 255))
    save("HUD Label", "time2p", img, img.width // 2, img.height // 2, lang=True)


HEART = grid([
    ".KKK.KKK.",
    "KRWRKRRRK",
    "KRWRRRRRK",
    "KRRRRRRrK",
    ".KRRRRrK.",
    "..KRRrK..",
    "...KrK...",
    "....K....",
], pal(R=(240, 60, 80), r=(170, 30, 50), W=(255, 200, 210)))


def make_hearts():
    empty = grid([
        ".KKK.KKK.",
        "KEEEKEEEK",
        "KEEEEEEEK",
        "KEEEEEEEK",
        ".KEEEEEK.",
        "..KEEEK..",
        "...KEK...",
        "....K....",
    ], pal(E=(70, 74, 100)))
    for mx in (3, 5):
        for n in range(mx + 1):
            img = Image.new("RGBA", (mx * 40, 32), (0, 0, 0, 0))
            for i in range(mx):
                paste(img, up(HEART if i < n else empty, 4), i * 40, 0)
            save("Hearts", f"h{n}of{mx}", img, 0, 16)


def make_digits():
    for d in range(10):
        img = text(str(d), 4, WHITE, K)
        save("Digit", f"d{d}", img, 4 + 16, 4 + 16)
    for d in range(10):
        img = text(str(d), 4, GOLD, K)
        save("Digit", f"g{d}", img, 4 + 16, 4 + 16)


def make_combo():
    cols = {2: (255, 230, 120, 255), 3: (255, 190, 80, 255), 4: (255, 140, 60, 255), 5: (255, 90, 90, 255)}
    for n, col in cols.items():
        img = text(T(f"COMBO x{n}", f"KOMBO x{n}"), 2, col, K)
        save("Combo", f"combo{n}", img, 0, img.height // 2, lang=True)


# ------------------------------------------------------------ level backgrounds
LEVELS = [
    # key, English, Indonesian, bands for the dirt overlay: (top, bottom, gloom colour, strength), litter on
    # the ground (y range), litter on ice / water (y range)
    ("Village", "SNOWY VILLAGE", "DESA SALJU", [(0, 344, (120, 112, 110), 0.5), (344, 456, (100, 90, 80), 0.55),
                                                (456, 720, (150, 135, 110), 0.42)], (470, 690), None),
    ("Lake", "FROZEN LAKE", "DANAU BEKU", [(0, 400, (120, 112, 110), 0.5), (400, 560, (140, 128, 110), 0.5),
                                           (560, 720, (150, 135, 110), 0.42)], (572, 690), (430, 540)),
    ("Market", "XMAS MARKET", "PASAR NATAL", [(0, 280, (120, 112, 110), 0.55), (280, 464, (100, 90, 80), 0.5),
                                              (464, 720, (150, 135, 110), 0.42)], (480, 690), None),
    ("Forest", "PINE FOREST", "HUTAN CEMARA", [(0, 300, (120, 112, 110), 0.5), (300, 480, (90, 90, 70), 0.45),
                                               (480, 720, (150, 135, 110), 0.42)], (492, 690), None),
    ("Pole", "NORTH POLE", "KUTUB UTARA", [(0, 360, (110, 100, 100), 0.6), (360, 472, (90, 80, 75), 0.6),
                                           (472, 720, (140, 125, 105), 0.5)], (486, 690), None),
]
SHORT = {"Village": ("VILLAGE", "DESA"), "Lake": ("LAKE", "DANAU"), "Market": ("MARKET", "PASAR"),
         "Forest": ("FOREST", "HUTAN"), "Pole": ("BOSS", "BOS")}
BULB_COLS = [(255, 70, 70), (255, 210, 60), (80, 170, 255), (90, 230, 110), (255, 140, 220)]
STAR_COL = (255, 230, 120)
LIGHTS = {}      # level key -> list of (x, y, colour, is_star) in art pixels


def clean_beach():
    im = Image.open(os.path.join(HERE, "source", "background.jpg")).convert("RGB")
    W, H = im.size
    canvas = Image.new("RGB", (W * 2, H))
    canvas.paste(im, (0, 0))
    canvas.paste(ImageOps.mirror(im), (W, 0))
    y0 = 450
    h = H - y0
    w = int(round(h * 4 / 3))
    x0 = (2 * W - w) // 2
    crop = canvas.crop((x0, y0, x0 + w, H))
    crop = crop.quantize(colors=40, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGB")
    return crop.resize((960, 720), Image.LANCZOS).convert("RGBA")


def winter_sky():
    """The original background picture, turned into a Christmas evening sky with stars."""
    a = np.asarray(clean_beach()).astype(float)
    h, w = a.shape[:2]
    t = np.linspace(0, 1, h)[:, None]
    top, mid, bot = np.array([38, 46, 112.0]), np.array([92, 104, 182.0]), np.array([226, 178, 206.0])
    grad = np.where(t[..., None] < 0.45, top + (mid - top) * (t[..., None] / 0.45),
                    mid + (bot - mid) * np.clip((t[..., None] - 0.45) / 0.4, 0, 1))
    grad = np.broadcast_to(grad, (h, w, 3))
    lum = a[..., :3].mean(-1) / 255
    cloud = np.clip((lum - 0.74) / 0.18, 0, 1)[..., None]
    cloud_col = np.array([222, 214, 238.0])
    out = grad * (1 - cloud * 0.8) + cloud_col * (cloud * 0.8)
    out = (np.round(out / 6) * 6).clip(0, 255)
    img = np.dstack([out, np.full((h, w), 255.0)]).astype(np.uint8)
    rng = np.random.default_rng(21)
    for _ in range(90):
        x, y = int(rng.integers(0, 236)) * 4, int(rng.integers(0, 70)) * 4
        if cloud[y, x, 0] < 0.2:
            img[y:y + 4, x:x + 4] = (255, 255, 240, 255) if rng.random() < 0.6 else (190, 205, 255, 255)
            if rng.random() < 0.25:
                for dx, dy in ((-4, 0), (4, 0), (0, -4), (0, 4)):
                    if 0 <= x + dx < w - 4 and 0 <= y + dy < h - 4:
                        img[y + dy:y + dy + 4, x + dx:x + dx + 4] = (200, 210, 255, 255)
    return Image.fromarray(img, "RGBA")


def art_canvas():
    return np.zeros((180, 240, 4), np.uint8)


def put(a, x, y, col):
    if 0 <= x < a.shape[1] and 0 <= y < a.shape[0]:
        a[int(y), int(x)] = col


def rect(a, x0, y0, x1, y1, col):
    a[max(y0, 0):max(min(y1, a.shape[0]), 0), max(x0, 0):max(min(x1, a.shape[1]), 0)] = col


def outline_rect(a, x0, y0, x1, y1, fill):
    rect(a, x0, y0, x1, y1, K)
    rect(a, x0 + 1, y0 + 1, x1 - 1, y1 - 1, fill)


def fill_below(a, top_fn, bottom, col, dither_col=None):
    for x in range(a.shape[1]):
        t = int(top_fn(x))
        for y in range(max(t, 0), bottom):
            a[y, x] = col
        if dither_col is not None and 0 <= t < a.shape[0]:
            if x % 2 == 0:
                a[t, x] = dither_col


SNOW, SNOW_SH, SNOW_HI = (240, 244, 252, 255), (205, 218, 242, 255), (255, 255, 255, 255)


def snow_ground(a, top_fn, rng, bottom=180):
    fill_below(a, top_fn, bottom, SNOW, SNOW_HI)
    for _ in range(26):
        cx, cy = int(rng.integers(0, 240)), int(rng.integers(int(top_fn(0)) + 6, bottom))
        rw, rh = int(rng.integers(6, 16)), int(rng.integers(2, 4))
        for y in range(cy - rh, cy + 1):
            for x in range(cx - rw, cx + rw):
                if ((x - cx) / rw) ** 2 + ((y - cy) / rh) ** 2 <= 1 and 0 <= x < 240 and 0 <= y < bottom:
                    if a[y, x, 3] and y > top_fn(x) + 1:
                        a[y, x] = SNOW_SH
    for _ in range(70):
        x, y = int(rng.integers(0, 240)), int(rng.integers(0, bottom))
        if y > top_fn(x) + 2:
            put(a, x, y, SNOW_HI if rng.random() < 0.5 else (190, 205, 235, 255))


def add_bulbs(a, pts, lv_key, offset=0, star=False):
    for i, (x, y) in enumerate(pts):
        col = STAR_COL if star else BULB_COLS[(i + offset) % len(BULB_COLS)]
        if 0 <= x < 240 and 0 <= y < 180:
            put(a, x, y, shade(rgba(col), 0.45))
            LIGHTS.setdefault(lv_key, []).append((int(x), int(y), col, star))


def string_lights(a, p0, p1, sag, lv_key, step=4, offset=0):
    (x0, y0), (x1, y1) = p0, p1
    n = max(int(abs(x1 - x0)), 1)
    pts = []
    for i in range(n + 1):
        t = i / n
        x = x0 + (x1 - x0) * t
        y = y0 + (y1 - y0) * t + sag * 4 * t * (1 - t)
        put(a, round(x), round(y), (40, 55, 45, 255))
        if i % step == step // 2:
            pts.append((int(round(x)), int(round(y)) + 1))
    add_bulbs(a, pts, lv_key, offset)


def snowy_pine(a, cx, base, h, col=(45, 120, 80, 255), dark=(30, 90, 62, 255), snow=True):
    top = base - h
    for y in range(top, base + 1):
        tier = (y - top) % max(h // 3, 3)
        half = int((y - top) * 0.36) + 1 - (1 if tier < 2 and y > top + 3 else 0)
        for x in range(cx - half, cx + half + 1):
            c = dark if x > cx else col
            if snow and tier == 0 and y > top:
                c = SNOW if x <= cx else SNOW_SH
            put(a, x, y, c)
    if snow:
        put(a, cx, top, SNOW)
    for y in range(base + 1, base + 4):
        put(a, cx, y, (100, 70, 40, 255))


def xmas_tree(a, cx, base, h, lv_key):
    top = base - h
    green, dark = (40, 140, 70, 255), (28, 105, 55, 255)
    for y in range(top + 3, base + 1):
        tier = (y - top - 3) % (h // 4)
        half = int((y - top) * 0.40) - (2 if tier < 2 and y > top + 8 else 0) + 1
        for x in range(cx - half, cx + half + 1):
            put(a, x, y, dark if x > cx + half // 3 else green)
            if tier == 0 and abs(x - cx) == half:
                put(a, x, y, SNOW)
    rect(a, cx - 2, base + 1, cx + 3, base + 6, (110, 75, 40, 255))
    # garland bulbs in zig-zag rows
    pts = []
    for r in range(1, 6):
        yy = top + 6 + r * (h - 8) // 6
        half = int((yy - top) * 0.40) - 1
        for x in range(cx - half + 1, cx + half, 3):
            pts.append((x, yy + ((x - cx) // 3) % 2))
    add_bulbs(a, pts, lv_key)
    # star on top
    for dx, dy in [(0, 0), (-1, 0), (1, 0), (0, -1), (0, 1), (0, 2)]:
        put(a, cx + dx, top + 2 + dy, (190, 160, 60, 255))
    add_bulbs(a, [(cx, top + 2)], lv_key, star=True)
    # presents under the tree
    for gx, gc in [(cx - 12, (210, 50, 60, 255)), (cx - 6, (60, 120, 220, 255)), (cx + 5, (240, 190, 50, 255)),
                   (cx + 10, (90, 180, 90, 255))]:
        outline_rect(a, gx, base + 1, gx + 6, base + 7, gc)
        rect(a, gx + 3, base + 1, gx + 4, base + 7, (255, 240, 200, 255))


def house(a, x, base, w, h, wall, lv_key, rng, offset=0, chimney=False):
    top = base - h
    outline_rect(a, x, top, x + w, base, wall)
    for yy in range(top + 1, base - 1, 3):
        rect(a, x + 1, yy, x + w - 1, yy + 1, shade(rgba(wall), 0.88))
    rh = w // 2 - 1
    for r in range(rh + 1):
        y = top - rh + r
        half = int(round((w / 2 + 2) * r / rh))
        c0, c1 = int(x + w / 2 - half), int(x + w / 2 + half)
        rect(a, c0, y, c1 + 1, y + 1, SNOW if r < rh - 1 else SNOW_SH)
        put(a, c0 - 1, y, K)
        put(a, c1 + 1, y, K)
    rect(a, x - 2, top, x + w + 2, top + 1, K)
    if chimney:
        cxm = x + w - 6
        outline_rect(a, cxm, top - rh + 1, cxm + 4, top - 2, (150, 70, 60, 255))
        rect(a, cxm, top - rh, cxm + 4, top - rh + 1, SNOW)
    # windows
    nwin = max(1, (w - 6) // 9)
    for i in range(nwin):
        wx = x + 4 + i * 9 + (0 if nwin > 1 else (w - 14) // 2)
        if wx + 6 > x + w - 2:
            break
        outline_rect(a, wx, top + 4, wx + 6, top + 10, (255, 214, 120, 255))
        rect(a, wx + 3, top + 5, wx + 4, top + 9, (200, 140, 60, 255))
        rect(a, wx + 1, top + 7, wx + 5, top + 8, (200, 140, 60, 255))
    # door + wreath
    dx = x + w // 2 - 3 if nwin != 2 else x + w - 9
    outline_rect(a, dx, base - 9, dx + 6, base, (110, 65, 40, 255))
    for px, py in [(dx + 2, base - 8), (dx + 3, base - 8), (dx + 1, base - 7), (dx + 4, base - 7),
                   (dx + 2, base - 6), (dx + 3, base - 6)]:
        put(a, px, py, (50, 140, 60, 255))
    put(a, dx + 3, base - 5, (230, 50, 50, 255))
    # lights along the roof edge
    pts = [(xx, top + 1 + ((xx - x) // 3) % 2) for xx in range(x - 1, x + w + 2, 3)]
    add_bulbs(a, pts, lv_key, offset)


def stall(a, x, base, w, h, stripe, lv_key, rng, offset):
    top = base - h
    outline_rect(a, x, top + 6, x + w, base, (150, 100, 60, 255))
    rect(a, x + 2, top + 8, x + w - 2, base - 7, (70, 45, 35, 255))
    for i in range(int(rng.integers(5, 9))):
        gx = x + 3 + int(rng.integers(0, w - 8))
        rect(a, gx, base - 10, gx + 3, base - 7, rgba(BULB_COLS[int(rng.integers(0, 5))]))
    outline_rect(a, x, base - 7, x + w, base - 4, (190, 140, 90, 255))
    for yy in range(top, top + 7):
        for xx in range(x - 2, x + w + 2):
            put(a, xx, yy, stripe if ((xx - x) // 4) % 2 else (250, 248, 245, 255))
    rect(a, x - 2, top + 7, x + w + 2, top + 8, K)
    rect(a, x - 2, top - 1, x + w + 2, top, SNOW)
    pts = [(xx, top + 8 + (1 if (xx // 3) % 2 else 0)) for xx in range(x, x + w + 1, 3)]
    add_bulbs(a, pts, lv_key, offset)


def lamp_post(a, x, base, h):
    rect(a, x, base - h, x + 2, base, (40, 45, 60, 255))
    outline_rect(a, x - 2, base - h - 5, x + 4, base - h, (255, 225, 140, 255))
    rect(a, x - 2, base - h - 6, x + 4, base - h - 5, SNOW)
    for px, py in [(x - 1, base - h + 3), (x + 3, base - h + 3), (x, base - h + 2), (x + 2, base - h + 2)]:
        put(a, px, py, (50, 140, 60, 255))
    put(a, x + 1, base - h + 4, (230, 50, 50, 255))


def make_level_art():
    sky = winter_sky()
    bgs = {}
    rng = np.random.default_rng(5)

    def finish(key, a):
        img = sky.copy()
        img.alpha_composite(up(Image.fromarray(a, "RGBA"), 4))
        bgs[key] = img

    # ---- 1. Snowy village
    a = art_canvas()
    fill_below(a, lambda x: 84 + 4 * math.sin(x / 13) + 2 * math.sin(x / 5), 120, (205, 214, 240, 255), (232, 236, 250, 255))
    for x in range(-4, 246, 11):
        snowy_pine(a, x + int(rng.integers(0, 5)), 98 + int(rng.integers(0, 4)), int(rng.integers(10, 16)),
                   (50, 95, 100, 255), (38, 75, 82, 255))
    for i, (hx, hw, hh, col) in enumerate([(2, 30, 20, (185, 60, 60)), (38, 26, 24, (70, 105, 175)),
                                            (70, 32, 19, (215, 170, 75)), (108, 26, 23, (60, 135, 95)),
                                            (140, 30, 20, (150, 95, 60))]):
        house(a, hx, 114, hw, hh, rgba(col), "Village", rng, offset=i, chimney=i % 2 == 0)
    snow_ground(a, lambda x: 114 + (1 if x % 7 == 0 else 0), rng)
    for x in range(0, 176):
        y = int(150 + 10 * math.sin(x / 30))
        rect(a, x, y, x + 1, y + 5, (215, 222, 238, 255))
    xmas_tree(a, 208, 140, 62, "Village")
    finish("Village", a)

    # ---- 2. Frozen lake
    a = art_canvas()
    fill_below(a, lambda x: 82 + 5 * math.sin(x / 11 + 1) + 2 * math.sin(x / 4), 106, (200, 210, 238, 255), (230, 234, 250, 255))
    for x in range(-4, 246, 7):
        snowy_pine(a, x + int(rng.integers(0, 4)), 100 + int(rng.integers(0, 4)), int(rng.integers(12, 22)))
    rect(a, 0, 104, 240, 140, (165, 205, 232, 255))
    rect(a, 0, 104, 240, 106, SNOW)
    for i in range(80):
        x, y = int(rng.integers(0, 236)), int(rng.integers(107, 138))
        rect(a, x, y, x + int(rng.integers(3, 10)), y + 1, (205, 230, 248, 255) if i % 3 else (240, 250, 255, 255))
    for k in range(5):
        cx0, cy0, rx = int(rng.integers(20, 220)), int(rng.integers(112, 132)), int(rng.integers(10, 24))
        for t in np.linspace(0.2, 2.9, 40):
            put(a, cx0 + rx * math.cos(t), cy0 + 4 * math.sin(t), (250, 252, 255, 255))
    snow_ground(a, lambda x: 140 + (1 if x % 5 == 0 else 0), rng)
    posts = [8, 66, 124, 182, 236]
    for x in posts:
        lamp_post(a, x, 150, 26)
    for i, (x0, x1) in enumerate(zip(posts, posts[1:])):
        string_lights(a, (x0 + 1, 125), (x1 + 1, 125), 7, "Lake", offset=i)
    outline_rect(a, 86, 150, 110, 153, (150, 100, 60, 255))
    rect(a, 88, 153, 90, 158, (90, 60, 35, 255))
    rect(a, 106, 153, 108, 158, (90, 60, 35, 255))
    rect(a, 86, 149, 110, 150, SNOW)
    finish("Lake", a)

    # ---- 3. Christmas market
    a = art_canvas()
    x = 0
    while x < 240:
        w, h = int(rng.integers(14, 24)), int(rng.integers(26, 46))
        w = min(w, 240 - x)
        if w < 6:
            break
        col = [(110, 120, 160, 255), (125, 110, 150, 255), (95, 110, 140, 255), (140, 120, 130, 255)][int(rng.integers(0, 4))]
        rect(a, x, 110 - h, x + w, 110, col)
        rect(a, x, 110 - h, x + w, 110 - h + 2, SNOW)
        rect(a, x, 110 - h, x + 1, 110, K)
        for wy in range(110 - h + 5, 106, 5):
            for wx in range(x + 2, x + w - 2, 4):
                rect(a, wx, wy, wx + 2, wy + 2, (255, 220, 130, 255) if rng.random() < 0.6 else (70, 80, 110, 255))
        x += w
    rect(a, 0, 110, 240, 180, (196, 204, 222, 255))
    for y in range(112, 180, 5):
        for x in range(-((y // 5) % 2) * 4, 240, 8):
            rect(a, x, y, x + 7, y + 1, (175, 183, 205, 255))
            put(a, x + 7, y + 2, (175, 183, 205, 255))
    snow_ground(a, lambda x: 160 + 6 * math.sin(x / 17), rng)
    for i, (sx, col) in enumerate([(2, (205, 45, 55, 255)), (44, (40, 140, 70, 255)), (164, (205, 45, 55, 255)),
                                   (204, (40, 140, 70, 255))]):
        stall(a, sx, 140, 34, 28, col, "Market", rng, i)
    xmas_tree(a, 120, 128, 70, "Market")
    string_lights(a, (0, 98), (80, 98), 10, "Market", offset=1)
    string_lights(a, (160, 98), (240, 98), 10, "Market", offset=3)
    finish("Market", a)

    # ---- 4. Pine forest
    a = art_canvas()
    fill_below(a, lambda x: 92 + 2 * math.sin(x / 9), 122, (200, 212, 236, 255), (226, 232, 248, 255))
    for x in range(-6, 246, 8):
        snowy_pine(a, x + int(rng.integers(0, 5)), 96, int(rng.integers(22, 36)), (60, 105, 110, 255), (48, 88, 95, 255))
    snow_ground(a, lambda x: 118 + 3 * math.sin(x / 15), rng)
    trees = [(14, 128, 40), (52, 124, 52), (98, 130, 36), (148, 126, 48), (196, 128, 44), (232, 124, 40)]
    for i, (cx, base, h) in enumerate(trees):
        snowy_pine(a, cx, base, h)
        if i in (1, 3, 4):
            pts = []
            for r in range(2, 7):
                yy = base - h + r * h // 7
                half = int((yy - (base - h)) * 0.36) - 1
                for xx in range(cx - half + 1, cx + half, 3):
                    pts.append((xx, yy + 1))
            add_bulbs(a, pts, "Forest", offset=i)
    for cx in [30, 120, 175]:
        rect(a, cx, 152, cx + 16, 156, (120, 80, 45, 255))
        rect(a, cx, 151, cx + 16, 152, SNOW)
        put(a, cx + 16, 153, (190, 150, 100, 255))
    finish("Forest", a)

    # ---- 5. North Pole (boss)
    a = art_canvas()
    fill_below(a, lambda x: 70 + 14 * abs(math.sin(x / 26)) + 3 * math.sin(x / 7), 120, (190, 215, 240, 255), (235, 245, 255, 255))
    snow_ground(a, lambda x: 118 + (1 if x % 9 == 0 else 0), rng)
    # Santa's workshop
    outline_rect(a, 30, 84, 126, 120, (180, 55, 50, 255))
    for yy in range(86, 119, 4):
        rect(a, 31, yy, 125, yy + 1, (150, 42, 40, 255))
    for r in range(0, 14):
        rect(a, 30 - 4 + r, 84 - r, 126 + 4 - r, 85 - r, SNOW if r < 12 else SNOW_SH)
        put(a, 30 - 5 + r, 84 - r, K)
        put(a, 126 + 4 - r, 84 - r, K)
    for wx in (40, 60, 96, 108):
        outline_rect(a, wx, 92, wx + 8, 101, (255, 214, 120, 255))
        rect(a, wx + 4, 93, wx + 5, 100, (200, 140, 60, 255))
    outline_rect(a, 72, 98, 86, 120, (110, 65, 40, 255))
    rect(a, 78, 98, 80, 120, (90, 50, 30, 255))
    add_bulbs(a, [(xx, 85 + ((xx // 3) % 2)) for xx in range(28, 130, 3)], "Pole")
    # the North Pole: a candy-cane pole with a gold ball
    for yy in range(66, 132):
        for xx in range(176, 181):
            put(a, xx, yy, (230, 45, 55, 255) if ((yy + xx) // 3) % 2 else (250, 248, 245, 255))
    rect(a, 175, 66, 176, 132, K)
    rect(a, 181, 66, 182, 132, K)
    for yy in range(58, 67):
        for xx in range(173, 185):
            if math.hypot(xx - 178.5, yy - 62) <= 4.6:
                put(a, xx, yy, (255, 210, 60, 255) if xx < 180 else (220, 170, 40, 255))
    add_bulbs(a, [(178, 62)], "Pole", star=True)
    # piles of presents
    for gx, gy, gc in [(132, 112, (210, 50, 60, 255)), (139, 114, (60, 120, 220, 255)), (135, 106, (240, 190, 50, 255)),
                       (196, 124, (90, 180, 90, 255)), (204, 126, (210, 50, 60, 255)), (200, 118, (150, 90, 200, 255))]:
        outline_rect(a, gx, gy, gx + 8, gy + 7, gc)
        rect(a, gx + 4, gy, gx + 5, gy + 7, (255, 240, 200, 255))
    finish("Pole", a)

    for key, _en, _id, *_ in LEVELS:
        save("Stage", key, bgs[key], 480, 360)
    return bgs


def make_lights():
    """Christmas lights that switch on as a place gets cleaner: lights{level}_{0-4}{twinkle a/b}."""
    for lv, (key, *_r) in enumerate(LEVELS, start=1):
        bulbs = LIGHTS.get(key, [])
        order = np.random.default_rng(lv).permutation(len(bulbs))
        xs = [b[0] for b in bulbs]
        ys = [b[1] for b in bulbs]
        x0, y0 = max(min(xs) - 3, 0), max(min(ys) - 3, 0)
        x1, y1 = min(max(xs) + 4, 240), min(max(ys) + 4, 180)
        for n in range(1, 5):
            lit = set(order[:int(round(len(bulbs) * n / 4))].tolist())
            for tw in "ab":
                a = np.zeros((y1 - y0, x1 - x0, 4), np.uint8)
                for i, (bx, by, col, star) in enumerate(bulbs):
                    if i not in lit:
                        continue
                    dim = (i % 3 == 0) == (tw == "a")
                    rad = 2 if star else 1
                    for dy in range(-rad, rad + 1):
                        for dx in range(-rad, rad + 1):
                            yy, xx = by - y0 + dy, bx - x0 + dx
                            if 0 <= yy < a.shape[0] and 0 <= xx < a.shape[1] and (dx or dy):
                                if abs(dx) + abs(dy) <= rad + (1 if star else 0):
                                    alpha = (110 if star else 70) if not dim else 40
                                    if a[yy, xx, 3] < alpha:
                                        a[yy, xx] = (*col, alpha)
                    a[by - y0, bx - x0] = (*shade(rgba(col), 0.8 if dim else 1.15)[:3], 255)
                    if star:
                        for dx, dy in ((0, -3), (0, 3), (-3, 0), (3, 0)):
                            yy, xx = by - y0 + dy, bx - x0 + dx
                            if 0 <= yy < a.shape[0] and 0 <= xx < a.shape[1]:
                                a[yy, xx] = (255, 250, 210, 200 if not dim else 90)
                img = up(Image.fromarray(a, "RGBA"), 4)
                save("Lights", f"lights{lv}_{n}{tw}", img, 480 - x0 * 4, 360 - y0 * 4)


def make_dirt(bgs):
    rng = np.random.default_rng(3)
    litter_arts = [it["art"] for it in ITEMS[:N_NORMAL]]
    for lv, (key, _en, _id, bands, ground, water) in enumerate(LEVELS, start=1):
        spots = []
        for _ in range(26):
            if water and rng.random() < 0.3:
                spots.append((int(rng.integers(20, 920)), int(rng.integers(*water))))
            else:
                spots.append((int(rng.integers(10, 920)), int(rng.integers(ground[0], ground[1] - 34))))
        # The gloom is one picture per place; the game fades it with the ghost effect as you clean (0, 25, 50,
        # 75). The litter is a separate, much smaller picture for each clean level.
        a = np.zeros((720, 960, 4), np.uint8)
        for top, bot, col, k in bands:
            a[top:bot] = (*col, int(255 * k))
        save("Dirt", f"gloom{lv}", Image.fromarray(a, "RGBA"), 480, 360)
        for n in range(4):
            d = 1 - n / 4
            img = Image.new("RGBA", (960, 720), (0, 0, 0, 0))
            for i, (lx, ly) in enumerate(spots[:int(round(len(spots) * d))]):
                art = litter_arts[i % len(litter_arts)]
                if i % 3 == 1:
                    art = art.transpose(Image.Transpose.ROTATE_90)
                elif i % 3 == 2:
                    art = art.transpose(Image.Transpose.ROTATE_270)
                arr = np.asarray(art).astype(float)
                arr[..., :3] = arr[..., :3] * 0.7 + np.array([110, 100, 80]) * 0.3
                img.alpha_composite(up(Image.fromarray(arr.astype(np.uint8), "RGBA"), 2), (lx, ly))
            save("Dirt", f"litter{lv}_{n}", img, 480, 360)
    # thumbnails for the story map
    GEO["levels"] = [{"key": k, "en": en, "id": id_} for k, en, id_, *_ in LEVELS]


# ------------------------------------------------------------ Salju the snowman
STICK = (120, 80, 40, 255)


def line_px(a, x0, y0, x1, y1, col):
    n = max(abs(x1 - x0), abs(y1 - y0), 1)
    for i in range(n + 1):
        put(a, round(x0 + (x1 - x0) * i / n), round(y0 + (y1 - y0) * i / n), col)


def snowman(expr, hat):
    a = np.zeros((34, 28, 4), np.uint8)
    bob = -1 if expr == "happy" else 0
    hy, by = 12 + bob, 25 + bob
    for y in range(34):
        for x in range(28):
            for cx, cy, r in ((13.5, by, 8.2), (13.5, hy, 5.6)):
                d = math.hypot(x - cx, y - cy)
                if d <= r:
                    a[y, x] = SNOW_SH if (x - cx) * 0.6 + (y - cy) > r * 0.45 else SNOW
    m = a[..., 3] > 0
    a[dilate(m) & ~m] = K
    # scarf
    for x in range(8, 20):
        a[hy + 5, x] = (220, 50, 55, 255)
        a[hy + 6, x] = (170, 35, 45, 255) if x % 3 else (250, 240, 240, 255)
    for y in range(hy + 7, hy + 12):
        a[y, 9:11] = (220, 50, 55, 255) if y % 2 else (250, 240, 240, 255)
    a[hy + 12, 9:11] = K
    # buttons
    for y in (by - 3, by, by + 3):
        a[y, 13:15] = K
    # arms
    arm_l, arm_r = {"happy": ("up", "up"), "scared": ("up", "up"), "talk": ("down", "up"),
                    "sad": ("droop", "droop")}.get(expr, ("down", "down"))
    for side, pose in (("l", arm_l), ("r", arm_r)):
        sx = 6 if side == "l" else 21
        d = -1 if side == "l" else 1
        sy = by - 4
        ex, ey = {"up": (sx + 5 * d, sy - 6), "down": (sx + 5 * d, sy + 2), "droop": (sx + 4 * d, sy + 5)}[pose]
        line_px(a, sx, sy, ex, ey, STICK)
        put(a, ex + d, ey - 1, STICK)
        put(a, ex, ey - 1 if pose == "up" else ey + 1, STICK)
    # face
    ex, ey = 11, hy - 1
    eyes = {"idle": [(ex, ey), (ex + 4, ey)], "blink": [], "talk": [(ex, ey), (ex + 4, ey)],
            "happy": [(ex - 1, ey + 1), (ex, ey), (ex + 1, ey + 1), (ex + 3, ey + 1), (ex + 4, ey), (ex + 5, ey + 1)],
            "sad": [(ex, ey), (ex + 4, ey), (ex - 1, ey - 1), (ex + 5, ey - 1)],
            "scared": [(ex, ey - 1), (ex, ey), (ex + 4, ey - 1), (ex + 4, ey)]}[expr]
    for x, y in eyes:
        put(a, x, y, K)
    if expr == "blink":
        line_px(a, ex - 1, ey, ex + 1, ey, K)
        line_px(a, ex + 3, ey, ex + 5, ey, K)
    if expr == "sad":
        put(a, ex, ey + 2, (90, 170, 255, 255))
    for x in range(14, 19):
        put(a, x, hy + 1, (245, 135, 40, 255))
    put(a, 14, hy + 2, (200, 95, 25, 255))
    put(a, 15, hy + 2, (200, 95, 25, 255))
    mouth = {"idle": [(11, hy + 3), (12, hy + 4), (13, hy + 4), (14, hy + 4)],
             "blink": [(11, hy + 3), (12, hy + 4), (13, hy + 4), (14, hy + 4)],
             "happy": [(10, hy + 2), (11, hy + 3), (12, hy + 4), (13, hy + 4), (14, hy + 4), (15, hy + 3)],
             "sad": [(11, hy + 4), (12, hy + 3), (13, hy + 3), (14, hy + 4)],
             "talk": [(11, hy + 3), (12, hy + 3), (13, hy + 3), (11, hy + 4), (12, hy + 4), (13, hy + 4)],
             "scared": [(12, hy + 3), (13, hy + 3), (12, hy + 4), (13, hy + 4)]}[expr]
    for x, y in mouth:
        put(a, x, y, K)
    img = Image.fromarray(a, "RGBA")
    hats = {
        "none": None,
        "santa": (["......KKK....", ".....KRRRK...", "....KRRRRRKKK", "...KRRRRRRKWK", "..KRRRRRRRKKK",
                   ".KWWWWWWWWWK.", ".KKKKKKKKKKK."], pal(R=(220, 45, 55), W=(250, 250, 250)), 7, hy - 11),
        "earmuffs": (["....KKKKKKK....", "...K.......K...", "..K.........K..", ".KPPK.....KPPK.", "KPPPPK...KPPPPK",
                      "KPPPPK...KPPPPK", ".KPPK.....KPPK."], pal(P=(255, 130, 185)), 6, hy - 8),
        "antlers": (["K.K.......K.K", "KBK.K...K.KBK", ".KBKBK.KBKBK.", "..KBBK.KBBK..", "...KBK.KBK...",
                     "...KBK.KBK..."], pal(B=(150, 100, 55)), 7, hy - 11),
        "crown": (["K..K..K", "KYKYKYK", "KYYYYYK", "KYRYBYK", "KKKKKKK"],
                  pal(Y=(255, 205, 60), R=(230, 60, 60), B=(80, 150, 240)), 10, hy - 9),
    }
    if hats[hat]:
        rows, p, hx, hy0 = hats[hat]
        rows = [r.ljust(max(len(x) for x in rows), ".") for r in rows]
        img.alpha_composite(grid(rows, p), (hx, max(hy0, 0)))
    return img


HATS = ["none", "santa", "earmuffs", "antlers", "crown"]
EXPRS = ["idle", "blink", "happy", "sad", "talk", "scared"]


def make_salju():
    for hat in HATS:
        for expr in EXPRS:
            save("Salju", f"{expr} {hat}", up(snowman(expr, hat), 4))
            save("Salju", f"{expr} {hat} big", up(snowman(expr, hat), 8))     # tutorial (shown at 100%)


BUBBLES = {
    "great": (["Great!"], ["Hebat!"]),
    "awesome": (["Jolly good combo!"], ["Kombo meriah!"]),
    "oops": (["Oops! Wrong bin!"], ["Ups! Salah tong!"]),
    "miss": (["Don't let trash fall!"], ["Jangan biarkan jatuh!"]),
    "b3": (["No! That's B3 waste!"], ["Jangan! Itu limbah B3!"]),
    "storm": (["Blizzard! Stay calm!"], ["Badai salju! Tenang!"]),
    "clean": (["The lights are", "coming back on!"], ["Lampunya mulai", "menyala lagi!"]),
    "power": (["A present from Santa!"], ["Hadiah dari Sinterklas!"]),
    "santa": (["Look! It's Santa!"], ["Lihat! Sinterklas!"]),
    "junk": (["Hey! Stop littering!"], ["Hei! Jangan buang sampah!"]),
    "hit": (["Take that! Snowball!"], ["Rasakan! Bola salju!"]),
    "family2": (["Look! The family is", "coming outside!"], ["Lihat! Keluarganya", "keluar rumah!"]),
    "menuhi": (["New here? Try", "the TUTORIAL!"], ["Baru main? Coba", "TUTORIAL dulu!"]),
    "menu2": (["Let's have a", "GREEN Christmas!"], ["Ayo rayakan", "Natal yang HIJAU!"]),
    "family": (["Merry Christmas,", "everyone!"], ["Selamat Natal,", "semuanya!"]),
    "boss": (["Stop the", "Junk Sleigh!"], ["Hentikan", "Kereta Sampah!"]),
    "t1": (["Hi! I'm Salju the snowman.", "Help me clean up Christmas!"],
           ["Hai! Aku Salju si manusia salju.", "Bantu aku membersihkan Natal!"]),
    "t2p": (["Move your bin with", "the <- -> or A D keys."], ["Gerakkan tongmu dengan", "tombol <- -> atau A D."]),
    "t2m": (["Hold the arrow buttons,", "or drag your finger."], ["Tahan tombol panah,", "atau geser jarimu."]),
    "t3": (["Catch the wrapping paper", "with the GREEN recycle bin!"],
           ["Tangkap kertas kado dengan", "tong DAUR ULANG hijau!"]),
    "t4p": (["Press SPACE to change", "to the next bin."], ["Tekan SPASI untuk ganti", "ke tong berikutnya."]),
    "t4m": (["Tap the SWAP button", "(top bar) to change bin."], ["Ketuk tombol TUKAR", "(atas) untuk ganti tong."]),
    "t5": (["Orange peel = COMPOST.", "Use the ORANGE bin!"], ["Kulit jeruk = KOMPOS.", "Pakai tong ORANYE!"]),
    "t6p": (["Press 1, 2 or 3 to swap", "with a mini bin quickly!"], ["Tekan 1, 2 atau 3 untuk", "tukar dengan tong mini!"]),
    "t6m": (["Tap a mini bin (top) to", "swap with it quickly!"], ["Ketuk tong mini (atas)", "untuk tukar dengan cepat!"]),
    "t7": (["Toy batteries are B3 waste.", "DON'T catch - let it fall!"],
           ["Baterai mainan = limbah B3.", "JANGAN ditangkap!"]),
    "t8": (["Ornaments are power-ups.", "Catch the star ornament!"],
           ["Hiasan bola = power-up.", "Tangkap hiasan bintang!"]),
    "t9": (["You're ready! Have a merry,", "GREEN Christmas!"], ["Kamu siap! Selamat Natal", "yang HIJAU!"]),
    "retry": (["Oops! Let's try", "that one again."], ["Ups! Ayo coba", "sekali lagi."]),
}
CONTINUE_STEPS = {"t1", "t9"}


def make_bubbles():
    for key, (en, id_) in BUBBLES.items():
        rows = T(en, id_)
        ts = [text(r, 2, K, None) for r in rows]
        hint = None
        if key in CONTINUE_STEPS:
            hint = text(T("(click / tap to continue)", "(klik / ketuk untuk lanjut)"), 2, (90, 100, 130, 255), None)
        w = max([t.width for t in ts] + ([hint.width] if hint else [])) + 28
        h = len(ts) * 22 + (24 if hint else 0) + 18
        wa, ha = (w + 3) // 4, (h + 3) // 4
        body = rrect(wa, ha, (255, 255, 255, 255), K, lo=(220, 228, 240, 255), lo_rows=1, cut=2)
        img = Image.new("RGBA", (wa * 4, ha * 4 + 16), (0, 0, 0, 0))
        img.alpha_composite(up(body, 4), (0, 0))
        tl = up(grid(["KWWK", "KWK.", "KK.."], pal(W=(255, 255, 255))), 4)
        img.alpha_composite(tl, (8, ha * 4 - 4))
        y = 10
        for t in ts:
            paste(img, t, 14, y)
            y += 22
        if hint:
            paste(img, hint, 14, y + 2)
        save("Bubble", key, fitw(img, 640, "bubble " + key), 8, img.height, lang=True)


# ------------------------------------------------------------ the boss: the Junk Sleigh
def boss_art(state):
    a = np.zeros((30, 44, 4), np.uint8)
    body, body_d, trim = (100, 92, 86, 255), (72, 66, 62, 255), (165, 70, 55, 255)
    if state == "angry":
        body, body_d, trim = (125, 62, 62, 255), (92, 45, 48, 255), (255, 100, 60, 255)
    # exhaust pipe
    a[4:15, 6:9] = (80, 80, 88, 255)
    a[4, 6:9] = (60, 60, 66, 255)
    # pile of junk on the back of the sleigh
    rng = np.random.default_rng(4)
    for y in range(8, 16):
        half = int((y - 7) * 1.6) + 2
        for x in range(19 - half, 19 + half):
            if 10 <= x <= 30:
                a[y, x] = (*BULB_COLS[int(rng.integers(0, 5))][:3], 255) if rng.random() < 0.35 else \
                    ((60, 60, 70, 255) if rng.random() < 0.5 else (90, 110, 80, 255))
    # sleigh body + curled front
    for y in range(15, 24):
        x0 = 4 + max(0, y - 21)
        a[y, x0:37] = body if y < 20 else body_d
    for y in range(8, 16):
        a[y, 34:38] = body
    a[7, 35:40] = body
    a[8, 38:40] = body
    a[16, 4:37] = trim
    a[17, 4:37] = trim
    # runners
    a[26, 3:41] = (70, 72, 82, 255)
    for x in (9, 20, 31):
        a[24:26, x] = (70, 72, 82, 255)
    a[25, 41] = a[24, 42] = a[23, 42] = (70, 72, 82, 255)
    a[25, 2] = (70, 72, 82, 255)
    # eyes on the side of the sleigh
    for ex in (23, 29):
        a[18:22, ex:ex + 4] = (255, 255, 255, 255)
        pupil = (220, 30, 30, 255) if state == "angry" else K
        a[19:21, ex + 2:ex + 4] = pupil
        a[17, ex:ex + 4] = K
        if state == "angry":
            a[17, ex + (0 if ex == 29 else 2):ex + (2 if ex == 29 else 4)] = K
            a[16, ex + (2 if ex == 29 else 0):ex + (4 if ex == 29 else 2)] = K
    if state == "down":
        for ex in (23, 29):
            a[18:22, ex:ex + 4] = body
            for k in range(4):
                a[18 + k, ex + k] = K
                a[21 - k, ex + k] = K
    img = Image.fromarray(a, "RGBA")
    m = mask_of(img)
    arr = np.asarray(img).copy()
    arr[dilate(m) & ~m] = K
    img = Image.fromarray(np.pad(arr, ((8, 0), (0, 0), (0, 0))), "RGBA")
    return img


def make_boss():
    smoke = [grid([".KK.", "KSSK", "KSSK", ".KK."], pal(S=(150, 150, 150))),
             grid(["..KKK.", ".KSSSK", "KSSSSK", ".KSSK."], pal(S=(120, 120, 125)))]
    for state in ("normal", "angry"):
        for f in (0, 1):
            img = boss_art(state)
            img.alpha_composite(smoke[f], (5 + f, 2))
            img.alpha_composite(smoke[1 - f], (2 - f, 0))
            save("Boss", f"{state}{f + 1}", up(img, 4))
            if state == "angry":
                save("Boss", f"{state}{f + 1} small", up(img, 3))     # flying over a level (shown at 100%)
    hit = np.asarray(boss_art("normal")).copy()
    hit[..., :3][hit[..., 3] > 0] = 255
    save("Boss", "hit", up(Image.fromarray(hit, "RGBA"), 4))
    save("Boss", "hit small", up(Image.fromarray(hit, "RGBA"), 3))
    down = boss_art("down").rotate(-12, resample=Image.NEAREST, expand=True)
    save("Boss", "down", up(down, 4))


# ------------------------------------------------------------ Santa's sleigh
SKIN = (250, 205, 170, 255)
RED, RED_D = (215, 40, 50, 255), (160, 28, 40, 255)


def reindeer(a, x, y, frame):
    brown, dark = (160, 105, 60, 255), (120, 75, 40, 255)
    for yy in range(y, y + 5):
        for xx in range(x, x + 11):
            if ((xx - x - 5) / 5.6) ** 2 + ((yy - y - 2) / 2.8) ** 2 <= 1:
                put(a, xx, yy, brown if yy < y + 3 else dark)
    put(a, x + 2, y + 2, (240, 230, 210, 255))
    # neck + head
    rect(a, x + 9, y - 3, x + 11, y + 1, brown)
    rect(a, x + 10, y - 5, x + 14, y - 2, brown)
    put(a, x + 14, y - 3, K)
    put(a, x + 12, y - 4, K)
    # antlers
    for px, py in [(x + 10, y - 6), (x + 9, y - 7), (x + 10, y - 8), (x + 11, y - 7), (x + 12, y - 6), (x + 13, y - 7)]:
        put(a, px, py, (110, 70, 35, 255))
    # legs (galloping)
    legs = [(x + 2, -1), (x + 3, 1), (x + 8, 1), (x + 9, -1)] if frame == 0 else [(x + 1, 1), (x + 4, -1), (x + 7, -1), (x + 10, 1)]
    for lx, d in legs:
        put(a, lx, y + 5, dark)
        put(a, lx + d, y + 6, dark)
        put(a, lx + d, y + 7, K)
    # harness bell
    put(a, x + 9, y + 1, (255, 210, 60, 255))




# ---- Art from OpenGameArt.org (all CC0 / public domain, see source/internet/CREDITS.txt)
NET = os.path.join(HERE, "source", "internet")
ZOMBCOOL = None


def zombcool():
    """'Holiday Expansion Set' sprite sheet by ZomBCool (CC0), 16 x 16 tiles."""
    global ZOMBCOOL
    if ZOMBCOOL is None:
        ZOMBCOOL = Image.open(os.path.join(NET, "zombcool_holiday_sprite_sheet.png")).convert("RGBA")
    return ZOMBCOOL


SANTA_ARM = {1: ([(15, 6), (16, 6), (15, 5), (16, 5), (15, 4), (16, 4)], [(15, 3), (16, 3)],
                 [(15, 1), (16, 1), (15, 2), (16, 2)]),
             2: ([(15, 6), (16, 6), (16, 5), (17, 5), (17, 4), (18, 4)], [(18, 3), (19, 3)],
                 [(19, 1), (20, 1), (19, 2), (20, 2)])}


def net_sleigh(i, wave=0):
    """Santa's sleigh and Rudolph, running frame i (0-3). wave = 1 / 2 adds a waving arm (my edit)."""
    f = zombcool().crop((64 + 48 * i, 32, 112 + 48 * i, 48))
    img = Image.new("RGBA", (48, 19), (0, 0, 0, 0))
    img.alpha_composite(f, (0, 3))
    if wave:
        px = img.load()
        sleeve, cuff, mitt = SANTA_ARM[wave]
        pts = {p: (228, 59, 68, 255) for p in sleeve}
        pts.update({p: (255, 255, 255, 255) for p in cuff})
        pts.update({p: (115, 62, 57, 255) for p in mitt})
        for (x, y), c in pts.items():
            px[x, y] = c
        for (x, y) in list(pts):
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                q = (x + dx, y + dy)
                if q not in pts and 0 <= q[0] < 48 and 0 <= q[1] < 19 and px[q][3] == 0:
                    px[q] = (24, 20, 37, 255)
    return img


def make_santa():
    for f in range(4):
        save("Santa", f"fly{f + 1}", up(net_sleigh(f), 6))
        save("Santa", f"wave{f + 1}", up(net_sleigh(f, 1 + f % 2), 6))
    for i, col in enumerate([0, 2, 3, 6], start=1):          # 4 of the 7 wrapped presents
        g = zombcool().crop((64 + 16 * col, 0, 80 + 16 * col, 16))
        save("Santa", f"gift{i}", up(g.crop(g.getbbox()), 4))


# ------------------------------------------------------------ the family
def person(a, x, base, h, sweater, hair, pose, kind):
    head_top = base - h
    hx = x + 1
    # legs
    rect(a, x + 1, base - 4, x + 3, base, (50, 55, 80, 255))
    rect(a, x + 4, base - 4, x + 6, base, (50, 55, 80, 255))
    # body
    rect(a, x, head_top + 6, x + 7, base - 4, sweater)
    rect(a, x, head_top + 9, x + 7, head_top + 10, shade(sweater, 1.3))
    # head
    rect(a, hx, head_top + 1, hx + 5, head_top + 6, SKIN)
    if kind == "grandma":
        rect(a, hx, head_top, hx + 5, head_top + 2, hair)
        rect(a, hx + 1, head_top - 2, hx + 4, head_top, hair)
        put(a, hx + 1, head_top + 3, K)
        put(a, hx + 3, head_top + 3, K)
        put(a, hx + 2, head_top + 3, (120, 120, 130, 255))
    elif kind == "kid":
        rect(a, hx, head_top - 1, hx + 5, head_top + 1, RED)
        rect(a, hx + 2, head_top - 3, hx + 5, head_top - 1, RED)
        put(a, hx + 5, head_top - 3, (250, 250, 250, 255))
        rect(a, hx - 1, head_top + 1, hx + 6, head_top + 2, (250, 250, 250, 255))
    else:
        rect(a, hx, head_top, hx + 5, head_top + 2, hair)
        if kind == "mom":
            rect(a, hx - 1, head_top + 1, hx, head_top + 7, hair)
            rect(a, hx + 5, head_top + 1, hx + 6, head_top + 7, hair)
    if kind != "grandma":
        put(a, hx + 1, head_top + 3, K)
        put(a, hx + 3, head_top + 3, K)
    if pose == "sad":
        put(a, hx + 1, head_top + 5, K)
        put(a, hx + 2, head_top + 4, K)
        put(a, hx + 3, head_top + 5, K)
    else:
        put(a, hx + 1, head_top + 4, K)
        put(a, hx + 2, head_top + 5, K)
        put(a, hx + 3, head_top + 4, K)
    # arms
    if pose in ("wave1", "wave2"):
        up_l = pose == "wave1"
        rect(a, x - 1, head_top + (2 if up_l else 6), x, head_top + (7 if up_l else 11), sweater)
        rect(a, x + 7, head_top + (6 if up_l else 2), x + 8, head_top + (11 if up_l else 7), sweater)
        put(a, x - 1, head_top + (1 if up_l else 11), SKIN)
        put(a, x + 7, head_top + (11 if up_l else 1), SKIN)
    else:
        rect(a, x - 1, head_top + 6, x, head_top + 11, sweater)
        rect(a, x + 7, head_top + 6, x + 8, head_top + 11, sweater)


def family_art(pose):
    a = np.zeros((24, 48, 4), np.uint8)
    person(a, 2, 23, 16, (150, 90, 200, 255), (200, 200, 210, 255), pose, "grandma")
    person(a, 13, 23, 20, (60, 110, 200, 255), (100, 65, 40, 255), "wave2" if pose == "wave1" else
           ("wave1" if pose == "wave2" else pose), "dad")
    person(a, 25, 23, 12, (60, 160, 80, 255), (90, 60, 40, 255), pose, "kid")
    person(a, 36, 23, 18, (210, 50, 60, 255), (70, 45, 35, 255), "wave2" if pose == "wave1" else
           ("wave1" if pose == "wave2" else pose), "mom")
    img = Image.fromarray(a, "RGBA")
    m = mask_of(img)
    arr = np.asarray(img).copy()
    arr[dilate(m) & ~m] = K
    return Image.fromarray(arr, "RGBA")


def make_snowball():
    ball = Image.open(os.path.join(NET, "alf0186_snowball.png")).convert("RGBA")   # by alf0186 (CC0)
    save("Snowball", "ball", ball.crop(ball.getbbox()))


def make_family():
    for pose in ("stand", "wave1", "wave2", "sad"):
        save("Family", pose, up(family_art(pose), 4))
        save("Family", pose + " small", up(family_art(pose), 3))     # in a game (always shown at 100%)


def santa_face():
    a = np.zeros((20, 20, 4), np.uint8)
    for y in range(20):
        for x in range(20):
            if ((x - 10) / 5.6) ** 2 + ((y - 10) / 4.6) ** 2 <= 1:
                a[y, x] = SKIN
            if ((x - 10) / 7.4) ** 2 + ((y - 14) / 5.2) ** 2 <= 1 and y >= 11:
                a[y, x] = (250, 250, 250, 255)
            if y <= 6 and abs(x - 10 - (6 - y) * 0.6) <= 6 - (6 - y) * 0.9:
                a[y, x] = RED
    rect(a, 3, 6, 18, 8, (250, 250, 250, 255))
    rect(a, 15, 1, 18, 4, (250, 250, 250, 255))
    put(a, 8, 9, K)
    put(a, 12, 9, K)
    put(a, 10, 11, (240, 120, 110, 255))
    rect(a, 6, 12, 15, 13, (235, 235, 235, 255))
    put(a, 9, 15, K)
    put(a, 10, 15, K)
    put(a, 11, 15, K)
    img = Image.fromarray(a, "RGBA")
    m = mask_of(img)
    arr = np.asarray(img).copy()
    arr[dilate(m) & ~m] = K
    return Image.fromarray(arr, "RGBA")


def portraits():
    star = grid(["....K....", "...KYK...", "KKKKYKKKK", "KYYYYYYYK", ".KYYYYYK.", "..KYYYK..", ".KYYKYYK.",
                 "KYKK.KKYK", "KK.....KK"], pal(Y=(255, 214, 80)))
    return {
        "narrator": up(star, 2),
        "santa": santa_face(),
        "salju": snowman("talk", "santa").crop((4, 1, 24, 21)),
        "boss": boss_art("angry").crop((18, 14, 44, 38)),
        "boss_down": boss_art("down").crop((18, 14, 44, 38)),
        "family": family_art("wave1").crop((12, 0, 34, 22)),
        "grandma": family_art("stand").crop((0, 3, 12, 17)),
        "dad": family_art("stand").crop((11, 0, 23, 14)),
        "kid": family_art("stand").crop((23, 6, 35, 20)),
        "mom": family_art("stand").crop((34, 2, 46, 16)),
    }


STORY = [
    ("narrator", ("", ""), (["It's Christmas Eve in Snowtown!", "Every family had a big Christmas",
                             "party with presents and yummy food."],
                            ["Malam Natal di Kota Salju!", "Setiap keluarga mengadakan pesta",
                             "Natal dengan kado dan makanan enak."])),
    ("narrator", ("", ""), (["But after the parties, holiday trash", "was everywhere... and the Christmas",
                             "lights went dark!"],
                            ["Tapi setelah pesta, sampah ada di", "mana-mana... dan lampu Natal pun",
                             "padam!"])),
    ("boss", ("JUNK SLEIGH", "KERETA SAMPAH"), (["HA HA HA! More trash for everyone!", "With all this mess, nobody will",
                                                 "get presents this year!"],
                                                ["HA HA HA! Sampah untuk semua!", "Dengan kekacauan ini, tidak ada",
                                                 "yang dapat kado tahun ini!"])),
    ("santa", ("SANTA", "SINTERKLAS"), (["Ho ho ho... oh no! I can't land", "my sleigh in a town full of trash!"],
                                        ["Ho ho ho... gawat! Keretaku tidak", "bisa mendarat di kota penuh sampah!"])),
    ("salju", ("SALJU", "SALJU"), (["Don't worry, Santa! I'll sort it all:", "Recycle, Reuse, Reduce and Compost!"],
                                   ["Tenang, Sinterklas! Aku akan memilah", "semuanya: Daur Ulang, Pakai Lagi,",
                                    "Kurangi, dan Kompos!"])),
    ("santa", ("SANTA", "SINTERKLAS"), (["Ho ho ho! Clean each place and I'll", "bring the presents. I'll drop magic",
                                         "ornaments to help you on the way!"],
                                        ["Ho ho ho! Bersihkan tiap tempat dan", "aku akan bawa kadonya. Aku juga",
                                         "menjatuhkan hiasan ajaib untukmu!"])),
]
ENDING = [
    ("boss_down", ("JUNK SLEIGH", "KERETA SAMPAH"), (["Nooo! My junk sleigh is broken...", "Fine! I'll recycle it.",
                                                      "Merry Christmas, I guess..."],
                                                     ["Tidaaak! Kereta sampahku rusak...", "Baiklah! Akan kudaur ulang.",
                                                      "Selamat Natal deh..."])),
    ("santa", ("SANTA", "SINTERKLAS"), (["Ho ho ho! You saved Christmas!", "Every place is clean and bright.",
                                         "Presents for everyone!"],
                                        ["Ho ho ho! Kamu menyelamatkan Natal!", "Semua tempat bersih dan terang.",
                                         "Kado untuk semuanya!"])),
    ("family", ("THE FAMILY", "KELUARGA"), (["Merry Christmas, Salju! Thank you!", "Let's keep our town clean every",
                                             "day - not just at Christmas!"],
                                            ["Selamat Natal, Salju! Terima kasih!", "Ayo jaga kota kita tetap bersih",
                                             "setiap hari, bukan cuma saat Natal!"])),
    ("salju", ("SALJU", "SALJU"), (["Remember: Reduce, Reuse, Recycle", "and Compost. Have a merry,",
                                    "GREEN Christmas!"],
                                   ["Ingat: Kurangi, Pakai Lagi, Daur", "Ulang, dan Kompos. Selamat Natal",
                                    "yang HIJAU!"])),
]


LEVEL_SCENES = {
    1: [("grandma", ("GRANDMA", "NENEK"), (["Oh dear! After the party, our street", "is full of wrapping paper and plates!",
                                            "Can you help us, Salju?"],
                                           ["Aduh! Setelah pesta, jalan kita", "penuh kertas kado dan piring!",
                                            "Bisa bantu kami, Salju?"])),
        ("salju", ("SALJU", "SALJU"), (["Plain paper: RECYCLE. Plates: REDUCE.", "If the Junk Sleigh comes, make combos",
                                        "and I'll throw snowballs at it!"],
                                       ["Kertas polos: DAUR ULANG. Piring:", "KURANGI. Kalau Kereta Sampah datang,",
                                        "buat kombo, aku lempar bola salju!"]))],
    2: [("kid", ("THE KIDS", "ANAK-ANAK"), (["We want to go ice-skating, but the", "frozen lake is covered in cups and",
                                             "gift bags!"],
                                            ["Kami mau main seluncur es, tapi", "danaunya penuh gelas dan tas kado!"])),
        ("salju", ("SALJU", "SALJU"), (["Gift bags can be REUSED next year!", "Careful - a blizzard is coming."],
                                       ["Tas kado bisa DIPAKAI LAGI tahun", "depan! Hati-hati, badai salju datang."]))],
    3: [("dad", ("DAD", "AYAH"), (["The Christmas market is a mess!", "Orange peels, cards and broken",
                                   "fairy lights everywhere!"],
                                  ["Pasar Natal berantakan!", "Kulit jeruk, kartu, dan lampu hias",
                                   "rusak di mana-mana!"])),
        ("salju", ("SALJU", "SALJU"), (["Peels go in COMPOST. Broken lights", "are B3 waste - don't catch them!"],
                                       ["Kulit buah ke KOMPOS. Lampu hias", "rusak itu limbah B3 - jangan ditangkap!"]))],
    4: [("mom", ("MOM", "IBU"), (["Someone dumped old tinsel and", "Christmas tree branches in the",
                                  "forest. The animals can't play!"],
                                 ["Ada yang membuang rumbai dan", "ranting pohon Natal di hutan.",
                                  "Hewan-hewan tidak bisa bermain!"])),
        ("salju", ("SALJU", "SALJU"), (["Pine branches can be composted,", "and plastic tinsel - use less of it!",
                                        "The birds and bunnies will be back."],
                                       ["Ranting cemara bisa jadi kompos,", "dan rumbai plastik - kurangi!",
                                        "Burung dan kelinci akan kembali."]))],
    5: [("boss", ("JUNK SLEIGH", "KERETA SAMPAH"), (["You'll never reach Santa's workshop!", "Take THIS! HA HA HA!"],
                                                    ["Kamu tak akan sampai ke bengkel", "Sinterklas! Rasakan ini! HA HA HA!"])),
        ("santa", ("SANTA", "SINTERKLAS"), (["Salju! Every right catch hurts the", "Junk Sleigh - and 3 in a row throws",
                                             "a snowball at it!"],
                                            ["Salju! Setiap tangkapan benar melukai", "Kereta Sampah. 3 benar berturut-turut",
                                             "melempar bola salju!"]))],
}


def dialog_box(who, name, rows):
    img = up(rrect(220, 52, (24, 30, 58, 245), K, inner=GOLD, cut=2), 4)
    frame = up(rrect(40, 40, (60, 80, 140, 255), K, inner=(150, 180, 240, 255), cut=2), 4)
    p = portraits()[who]
    s = max(1, min(136 // p.width, 136 // p.height))
    pi = up(p, s)
    paste(frame, pi, (frame.width - pi.width) // 2, (frame.height - pi.height) // 2)
    paste(img, frame, 24, 24)
    x0 = 216
    y = 28
    if name:
        paste(img, text(name, 3, GOLD, K), x0, y)
        y += 40
    else:
        y += 12
    for r in rows:
        paste(img, fitw(text(r, 2, WHITE, None), 640, r), x0, y)
        y += 28
    hint = text(T("click / tap >", "klik / ketuk >"), 2, HINT, None)
    paste(img, hint, img.width - hint.width - 24, img.height - hint.height - 18)
    return img


def make_story_panels():
    for i, (who, name, (en, id_)) in enumerate(STORY, start=1):
        save("Panel", f"story{i}", dialog_box(who, T(*name), T(en, id_)), lang=True)
    for i, (who, name, (en, id_)) in enumerate(ENDING, start=1):
        save("Panel", f"ending{i}", dialog_box(who, T(*name), T(en, id_)), lang=True)
    for lv, pages in LEVEL_SCENES.items():
        for pg, (who, name, (en, id_)) in enumerate(pages, start=1):
            save("Panel", f"lvstory{lv}_{pg}", dialog_box(who, T(*name), T(en, id_)), lang=True)
    GEO["level_scene_pages"] = 2
    GEO["story_pages"] = len(STORY)
    GEO["ending_pages"] = len(ENDING)
    # the last page: THE END
    img = panel_base(200, 120)
    W = img.width
    paste_c(img, text(T("MERRY", "SELAMAT"), 6, grad=RED_GRAD, outline=K, shadow=SHADOW), W / 2, 30)
    paste_c(img, text(T("CHRISTMAS!", "NATAL!"), 6, grad=GREEN_GRAD, outline=K, shadow=SHADOW), W / 2, 92)
    paste_c(img, text(T("THE END - you saved Christmas!", "TAMAT - kamu menyelamatkan Natal!"), 2, GOLD, None), W / 2, 176)
    paste_c(img, text(T("Made by Hizkia Kenji Ng, 7K, SMP Negeri 3", "Dibuat oleh Hizkia Kenji Ng, 7K, SMP Negeri 3"),
                      2, HINT, None), W / 2, 214)
    for x, key in zip([W / 2 - 165, W / 2 - 55, W / 2 + 55, W / 2 + 165], BINS):
        paste_c(img, up(skinned(key, "snowy"), 3), x, 262)
    save("Panel", "theend", img, lang=True)


def make_bars():
    for n in range(21):
        bar = np.zeros((7, 64, 4), np.uint8)
        bar[:, :] = K
        bar[1:6, 1:63] = (60, 40, 50, 255)
        bar[1:6, 1:1 + n * 3] = (230, 70, 70, 255)
        bar[1:3, 1:1 + n * 3] = (255, 130, 110, 255)
        img = up(Image.fromarray(bar, "RGBA"), 4)
        for lang, sfx in LANGS:
            CUR["lang"], CUR["sfx"] = lang, sfx
            lab = text(T("JUNK SLEIGH", "KERETA SAMPAH"), 2, (255, 150, 140, 255))
            full = Image.new("RGBA", (img.width, img.height + lab.height + 2), (0, 0, 0, 0))
            paste(full, lab, 0, 0)
            paste(full, img, 0, lab.height + 2)
            save("Boss Bar", f"bar{n}", full, lang=True)
        CUR["lang"], CUR["sfx"] = "en", ""
        cbar = np.zeros((5, 40, 4), np.uint8)
        cbar[:, :] = K
        cbar[1:4, 1:39] = (40, 55, 50, 255)
        filled = int(round(38 * n / 20))
        cbar[1:4, 1:1 + filled] = (110, 220, 100, 255)
        cbar[1, 1:1 + filled] = (180, 255, 160, 255)
        img = up(Image.fromarray(cbar, "RGBA"), 4)
        leaf = up(grid(["...KKK", ".KKGGK", "KGGGGK", "KGGGK.", "KKKK.."], pal(G=(110, 220, 100))), 4)
        full = Image.new("RGBA", (leaf.width + 6 + img.width, max(leaf.height, img.height)), (0, 0, 0, 0))
        paste(full, leaf, 0, 0)
        paste(full, img, leaf.width + 6, (full.height - img.height) // 2)
        save("Clean Bar", f"clean{n}", full)


# ------------------------------------------------------------- buttons
GREEN, BLUE, ORANGE, PURPLE, PINK, GRAY = (60, 170, 70), (60, 125, 225), (240, 145, 40), (150, 90, 200), \
    (215, 80, 140), (115, 125, 150)
GOLDB, SKY = (215, 160, 40), (90, 160, 215)


def button_img(w, h, col, hover):
    col = rgba(col)
    fill = shade(col, 1.18) if hover else col
    frame = rrect(w, h, fill, K, hi=shade(fill, 1.35), lo=shade(fill, 0.72), lo_rows=2, cut=2)
    if hover:
        frame = add_outline(frame, (255, 240, 140, 255), diag=False)
        frame = add_outline(frame, K, diag=False)
    else:
        frame = ImageOps.expand(frame, 2, (0, 0, 0, 0))
    return up(frame, 4)


def simple_button(name, label, col, w=100, h=20, scale=4, sprite="Button"):
    for hover in (False, True):
        img = button_img(w, h, col, hover)
        t = fitw(text(label, scale, WHITE, None, shadow=shade(rgba(col), 0.45)), w * 4 - 20, f"button {name}")
        paste(img, t, (img.width - t.width) // 2, (img.height - t.height) // 2 - 2)
        save(sprite, name + ("_hover" if hover else ""), img, lang=True)


def two_line_button(name, label, sub, col, icon=None, w=124, h=27, tscale=4):
    for hover in (False, True):
        img = button_img(w, h, col, hover)
        t = fitw(text(label, tscale, WHITE, None, shadow=shade(rgba(col), 0.45)), w * 4 - 24, f"{name} title")
        ty = 8 + (16 if h >= 27 else 10)
        paste(img, t, (img.width - t.width) // 2, ty)
        if icon is not None:
            paste(img, icon, 52, ty + (40 - icon.height) // 2)
            paste(img, ImageOps.mirror(icon), img.width - 52 - icon.width, ty + (40 - icon.height) // 2)
        s = fitw(text(sub, 2, WHITE, None), w * 4 - 20, f"{name} subtitle")
        stroke = text(sub, 2, shade(rgba(col), 0.4), None)
        sy = img.height - 8 - 16 - (30 if h >= 27 else 22)
        paste(img, stroke, (img.width - s.width) // 2 + 2, sy + 2)
        paste(img, s, (img.width - s.width) // 2, sy)
        save("Button", name + ("_hover" if hover else ""), img, lang=True)


MONITOR = grid([
    "KKKKKKKKKKKK",
    "KBWBBBBBBBBK",
    "KBBBBBBBBBBK",
    "KBBBBBBBBBBK",
    "KBBBBBBBBBBK",
    "KBBBBBBBBBBK",
    "KKKKKKKKKKKK",
    "....KGGK....",
    "..KKKKKKKK..",
], pal(B=(140, 210, 255), W=(255, 255, 255), G=(150, 160, 180)))
PHONE = up(grid([
    ".KKKKK.",
    "KGGGGGK",
    "KGWWWGK",
    "KGWWWGK",
    "KGWWWGK",
    "KGWWWGK",
    "KGWWWGK",
    "KGGGGGK",
    "KGGKGGK",
    ".KKKKK.",
], pal(G=(150, 160, 180), W=(140, 210, 255))), 2)
MOBILE_OPTIONS = {
    1: (("MOVE WITH", "GERAK PAKAI"), [("ARROWS + DRAG", "PANAH + GESER"), ("ARROWS ONLY", "PANAH SAJA"),
                                      ("DRAG ONLY", "GESER SAJA")]),
    2: (("BUTTON SIZE", "UKURAN TOMBOL"), [("SMALL", "KECIL"), ("NORMAL", "SEDANG"), ("BIG", "BESAR")]),
    3: (("BUTTON SPOT", "POSISI TOMBOL"), [("CORNERS", "POJOK"), ("LEFT SIDE", "SISI KIRI"),
                                          ("RIGHT SIDE", "SISI KANAN")]),
    4: (("SWAP BUTTON", "TOMBOL TUKAR"), [("TOP BAR", "ATAS SAJA"), ("TOP + BOTTOM", "ATAS + BAWAH")]),
}
MODES = [
    ("tutorial", ("TUTORIAL", "TUTORIAL"), ("Learn with Salju", "Belajar bersama Salju"), TEAL[:3]),
    ("story", ("STORY", "CERITA"), ("Save Christmas!", "Selamatkan Natal!"), GOLDB),
    ("endless", ("ENDLESS", "TANPA AKHIR"), ("Classic, pick a level", "Klasik, pilih kesulitan"), GREEN),
    ("time", ("TIME ATTACK", "LAWAN WAKTU"), ("60 seconds!", "60 detik!"), ORANGE),
    ("zen", ("ZEN", "ZEN"), ("No hearts, just learn", "Tanpa nyawa, santai"), SKY),
    ("twop", ("2 PLAYERS", "2 PEMAIN"), ("Co-op or versus (PC)", "Kerja sama / lawan (PC)"), PINK),
]


def make_buttons():
    simple_button("play", T("PLAY", "MAIN"), GREEN)
    for name, words, col in [("howto", ("HOW TO PLAY", "CARA MAIN"), BLUE), ("collection", ("COLLECTION", "KOLEKSI"), PINK),
                             ("shop", ("SHOP", "TOKO"), GOLDB), ("controls", ("CONTROLS", "KONTROL"), PURPLE),
                             ("settings", ("SETTINGS", "PENGATURAN"), SKY), ("credits", ("CREDITS", "KREDIT"), ORANGE)]:
        simple_button(name, T(*words), col, w=72, h=14, scale=3)
    simple_button("back", T("< BACK", "< KEMBALI"), GRAY)
    simple_button("retry", T("PLAY AGAIN", "MAIN LAGI"), GREEN)
    simple_button("menu", T("MAIN MENU", "MENU UTAMA"), BLUE)
    simple_button("map", T("STORY MAP", "PETA CERITA"), GOLDB)
    simple_button("next", T("NEXT >", "LANJUT >"), GREEN)
    simple_button("resume", T("RESUME", "LANJUT"), GREEN)
    simple_button("restart", T("RESTART", "ULANGI"), ORANGE)
    simple_button("quit", T("MAIN MENU", "MENU UTAMA"), BLUE)
    simple_button("page2", T("MORE >", "LAGI >"), PURPLE, w=70)
    simple_button("page3", T("MORE >", "LAGI >"), PURPLE, w=70)
    simple_button("page1", T("< BASICS", "< DASAR"), PURPLE, w=70)
    simple_button("skip", T("SKIP >>", "LEWATI >>"), GRAY, w=60, h=13, scale=3)
    simple_button("reset", "RESET", (205, 80, 80), w=60, h=13, scale=3)
    simple_button("langbtn", T("ENGLISH", "INDONESIA"), BLUE, w=80, h=14, scale=3)
    simple_button("vol_minus", "-", GRAY, w=14, h=14, scale=4)
    simple_button("vol_plus", "+", GRAY, w=14, h=14, scale=4)
    two_line_button("easy", T("EASY", "MUDAH"), T("SLOW + NAME TAGS + 5 HEARTS", "LAMBAT + ADA NAMA + 5 NYAWA"), GREEN)
    two_line_button("medium", T("MEDIUM", "SEDANG"), T("FASTER TRASH + 3 HEARTS", "LEBIH CEPAT + 3 NYAWA"),
                    (225, 160, 30))
    two_line_button("hard", T("HARD", "SULIT"), T("SUPER FAST + WIND + 3 HEARTS", "SUPER CEPAT + ANGIN + 3 NYAWA"),
                    (215, 55, 55))
    two_line_button("pc", "PC", T("KEYBOARD: ARROWS + SPACE", "KEYBOARD: PANAH + SPASI"), BLUE, up(MONITOR, 4))
    two_line_button("mobile", "MOBILE", T("TOUCH BUTTONS ON SCREEN", "TOMBOL SENTUH DI LAYAR"), TEAL[:3],
                    up(PHONE, 2))
    two_line_button("coop", T("CO-OP", "KERJA SAMA"), T("SHARE 5 HEARTS", "BERBAGI 5 NYAWA"), (60, 140, 220))
    two_line_button("versus", T("VERSUS", "LAWAN"), T("90 SEC - MOST POINTS WINS", "90 DETIK - POIN TERBANYAK"),
                    (215, 70, 90))
    for key, title, sub, col in MODES:
        two_line_button("mode_" + key, T(*title), T(*sub), col, w=100, h=24, tscale=3)
    two_line_button("mode_twop_locked", T(*MODES[5][1]), T("PC ONLY", "HANYA DI PC"), (110, 110, 125), w=100, h=24,
                    tscale=3)
    tabs = {"pc": (T("PC KEYS", "TOMBOL PC"), BLUE, 70), "mobile": ("MOBILE", TEAL[:3], 70),
            "pedia": (T("TRASH-O-PEDIA", "SAMPAHPEDIA"), (40, 150, 90), 90),
            "badges": (T("BADGES", "LENCANA"), (205, 150, 30), 90)}
    for key, (label, col, w) in tabs.items():
        for state in ("on", "off"):
            c = col if state == "on" else (85, 92, 120)
            for hover in (False, True):
                img = button_img(w, 14, c, hover)
                t = fitw(text(label, 3, WHITE if state == "on" else (200, 205, 220, 255), None,
                              shadow=shade(rgba(c), 0.45)), w * 4 - 20, f"tab {key}")
                paste(img, t, (img.width - t.width) // 2, (img.height - t.height) // 2 - 2)
                save("Button", f"tab_{key}_{state}" + ("_hover" if hover else ""), img, lang=True)
    tri = grid(["K...", "KK..", "KWK.", "KWWK", "KWK.", "KK..", "K..."], pal(W=(255, 255, 255)))
    for n, (_label, values) in MOBILE_OPTIONS.items():
        for vi, val in enumerate(values, start=1):
            for hover in (False, True):
                img = button_img(100, 14, TEAL[:3], hover)
                t = text(T(*val), 2, WHITE, None, shadow=(10, 60, 55, 255))
                paste(img, t, (img.width - t.width) // 2, (img.height - t.height) // 2 - 2)
                paste(img, up(ImageOps.mirror(tri), 2), 28, (img.height - 14) // 2 - 2)
                paste(img, up(tri, 2), img.width - 28 - 8, (img.height - 14) // 2 - 2)
                save("Button", f"opt{n}_{vi}" + ("_hover" if hover else ""), img, lang=True)


# ---------------------------------------------------------- title + headings
def snowy_text(word, scale, grad):
    """Pixel text with snow sitting on top of every letter."""
    art = text_art(word, grad=grad, outline=K, shadow=(20, 30, 60, 255))
    arr = np.asarray(art).copy()
    arr = np.pad(arr, ((5, 0), (0, 0), (0, 0)))
    h, w = arr.shape[:2]
    rng = np.random.default_rng(len(word))
    for x in range(w):
        ys = np.nonzero(arr[:, x, 3])[0]
        if len(ys) == 0 or tuple(arr[ys[0], x]) != K:
            continue
        y = ys[0]
        arr[y - 1, x] = K
        arr[y, x] = (250, 252, 255, 255)
        if y + 1 < h and arr[y + 1, x, 3] and tuple(arr[y + 1, x]) != K and rng.random() < 0.45:
            arr[y + 1, x] = (215, 230, 250, 255)
    return up(Image.fromarray(arr, "RGBA"), scale)


def make_title():
    red = [rgba(c) for c in [(255, 200, 190), (255, 160, 150), (250, 120, 110), (235, 85, 80),
                             (215, 60, 60), (190, 45, 50), (165, 35, 45), (140, 28, 40)]]
    green = [rgba(c) for c in [(200, 255, 140), (170, 240, 110), (140, 225, 90), (110, 205, 70),
                               (85, 185, 55), (65, 160, 45), (50, 135, 40), (40, 115, 35)]]
    t1 = snowy_text("JINGLE", 6, red)
    t2 = snowy_text("BINS", 6, green)
    hat = up(grid(["......KKK..", "....KKRRRK.", "..KKRRRRK..", ".KRRRRRRKKK", "KWWWWWWWKWK", "KKKKKKKKKKK"],
                  pal(R=(220, 45, 55), W=(250, 250, 250))), 5)
    paste(t1, hat, 0, 2)
    subs = [text(bin_name(k), 2, shade(BIN_COL[k], 1.25), K, shadow=(20, 30, 60, 255)) for k in BINS]
    sw = sum(s.width for s in subs) + 3 * 28
    W = max(t1.width + 48 + t2.width, sw) + 8
    tag = text(T("A GREEN CHRISTMAS ADVENTURE", "PETUALANGAN NATAL HIJAU"), 2, GOLD, K, shadow=(20, 30, 60, 255))
    img = Image.new("RGBA", (W, t1.height + 20 + subs[0].height + 4 + tag.height + 8), (0, 0, 0, 0))
    x = (W - (t1.width + 48 + t2.width)) // 2
    paste(img, t1, x, 0)
    paste(img, t2, x + t1.width + 48, 0)
    x = (W - sw) // 2
    y = t1.height + 12
    dot = up(rrect(3, 3, GOLD, K, cut=1), 3)
    for i, s in enumerate(subs):
        paste(img, s, x, y)
        x += s.width
        if i < 3:
            paste(img, dot, x + 9, y + 4)
            x += 28
    paste_c(img, tag, W / 2, y + subs[0].height + 8)
    save("Title", "logo", fitw(img, 940, "logo"), lang=True)
    for name, words in [("difficulty", ("CHOOSE DIFFICULTY", "PILIH KESULITAN")),
                        ("device", ("CHOOSE YOUR DEVICE", "PILIH PERANGKAT")),
                        ("mode", ("CHOOSE A MODE", "PILIH MODE")), ("twop", ("2 PLAYERS", "2 PEMAIN"))]:
        save("Title", name, text(T(*words), 4, WHITE, K, shadow=(20, 30, 60, 255)), lang=True)


# -------------------------------------------------------------- panels
def panel_base(w_art, h_art):
    return up(rrect(w_art, h_art, (28, 36, 68, 255), K, inner=(88, 110, 175, 255), cut=2), 4)


def arrow_icon(name):
    a = grid(["...K...", "..KK...", ".KKKKKK", "KKKKKKK", ".KKKKKK", "..KK...", "...K..."], pal())
    return {"left arrow": a, "right arrow": ImageOps.mirror(a),
            "up arrow": a.transpose(Image.Transpose.ROTATE_270),
            "down arrow": a.transpose(Image.Transpose.ROTATE_90)}[name]


def keycap(label):
    w = 14 if len(label) == 1 else 8 * len(label) + 5
    cap = up(rrect(w, 14, (230, 232, 240, 255), K, lo=(170, 175, 190, 255), lo_rows=2, cut=1), 2)
    g = up(arrow_icon("left arrow" if label == "<" else "right arrow"), 2) if label in ("<", ">") else text(label, 2, K, None)
    paste(cap, g, (cap.width - g.width) // 2, (cap.height - g.height) // 2 - 2)
    return cap


def lines(img, rows, x, y, scale=2, col=WHITE, step=22, maxw=None, center=False):
    for r in rows:
        t = text(r, scale, col, None)
        if maxw:
            fitw(t, maxw, r)
        paste(img, t, (x - t.width // 2) if center else x, y)
        y += step
    return y


def howto_title(img, sub=None):
    W = img.width
    paste_c(img, text(T("HOW TO PLAY", "CARA MAIN"), 4, GOLD, K, shadow=SHADOW), W / 2, 18)
    if sub:
        paste_c(img, text(sub, 2, HINT, None), W / 2, 62)


def make_howto():
    img = panel_base(230, 150)
    W = img.width
    howto_title(img)
    lines(img, [T("After the Christmas parties, trash is falling!", "Setelah pesta Natal, sampah berjatuhan!"),
                T("Catch it with the RIGHT bin to save Christmas.", "Tangkap dengan tong yang BENAR!")],
          W // 2, 64, center=True, maxw=880)
    rows = [
        (["<", ">"], ["A", "D"], T("Move the bin", "Gerakkan tong")),
        (["SPACE"], ["W"], T("Change to the next bin", "Ganti ke tong berikutnya")),
        (["1", "2", "3"], ["Z", "X", "C"], T("Swap with a mini bin", "Tukar dengan tong mini")),
    ]
    y = 110
    orw = text(T("or", "atau"), 2, HINT, None)
    for k1, k2, desc in rows:
        x = 100
        for k in k1:
            cap = keycap(k)
            paste(img, cap, x, y)
            x += cap.width + 4
        paste(img, orw, x + 6, y + 8)
        x += orw.width + 14
        for k in k2:
            cap = keycap(k)
            paste(img, cap, x, y)
            x += cap.width + 4
        dx = max(x + 22, 400)
        paste(img, fitw(text(desc, 2, WHITE, None), 900 - dx, desc), dx, y + 8)
        y += 30
    paste(img, up(PHONE, 1), 104, y - 2)
    paste(img, fitw(text(T("MOBILE: hold the arrows, tap SWAP or a mini bin",
                           "MOBILE: tahan panah, ketuk TUKAR atau tong mini"), 2, (150, 230, 220, 255), None),
                    780, "mobile line"), 126, y + 2)
    y += 22
    paste(img, up(HEART, 2), 100, y)
    paste(img, text(T("Wrong bin or trash hits the ground = -1 heart", "Salah tong / sampah jatuh = -1 nyawa"), 2,
                    (255, 150, 160, 255), None), 126, y)
    colw, gap, x0, y0 = 216, 6, 20, 270
    for ci, key in enumerate(BINS):
        cx = x0 + ci * (colw + gap)
        paste(img, up(rrect(colw // 4, 80, (20, 26, 50, 230), K, cut=2), 4), cx, y0)
        paste(img, up(rrect(colw // 4 - 2, 15, BIN_DARK[key], K, hi=BIN_COL[key], cut=2), 4), cx + 4, y0 + 4)
        paste(img, up(CANS[key], 2), cx + 8, y0 + 4)
        hd = fitw(text(bin_name(key), 2, WHITE, K), 162, "column head")
        paste(img, hd, cx + 54, y0 + 34 - hd.height // 2)
        for ri, it in enumerate([i for i in ITEMS if i["bin"] == key]):
            iy = y0 + 70 + ri * 60
            paste(img, up(it["art"], 2), cx + 4, iy)
            nm = fitw(text(T(it["ten"], it["tid"]), 2, WHITE, None), 176, "column item")
            paste(img, nm, cx + 38, iy + 8)
    save("Panel", "howto", img, lang=True)

    img = panel_base(230, 150)
    howto_title(img, T("SPECIAL STUFF", "HAL SPESIAL"))
    LX, RX, MAXW = 34, 478, 420
    paste(img, text(T("SANTA'S ORNAMENTS (catch!)", "HIASAN SINTERKLAS (tangkap!)"), 2, GOLD, None), LX, 96)
    descs = [T("SNOWFLAKE: trash slows", "SALJU: sampah melambat"), T("CANDY MAGNET: pulls in", "MAGNET PERMEN: tarik"),
             T("HEART: +1 life", "HATI: +1 nyawa"), T("STAR: blocks 1 mistake", "BINTANG: tahan 1 salah")]
    for i, ((_k, art), d) in enumerate(zip(POWERS, descs)):
        yy = 122 + i * 42
        paste(img, up(art, 2), LX, yy)
        paste(img, fitw(text(d, 2, WHITE, None), 396, d), LX + 40, yy + 8)
    paste(img, text(T("B3 WASTE: DON'T CATCH!", "SAMPAH B3: JANGAN TANGKAP!"), 2, (255, 120, 90, 255), None), LX, 300)
    for i, it in enumerate([i for i in ITEMS if i["bin"] == "b3"]):
        paste(img, up(it["art"], 3), LX + i * 58, 324)
    lines(img, [T("Batteries, fairy lights,", "Baterai, lampu hias, dan"),
                T("snow spray are dangerous!", "salju semprot berbahaya!"),
                T("fall to the ground!", "ke tanah!"), T("Dodge = +5 points", "Menghindar = +5 poin")], LX, 384, maxw=MAXW)
    secs = [
        (T("COMBO", "KOMBO"), GOLD, [T("Right bins in a row:", "Benar berturut-turut:"),
                                     T("x2, x3, x4, x5 points!", "poin x2, x3, x4, x5!")]),
        (T("BLIZZARD", "BADAI SALJU"), (150, 200, 255, 255),
         [T("Every 30 sec. No mistakes", "Tiap 30 detik. Tanpa salah"), T("= bonus + a quick QUIZ!", "= bonus + KUIS kilat!")]),
        (T("LIGHT UP THE TOWN", "NYALAKAN KOTA"), (120, 230, 90, 255),
         [T("Cleaner place = more", "Makin bersih = makin"), T("Christmas lights on!", "banyak lampu Natal!")]),
        (T("SNOWBALLS", "BOLA SALJU"), (200, 230, 255, 255), [T("3 right in a row: Salju", "3 benar berturut: Salju"),
                                                                T("hits the Junk Sleigh!", "lempar Kereta Sampah!")]),
        (T("SALJU THE SNOWMAN", "SALJU SI MANUSIA SALJU"), (150, 230, 255, 255),
         [T("cheers you on. Santa flies", "menyemangatimu. Sinterklas"), T("by with ornaments!", "datang bawa hiasan!")]),
    ]
    y = 96
    for head, col, rows in secs:
        paste(img, text(head, 2, col, None), RX, y)
        y = lines(img, rows, RX, y + 24, maxw=MAXW) + 14
    save("Panel", "howto2", img, lang=True)

    img = panel_base(230, 150)
    howto_title(img, T("GAME MODES & MORE", "MODE PERMAINAN & LAINNYA"))
    left = [
        (T("STORY", "CERITA"), GOLD, [T("4 places + Junk Sleigh.", "4 tempat + bos kereta."),
                                       T("Clean each place in time,", "Bersihkan tepat waktu,"),
                                       T("then Santa brings gifts!", "Sinterklas bawa kado!")]),
        (T("TIME ATTACK", "LAWAN WAKTU"), (255, 170, 80, 255), [T("60 seconds. Mistakes", "60 detik. Salah = poin"),
                                                                 T("cost 10 points.", "berkurang 10.")]),
        (T("ZEN", "ZEN"), (150, 230, 220, 255), [T("No hearts. Relax and", "Tanpa nyawa. Santai"),
                                                 T("learn the bins.", "sambil belajar.")]),
    ]
    right = [
        (T("2 PLAYERS (PC)", "2 PEMAIN (PC)"), (255, 130, 170, 255), [T("P1: A D move, W bin", "P1: A D gerak, W tong"),
                                                                       T("P2: <- -> move, ^ bin", "P2: <- -> gerak, ^ tong"),
                                                                       T("Co-op or versus!", "Kerja sama / lawan!")]),
        (T("COINS + SHOP", "KOIN + TOKO"), GOLD, [T("1 coin per 10 points.", "1 koin tiap 10 poin."),
                                                 T("Buy skins, hats, sparkles.", "Beli skin, topi, kilauan.")]),
        (T("SETTINGS", "PENGATURAN"), (120, 190, 255, 255), [T("Music + sound volume,", "Volume musik + efek,"),
                                                            T("English / Indonesia.", "Inggris / Indonesia.")]),
    ]
    for col_x, secs in ((LX, left), (RX, right)):
        y = 96
        for head, col, rows in secs:
            paste(img, text(head, 2, col, None), col_x, y)
            y = lines(img, rows, col_x, y + 24, maxw=MAXW) + 16
    save("Panel", "howto3", img, lang=True)


def make_credits():
    img = panel_base(180, 120)
    W = img.width
    paste_c(img, text(T("CREDITS", "KREDIT"), 6, GOLD, K, shadow=SHADOW), W / 2, 26)
    paste_c(img, text(T("MADE BY", "DIBUAT OLEH"), 2, HINT, None), W / 2, 104)
    rocky = [rgba(c) for c in [(255, 250, 200), (255, 235, 150), (255, 220, 110), (255, 205, 80),
                               (250, 185, 60), (240, 165, 45), (220, 140, 35), (200, 120, 30)]]
    name = text("Hizkia Kenji Ng", 5, grad=rocky, outline=K, shadow=SHADOW)
    assert name.width <= W - 40, name.width
    paste_c(img, name, W / 2, 146)
    paste_c(img, text("7K", 4, WHITE, K), W / 2, 216)
    paste_c(img, text("SMP Negeri 3", 4, WHITE, K), W / 2, 262)
    for x, key in zip([W / 2 - 165, W / 2 - 55, W / 2 + 55, W / 2 + 165], BINS):
        paste_c(img, up(skinned(key, "snowy"), 3), x, 318)
    paste_c(img, text(T("MUSIC: JINGLE BELLS (J. L. PIERPONT, 1857)", "MUSIK: JINGLE BELLS (J. L. PIERPONT, 1857)"),
                      2, HINT, None), W / 2, 404)
    art = text(T("SOME SPRITES: OPENGAMEART.ORG (CC0)", "BEBERAPA SPRITE: OPENGAMEART.ORG (CC0)"), 2, HINT, None)
    assert art.width <= W - 40, art.width
    paste_c(img, art, W / 2, 436)
    save("Panel", "credits", img, lang=True)


STAR = grid([
    "....K....",
    "...KYK...",
    "KKKKYKKKK",
    ".KYYYYYK.",
    "..KYYYK..",
    ".KYYKYYK.",
    "KYKK.KKYK",
    "KK.....KK",
], pal(Y=(255, 214, 80)))
STAR_EMPTY = grid([
    "....K....",
    "...KEK...",
    "KKKKEKKKK",
    ".KEEEEEK.",
    "..KEEEK..",
    ".KEEKEEK.",
    "KEKK.KKEK",
    "KK.....KK",
], pal(E=(70, 74, 100)))
RED_GRAD = [rgba(c) for c in [(255, 200, 160), (255, 170, 120), (255, 140, 90), (250, 110, 70),
                              (235, 85, 55), (215, 65, 45), (190, 50, 40), (165, 40, 35)]]
GREEN_GRAD = [rgba(c) for c in [(210, 255, 170), (180, 245, 140), (150, 230, 110), (120, 215, 90),
                                (95, 195, 70), (75, 170, 55), (60, 145, 45), (45, 120, 40)]]
GOLD_GRAD = [rgba(c) for c in [(255, 250, 200), (255, 235, 150), (255, 220, 110), (255, 205, 80),
                               (250, 185, 60), (240, 165, 45), (220, 140, 35), (200, 120, 30)]]
BLUE_GRAD = [rgba(c) for c in [(190, 235, 255), (150, 215, 255), (115, 195, 250), (85, 170, 240),
                               (65, 145, 225), (50, 120, 205), (40, 100, 180), (35, 85, 160)]]
PW, PH = 600, 340
ROW_A, ROW_B = 104, 150


def result_panel(name, title, grad, sub, sub_col, row_a, row_b, line5, line5_col=(180, 230, 255, 255), stars=False):
    img = panel_base(PW // 4, PH // 4)
    paste_c(img, fitw(text(title, 6, grad=grad, outline=K, shadow=SHADOW), 580, title), PW / 2, 12)
    if sub:
        paste_c(img, text(sub, 2, sub_col, None), PW / 2, 80)
    paste(img, text(row_a, 4, WHITE, K), 52, ROW_A)
    if row_b:
        paste(img, text(row_b, 4, GOLD, K), 52, ROW_B)
    if line5 == "BEST":
        t = text(T("NEW BEST!", "REKOR BARU!"), 4, GOLD, K, shadow=SHADOW)
        paste_c(img, t, PW / 2, 202)
        paste(img, up(STAR, 4), PW / 2 - t.width / 2 - 48, 200)
        paste(img, up(STAR, 4), PW / 2 + t.width / 2 + 12, 200)
    elif line5:
        paste_c(img, fitw(text(line5, 2, line5_col, None), 580, line5), PW / 2, 214)
    save("Panel", name, img, lang=True)


def make_results():
    labels = {1: (T("EASY MODE", "MODE MUDAH"), (120, 230, 90, 255)),
              2: (T("MEDIUM MODE", "MODE SEDANG"), (255, 190, 60, 255)),
              3: (T("HARD MODE", "MODE SULIT"), (255, 90, 90, 255)),
              4: (T("CO-OP MODE", "MODE KERJA SAMA"), (150, 200, 255, 255))}
    thanks = T("Thanks for a green Christmas!", "Terima kasih, Natal jadi hijau!")
    for d, (lab, col) in labels.items():
        for best in (False, True):
            result_panel(f"gameover{d}" + ("best" if best else ""), "GAME OVER", RED_GRAD, lab, col,
                         T("SCORE", "SKOR"), T("BEST", "TERBAIK"), "BEST" if best else thanks)
    for best in (False, True):
        result_panel("timeup" + ("best" if best else ""), T("TIME UP!", "WAKTU HABIS!"), GOLD_GRAD,
                     T("TIME ATTACK", "LAWAN WAKTU"), (255, 190, 80, 255), T("SCORE", "SKOR"), T("BEST", "TERBAIK"),
                     "BEST" if best else thanks)
    for lv, (key, en, id_, *_r) in enumerate(LEVELS, start=1):
        place = f"LEVEL {lv}: " + T(en, id_) if lv < 5 else T("BOSS: ", "BOS: ") + T(en, id_)
        nxt = T("Santa brought presents here!", "Sinterklas membawa kado!") if lv < 5 else \
            T("You saved Christmas! HERO!", "Natal selamat! PAHLAWAN!")
        result_panel(f"clear{lv}", T("LEVEL CLEAR!", "BERHASIL!"), GREEN_GRAD, place, (150, 230, 120, 255),
                     T("SCORE", "SKOR"), T("STARS", "BINTANG"), nxt, (150, 255, 150, 255))
        result_panel(f"fail{lv}", T("TRY AGAIN", "COBA LAGI"), RED_GRAD, place, (255, 170, 150, 255),
                     T("SCORE", "SKOR"), T("GOAL", "TARGET") if lv < 5 else None,
                     T("So close! You can do it!", "Sedikit lagi! Kamu pasti bisa!"))
    for name, title, grad in [("p1win", T("P1 WINS!", "P1 MENANG!"), BLUE_GRAD), ("p2win", T("P2 WINS!", "P2 MENANG!"), RED_GRAD),
                              ("draw", T("DRAW!", "SERI!"), GOLD_GRAD)]:
        result_panel(name, title, grad, "VERSUS", (255, 150, 180, 255), "P1", "P2", T("Good game!", "Permainan seru!"))
    GEO["go_y"] = GO_Y = 25
    top, left = GO_Y + PH / 4, -PW / 4
    GEO["go_score_digits"] = [(left + (340 + 16 + 32 * i) / 2, top - (ROW_A + 20) / 2) for i in range(5)]
    GEO["go_best_digits"] = [(left + (340 + 16 + 32 * i) / 2, top - (ROW_B + 20) / 2) for i in range(5)]
    GEO["go_stars_xy"] = (left + (340 + 80) / 2, top - (ROW_B + 20) / 2)
    GEO["beach_badge_xy"] = (-62, top - 280 / 2)
    GEO["coin_gain_xy"] = (82, top - 280 / 2)
    GEO["coin_gain_digits"] = [(104 + 16 * i, top - 280 / 2) for i in range(3)]


def make_paused():
    img = panel_base(150, 110)
    paste_c(img, text(T("PAUSED", "JEDA"), 6, (120, 190, 255, 255), K, shadow=SHADOW), 300, 18)
    paste_c(img, text(T("P = pause / continue", "P = jeda / lanjut"), 2, HINT, None), 300, 410)
    save("Panel", "paused", img, lang=True)


def make_menu_bits():
    lab = text(T("TRASH SORTED:", "SAMPAH DIPILAH:"), 2, HINT, None)
    save("Impact", "label", lab, lab.width, lab.height // 2, lang=True)
    coin = grid([
        "..KKKK..",
        ".KYYYYK.",
        "KYWYYyYK",
        "KYWYYyYK",
        "KYYYYyYK",
        "KYYYyyYK",
        ".KyyyyK.",
        "..KKKK..",
    ], pal(Y=(255, 210, 60), y=(220, 160, 30), W=(255, 250, 200)))
    save("Coin", "coin", up(coin, 4))
    plus = Image.new("RGBA", (64, 32), (0, 0, 0, 0))
    paste(plus, up(coin, 4), 0, 0)
    paste(plus, text("+", 3, GOLD, K), 36, 1)
    save("Coin", "coingain", plus, 16, 16)
    for n in range(4):
        img = Image.new("RGBA", (3 * 40, 32), (0, 0, 0, 0))
        for i in range(3):
            paste(img, up(STAR if i < n else STAR_EMPTY, 4), i * 40, 0)
        save("Stars", f"stars{n}", img)
    for p, col in (("p1", P1_COL), ("p2", P2_COL)):
        t = text(p.upper(), 2, WHITE, None)
        plate = up(rrect(t.width // 2 + 6, t.height // 2 + 5, col, K, cut=1), 2)
        paste(plate, t, (plate.width - t.width) // 2, (plate.height - t.height) // 2)
        save("Player Tag", p, plate)
    for n in range(6):
        bar = np.zeros((10, 54, 4), np.uint8)
        bar[:, :] = K
        bar[1:9, 1:53] = (50, 55, 80, 255)
        for i in range(5):
            if i < n:
                bar[2:8, 2 + i * 10:10 + i * 10] = (120, 220, 255, 255)
                bar[2, 2 + i * 10:10 + i * 10] = (200, 245, 255, 255)
        save("Vol Bar", f"vol{n}", up(Image.fromarray(bar, "RGBA"), 4))


def make_mode_panels():
    # story map, settings, shop
    img = panel_base(230, 150)
    W = img.width
    paste_c(img, text(T("STORY MODE", "MODE CERITA"), 4, GOLD, K, shadow=SHADOW), W / 2, 12)
    nodes = [(-170, 40), (-85, -40), (0, 40), (85, -40), (170, 40)]
    for (x1, y1), (x2, y2) in zip(nodes, nodes[1:]):
        for t in np.linspace(0, 1, 14):
            x = (x1 + (x2 - x1) * t + 230) * 2
            y = (168 - (y1 + (y2 - y1) * t)) * 2
            paste(img, up(rrect(3, 3, (230, 210, 150, 255), K, cut=0), 2), int(x) - 3, int(y) - 3)
    paste_c(img, fitw(text(T("Clean each place so Santa can bring presents!", "Bersihkan tiap tempat agar Sinterklas datang!"),
                           2, HINT, None), 880, "map hint"), W / 2, 560)
    save("Panel", "map", img, lang=True)
    GEO["map_nodes"] = nodes
    img = panel_base(230, 150)
    paste_c(img, text(T("SETTINGS", "PENGATURAN"), 4, GOLD, K, shadow=SHADOW), W / 2, 12)
    for (label, y) in [(T("MUSIC", "MUSIK"), 60), (T("SOUND FX", "EFEK SUARA"), 10), (T("LANGUAGE", "BAHASA"), -40)]:
        t = text(label, 3, WHITE, K)
        paste(img, t, 40, int((168 - y) * 2 - t.height / 2))
    paste_c(img, fitw(text(T("Every bin has its own symbol, so colour-blind", "Tiap tong punya simbol sendiri, jadi pemain"),
                           2, HINT, None), 880, "cb1"), W / 2, 470)
    paste_c(img, fitw(text(T("players can tell them apart too.", "buta warna juga bisa membedakannya."), 2, HINT, None),
                      880, "cb2"), W / 2, 494)
    symbols = Image.new("RGBA", (4 * 60, 60), (0, 0, 0, 0))
    for i, k in enumerate(BINS):
        paste(symbols, up(CANS[k], 2), i * 60 + 7, 2)
    paste_c(img, symbols, W / 2, 516)
    save("Panel", "settings", img, lang=True)
    img = panel_base(230, 150)
    paste_c(img, text(T("SHOP", "TOKO"), 4, GOLD, K, shadow=SHADOW), W / 2, 12)
    for label, y in [(T("BIN SKINS", "SKIN TONG"), 116), (T("SALJU HATS", "TOPI SALJU"), 38), (T("SPARKLES", "KILAUAN"), -40)]:
        paste(img, text(label, 2, GOLD, None), 60, int((168 - y) * 2) - 8)
    paste_c(img, fitw(text(T("Click to buy. Click something you own to use it.",
                             "Klik untuk beli. Klik barang milikmu untuk memakainya."), 2, HINT, None), 890, "shop hint"),
            W / 2, 60)
    save("Panel", "shop", img, lang=True)


SHOP = {
    "skin": [("classic", 0), ("snowy", 100), ("candy", 150), ("gold", 250)],
    "hat": [("none", 0), ("santa", 50), ("earmuffs", 60), ("antlers", 80), ("crown", 200)],
    "spark": [("gold", 0), ("green", 30), ("red", 40), ("snow", 80)],
}
SPARK_COLS = {"gold": [(255, 214, 80), (255, 255, 255)], "green": [(110, 230, 110), (200, 255, 200)],
              "red": [(240, 60, 70), (255, 220, 220)], "snow": [(150, 210, 255), (255, 255, 255)]}


def spark_star(cols, n):
    return grid(["..W..", "..W..", "WWYWW", "..W..", "..W.."] if n == 1 else [".Y.", "YWY", ".Y."],
                pal(W=cols[1], Y=cols[0]))


def make_shop_items():
    xs = {"skin": [-150, -82, -14, 54], "hat": [-150, -82, -14, 54, 122], "spark": [-150, -82, -14, 54]}
    ys = {"skin": 76, "hat": -2, "spark": -80}
    GEO["shop"] = {cat: [(x, ys[cat]) for x in xs[cat]] for cat in xs}
    GEO["skins_shop"] = [n for n, _p in SHOP["skin"]]
    GEO["hats_shop"] = [n for n, _p in SHOP["hat"]]
    GEO["sparks_shop"] = [n for n, _p in SHOP["spark"]]
    GEO["shop_prices"] = {cat: [p for _n, p in items] for cat, items in SHOP.items()}
    for cat, items in SHOP.items():
        for name, price in items:
            if cat == "skin":
                prev = up(skinned("recycle", name), 2)
            elif cat == "hat":
                prev = up(snowman("idle", name).crop((4, 0, 24, 20)), 3)
            else:
                prev = Image.new("RGBA", (48, 40), (0, 0, 0, 0))
                cols = SPARK_COLS[name]
                paste(prev, up(spark_star(cols, 1), 4), 0, 0)
                paste(prev, up(spark_star([cols[1], cols[0]] if name == "snow" else cols, 2), 4), 26, 18)
            for state in ("buy", "owned", "using"):
                fill = {"buy": (40, 50, 85, 255), "owned": (40, 70, 70, 255), "using": (40, 90, 50, 255)}[state]
                card = up(rrect(30, 30, fill, K, inner=GOLD if state == "using" else (88, 110, 175, 255), cut=2), 4)
                paste_c(card, prev, 60, 8 + (64 - prev.height) // 2)
                if state == "buy":
                    tag = text(str(price) if price else T("FREE", "GRATIS"), 2, GOLD, K)
                    if price:
                        coin = grid([".KKK.", "KYYYK", "KYWYK", "KYYYK", ".KKK."], pal(Y=(255, 210, 60), W=(255, 250, 200)))
                        row = Image.new("RGBA", (tag.width + 14 + 4, 20), (0, 0, 0, 0))
                        paste(row, up(coin, 3), 0, 2)
                        paste(row, tag, 18, 0)
                        tag = row
                else:
                    tag = text(T("OWNED", "PUNYA") if state == "owned" else T("USING", "DIPAKAI"), 2,
                               (150, 255, 150, 255) if state == "using" else WHITE, K)
                paste_c(card, fitw(tag, 116, "shop tag"), 60, 90)
                save("Shop Item", f"{cat}_{name}_{state}", card, lang=True)


QUIZ = [
    (("Shiny glitter wrapping paper goes to...", "Kertas kado glitter masuk ke..."),
     [("Recycling", "Daur ulang"), ("Reduce: use less", "Kurangi pakainya"), ("Compost", "Kompos")], 2),
    (("Which one is B3 waste?", "Mana yang limbah B3?"),
     [("Christmas card", "Kartu Natal"), ("Old fairy lights", "Lampu hias rusak"), ("Gift bag", "Tas kado")], 2),
    (("An orange peel can become...", "Kulit jeruk bisa menjadi..."),
     [("Plastic", "Plastik"), ("Glass", "Kaca"), ("Compost", "Kompos")], 3),
    (("Best way to REDUCE party waste?", "Cara MENGURANGI sampah pesta?"),
     [("Use plates you can wash", "Pakai piring yang dicuci"), ("Buy more paper plates", "Beli piring kertas"),
      ("Burn the plates", "Bakar piringnya")], 1),
    (("A gift box can be REUSED for...", "Kotak kado bisa DIPAKAI LAGI untuk..."),
     [("Fireworks", "Kembang api"), ("Next year's gifts", "Kado tahun depan"), ("The river", "Dibuang ke sungai")], 2),
    (("Scrunch test: paper that stays in a ball...", "Tes remas: kertas yang tetap menggumpal..."),
     [("Is B3 waste", "Limbah B3"), ("Can't be used", "Tidak berguna"), ("Can be recycled", "Bisa didaur ulang")], 3),
    (("Recycling cans saves about...", "Daur ulang kaleng menghemat sekitar..."),
     [("95% of the energy", "95% energi"), ("5% of the energy", "5% energi"), ("No energy", "Tidak hemat")], 1),
    (("Which one can you REUSE?", "Mana yang bisa DIPAKAI LAGI?"),
     [("Snow spray can", "Salju semprot"), ("Ribbon bow", "Pita kado"), ("Orange peel", "Kulit jeruk")], 2),
    (("Indonesia's biggest waste type (2022)?", "Sampah terbanyak di Indonesia (2022)?"),
     [("Metal", "Logam"), ("Glass", "Kaca"), ("Food scraps", "Sisa makanan")], 3),
    (("A real Christmas tree after Christmas?", "Pohon Natal asli setelah Natal?"),
     [("Chip it into mulch", "Dicacah jadi mulsa"), ("Throw it in a river", "Dibuang ke sungai"),
      ("Burn it", "Dibakar")], 1),
    (("US holiday trash goes up about...", "Sampah liburan di AS naik sekitar..."),
     [("5%", "5%"), ("25%", "25%"), ("90%", "90%")], 2),
    (("Before recycling wrapping paper, remove...", "Sebelum didaur ulang, lepaskan..."),
     [("Nothing", "Tidak ada"), ("The paper", "Kertasnya"), ("Tape and ribbons", "Selotip dan pita")], 3),
]


def make_quiz():
    for n, (q, answers, _c) in enumerate(QUIZ, start=1):
        img = up(rrect(200, 82, (24, 30, 58, 250), K, inner=GOLD, cut=2), 4)       # 800 x 328 -> 400 x 164 stage
        W = img.width
        paste_c(img, text(T("QUICK QUIZ!", "KUIS KILAT!"), 4, GOLD, K, shadow=SHADOW), W / 2, 14)
        paste_c(img, fitw(text(T(*q), 2, WHITE, None), 780, "quiz q"), W / 2, 62)
        paste_c(img, text(T("+50 if you're right (keys 1 / 2 / 3)", "+50 jika benar (tombol 1 / 2 / 3)"), 2, HINT, None),
                W / 2, 296)
        save("Quiz", f"q{n}", img, lang=True)
        for i, a in enumerate(answers, start=1):
            for hover in (False, True):
                b = button_img(120, 10, (60, 90, 160), hover)
                t = fitw(text(f"{i}. " + T(*a), 2, WHITE, None), 470, "quiz answer")
                paste(b, t, (b.width - t.width) // 2, (b.height - t.height) // 2 - 2)
                save("Answer", f"q{n}a{i}" + ("_hover" if hover else ""), b, lang=True)
    GEO["quiz_answers"] = [c for _q, _a, c in QUIZ]
    GEO["quiz_xy"] = (0, 30)
    GEO["answer_y"] = [53, 24, -5]


# ------------------------------------------------------- trash costumes
def tag_image(art, tag, plate_col):
    a = up(art, 4)
    t = text(tag, 2, WHITE, None)
    plate = up(rrect(t.width // 2 + 6, t.height // 2 + 5, plate_col, K, cut=1), 2)
    paste(plate, t, (plate.width - t.width) // 2, (plate.height - t.height) // 2)
    W = max(a.width, plate.width)
    img = Image.new("RGBA", (W, a.height + plate.height), (0, 0, 0, 0))
    paste(img, a, (W - a.width) // 2, 0)
    paste(img, plate, (W - plate.width) // 2, a.height - 4)
    return img, W // 2, a.height // 2


def make_trash_plain():
    for it in ITEMS:
        save("Trash", it["key"], up(it["art"], 4))
    for key, art in POWERS:
        save("Trash", key, up(art, 4))
    for n in range(1, 6):
        save("Trash", f"plus{10 * n}", text(f"+{10 * n}", 4, GOLD, K, shadow=(20, 30, 60, 255)))
    save("Trash", "minus10", text("-10", 4, (255, 110, 110, 255), K, shadow=(20, 30, 60, 255)))
    xmark = grid([
        "KKK.....KKK",
        "KRRK...KRRK",
        "KRRRK.KRRRK",
        ".KRRRKRRRK.",
        "..KRRRRRK..",
        "...KRRRK...",
        "..KRRRRRK..",
        ".KRRRKRRRK.",
        "KRRRK.KRRRK",
        "KRRK...KRRK",
        "KKK.....KKK",
    ], pal(R=(240, 60, 70)))
    save("Trash", "wrong", up(xmark, 4))


def make_trash_text():
    for it in ITEMS:
        plate = (150, 40, 20, 230) if it["bin"] == "b3" else (20, 24, 44, 220)
        img, cx, cy = tag_image(it["art"], T(it["ten"], it["tid"]), plate)
        save("Trash", it["key"] + " tag", img, cx, cy, lang=True)
    save("Trash", "miss", text(T("MISS!", "LUPUT!"), 3, (255, 110, 110, 255), K, shadow=(20, 30, 60, 255)), lang=True)
    save("Trash", "safe", text(T("SAFE! +5", "AMAN! +5"), 3, (140, 240, 140, 255), K, shadow=(20, 30, 60, 255)), lang=True)
    save("Trash", "block", text(T("BLOCKED!", "TERTAHAN!"), 3, (140, 220, 255, 255), K, shadow=(20, 30, 60, 255)),
         lang=True)


def make_tips():
    for it in ITEMS:
        key = it["bin"]
        col = BIN_COL[key]
        t1 = text(item_name(it).upper(), 3, WHITE, K)
        t2 = text(f"= {bin_name(key)}: {bin_motto(key)}", 2, shade(col, 1.3), K)
        W = max(t1.width, t2.width) + 64 + 52
        W = (W + 7) // 8 * 8
        img = up(rrect(W // 4, 26, (24, 30, 58, 235), K, inner=col, cut=2), 4)
        paste(img, up(it["art"], 4), 16, 20)
        paste(img, t1, 96, 22)
        paste(img, t2, 96, 60)
        save("Tip", "tip " + it["key"], fitw(img, 940, "tip"), lang=True)


def banner(name, words, col, back=(24, 30, 58, 225)):
    t = text(words, 4, col, K, shadow=SHADOW)
    w = (t.width + 48) // 4 + 1
    img = up(rrect(w, (t.height + 24) // 4 + 1, back, K, inner=rgba(col[:3], 255), cut=2), 4)
    paste(img, t, (img.width - t.width) // 2, (img.height - t.height) // 2)
    save("Banner", name, fitw(img, 950, name), lang=True)


def make_banners():
    for n, col in {2: (255, 230, 120, 255), 3: (255, 190, 80, 255), 4: (255, 140, 60, 255), 5: (255, 90, 90, 255)}.items():
        banner(f"combo{n}", T(f"COMBO x{n}!", f"KOMBO x{n}!"), col)
    banner("storm", T("! BLIZZARD !", "! BADAI SALJU !"), (170, 215, 255, 255), back=(30, 40, 80, 230))
    for d in (1, 2, 3, 4):
        banner(f"stormend{d}", T(f"BLIZZARD SURVIVED! +{50 * min(d, 3)}", f"BADAI SALJU LEWAT! +{50 * min(d, 3)}"),
               (140, 240, 140, 255))
    for lv in (1, 2, 3, 4):
        banner(f"beach{lv}", T(f"{25 * lv}% CLEAN! LIGHTS ON!", f"{25 * lv}% BERSIH! LAMPU NYALA!"), (120, 230, 90, 255))
    for name, words, col in [
        ("slow", ("SNOWFLAKE SLOW-MO!", "SALJU: GERAK LAMBAT!"), (120, 220, 255, 255)),
        ("magnet", ("CANDY MAGNET!", "MAGNET PERMEN!"), (255, 150, 160, 255)),
        ("heart", ("+1 HEART!", "+1 NYAWA!"), (255, 140, 160, 255)),
        ("heartfull", ("HEARTS FULL! +50", "NYAWA PENUH! +50"), (255, 140, 160, 255)),
        ("shield", ("STAR SHIELD!", "PERISAI BINTANG!"), (255, 225, 120, 255)),
        ("saved", ("THE STAR SAVED YOU!", "BINTANG MELINDUNGIMU!"), (255, 225, 120, 255)),
        ("bossdown", ("JUNK SLEIGH STOPPED!", "KERETA SAMPAH KALAH!"), (255, 214, 80, 255)),
        ("angry", ("THE SLEIGH IS ANGRY!", "KERETANYA MARAH!"), (255, 110, 90, 255)),
        ("santa", ("SANTA IS HERE!", "SINTERKLAS DATANG!"), (255, 120, 120, 255)),
        ("recovered", ("PRESENT RECOVERED!", "KADO DIREBUT KEMBALI!"), (150, 255, 150, 255)),
        ("nocoins", ("NOT ENOUGH COINS!", "KOIN TIDAK CUKUP!"), (255, 150, 120, 255)),
        ("bought", ("BOUGHT!", "DIBELI!"), (150, 255, 150, 255)),
        ("correct", ("CORRECT! +50", "BENAR! +50"), (150, 255, 150, 255)),
        ("wrongans", ("WRONG ANSWER!", "JAWABAN SALAH!"), (255, 130, 120, 255)),
        ("timeup", ("TIME UP!", "WAKTU HABIS!"), (255, 214, 80, 255)),
        ("pconly", ("2 PLAYERS: PC ONLY", "2 PEMAIN: HANYA PC"), (255, 150, 180, 255)),
        ("go", ("GO!", "MULAI!"), (150, 255, 150, 255)),
        ("tutdone", ("TUTORIAL DONE!", "TUTORIAL SELESAI!"), (150, 255, 150, 255)),
        ("cleanall", ("100% CLEAN! LEVEL CLEAR!", "100% BERSIH! BERHASIL!"), (150, 255, 150, 255)),
    ]:
        banner(name, T(*words), col)
    for lv, (key, en, id_, *_r) in enumerate(LEVELS, start=1):
        banner(f"level{lv}", (f"LEVEL {lv}: " + T(en, id_)) if lv < 5 else (T("BOSS: ", "BOS: ") + T(en, id_)),
               (255, 214, 80, 255))


# ------------------------------------------------------------- badges
BADGES = [
    (("FIRST CATCH", "PERTAMA KALI"), ("Sort 1 trash right", "Pilah 1 sampah benar"), (205, 127, 50),
     ["......K", ".....KK", "K...KK.", "KK.KK..", ".KKK...", "..K....", "......."]),
    (("100 CLUB", "KLUB 100"), ("Score 100 in a game", "Skor 100 di 1 game"), (205, 127, 50),
     ["...K...", "..KKK..", "KKKKKKK", ".KKKKK.", "..KKK..", ".KK.KK.", "K.....K"]),
    (("500 CLUB", "KLUB 500"), ("Score 500 in a game", "Skor 500 di 1 game"), (255, 205, 60),
     ["...K...", "..KKK..", "KKKKKKK", ".KKKKK.", "..KKK..", ".KK.KK.", "K.....K"]),
    (("COMBO KING", "RAJA KOMBO"), ("Get a 20 streak", "Dapat 20 kombo"), (255, 150, 60),
     ["K..K..K", "KK.K.KK", "KKKKKKK", "KKKKKKK", ".......", "KKKKKKK", "......."]),
    (("BLIZZARD BUDDY", "SAHABAT BADAI"), ("Survive a blizzard", "Lolos badai salju"), (150, 200, 240),
     ["K..K..K", ".K.K.K.", "..KKK..", "KKKKKKK", "..KKK..", ".K.K.K.", "K..K..K"]),
    (("POWER PLAYER", "JAGO POWER-UP"), ("Use all 4 power-ups", "Pakai 4 power-up"), (120, 220, 255),
     ["....KK.", "...KK..", "..KKKK.", "....KK.", "...KK..", "..KK...", ".K....."]),
    (("B3 HERO", "PAHLAWAN B3"), ("Dodge 10 B3 items", "Hindari 10 sampah B3"), (255, 120, 60),
     ["...K...", "...K...", "...K...", "...K...", ".......", "...K...", "......."]),
    (("LIGHTS ON", "LAMPU MENYALA"), ("Village 100% clean", "Desa 100% bersih"), (90, 210, 120),
     ["..KKK..", ".K...K.", ".K...K.", ".K...K.", "..KKK..", "..KKK..", "...K..."]),
    (("HARD SURVIVOR", "TAHAN BANTING"), ("Score 300 on Hard", "Skor 300 di Sulit"), (235, 70, 70),
     ["...K...", "..KK...", "..KKK..", ".KKKK..", ".KKKKK.", "KKKKKKK", ".KKKKK."]),
    (("COLLECTOR", "KOLEKTOR"), ("Find all 19 cards", "Temukan 19 kartu"), (200, 120, 230),
     [".......", "KKK.KKK", "K.KKK.K", "K.KKK.K", "K.KKK.K", "KKKKKKK", "......."]),
    (("STAR HUNTER", "PEMBURU BINTANG"), ("Get all 15 stars", "Dapat 15 bintang"), (255, 225, 90),
     ["...K...", "..KKK..", "KKKKKKK", ".KKKKK.", "..KKK..", ".KK.KK.", "K.....K"]),
    (("SLEIGH STOPPER", "PENGHENTI KERETA"), ("Stop the Junk Sleigh", "Kalahkan Kereta Sampah"), (180, 90, 90),
     ["KKKKKKK", "K.K.K.K", "KKKKKKK", ".KKKKK.", ".K.K.K.", ".......", "......."]),
    (("TEAMWORK", "KERJA SAMA"), ("Score 300 in co-op", "Skor 300 kerja sama"), (90, 170, 255),
     [".K...K.", "KKK.KKK", ".K...K.", "KKK.KKK", "KKK.KKK", "K.K.K.K", "......."]),
    (("QUIZ WHIZ", "JAGO KUIS"), ("5 quiz answers right", "Jawab 5 kuis benar"), (150, 230, 120),
     [".KKKK..", "K....K.", "....K..", "...K...", "...K...", ".......", "...K..."]),
    (("COMPOST CHAMP", "JUARA KOMPOS"), ("Compost 25 scraps", "Kompos 25 sisa makanan"), (245, 150, 40),
     ["....KKK", "..KKKKK", ".KKK.KK", ".KK.KKK", ".K.KKK.", "K.KK...", "K......"]),
]


def medal(col, emblem, locked=False):
    a = np.zeros((20, 18, 4), np.uint8)
    rib = (60, 110, 220, 255) if not locked else (80, 85, 100, 255)
    rib2 = (220, 60, 70, 255) if not locked else (70, 72, 88, 255)
    for y in range(0, 6):
        a[y, 4:8] = rib
        a[y, 10:14] = rib2
    fill = rgba(col) if not locked else (95, 98, 115, 255)
    for y in range(20):
        for x in range(18):
            if math.hypot(x - 8.5, y - 11.5) <= 7.8:
                a[y, x] = shade(fill, 1.2 - 0.4 * (y - 4) / 15)
    img = add_outline(Image.fromarray(a, "RGBA"), K)
    em = grid(emblem if not locked else ["..KKK..", ".K...K.", ".K...K.", "KKKKKKK", "KKK.KKK", "KKK.KKK", "KKKKKKK"],
              pal(K=(40, 30, 20)) if not locked else pal())
    img.alpha_composite(em, ((img.width - 7) // 2, 10))
    return img


def badge_xy(i):
    return (-206 if i < 8 else 24, 84 - 27 * (i % 8))


def make_badge_icons():
    for i, (_n, _d, col, em) in enumerate(BADGES, start=1):
        save("Badge Icon", f"badge{i}", up(medal(col, em), 2))
    save("Badge Icon", "badge_locked", up(medal((90, 90, 100), [], locked=True), 2))
    GEO["badge_icon_xy"] = [badge_xy(i) for i in range(len(BADGES))]


def make_badge_text():
    img = panel_base(230, 150)
    W = img.width
    paste_c(img, text(T("COLLECTION", "KOLEKSI"), 4, GOLD, K, shadow=SHADOW), W / 2, 12)
    for i, (name, desc, col, _em) in enumerate(BADGES):
        sx, sy = badge_xy(i)
        bx = int((sx + 16 + 230) * 2)
        by = int((168 - sy) * 2)
        paste(img, fitw(text(T(*name), 2, rgba(shade(rgba(col), 1.25)), None), 372, "badge name"), bx, by - 18)
        paste(img, fitw(text(T(*desc), 2, HINT, None), 372, "badge desc"), bx, by + 2)
    save("Panel", "badges", img, lang=True)
    for i, (name, _desc, col, em) in enumerate(BADGES, start=1):
        m = up(medal(col, em), 2)
        t1 = text(T("BADGE UNLOCKED!", "LENCANA BARU!"), 2, GOLD, None)
        t2 = text(T(*name), 3, WHITE, K)
        w = max(t1.width, t2.width) + m.width + 40
        img = up(rrect(w // 4 + 1, 22, (24, 30, 58, 240), K, inner=GOLD, cut=2), 4)
        paste(img, m, 14, (img.height - m.height) // 2)
        paste(img, t1, m.width + 26, 14)
        paste(img, t2, m.width + 24, 40)
        save("Badge Pop", f"pop{i}", fitw(img, 680, "badge pop"), lang=True)
    GEO["badges"] = len(BADGES)


# ------------------------------------------------------ trash-o-pedia
def card_xy(i):
    return (-186 + 62 * (i % 7), 52 - 64 * (i // 7))


def make_cards():
    for i, it in enumerate(ITEMS, start=1):
        bg = BIN_DARK[it["bin"]]
        for hover in (False, True):
            c = up(rrect(28, 28, bg if not hover else shade(bg, 1.25), K, inner=BIN_COL[it["bin"]], cut=2), 4)
            paste_c(c, up(it["art"], 5), 56, 16)
            save("Card", f"card{i}" + ("_hover" if hover else ""), c)
    for hover in (False, True):
        c = up(rrect(28, 28, (50, 55, 75, 255) if not hover else (75, 80, 105, 255), K, inner=(90, 95, 120, 255),
                     cut=2), 4)
        paste_c(c, text("?", 5, (150, 155, 175, 255), K), 56, 30)
        save("Card", "locked" + ("_hover" if hover else ""), c)
    GEO["card_xy"] = [card_xy(i) for i in range(len(ITEMS))]


def make_pedia_text():
    img = panel_base(230, 150)
    W = img.width
    paste_c(img, text(T("COLLECTION", "KOLEKSI"), 4, GOLD, K, shadow=SHADOW), W / 2, 12)
    paste_c(img, fitw(text(T("Catch trash to unlock cards. Click one to read it.",
                             "Tangkap sampah untuk buka kartu. Klik untuk baca."), 2, HINT, None), 880, "pedia hint"),
            W / 2, 572)
    save("Panel", "pedia", img, lang=True)
    for i, it in enumerate(ITEMS, start=1):
        col = BIN_COL[it["bin"]]
        img = up(rrect(200, 120, (24, 30, 58, 250), K, inner=col, cut=2), 4)
        frame = up(rrect(30, 30, BIN_DARK[it["bin"]], K, inner=col, cut=2), 4)
        paste_c(frame, up(it["art"], 6), 60, 12)
        paste(img, frame, 28, 28)
        paste(img, fitw(text(item_name(it).upper(), 4, WHITE, K, shadow=SHADOW), 620, "card name"), 168, 44)
        bl = bin_name(it["bin"]) if it["bin"] != "b3" else T("B3 WASTE - DON'T CATCH!", "SAMPAH B3 - JANGAN TANGKAP!")
        paste(img, text(("-> " if it["bin"] != "b3" else "") + bl, 3, shade(col, 1.3), K), 168, 104)
        lines(img, T(it["fen"], it["fid"]), 36, 196, step=30, maxw=740)
        paste_c(img, text(T("Click to close", "Klik untuk menutup"), 2, HINT, None), 400, 430)
        save("Card Info", f"info{i}", img, lang=True)


# --------------------------------------------------------- game over extras
FACTS = [
    (["Household trash in the US goes up about", "25% from Thanksgiving to New Year. (EPA)"],
     ["Sampah rumah tangga di AS naik sekitar", "25% dari Thanksgiving ke Tahun Baru."]),
    (["Scrunch it! Wrapping paper that stays in", "a ball can be recycled. Glitter can't."],
     ["Remas kertasnya! Jika tetap menggumpal,", "bisa didaur ulang. Glitter & foil tidak."]),
    (["Real Christmas trees can be chipped into", "mulch that helps gardens grow."],
     ["Pohon Natal asli bisa dicacah jadi", "mulsa untuk menyuburkan kebun."]),
    (["Old fairy lights are e-waste: take them", "to an e-waste drop-off, not the bin."],
     ["Lampu hias rusak = sampah elektronik.", "Bawa ke tempat khusus, bukan ke tong."]),
    (["Take off tape, ribbons and bows before", "you recycle wrapping paper."],
     ["Lepas selotip, pita, dan hiasan sebelum", "kertas kado didaur ulang."]),
    (["Recycling aluminum cans saves about 95%", "of the energy needed to make new aluminum."],
     ["Daur ulang kaleng aluminium menghemat", "sekitar 95% energi membuat aluminium baru."]),
    (["In 2022, about 42% of Indonesia's waste", "was food scraps and about 19% was plastic."],
     ["Tahun 2022, sekitar 42% sampah Indonesia", "adalah sisa makanan, dan 19% plastik."]),
    (["Batteries contain heavy metals like lead", "and cadmium. Keep them out of normal trash!"],
     ["Baterai mengandung logam berat seperti", "timbal dan kadmium. Jangan dibuang biasa!"]),
]


def make_facts():
    for i, (en, id_) in enumerate(FACTS, start=1):
        img = up(rrect(180, 22, (24, 30, 58, 240), K, inner=(120, 200, 255, 255), cut=2), 4)
        paste_c(img, text(T("DID YOU KNOW?", "TAHUKAH KAMU?"), 2, GOLD, None), 360, 10)
        lines(img, T(en, id_), 360, 34, step=22, maxw=700, center=True)
        save("Fact", f"fact{i}", img, lang=True)
    GEO["facts"] = len(FACTS)


def make_beach_badges():
    cols = [(160, 150, 130), (180, 190, 120), (150, 210, 110), (120, 225, 100), (90, 235, 120)]
    for lv in range(5):
        col = rgba(cols[lv])
        t = text(T(f"{25 * lv}% CLEAN", f"{25 * lv}% BERSIH"), 2, col, None)
        img = up(rrect((t.width + 64) // 4 + 1, 11, (20, 26, 50, 255), K, inner=col, cut=2), 4)
        wave = grid(["K.K.K", ".KKK.", "KKKKK", ".KKK.", "K.K.K"], pal())
        w2 = up(Image.fromarray(np.where(np.asarray(wave)[..., 3:] > 0, np.array(col, np.uint8),
                                         np.asarray(wave)).astype(np.uint8), "RGBA"), 2)
        paste(img, w2, 14, (img.height - w2.height) // 2)
        paste(img, t, 44, (img.height - t.height) // 2)
        save("Clean Badge", f"beach{lv}", img, lang=True)


# ------------------------------------------------------------- touch + keys
ARROW_PAD = grid([
    "....KK......",
    "...KWK......",
    "..KWWKKKKKK.",
    ".KWWWWWWWWWK",
    "KWWWWWWWWWWK",
    "KWWWWWWWWWWK",
    ".KWWWWWWWWWK",
    "..KWWKKKKKK.",
    "...KWK......",
    "....KK......",
], pal(W=(255, 255, 255)))
PAD_SIZES = {1: (24, 21), 2: (30, 26), 3: (38, 33)}


def make_touch_arrows():
    for size, (w, h) in PAD_SIZES.items():
        for pressed in (False, True):
            suffix = "_on" if pressed else ""
            fill = (90, 200, 255, 200) if pressed else (20, 26, 50, 150)
            b = rrect(w, h, fill, K, inner=(255, 255, 255, 110), cut=2)
            b.alpha_composite(ARROW_PAD, ((w - 12) // 2, (h - 10) // 2))
            save("Touch Controls", f"left{size}{suffix}", up(b, 4))
            save("Touch Controls", f"right{size}{suffix}", ImageOps.mirror(up(b, 4)))
    m = 6
    lx, rx, py, sx, sy = [], [], [], [], []
    for spot in (1, 2, 3):
        for size in (1, 2, 3):
            w, h = PAD_SIZES[size][0] * 2, PAD_SIZES[size][1] * 2
            y = -180 + m + h / 2
            if spot == 1:
                l, r = -240 + m + w / 2, 240 - m - w / 2
                s_x, s_y = r, y + h + 6
            elif spot == 2:
                l = -240 + m + w / 2
                r = l + w + 6
                s_x, s_y = 240 - m - w / 2, y
            else:
                r = 240 - m - w / 2
                l = r - w - 6
                s_x, s_y = -240 + m + w / 2, y
            lx.append(l); rx.append(r); py.append(y); sx.append(s_x); sy.append(s_y)
    GEO["pads"] = {"pad lx": lx, "pad rx": rx, "pad y": py, "pad sx": sx, "pad sy": sy}


def make_touch_swap():
    for size, (w, h) in PAD_SIZES.items():
        for pressed in (False, True):
            suffix = "_on" if pressed else ""
            tfill = (110, 230, 210, 220) if pressed else (30, 165, 150, 170)
            sb = up(rrect(w, h, tfill, K, inner=(255, 255, 255, 110), cut=2), 4)
            word = text(T("SWAP", "TUKAR"), 2, WHITE, None, shadow=(10, 60, 55, 255))
            icon = up(SWAP_ICON, 4)
            top = (sb.height - (icon.height + 6 + word.height)) // 2
            paste_c(sb, icon, sb.width / 2, top)
            paste_c(sb, word, sb.width / 2, top + icon.height + 6)
            save("Touch Controls", f"swap{size}{suffix}", sb, lang=True)


KEY_NAMES = list("abcdefghijklmnopqrstuvwxyz") + list("0123456789") + \
    ["space", "left arrow", "right arrow", "up arrow", "down arrow"]
DEFAULT_KEYS = ["left arrow", "a", "right arrow", "d", "space", "w", "1", "z", "2", "x", "3", "c", "p", "q"]
KEY_ACTIONS = [("MOVE LEFT", "GESER KIRI"), ("MOVE RIGHT", "GESER KANAN"), ("NEXT BIN", "TONG BERIKUT"),
               ("SWAP MINI 1", "TUKAR MINI 1"), ("SWAP MINI 2", "TUKAR MINI 2"), ("SWAP MINI 3", "TUKAR MINI 3"),
               ("PAUSE", "JEDA")]


def key_label_art(name, long):
    if name.endswith("arrow"):
        icon = arrow_icon(name)
        if not long:
            return icon
        w = {"left": T("LEFT", "KIRI"), "right": T("RIGHT", "KANAN"), "up": T("UP", "ATAS"),
             "down": T("DOWN", "BAWAH")}[name.split()[0]]
        word = text_art(w, K, None)
        img = Image.new("RGBA", (icon.width + 3 + word.width, 8), (0, 0, 0, 0))
        img.alpha_composite(icon, (0, 0))
        img.alpha_composite(word, (icon.width + 3, 0))
        return img
    if name == "space":
        return text_art(T("SPACE", "SPASI") if long else "SPC", K, None)
    return text_art(name.upper(), K, None)


def make_key_boxes():
    light, low = (232, 234, 242, 255), (175, 180, 196, 255)
    for name in KEY_NAMES + ["wait"]:
        lab = text_art(T("PRESS KEY", "TEKAN..."), K, None) if name == "wait" else key_label_art(name, True)
        fill = GOLD if name == "wait" else light
        for hover in (False, True):
            b = rrect(40, 10, fill, K, lo=shade(fill, 0.78) if name == "wait" else low, lo_rows=1, cut=1)
            b = add_outline(b, (255, 240, 140, 255), diag=False) if hover else ImageOps.expand(b, 1, (0, 0, 0, 0))
            b = up(b, 4)
            t = up(lab, 3 if lab.width * 3 <= 148 else 2)
            paste(b, t, (b.width - t.width) // 2, 4 + (36 - t.height) // 2)
            save("Key Box", f"key_{name}" + ("_hover" if hover else ""), b, lang=True)


def make_key_caps():
    light, low = (232, 234, 242, 255), (175, 180, 196, 255)
    for name in KEY_NAMES:
        lab = key_label_art(name, False)
        w = max(10, lab.width + 4)
        cap = rrect(w, 12, light, K, lo=low, lo_rows=1, cut=1)
        cap.alpha_composite(lab, ((w - lab.width) // 2, 2))
        save("Key Box", f"hud_{name}", up(cap, 2))


def make_controls_panels():
    for tab in ("pc", "mobile"):
        img = panel_base(230, 150)
        W = img.width
        paste_c(img, text(T("CONTROLS", "KONTROL"), 4, GOLD, K, shadow=SHADOW), W / 2, 12)
        if tab == "pc":
            for col_x, lab in ((540, T("KEY 1", "TOMBOL 1")), (740, T("KEY 2", "TOMBOL 2"))):
                paste_c(img, text(lab, 2, HINT, None), col_x, 152)
            for r, act in enumerate(KEY_ACTIONS):
                cy = 196 + r * 48
                paste(img, fitw(text(T(*act), 3, WHITE, K), 400, "action"), 36, cy - 15)
            paste_c(img, fitw(text(T("Click a box, then press a key. Same key? Boxes swap.",
                                     "Klik kotak, lalu tekan tombol. Sama? Ditukar."), 2, HINT, None), 890, "hint"),
                    W / 2, 512)
        else:
            for r in range(4):
                cy = 204 + r * 68
                paste(img, fitw(text(T(*MOBILE_OPTIONS[r + 1][0]), 3, WHITE, K), 400, "option"), 36, cy - 15)
            paste_c(img, text(T("Tap a button to change it.", "Ketuk tombol untuk mengganti."), 2, HINT, None),
                    W / 2, 468)
            paste_c(img, text(T("Used when you pick MOBILE before a game.", "Dipakai saat kamu memilih MOBILE."), 2,
                              HINT, None), W / 2, 490)
        save("Panel", f"controls_{tab}", img, lang=True)
    GEO["key_box_xy"] = [(40 if i % 2 == 0 else 140, 70 - 24 * (i // 2)) for i in range(14)]


# ------------------------------------------------------------- map nodes
def make_map_nodes(bgs):
    lock = grid(["..KKK..", ".K...K.", ".K...K.", "KKKKKKK", "KYYKYYK", "KYYKYYK", "KKKKKKK"], pal(Y=(255, 210, 60)))
    for lv, (key, en, id_, *_r) in enumerate(LEVELS, start=1):
        thumb = bgs[key].convert("RGB").resize((128, 96), Image.LANCZOS).convert("RGBA")
        gray = ImageOps.grayscale(thumb.convert("RGB")).convert("RGBA")
        if lv == 5:
            ship = up(boss_art("angry"), 1)
            for t in (thumb, gray):
                t.alpha_composite(ship, ((128 - ship.width) // 2, 20))
        for state in ("locked", 0, 1, 2, 3):
            img = up(rrect(42, 40, (28, 36, 68, 255), K, inner=GOLD if state == 3 else (88, 110, 175, 255), cut=2), 4)
            paste(img, gray if state == "locked" else thumb, 20, 12)
            if state == "locked":
                paste_c(img, up(lock, 4), 84, 40)
            name = T(*SHORT[key])
            t = fitw(text(name, 2, WHITE, None), 160, "node name")
            paste_c(img, t, 84, 114)
            if state != "locked":
                stars = Image.new("RGBA", (3 * 36, 28), (0, 0, 0, 0))
                for i in range(3):
                    paste(stars, up(STAR if i < state else STAR_EMPTY, 3), i * 36, 0)
                paste_c(img, stars, 84, 134)
            save("Map Node", f"node{lv}_{state}", img, lang=True)


# ------------------------------------------------------------- small sprites
SPARK_KEYS = ["gold", "green", "red", "snow"]


def make_misc():
    spk = ["....K......", "...KK......", "KKKWK......", "KWWWK......", "KWWWK......", "KKKWK......",
           "...KK......", "....K......"]
    on = [r[:6] + w for r, w in zip(spk, ["..K..", "...K.", ".K.K.", "..K.K", "..K.K", ".K.K.", "...K.", "..K.."])]
    off = [r[:6] + w for r, w in zip(spk, [".....", ".....", "K...K", ".K.K.", "..K..", ".K.K.", "K...K", "....."])]
    for name, rows in (("on", on), ("off", off)):
        g = np.asarray(grid([r.ljust(11, ".")[:11] for r in rows], pal(W=(255, 255, 255)))).copy()
        g[:, 7:][g[:, 7:, 3] > 0] = (240, 70, 70, 255) if name == "off" else (255, 255, 255, 255)
        bg = rrect(16, 14, (40, 52, 96, 255), K, inner=(88, 110, 175, 255), cut=2)
        bg.alpha_composite(Image.fromarray(g, "RGBA"), (3, 3))
        save("Music", name, up(bg, 4))
    globe = grid(["..KKKK..", ".KBGBBK.", "KBGGGBBK", "KBBGBBGK", "KBBBBGGK", "KGBBBBGK", ".KBBBBK.", "..KKKK.."],
                 pal(B=(80, 160, 240), G=(90, 200, 100)))
    for code in ("en", "id"):
        bg = rrect(26, 14, (40, 52, 96, 255), K, inner=(88, 110, 175, 255), cut=2)
        bg.alpha_composite(globe, (3, 3))
        b = up(bg, 4)
        paste(b, text(code.upper(), 3, WHITE, None), 52, 18)
        save("Lang", code, b)
    for state in ("pause", "play"):
        for hover in (False, True):
            fill = (60, 80, 140, 255) if not hover else (90, 115, 190, 255)
            b = rrect(17, 17, fill, K, inner=(140, 170, 230, 255), cut=2)
            g = grid(["KK.KK", "WK.WK", "WK.WK", "WK.WK", "WK.WK", "KK.KK"] if state == "pause" else
                     ["K....", "WK...", "WWK..", "WWWK.", "WWK..", "WK...", "K...."], pal(W=(255, 255, 255)))
            b.alpha_composite(g, ((17 - g.width) // 2, (17 - g.height) // 2))
            save("Pause Btn", state + ("_hover" if hover else ""), up(b, 4))
    for key, art in POWERS:
        if key == "heart":
            continue
        for n in ([None] if key == "shield" else range(1, 6)):
            img = Image.new("RGBA", (32, 44), (0, 0, 0, 0))
            paste(img, up(art, 2), 0, 0)
            if n is not None:
                bar = np.zeros((4, 16, 4), np.uint8)
                bar[:, :] = K
                bar[1:3, 1:1 + n * 3] = (255, 230, 120, 255)
                paste(img, up(Image.fromarray(bar, "RGBA"), 2), 0, 34)
            save("Status", key if n is None else f"{key}{n}", img, 16, 16)
    for name, col in (("shield", (120, 230, 255)), ("magnet", (255, 120, 210))):
        a = np.zeros((56, 50, 4), np.uint8)
        for y in range(56):
            for x in range(50):
                r = ((x - 24.5) / 24) ** 2 + ((y - 27.5) / 27) ** 2
                if 0.82 <= r <= 1.0:
                    if name == "magnet" and int(math.degrees(math.atan2(y - 27.5, x - 24.5)) // 20) % 2:
                        continue
                    a[y, x] = (*col, 220)
                elif r < 0.82 and name == "shield":
                    a[y, x] = (*col, 45)
        a[8:10, 12:14] = (255, 255, 255, 230)
        save("Aura", name, up(Image.fromarray(a, "RGBA"), 4), 100, 112)
    for key in SPARK_KEYS:
        cols = SPARK_COLS[key]
        save("Sparkle", f"{key}1", up(spark_star(cols, 1), 4))
        save("Sparkle", f"{key}2", up(spark_star([cols[1], cols[0]] if key == "snow" else cols, 2), 4))
    save("Flash", "red", Image.new("RGBA", (960, 720), (255, 40, 40, 110)), 480, 360)
    for f in (0, 1):
        a = np.zeros((720, 960, 4), np.uint8)
        a[:, :] = (30, 40, 80, 90)
        rng = np.random.default_rng(10 + f)
        for _ in range(220):
            x, y = int(rng.integers(0, 236)) * 4, int(rng.integers(0, 176)) * 4
            for k in range(5):
                xx, yy = x - k * 8, y + k * 4
                if 0 <= xx < 956 and 0 <= yy < 716:
                    a[yy:yy + 4, xx:xx + 4] = (235, 242, 255, 200 - k * 30)
        save("Storm", f"blizzard{f + 1}", Image.fromarray(a, "RGBA"), 480, 360)
    robin = {"R": (215, 70, 50), "B": (120, 85, 60), "b": (85, 60, 45), "Y": (250, 190, 60)}
    b1 = grid(["....KKK.....", "...KBBBK....", "..KBBBBKK...", ".KbBBBBBYK..", "KbBRRRRBK...", ".KRRRRRBK...",
               "..KRRRRK....", "...KKKK.....", "....K.K....."], pal(**robin))
    b2 = grid(["............", "....KKK.....", "...KBBBKK...", "..KbBBBBYK..", ".KbBRRRBK...", "KbbRRRRBK...",
               ".KKRRRRK....", "...KKKK.....", "....K.K....."], pal(**robin))
    birds = Image.open(os.path.join(NET, "refuzzle_winter_birds.png")).convert("RGBA")   # by Refuzzle (CC0)
    for name, col in (("bird1", 1), ("bird2", 0)):                  # cardinal, blue jay
        b = birds.crop((16 * col, 0, 16 * col + 16, 17))
        b = ImageOps.mirror(b.crop(b.getbbox()))                     # face right
        save("Bird", name, up(b, 2), b.width, b.height * 2)         # rotation centre at the feet
    bunny = grid(["........KK..", ".......KWK..", "..KKK.KWPK..", ".KWWWKWWWWK.", "KWWWWWWWKWK.", "KWWWWWWWWWPK",
                  ".KWWWWWWWWK.", "..KK.KK.KK.."], pal(W=(250, 250, 255), P=(255, 170, 190)))
    save("Bunny", "bunny", up(bunny, 4))
    flakes = [grid(["W"], pal(W=(255, 255, 255))),
              grid([".W.", "WWW", ".W."], pal(W=(240, 246, 255))),
              grid(["W.W.W", ".WWW.", "WWWWW", ".WWW.", "W.W.W"], pal(W=(235, 242, 255)))]
    for i, fl in enumerate(flakes, start=1):
        save("Snow", f"flake{i}", up(fl, 3))
    save("SFX", "blank", Image.new("RGBA", (2, 2), (0, 0, 0, 0)))


def main():
    bgs = make_level_art()
    make_dirt(bgs)
    make_map_nodes_bgs = bgs
    make_hearts()
    make_digits()
    make_trash_plain()
    make_touch_arrows()
    make_key_caps()
    make_badge_icons()
    make_cards()
    make_misc()
    make_lights()
    make_salju()
    make_boss()
    make_santa()
    make_family()
    make_snowball()
    make_bars()
    for lang, sfx in LANGS:
        CUR["lang"], CUR["sfx"] = lang, sfx
        make_bins()
        make_slots()
        make_hud()
        make_hud_labels()
        make_combo()
        make_buttons()
        make_title()
        make_howto()
        make_credits()
        make_results()
        make_paused()
        make_menu_bits()
        make_mode_panels()
        make_shop_items()
        make_quiz()
        make_trash_text()
        make_tips()
        make_banners()
        make_badge_text()
        make_pedia_text()
        make_facts()
        make_beach_badges()
        make_touch_swap()
        make_key_boxes()
        make_controls_panels()
        make_bubbles()
        make_story_panels()
        make_map_nodes(make_map_nodes_bgs)
    CUR["lang"], CUR["sfx"] = "en", ""
    GEO["items"] = [{"key": it["key"], "bin": it["bin"], "name": it["en"]} for it in ITEMS] + \
        [{"key": k, "bin": "power", "name": k} for k, _ in POWERS]
    GEO["n_normal"] = N_NORMAL
    GEO["key_names"] = KEY_NAMES
    GEO["default_keys"] = DEFAULT_KEYS
    GEO["bins"] = BINS
    GEO["skins"] = [s for s, _ in SKINS]
    GEO["hats"] = HATS
    GEO["sparks"] = SPARK_KEYS
    with open(os.path.join(OUT, "manifest.json"), "w") as f:
        json.dump({"costumes": manifest, "geo": GEO}, f, indent=1)
    print("costumes:", sum(len(v) for v in manifest.values()))


if __name__ == "__main__":
    main()


