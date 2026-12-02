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
    "b3": (255, 120, 40, 255),
}
BIN_DARK = {
    "recycle": (30, 112, 14, 255),
    "reuse": (50, 92, 150, 255),
    "reduce": (139, 24, 26, 255),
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
    boxes = {"recycle": (118, 267, 81, 262), "reuse": (375, 524, 81, 262), "reduce": (118, 267, 370, 551)}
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
        cans[name] = Image.fromarray(img, "RGBA")
    return cans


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


# ---------------------------------------------------------- power-ups (bubbles)
def orb(fill, icon_rows, icon_pal):
    a = np.zeros((16, 16, 4), np.uint8)
    c = 7.5
    for y in range(16):
        for x in range(16):
            r = math.hypot(x - c, y - c)
            if r <= 7.6:
                a[y, x] = shade(rgba(fill), 1.25 - 0.45 * (y / 15))
    m = a[..., 3] > 0
    edge = m & ~(~dilate(~m, diag=False))
    a[edge] = K
    a[3, 4] = a[3, 5] = a[4, 3] = (255, 255, 255, 255)
    img = Image.fromarray(a, "RGBA")
    icon = add_outline(grid(icon_rows, icon_pal), K, diag=False)
    img.alpha_composite(icon, ((16 - icon.width) // 2, (16 - icon.height) // 2 + 1))
    return img


slow_orb = orb((120, 220, 255), [
    "YYYYY",
    ".YYY.",
    "..Y..",
    ".YYY.",
    "YYYYY",
], pal(Y=(255, 210, 60)))
magnet_orb = orb((255, 150, 210), [
    "GG.GG",
    "RR.RR",
    "RR.RR",
    "RRRRR",
    ".RRR.",
], pal(G=(220, 225, 235), R=(230, 50, 60)))
heart_orb = orb((255, 170, 180), [
    "RR.RR",
    "RRRRR",
    "RRRRR",
    ".RRR.",
    "..R..",
], pal(R=(235, 40, 70)))
shield_orb = orb((150, 255, 180), [
    "BBBBB",
    "BWBBB",
    "BBBBB",
    ".BBB.",
    "..B..",
], pal(B=(60, 120, 230), W=(220, 240, 255)))


# ---------------------------------------------------------- the item table
# key, English name, Indonesian name, English tag, Indonesian tag, bin, art,
# card fact (en lines), card fact (id lines)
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
CARD_ITEMS = ITEMS                      # 15 cards in the Trash-o-pedia


def bin_name(key):
    return {"recycle": T("RECYCLE", "DAUR ULANG"), "reuse": T("REUSE", "PAKAI LAGI"),
            "reduce": T("REDUCE", "KURANGI"), "b3": T("B3 WASTE", "SAMPAH B3")}[key]


def bin_motto(key):
    return {"recycle": T("MAKE IT NEW!", "JADI BARU!"), "reuse": T("USE IT AGAIN!", "PAKAI BERULANG!"),
            "reduce": T("USE LESS!", "KURANGI PAKAINYA!"), "b3": T("DON'T CATCH IT!", "JANGAN DITANGKAP!")}[key]


def item_name(it):
    return T(it["en"], it["id"])


def fitw(img, maxw, what):
    assert img.width <= maxw, f"[{CUR['lang']}] {what}: {img.width}px > {maxw}px"
    return img


HINT = (180, 190, 220, 255)
SHADOW = (10, 12, 30, 255)

# ------------------------------------------------------------ geometry
# (all in Scratch stage pixels; kept here so build_project.py can read them)
GEO = {}


def stage_xy(bx, by):
    """bitmap (960x720, top-left origin) -> Scratch stage coordinates"""
    return bx / 2 - 240, 180 - by / 2


# ------------------------------------------------------------ backdrops
def make_backdrops():
    """Beach 0 (dirty) ... Beach 4 (clean). The clean one is the picture you gave."""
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
    clean = crop.resize((960, 720), Image.LANCZOS)
    rng = np.random.default_rng(3)
    litter_spots = []
    for _ in range(26):
        if rng.random() < 0.3:
            litter_spots.append((int(rng.integers(20, 920)), int(rng.integers(388, 440))))
        else:
            litter_spots.append((int(rng.integers(10, 920)), int(rng.integers(478, 684))))
    litter_arts = [it["art"] for it in ITEMS[:12]]
    for level in range(5):
        d = 1 - level / 4
        a = np.asarray(clean).astype(float)
        bands = [(0, 372, (150, 140, 118), 0.55), (372, 462, (92, 104, 72), 0.55), (462, 720, (150, 136, 86), 0.42)]
        for top, bot, col, k in bands:
            a[top:bot] = a[top:bot] * (1 - k * d) + np.array(col) * (k * d)
        img = Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGB").convert("RGBA")
        n = int(round(len(litter_spots) * d))
        for i, (lx, ly) in enumerate(litter_spots[:n]):
            art = litter_arts[i % len(litter_arts)]
            if i % 3 == 1:
                art = art.transpose(Image.Transpose.ROTATE_90)
            elif i % 3 == 2:
                art = art.transpose(Image.Transpose.ROTATE_270)
            arr = np.asarray(art).astype(float)
            arr[..., :3] = arr[..., :3] * 0.7 + np.array([110, 100, 80]) * 0.3
            img.alpha_composite(up(Image.fromarray(arr.astype(np.uint8), "RGBA"), 2), (lx, ly))
        save("Stage", f"Beach {level}", img, 480, 360)


# ---------------------------------------------------------------- bins
def bin_image(key, squash=False):
    c = up(CANS[key], 6)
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
    return img, W // 2, c.height - 84          # centre so the bottom of the can stays put


def make_bins():
    for key in CANS:
        img, cx, cy = bin_image(key)
        save("Bin", key, img, cx, cy, lang=True)
        img, cx, cy = bin_image(key, squash=True)
        save("Bin", key + " squash", img, cx, cy, lang=True)
    GEO["bin_half_h"] = 28 * 6 / 4        # stage px from centre to lid top
    GEO["bin_half_w"] = 23 * 6 / 4


SLOT_FILL = (40, 52, 96, 255)


def make_slots():
    # The costume fills the whole inside of the slot box in the top bar, so a
    # finger tap anywhere in the box counts as a click (good for phones).
    for key, can in CANS.items():
        name = bin_name(key)
        one = text(name, 2, BIN_COL[key], K)
        lines = [one] if one.width <= 124 else [text(w, 2, BIN_COL[key], K) for w in name.split()]
        c = up(can, 3 if len(lines) == 1 else 2)
        img = Image.new("RGBA", (128, 106), SLOT_FILL)
        total = c.height + 2 + sum(l.height for l in lines)
        y = (106 - total) // 2
        paste(img, c, (128 - c.width) // 2, y)
        y += c.height + 2
        for l in lines:
            paste(img, l, (128 - l.width) // 2, y)
            y += l.height
        arr = np.asarray(img).copy()
        arr[0:16, 0:12] = 0          # gap for the key badge in the top-left corner
        img = Image.fromarray(arr, "RGBA")
        for spr in ("Mini Bin 1", "Mini Bin 2"):
            save(spr, key, img, 64, 54, lang=True)


# ----------------------------------------------------------------- HUD
HUD_H = 132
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


def make_hud():
    base = Image.new("RGBA", (960, 720), (0, 0, 0, 0))
    bar = np.zeros((HUD_H, 960, 4), np.uint8)
    bar[:, :] = (24, 30, 58, 225)
    bar[HUD_H - 8:HUD_H - 4, :] = (94, 200, 255, 255)
    bar[HUD_H - 4:, :] = K
    bar[0:4, :] = (40, 50, 90, 230)
    base.alpha_composite(Image.fromarray(bar, "RGBA"), (0, 0))
    paste(base, text(T("SCORE", "SKOR"), 2, GOLD), 20, 12)
    GEO["score_digits"] = [stage_xy(24 + 16 + 32 * i, 60) for i in range(5)]
    paste(base, text(T("LIVES", "NYAWA"), 2, (255, 120, 140, 255)), 262, 12)
    GEO["hearts_xy"] = stage_xy(262, 62)
    GEO["combo_xy"] = stage_xy(262, 110)
    GEO["pause_xy"] = (14, 150)
    boxes = [(676, 6), (818, 6)]
    for i, (bx, by) in enumerate(boxes):
        frame = up(rrect(68, 57, SLOT_FILL, K, inner=(70, 90, 150, 255), cut=2), 2)
        paste(base, frame, bx, by)
        GEO[f"slot{i + 1}_xy"] = stage_xy(bx + 68, by + 6 + 52)
    word = T("SWAP", "TUKAR")
    pc = base.copy()
    paste_c(pc, text(word, 2, WHITE), 612, 14)
    paste_c(pc, up(SWAP_ICON, 2), 612, 84)
    GEO["hud_keys"] = {"5": stage_xy(612, 56), "7": stage_xy(boxes[0][0] + 6, boxes[0][1] + 10),
                       "9": stage_xy(boxes[1][0] + 6, boxes[1][1] + 10)}
    mob = base.copy()
    pad = up(rrect(26, 27, TEAL, K, hi=shade(TEAL, 1.35), lo=shade(TEAL, 0.7), lo_rows=2, cut=2), 4)
    paste_c(pad, up(SWAP_ICON, 4), pad.width / 2, 12)
    paste_c(pad, fitw(text(word, 2, WHITE, None, shadow=shade(TEAL, 0.45)), 96, "swap pad"), pad.width / 2, 64)
    paste(mob, pad, 560, 10)
    GEO["swap_pad"] = (40, 92, 121, 175)      # x1, x2, y1, y2 in stage px
    diffs = [(T("EASY", "MUDAH"), (120, 230, 90, 255)), (T("MEDIUM", "SEDANG"), (255, 190, 60, 255)),
             (T("HARD", "SULIT"), (255, 90, 90, 255))]
    for n, (label, col) in enumerate(diffs, start=1):
        for mode, look in (("p", pc), ("m", mob)):
            img = look.copy()
            paste(img, text(label, 2, col), 20, 96)
            save("HUD", f"hud{n}{mode}", img, 480, 360, lang=True)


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


def make_combo():
    cols = {2: (255, 230, 120, 255), 3: (255, 190, 80, 255), 4: (255, 140, 60, 255), 5: (255, 90, 90, 255)}
    for n, col in cols.items():
        img = text(T(f"COMBO x{n}", f"KOMBO x{n}"), 2, col, K)
        save("Combo", f"combo{n}", img, 0, img.height // 2, lang=True)


# ------------------------------------------------------------- buttons
GREEN, BLUE, ORANGE, PURPLE, PINK, GRAY = (60, 170, 70), (60, 125, 225), (240, 145, 40), (150, 90, 200), \
    (215, 80, 140), (115, 125, 150)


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


def simple_button(name, label, col, w=100, h=20, scale=4):
    for hover in (False, True):
        img = button_img(w, h, col, hover)
        t = fitw(text(label, scale, WHITE, None, shadow=shade(rgba(col), 0.45)), w * 4 - 24, f"button {name}")
        paste(img, t, (img.width - t.width) // 2, (img.height - t.height) // 2 - 2)
        save("Button", name + ("_hover" if hover else ""), img, lang=True)


def two_line_button(name, label, sub, col, icon=None):
    for hover in (False, True):
        img = button_img(124, 27, col, hover)
        t = text(label, 4, WHITE, None, shadow=shade(rgba(col), 0.45))
        paste(img, t, (img.width - t.width) // 2, 8 + 16)
        if icon is not None:
            paste(img, icon, 52, 8 + 16 + (40 - icon.height) // 2)
            paste(img, ImageOps.mirror(icon), img.width - 52 - icon.width, 8 + 16 + (40 - icon.height) // 2)
        s = fitw(text(sub, 2, WHITE, None), 476, f"button {name} subtitle")
        stroke = text(sub, 2, shade(rgba(col), 0.4), None)
        paste(img, stroke, (img.width - s.width) // 2 + 2, 8 + 62 + 2)
        paste(img, s, (img.width - s.width) // 2, 8 + 62)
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


def make_buttons():
    simple_button("play", T("PLAY", "MAIN"), GREEN)
    simple_button("howto", T("HOW TO PLAY", "CARA MAIN"), BLUE)
    simple_button("collection", T("COLLECTION", "KOLEKSI"), PINK)
    simple_button("controls", T("CONTROLS", "KONTROL"), PURPLE)
    simple_button("credits", T("CREDITS", "KREDIT"), ORANGE)
    simple_button("back", T("< BACK", "< KEMBALI"), GRAY)
    simple_button("retry", T("PLAY AGAIN", "MAIN LAGI"), GREEN)
    simple_button("menu", T("MAIN MENU", "MENU UTAMA"), BLUE)
    simple_button("resume", T("RESUME", "LANJUT"), GREEN)
    simple_button("restart", T("RESTART", "ULANGI"), ORANGE)
    simple_button("quit", T("MAIN MENU", "MENU UTAMA"), BLUE)
    simple_button("page2", T("MORE >", "LAGI >"), PURPLE, w=70)
    simple_button("page1", T("< BASICS", "< DASAR"), PURPLE, w=70)
    simple_button("reset", "RESET", (205, 80, 80), w=60, h=13, scale=3)
    two_line_button("easy", T("EASY", "MUDAH"), T("SLOW + NAME TAGS + 5 HEARTS", "LAMBAT + ADA NAMA + 5 NYAWA"), GREEN)
    two_line_button("medium", T("MEDIUM", "SEDANG"), T("FASTER TRASH + 3 HEARTS", "LEBIH CEPAT + 3 NYAWA"),
                    (225, 160, 30))
    two_line_button("hard", T("HARD", "SULIT"), T("SUPER FAST + WIND + 3 HEARTS", "SUPER CEPAT + ANGIN + 3 NYAWA"),
                    (215, 55, 55))
    two_line_button("pc", "PC", T("KEYBOARD: ARROWS + SPACE", "KEYBOARD: PANAH + SPASI"), BLUE, up(MONITOR, 4))
    two_line_button("mobile", "MOBILE", T("TOUCH BUTTONS ON SCREEN", "TOMBOL SENTUH DI LAYAR"), TEAL[:3],
                    up(PHONE, 2))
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
    sub_parts = [("reduce", "reduce"), ("reuse", "reuse"), ("recycle", "recycle")]
    subs = [text(bin_name(k), 3, shade(BIN_COL[k], 1.25), K, shadow=(20, 30, 60, 255)) for k, _ in sub_parts]
    sw = sum(s.width for s in subs) + 2 * 40
    W = max(t1.width + 48 + t2.width, sw) + 8
    img = Image.new("RGBA", (W, t1.height + 24 + subs[0].height + 4), (0, 0, 0, 0))
    x = (W - (t1.width + 48 + t2.width)) // 2
    paste(img, t1, x, 0)
    paste(img, t2, x + t1.width + 48, 0)
    x = (W - sw) // 2
    y = t1.height + 24
    dot = up(rrect(3, 3, GOLD, K, cut=1), 4)
    for i, s in enumerate(subs):
        paste(img, s, x, y)
        x += s.width
        if i < 2:
            paste(img, dot, x + 14, y + 6)
            x += 40
    save("Title", "logo", fitw(img, 940, "logo"), lang=True)
    save("Title", "difficulty", text(T("CHOOSE DIFFICULTY", "PILIH KESULITAN"), 4, WHITE, K, shadow=(20, 30, 60, 255)),
         lang=True)
    save("Title", "device", text(T("CHOOSE YOUR DEVICE", "PILIH PERANGKAT"), 4, WHITE, K, shadow=(20, 30, 60, 255)),
         lang=True)


# -------------------------------------------------------------- panels
def panel_base(w_art, h_art):
    return up(rrect(w_art, h_art, (28, 36, 68, 255), K, inner=(88, 110, 175, 255), cut=2), 4)


def arrow_icon(name):
    a = grid([
        "...K...",
        "..KK...",
        ".KKKKKK",
        "KKKKKKK",
        ".KKKKKK",
        "..KK...",
        "...K...",
    ], pal())
    return {"left arrow": a, "right arrow": ImageOps.mirror(a),
            "up arrow": a.transpose(Image.Transpose.ROTATE_270),
            "down arrow": a.transpose(Image.Transpose.ROTATE_90)}[name]


def keycap(label):
    w = 14 if len(label) == 1 else 8 * len(label) + 5
    cap = up(rrect(w, 14, (230, 232, 240, 255), K, lo=(170, 175, 190, 255), lo_rows=2, cut=1), 2)
    if label in ("<", ">"):
        g = up(arrow_icon("left arrow" if label == "<" else "right arrow"), 2)
    else:
        g = text(label, 2, K, None)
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


def make_howto():
    img = panel_base(230, 150)              # 920 x 600
    W = img.width
    paste_c(img, text(T("HOW TO PLAY", "CARA MAIN"), 4, GOLD, K, shadow=SHADOW), W / 2, 18)
    lines(img, [T("Trash is falling from the sky!", "Sampah berjatuhan dari langit!"),
                T("Catch it with the RIGHT bin to help the Earth.", "Tangkap dengan tong yang BENAR demi Bumi kita.")],
          W // 2, 70, center=True, maxw=880)
    rows = [
        (["<", ">"], ["A", "D"], T("Move the bin", "Gerakkan tong")),
        (["SPACE"], ["W"], T("Change to the next bin", "Ganti ke tong berikutnya")),
        (["1", "2"], ["Z", "X"], T("Swap with mini bin 1 / 2", "Tukar dengan tong mini 1/2")),
    ]
    y = 114
    orw = text(T("or", "atau"), 2, HINT, None)
    for k1, k2, desc in rows:
        x = 120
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
        paste(img, fitw(text(desc, 2, WHITE, None), 900 - max(x + 22, 370), desc), max(x + 22, 370), y + 8)
        y += 32
    paste(img, up(PHONE, 1), 124, y - 2)
    paste(img, fitw(text(T("MOBILE: hold the arrows, tap SWAP or a mini bin",
                           "MOBILE: tahan panah, ketuk TUKAR atau tong mini"), 2, (150, 230, 220, 255), None),
                    760, "mobile line"), 146, y + 2)
    y += 22
    paste(img, text(T("Change keys + touch buttons in CONTROLS", "Atur tombol + kontrol HP di menu KONTROL"), 2,
                    (215, 170, 255, 255), None), 146, y + 2)
    y += 24
    paste(img, up(HEART, 2), 120, y)
    paste(img, text(T("Wrong bin or trash hits the ground = -1 heart", "Salah tong / sampah jatuh = -1 nyawa"), 2,
                    (255, 150, 160, 255), None), 146, y)
    colw, gap, x0, y0 = 288, 8, 20, 284
    for ci, key in enumerate(["recycle", "reuse", "reduce"]):
        cx = x0 + ci * (colw + gap)
        paste(img, up(rrect(colw // 4, 76, (20, 26, 50, 230), K, cut=2), 4), cx, y0)
        paste(img, up(rrect(colw // 4 - 2, 11, BIN_DARK[key], K, hi=BIN_COL[key], cut=2), 4), cx + 4, y0 + 4)
        paste(img, up(CANS[key], 2), cx + 12, y0 + 6)
        hd = text(bin_name(key), 3, WHITE, K)
        if hd.width > 214:
            hd = text(bin_name(key), 2, WHITE, K)
        paste(img, hd, cx + 66, y0 + 26 - hd.height // 2)
        for ri, it in enumerate([i for i in ITEMS if i["bin"] == key]):
            iy = y0 + 58 + ri * 64
            paste(img, up(it["art"], 3), cx + 6, iy)
            nm = text(item_name(it).upper(), 2, WHITE, None)
            if nm.width > 222:
                nm = text(T(it["ten"], it["tid"]), 2, WHITE, None)
            paste(img, nm, cx + 60, iy + 16)
    save("Panel", "howto", img, lang=True)

    # ---- page 2: the special stuff
    img = panel_base(230, 150)
    paste_c(img, text(T("HOW TO PLAY", "CARA MAIN"), 4, GOLD, K, shadow=SHADOW), W / 2, 18)
    paste_c(img, text(T("SPECIAL STUFF", "HAL SPESIAL"), 2, HINT, None), W / 2, 62)
    LX, RX, MAXW = 34, 478, 420
    paste(img, text(T("POWER-UPS (catch them!)", "POWER-UP (tangkap!)"), 2, GOLD, None), LX, 96)
    descs = [T("SLOW: trash falls slower", "LAMBAT: sampah melambat"),
             T("MAGNET: pulls trash in", "MAGNET: tarik sampah"),
             T("HEART: +1 life", "HATI: +1 nyawa"),
             T("SHIELD: blocks 1 mistake", "PERISAI: tahan 1 salah")]
    for i, ((_k, art), d) in enumerate(zip(POWERS, descs)):
        yy = 122 + i * 42
        paste(img, up(art, 2), LX, yy)
        paste(img, fitw(text(d, 2, WHITE, None), 396, d), LX + 40, yy + 8)
    paste(img, text(T("B3 WASTE: DON'T CATCH!", "SAMPAH B3: JANGAN TANGKAP!"), 2, (255, 120, 90, 255), None), LX, 300)
    for i, it in enumerate(ITEMS[12:]):
        paste(img, up(it["art"], 3), LX + i * 58, 324)
    lines(img, [T("Batteries, sprays, lamps", "Baterai, semprotan, lampu"),
                T("are dangerous. Let them", "berbahaya. Biarkan jatuh"),
                T("fall to the ground!", "ke tanah!"),
                T("Dodge = +5 points", "Menghindar = +5 poin")], LX, 384, maxw=MAXW)
    secs = [
        (T("COMBO", "KOMBO"), GOLD, [T("Right bins in a row:", "Benar berturut-turut:"),
                                     T("x2, x3, x4, x5 points!", "poin x2, x3, x4, x5!")]),
        (T("TRASH STORM", "BADAI SAMPAH"), (255, 120, 90, 255), [T("Every 30 sec. No mistakes", "Tiap 30 detik. Tanpa salah"),
                                                                  T("= bonus points!", "= poin bonus!")]),
        (T("CLEAN THE BEACH", "BERSIHKAN PANTAI"), (120, 230, 90, 255),
         [T("More points = cleaner", "Makin banyak poin ="), T("beach. Birds come back!", "pantai makin bersih!")]),
        (T("PAUSE", "JEDA"), (120, 190, 255, 255), [T("P key or the II button", "Tombol P atau tombol II")]),
        (T("BADGES + CARDS", "LENCANA + KARTU"), (240, 140, 200, 255), [T("Look in COLLECTION", "Lihat di menu KOLEKSI")]),
    ]
    y = 96
    for head, col, rows in secs:
        paste(img, text(head, 2, col, None), RX, y)
        y = lines(img, rows, RX, y + 24, maxw=MAXW) + 14
    save("Panel", "howto2", img, lang=True)


def make_credits():
    img = panel_base(180, 120)               # 720 x 480
    W = img.width
    paste_c(img, text(T("CREDITS", "KREDIT"), 6, GOLD, K, shadow=SHADOW), W / 2, 26)
    paste_c(img, text(T("MADE BY", "DIBUAT OLEH"), 2, HINT, None), W / 2, 104)
    rocky = [rgba(c) for c in [(255, 250, 200), (255, 235, 150), (255, 220, 110), (255, 205, 80),
                               (250, 185, 60), (240, 165, 45), (220, 140, 35), (200, 120, 30)]]
    paste_c(img, text("Rocky", 8, grad=rocky, outline=K, shadow=SHADOW), W / 2, 128)
    paste_c(img, text("7.6", 4, WHITE, K), W / 2, 216)
    paste_c(img, text("SMP Negeri 1", 4, WHITE, K), W / 2, 262)
    for x, key in zip([W / 2 - 110, W / 2, W / 2 + 110], ["recycle", "reuse", "reduce"]):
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


def make_gameover():
    labels = {1: (T("EASY MODE", "MODE MUDAH"), (120, 230, 90, 255)),
              2: (T("MEDIUM MODE", "MODE SEDANG"), (255, 190, 60, 255)),
              3: (T("HARD MODE", "MODE SULIT"), (255, 90, 90, 255))}
    red = [rgba(c) for c in [(255, 200, 160), (255, 170, 120), (255, 140, 90), (250, 110, 70),
                             (235, 85, 55), (215, 65, 45), (190, 50, 40), (165, 40, 35)]]
    PW, PH = 600, 340
    SCORE_Y, BEST_Y = 104, 150
    for d, (lab, col) in labels.items():
        for best in (False, True):
            img = panel_base(PW // 4, PH // 4)
            paste_c(img, text("GAME OVER", 6, grad=red, outline=K, shadow=SHADOW), PW / 2, 12)
            paste_c(img, text(lab, 2, col, None), PW / 2, 80)
            paste(img, text(T("SCORE", "SKOR"), 4, WHITE, K), 52, SCORE_Y)
            paste(img, text(T("BEST", "TERBAIK"), 4, GOLD, K), 52, BEST_Y)
            if best:
                t = text(T("NEW BEST!", "REKOR BARU!"), 4, GOLD, K, shadow=SHADOW)
                paste_c(img, t, PW / 2, 202)
                paste(img, up(STAR, 4), PW / 2 - t.width / 2 - 48, 200)
                paste(img, up(STAR, 4), PW / 2 + t.width / 2 + 12, 200)
            else:
                paste_c(img, text(T("Thanks for helping the Earth!", "Terima kasih sudah bantu Bumi!"), 2,
                                  (180, 230, 255, 255), None), PW / 2, 214)
            save("Panel", f"gameover{d}" + ("best" if best else ""), img, lang=True)
    GEO["go_y"] = GO_Y = 25
    top, left = GO_Y + PH / 4, -PW / 4
    GEO["go_score_digits"] = [(left + (340 + 16 + 32 * i) / 2, top - (SCORE_Y + 20) / 2) for i in range(5)]
    GEO["go_best_digits"] = [(left + (340 + 16 + 32 * i) / 2, top - (BEST_Y + 20) / 2) for i in range(5)]
    GEO["beach_badge_xy"] = (0, top - 280 / 2)


def make_paused():
    img = panel_base(150, 110)              # 600 x 440 (300 x 220 on stage)
    paste_c(img, text(T("PAUSED", "JEDA"), 6, (120, 190, 255, 255), K, shadow=SHADOW), 300, 18)
    paste_c(img, text(T("P = pause / continue", "P = jeda / lanjut"), 2, HINT, None), 300, 410)
    save("Panel", "paused", img, lang=True)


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
    save("Trash", "plus5", text("+5", 3, (140, 240, 140, 255), K, shadow=(20, 30, 60, 255)))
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


# ------------------------------------------------------- banners + pop-ups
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
    for d in (1, 2, 3):
        banner(f"stormend{d}", T(f"STORM SURVIVED! +{50 * d}", f"BADAI LEWAT! +{50 * d}"), (140, 240, 140, 255))
    for lv in (1, 2, 3, 4):
        banner(f"beach{lv}", T(f"BEACH {25 * lv}% CLEAN!", f"PANTAI {25 * lv}% BERSIH!"), (120, 230, 90, 255))
    banner("slow", T("SLOW-MO!", "GERAK LAMBAT!"), (120, 220, 255, 255))
    banner("magnet", "MAGNET!", (255, 150, 210, 255))
    banner("heart", T("+1 HEART!", "+1 NYAWA!"), (255, 140, 160, 255))
    banner("heartfull", T("HEARTS FULL! +50", "NYAWA PENUH! +50"), (255, 140, 160, 255))
    banner("shield", T("SHIELD!", "PERISAI!"), (150, 255, 180, 255))
    banner("saved", T("SHIELD SAVED YOU!", "PERISAI MELINDUNGI!"), (150, 255, 180, 255))


# ------------------------------------------------------------- badges
BADGES = [
    (("FIRST CATCH", "PERTAMA KALI"), ("Sort 1 trash right", "Pilah 1 sampah benar"), (205, 127, 50), [
        "......K", ".....KK", "K...KK.", "KK.KK..", ".KKK...", "..K....", "......."]),
    (("100 CLUB", "KLUB 100"), ("Score 100 in a game", "Skor 100 di 1 game"), (205, 127, 50), [
        "...K...", "..KKK..", "KKKKKKK", ".KKKKK.", "..KKK..", ".KK.KK.", "K.....K"]),
    (("500 CLUB", "KLUB 500"), ("Score 500 in a game", "Skor 500 di 1 game"), (255, 205, 60), [
        "...K...", "..KKK..", "KKKKKKK", ".KKKKK.", "..KKK..", ".KK.KK.", "K.....K"]),
    (("COMBO KING", "RAJA KOMBO"), ("Get a 20 streak", "Dapat 20 kombo"), (255, 150, 60), [
        "K..K..K", "KK.K.KK", "KKKKKKK", "KKKKKKK", ".......", "KKKKKKK", "......."]),
    (("STORM CHASER", "PEMBURU BADAI"), ("Survive a storm", "Lolos dari badai"), (150, 160, 200), [
        "..KK...", ".KKKKK.", "KKKKKKK", "KKKKKKK", "...K...", "..K....", ".K....."]),
    (("POWER PLAYER", "JAGO POWER-UP"), ("Use all 4 power-ups", "Pakai 4 power-up"), (120, 220, 255), [
        "....KK.", "...KK..", "..KKKK.", "....KK.", "...KK..", "..KK...", ".K....."]),
    (("B3 HERO", "PAHLAWAN B3"), ("Dodge 10 B3 items", "Hindari 10 sampah B3"), (255, 120, 60), [
        "...K...", "...K...", "...K...", "...K...", ".......", "...K...", "......."]),
    (("CLEAN BEACH", "PANTAI BERSIH"), ("Beach 100% clean", "Pantai 100% bersih"), (90, 210, 120), [
        ".......", ".KK..KK", "K..KK..", ".......", ".KK..KK", "K..KK..", "......."]),
    (("HARD SURVIVOR", "TAHAN BANTING"), ("Score 300 on Hard", "Skor 300 di Sulit"), (235, 70, 70), [
        "...K...", "..KK...", "..KKK..", ".KKKK..", ".KKKKK.", "KKKKKKK", ".KKKKK."]),
    (("COLLECTOR", "KOLEKTOR"), ("Find all 15 cards", "Temukan 15 kartu"), (200, 120, 230), [
        ".......", "KKK.KKK", "K.KKK.K", "K.KKK.K", "K.KKK.K", "KKKKKKK", "......."]),
]


def medal(col, emblem, locked=False):
    a = np.zeros((20, 18, 4), np.uint8)
    rib = (60, 110, 220, 255) if not locked else (80, 85, 100, 255)
    rib2 = (220, 60, 70, 255) if not locked else (70, 72, 88, 255)
    for y in range(0, 6):
        a[y, 4:8] = rib
        a[y, 10:14] = rib2
    c = (8.5, 11.5)
    fill = rgba(col) if not locked else (95, 98, 115, 255)
    for y in range(20):
        for x in range(18):
            if math.hypot(x - c[0], y - c[1]) <= 7.8:
                a[y, x] = shade(fill, 1.2 - 0.4 * (y - 4) / 15)
    img = add_outline(Image.fromarray(a, "RGBA"), K)
    em = grid(emblem if not locked else [
        "..KKK..", ".K...K.", ".K...K.", "KKKKKKK", "KKK.KKK", "KKK.KKK", "KKKKKKK"],
        pal(K=(40, 30, 20)) if not locked else pal())
    img.alpha_composite(em, ((img.width - 7) // 2, 10))
    return img


def make_badge_icons():
    for i, (_n, _d, col, em) in enumerate(BADGES, start=1):
        save("Badge Icon", f"badge{i}", up(medal(col, em), 2))
    save("Badge Icon", "badge_locked", up(medal((90, 90, 100), [], locked=True), 2))
    GEO["badge_icon_xy"] = [(-200 if i < 5 else 20, 64 - 42 * (i % 5)) for i in range(10)]


def make_badge_text():
    # the Badges board + the pop-up you see when you unlock one
    img = panel_base(230, 150)
    W = img.width
    paste_c(img, text(T("COLLECTION", "KOLEKSI"), 4, GOLD, K, shadow=SHADOW), W / 2, 12)
    for i, (name, desc, col, _em) in enumerate(BADGES):
        sx, sy = GEO["badge_icon_xy"][i]
        bx = int((sx + 24 + 230) * 2)
        by = int((168 - sy) * 2)
        paste(img, fitw(text(T(*name), 2, rgba(shade(rgba(col), 1.25)), None), 330, "badge name"), bx, by - 22)
        paste(img, fitw(text(T(*desc), 2, HINT, None), 330, "badge desc"), bx, by + 2)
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


# ------------------------------------------------------ trash-o-pedia
def make_cards():
    for i, it in enumerate(CARD_ITEMS, start=1):
        bg = BIN_DARK[it["bin"]]
        for hover in (False, True):
            c = rrect(32, 32, bg if not hover else shade(bg, 1.25), K, inner=BIN_COL[it["bin"]], cut=2)
            c = up(c, 4)
            paste_c(c, up(it["art"], 6), 64, 16)
            if hover:
                c = ImageOps.expand(c, 0)
            save("Card", f"card{i}" + ("_hover" if hover else ""), c)
    for hover in (False, True):
        c = up(rrect(32, 32, (50, 55, 75, 255) if not hover else (75, 80, 105, 255), K, inner=(90, 95, 120, 255),
                     cut=2), 4)
        paste_c(c, text("?", 6, (150, 155, 175, 255), K), 64, 34)
        save("Card", "locked" + ("_hover" if hover else ""), c)
    GEO["card_xy"] = [(-152 + 76 * (i % 5), 52 - 68 * (i // 5)) for i in range(15)]


def make_pedia_text():
    img = panel_base(230, 150)
    W = img.width
    paste_c(img, text(T("COLLECTION", "KOLEKSI"), 4, GOLD, K, shadow=SHADOW), W / 2, 12)
    paste_c(img, fitw(text(T("Catch trash to unlock cards. Click one to read it.",
                             "Tangkap sampah untuk buka kartu. Klik untuk baca."), 2, HINT, None), 880, "pedia hint"),
            W / 2, 572)
    save("Panel", "pedia", img, lang=True)
    for i, it in enumerate(CARD_ITEMS, start=1):
        col = BIN_COL[it["bin"]]
        img = up(rrect(200, 120, (24, 30, 58, 250), K, inner=col, cut=2), 4)        # 800 x 480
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
        img = up(rrect(180, 22, (24, 30, 58, 240), K, inner=(120, 200, 255, 255), cut=2), 4)    # 720 x 88
        paste_c(img, text(T("DID YOU KNOW?", "TAHUKAH KAMU?"), 2, GOLD, None), 360, 10)
        lines(img, T(en, id_), 360, 34, step=22, maxw=700, center=True)
        save("Fact", f"fact{i}", img, lang=True)
    GEO["facts"] = len(FACTS)


def make_beach_badges():
    cols = [(160, 150, 130), (180, 190, 120), (150, 210, 110), (120, 225, 100), (90, 235, 120)]
    for lv in range(5):
        col = rgba(cols[lv])
        t = text(T(f"BEACH {25 * lv}% CLEAN", f"PANTAI {25 * lv}% BERSIH"), 2, col, None)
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
DEFAULT_KEYS = ["left arrow", "a", "right arrow", "d", "space", "w", "1", "z", "2", "x", "p", "q"]
KEY_ACTIONS = [("MOVE LEFT", "GESER KIRI"), ("MOVE RIGHT", "GESER KANAN"), ("NEXT BIN", "TONG BERIKUT"),
               ("SWAP MINI 1", "TUKAR MINI 1"), ("SWAP MINI 2", "TUKAR MINI 2"), ("PAUSE", "JEDA")]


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
        return text_art(T("SPACE", "SPASI") if long else "SPACE", K, None)
    return text_art(name.upper(), K, None)


def make_key_boxes():
    light, low = (232, 234, 242, 255), (175, 180, 196, 255)
    for name in KEY_NAMES + ["wait"]:
        lab = text_art(T("PRESS KEY", "TEKAN..."), K, None) if name == "wait" else key_label_art(name, True)
        fill = GOLD if name == "wait" else light
        for hover in (False, True):
            b = rrect(40, 12, fill, K, lo=shade(fill, 0.78) if name == "wait" else low, lo_rows=2, cut=1)
            if hover:
                b = add_outline(b, (255, 240, 140, 255), diag=False)
            else:
                b = ImageOps.expand(b, 1, (0, 0, 0, 0))
            b = up(b, 4)
            t = up(lab, 3 if lab.width * 3 <= 148 else 2)
            paste(b, t, (b.width - t.width) // 2, 4 + (40 - t.height) // 2)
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
                cy = 204 + r * 52
                paste(img, fitw(text(T(*act), 3, WHITE, K), 400, "action"), 36, cy - 15)
            paste_c(img, fitw(text(T("Click a box, then press a key. Same key? Boxes swap.",
                                     "Klik kotak, lalu tekan tombol. Sama? Ditukar."), 2, HINT, None), 890, "hint"),
                    W / 2, 498)
        else:
            for r in range(4):
                cy = 204 + r * 68
                paste(img, fitw(text(T(*MOBILE_OPTIONS[r + 1][0]), 3, WHITE, K), 400, "option"), 36, cy - 15)
            paste_c(img, text(T("Tap a button to change it.", "Ketuk tombol untuk mengganti."), 2, HINT, None),
                    W / 2, 468)
            paste_c(img, text(T("Used when you pick MOBILE before a game.", "Dipakai saat kamu memilih MOBILE."), 2,
                              HINT, None), W / 2, 490)
        save("Panel", f"controls_{tab}", img, lang=True)
    GEO["key_box_xy"] = [(40 if i % 2 == 0 else 140, 66 - 26 * (i // 2)) for i in range(12)]


# ------------------------------------------------------------- small sprites
def make_misc():
    # music on / off button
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
    # language button
    globe = grid([
        "..KKKK..",
        ".KBGBBK.",
        "KBGGGBBK",
        "KBBGBBGK",
        "KBBBBGGK",
        "KGBBBBGK",
        ".KBBBBK.",
        "..KKKK..",
    ], pal(B=(80, 160, 240), G=(90, 200, 100)))
    for code in ("en", "id"):
        bg = rrect(26, 14, (40, 52, 96, 255), K, inner=(88, 110, 175, 255), cut=2)
        bg.alpha_composite(globe, (3, 3))
        b = up(bg, 4)
        paste(b, text(code.upper(), 3, WHITE, None), 52, 18)
        save("Lang", code, b)
    # pause button (in the top bar)
    for state in ("pause", "play"):
        for hover in (False, True):
            fill = (60, 80, 140, 255) if not hover else (90, 115, 190, 255)
            b = rrect(17, 17, fill, K, inner=(140, 170, 230, 255), cut=2)
            g = grid(["KK.KK", "WK.WK", "WK.WK", "WK.WK", "WK.WK", "KK.KK"] if state == "pause" else
                     ["K....", "WK...", "WWK..", "WWWK.", "WWK..", "WK...", "K...."], pal(W=(255, 255, 255)))
            b.alpha_composite(g, ((17 - g.width) // 2, (17 - g.height) // 2))
            save("Pause Btn", state + ("_hover" if hover else ""), up(b, 4))
    # power-up status icons (with a little timer bar)
    for key, art in POWERS:
        if key == "heart":
            continue
        levels = [None] if key == "shield" else range(1, 6)
        for n in levels:
            img = Image.new("RGBA", (32, 44), (0, 0, 0, 0))
            paste(img, up(art, 2), 0, 0)
            if n is not None:
                bar = np.zeros((4, 16, 4), np.uint8)
                bar[:, :] = K
                bar[1:3, 1:1 + n * 3] = (255, 230, 120, 255)
                paste(img, up(Image.fromarray(bar, "RGBA"), 2), 0, 34)
            save("Status", key if n is None else f"{key}{n}", img, 16, 16)
    # aura around the bin: shield bubble and magnet glow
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
    # sparkle stars
    st = [("star1", ["..W..", "..W..", "WWYWW", "..W..", "..W.."], (255, 255, 255)),
          ("star2", [".Y.", "YWY", ".Y."], (255, 230, 120))]
    for name, rows, _c in st:
        save("Sparkle", name, up(grid(rows, pal(W=(255, 255, 255), Y=(255, 214, 80))), 4))
    # red flash for mistakes
    save("Flash", "red", Image.new("RGBA", (960, 720), (255, 40, 40, 110)), 480, 360)
    # storm overlay: dark sky + rain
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
    # birds and fish for the clean beach
    b1 = grid(["K.........K", "WK.......KW", ".WK.....KW.", "..WKWWWKW..", "....KWK...."], pal(W=(250, 250, 250)))
    b2 = grid(["...........", "....KWK....", "..WKWWWKW..", ".WK.....KW.", "WK.......KW"], pal(W=(250, 250, 250)))
    save("Bird", "bird1", up(b1, 4))
    save("Bird", "bird2", up(b2, 4))
    fish = grid([
        "K....KKKKK..",
        "KK..KOOOOOK.",
        "KOKKOOOOOKWK",
        "KOOOOOOOOOOK",
        "KOKKOOOOOOK.",
        "KK..KKKKKK..",
    ], pal(O=(255, 150, 50), W=(255, 255, 255)))
    save("Fish", "fish", up(fish, 4))
    save("SFX", "blank", Image.new("RGBA", (2, 2), (0, 0, 0, 0)))


def main():
    # pictures that look the same in every language
    make_backdrops()
    make_hearts()
    make_digits()
    make_trash_plain()
    make_touch_arrows()
    make_key_caps()
    make_badge_icons()
    make_cards()
    make_misc()
    # pictures with words: English first, then Bahasa Indonesia (costume name + "@id")
    for lang, sfx in LANGS:
        CUR["lang"], CUR["sfx"] = lang, sfx
        make_bins()
        make_slots()
        make_hud()
        make_combo()
        make_buttons()
        make_title()
        make_howto()
        make_credits()
        make_gameover()
        make_paused()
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
    CUR["lang"], CUR["sfx"] = "en", ""
    GEO["items"] = [{"key": it["key"], "bin": it["bin"], "name": it["en"]} for it in ITEMS] + \
        [{"key": k, "bin": "power", "name": k} for k, _ in POWERS]
    GEO["key_names"] = KEY_NAMES
    GEO["default_keys"] = DEFAULT_KEYS
    GEO["badges"] = len(BADGES)
    with open(os.path.join(OUT, "manifest.json"), "w") as f:
        json.dump({"costumes": manifest, "geo": GEO}, f, indent=1)
    print("costumes:", sum(len(v) for v in manifest.values()))


if __name__ == "__main__":
    main()
