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
}
BIN_DARK = {
    "recycle": (30, 112, 14, 255),
    "reuse": (50, 92, 150, 255),
    "reduce": (139, 24, 26, 255),
}
BIN_TEXT = {"recycle": "RECYCLE", "reuse": "REUSE", "reduce": "REDUCE"}

manifest = {}  # sprite -> list of {name, file, cx, cy}


def save(sprite, name, img, cx=None, cy=None):
    """Save a costume. cx, cy = rotation centre in image pixels."""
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

ITEMS = [
    ("Soda Can", "SODA CAN", "recycle", soda),
    ("Plastic Bottle", "BOTTLE", "recycle", bottle),
    ("Newspaper", "NEWSPAPER", "recycle", news),
    ("Milk Carton", "CARTON", "recycle", carton),
    ("Glass Jar", "GLASS JAR", "reuse", jar),
    ("Old T-Shirt", "OLD SHIRT", "reuse", shirt),
    ("Cardboard Box", "BOX", "reuse", box),
    ("Old Tire", "OLD TIRE", "reuse", tire),
    ("Plastic Straw", "STRAW", "reduce", straw),
    ("Plastic Bag", "PLASTIC BAG", "reduce", bag),
    ("Foam Cup", "FOAM CUP", "reduce", cup),
    ("Plastic Fork", "FORK", "reduce", fork),
]
BIN_MOTTO = {"recycle": "MAKE IT NEW!", "reuse": "USE IT AGAIN!", "reduce": "USE LESS!"}

# ------------------------------------------------------------ backdrop
def make_backdrop():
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
    out = crop.resize((960, 720), Image.LANCZOS)
    save("Stage", "Sky", out.convert("RGBA"), 480, 360)


# ------------------------------------------------------------ geometry
# (all in Scratch stage pixels; kept here so build_project.py can read them)
GEO = {}


def stage_xy(bx, by):
    """bitmap (960x720, top-left origin) -> Scratch stage coordinates"""
    return bx / 2 - 240, 180 - by / 2


# ---------------------------------------------------------------- bins
def make_bins():
    S = 6  # 3 stage px per art px
    for key, can in CANS.items():
        c = up(can, S)
        lab = text(BIN_TEXT[key], 3, WHITE, K)
        pw, ph = lab.width + 16, lab.height + 10
        plate = up(rrect(pw // 2, ph // 2, BIN_DARK[key], K, cut=1), 2)
        paste(plate, lab, (plate.width - lab.width) // 2, (plate.height - lab.height) // 2 + 1)
        W = max(c.width, plate.width)
        Hh = c.height + 4 + plate.height
        img = Image.new("RGBA", (W, Hh), (0, 0, 0, 0))
        paste(img, c, (W - c.width) // 2, 0)
        paste(img, plate, (W - plate.width) // 2, c.height + 4)
        save("Bin", key, img, W // 2, c.height // 2)
    GEO["bin_half_h"] = 28 * S / 4        # stage px from centre to lid top
    GEO["bin_half_w"] = 23 * S / 4


SLOT_FILL = (40, 52, 96, 255)


def make_slots():
    # The costume fills the whole inside of the slot box in the top bar, so a
    # finger tap anywhere in the box counts as a click (good for phones).
    for key, can in CANS.items():
        c = up(can, 3)
        lab = text(BIN_TEXT[key], 2, BIN_COL[key], K)
        img = Image.new("RGBA", (128, 106), SLOT_FILL)
        paste(img, c, (128 - c.width) // 2, 0)
        paste(img, lab, (128 - lab.width) // 2, c.height + 2)
        arr = np.asarray(img).copy()
        arr[0:16, 0:12] = 0          # leave a gap so the "1" / "2" key badge in the top bar shows through
        img = Image.fromarray(arr, "RGBA")
        for spr in ("Mini Bin 1", "Mini Bin 2"):
            save(spr, key, img, 64, 54)


# ----------------------------------------------------------------- HUD
HUD_H = 132


def make_hud():
    base = Image.new("RGBA", (960, 720), (0, 0, 0, 0))
    bar = np.zeros((HUD_H, 960, 4), np.uint8)
    bar[:, :] = (24, 30, 58, 225)
    bar[HUD_H - 8:HUD_H - 4, :] = (94, 200, 255, 255)
    bar[HUD_H - 4:, :] = K
    bar[0:4, :] = (40, 50, 90, 230)
    base.alpha_composite(Image.fromarray(bar, "RGBA"), (0, 0))
    # score
    paste(base, text("SCORE", 2, GOLD), 20, 12)
    GEO["score_digits"] = [stage_xy(24 + 16 + 32 * i, 60) for i in range(5)]
    # lives
    paste(base, text("LIVES", 2, (255, 120, 140, 255)), 262, 12)
    GEO["hearts_xy"] = stage_xy(262, 62)
    arrows = grid([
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
    boxes = [(676, 6), (818, 6)]
    for i, (bx, by) in enumerate(boxes):
        frame = up(rrect(68, 57, SLOT_FILL, K, inner=(70, 90, 150, 255), cut=2), 2)
        paste(base, frame, bx, by)
        # slot sprite centre: mini can (84px tall) + label (18px) = 104 tall image
        GEO[f"slot{i + 1}_xy"] = stage_xy(bx + 68, by + 6 + 52)

    # PC look: key hints
    pc = base.copy()
    paste_c(pc, text("SWAP", 2, WHITE), 612, 14)
    paste_c(pc, up(arrows, 2), 612, 84)
    # the real key names are drawn on top by the "Key Box" sprite (they follow CONTROLS)
    GEO["hud_keys"] = {"5": stage_xy(612, 56), "7": stage_xy(boxes[0][0] + 6, boxes[0][1] + 10),
                       "9": stage_xy(boxes[1][0] + 6, boxes[1][1] + 10)}
    # MOBILE look: a big SWAP button you can tap (stage x 40..92, y 121..175)
    mob = base.copy()
    teal = (30, 165, 150, 255)
    pad = up(rrect(26, 27, teal, K, hi=shade(teal, 1.35), lo=shade(teal, 0.7), lo_rows=2, cut=2), 4)
    paste_c(pad, up(arrows, 4), pad.width / 2, 12)
    paste_c(pad, text("SWAP", 2, WHITE, None, shadow=shade(teal, 0.45)), pad.width / 2, 64)
    paste(mob, pad, 560, 10)
    GEO["swap_pad"] = (40, 92, 121, 175)      # x1, x2, y1, y2 in stage px

    diffs = [("EASY", (120, 230, 90, 255)), ("MEDIUM", (255, 190, 60, 255)), ("HARD", (255, 90, 90, 255))]
    for n, (label, col) in enumerate(diffs, start=1):
        for mode, look in (("p", pc), ("m", mob)):
            img = look.copy()
            paste(img, text(label, 2, col), 20, 96)
            save("HUD", f"hud{n}{mode}", img, 480, 360)


def make_hearts():
    full = grid([
        ".KKK.KKK.",
        "KRWRKRRRK",
        "KRWRRRRRK",
        "KRRRRRRrK",
        ".KRRRRrK.",
        "..KRRrK..",
        "...KrK...",
        "....K....",
    ], pal(R=(240, 60, 80), r=(170, 30, 50), W=(255, 200, 210)))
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
                paste(img, up(full if i < n else empty, 4), i * 40, 0)
            save("Hearts", f"h{n}of{mx}", img, 0, 16)


def make_digits():
    for d in range(10):
        img = text(str(d), 4, WHITE, K)        # 9x9 art -> 36x36 (outline pad 1)
        save("Digit", f"d{d}", img, 4 + 16, 4 + 16)


# ------------------------------------------------------------- buttons
BTN = {
    "play": ("PLAY", (60, 170, 70)),
    "howto": ("HOW TO PLAY", (60, 125, 225)),
    "credits": ("CREDITS", (240, 145, 40)),
    "back": ("< BACK", (115, 125, 150)),
    "retry": ("PLAY AGAIN", (60, 170, 70)),
    "menu": ("MAIN MENU", (60, 125, 225)),
    "controls": ("CONTROLS", (150, 90, 200)),
}
DEVICE_BTN = {
    "pc": ("PC", "KEYBOARD: ARROWS + SPACE", (60, 125, 225)),
    "mobile": ("MOBILE", "TOUCH BUTTONS ON SCREEN", (30, 165, 150)),
}
DIFF_BTN = {
    "easy": ("EASY", "SLOW + NAME TAGS + 5 HEARTS", (60, 170, 70)),
    "medium": ("MEDIUM", "FASTER TRASH + 3 HEARTS", (225, 160, 30)),
    "hard": ("HARD", "SUPER FAST + WIND + 3 HEARTS", (215, 55, 55)),
}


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


def make_buttons():
    for key, (label, col) in BTN.items():
        w = 100 if key != "back" else 72
        for hover in (False, True):
            img = button_img(w, 20, col, hover)
            t = text(label, 4, WHITE, None, shadow=shade(rgba(col), 0.45))
            paste(img, t, (img.width - t.width) // 2 + (0 if t.width % 8 == 0 else 0), 8 + 24)
            save("Button", key + ("_hover" if hover else ""), img)
    for key, (label, sub, col) in DIFF_BTN.items():
        for hover in (False, True):
            img = button_img(124, 27, col, hover)
            t = text(label, 4, WHITE, None, shadow=shade(rgba(col), 0.45))
            paste(img, t, (img.width - t.width) // 2, 8 + 16)
            s = text(sub, 2, (255, 255, 255, 255), None, shadow=None)
            stroke = text(sub, 2, shade(rgba(col), 0.4), None)
            paste(img, stroke, (img.width - s.width) // 2 + 2, 8 + 62 + 2)
            paste(img, s, (img.width - s.width) // 2, 8 + 62)
            save("Button", key + ("_hover" if hover else ""), img)
    monitor = grid([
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
    icons = {"pc": up(monitor, 4), "mobile": up(PHONE, 2)}
    for key, (label, sub, col) in DEVICE_BTN.items():
        for hover in (False, True):
            img = button_img(124, 27, col, hover)
            t = text(label, 4, WHITE, None, shadow=shade(rgba(col), 0.45))
            paste(img, t, (img.width - t.width) // 2, 8 + 16)
            ic = icons[key]
            paste(img, ic, 52, 8 + 16 + (40 - ic.height) // 2)
            paste(img, ImageOps.mirror(ic), img.width - 52 - ic.width, 8 + 16 + (40 - ic.height) // 2)
            s = text(sub, 2, (255, 255, 255, 255), None, shadow=None)
            stroke = text(sub, 2, shade(rgba(col), 0.4), None)
            paste(img, stroke, (img.width - s.width) // 2 + 2, 8 + 62 + 2)
            paste(img, s, (img.width - s.width) // 2, 8 + 62)
            save("Button", key + ("_hover" if hover else ""), img)


# ---------------------------------------------------------- title + headings
def make_title():
    green = [rgba(c) for c in [(200, 255, 140), (170, 240, 110), (140, 225, 90), (110, 205, 70),
                               (85, 185, 55), (65, 160, 45), (50, 135, 40), (40, 115, 35)]]
    blue = [rgba(c) for c in [(190, 235, 255), (150, 215, 255), (115, 195, 250), (85, 170, 240),
                              (65, 145, 225), (50, 120, 205), (40, 100, 180), (35, 85, 160)]]
    t1 = text("TRASH", 8, grad=green, outline=K, shadow=(20, 30, 60, 255))
    t2 = text("RAIN", 8, grad=blue, outline=K, shadow=(20, 30, 60, 255))
    W = t1.width + 48 + t2.width
    sub_parts = [("REDUCE", "reduce"), ("REUSE", "reuse"), ("RECYCLE", "recycle")]
    subs = [text(s, 3, shade(BIN_COL[k], 1.25), K, shadow=(20, 30, 60, 255)) for s, k in sub_parts]
    sw = sum(s.width for s in subs) + 2 * 40
    W = max(W, sw) + 8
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
    save("Title", "logo", img)
    head = text("CHOOSE DIFFICULTY", 4, WHITE, K, shadow=(20, 30, 60, 255))
    save("Title", "difficulty", head)
    save("Title", "device", text("CHOOSE YOUR DEVICE", 4, WHITE, K, shadow=(20, 30, 60, 255)))


# -------------------------------------------------------------- panels
def panel_base(w_art, h_art):
    return up(rrect(w_art, h_art, (28, 36, 68, 255), K, inner=(88, 110, 175, 255), cut=2), 4)


def keycap(label):
    w = 14 if len(label) == 1 else 8 * len(label) + 5
    cap = up(rrect(w, 14, (230, 232, 240, 255), K, lo=(170, 175, 190, 255), lo_rows=2, cut=1), 2)
    if label in ("<", ">"):
        arr = grid([
            "...K...",
            "..KK...",
            ".KKKKKK",
            "KKKKKKK",
            ".KKKKKK",
            "..KK...",
            "...K...",
        ], pal())
        if label == ">":
            arr = ImageOps.mirror(arr)
        g = up(arr, 2)
    else:
        g = text(label, 2, K, None)
    paste(cap, g, (cap.width - g.width) // 2, (cap.height - g.height) // 2 - 2)
    return cap


def make_howto():
    img = panel_base(230, 150)              # 920 x 600
    W = img.width
    paste_c(img, text("HOW TO PLAY", 4, GOLD, K, shadow=(10, 12, 30, 255)), W / 2, 18)
    paste_c(img, text("Trash is falling from the sky!", 2, WHITE, None), W / 2, 70)
    paste_c(img, text("Catch it with the RIGHT bin to help the Earth.", 2, WHITE, None), W / 2, 92)
    rows = [
        (["<", ">"], ["A", "D"], "Move the bin"),
        (["SPACE"], ["W"], "Change to the next bin"),
        (["1", "2"], ["Z", "X"], "Swap with mini bin 1 / 2"),
    ]
    y = 114
    for k1, k2, desc in rows:
        x = 120
        for k in k1:
            cap = keycap(k)
            paste(img, cap, x, y)
            x += cap.width + 4
        paste(img, text("or", 2, (180, 190, 220, 255), None), x + 6, y + 8)
        x += 46
        for k in k2:
            cap = keycap(k)
            paste(img, cap, x, y)
            x += cap.width + 4
        paste(img, text(desc, 2, WHITE, None), max(x + 22, 338), y + 8)
        y += 32
    paste(img, up(PHONE, 1), 124, y - 2)
    paste(img, text("MOBILE: hold the arrows, tap SWAP or a mini bin", 2, (150, 230, 220, 255), None), 146, y + 2)
    y += 22
    paste(img, text("Change keys + touch buttons in CONTROLS", 2, (215, 170, 255, 255), None), 146, y + 2)
    y += 24
    heart = grid([
        ".KKK.KKK.",
        "KRWRKRRRK",
        "KRWRRRRRK",
        "KRRRRRRrK",
        ".KRRRRrK.",
        "..KRRrK..",
        "...KrK...",
        "....K....",
    ], pal(R=(240, 60, 80), r=(170, 30, 50), W=(255, 200, 210)))
    paste(img, up(heart, 2), 120, y)
    paste(img, text("Wrong bin or trash hits the ground = -1 heart", 2, (255, 150, 160, 255), None), 146, y)
    # three columns with the item guide
    colw, gap, x0, y0 = 288, 8, 20, 284
    for ci, key in enumerate(["recycle", "reuse", "reduce"]):
        cx = x0 + ci * (colw + gap)
        col = up(rrect(colw // 4, 76, (20, 26, 50, 230), K, cut=2), 4)
        paste(img, col, cx, y0)
        head = up(rrect(colw // 4 - 2, 11, BIN_DARK[key], K, hi=BIN_COL[key], cut=2), 4)
        paste(img, head, cx + 4, y0 + 4)
        mini = up(CANS[key], 1)
        paste(img, up(mini, 2), cx + 12, y0 + 6)
        paste(img, text(BIN_TEXT[key], 3, WHITE, K), cx + 66, y0 + 12)
        items = [it for it in ITEMS if it[2] == key]
        for ri, (name, _tag, _b, art) in enumerate(items):
            iy = y0 + 58 + ri * 64
            paste(img, up(art, 3), cx + 6, iy)
            paste(img, text(name.upper(), 2, WHITE, None), cx + 60, iy + 16)
    save("Panel", "howto", img)


def make_credits():
    img = panel_base(180, 120)               # 720 x 480
    W = img.width
    paste_c(img, text("CREDITS", 6, GOLD, K, shadow=(10, 12, 30, 255)), W / 2, 26)
    paste_c(img, text("MADE BY", 2, (180, 190, 220, 255), None), W / 2, 104)
    rocky = [rgba(c) for c in [(255, 250, 200), (255, 235, 150), (255, 220, 110), (255, 205, 80),
                               (250, 185, 60), (240, 165, 45), (220, 140, 35), (200, 120, 30)]]
    paste_c(img, text("Rocky", 8, grad=rocky, outline=K, shadow=(10, 12, 30, 255)), W / 2, 128)
    paste_c(img, text("7.6", 4, WHITE, K), W / 2, 216)
    paste_c(img, text("SMP Negeri 1", 4, WHITE, K), W / 2, 262)
    xs = [W / 2 - 110, W / 2, W / 2 + 110]
    for x, key in zip(xs, ["recycle", "reuse", "reduce"]):
        paste_c(img, up(CANS[key], 3), x, 326)
    save("Panel", "credits", img)


def make_gameover():
    labels = {1: ("EASY MODE", (120, 230, 90, 255)), 2: ("MEDIUM MODE", (255, 190, 60, 255)),
              3: ("HARD MODE", (255, 90, 90, 255))}
    red = [rgba(c) for c in [(255, 200, 160), (255, 170, 120), (255, 140, 90), (250, 110, 70),
                             (235, 85, 55), (215, 65, 45), (190, 50, 40), (165, 40, 35)]]
    PW, PH = 600, 300
    SCORE_Y, BEST_Y = 108, 162            # top of the SCORE / BEST labels (outline included)
    for d, (lab, col) in labels.items():
        for best in (False, True):
            img = panel_base(PW // 4, PH // 4)
            paste_c(img, text("GAME OVER", 6, grad=red, outline=K, shadow=(10, 12, 30, 255)), PW / 2, 16)
            paste_c(img, text(lab, 2, col, None), PW / 2, 82)
            paste(img, text("SCORE", 4, WHITE, K), 52, SCORE_Y)
            paste(img, text("BEST", 4, GOLD, K), 52, BEST_Y)
            if best:
                star = grid([
                    "....K....",
                    "...KYK...",
                    "KKKKYKKKK",
                    ".KYYYYYK.",
                    "..KYYYK..",
                    ".KYYKYYK.",
                    "KYKK.KKYK",
                    "KK.....KK",
                ], pal(Y=(255, 214, 80)))
                t = text("NEW BEST!", 4, GOLD, K, shadow=(10, 12, 30, 255))
                paste_c(img, t, PW / 2, 226)
                paste(img, up(star, 4), PW / 2 - t.width / 2 - 48, 224)
                paste(img, up(star, 4), PW / 2 + t.width / 2 + 12, 224)
            else:
                paste_c(img, text("Thanks for helping the Earth!", 2, (180, 230, 255, 255), None), PW / 2, 238)
            save("Panel", f"gameover{d}" + ("best" if best else ""), img)
    # digit positions (stage px). Panel centre sits at stage (0, GO_Y).
    GEO["go_y"] = GO_Y = 35
    top, left = GO_Y + PH / 4, -PW / 4
    GEO["go_score_digits"] = [(left + (340 + 16 + 32 * i) / 2, top - (SCORE_Y + 20) / 2) for i in range(5)]
    GEO["go_best_digits"] = [(left + (340 + 16 + 32 * i) / 2, top - (BEST_Y + 20) / 2) for i in range(5)]


# ------------------------------------------------------- trash costumes
def make_trash():
    for name, tag, key, art in ITEMS:
        save("Trash", name, up(art, 4))
    for name, tag, key, art in ITEMS:
        a = up(art, 4)
        t = text(tag, 2, WHITE, None)
        plate = up(rrect(t.width // 2 + 6, t.height // 2 + 5, (20, 24, 44, 220), K, cut=1), 2)
        paste(plate, t, (plate.width - t.width) // 2, (plate.height - t.height) // 2)
        W = max(a.width, plate.width)
        img = Image.new("RGBA", (W, a.height + plate.height), (0, 0, 0, 0))
        paste(img, a, (W - a.width) // 2, 0)
        paste(img, plate, (W - plate.width) // 2, a.height - 4)
        save("Trash", name + " (tag)", img, W // 2, a.height // 2)
    save("Trash", "plus10", text("+10", 4, GOLD, K, shadow=(20, 30, 60, 255)))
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
    save("Trash", "miss", text("MISS!", 3, (255, 110, 110, 255), K, shadow=(20, 30, 60, 255)))


def make_tips():
    for name, tag, key, art in ITEMS:
        t1 = text(name.upper(), 3, WHITE, K)
        t2 = text(f"= {BIN_TEXT[key]}: {BIN_MOTTO[key]}", 2, shade(BIN_COL[key], 1.3), K)
        W = max(t1.width, t2.width) + 64 + 52
        W = (W + 7) // 8 * 8
        img = up(rrect(W // 4, 26, (24, 30, 58, 235), K, inner=BIN_COL[key], cut=2), 4)
        paste(img, up(art, 4), 16, 20)
        paste(img, t1, 96, 22)
        paste(img, t2, 96, 60)
        save("Tip", "tip " + name, img)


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
PAD_SIZES = {1: (24, 21), 2: (30, 26), 3: (38, 33)}          # art px (x4 = image, x2 = stage)
MOBILE_OPTIONS = {
    1: ("MOVE WITH", ["ARROWS + DRAG", "ARROWS ONLY", "DRAG ONLY"]),
    2: ("BUTTON SIZE", ["SMALL", "NORMAL", "BIG"]),
    3: ("BUTTON SPOT", ["CORNERS", "LEFT SIDE", "RIGHT SIDE"]),
    4: ("SWAP BUTTON", ["TOP BAR", "TOP + BOTTOM"]),
}


def make_touch_pads():
    """On-screen buttons for MOBILE: left, right and an optional bottom SWAP, in 3 sizes."""
    for size, (w, h) in PAD_SIZES.items():
        for pressed in (False, True):
            suffix = "_on" if pressed else ""
            fill = (90, 200, 255, 200) if pressed else (20, 26, 50, 150)
            b = rrect(w, h, fill, K, inner=(255, 255, 255, 110), cut=2)
            b.alpha_composite(ARROW_PAD, ((w - 12) // 2, (h - 10) // 2))
            save("Touch Controls", f"left{size}{suffix}", up(b, 4))
            save("Touch Controls", f"right{size}{suffix}", ImageOps.mirror(up(b, 4)))
            tfill = (110, 230, 210, 220) if pressed else (30, 165, 150, 170)
            sb = up(rrect(w, h, tfill, K, inner=(255, 255, 255, 110), cut=2), 4)
            word = text("SWAP", 2, WHITE, None, shadow=(10, 60, 55, 255))
            icon = up(SWAP_ICON, 4)
            top = (sb.height - (icon.height + 6 + word.height)) // 2
            paste_c(sb, icon, sb.width / 2, top)
            paste_c(sb, word, sb.width / 2, top + icon.height + 6)
            save("Touch Controls", f"swap{size}{suffix}", sb)
    # where every pad goes for each (spot, size): index = (spot - 1) * 3 + size
    m = 6
    lx, rx, py, sx, sy = [], [], [], [], []
    for spot in (1, 2, 3):
        for size in (1, 2, 3):
            w, h = PAD_SIZES[size][0] * 2, PAD_SIZES[size][1] * 2
            y = -180 + m + h / 2
            if spot == 1:          # corners, extra SWAP above the right arrow
                l, r = -240 + m + w / 2, 240 - m - w / 2
                s_x, s_y = r, y + h + 6
            elif spot == 2:        # both arrows on the left, SWAP bottom-right
                l = -240 + m + w / 2
                r = l + w + 6
                s_x, s_y = 240 - m - w / 2, y
            else:                  # both arrows on the right, SWAP bottom-left
                r = 240 - m - w / 2
                l = r - w - 6
                s_x, s_y = -240 + m + w / 2, y
            lx.append(l); rx.append(r); py.append(y); sx.append(s_x); sy.append(s_y)
    GEO["pads"] = {"pad lx": lx, "pad rx": rx, "pad y": py, "pad sx": sx, "pad sy": sy}


KEY_NAMES = list("abcdefghijklmnopqrstuvwxyz") + list("0123456789") + \
    ["space", "left arrow", "right arrow", "up arrow", "down arrow"]
DEFAULT_KEYS = ["left arrow", "a", "right arrow", "d", "space", "w", "1", "z", "2", "x"]
KEY_ACTIONS = ["MOVE LEFT", "MOVE RIGHT", "NEXT BIN", "SWAP MINI 1", "SWAP MINI 2"]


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


def key_label_art(name, long):
    """Dark pixel label for a key, 1 art px = 1 font px."""
    if name.endswith("arrow"):
        icon = arrow_icon(name)
        if not long:
            return icon
        word = text_art(name.split()[0].upper(), K, None)
        img = Image.new("RGBA", (icon.width + 3 + word.width, 8), (0, 0, 0, 0))
        img.alpha_composite(icon, (0, 0))
        img.alpha_composite(word, (icon.width + 3, 0))
        return img
    return text_art(name.upper(), K, None)


def make_key_boxes():
    light, low = (232, 234, 242, 255), (175, 180, 196, 255)
    for name in KEY_NAMES + ["wait"]:
        lab = text_art("PRESS KEY", K, None) if name == "wait" else key_label_art(name, True)
        fill = GOLD if name == "wait" else light
        for hover in (False, True):
            b = rrect(40, 12, fill, K, lo=shade(fill, 0.78) if name == "wait" else low, lo_rows=2, cut=1)
            if hover:
                b = add_outline(b, (255, 240, 140, 255), diag=False)
            else:
                b = ImageOps.expand(b, 1, (0, 0, 0, 0))
            b = up(b, 4)                       # 168 x 56 (= 84 x 28 on stage)
            t = up(lab, 3 if lab.width * 3 <= 148 else 2)   # label pixels are smaller than the box's
            paste(b, t, (b.width - t.width) // 2, 4 + (40 - t.height) // 2)
            save("Key Box", f"key_{name}" + ("_hover" if hover else ""), b)
        if name != "wait":
            lab = key_label_art(name, False)
            w = max(10, lab.width + 4)
            cap = rrect(w, 12, light, K, lo=low, lo_rows=1, cut=1)
            cap.alpha_composite(lab, ((w - lab.width) // 2, 2 if lab.height == 8 else 2))
            save("Key Box", f"hud_{name}", up(cap, 2))


def make_controls_panels():
    hint = (180, 190, 220, 255)
    for tab in ("pc", "mobile"):
        img = panel_base(230, 150)
        W = img.width
        paste_c(img, text("CONTROLS", 4, GOLD, K, shadow=(10, 12, 30, 255)), W / 2, 12)
        if tab == "pc":
            for col_x, lab in ((540, "KEY 1"), (740, "KEY 2")):
                paste_c(img, text(lab, 2, hint, None), col_x, 152)
            for r, act in enumerate(KEY_ACTIONS):
                cy = 208 + r * 56
                paste(img, text(act, 3, WHITE, K), 36, cy - 15)
            paste_c(img, text("Click a box, then press any key.", 2, hint, None), W / 2, 468)
            paste_c(img, text("Same key twice? The two boxes swap.", 2, hint, None), W / 2, 490)
        else:
            for r in range(4):
                cy = 204 + r * 68
                paste(img, text(MOBILE_OPTIONS[r + 1][0], 3, WHITE, K), 36, cy - 15)
            paste_c(img, text("Tap a button to change it.", 2, hint, None), W / 2, 468)
            paste_c(img, text("Used when you pick MOBILE before a game.", 2, hint, None), W / 2, 490)
        save("Panel", f"controls_{tab}", img)
    GEO["key_box_xy"] = [(40 if i % 2 == 0 else 140, 64 - 28 * (i // 2)) for i in range(10)]


def make_controls_buttons():
    tabs = {"pc": ("PC KEYS", (60, 125, 225)), "mobile": ("MOBILE", (30, 165, 150))}
    for key, (label, col) in tabs.items():
        for state in ("on", "off"):
            c = col if state == "on" else (85, 92, 120)
            for hover in (False, True):
                img = button_img(70, 14, c, hover)
                t = text(label, 3, WHITE if state == "on" else (200, 205, 220, 255), None, shadow=shade(rgba(c), 0.45))
                paste(img, t, (img.width - t.width) // 2, (img.height - t.height) // 2 - 2)
                save("Button", f"tab_{key}_{state}" + ("_hover" if hover else ""), img)
    for hover in (False, True):
        img = button_img(60, 13, (205, 80, 80), hover)
        t = text("RESET", 3, WHITE, None, shadow=(110, 30, 30, 255))
        paste(img, t, (img.width - t.width) // 2, (img.height - t.height) // 2 - 2)
        save("Button", "reset" + ("_hover" if hover else ""), img)
    tri = grid(["K...", "KK..", "KWK.", "KWWK", "KWK.", "KK..", "K..."], pal(W=(255, 255, 255)))
    for n, (_label, values) in MOBILE_OPTIONS.items():
        for vi, val in enumerate(values, start=1):
            for hover in (False, True):
                img = button_img(100, 14, (30, 165, 150), hover)
                t = text(val, 2, WHITE, None, shadow=(10, 60, 55, 255))
                paste(img, t, (img.width - t.width) // 2, (img.height - t.height) // 2 - 2)
                paste(img, up(ImageOps.mirror(tri), 2), 28, (img.height - 14) // 2 - 2)
                paste(img, up(tri, 2), img.width - 28 - 8, (img.height - 14) // 2 - 2)
                save("Button", f"opt{n}_{vi}" + ("_hover" if hover else ""), img)


def make_music_icon():
    spk = [
        "....K......",
        "...KK......",
        "KKKWK......",
        "KWWWK......",
        "KWWWK......",
        "KKKWK......",
        "...KK......",
        "....K......",
    ]
    on = [r[:6] + w for r, w in zip(spk, ["..K..", "...K.", ".K.K.", "..K.K", "..K.K", ".K.K.", "...K.", "..K.."])]
    off = [r[:6] + w for r, w in zip(spk, [".....", ".....", "K...K", ".K.K.", "..K..", ".K.K.", "K...K", "....."])]
    for name, rows in (("on", on), ("off", off)):
        rows = [r.ljust(11, ".")[:11] for r in rows]
        g = grid(rows, pal(W=(255, 255, 255)))
        if name == "off":
            arr = np.asarray(g).copy()
            arr[:, 7:][arr[:, 7:, 3] > 0] = (240, 70, 70, 255)
            g = Image.fromarray(arr, "RGBA")
        else:
            arr = np.asarray(g).copy()
            arr[:, 7:][arr[:, 7:, 3] > 0] = (255, 255, 255, 255)
            g = Image.fromarray(arr, "RGBA")
        bg = rrect(16, 14, (40, 52, 96, 255), K, inner=(88, 110, 175, 255), cut=2)
        bg.alpha_composite(g, (3, 3))
        save("Music", name, up(bg, 4))


def main():
    make_backdrop()
    make_bins()
    make_slots()
    make_hud()
    make_hearts()
    make_digits()
    make_buttons()
    make_title()
    make_howto()
    make_credits()
    make_gameover()
    make_trash()
    make_tips()
    make_music_icon()
    make_touch_pads()
    make_key_boxes()
    make_controls_panels()
    make_controls_buttons()
    GEO["key_names"] = KEY_NAMES
    GEO["default_keys"] = DEFAULT_KEYS
    GEO["items"] = [{"name": n, "tag": t, "bin": b} for n, t, b, _ in ITEMS]
    with open(os.path.join(OUT, "manifest.json"), "w") as f:
        json.dump({"costumes": manifest, "geo": GEO}, f, indent=1)
    print("costumes:", sum(len(v) for v in manifest.values()))


if __name__ == "__main__":
    main()
