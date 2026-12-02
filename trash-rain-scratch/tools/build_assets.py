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

news = grid([
    "................",
    "................",
    "..KKKKKKKKKKKK..",
    "..KPPPPPPPPPpK..",
    "..KPddddddddpK..",
    "..KPPPPPPPPPpK..",
    "..KPggPmmmmmpK..",
    "..KPggPPPPPPpK..",
    "..KPggPmmmmmpK..",
    "..KPPPPPPPPPpK..",
    "..KPmmmmPmmmpK..",
    "..KPPPPPPPPPpK..",
    "..KPmmmPmmmmpK..",
    "..KppppppppppK..",
    "..KKKKKKKKKKKK..",
    "................",
], pal(P=(240, 236, 224), p=(190, 184, 170), d=(40, 40, 50), g=(150, 150, 165), m=(120, 120, 132)))

carton = grid([
    "................",
    "......KKKK......",
    "......KWWK......",
    ".....KKKKKK.....",
    "....KWWWWWsK....",
    "...KWWWWWWWsK...",
    "...KKKKKKKKKK...",
    "...KBBBBBBBbK...",
    "...KBBBWBBBbK...",
    "...KBBWWWBBbK...",
    "...KBBWWWBBbK...",
    "...KBBBBBBBbK...",
    "...KWWWWWWWsK...",
    "...KWWWWWWWsK...",
    "...KKKKKKKKKK...",
    "................",
], pal(W=(248, 248, 240), s=(196, 200, 206), B=(64, 132, 224), b=(40, 90, 170)))

jar = grid([
    "................",
    "....KKKKKKKK....",
    "....KYYYYYYK....",
    "....KyyyyyyK....",
    "....KKKKKKKK....",
    "...KgggggggGK...",
    "..KgwggggggGGK..",
    "..KgwgggggggGK..",
    "..KgwgggggggGK..",
    "..KgggggggggGK..",
    "..KgwgggggggGK..",
    "..KgggggggggGK..",
    "..KgggggggggGK..",
    "...KGGGGGGGGK...",
    "....KKKKKKKK....",
    "................",
], pal(Y=(245, 185, 60), y=(200, 130, 35), g=(200, 238, 240), w=(255, 255, 255), G=(140, 200, 210)))

shirt = grid([
    "................",
    "................",
    "....KKK..KKK....",
    "..KKTTTKKTTTKK..",
    ".KTTTTTTTTTTTTK.",
    "KTTTTTTTTTTTTTTK",
    "KTTTKTTTTTTKTTTK",
    ".KKKKTTTTTTKKKK.",
    "....KTTTTTTK....",
    "....KTTpqTTK....",
    "....KTTqpTTK....",
    "....KTTTTTTK....",
    "....KTTTTTTK....",
    "....KttttttK....",
    "....KKKKKKKK....",
    "................",
], pal(T=(240, 138, 40), t=(190, 95, 25), p=(80, 160, 220), q=(50, 110, 180)))

box = grid([
    "................",
    "................",
    "..KKKKKKKKKKKK..",
    "..KoOOOttOOOoK..",
    "..KoOOOttOOOoK..",
    "..KKKKKttKKKKK..",
    "..KOOOOttOOOOK..",
    "..KOOOOttOOOOK..",
    "..KOOOOOOOOOOK..",
    "..KOkOkOOOOOOK..",
    "..KOkkkOOOOOOK..",
    "..KOOOOOOOOOOK..",
    "..KooooooooooK..",
    "..KKKKKKKKKKKK..",
    "................",
    "................",
], pal(O=(205, 145, 80), o=(160, 105, 50), t=(235, 205, 145), k=(110, 70, 35)))


def make_tire():
    a = np.zeros((16, 16, 4), np.uint8)
    c = 7.5
    for y in range(16):
        for x in range(16):
            r = math.hypot(x - c, y - c)
            ang = math.atan2(y - c, x - c)
            if 3.4 <= r <= 7.4:
                if r < 4.4:
                    a[y, x] = (150, 150, 165, 255)          # rim
                elif r > 5.9:
                    a[y, x] = (75, 75, 88, 255) if int((ang + math.pi) / (2 * math.pi) * 14) % 2 else (52, 52, 62, 255)
                else:
                    a[y, x] = (62, 62, 74, 255)
    img = Image.fromarray(a, "RGBA")
    # outline inside the shape
    m = mask_of(img)
    edge = m & ~(~dilate(~m, diag=False))
    arr = np.asarray(img).copy()
    arr[edge] = K
    arr[5, 5] = (210, 210, 220, 255)  # little shine on the rim
    return Image.fromarray(arr, "RGBA")


tire = make_tire()


def make_straw():
    a = np.zeros((16, 16, 4), np.uint8)
    pts = [(4.0, 14.0), (9.5, 5.0), (13.0, 2.5)]
    fill = np.zeros((16, 16), bool)
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        for t in np.linspace(0, 1, 80):
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            for yy in range(16):
                for xx in range(16):
                    if math.hypot(xx - x, yy - y) <= 0.95:
                        fill[yy, xx] = True
    for yy in range(16):
        for xx in range(16):
            if fill[yy, xx]:
                a[yy, xx] = (235, 60, 70, 255) if ((xx + yy) // 2) % 2 else (255, 255, 255, 255)
    img = Image.fromarray(a, "RGBA")
    ring = dilate(fill) & ~fill
    arr = np.asarray(img).copy()
    arr[ring] = K
    return Image.fromarray(arr, "RGBA")


straw = make_straw()

bag = grid([
    "................",
    "...KKK....KKK...",
    "..KwwwK..KwwwK..",
    "..KwKwK..KwKwK..",
    "..KwKwK..KwKwK..",
    ".KwwKwwKKwwKwwK.",
    ".KwwwwwwwwwwwsK.",
    "KwwwwwwwwwwwwwsK",
    "KwwwwwwwwwwwwwsK",
    "KwwsswwwwwwwwwsK",
    "KwwwwwwwwwsswwsK",
    "KswwwwwwwwwwwwsK",
    "KsswwwwwwwwwwssK",
    ".KssssssssssssK.",
    "..KKKKKKKKKKKK..",
    "................",
], pal(w=(246, 248, 252), s=(196, 204, 216)))

cup = grid([
    "................",
    "................",
    "..KKKKKKKKKKKK..",
    "..KWWWWWWWWWsK..",
    "..KKKKKKKKKKKK..",
    "...KWWWdWWWsK...",
    "...KWdWWWWWsK...",
    "...KWWWWdWWsK...",
    "....KWWWWWsK....",
    "....KWdWWWsK....",
    "....KWWWdWsK....",
    "....KWWWWWsK....",
    ".....KWdWsK.....",
    ".....KKKKKK.....",
    "................",
    "................",
], pal(W=(252, 252, 248), d=(212, 212, 206), s=(188, 190, 196)))

fork = grid([
    "................",
    ".....K.K.K.K....",
    "....KWKWKWKWK...",
    "....KWKWKWKWK...",
    "....KWKWKWKWK...",
    "....KWWWWWWWK...",
    ".....KWWWWsK....",
    "......KWWsK.....",
    ".......KWK......",
    ".......KWK......",
    ".......KWK......",
    "......KWWsK.....",
    "......KWWsK.....",
    "......KWWsK.....",
    ".......KKK......",
    "................",
], pal(W=(250, 250, 250), s=(200, 200, 210)))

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

spray = grid([
    "................",
    ".......KKK......",
    "......KKwK......",
    ".....KKKKKK.....",
    ".....KqqqqK.....",
    "....KKKKKKKK....",
    "....KssssssK....",
    "....KRRRRRrK....",
    "....KRWWWRrK....",
    "....KRRRRRrK....",
    "....KRWWWRrK....",
    "....KRRRRRrK....",
    "....KRRRRRrK....",
    "....KssssssK....",
    "....KKKKKKKK....",
    "................",
], pal(w=(220, 220, 220), q=(230, 70, 70), s=(200, 205, 215), R=(60, 150, 200), r=(35, 100, 150), W=(255, 255, 255)))

lamp = grid([
    "....KKKKKKK.....",
    "...KwWWWWWwK....",
    "...KKKKKKKKK....",
    "...KwWWWWWwK....",
    "...KKKKKKKKK....",
    "...KwWWWWWwK....",
    "...KKKKKKKKK....",
    "....KwWWWwK.....",
    ".....KKKKK......",
    "....KbbbbbK.....",
    "....KbbbbbK.....",
    ".....KgggK......",
    ".....KGGGK......",
    ".....KgggK......",
    "......KKK.......",
    "................",
], pal(W=(250, 250, 240), w=(205, 220, 225), b=(225, 225, 215), g=(190, 190, 200), G=(140, 140, 155)))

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


battery, spray, lamp = with_warning(battery), with_warning(spray), with_warning(lamp)

# ---------------------------------------------------------- food scraps (COMPOST)
banana = grid([
    "................",
    ".......KK.......",
    "......KbK.......",
    "......KYK.......",
    ".....KYYYK......",
    "....KYYYYYK.....",
    "...KYyYYYyYK....",
    "..KYYKyYyKYYK...",
    ".KYYK.KyyK.KYK..",
    ".KYK..KyyK..KYK.",
    "KYK...KyyK...KK.",
    "KK....KyyK......",
    "......KyyK......",
    "......KwwK......",
    ".......KK.......",
    "................",
], pal(b=(90, 60, 30), Y=(250, 215, 60), y=(250, 240, 190), w=(240, 235, 210)))
apple = grid([
    "................",
    ".......KK.......",
    "........KK......",
    "......KKKKK.....",
    ".....KRRRrRK....",
    "....KRRRRRRrK...",
    ".....KWWWWWK....",
    "......KWsWK.....",
    "......KWWWK.....",
    "......KWsWK.....",
    ".....KWWWWWK....",
    "....KRRRRRRrK...",
    ".....KRRRRrK....",
    "......KKKKK.....",
    "................",
    "................",
], pal(R=(220, 50, 55), r=(160, 30, 40), W=(250, 240, 200), s=(120, 70, 40)))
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
leaves = grid([
    "................",
    ".........KKK....",
    "........KOOOK...",
    ".......KOOoOK...",
    "......KOOoOOK...",
    "..KK..KOoOOK....",
    ".KBBK.KOoOK.....",
    "KBBbBKKOOK......",
    "KBBBbBKKK.......",
    "KBBBBbBK........",
    ".KBBBBbK........",
    "..KBBBBK........",
    "...KKKbK........",
    "......KbK.......",
    ".......K........",
    "................",
], pal(O=(230, 130, 40), o=(160, 80, 25), B=(175, 120, 55), b=(110, 70, 30)))


# ---------------------------------------------------------- power-ups (bubbles)
def orb(fill, icon_rows, icon_pal):
    a = np.zeros((16, 16, 4), np.uint8)
    c = 7.5
    for y in range(16):
        for x in range(16):
            if math.hypot(x - c, y - c) <= 7.6:
                a[y, x] = shade(rgba(fill), 1.25 - 0.45 * (y / 15))
    m = a[..., 3] > 0
    edge = m & ~(~dilate(~m, diag=False))
    a[edge] = K
    a[3, 4] = a[3, 5] = a[4, 3] = (255, 255, 255, 255)
    img = Image.fromarray(a, "RGBA")
    icon = add_outline(grid(icon_rows, icon_pal), K, diag=False)
    img.alpha_composite(icon, ((16 - icon.width) // 2, (16 - icon.height) // 2 + 1))
    return img


slow_orb = orb((120, 220, 255), ["YYYYY", ".YYY.", "..Y..", ".YYY.", "YYYYY"], pal(Y=(255, 210, 60)))
magnet_orb = orb((255, 150, 210), ["GG.GG", "RR.RR", "RR.RR", "RRRRR", ".RRR."], pal(G=(220, 225, 235), R=(230, 50, 60)))
heart_orb = orb((255, 170, 180), ["RR.RR", "RRRRR", "RRRRR", ".RRR.", "..R.."], pal(R=(235, 40, 70)))
shield_orb = orb((150, 255, 180), ["BBBBB", "BWBBB", "BBBBB", ".BBB.", "..B.."], pal(B=(60, 120, 230), W=(220, 240, 255)))


# ---------------------------------------------------------- the item table
ITEMS = [
    dict(key="soda", en="Soda Can", id="Kaleng Soda", ten="SODA CAN", tid="KALENG", bin="recycle", art=soda,
         fen=["Aluminum cans can be recycled again and", "again. That saves about 95% of the energy",
              "needed to make new aluminum."],
         fid=["Kaleng aluminium bisa didaur ulang terus-", "menerus. Hemat sekitar 95% energi dibanding",
              "membuat aluminium baru."]),
    dict(key="bottle", en="Plastic Bottle", id="Botol Plastik", ten="BOTTLE", tid="BOTOL", bin="recycle", art=bottle,
         fen=["Empty it, rinse it, then recycle it.", "Recycled bottles can become new bottles",
              "or even fabric for clothes!"],
         fid=["Kosongkan, bilas, lalu daur ulang.", "Botol daur ulang bisa jadi botol baru",
              "atau bahan kain untuk baju!"]),
    dict(key="news", en="Newspaper", id="Koran", ten="NEWSPAPER", tid="KORAN", bin="recycle", art=news,
         fen=["Old paper can be recycled into new paper,", "so fewer trees need to be cut down."],
         fid=["Kertas bekas bisa didaur ulang jadi kertas", "baru, jadi lebih sedikit pohon ditebang."]),
    dict(key="carton", en="Milk Carton", id="Kotak Susu", ten="CARTON", tid="KOTAK SUSU", bin="recycle", art=carton,
         fen=["Milk cartons are paper with thin layers", "of plastic (and sometimes foil).",
              "Flatten it before you recycle it."],
         fid=["Kotak susu terbuat dari kertas dengan", "lapisan tipis plastik (kadang foil).",
              "Pipihkan sebelum didaur ulang."]),
    dict(key="jar", en="Glass Jar", id="Toples Kaca", ten="GLASS JAR", tid="TOPLES", bin="reuse", art=jar,
         fen=["Wash it and use it again to store", "snacks, spices, pens or buttons."],
         fid=["Cuci dan pakai lagi untuk tempat", "camilan, bumbu, pulpen, atau kancing."]),
    dict(key="shirt", en="Old T-Shirt", id="Kaos Bekas", ten="OLD SHIRT", tid="KAOS BEKAS", bin="reuse", art=shirt,
         fen=["Give clothes you don't wear to someone", "who needs them, or cut old shirts into",
              "cleaning rags."],
         fid=["Berikan baju yang tidak dipakai ke orang", "yang membutuhkan, atau jadikan kain lap",
              "untuk bersih-bersih."]),
    dict(key="box", en="Cardboard Box", id="Kardus", ten="BOX", tid="KARDUS", bin="reuse", art=box,
         fen=["Use boxes again for storage, moving", "house, or fun crafts."],
         fid=["Pakai kardus lagi untuk menyimpan barang,", "pindahan rumah, atau prakarya."]),
    dict(key="tire", en="Old Tire", id="Ban Bekas", ten="OLD TIRE", tid="BAN BEKAS", bin="reuse", art=tire,
         fen=["Old tires can become flower pots,", "swings or garden chairs."],
         fid=["Ban bekas bisa jadi pot bunga,", "ayunan, atau kursi taman."]),
    dict(key="straw", en="Plastic Straw", id="Sedotan Plastik", ten="STRAW", tid="SEDOTAN", bin="reduce", art=straw,
         fen=["Most drinks don't need a straw. Say no,", "or use a metal or bamboo straw you",
              "can wash."],
         fid=["Kebanyakan minuman tidak perlu sedotan.", "Tolak, atau pakai sedotan stainless atau",
              "bambu yang bisa dicuci."]),
    dict(key="bag", en="Plastic Bag", id="Kantong Plastik", ten="PLASTIC BAG", tid="KRESEK", bin="reduce", art=bag,
         fen=["Bring your own cloth bag when you", "go shopping."],
         fid=["Bawa tas kain sendiri saat", "berbelanja."]),
    dict(key="cup", en="Foam Cup", id="Gelas Styrofoam", ten="FOAM CUP", tid="STYROFOAM", bin="reduce", art=cup,
         fen=["Foam cups are hard to recycle.", "Bring your own cup or bottle instead."],
         fid=["Gelas styrofoam sulit didaur ulang.", "Lebih baik bawa gelas atau botol sendiri."]),
    dict(key="fork", en="Plastic Fork", id="Garpu Plastik", ten="FORK", tid="GARPU", bin="reduce", art=fork,
         fen=["Use spoons and forks you can wash", "instead of throwaway plastic ones."],
         fid=["Pakai sendok dan garpu yang bisa dicuci,", "bukan yang plastik sekali pakai."]),
    dict(key="banana", en="Banana Peel", id="Kulit Pisang", ten="BANANA PEEL", tid="SISA PISANG", bin="compost",
         art=banana,
         fen=["Banana peels rot quickly and turn into", "compost - food for plants!"],
         fid=["Kulit pisang cepat membusuk dan jadi", "kompos - makanan untuk tanaman!"]),
    dict(key="apple", en="Apple Core", id="Sisa Apel", ten="APPLE CORE", tid="SISA APEL", bin="compost", art=apple,
         fen=["Fruit scraps belong in the compost,", "not in the normal trash."],
         fid=["Sisa buah masuk ke kompos,", "bukan ke sampah biasa."]),
    dict(key="rice", en="Leftover Rice", id="Sisa Nasi", ten="RICE", tid="SISA NASI", bin="compost", art=rice,
         fen=["Take only what you can eat - that's", "REDUCE! Leftovers can still become",
              "compost."],
         fid=["Ambil makanan secukupnya - itu namanya", "MENGURANGI! Sisanya masih bisa jadi",
              "kompos."]),
    dict(key="leaves", en="Dry Leaves", id="Daun Kering", ten="DRY LEAVES", tid="DAUN KERING", bin="compost",
         art=leaves,
         fen=["Dry leaves are great for compost.", "Don't burn them - the smoke makes the",
              "air dirty."],
         fid=["Daun kering bagus untuk kompos.", "Jangan dibakar - asapnya mengotori",
              "udara."]),
    dict(key="battery", en="Battery", id="Baterai", ten="BATTERY", tid="BATERAI", bin="b3", art=battery,
         fen=["Batteries have harmful metals like lead", "and cadmium. Take them to a battery /",
              "B3 drop-off point, not the normal trash."],
         fid=["Baterai mengandung logam berbahaya seperti", "timbal dan kadmium. Bawa ke tempat",
              "pengumpulan limbah B3."]),
    dict(key="spray", en="Spray Can", id="Kaleng Semprot", ten="SPRAY CAN", tid="SEMPROT", bin="b3", art=spray,
         fen=["Spray cans are under pressure.", "Never burn them or poke holes in them -",
              "they can explode!"],
         fid=["Kaleng semprot bertekanan tinggi.", "Jangan dibakar atau dilubangi -",
              "bisa meledak!"]),
    dict(key="lamp", en="Neon Lamp", id="Lampu Neon", ten="NEON LAMP", tid="LAMPU NEON", bin="b3", art=lamp,
         fen=["Neon (fluorescent) lamps contain mercury.", "Don't break them. Take them to a",
              "B3 drop-off point."],
         fid=["Lampu neon mengandung merkuri.", "Jangan dipecahkan. Bawa ke tempat",
              "pengumpulan limbah B3."]),
]
POWERS = [("slow", slow_orb), ("magnet", magnet_orb), ("heart", heart_orb), ("shield", shield_orb)]
BINS = ["recycle", "reuse", "reduce", "compost"]
N_NORMAL = 16                       # kinds 1-16 normal trash, 17-19 B3, 20-23 power-ups
SKINS = [("classic", ""), ("gold", " gold"), ("rainbow", " rainbow"), ("bamboo", " bamboo")]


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
    """Same can, different lid: gold, rainbow or bamboo. The body colour (= bin type) never changes."""
    a = np.asarray(CANS[key]).copy()
    if skin == "classic":
        return Image.fromarray(a, "RGBA")
    rainbow = [(235, 70, 70), (245, 150, 40), (250, 215, 60), (80, 190, 80), (70, 150, 230), (150, 90, 210)]
    for y in range(1, 8):
        for x in range(23):
            px = a[y, x]
            if px[3] == 0 or tuple(px) == K:
                continue
            lum = px[:3].astype(float).mean() / 255
            if skin == "gold":
                col = shade((255, 200, 50, 255), 0.75 + 0.6 * lum)
            elif skin == "rainbow":
                col = shade(rgba(rainbow[(x // 4) % 6]), 0.8 + 0.4 * lum)
            else:
                col = (205, 170, 95, 255) if (x % 5) else (120, 150, 60, 255)
                if y in (3, 6):
                    col = (150, 115, 55, 255)
            a[y, x] = col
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
    # key, English, Indonesian, bands for the dirt overlay: (top, bottom, smog colour, strength)
    ("Beach", "BEACH", "PANTAI", [(0, 372, (150, 140, 118), 0.55), (372, 462, (92, 104, 72), 0.55),
                                  (462, 720, (150, 136, 86), 0.42)], (470, 690), (386, 446)),
    ("River", "RIVER", "SUNGAI", [(0, 330, (150, 140, 118), 0.55), (330, 440, (150, 136, 86), 0.42),
                                  (440, 544, (92, 104, 72), 0.6), (544, 720, (150, 136, 86), 0.42)],
     (552, 690), (446, 530)),
    ("Park", "CITY PARK", "TAMAN KOTA", [(0, 300, (150, 140, 118), 0.6), (300, 416, (120, 115, 105), 0.5),
                                         (416, 720, (150, 136, 86), 0.42)], (440, 690), None),
    ("Forest", "FOREST", "HUTAN", [(0, 260, (150, 140, 118), 0.55), (260, 460, (130, 115, 70), 0.45),
                                   (460, 720, (150, 136, 86), 0.42)], (476, 690), None),
    ("Harbor", "HARBOR", "PELABUHAN", [(0, 368, (130, 110, 90), 0.65), (368, 560, (80, 90, 60), 0.65),
                                       (560, 720, (140, 120, 90), 0.5)], (580, 690), (380, 540)),
]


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


def art_canvas():
    return np.zeros((180, 240, 4), np.uint8)


def put(a, x, y, col):
    if 0 <= x < a.shape[1] and 0 <= y < a.shape[0]:
        a[int(y), int(x)] = col


def fill_below(a, top_fn, bottom, col, dither_col=None):
    for x in range(a.shape[1]):
        t = int(top_fn(x))
        for y in range(max(t, 0), bottom):
            a[y, x] = col
        if dither_col is not None and 0 <= t < a.shape[0]:
            if x % 2 == 0:
                a[t, x] = dither_col


def round_tree(a, cx, base, r, leaf=(70, 160, 70, 255), dark=(45, 120, 50, 255)):
    for y in range(base - 4, base + 1):
        put(a, cx, y, (110, 75, 40, 255))
        put(a, cx + 1, y, (90, 60, 35, 255))
    cy = base - 4 - r
    for y in range(cy - r, cy + r + 1):
        for x in range(cx - r, cx + r + 2):
            d = math.hypot(x - cx, y - cy)
            if d <= r:
                put(a, x, y, dark if (x - cx) + (y - cy) > r * 0.4 else leaf)
            elif d <= r + 1:
                put(a, x, y, K)


def pine(a, cx, base, h, col, dark):
    for y in range(base - h, base + 1):
        half = int((y - (base - h)) * 0.42) + 1
        for x in range(cx - half, cx + half + 1):
            put(a, x, y, dark if x > cx else col)
    for y in range(base, base + 3):
        put(a, cx, y, (100, 70, 40, 255))


def make_level_art():
    beach = clean_beach()
    bgs = {"Beach": beach}
    rng = np.random.default_rng(5)
    sky = beach.copy()
    # ---- River
    a = art_canvas()
    fill_below(a, lambda x: 80 + 5 * math.sin(x / 9) + 3 * math.sin(x / 4.0), 112, (130, 195, 150, 255), (160, 215, 175, 255))
    fill_below(a, lambda x: 90 + 5 * math.sin(x / 7 + 1) + 2 * math.sin(x / 3.0), 112, (85, 165, 95, 255), (110, 190, 115, 255))
    for x in range(4, 240, 23):
        round_tree(a, x + int(rng.integers(0, 8)), 104 + int(rng.integers(0, 4)), 4)
    a[110:137, :] = (70, 140, 220, 255)
    a[110, :] = (215, 195, 135, 255)
    a[111, :] = (180, 160, 110, 255)
    a[136, :] = (215, 195, 135, 255)
    for i in range(70):
        x, y = int(rng.integers(0, 236)), int(rng.integers(113, 134))
        a[y, x:x + int(rng.integers(3, 8))] = (130, 190, 240, 255) if i % 4 else (235, 245, 255, 255)
    a[137:180, :] = (120, 200, 90, 255)
    a[150:180, :] = (95, 175, 75, 255)
    for i in range(90):
        x, y = int(rng.integers(0, 239)), int(rng.integers(138, 178))
        put(a, x, y, (80, 150, 60, 255))
        put(a, x, y - 1, (140, 215, 110, 255))
    for x in range(6, 240, 17):
        for k in range(int(rng.integers(5, 9))):
            put(a, x, 136 - k, (50, 120, 50, 255))
        put(a, x, 136 - 9, (130, 85, 45, 255))
    img = sky.copy()
    img.alpha_composite(up(Image.fromarray(a, "RGBA"), 4))
    bgs["River"] = img
    # ---- City park
    a = art_canvas()
    x = 0
    while x < 240:
        w, h = int(rng.integers(10, 22)), int(rng.integers(18, 48))
        w = min(w, 240 - x)
        if w < 5:
            break
        col = [(120, 140, 170, 255), (140, 155, 185, 255), (100, 120, 150, 255), (150, 135, 165, 255)][int(rng.integers(0, 4))]
        a[104 - h:104, x:x + w] = col
        a[104 - h, x:x + w] = K
        a[104 - h:104, x] = K
        for wy in range(104 - h + 3, 101, 4):
            for wx in range(x + 2, x + w - 2, 3):
                a[wy:wy + 2, wx] = (250, 240, 170, 255) if rng.random() < 0.5 else (190, 215, 240, 255)
        if rng.random() < 0.3:
            a[104 - h - 5:104 - h, x + w // 2] = K
        x += w + int(rng.integers(0, 3))
    a[104:180, :] = (110, 195, 85, 255)
    a[104:107, :] = (90, 170, 70, 255)
    for x in range(240):
        y = int(150 - x * 0.12 + 4 * math.sin(x / 20))
        a[y:y + 7, x] = (225, 205, 150, 255)
        a[y, x] = (200, 180, 125, 255)
    for cx in [12, 45, 80, 160, 196, 228]:
        round_tree(a, cx, 118 + int(rng.integers(0, 6)), int(rng.integers(6, 9)))
    a[142:145, 110:126] = (150, 100, 55, 255)
    a[145:150, 111] = a[145:150, 124] = (90, 60, 35, 255)
    a[137:140, 110:126] = (150, 100, 55, 255)
    for i in range(40):
        put(a, int(rng.integers(0, 239)), int(rng.integers(120, 178)),
            [(250, 120, 160, 255), (255, 230, 90, 255), (255, 255, 255, 255)][i % 3])
    img = sky.copy()
    img.alpha_composite(up(Image.fromarray(a, "RGBA"), 4))
    bgs["Park"] = img
    # ---- Forest
    a = art_canvas()
    for x in range(-6, 246, 9):
        pine(a, x + int(rng.integers(0, 5)), 100, int(rng.integers(26, 40)), (45, 100, 90, 255), (35, 80, 72, 255))
    for x in range(-4, 246, 13):
        pine(a, x + int(rng.integers(0, 6)), 116, int(rng.integers(34, 52)), (55, 140, 75, 255), (40, 110, 60, 255))
    a[116:180, :] = (95, 150, 60, 255)
    for i in range(30):
        x, y = int(rng.integers(0, 230)), int(rng.integers(122, 176))
        a[y:y + 3, x:x + int(rng.integers(6, 14))] = (130, 95, 55, 255)
    for i in range(60):
        x, y = int(rng.integers(0, 239)), int(rng.integers(118, 178))
        put(a, x, y, (70, 125, 45, 255))
        put(a, x, y - 1, (130, 185, 80, 255))
    for cx in [20, 70, 130, 175, 215]:
        y = 130 + int(rng.integers(0, 30))
        a[y - 3:y, cx - 2:cx + 3] = (220, 50, 50, 255)
        put(a, cx - 1, y - 2, (255, 255, 255, 255))
        put(a, cx + 1, y - 3, (255, 255, 255, 255))
        a[y:y + 3, cx] = (240, 230, 210, 255)
    img = sky.copy()
    img.alpha_composite(up(Image.fromarray(a, "RGBA"), 4))
    bgs["Forest"] = img
    # ---- Harbor
    a = art_canvas()
    for cx in [30, 150, 205]:
        a[62:92, cx:cx + 2] = (150, 155, 165, 255)
        a[62:64, cx - 10:cx + 14] = (150, 155, 165, 255)
        a[64:74, cx + 12] = (90, 95, 110, 255)
    a[92:140, :] = (60, 110, 190, 255)
    for i in range(80):
        x, y = int(rng.integers(0, 236)), int(rng.integers(94, 138))
        a[y, x:x + int(rng.integers(3, 7))] = (110, 160, 225, 255) if i % 5 else (220, 235, 255, 255)
    a[140:180, :] = (150, 110, 70, 255)
    for y in range(140, 180, 6):
        a[y, :] = (110, 80, 50, 255)
    for x in range(0, 240, 30):
        a[140:180, x] = (110, 80, 50, 255)
    for cx, col in [(40, (230, 130, 50, 255)), (58, (60, 130, 210, 255)), (190, (200, 70, 60, 255))]:
        a[150:162, cx:cx + 14] = col
        a[150, cx:cx + 14] = K
        a[150:162, cx] = K
        a[161, cx:cx + 14] = K
        a[150:162, cx + 13] = K
        a[155, cx:cx + 14] = shade(col, 0.7)
    for cx in [100, 140]:
        a[136:142, cx:cx + 4] = (60, 60, 70, 255)
    img = sky.copy()
    img.alpha_composite(up(Image.fromarray(a, "RGBA"), 4))
    bgs["Harbor"] = img
    for key, _en, _id, *_ in LEVELS:
        save("Stage", key, bgs[key], 480, 360)
    return bgs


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
        for n in range(4):
            d = 1 - n / 4
            a = np.zeros((720, 960, 4), np.uint8)
            for top, bot, col, k in bands:
                a[top:bot] = (*col, int(255 * k * d))
            img = Image.fromarray(a, "RGBA")
            for i, (lx, ly) in enumerate(spots[:int(round(len(spots) * d))]):
                art = litter_arts[i % len(litter_arts)]
                if i % 3 == 1:
                    art = art.transpose(Image.Transpose.ROTATE_90)
                elif i % 3 == 2:
                    art = art.transpose(Image.Transpose.ROTATE_270)
                arr = np.asarray(art).astype(float)
                arr[..., :3] = arr[..., :3] * 0.7 + np.array([110, 100, 80]) * 0.3
                img.alpha_composite(up(Image.fromarray(arr.astype(np.uint8), "RGBA"), 2), (lx, ly))
            save("Dirt", f"dirt{lv}_{n}", img, 480, 360)
    # thumbnails for the story map
    GEO["levels"] = [{"key": k, "en": en, "id": id_} for k, en, id_, *_ in LEVELS]


# ------------------------------------------------------------ Penyu the turtle
def penyu(expr, hat):
    a = np.zeros((26, 26, 4), np.uint8)
    shell, shell_d, spot, skin, belly = (95, 185, 85, 255), (60, 140, 60, 255), (55, 125, 55, 255), \
        (150, 215, 115, 255), (235, 215, 140, 255)
    bob = -1 if expr == "happy" else 0
    oy = 6 + bob
    for y in range(26):
        for x in range(26):
            dx, dy = (x - 10.5) / 9, (y - (oy + 9)) / 7.5
            if dx * dx + dy * dy <= 1 and y <= oy + 10:
                a[y, x] = shell
                if (x + y) % 5 == 0 or (x - y) % 7 == 0:
                    a[y, x] = spot
                if y >= oy + 8:
                    a[y, x] = shell_d
    a[oy + 10:oy + 12, 3:19] = belly
    # flippers
    front_up = expr in ("happy", "scared")
    for x, y in ([(16, oy + 12), (17, oy + 12), (18, oy + 13), (19, oy + 13), (17, oy + 13)] if not front_up else
                 [(16, oy + 7), (17, oy + 6), (18, oy + 5), (17, oy + 7), (18, oy + 6)]):
        put(a, x, y, skin)
    for x, y in [(3, oy + 12), (4, oy + 12), (2, oy + 13), (3, oy + 13), (0, oy + 9), (1, oy + 9)]:
        put(a, x, y, skin)
    # head
    hx, hy = 21, oy + 5
    for y in range(hy - 4, hy + 4):
        for x in range(hx - 3, hx + 5):
            if math.hypot((x - hx - 0.5) / 4, (y - hy) / 3.8) <= 1:
                a[y, x] = skin
    for y in range(hy + 2, oy + 10):
        a[y, 17:20] = skin
    img = Image.fromarray(a, "RGBA")
    m = mask_of(img)
    arr = np.asarray(img).copy()
    arr[dilate(m) & ~m] = K
    img = Image.fromarray(arr, "RGBA")
    ex, ey = hx + 1, hy - 1
    eyes = {
        "idle": [(ex, ey, K), (ex + 1, ey, K), (ex, ey + 1, K), (ex + 1, ey + 1, K), (ex, ey, WHITE)],
        "blink": [(ex, ey + 1, K), (ex + 1, ey + 1, K)],
        "happy": [(ex, ey + 1, K), (ex + 1, ey, K), (ex + 2, ey + 1, K)],
        "sad": [(ex, ey, K), (ex + 1, ey + 1, K), (ex, ey + 1, K), (ex, ey + 3, (90, 170, 255, 255))],
        "talk": [(ex, ey, K), (ex + 1, ey, K), (ex, ey + 1, K), (ex + 1, ey + 1, K), (ex, ey, WHITE)],
        "scared": [(ex - 1, ey - 1, K), (ex, ey - 1, K), (ex + 1, ey - 1, K), (ex - 1, ey, K), (ex, ey, WHITE),
                   (ex + 1, ey, K), (ex - 1, ey + 1, K), (ex, ey + 1, K), (ex + 1, ey + 1, K),
                   (hx - 4, hy - 5, (120, 200, 255, 255))],
    }[expr]
    mouth = {"idle": [(hx + 3, hy + 2)], "blink": [(hx + 3, hy + 2)], "happy": [(hx + 2, hy + 2), (hx + 3, hy + 2), (hx + 4, hy + 1)],
             "sad": [(hx + 2, hy + 3), (hx + 3, hy + 2)], "talk": [(hx + 3, hy + 2), (hx + 3, hy + 3), (hx + 4, hy + 2)],
             "scared": [(hx + 3, hy + 2), (hx + 3, hy + 3)]}[expr]
    arr = np.asarray(img).copy()
    for x, y, c in eyes:
        put(arr, x, y, c)
    for x, y in mouth:
        put(arr, x, y, K)
    img = Image.fromarray(arr, "RGBA")
    hats = {
        "none": None,
        "cap": (["..KKKK..", ".KRRRRK.", "KRRWRRRK", "KRRRRRRKKK", "KKKKKKKKKK"], pal(R=(220, 50, 50), W=(255, 255, 255))),
        "crown": (["K..K..K", "KYKYKYK", "KYYYYYK", "KYRYBYK", "KKKKKKK"], pal(Y=(255, 205, 60), R=(230, 60, 60), B=(80, 150, 240))),
        "flower": ([".KK.KK.", "KPPKPPK", ".KPYPK.", "KPPKPPK", ".KK.KK."], pal(P=(255, 130, 180), Y=(255, 220, 80))),
        "party": (["...K...", "..KYK..", "..KBK..", ".KYYYK.", ".KBBBK.", "KYYYYYK", "KKKKKKK"],
                  pal(Y=(255, 220, 80), B=(80, 160, 240))),
    }
    if hats[hat]:
        rows, p = hats[hat]
        rows = [r.ljust(max(len(x) for x in rows), ".") for r in rows]
        h = grid(rows, p)
        img.alpha_composite(h, (hx - 3 + (8 - h.width) // 2 + 1, max(hy - 4 - h.height + 1, 0)))
    return img


HATS = ["none", "cap", "flower", "party", "crown"]
EXPRS = ["idle", "blink", "happy", "sad", "talk", "scared"]


def make_penyu():
    for hat in HATS:
        for expr in EXPRS:
            save("Penyu", f"{expr} {hat}", up(penyu(expr, hat), 4))


BUBBLES = {
    "great": (["Great!"], ["Hebat!"]),
    "awesome": (["Awesome combo!"], ["Kombo keren!"]),
    "oops": (["Oops! Wrong bin!"], ["Ups! Salah tong!"]),
    "miss": (["Don't let trash fall!"], ["Jangan biarkan jatuh!"]),
    "b3": (["No! That's B3 waste!"], ["Jangan! Itu limbah B3!"]),
    "storm": (["Storm! Stay calm!"], ["Badai! Tetap tenang!"]),
    "clean": (["It's getting cleaner!"], ["Makin bersih!"]),
    "power": (["Nice power-up!"], ["Power-up keren!"]),
    "menuhi": (["New here? Try", "the TUTORIAL!"], ["Baru main? Coba", "TUTORIAL dulu!"]),
    "menu2": (["Let's clean", "the Earth!"], ["Ayo bersihkan", "Bumi kita!"]),
    "boss": (["Beat the polluter", "ship!"], ["Kalahkan kapal", "pencemar itu!"]),
    "t1": (["Hi! I'm Penyu the turtle.", "Help me clean my beach!"], ["Hai! Aku Penyu si kura-kura.", "Bantu aku bersihkan pantai!"]),
    "t2p": (["Move your bin with", "the <- -> or A D keys."], ["Gerakkan tongmu dengan", "tombol <- -> atau A D."]),
    "t2m": (["Hold the arrow buttons,", "or drag your finger."], ["Tahan tombol panah,", "atau geser jarimu."]),
    "t3": (["Catch the soda can with", "the GREEN recycle bin!"], ["Tangkap kaleng soda dengan", "tong DAUR ULANG hijau!"]),
    "t4p": (["Press SPACE to change", "to the next bin."], ["Tekan SPASI untuk ganti", "ke tong berikutnya."]),
    "t4m": (["Tap the SWAP button", "(top bar) to change bin."], ["Ketuk tombol TUKAR", "(atas) untuk ganti tong."]),
    "t5": (["Banana peel = COMPOST.", "Use the ORANGE bin!"], ["Kulit pisang = KOMPOS.", "Pakai tong ORANYE!"]),
    "t6p": (["Press 1, 2 or 3 to swap", "with a mini bin quickly!"], ["Tekan 1, 2 atau 3 untuk", "tukar dengan tong mini!"]),
    "t6m": (["Tap a mini bin (top) to", "swap with it quickly!"], ["Ketuk tong mini (atas)", "untuk tukar dengan cepat!"]),
    "t7": (["Batteries are B3 waste.", "DON'T catch - let it fall!"], ["Baterai itu limbah B3.", "JANGAN ditangkap!"]),
    "t8": (["Bubbles are power-ups.", "Catch the shield bubble!"], ["Gelembung = power-up.", "Tangkap gelembung perisai!"]),
    "t9": (["You're ready! Have fun", "and keep the Earth clean!"], ["Kamu siap! Selamat main", "dan jaga Bumi tetap bersih!"]),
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


# ------------------------------------------------------------ the boss
def boss_art(state):
    a = np.zeros((30, 44, 4), np.uint8)
    hull, hull_d, stripe = (70, 72, 85, 255), (50, 52, 62, 255), (200, 60, 60, 255)
    if state == "angry":
        hull, hull_d, stripe = (95, 60, 65, 255), (70, 45, 50, 255), (255, 90, 60, 255)
    # hull
    for y in range(16, 27):
        inset = max(0, y - 22)
        a[y, 2 + inset:42 - inset] = hull if y < 22 else hull_d
    a[18:20, 3:41] = stripe
    # factory block + chimneys
    a[8:16, 12:30] = (120, 110, 105, 255)
    a[10:12, 14:28:3] = (250, 220, 120, 255)
    a[2:8, 15:18] = (90, 85, 85, 255)
    a[0:8, 23:26] = (90, 85, 85, 255)
    a[2, 15:18] = a[0, 23:26] = stripe
    # trash pile on deck
    for x, c in [(33, (220, 60, 60)), (35, (240, 240, 230)), (37, (70, 140, 210)), (34, (240, 200, 60)), (36, (120, 200, 90))]:
        a[13 + (x % 3):16, x] = (*c, 255)
    # eyes
    for ex in (8, 32):
        a[20:24, ex:ex + 4] = (255, 255, 255, 255)
        pupil = (220, 30, 30, 255) if state == "angry" else K
        a[21:23, ex + 1:ex + 3] = pupil
        a[19, ex:ex + 4] = K
    if state == "down":
        for ex in (8, 32):
            a[20:24, ex:ex + 4] = hull
            for k in range(4):
                a[20 + k, ex + k] = K
                a[23 - k, ex + k] = K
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
            img.alpha_composite(smoke[f], (14 + f, 0))
            img.alpha_composite(smoke[1 - f], (22 - f, 2))
            save("Boss", f"{state}{f + 1}", up(img, 4))
    hit = np.asarray(boss_art("normal")).copy()
    hit[..., :3][hit[..., 3] > 0] = 255
    save("Boss", "hit", up(Image.fromarray(hit, "RGBA"), 4))
    down = boss_art("down").rotate(-12, resample=Image.NEAREST, expand=True)
    save("Boss", "down", up(down, 4))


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
            lab = text(T("POLLUTER", "PENCEMAR"), 2, (255, 150, 140, 255))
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
    ("tutorial", ("TUTORIAL", "TUTORIAL"), ("Learn with Penyu", "Belajar bersama Penyu"), TEAL[:3]),
    ("story", ("STORY", "CERITA"), ("5 places + a boss", "5 tempat + 1 bos"), GOLDB),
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
def make_title():
    green = [rgba(c) for c in [(200, 255, 140), (170, 240, 110), (140, 225, 90), (110, 205, 70),
                               (85, 185, 55), (65, 160, 45), (50, 135, 40), (40, 115, 35)]]
    blue = [rgba(c) for c in [(190, 235, 255), (150, 215, 255), (115, 195, 250), (85, 170, 240),
                              (65, 145, 225), (50, 120, 205), (40, 100, 180), (35, 85, 160)]]
    t1 = text("TRASH", 8, grad=green, outline=K, shadow=(20, 30, 60, 255))
    t2 = text("RAIN", 8, grad=blue, outline=K, shadow=(20, 30, 60, 255))
    subs = [text(bin_name(k), 2, shade(BIN_COL[k], 1.25), K, shadow=(20, 30, 60, 255)) for k in BINS]
    sw = sum(s.width for s in subs) + 3 * 28
    W = max(t1.width + 48 + t2.width, sw) + 8
    img = Image.new("RGBA", (W, t1.height + 20 + subs[0].height + 4), (0, 0, 0, 0))
    x = (W - (t1.width + 48 + t2.width)) // 2
    paste(img, t1, x, 0)
    paste(img, t2, x + t1.width + 48, 0)
    x = (W - sw) // 2
    y = t1.height + 20
    dot = up(rrect(3, 3, GOLD, K, cut=1), 3)
    for i, s in enumerate(subs):
        paste(img, s, x, y)
        x += s.width
        if i < 3:
            paste(img, dot, x + 9, y + 4)
            x += 28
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
    lines(img, [T("Trash is falling from the sky!", "Sampah berjatuhan dari langit!"),
                T("Catch it with the RIGHT bin to help the Earth.", "Tangkap dengan tong yang BENAR demi Bumi kita.")],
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
    paste(img, text(T("POWER-UPS (catch them!)", "POWER-UP (tangkap!)"), 2, GOLD, None), LX, 96)
    descs = [T("SLOW: trash falls slower", "LAMBAT: sampah melambat"), T("MAGNET: pulls trash in", "MAGNET: tarik sampah"),
             T("HEART: +1 life", "HATI: +1 nyawa"), T("SHIELD: blocks 1 mistake", "PERISAI: tahan 1 salah")]
    for i, ((_k, art), d) in enumerate(zip(POWERS, descs)):
        yy = 122 + i * 42
        paste(img, up(art, 2), LX, yy)
        paste(img, fitw(text(d, 2, WHITE, None), 396, d), LX + 40, yy + 8)
    paste(img, text(T("B3 WASTE: DON'T CATCH!", "SAMPAH B3: JANGAN TANGKAP!"), 2, (255, 120, 90, 255), None), LX, 300)
    for i, it in enumerate([i for i in ITEMS if i["bin"] == "b3"]):
        paste(img, up(it["art"], 3), LX + i * 58, 324)
    lines(img, [T("Batteries, sprays, lamps", "Baterai, semprotan, lampu"),
                T("are dangerous. Let them", "berbahaya. Biarkan jatuh"),
                T("fall to the ground!", "ke tanah!"), T("Dodge = +5 points", "Menghindar = +5 poin")], LX, 384, maxw=MAXW)
    secs = [
        (T("COMBO", "KOMBO"), GOLD, [T("Right bins in a row:", "Benar berturut-turut:"),
                                     T("x2, x3, x4, x5 points!", "poin x2, x3, x4, x5!")]),
        (T("TRASH STORM", "BADAI SAMPAH"), (255, 120, 90, 255),
         [T("Every 30 sec. No mistakes", "Tiap 30 detik. Tanpa salah"), T("= bonus + a quick QUIZ!", "= bonus + KUIS kilat!")]),
        (T("CLEAN THE BEACH", "BERSIHKAN PANTAI"), (120, 230, 90, 255),
         [T("More points = cleaner", "Makin banyak poin ="), T("place. Birds come back!", "tempat makin bersih!")]),
        (T("PAUSE", "JEDA"), (120, 190, 255, 255), [T("P key or the II button", "Tombol P atau tombol II")]),
        (T("PENYU THE TURTLE", "PENYU SI KURA-KURA"), (150, 230, 120, 255),
         [T("cheers you on. Click him!", "menyemangatimu. Klik dia!")]),
    ]
    y = 96
    for head, col, rows in secs:
        paste(img, text(head, 2, col, None), RX, y)
        y = lines(img, rows, RX, y + 24, maxw=MAXW) + 14
    save("Panel", "howto2", img, lang=True)

    img = panel_base(230, 150)
    howto_title(img, T("GAME MODES & MORE", "MODE PERMAINAN & LAINNYA"))
    left = [
        (T("STORY", "CERITA"), GOLD, [T("5 places + a boss ship.", "5 tempat + kapal bos."),
                                       T("Clean each place in time.", "Bersihkan tepat waktu."),
                                       T("Stars = hearts left.", "Bintang = sisa nyawa.")]),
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
        paste_c(img, up(CANS[key], 3), x, 326)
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
    thanks = T("Thanks for helping the Earth!", "Terima kasih sudah bantu Bumi!")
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
        nxt = T("Next place unlocked!", "Tempat berikutnya terbuka!") if lv < 5 else \
            T("You saved every place! HERO!", "Semua tempat bersih! PAHLAWAN!")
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
    paste_c(img, fitw(text(T("Clean each place to unlock the next one!", "Bersihkan tiap tempat untuk buka yang berikutnya!"),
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
    for label, y in [(T("BIN SKINS", "SKIN TONG"), 116), (T("PENYU HATS", "TOPI PENYU"), 38), (T("SPARKLES", "KILAUAN"), -40)]:
        paste(img, text(label, 2, GOLD, None), 60, int((168 - y) * 2) - 8)
    paste_c(img, fitw(text(T("Click to buy. Click something you own to use it.",
                             "Klik untuk beli. Klik barang milikmu untuk memakainya."), 2, HINT, None), 890, "shop hint"),
            W / 2, 60)
    save("Panel", "shop", img, lang=True)


SHOP = {
    "skin": [("classic", 0), ("bamboo", 100), ("gold", 150), ("rainbow", 250)],
    "hat": [("none", 0), ("cap", 50), ("flower", 60), ("party", 80), ("crown", 200)],
    "spark": [("gold", 0), ("green", 30), ("pink", 40), ("rainbow", 80)],
}
SPARK_COLS = {"gold": [(255, 214, 80), (255, 255, 255)], "green": [(110, 230, 110), (200, 255, 200)],
              "pink": [(255, 120, 190), (255, 220, 240)], "rainbow": [(255, 90, 90), (90, 170, 255)]}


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
                prev = up(penyu("idle", name).crop((10, 0, 26, 18)), 3)
            else:
                prev = Image.new("RGBA", (48, 40), (0, 0, 0, 0))
                cols = SPARK_COLS[name]
                paste(prev, up(spark_star(cols, 1), 4), 0, 0)
                paste(prev, up(spark_star([cols[1], cols[0]] if name == "rainbow" else cols, 2), 4), 26, 18)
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
    (("Where does a SODA CAN go?", "Kaleng soda masuk tong apa?"),
     [("RECYCLE", "DAUR ULANG"), ("COMPOST", "KOMPOS"), ("REDUCE", "KURANGI")], 1),
    (("Which one is B3 waste?", "Mana yang limbah B3?"),
     [("Newspaper", "Koran"), ("Battery", "Baterai"), ("Glass jar", "Toples kaca")], 2),
    (("A banana peel can become...", "Kulit pisang bisa menjadi..."),
     [("Plastic", "Plastik"), ("Glass", "Kaca"), ("Compost", "Kompos")], 3),
    (("Best way to REDUCE plastic bags?", "Cara MENGURANGI kantong plastik?"),
     [("Bring a cloth bag", "Bawa tas kain"), ("Burn them", "Dibakar"), ("Bury them", "Dikubur")], 1),
    (("An old tire can be REUSED as a...", "Ban bekas bisa DIPAKAI LAGI jadi..."),
     [("Battery", "Baterai"), ("Flower pot", "Pot bunga"), ("Lamp", "Lampu")], 2),
    (("Neon lamps contain...", "Lampu neon mengandung..."),
     [("Sugar", "Gula"), ("Salt", "Garam"), ("Mercury", "Merkuri")], 3),
    (("Recycling cans saves about...", "Daur ulang kaleng menghemat sekitar..."),
     [("95% of the energy", "95% energi"), ("5% of the energy", "5% energi"), ("No energy", "Tidak hemat")], 1),
    (("Which one can you REUSE?", "Mana yang bisa DIPAKAI LAGI?"),
     [("Neon lamp", "Lampu neon"), ("Glass jar", "Toples kaca"), ("Banana peel", "Kulit pisang")], 2),
    (("Indonesia's biggest waste type (2022)?", "Sampah terbanyak di Indonesia (2022)?"),
     [("Metal", "Logam"), ("Glass", "Kaca"), ("Food scraps", "Sisa makanan")], 3),
    (("What is right for a spray can?", "Yang benar untuk kaleng semprot?"),
     [("Never burn it", "Jangan dibakar"), ("Burn it", "Dibakar"), ("Poke a hole", "Dilubangi")], 1),
    (("Plastic in the ocean...", "Plastik di laut..."),
     [("Melts in a day", "Meleleh sehari"), ("Lasts a very long time", "Bertahan sangat lama"),
      ("Turns into sand fast", "Cepat jadi pasir")], 2),
    (("Dry leaves are best for...", "Daun kering paling baik untuk..."),
     [("Burning", "Dibakar"), ("The ocean", "Dibuang ke laut"), ("Compost", "Kompos")], 3),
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
    banner("storm", T("! TRASH STORM !", "! BADAI SAMPAH !"), (255, 120, 90, 255), back=(60, 20, 30, 230))
    for d in (1, 2, 3, 4):
        banner(f"stormend{d}", T(f"STORM SURVIVED! +{50 * min(d, 3)}", f"BADAI LEWAT! +{50 * min(d, 3)}"),
               (140, 240, 140, 255))
    for lv in (1, 2, 3, 4):
        banner(f"beach{lv}", T(f"{25 * lv}% CLEAN!", f"{25 * lv}% BERSIH!"), (120, 230, 90, 255))
    for name, words, col in [
        ("slow", ("SLOW-MO!", "GERAK LAMBAT!"), (120, 220, 255, 255)), ("magnet", ("MAGNET!", "MAGNET!"), (255, 150, 210, 255)),
        ("heart", ("+1 HEART!", "+1 NYAWA!"), (255, 140, 160, 255)),
        ("heartfull", ("HEARTS FULL! +50", "NYAWA PENUH! +50"), (255, 140, 160, 255)),
        ("shield", ("SHIELD!", "PERISAI!"), (150, 255, 180, 255)),
        ("saved", ("SHIELD SAVED YOU!", "PERISAI MELINDUNGI!"), (150, 255, 180, 255)),
        ("bossdown", ("BOSS DEFEATED!", "BOS KALAH!"), (255, 214, 80, 255)),
        ("angry", ("THE BOSS IS ANGRY!", "BOS MARAH!"), (255, 110, 90, 255)),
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
    (("STORM CHASER", "PEMBURU BADAI"), ("Survive a storm", "Lolos dari badai"), (150, 160, 200),
     ["..KK...", ".KKKKK.", "KKKKKKK", "KKKKKKK", "...K...", "..K....", ".K....."]),
    (("POWER PLAYER", "JAGO POWER-UP"), ("Use all 4 power-ups", "Pakai 4 power-up"), (120, 220, 255),
     ["....KK.", "...KK..", "..KKKK.", "....KK.", "...KK..", "..KK...", ".K....."]),
    (("B3 HERO", "PAHLAWAN B3"), ("Dodge 10 B3 items", "Hindari 10 sampah B3"), (255, 120, 60),
     ["...K...", "...K...", "...K...", "...K...", ".......", "...K...", "......."]),
    (("CLEAN BEACH", "PANTAI BERSIH"), ("Beach 100% clean", "Pantai 100% bersih"), (90, 210, 120),
     [".......", ".KK..KK", "K..KK..", ".......", ".KK..KK", "K..KK..", "......."]),
    (("HARD SURVIVOR", "TAHAN BANTING"), ("Score 300 on Hard", "Skor 300 di Sulit"), (235, 70, 70),
     ["...K...", "..KK...", "..KKK..", ".KKKK..", ".KKKKK.", "KKKKKKK", ".KKKKK."]),
    (("COLLECTOR", "KOLEKTOR"), ("Find all 19 cards", "Temukan 19 kartu"), (200, 120, 230),
     [".......", "KKK.KKK", "K.KKK.K", "K.KKK.K", "K.KKK.K", "KKKKKKK", "......."]),
    (("STAR HUNTER", "PEMBURU BINTANG"), ("Get all 15 stars", "Dapat 15 bintang"), (255, 225, 90),
     ["...K...", "..KKK..", "KKKKKKK", ".KKKKK.", "..KKK..", ".KK.KK.", "K.....K"]),
    (("BOSS BEATER", "PENAKLUK BOS"), ("Beat the boss ship", "Kalahkan kapal bos"), (180, 90, 90),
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
    (["Recycling aluminum cans saves about 95%", "of the energy needed to make new aluminum."],
     ["Daur ulang kaleng aluminium menghemat", "sekitar 95% energi membuat aluminium baru."]),
    (["One recycled can saves enough energy to", "run a TV for about 2 hours. (US EPA)"],
     ["Satu kaleng yang didaur ulang menghemat", "energi untuk menyalakan TV sekitar 2 jam."]),
    (["Glass can be recycled again and again", "without losing its quality."],
     ["Kaca bisa didaur ulang berulang kali", "tanpa berkurang kualitasnya."]),
    (["In 2022, about 42% of Indonesia's waste", "was food scraps and about 19% was plastic."],
     ["Tahun 2022, sekitar 42% sampah Indonesia", "adalah sisa makanan, dan 19% plastik."]),
    (["Plastic in the ocean can last a very long", "time. It doesn't really go away. (NOAA)"],
     ["Plastik di laut bisa bertahan sangat lama.", "Plastik tidak benar-benar hilang."]),
    (["Batteries contain heavy metals like lead", "and cadmium. Keep them out of normal trash!"],
     ["Baterai mengandung logam berat seperti", "timbal dan kadmium. Jangan dibuang biasa!"]),
    (["Neon lamps contain mercury. Some cities", "have special drop-off boxes for B3 waste."],
     ["Lampu neon mengandung merkuri. Beberapa", "kota punya kotak khusus limbah B3."]),
    (["Food scraps can be turned into compost", "that helps plants grow."],
     ["Sisa makanan bisa dijadikan kompos", "untuk menyuburkan tanaman."]),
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
        wave = grid([".KK..KK.", "K..KK..K"], pal())
        w2 = up(Image.fromarray(np.where(np.asarray(wave)[..., 3:] > 0, np.array(col, np.uint8),
                                         np.asarray(wave)).astype(np.uint8), "RGBA"), 2)
        paste(img, w2, 14, (img.height - w2.height) // 2)
        paste(img, t, 44, (img.height - t.height) // 2)
        save("Beach Badge", f"beach{lv}", img, lang=True)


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
            ship = up(boss_art("normal"), 1)
            for t in (thumb, gray):
                t.alpha_composite(ship, ((128 - ship.width) // 2, 20))
        for state in ("locked", 0, 1, 2, 3):
            img = up(rrect(42, 40, (28, 36, 68, 255), K, inner=GOLD if state == 3 else (88, 110, 175, 255), cut=2), 4)
            paste(img, gray if state == "locked" else thumb, 20, 12)
            if state == "locked":
                paste_c(img, up(lock, 4), 84, 40)
            name = T(en, id_) if lv < 5 else T("BOSS", "BOS")
            t = fitw(text(name, 2, WHITE, None), 160, "node name")
            paste_c(img, t, 84, 114)
            if state != "locked":
                stars = Image.new("RGBA", (3 * 36, 28), (0, 0, 0, 0))
                for i in range(3):
                    paste(stars, up(STAR if i < state else STAR_EMPTY, 3), i * 36, 0)
                paste_c(img, stars, 84, 134)
            save("Map Node", f"node{lv}_{state}", img, lang=True)


# ------------------------------------------------------------- small sprites
SPARK_KEYS = ["gold", "green", "pink", "rainbow"]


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
        save("Sparkle", f"{key}2", up(spark_star([cols[1], cols[0]] if key == "rainbow" else cols, 2), 4))
    save("Flash", "red", Image.new("RGBA", (960, 720), (255, 40, 40, 110)), 480, 360)
    for f in (0, 1):
        a = np.zeros((720, 960, 4), np.uint8)
        a[:, :] = (20, 25, 55, 95)
        rng = np.random.default_rng(10 + f)
        for _ in range(170):
            x, y = int(rng.integers(0, 960)), int(rng.integers(0, 700))
            for k in range(8):
                xx, yy = x - k * 2, y + k * 4
                if 0 <= xx < 958 and 0 <= yy < 718:
                    a[yy:yy + 4, xx:xx + 2] = (170, 200, 255, 150)
        save("Storm", f"rain{f + 1}", Image.fromarray(a, "RGBA"), 480, 360)
    b1 = grid(["K.........K", "WK.......KW", ".WK.....KW.", "..WKWWWKW..", "....KWK...."], pal(W=(250, 250, 250)))
    b2 = grid(["...........", "....KWK....", "..WKWWWKW..", ".WK.....KW.", "WK.......KW"], pal(W=(250, 250, 250)))
    save("Bird", "bird1", up(b1, 4))
    save("Bird", "bird2", up(b2, 4))
    fish = grid(["K....KKKKK..", "KK..KOOOOOK.", "KOKKOOOOOKWK", "KOOOOOOOOOOK", "KOKKOOOOOOK.", "KK..KKKKKK.."],
                pal(O=(255, 150, 50), W=(255, 255, 255)))
    save("Fish", "fish", up(fish, 4))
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
    make_penyu()
    make_boss()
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


