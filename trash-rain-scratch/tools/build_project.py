"""Builds "Trash Rain.sb3", a Scratch 3 project.

Run after build_assets.py and build_sounds.py:
    python3 build_project.py <build_dir> <output.sb3>

The scripts below are written with a tiny helper language that mirrors
Scratch blocks one-to-one, e.g.  if_(eq(v("screen"), "menu"), show())
"""
import hashlib
import json
import os
import sys
import zipfile

BUILD = sys.argv[1] if len(sys.argv) > 1 else "build"
OUTFILE = sys.argv[2] if len(sys.argv) > 2 else "Trash Rain.sb3"
MAN = json.load(open(os.path.join(BUILD, "manifest.json")))
GEO = MAN["geo"]


# =====================================================================
#  Block helper language
# =====================================================================
class Blk:
    def __init__(self, opcode, inputs=None, fields=None, mutation=None, boolean=False):
        self.opcode = opcode
        self.inputs = inputs or {}
        self.fields = fields or {}
        self.mutation = mutation
        self.boolean = boolean


class V:      # variable reporter
    def __init__(self, name):
        self.name = name


class Menu:   # shadow menu block (costume menu, key menu ...)
    def __init__(self, opcode, field, value):
        self.opcode, self.field, self.value = opcode, field, value


class Msg:    # broadcast name
    def __init__(self, name):
        self.name = name


class Stack(list):
    pass


def S(*blocks):
    out = Stack()
    for b in blocks:
        if isinstance(b, (list, tuple)):
            out.extend(b)
        elif b is not None:
            out.append(b)
    return out


NUM, TXT = "num", "text"

# --- events
def when_flag(): return Blk("event_whenflagclicked")
def when_recv(m): return Blk("event_whenbroadcastreceived", fields={"BROADCAST_OPTION": ("msg", m)})
def when_key(k): return Blk("event_whenkeypressed", fields={"KEY_OPTION": (k, None)})
def when_clicked(): return Blk("event_whenthisspriteclicked")
def when_clone(): return Blk("control_start_as_clone")
def broadcast(m): return Blk("event_broadcast", {"BROADCAST_INPUT": Msg(m)})

# --- control
def forever(*b): return Blk("control_forever", {"SUBSTACK": S(*b)})
def repeat(n, *b): return Blk("control_repeat", {"TIMES": (NUM, n), "SUBSTACK": S(*b)})
def repeat_until(c, *b): return Blk("control_repeat_until", {"CONDITION": c, "SUBSTACK": S(*b)})
def if_(c, *b): return Blk("control_if", {"CONDITION": c, "SUBSTACK": S(*b)})
def if_else(c, a, b): return Blk("control_if_else", {"CONDITION": c, "SUBSTACK": S(*a), "SUBSTACK2": S(*b)})
def wait(s): return Blk("control_wait", {"DURATION": (NUM, s)})
def wait_until(c): return Blk("control_wait_until", {"CONDITION": c})
def create_clone(): return Blk("control_create_clone_of", {"CLONE_OPTION": Menu("control_create_clone_of_menu", "CLONE_OPTION", "_myself_")})
def delete_clone(): return Blk("control_delete_this_clone")

# --- motion
def goto(x, y): return Blk("motion_gotoxy", {"X": (NUM, x), "Y": (NUM, y)})
def setx(x): return Blk("motion_setx", {"X": (NUM, x)})
def sety(y): return Blk("motion_sety", {"Y": (NUM, y)})
def changex(d): return Blk("motion_changexby", {"DX": (NUM, d)})
def changey(d): return Blk("motion_changeyby", {"DY": (NUM, d)})
def xpos(): return Blk("motion_xposition")
def ypos(): return Blk("motion_yposition")
def rot_style(s): return Blk("motion_setrotationstyle", fields={"STYLE": (s, None)})

# --- looks
def show(): return Blk("looks_show")
def hide(): return Blk("looks_hide")
def costume(c): return Blk("looks_switchcostumeto", {"COSTUME": Menu("looks_costume", "COSTUME", c)})
def backdrop(c): return Blk("looks_switchbackdropto", {"BACKDROP": Menu("looks_backdrops", "BACKDROP", c)})
def set_size(s): return Blk("looks_setsizeto", {"SIZE": (NUM, s)})
def change_size(s): return Blk("looks_changesizeby", {"CHANGE": (NUM, s)})
def set_effect(e, v): return Blk("looks_seteffectto", {"VALUE": (NUM, v)}, {"EFFECT": (e.upper(), None)})
def change_effect(e, v): return Blk("looks_changeeffectby", {"CHANGE": (NUM, v)}, {"EFFECT": (e.upper(), None)})
def clear_effects(): return Blk("looks_cleargraphiceffects")
def front(): return Blk("looks_gotofrontback", fields={"FRONT_BACK": ("front", None)})
def back(): return Blk("looks_gotofrontback", fields={"FRONT_BACK": ("back", None)})

# --- sound
def play(s): return Blk("sound_play", {"SOUND_MENU": Menu("sound_sounds_menu", "SOUND_MENU", s)})
def play_until(s): return Blk("sound_playuntildone", {"SOUND_MENU": Menu("sound_sounds_menu", "SOUND_MENU", s)})
def set_volume(v): return Blk("sound_setvolumeto", {"VOLUME": (NUM, v)})

# --- sensing
def key(k): return Blk("sensing_keypressed", {"KEY_OPTION": Menu("sensing_keyoptions", "KEY_OPTION", k)}, boolean=True)
def touching_mouse(): return Blk("sensing_touchingobject", {"TOUCHINGOBJECTMENU": Menu("sensing_touchingobjectmenu", "TOUCHINGOBJECTMENU", "_mouse_")}, boolean=True)
def of(prop, sprite): return Blk("sensing_of", {"OBJECT": Menu("sensing_of_object_menu", "OBJECT", sprite)}, {"PROPERTY": (prop, None)})
def timer(): return Blk("sensing_timer")
def mouse_down(): return Blk("sensing_mousedown", boolean=True)
def mouse_x(): return Blk("sensing_mousex")
def mouse_y(): return Blk("sensing_mousey")

# --- operators
def add(a, b): return Blk("operator_add", {"NUM1": (NUM, a), "NUM2": (NUM, b)})
def sub(a, b): return Blk("operator_subtract", {"NUM1": (NUM, a), "NUM2": (NUM, b)})
def mul(a, b): return Blk("operator_multiply", {"NUM1": (NUM, a), "NUM2": (NUM, b)})
def div(a, b): return Blk("operator_divide", {"NUM1": (NUM, a), "NUM2": (NUM, b)})
def rand(a, b): return Blk("operator_random", {"FROM": (NUM, a), "TO": (NUM, b)})
def gt(a, b): return Blk("operator_gt", {"OPERAND1": (TXT, a), "OPERAND2": (TXT, b)}, boolean=True)
def lt(a, b): return Blk("operator_lt", {"OPERAND1": (TXT, a), "OPERAND2": (TXT, b)}, boolean=True)
def eq(a, b): return Blk("operator_equals", {"OPERAND1": (TXT, a), "OPERAND2": (TXT, b)}, boolean=True)
def and_(a, b): return Blk("operator_and", {"OPERAND1": a, "OPERAND2": b}, boolean=True)
def or_(a, b): return Blk("operator_or", {"OPERAND1": a, "OPERAND2": b}, boolean=True)
def not_(a): return Blk("operator_not", {"OPERAND": a}, boolean=True)
def join(a, b): return Blk("operator_join", {"STRING1": (TXT, a), "STRING2": (TXT, b)})
def letter(i, s): return Blk("operator_letter_of", {"LETTER": (NUM, i), "STRING": (TXT, s)})
def length(s): return Blk("operator_length", {"STRING": (TXT, s)})
def mathop(op, x): return Blk("operator_mathop", {"NUM": (NUM, x)}, {"OPERATOR": (op, None)})

# --- variables / lists
def v(name): return V(name)
def setv(name, val): return Blk("data_setvariableto", {"VALUE": (TXT, val)}, {"VARIABLE": ("var", name)})
def changev(name, val): return Blk("data_changevariableby", {"VALUE": (NUM, val)}, {"VARIABLE": ("var", name)})
def item(lst, i): return Blk("data_itemoflist", {"INDEX": (NUM, i)}, {"LIST": ("list", lst)})
def replace_item(lst, i, val): return Blk("data_replaceitemoflist", {"INDEX": (NUM, i), "ITEM": (TXT, val)}, {"LIST": ("list", lst)})
def add_to(lst, val): return Blk("data_addtolist", {"ITEM": (TXT, val)}, {"LIST": ("list", lst)})
def delete_all(lst): return Blk("data_deletealloflist", fields={"LIST": ("list", lst)})
def list_has(lst, val): return Blk("data_listcontainsitem", {"ITEM": (TXT, val)}, {"LIST": ("list", lst)}, boolean=True)
def length_of(lst): return Blk("data_lengthoflist", fields={"LIST": ("list", lst)})
def mod(a, b): return Blk("operator_mod", {"NUM1": (NUM, a), "NUM2": (NUM, b)})


class Proto:  # custom block prototype ("My Blocks"), no inputs
    def __init__(self, name, warp):
        self.name, self.warp = name, warp


def define(name, warp=True):
    """'define <name>' hat. warp=True is 'Run without screen refresh'."""
    return Blk("procedures_definition", {"custom_block": Proto(name, warp)})


def call(name, warp=True):
    return Blk("procedures_call", mutation={"tagName": "mutation", "children": [], "proccode": name,
                                            "argumentids": "[]", "warp": "true" if warp else "false"})


# =====================================================================
#  Serialiser
# =====================================================================
class Target:
    def __init__(self, name, is_stage=False):
        self.name = name
        self.is_stage = is_stage
        self.vars = {}      # name -> (id, value)
        self.lists = {}
        self.scripts = []   # (stack, comment)
        self.blocks = {}
        self.comments = {}
        self.n = 0
        self.start = {}     # starting position / visibility shown in the editor

    def var(self, name, value=0):
        self.vars[name] = (f"{self.name}-var-{name}".replace(" ", "_"), value)

    def list(self, name, values):
        self.lists[name] = (f"{self.name}-list-{name}".replace(" ", "_"), values)

    def script(self, *blocks, comment=None):
        self.scripts.append((S(*blocks), comment))


STAGE = None
BROADCASTS = {}


def msg_id(name):
    if name not in BROADCASTS:
        BROADCASTS[name] = "msg-" + name.replace(" ", "_")
    return BROADCASTS[name]


def find_var(t, name, kind="var"):
    table = "lists" if kind == "list" else "vars"
    if name in getattr(t, table):
        return getattr(t, table)[name][0]
    if name in getattr(STAGE, table):
        return getattr(STAGE, table)[name][0]
    raise KeyError(f"{kind} '{name}' not defined for {t.name}")


ID_COUNTER = [0]


def new_id(t):
    ID_COUNTER[0] += 1
    return f"{t.name.replace(' ', '')[:4]}_{ID_COUNTER[0]}"


def prim(kind, value):
    if kind == NUM:
        return [4, str(value)]
    return [10, str(value)]


def ser_input(t, parent_id, kind_val):
    # returns the JSON input array
    if isinstance(kind_val, Stack):
        return [2, ser_stack(t, kind_val, parent_id)] if kind_val else None
    if isinstance(kind_val, Msg):
        return [1, [11, kind_val.name, msg_id(kind_val.name)]]
    if isinstance(kind_val, Proto):
        sid = new_id(t)
        t.blocks[sid] = {"opcode": "procedures_prototype", "next": None, "parent": parent_id, "inputs": {},
                         "fields": {}, "shadow": True, "topLevel": False,
                         "mutation": {"tagName": "mutation", "children": [], "proccode": kind_val.name,
                                      "argumentids": "[]", "argumentnames": "[]", "argumentdefaults": "[]",
                                      "warp": "true" if kind_val.warp else "false"}}
        return [1, sid]
    if isinstance(kind_val, Menu):
        sid = new_id(t)
        t.blocks[sid] = {"opcode": kind_val.opcode, "next": None, "parent": parent_id, "inputs": {},
                         "fields": {kind_val.field: [kind_val.value, None]}, "shadow": True, "topLevel": False}
        return [1, sid]
    if isinstance(kind_val, Blk):              # boolean slot
        return [2, ser_block(t, kind_val, parent_id)]
    kind, val = kind_val
    if isinstance(val, V):
        return [3, [12, val.name, find_var(t, val.name)], prim(kind, "" if kind == TXT else 0)]
    if isinstance(val, Blk):
        bid = ser_block(t, val, parent_id)
        if val.boolean:
            return [2, bid]
        return [3, bid, prim(kind, "" if kind == TXT else 0)]
    return [1, prim(kind, val)]


def ser_block(t, b, parent_id, top=False):
    bid = new_id(t)
    entry = {"opcode": b.opcode, "next": None, "parent": parent_id, "inputs": {}, "fields": {},
             "shadow": False, "topLevel": top}
    t.blocks[bid] = entry
    for name, val in b.inputs.items():
        if isinstance(val, Menu) and isinstance(val.value, (Blk, V)):
            # reporter dropped into a menu slot -> keep a shadow underneath
            sid = new_id(t)
            t.blocks[sid] = {"opcode": val.opcode, "next": None, "parent": bid, "inputs": {},
                             "fields": {val.field: [default_menu(val), None]}, "shadow": True, "topLevel": False}
            if isinstance(val.value, V):
                entry["inputs"][name] = [3, [12, val.value.name, find_var(t, val.value.name)], sid]
            else:
                entry["inputs"][name] = [3, ser_block(t, val.value, bid), sid]
            continue
        arr = ser_input(t, bid, val)
        if arr is not None:
            entry["inputs"][name] = arr
    for name, (val, extra) in b.fields.items():
        if val == "msg":
            entry["fields"][name] = [extra, msg_id(extra)]
        elif val == "var":
            entry["fields"][name] = [extra, find_var(t, extra)]
        elif val == "list":
            entry["fields"][name] = [extra, find_var(t, extra, "list")]
        else:
            entry["fields"][name] = [val, extra]
    if b.mutation:
        entry["mutation"] = b.mutation
    return bid


def default_menu(m):
    return {"looks_costume": FIRST_COSTUME.get("cur", ""), "sound_sounds_menu": "", "looks_backdrops": "Sky",
            "sensing_keyoptions": "space"}.get(m.opcode, "")


FIRST_COSTUME = {}


def ser_stack(t, stack, parent_id, top=False, x=0, y=0):
    first = prev = None
    for i, b in enumerate(stack):
        bid = ser_block(t, b, prev if prev else parent_id, top=(top and i == 0))
        if top and i == 0:
            t.blocks[bid]["x"], t.blocks[bid]["y"] = x, y
        if prev:
            t.blocks[prev]["next"] = bid
        else:
            first = bid
        prev = bid
    return first


def count_blocks(stack):
    n = 0
    for b in stack:
        n += 1
        for val in b.inputs.values():
            if isinstance(val, Stack):
                n += count_blocks(val) + 1
    return n


def serialise(t):
    FIRST_COSTUME["cur"] = t.costumes[0]["name"] if t.costumes else ""
    y = 0
    for i, (stack, comment) in enumerate(t.scripts):
        x = 0
        first = ser_stack(t, stack, None, top=True, x=x, y=y)
        if comment:
            cid = f"{t.name.replace(' ', '')}_comment{i}"
            t.comments[cid] = {"blockId": first, "x": x + 520, "y": y, "width": 320, "height": 120,
                               "minimized": False, "text": comment}
        y += count_blocks(stack) * 46 + 90
    return t.blocks


# =====================================================================
#  Assets
# =====================================================================
ASSETS = {}   # md5ext -> bytes


def add_asset(path):
    data = open(path, "rb").read()
    md5 = hashlib.md5(data).hexdigest()
    ext = path.rsplit(".", 1)[1]
    ASSETS[f"{md5}.{ext}"] = data
    return md5, ext


# ---- Saving memory. Scratch turns every bitmap costume into a picture in graphics memory (plus a copy for
# "touching" checks) as soon as the project loads, even costumes that are never shown. With ~1,750 costumes that
# was almost 1 GB, too much for phones. Two fixes:
#  1. Every costume is cropped to its visible pixels (the rotation centre moves with it, so nothing moves).
#  2. Big costumes of sprites that show only one or two costumes at a time (menus, cards, quiz...) become SVG
#     costumes that hold the same PNG. Scratch only draws an SVG costume into graphics memory the first time it
#     is shown. They are padded to 513 wide, so Scratch never draws them sharper than the PNG itself.
#     Small costumes stay bitmaps: every SVG costume costs the browser about 0.3 MB and a few ms to load.
LAZY_SPRITES = {"Panel", "Card Info", "Quiz", "HUD", "Fact", "Tip", "Button", "Answer", "Banner", "Map Node",
                "Badge Pop", "Title", "Salju", "Bubble", "Card", "Shop Item", "Status", "Combo", "HUD Label",
                "Clean Badge", "Badge Icon"}
LAZY_MIN_PIXELS = 37500        # 0.15 MB in graphics memory
_PACKED = {}


def pack_costume(path, cx, cy, lazy):
    import base64
    import io
    from PIL import Image
    key = (path, cx, cy, lazy)
    if key in _PACKED:
        return _PACKED[key]
    img = Image.open(path).convert("RGBA")
    box = img.getchannel("A").getbbox()
    if box is None:
        box, lazy = (0, 0, 2, 2), False                     # empty costume: a tiny clear bitmap
    l, t, r, b = box
    l, t = l - l % 2, t - t % 2                             # keep whole stage pixels
    r, b = r + r % 2, b + b % 2
    crop = img.crop((l, t, r, b))
    lazy = lazy and crop.width * crop.height >= LAZY_MIN_PIXELS
    if (l, t, r, b) == (0, 0, img.width, img.height):
        png = open(path, "rb").read()
    else:
        buf = io.BytesIO()
        crop.save(buf, "PNG", optimize=True)
        png = buf.getvalue()
    cx, cy = cx - l, cy - t
    if not lazy:
        md5 = hashlib.md5(png).hexdigest()
        ASSETS[f"{md5}.png"] = png
        res = {"bitmapResolution": 2, "dataFormat": "png", "assetId": md5, "md5ext": f"{md5}.png",
               "rotationCenterX": cx, "rotationCenterY": cy}
    else:
        w, h = crop.width // 2, crop.height // 2            # SVG units = stage pixels
        vw, vh = w, h
        if 128 < max(w, h) < 513:                           # padding goes on the right / bottom
            if w >= h:
                vw = 513
            else:
                vh = 513
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" version="1.1" '
               f'width="{vw}" height="{vh}" viewBox="0 0 {vw} {vh}">'
               f'<image x="0" y="0" width="{w}" height="{h}" preserveAspectRatio="none" image-rendering="pixelated" '
               f'style="image-rendering:crisp-edges;image-rendering:pixelated" '
               f'xlink:href="data:image/png;base64,{base64.b64encode(png).decode()}"/></svg>').encode()
        md5 = hashlib.md5(svg).hexdigest()
        ASSETS[f"{md5}.svg"] = svg
        res = {"bitmapResolution": 1, "dataFormat": "svg", "assetId": md5, "md5ext": f"{md5}.svg",
               "rotationCenterX": cx / 2, "rotationCenterY": cy / 2}
    _PACKED[key] = res
    return res


def costumes_for(sprite, only=None):
    out = []
    for c in MAN["costumes"][sprite]:
        if only and c["name"] not in only:
            continue
        out.append({"name": c["name"], **pack_costume(os.path.join(BUILD, c["file"]), c["cx"], c["cy"],
                                                      sprite in LAZY_SPRITES)})
    return out


def sound(name):
    import wave
    path = os.path.join(BUILD, "sounds", name + ".wav")
    with wave.open(path) as w:
        n, rate = w.getnframes(), w.getframerate()
    md5, ext = add_asset(path)
    return {"name": name, "assetId": md5, "dataFormat": "wav", "format": "", "rate": rate,
            "sampleCount": n, "md5ext": f"{md5}.{ext}"}


# =====================================================================
#  The game
# =====================================================================
BIN_Y = -108
LID_Y = BIN_Y + GEO["bin_half_h"]          # top of the bin's lid
CATCH_Y = LID_Y + 12                        # trash centre must pass this line
CATCH_W = 36                                # how far from the bin centre still counts
GROUND_Y = -150
SPAWN_Y = 140                               # hidden behind the top bar
ITEMS = GEO["items"]                        # 1-16 normal trash, 17-19 B3 waste, 20-23 power-ups
N_NORMAL = GEO["n_normal"]
N_CARDS = N_NORMAL + 3
POWER_FIRST = N_CARDS + 1
N_BADGES = GEO["badges"]
STORM_EVERY = 30                            # seconds between trash storms
STORM_LENGTH = 6                            # seconds a storm lasts
BOSS_Y = 60
SANTA_Y = 68                                # Santa's flying height (lower in the boss level)
PLACES = [lv["key"] for lv in GEO["levels"]]
N_STORY = GEO["story_pages"]                # story intro pages
N_END = GEO["ending_pages"]                 # ending pages (+1 page: THE END)
STORY = {  # one value per story level (5 = boss)
    "lv speed": [1.6, 2.0, 2.3, 2.6, 1.5], "lv ramp": [0.002, 0.0025, 0.003, 0.003, 0.001],
    "lv delay": [1.9, 1.7, 1.5, 1.35, 1.3], "lv min delay": [1.1, 1.0, 0.9, 0.8, 0.6],
    "lv wind": [0, 1.2, 0, 1.5, 0], "lv hazard": [6, 8, 12, 10, 12], "lv storms": [0, 1, 1, 1, 0],
    "lv target": [250, 350, 450, 550, 0], "lv time": [120, 120, 120, 120, 150],
}


def move(n): return Blk("motion_movesteps", {"STEPS": (NUM, n)})
def glide(secs, x, y): return Blk("motion_glidexy", {"SECS": (NUM, secs), "X": (NUM, x), "Y": (NUM, y)})
def when_stage_clicked(): return Blk("event_whenstageclicked")
def point_towards(sp): return Blk("motion_pointtowards", {"TOWARDS": Menu("motion_pointtowards_menu", "TOWARDS", sp)})
def touching(sp): return Blk("sensing_touchingobject", {"TOUCHINGOBJECTMENU": Menu("sensing_touchingobjectmenu",
                                                                                   "TOUCHINGOBJECTMENU", sp)}, boolean=True)
def stop_all_sounds(): return Blk("sound_stopallsounds")
def point(d): return Blk("motion_pointindirection", {"DIRECTION": (NUM, d)})
def next_costume(): return Blk("looks_nextcostume")
def stop_this(): return Blk("control_stop", fields={"STOP_OPTION": ("this script", None)},
                            mutation={"tagName": "mutation", "children": [], "hasnext": "false"})
def sound_effect(e, val): return Blk("sound_seteffectto", {"VALUE": (NUM, val)}, {"EFFECT": (e, None)})
def round_(x): return Blk("operator_round", {"NUM": (NUM, x)})
def item_num(lst, val): return Blk("data_itemnumoflist", {"ITEM": (TXT, val)}, {"LIST": ("list", lst)})
def floor_(x): return mathop("floor", x)
def abs_(x): return mathop("abs", x)


def L(name):
    """costume name in the chosen language ('lang sfx' is "" for English, "@id" for Bahasa Indonesia)"""
    return join(name, v("lang sfx"))


def sfx(name):
    return [setv("sfx", name), broadcast("Play SFX")]


def say(key, mood):
    return [setv("salju says", key), setv("salju mood", mood), broadcast("Salju Say")]


def is_screen(name):
    return eq(v("screen"), name)


def scene():
    """the story screens: intro, a level's scene, the ending"""
    return any_of(is_screen("story"), is_screen("ending"), is_screen("lvstory"))


def go_screen(name):
    return [setv("screen", name), broadcast("Update Screen")]


def running():
    return eq(v("paused"), 0)


def mode_is(*modes):
    out = eq(v("mode"), modes[0])
    for m in modes[1:]:
        out = or_(out, eq(v("mode"), m))
    return out


def two_players():
    return mode_is("coop", "versus")


def boss_level():
    return and_(eq(v("mode"), "story"), eq(v("level"), 5))


def make_clone_with(**local):
    out = [setv(k.replace("_", " "), val) for k, val in local.items()]
    return out + [setv("clone?", 1), create_clone(), setv("clone?", 0)]


def any_of(*conds):
    out = conds[0]
    for c in conds[1:]:
        out = or_(out, c)
    return out


# ------------------------------------------------------------- Stage
stage = Target("Stage", is_stage=True)
STAGE = stage
for name, val in [("screen", "menu"), ("mode", "endless"), ("level", 1), ("place", 1), ("score", 0), ("score 2", 0),
                  ("lives", 3), ("max lives", 3), ("use hearts", 1), ("difficulty", 1),
                  ("bin", "recycle"), ("slot 1", "reuse"), ("slot 2", "reduce"), ("slot 3", "compost"),
                  ("bin 2", "reuse"), ("fall speed", 2),
                  ("spawn delay", 1.5), ("wind", 0), ("tip", "soda"), ("music", 1), ("best", 0),
                  ("new best?", 0), ("base speed", 2), ("speed ramp", 0.003), ("base delay", 1.5),
                  ("min delay", 0.8), ("bin speed", 7), ("hazard chance", 6), ("storms", 1), ("goal", 700),
                  ("has timer", 0), ("time left", 0), ("mobile", 0),
                  ("waiting for key", 0), ("move style", 1), ("pad size", 2), ("pad spot", 1), ("swap spot", 1),
                  ("pad left", 0), ("pad right", 0), ("pad swap", 0), ("drag dir", 0),
                  ("lang", "en"), ("lang sfx", ""), ("paused", 0), ("combo", 0), ("mult", 1), ("combo 2", 0),
                  ("mult 2", 1), ("slow timer", 0), ("magnet timer", 0), ("shield", 0), ("time scale", 1),
                  ("storm", 0), ("storm timer", STORM_EVERY), ("storm left", 0), ("storm hurt", 0),
                  ("storm won", 0), ("clean level", 4), ("clean target", 0), ("fx x", 0), ("fx y", 0),
                  ("banner", "go"), ("badge", 1), ("badge cooldown", 0), ("fact", 1), ("sfx", "Click"),
                  ("card", 1), ("power", "slow"), ("power index", 1), ("total sorted", 0), ("b3 dodged", 0),
                  ("compost sorted", 0), ("quiz right", 0), ("boss beaten", 0), ("last time", 0), ("dt", 0),
                  ("result", ""), ("stars earned", 0), ("coins", 0), ("coins earned", 0),
                  ("boss health", 100), ("boss angry", 0), ("quiz on", 0), ("quiz n", 1), ("quiz pick", 0),
                  ("skin", 1), ("hat", 1), ("spark", 1), ("music level", 3), ("sfx level", 5),
                  ("salju says", "great"), ("salju mood", "happy"), ("tut event", ""), ("tut kind", 1),
                  ("tut x", 0), ("tut catch", ""), ("tutorial done", 0),
                  ("bin min x", -196), ("bin max x", 196), ("tip time", -99),
                  ("story page", 1), ("drop x", 0), ("sky busy", 0), ("sleigh out", 0), ("track", ""),
                  ("want", "Music")]:
    stage.var(name, val)
stage.list("item keys", [it["key"] for it in ITEMS])
stage.list("trash bins", [it["bin"] for it in ITEMS])
stage.list("bin order", GEO["bins"])
stage.list("places", PLACES)
stage.list("story faces", ["happy", "sad", "scared", "sad", "talk", "happy"])
stage.list("ending faces", ["happy", "happy", "happy", "talk", "happy"])
stage.list("story poses", ["wave", "sad", "sad", "sad", "stand", "wave"])
stage.list("ending poses", ["stand", "wave", "wave", "wave", "wave"])
stage.list("best scores", [0, 0, 0, 0, 0])        # easy, medium, hard, time attack, co-op
stage.list("keybinds", GEO["default_keys"])       # 2 keys each: left, right, next, mini 1, mini 2, mini 3, pause
stage.list("key names", GEO["key_names"])
for lname, vals in GEO["pads"].items():
    stage.list(lname, [round(x, 1) for x in vals])
for lname, vals in STORY.items():
    stage.list(lname, vals)
stage.list("stars", [0, 0, 0, 0, 0])
stage.list("pedia", [0] * N_CARDS)
stage.list("badges", [0] * N_BADGES)
stage.list("power used", [0, 0, 0, 0])
stage.list("quiz answers", GEO["quiz_answers"])
for cat in ("skin", "hat", "spark"):
    names = {"skin": GEO["skins_shop"], "hat": GEO["hats_shop"], "spark": GEO["sparks_shop"]}[cat]
    stage.list(f"{cat} names", names)
    stage.list(f"{cat} price", GEO["shop_prices"][cat])
    stage.list(f"{cat} owned", [1] + [0] * (len(names) - 1))
stage.list("skin sfx", ["" if n == "classic" else " " + n for n in GEO["skins_shop"]])

stage.script(
    when_flag(),
    setv("music", 1), setv("difficulty", 1), setv("paused", 0), setv("quiz on", 0),
    if_else(eq(v("lang"), "id"), [setv("lang sfx", "@id")], [setv("lang sfx", "")]),
    backdrop("Village"), setv("place", 1), setv("clean level", 4),
    setv("track", ""),
    *go_screen("menu"),
    broadcast("Volume"),
    comment="Green flag: show the main menu (the music starts from 'Update Screen').")
stage.script(when_recv("Play Music"), forever(play_until(v("track"))),
             comment="Plays the carol in 'track' over and over.")
stage.script(
    when_flag(),
    forever(set_volume(mul(mul(v("music"), mul(v("music level"), 20)), sub(1, mul(v("paused"), 0.6))))),
    comment="Music volume = SETTINGS level x on/off (M or speaker button). Quieter while paused.")
stage.script(when_key("m"),
             if_(and_(eq(v("waiting for key"), 0), not_(list_has("keybinds", "m"))),
                 setv("music", sub(1, v("music")))))
stage.script(when_recv("Update Screen"),
             if_(not_(or_(is_screen("playing"), is_screen("gameover"))),
                 if_else(is_screen("lvstory"),
                         [backdrop(item("places", v("level"))), setv("place", v("level")), setv("clean level", 0)],
                         [backdrop("Village"), setv("place", 1), setv("clean level", 4)])),
             if_(not_(is_screen("gameover")),
                 if_else(and_(is_screen("playing"), boss_level()), [setv("want", "Music Deck")],
                         [if_else(is_screen("ending"), [setv("want", "Music Merry")], [setv("want", "Music")])]),
                 if_(not_(eq(v("want"), v("track"))), setv("track", v("want")), stop_all_sounds(),
                     broadcast("Play Music"))),
             comment="Menus show the snowy village; a level's scene shows that place. Music: Jingle Bells, "
                     "Deck the Halls for the boss and We Wish You a Merry Christmas for the ending.")
stage.script(when_recv("Toggle Pause"),
             if_(and_(is_screen("playing"), eq(v("quiz on"), 0)),
                 setv("paused", sub(1, v("paused"))), broadcast("Pause Changed"), *sfx("Pause")))
stage.script(
    when_recv("Power Up"),
    replace_item("power used", v("power index"), 1),
    if_(eq(v("power"), "slow"), setv("slow timer", 5), setv("banner", "slow")),
    if_(eq(v("power"), "magnet"), setv("magnet timer", 6), setv("banner", "magnet")),
    if_(eq(v("power"), "heart"),
        if_else(and_(eq(v("use hearts"), 1), lt(v("lives"), v("max lives"))),
                [changev("lives", 1), setv("banner", "heart")],
                [changev("score", 50), setv("banner", "heartfull")])),
    if_(eq(v("power"), "shield"), setv("shield", 1), setv("banner", "shield")),
    broadcast("Banner"), *sfx("Power Up"), *say("power", "happy"),
    comment="Power-ups: SLOW = 5 s slow motion, MAGNET = 6 s, HEART = +1 life, SHIELD = next mistake is free.")


def params(speed, ramp, delay, mindelay, wind, binspeed, hazard):
    return [setv("base speed", speed), setv("speed ramp", ramp), setv("base delay", delay),
            setv("min delay", mindelay), setv("wind", wind), setv("bin speed", binspeed), setv("hazard chance", hazard)]


def story_param(name):
    return item(name, v("level"))


mode_setup = [
    setv("has timer", 0), setv("storms", 1), setv("goal", 700), setv("use hearts", 1), setv("place", 1),
    if_(eq(v("mode"), "endless"),
        if_(eq(v("difficulty"), 1), *params(1.5, 0.002, 2.0, 1.1, 0, 7, 6), setv("max lives", 5)),
        if_(eq(v("difficulty"), 2), *params(2.2, 0.003, 1.5, 0.8, 0, 8, 9), setv("max lives", 3)),
        if_(eq(v("difficulty"), 3), *params(3.0, 0.004, 1.1, 0.55, 2, 9, 12), setv("max lives", 3))),
    if_(eq(v("mode"), "story"),
        setv("place", v("level")),
        setv("base speed", story_param("lv speed")), setv("speed ramp", story_param("lv ramp")),
        setv("base delay", story_param("lv delay")), setv("min delay", story_param("lv min delay")),
        setv("wind", story_param("lv wind")), setv("hazard chance", story_param("lv hazard")),
        setv("storms", story_param("lv storms")), setv("goal", story_param("lv target")),
        setv("bin speed", 8), setv("max lives", 3), setv("has timer", 1), setv("time left", story_param("lv time"))),
    if_(eq(v("mode"), "time"), *params(2.2, 0.003, 1.4, 0.7, 0, 8, 9),
        setv("storms", 0), setv("has timer", 1), setv("time left", 60), setv("use hearts", 0)),
    if_(eq(v("mode"), "zen"), *params(1.3, 0.001, 2.0, 1.4, 0, 7, 5), setv("storms", 0), setv("use hearts", 0)),
    if_(eq(v("mode"), "coop"), *params(2.2, 0.003, 1.4, 0.75, 0, 8, 9), setv("max lives", 5)),
    if_(eq(v("mode"), "versus"), *params(2.2, 0.003, 1.3, 0.7, 0, 8, 9),
        setv("storms", 0), setv("has timer", 1), setv("time left", 90), setv("use hearts", 0)),
    if_(eq(v("mode"), "tutorial"), *params(1.3, 0, 99, 99, 0, 7, 0), setv("storms", 0), setv("use hearts", 0)),
    if_(eq(v("use hearts"), 0), setv("max lives", 3)),
]

storm_logic = if_else(
    eq(v("storm"), 0),
    [changev("storm timer", sub(0, v("dt"))),
     if_(lt(v("storm timer"), 0),
         setv("storm", 1), setv("storm left", STORM_LENGTH), setv("storm hurt", 0),
         broadcast("Storm Start"), setv("banner", "storm"), broadcast("Banner"), *sfx("Storm Warning"),
         *say("storm", "scared"))],
    [changev("storm left", sub(0, v("dt"))),
     if_(lt(v("storm left"), 0),
         setv("storm", 0), setv("storm timer", STORM_EVERY), broadcast("Storm End"),
         if_(eq(v("storm hurt"), 0),
             changev("score", mul(50, v("difficulty"))), setv("storm won", 1),
             setv("banner", join("stormend", v("difficulty"))), broadcast("Banner"), *sfx("Lights Up")),
         broadcast("Quiz Start"))])

clean_logic = [
    if_else(boss_level(),
            [setv("clean target", floor_(div(sub(100, v("boss health")), 25)))],
            [setv("clean target", floor_(div(mul(4, add(v("score"), v("score 2"))), v("goal"))))]),
    if_(gt(v("clean target"), 4), setv("clean target", 4)),
    if_(gt(v("clean target"), v("clean level")),
        setv("clean level", v("clean target")), broadcast("Lights Up"),
        if_(lt(v("clean level"), 4), setv("banner", join("beach", v("clean level"))), broadcast("Banner"),
            *sfx("Lights Up"),
            if_else(eq(v("clean level"), 2), say("family2", "happy"), say("clean", "happy")))),
]

end_checks = [
    if_(and_(eq(v("use hearts"), 1), lt(v("lives"), 1)),
        if_else(eq(v("mode"), "story"), [setv("result", "fail")], [setv("result", "over")])),
    if_(and_(eq(v("has timer"), 1), lt(v("time left"), 0.01)),
        setv("time left", 0),
        if_(eq(v("mode"), "story"), setv("result", "fail")),
        if_(eq(v("mode"), "time"), setv("result", "timeup")),
        if_(eq(v("mode"), "versus"),
            if_else(gt(v("score"), v("score 2")), [setv("result", "p1win")],
                    [if_else(lt(v("score"), v("score 2")), [setv("result", "p2win")], [setv("result", "draw")])]))),
    if_(and_(eq(v("mode"), "story"), lt(v("level"), 5)),
        if_(not_(lt(v("score"), v("goal"))), setv("result", "clear"), setv("banner", "cleanall"), broadcast("Banner"))),
    if_(and_(boss_level(), lt(v("boss health"), 1)),
        setv("result", "clear"), setv("boss beaten", 1), setv("banner", "bossdown"), broadcast("Banner"),
        broadcast("Boss Down")),
]

stage.script(
    when_recv("Start Game"),
    setv("score", 0), setv("score 2", 0), setv("combo", 0), setv("mult", 1), setv("combo 2", 0), setv("mult 2", 1),
    setv("slow timer", 0), setv("magnet timer", 0), setv("shield", 0), setv("time scale", 1),
    setv("storm", 0), setv("storm timer", STORM_EVERY), setv("storm left", 0), setv("clean level", 0),
    setv("badge cooldown", 0), setv("paused", 0), setv("quiz on", 0), setv("result", ""), setv("coins earned", 0),
    setv("boss health", 100), setv("boss angry", 0), setv("tut event", ""), setv("sky busy", 0), setv("sleigh out", 0),
    setv("bin", "recycle"), setv("slot 1", "reuse"), setv("slot 2", "reduce"), setv("slot 3", "compost"),
    setv("bin 2", "reuse"),
    *mode_setup,
    setv("lives", v("max lives")),
    setv("fall speed", v("base speed")), setv("spawn delay", v("base delay")),
    backdrop(item("places", v("place"))), setv("last time", timer()),
    *sfx("Start"),
    *go_screen("playing"),
    if_else(eq(v("mode"), "story"), [setv("banner", join("level", v("level")))], [setv("banner", "go")]),
    if_(not_(eq(v("mode"), "tutorial")), broadcast("Banner")),
    if_(eq(v("mode"), "tutorial"), broadcast("Tutorial Run")),
    if_(boss_level(), *say("boss", "scared")),
    repeat_until(not_(eq(v("result"), "")),
                 setv("dt", sub(timer(), v("last time"))), setv("last time", timer()),
                 if_(gt(v("dt"), 0.2), setv("dt", 0.2)),
                 if_(running(),
                     setv("fall speed", add(v("base speed"), mul(add(v("score"), v("score 2")), v("speed ramp")))),
                     setv("spawn delay", sub(v("base delay"), mul(add(v("score"), v("score 2")), 0.002))),
                     if_(boss_level(), setv("spawn delay", sub(v("base delay"), mul(sub(100, v("boss health")), 0.007)))),
                     if_(lt(v("spawn delay"), v("min delay")), setv("spawn delay", v("min delay"))),
                     if_else(gt(v("slow timer"), 0),
                             [changev("slow timer", sub(0, v("dt"))), setv("time scale", 0.5)],
                             [setv("time scale", 1)]),
                     if_(gt(v("magnet timer"), 0), changev("magnet timer", sub(0, v("dt")))),
                     if_(eq(v("storms"), 1), storm_logic),
                     if_(eq(v("has timer"), 1), changev("time left", sub(0, v("dt")))),
                     *clean_logic,
                     if_(not_(eq(v("mode"), "tutorial")),
                         if_else(gt(v("badge cooldown"), 0), [changev("badge cooldown", sub(0, v("dt")))],
                                 [call("check badges")])),
                     *end_checks),
                 wait(0)),
    if_(eq(v("result"), "tutdone"),
        setv("tutorial done", 1), *go_screen("menu"), setv("banner", "tutdone"), broadcast("Banner"), stop_this()),
    if_(eq(v("result"), "quit"),
        if_(eq(v("mode"), "zen"), changev("coins", floor_(div(v("score"), 10)))), *go_screen("menu"), stop_this()),
    # show the last banner for a moment, frozen
    setv("paused", 1), wait(1),
    if_(and_(and_(eq(v("result"), "clear"), eq(v("mode"), "story")), lt(v("level"), 5)),
        *say("santa", "happy"), broadcast("Santa Deliver"), wait(3.2)),
    setv("paused", 0),
    setv("coins earned", floor_(div(add(v("score"), v("score 2")), 10))),
    if_(eq(v("result"), "clear"),
        setv("stars earned", 1),
        if_(gt(v("lives"), 1), setv("stars earned", 2)),
        if_(gt(v("lives"), 2), setv("stars earned", 3)),
        if_(gt(v("stars earned"), item("stars", v("level"))), replace_item("stars", v("level"), v("stars earned"))),
        changev("coins earned", mul(10, v("stars earned"))),
        if_(eq(v("level"), 5), changev("coins earned", 50))),
    changev("coins", v("coins earned")),
    setv("new best?", 0),
    if_(mode_is("endless", "time", "coop"),
        if_(eq(v("mode"), "endless"), setv("best", v("difficulty"))),
        if_(eq(v("mode"), "time"), setv("best", 4)),
        if_(eq(v("mode"), "coop"), setv("best", 5)),
        if_(gt(v("score"), item("best scores", v("best"))),
            replace_item("best scores", v("best"), v("score")), setv("new best?", 1)),
        setv("best", item("best scores", v("best")))),
    if_else(or_(eq(v("new best?"), 1), eq(v("result"), "clear")),
            [*sfx("New Best")], [*sfx("Game Over")]),
    setv("fact", rand(1, GEO["facts"])),
    setv("screen", "gameover"), setv("storm", 0),
    broadcast("Update Screen"),
    repeat(N_BADGES, call("check badges")),
    comment="The game itself. Every frame (unless paused): speed up with the score, count down power-ups "
            "(timers are in seconds: 'dt' = time since the last frame), run storms, clean the place, check "
            "badges and see if the game is over ('result'). Then it pays coins and shows the results.")

stars_total = add(add(add(add(item("stars", 1), item("stars", 2)), item("stars", 3)), item("stars", 4)), item("stars", 5))
BADGE_RULES = [
    gt(v("total sorted"), 0),                                          # 1 first catch
    gt(v("score"), 99),                                                # 2 100 club
    gt(v("score"), 499),                                               # 3 500 club
    or_(gt(v("combo"), 19), gt(v("combo 2"), 19)),                     # 4 combo king
    eq(v("storm won"), 1),                                             # 5 storm chaser
    not_(list_has("power used", 0)),                                   # 6 power player
    gt(v("b3 dodged"), 9),                                             # 7 B3 hero
    and_(eq(v("clean level"), 4), or_(is_screen("playing"), is_screen("gameover"))),   # 8 clean beach
    and_(and_(eq(v("mode"), "endless"), eq(v("difficulty"), 3)), gt(v("score"), 299)),  # 9 hard survivor
    not_(list_has("pedia", 0)),                                        # 10 collector
    eq(stars_total, 15),                                               # 11 star hunter
    eq(v("boss beaten"), 1),                                           # 12 boss beater
    and_(eq(v("mode"), "coop"), gt(v("score"), 299)),                  # 13 teamwork
    gt(v("quiz right"), 4),                                            # 14 quiz whiz
    gt(v("compost sorted"), 24),                                       # 15 compost champ
]
stage.script(
    define("check badges"),
    *[if_(and_(eq(item("badges", i), 0), rule),
          replace_item("badges", i, 1), setv("badge", i), setv("badge cooldown", 2.5),
          broadcast("Badge Unlocked"), stop_this())
      for i, rule in enumerate(BADGE_RULES, start=1)],
    comment="Gives at most one new badge at a time (the game waits 2.5 s before checking again).")

# ---- quiz after a storm
def story_next():
    return [if_(is_screen("story"),
                changev("story page", 1),
                if_else(gt(v("story page"), N_STORY), [*go_screen("map")], [broadcast("Story Page")])),
            if_(and_(is_screen("ending"), lt(v("story page"), N_END + 1)),
                changev("story page", 1), broadcast("Story Page")),
            if_(is_screen("lvstory"),
                changev("story page", 1),
                if_else(gt(v("story page"), 2), [setv("mode", "story"), broadcast("Start Game")],
                        [broadcast("Story Page")]))]


stage.script(when_recv("Story Next"), *story_next(),
             comment="STORY scenes: each click shows the next page. The sprites act out every page "
                     "(Santa, the Junk Sleigh, Salju, the family, the lights and the trash).")
stage.script(when_stage_clicked(), if_(scene(), broadcast("Story Next")))
stage.script(when_key("space"), if_(scene(), broadcast("Story Next")))
stage.script(
    when_recv("Quiz Start"),
    wait(1.7), wait_until(or_(running(), not_(is_screen("playing")))),
    if_(and_(mode_is("endless", "story", "coop"), and_(is_screen("playing"), eq(v("result"), ""))),
        setv("quiz n", rand(1, len(GEO["quiz_answers"]))), setv("quiz pick", 0), setv("quiz on", 1), setv("paused", 1),
        broadcast("Quiz Show")),
    comment="After each Blizzard the game pauses for a quick 3-answer quiz.")
stage.script(
    when_recv("Quiz Answer"),
    if_else(eq(v("quiz pick"), item("quiz answers", v("quiz n"))),
            [changev("score", 50), changev("quiz right", 1), setv("banner", "correct"), *sfx("Combo Up")],
            [setv("banner", "wrongans"), *sfx("Locked")]),
    broadcast("Banner"), broadcast("Quiz Reveal"),
    wait(1.4),
    setv("quiz on", 0), setv("paused", 0), setv("last time", timer()), broadcast("Quiz End"))

# ---- the tutorial (Salju teaches you)


def tut_step(bubble_pc, bubble_mobile=None):
    if bubble_mobile is None:
        return [setv("tut event", ""), *say(bubble_pc, "talk")]
    return [setv("tut event", ""),
            if_else(eq(v("mobile"), 1), say(bubble_mobile, "talk"), say(bubble_pc, "talk"))]


def tut_spawn(kind):
    return [setv("tut kind", kind), setv("tut catch", ""), broadcast("Spawn One")]


def tut_catch(bubble, kind, good):
    """show a bubble, drop one item, repeat until the player does the right thing"""
    return [*tut_step(bubble), setv("tut catch", ""),
            repeat_until(eq(v("tut catch"), good),
                         wait(1), *tut_spawn(kind),
                         wait_until(not_(eq(v("tut catch"), ""))),
                         if_(not_(eq(v("tut catch"), good)), *say("retry", "sad"), wait(2.4), *say(bubble, "talk")))]


stage.script(
    when_recv("Tutorial Run"),
    wait(0.5),
    *tut_step("t1"), wait_until(eq(v("tut event"), "next")),
    *tut_step("t2p", "t2m"), setv("tut x", of("x position", "Bin")),
    wait_until(gt(abs_(sub(of("x position", "Bin"), v("tut x"))), 40)), *say("great", "happy"), wait(1),
    *tut_catch("t3", 1, "correct"), *say("great", "happy"), wait(1),
    *tut_step("t4p", "t4m"), setv("tut event", ""),
    wait_until(or_(eq(v("tut event"), "swapped"), eq(v("tut event"), "mini"))),
    *say("great", "happy"), wait(1),
    setv("bin", "recycle"), setv("slot 1", "reuse"), setv("slot 2", "reduce"), setv("slot 3", "compost"),
    *tut_catch("t5", 13, "correct"), *say("great", "happy"), wait(1),
    *tut_step("t6p", "t6m"), wait_until(eq(v("tut event"), "mini")), *say("great", "happy"), wait(1),
    *tut_catch("t7", 17, "b3dodged"), *say("great", "happy"), wait(1),
    *tut_catch("t8", POWER_FIRST + 3, "power"), wait(1.2),
    *tut_step("t9"), wait_until(eq(v("tut event"), "next")),
    setv("result", "tutdone"),
    comment="TUTORIAL: Salju explains each control and waits until you've tried it. Items are dropped "
            "one at a time with the 'Spawn One' message.")
stage.costumes = costumes_for("Stage")
stage.sounds = [sound("Music"), sound("Music Deck"), sound("Music Merry")]

# ------------------------------------------------------------- SFX (plays sounds for everyone)
sfxspr = Target("SFX")
sfxspr.script(when_recv("Play SFX"), play(v("sfx")),
              comment="Other sprites set 'sfx' to a sound name and broadcast Play SFX.")
sfxspr.script(when_recv("Click"), play("Click"))
sfxspr.script(when_recv("Volume"), set_volume(mul(v("sfx level"), 20)))
sfxspr.costumes = costumes_for("SFX")
sfxspr.sounds = [sound(s) for s in ["Click", "Start", "Game Over", "New Best", "Power Up", "Shield Break", "Dodge",
                                    "Storm Warning", "Combo Up", "Lights Up", "Pause", "Locked", "Swap"]]

# ------------------------------------------------------------- Trash
trash = Target("Trash")
for n in ["clone?", "deco?", "kind", "key", "category", "fall", "phase", "checked?", "roll", "new mult", "pitch",
          "catcher", "d1", "d2", "target bin", "m"]:
    trash.var(n, 0)
bin_x = of("x position", "Bin")
bin2_x = of("x position", "Bin 2")
tags_shown = or_(and_(eq(v("mode"), "endless"), eq(v("difficulty"), 1)), mode_is("zen", "tutorial"))
versus_p2 = and_(eq(v("mode"), "versus"), eq(v("catcher"), 2))


def spawn(deco):
    return [setv("deco?", deco), setv("clone?", 1), create_clone(), setv("clone?", 0)]


def fade_and_delete(dy):
    return [front(), repeat(12, changey(dy), change_effect("ghost", 8)), delete_clone()]


def hurt(sound_name, popup, miss=False):
    penalty = [] if miss else [
        if_(mode_is("time", "versus"),
            if_else(versus_p2, [changev("score 2", -10), if_(lt(v("score 2"), 0), setv("score 2", 0))],
                    [changev("score", -10), if_(lt(v("score"), 0), setv("score", 0))]),
            setv("popup", "minus10"))]
    return [setv("tip", v("key")), setv("tip time", timer()), broadcast("Show Tip"), point(90),
            set_effect("brightness", 0),
            if_else(eq(v("shield"), 1),
                    [setv("shield", 0), setv("banner", "saved"), broadcast("Banner"), *sfx("Shield Break"),
                     costume(L("block"))],
                    [if_else(versus_p2, [setv("combo 2", 0), setv("mult 2", 1)], [setv("combo", 0), setv("mult", 1)]),
                     setv("popup", popup),
                     if_(eq(v("use hearts"), 1), changev("lives", -1), if_(eq(v("storm"), 1), setv("storm hurt", 1))),
                     *penalty,
                     if_(not_(eq(v("mode"), "tutorial")), broadcast("Ouch")),
                     play(sound_name), costume(v("popup"))])] + fade_and_delete(1)


def correct():
    return [if_else(versus_p2,
                    [changev("combo 2", 1), setv("new mult", add(1, floor_(div(v("combo 2"), 5))))],
                    [changev("combo", 1), setv("new mult", add(1, floor_(div(v("combo"), 5))))]),
            if_(gt(v("new mult"), 5), setv("new mult", 5)),
            if_else(versus_p2, [setv("m", v("mult 2")), setv("mult 2", v("new mult"))],
                    [setv("m", v("mult")), setv("mult", v("new mult"))]),
            if_(gt(v("new mult"), v("m")),
                setv("banner", join("combo", v("new mult"))), broadcast("Banner"), *sfx("Combo Up"),
                *say("awesome", "happy")),
            if_else(versus_p2, [changev("score 2", mul(10, v("new mult")))], [changev("score", mul(10, v("new mult")))]),
            changev("total sorted", 1),
            if_(eq(v("category"), "compost"), changev("compost sorted", 1)),
            replace_item("pedia", v("kind"), 1),
            if_(boss_level(), changev("boss health", -4), broadcast("Boss Hit")),
            if_(eq(v("sleigh out"), 1),
                if_else(versus_p2, [if_(eq(mod(v("combo 2"), 3), 0), broadcast("Throw Snowball"))],
                        [if_(eq(mod(v("combo"), 3), 0), broadcast("Throw Snowball"))])),
            setv("tut catch", "correct"),
            setv("fx x", xpos()), setv("fx y", ypos()), broadcast("Sparkle"),
            if_else(eq(v("catcher"), 2), [broadcast("Caught 2")], [broadcast("Caught")]),
            setv("pitch", mul(12, v("new mult"))), sound_effect("PITCH", mul(v("pitch"), 4)), play("Correct"),
            costume(join("plus", mul(10, v("new mult")))), point(90), set_effect("ghost", 0)] + fade_and_delete(2)


trash.var("popup", "wrong")
trash.var("from santa", 0)
trash.var("from sleigh", 0)
trash.script(when_flag(), hide(), setv("clone?", 0), rot_style("all around"), point(90))
trash.script(when_recv("Volume"), set_volume(mul(v("sfx level"), 20)))
trash.script(
    when_recv("Update Screen"),
    if_else(eq(v("clone?"), 0),
            [if_else(is_screen("playing"),
                     [if_(not_(eq(v("mode"), "tutorial")),
                          wait(0.8),
                          repeat_until(not_(is_screen("playing")),
                                       wait_until(running()),
                                       setv("roll", rand(1, 100)),
                                       if_else(and_(boss_level(), lt(v("roll"), 6)),
                                               [setv("kind", rand(POWER_FIRST, POWER_FIRST + 3))],
                                               [if_else(lt(v("roll"), add(6, v("hazard chance"))),
                                                        [setv("kind", rand(N_NORMAL + 1, N_CARDS))],
                                                        [setv("kind", rand(1, N_NORMAL))])]),
                                       if_(boss_level(), goto(add(of("x position", "Boss"), rand(-24, 24)), BOSS_Y - 26),
                                           if_(lt(xpos(), sub(v("bin min x"), 9)), setx(sub(v("bin min x"), 9))),
                                           if_(gt(xpos(), add(v("bin max x"), 9)), setx(add(v("bin max x"), 9)))),
                                       spawn(0),
                                       wait(div(div(v("spawn delay"), v("time scale")), add(1, v("storm"))))))],
                     [if_(not_(or_(is_screen("gameover"), scene())),
                          forever(setv("kind", rand(1, N_NORMAL)), spawn(1), wait(div(rand(6, 12), 10))))])],
            [if_else(eq(v("deco?"), 1), [if_(is_screen("playing"), delete_clone())], [delete_clone()])]),
    comment="The hidden Trash sprite is a spawner: a few % B3 waste (more on harder levels), the rest "
            "Christmas trash; 2x faster during a Blizzard. The Junk Sleigh drops trash from above. Power-up "
            "ornaments come from Santa (see 'Santa Drop'). On the menus it drops see-through trash.")
trash.script(
    when_recv("Santa Drop"),
    if_(and_(eq(v("clone?"), 0), is_screen("playing")),
        setv("kind", rand(POWER_FIRST, POWER_FIRST + 3)), setv("from santa", 1), spawn(0), setv("from santa", 0)),
    comment="Santa flew over and dropped a present: one of the 4 power-up ornaments.")
def sleigh_spawn(kind):
    """the hidden spawner jumps under the Junk Sleigh and drops one thing from there"""
    return [goto(add(of("x position", "Boss"), rand(-16, 16)), sub(of("y position", "Boss"), 22)),
            if_(lt(xpos(), sub(v("bin min x"), 9)), setx(sub(v("bin min x"), 9))),
            if_(gt(xpos(), add(v("bin max x"), 9)), setx(add(v("bin max x"), 9))),
            setv("kind", kind), setv("from sleigh", 1), spawn(0), setv("from sleigh", 0)]


trash.script(when_recv("Junk Drop"), if_(and_(eq(v("clone?"), 0), is_screen("playing")), *sleigh_spawn(rand(1, N_NORMAL))),
             comment="The Junk Sleigh throws trash out as it flies over.")
trash.script(when_recv("Present Back"),
             if_(and_(eq(v("clone?"), 0), is_screen("playing")), *sleigh_spawn(rand(POWER_FIRST, POWER_FIRST + 3))),
             comment="A snowball hit the Junk Sleigh: it drops a present it stole (a power-up ornament).")
trash.script(
    when_recv("Spawn One"),
    if_(eq(v("clone?"), 0),
        setv("kind", v("tut kind")),
        setv("tut x", add(bin_x, mul(sub(mul(rand(0, 1), 2), 1), rand(70, 110)))),
        if_(gt(v("tut x"), 190), setv("tut x", sub(v("tut x"), 220))),
        if_(lt(v("tut x"), -190), setv("tut x", add(v("tut x"), 220))),
        spawn(0)),
    comment="Tutorial: drop exactly one chosen item a little away from the bin.")
trash.script(
    when_clone(),
    setv("key", item("item keys", v("kind"))),
    setv("category", item("trash bins", v("kind"))),
    clear_effects(), point(90),
    if_else(eq(v("deco?"), 1),
            [costume(v("key")), goto(rand(-230, 230), 200), set_effect("ghost", 45),
             setv("fall", div(rand(8, 16), 10)), show(),
             repeat_until(lt(ypos(), -175), changey(sub(0, v("fall")))),
             delete_clone()],
            [if_else(and_(tags_shown, lt(v("kind"), POWER_FIRST)),
                     [costume(join(join(v("key"), " tag"), v("lang sfx")))], [costume(v("key"))]),
             if_else(eq(v("from santa"), 1),
                     [goto(v("drop x"), sub(of("y position", "Santa"), 20))],
                     [if_(and_(not_(boss_level()), eq(v("from sleigh"), 0)),
                          if_else(eq(v("mode"), "tutorial"), [goto(v("tut x"), SPAWN_Y)],
                                  [goto(rand(sub(v("bin min x"), 9), add(v("bin max x"), 9)), SPAWN_Y)]))]),
             setv("fall", mul(v("fall speed"), div(rand(90, 110), 100))),
             if_(eq(v("category"), "power"), setv("fall", mul(v("fall"), 0.75))),
             setv("phase", rand(0, 359)), setv("checked?", 0), show(),
             repeat_until(
                 not_(is_screen("playing")),
                 if_(running(),
                     changey(sub(0, mul(v("fall"), v("time scale")))),
                     if_(gt(v("wind"), 0),
                         changex(mul(v("wind"), mathop("sin", add(v("phase"), mul(ypos(), 2))))),
                         if_(not_(eq(v("category"), "b3")),
                             if_(lt(xpos(), sub(v("bin min x"), 18)), setx(sub(v("bin min x"), 18))),
                             if_(gt(xpos(), add(v("bin max x"), 18)), setx(add(v("bin max x"), 18))))),
                     if_(and_(gt(v("magnet timer"), 0), lt(ypos(), 90)),
                         if_else(eq(v("category"), "b3"),
                                 [if_else(lt(xpos(), bin_x), [changex(-2.5)], [changex(2.5)])],
                                 [changex(mul(sub(bin_x, xpos()), 0.08))])),
                     if_(eq(v("category"), "b3"),
                         set_effect("brightness", mul(30, mod(round_(mul(timer(), 5)), 2)))),
                     if_(and_(eq(v("checked?"), 0), lt(ypos(), CATCH_Y)),
                         setv("checked?", 1),
                         setv("d1", abs_(sub(xpos(), bin_x))),
                         if_else(two_players(), [setv("d2", abs_(sub(xpos(), bin2_x)))], [setv("d2", 999)]),
                         if_else(lt(v("d2"), v("d1")),
                                 [setv("catcher", 2), setv("d1", v("d2")), setv("target bin", v("bin 2"))],
                                 [setv("catcher", 1), setv("target bin", v("bin"))]),
                         if_(lt(v("d1"), CATCH_W),
                             if_else(eq(v("category"), "power"),
                                     [setv("power", v("key")), setv("power index", sub(v("kind"), N_CARDS)),
                                      setv("tut catch", "power"),
                                      broadcast("Power Up"), setv("fx x", xpos()), setv("fx y", ypos()),
                                      broadcast("Sparkle"), delete_clone()],
                                     [if_else(eq(v("category"), "b3"),
                                              [replace_item("pedia", v("kind"), 1), setv("tut catch", "b3caught"),
                                               *say("b3", "scared")] + hurt("B3 Alarm", "wrong"),
                                              [if_else(eq(v("category"), v("target bin")), correct(),
                                                       [setv("tut catch", "wrong"), *say("oops", "sad")]
                                                       + hurt("Wrong", "wrong"))])]))),
                     if_(lt(ypos(), GROUND_Y),
                         setv("catcher", 1),
                         if_else(eq(v("category"), "power"),
                                 [setv("tut catch", "powermiss"), delete_clone()],
                                 [if_else(eq(v("category"), "b3"),
                                          [replace_item("pedia", v("kind"), 1), changev("b3 dodged", 1),
                                           setv("tut catch", "b3dodged"),
                                           if_(not_(eq(v("mode"), "versus")), changev("score", 5)),
                                           *sfx("Dodge"), point(90),
                                           set_effect("brightness", 0), costume(L("safe"))] + fade_and_delete(1),
                                          [setv("tut catch", "miss"), *say("miss", "sad")]
                                          + hurt("Miss", L("miss"), miss=True))]))))]),
    comment="One piece of falling trash. It checks which bin is under it (2 bins in 2-player modes). "
            "Right bin: combo + points (and damages the boss). Wrong bin / B3 caught / dropped: lose a heart, "
            "or points in Time Attack and Versus. B3 waste on the ground = +5. Power-ups: any bin.")
trash.costumes = costumes_for("Trash")
trash.sounds = [sound(s) for s in ["Correct", "Wrong", "Miss", "B3 Alarm"]]

# ------------------------------------------------------------- Sparkle
sparkle = Target("Sparkle")
sparkle.var("clone?", 0)
sparkle.script(when_flag(), hide(), setv("clone?", 0))
sparkle.script(
    when_recv("Sparkle"),
    if_(eq(v("clone?"), 0),
        goto(v("fx x"), v("fx y")),
        repeat(8, point(rand(0, 359)), costume(join(item("spark names", v("spark")), rand(1, 2))),
               setv("clone?", 1), create_clone(), setv("clone?", 0))),
    comment="Little stars that fly out when you sort something right (colour from the SHOP).")
sparkle.script(when_clone(), front(), show(),
               repeat(10, move(4), change_effect("ghost", 10)), delete_clone())
sparkle.costumes = costumes_for("Sparkle")
sparkle.sounds = []

# ------------------------------------------------------------- Bins
binspr = Target("Bin")
binspr.var("temp", "")
for n in ["held next", "held 1", "held 2", "held 3", "held pause", "squash"]:
    binspr.var(n, 0)


def bound(slot):
    return key(item("keybinds", slot))


def tap_action(a, b, held, message, extra=None):
    cond = or_(bound(a), bound(b)) if extra is None else or_(or_(bound(a), bound(b)), extra)
    return if_else(cond, [if_(eq(v(held), 0), broadcast(message)), setv(held, 1)], [setv(held, 0)])


def bin_costume(bin_var, squash_var):
    skin = item("skin sfx", v("skin"))
    return if_else(gt(v(squash_var), 0),
                   [changev(squash_var, -1), costume(L(join(join(v(bin_var), skin), " squash")))],
                   [costume(L(join(v(bin_var), skin)))])


def next_in_order(var):
    return setv(var, item("bin order", add(mod(item_num("bin order", v(var)), 4), 1)))


binspr.script(when_flag(), hide(), rot_style("don't rotate"))
binspr.script(
    when_recv("Update Screen"),
    if_else(is_screen("playing"),
            [set_size(100), if_else(two_players(), [goto(-100, BIN_Y)], [goto(0, BIN_Y)]), show(), setv("squash", 0),
             setv("held next", 1), setv("held 1", 1), setv("held 2", 1), setv("held 3", 1), setv("held pause", 1),
             repeat_until(not_(is_screen("playing")),
                          tap_action(13, 14, "held pause", "Toggle Pause"),
                          if_(running(),
                              if_else(two_players(),
                                      [if_(key("a"), changex(sub(0, v("bin speed")))),
                                       if_(key("d"), changex(v("bin speed"))),
                                       if_else(key("w"), [if_(eq(v("held next"), 0), next_in_order("bin"),
                                                              *sfx("Swap")), setv("held next", 1)],
                                               [setv("held next", 0)])],
                                      [if_(or_(or_(bound(1), bound(2)),
                                               or_(eq(v("pad left"), 1), eq(v("drag dir"), -1))),
                                           changex(sub(0, v("bin speed")))),
                                       if_(or_(or_(bound(3), bound(4)),
                                               or_(eq(v("pad right"), 1), eq(v("drag dir"), 1))),
                                           changex(v("bin speed"))),
                                       tap_action(5, 6, "held next", "Swap Next"),
                                       tap_action(7, 8, "held 1", "Swap 1"),
                                       tap_action(9, 10, "held 2", "Swap 2"),
                                       tap_action(11, 12, "held 3", "Swap 3")]),
                              if_(lt(xpos(), v("bin min x")), setx(v("bin min x"))),
                              if_(gt(xpos(), v("bin max x")), setx(v("bin max x")))),
                          bin_costume("bin", "squash"))],
            [hide()]),
    comment="Player 1's bin. In 1-player games the keys come from the 'keybinds' list (CONTROLS): "
            "1-2 left, 3-4 right, 5-6 next bin, 7-12 swap mini 1/2/3, 13-14 pause. In 2-player games P1 uses "
            "A / D to move and W to change bin.")


def swap_script(slot):
    return [when_recv(f"Swap {slot}"),
            if_(and_(running(), not_(two_players())),
                setv("temp", v("bin")), setv("bin", v(f"slot {slot}")), setv(f"slot {slot}", v("temp")),
                setv("tut event", "mini"), *sfx("Swap"), set_size(85), repeat(5, change_size(3)))]


for s_ in (1, 2, 3):
    binspr.script(*swap_script(s_), comment="The main bin and this mini bin trade places." if s_ == 1 else None)
binspr.script(
    when_recv("Swap Next"),
    if_(and_(running(), not_(two_players())),
        setv("temp", v("bin")), setv("bin", v("slot 1")), setv("slot 1", v("slot 2")), setv("slot 2", v("slot 3")),
        setv("slot 3", v("temp")), setv("tut event", "swapped"),
        *sfx("Swap"), set_size(85), repeat(5, change_size(3))),
    comment="Next bin: every bin moves one place along (main <- mini 1 <- mini 2 <- mini 3 <- main).")
binspr.script(when_recv("Caught"), setv("squash", 4))
binspr.costumes = costumes_for("Bin")
binspr.sounds = []

bin2 = Target("Bin 2")
for n in ["held next", "squash"]:
    bin2.var(n, 0)
bin2.script(when_flag(), hide(), rot_style("don't rotate"))
bin2.script(
    when_recv("Update Screen"),
    if_else(and_(is_screen("playing"), two_players()),
            [goto(100, BIN_Y), show(), setv("squash", 0), setv("held next", 1),
             repeat_until(not_(is_screen("playing")),
                          if_(running(),
                              if_(key("left arrow"), changex(sub(0, v("bin speed")))),
                              if_(key("right arrow"), changex(v("bin speed"))),
                              if_else(key("up arrow"), [if_(eq(v("held next"), 0), next_in_order("bin 2"), *sfx("Swap")),
                                                        setv("held next", 1)], [setv("held next", 0)]),
                              if_(lt(xpos(), -196), setx(-196)),
                              if_(gt(xpos(), 196), setx(196))),
                          bin_costume("bin 2", "squash"))],
            [hide()]),
    comment="Player 2's bin (2-player games): arrow keys to move, up arrow to change bin.")
bin2.script(when_recv("Caught 2"), setv("squash", 4))
bin2.costumes = costumes_for("Bin 2")
bin2.sounds = []

ptag = Target("Player Tag")
ptag.var("clone?", 0)
ptag.var("who", 1)
ptag.script(when_flag(), hide(), setv("clone?", 0))
ptag.script(
    when_recv("Update Screen"),
    if_else(eq(v("clone?"), 1), [delete_clone()],
            [if_(and_(is_screen("playing"), two_players()), *make_clone_with(who=1), *make_clone_with(who=2))]))
ptag.script(
    when_clone(),
    costume(join("p", v("who"))), show(),
    forever(if_else(eq(v("who"), 1), [goto(bin_x, -52)], [goto(bin2_x, -52)])))
ptag.costumes = costumes_for("Player Tag")
ptag.sounds = []

# ------------------------------------------------------------- Aura (shield bubble / magnet glow)
aura = Target("Aura")
aura.script(when_flag(), hide())
aura.script(
    when_recv("Update Screen"),
    if_else(is_screen("playing"),
            [repeat_until(not_(is_screen("playing")),
                          goto(bin_x, BIN_Y),
                          if_else(eq(v("shield"), 1), [costume("shield"), show()],
                                  [if_else(gt(v("magnet timer"), 0), [costume("magnet"), show()], [hide()])]))],
            [hide()]),
    comment="Bubble around the bin while you have a SHIELD, pink ring while the MAGNET works.")
aura.costumes = costumes_for("Aura")
aura.sounds = []

# ------------------------------------------------------------- Mini bins (3)
minis = []
for slot in (1, 2, 3):
    t = Target(f"Mini Bin {slot}")
    x, y = GEO[f"slot{slot}_xy"]
    t.script(when_flag(), hide())
    t.script(
        when_recv("Update Screen"),
        if_else(and_(is_screen("playing"), not_(two_players())),
                [goto(round(x), round(y)), set_size(100), show(),
                 repeat_until(not_(is_screen("playing")), costume(L(v(f"slot {slot}"))))],
                [hide()]),
        comment=f"Small picture of the bin waiting in slot {slot}. Click / tap it to swap." if slot == 1 else None)
    t.script(when_clicked(), if_(and_(is_screen("playing"), running()), broadcast(f"Swap {slot}")))
    for m in (f"Swap {slot}", "Swap Next"):
        t.script(when_recv(m), set_effect("brightness", 40), repeat(5, change_effect("brightness", -8)))
    t.costumes = costumes_for(f"Mini Bin {slot}")
    t.sounds = []
    minis.append(t)

# ------------------------------------------------------------- HUD + labels
hud = Target("HUD")
SX1, SX2, SY1, SY2 = GEO["swap_pad"]
hud.script(when_flag(), hide(), goto(0, 0))
hud.script(
    when_recv("Update Screen"),
    if_else(is_screen("playing"),
            [if_else(two_players(), [costume(L("hud2p"))],
                     [if_else(eq(v("use hearts"), 1),
                              [if_else(eq(v("mobile"), 1), [costume(L("hudm"))], [costume(L("hudp"))])],
                              [if_else(eq(v("mobile"), 1), [costume(L("hudm_nh"))], [costume(L("hudp_nh"))])])]),
             goto(0, 0), show()],
            [hide()]),
    comment="Top bar. PC shows key hints, MOBILE shows a big SWAP button, 2 players get their own bar.")
hud.script(
    when_clicked(),
    if_(and_(and_(and_(is_screen("playing"), running()), not_(two_players())),
             and_(and_(gt(mouse_x(), SX1), lt(mouse_x(), SX2)), and_(gt(mouse_y(), SY1), lt(mouse_y(), SY2)))),
        broadcast("Swap Next")))
hud.script(when_recv("Ouch"), repeat(2, changex(3), wait(0.03), changex(-6), wait(0.03), changex(3)), goto(0, 0))
hud.costumes = costumes_for("HUD")
hud.sounds = []

hudlabel = Target("HUD Label")
lx, ly = GEO["hud_label_xy"]
hudlabel.script(when_flag(), hide())
hudlabel.script(
    when_recv("Update Screen"),
    if_else(is_screen("playing"),
            [goto(lx, ly), show(),
             if_(eq(v("mode"), "endless"),
                 if_(eq(v("difficulty"), 1), costume(L("easy"))), if_(eq(v("difficulty"), 2), costume(L("medium"))),
                 if_(eq(v("difficulty"), 3), costume(L("hard")))),
             if_(eq(v("mode"), "zen"), costume(L("zen"))),
             if_(eq(v("mode"), "tutorial"), costume(L("tutorial"))),
             if_(mode_is("time", "story"), costume(L("time"))),
             if_(eq(v("mode"), "coop"), hide()),
             if_(eq(v("mode"), "versus"), costume(L("time2p")), goto(0, 171))],
            [hide()]),
    comment="Little label under the score: difficulty, ZEN, or TIME (the seconds are Digit clones).")
hudlabel.costumes = costumes_for("HUD Label")
hudlabel.sounds = []

hearts = Target("Hearts")


def heart_costume():
    return if_else(lt(v("lives"), 1),
                   [costume(join("h0of", v("max lives")))],
                   [costume(join(join("h", v("lives")), join("of", v("max lives"))))])


hx, hy = GEO["hearts_xy"]
h2x, h2y = GEO["hearts_xy_2p"]
hearts.var("home x", 0)
hearts.script(when_flag(), hide())
hearts.script(
    when_recv("Update Screen"),
    if_else(and_(is_screen("playing"), eq(v("use hearts"), 1)),
            [if_else(two_players(), [setv("home x", round(h2x)), goto(round(h2x), round(h2y))],
                     [setv("home x", round(hx)), goto(round(hx), round(hy))]),
             show(),
             repeat_until(not_(is_screen("playing")), heart_costume())],
            [hide()]))
hearts.script(when_recv("Ouch"),
              repeat(2, changex(4), wait(0.03), changex(-8), wait(0.03), changex(4)), setx(v("home x")))
hearts.costumes = costumes_for("Hearts")
hearts.sounds = []

combo = Target("Combo")
cx_, cy_ = GEO["combo_xy"]
combo.script(when_flag(), hide())
combo.script(
    when_recv("Update Screen"),
    if_else(and_(is_screen("playing"), not_(two_players())),
            [goto(round(cx_), round(cy_)),
             repeat_until(not_(is_screen("playing")),
                          if_else(gt(v("mult"), 1), [costume(L(join("combo", v("mult")))), show()], [hide()]))],
            [hide()]))
combo.costumes = costumes_for("Combo")
combo.sounds = []

status = Target("Status")
status.var("clone?", 0)
status.var("kind", "")
status.script(when_flag(), hide(), setv("clone?", 0))
status.script(
    when_recv("Update Screen"),
    if_else(eq(v("clone?"), 1),
            [delete_clone()],
            [if_(is_screen("playing"),
                 goto(-224, 98), *make_clone_with(kind="slow"),
                 goto(-204, 98), *make_clone_with(kind="magnet"),
                 goto(-184, 98), *make_clone_with(kind="shield"))]),
    comment="Little icons under the top bar for the power-ups you have right now (with a timer bar).")
status.script(
    when_clone(),
    forever(if_(eq(v("kind"), "slow"),
                if_else(gt(v("slow timer"), 0),
                        [costume(join("slow", mathop("ceiling", v("slow timer")))), show()], [hide()])),
            if_(eq(v("kind"), "magnet"),
                if_else(gt(v("magnet timer"), 0),
                        [costume(join("magnet", mathop("ceiling", div(v("magnet timer"), 1.2)))), show()], [hide()])),
            if_(eq(v("kind"), "shield"),
                if_else(eq(v("shield"), 1), [costume("shield"), show()], [hide()]))))
status.costumes = costumes_for("Status")
status.sounds = []

cleanbar = Target("Clean Bar")
cleanbar.var("fill", 0)
cleanbar.script(when_flag(), hide())
cleanbar.script(
    when_recv("Update Screen"),
    if_else(and_(is_screen("playing"), and_(not_(boss_level()), not_(eq(v("mode"), "tutorial")))),
            [goto(180, 101), show(),
             repeat_until(not_(is_screen("playing")),
                          setv("fill", round_(div(mul(20, add(v("score"), v("score 2"))), v("goal")))),
                          if_(gt(v("fill"), 20), setv("fill", 20)),
                          costume(join("clean", v("fill"))))],
            [hide()]),
    comment="How clean the place is (fills up as you score). In STORY mode a full bar = level clear.")
cleanbar.costumes = costumes_for("Clean Bar")
cleanbar.sounds = []

# ------------------------------------------------------------- Boss
boss = Target("Boss")
boss.var("phase", 0)
boss.var("frame", 0)
boss.var("dir", 1)
boss.script(when_flag(), hide(), rot_style("left-right"))
boss.script(
    when_recv("Update Screen"),
    if_else(and_(is_screen("playing"), boss_level()),
            [goto(0, BOSS_Y), set_size(100), set_effect("ghost", 0), show(), setv("phase", 0), setv("sleigh out", 1),
             repeat_until(or_(not_(is_screen("playing")), lt(v("boss health"), 1)),
                          if_(running(),
                              changev("phase", add(1.6, mul(1.4, v("boss angry")))),
                              setx(mul(150, mathop("sin", v("phase")))),
                              if_else(gt(mathop("cos", v("phase")), 0), [point(90)], [point(-90)]),
                              changev("frame", 1),
                              if_(and_(lt(v("boss health"), 51), eq(v("boss angry"), 0)),
                                  setv("boss angry", 1), changev("hazard chance", 6), setv("banner", "angry"),
                                  broadcast("Banner"))),
                          if_else(eq(v("boss angry"), 1),
                                  [costume(join("angry", add(1, mod(floor_(div(v("frame"), 8)), 2))))],
                                  [costume(join("normal", add(1, mod(floor_(div(v("frame"), 8)), 2))))]))],
            [hide(), setv("sleigh out", 0),
             if_(and_(is_screen("playing"), and_(eq(v("mode"), "story"), lt(v("level"), 5))),
                 wait(16),
                 repeat_until(not_(is_screen("playing")),
                              wait_until(or_(and_(and_(running(), eq(v("result"), "")), eq(v("sky busy"), 0)),
                                             not_(is_screen("playing")))),
                              if_(is_screen("playing"),
                                  setv("sky busy", 1), setv("dir", sub(mul(rand(0, 1), 2), 1)), point(mul(90, v("dir"))),
                                  goto(mul(-236, v("dir")), 88), set_size(100), set_effect("ghost", 0), show(),
                                  setv("sleigh out", 1),
                                  play("Laugh"), *say("junk", "scared"), setv("frame", 0),
                                  repeat_until(or_(gt(mul(xpos(), v("dir")), 235), not_(is_screen("playing"))),
                                               if_(running(),
                                                   changex(mul(2.6, v("dir"))), changev("frame", 1),
                                                   sety(add(88, mul(2, mathop("sin", mul(v("frame"), 10))))),
                                                   costume(join(join("angry", add(1, mod(floor_(div(v("frame"), 8)), 2))),
                                                                " small")),
                                                   if_(and_(eq(mod(v("frame"), 28), 14), lt(mul(xpos(), v("dir")), 200)),
                                                       broadcast("Junk Drop")))),
                                  hide(), setv("sleigh out", 0), setv("sky busy", 0)),
                              wait(rand(22, 30))))]),
    comment="STORY levels 1-4: every 22-30 s the Junk Sleigh flies over and throws trash out. "
            "STORY level 5: it flies back and forth dropping trash. Every right catch "
            "takes 4 off its health; at half health it gets angry (faster, more B3 waste).")
boss.script(when_recv("Boss Hit"), if_else(boss_level(), [costume("hit")], [costume("hit small")]), wait(0.06))
boss.script(when_recv("Boss Down"), setv("sleigh out", 0), costume("down"),
            repeat(30, changey(-2), change_effect("ghost", 3)), hide())
boss.script(when_recv("Sleigh Hit"),
            broadcast("Boss Hit"),
            if_else(boss_level(), [changev("boss health", -3)],
                    [broadcast("Present Back"), setv("banner", "recovered"), broadcast("Banner"), *say("hit", "happy")]),
            comment="A snowball hit me! (boss level: extra damage; flyby: I drop a stolen present)")
boss.script(
    when_recv("Story Page"),
    if_else(and_(is_screen("lvstory"), eq(v("level"), 5)),
            [goto(90, 70), set_size(100), point(-90), set_effect("ghost", 0), show(),
             repeat_until(not_(is_screen("lvstory")),
                          changev("frame", 1), sety(add(70, mul(4, mathop("sin", mul(v("frame"), 8))))),
                          costume(join("angry", add(1, mod(floor_(div(v("frame"), 8)), 2))))),
             if_(not_(is_screen("playing")), hide())],
    [if_else(and_(is_screen("story"), and_(gt(v("story page"), 2), lt(v("story page"), 6))),
            [set_size(100), set_effect("ghost", 0), show(),
             if_(eq(v("story page"), 3), point(-90), goto(235, 70), glide(1.2, 90, 70)),
             if_(gt(v("story page"), 3), goto(90, 70), point(-90)),
             repeat_until(not_(is_screen("story")),
                          changev("frame", 1), sety(add(70, mul(4, mathop("sin", mul(v("frame"), 8))))),
                          costume(join("angry", add(1, mod(floor_(div(v("frame"), 8)), 2))))),
             hide()],
            [if_else(and_(is_screen("ending"), eq(v("story page"), 1)),
                     [goto(80, 70), set_size(100), point(-90), costume("down"), set_effect("ghost", 0), show(), wait(1.5),
                      repeat(60, changey(-1.5), changex(1), change_effect("ghost", 1.6)), hide()],
                     [hide()])])]),
    comment="In the story the Junk Sleigh swoops in laughing (pages 3-5) and crashes in the ending.")
boss.costumes = costumes_for("Boss")
boss.sounds = [sound("Laugh")]

bossbar = Target("Boss Bar")
bossbar.script(when_flag(), hide())
bossbar.script(
    when_recv("Update Screen"),
    if_else(and_(is_screen("playing"), boss_level()),
            [goto(-90, 100), show(),
             repeat_until(not_(is_screen("playing")),
                          if_else(gt(v("boss health"), 0),
                                  [costume(L(join("bar", mathop("ceiling", div(v("boss health"), 5)))))],
                                  [costume(L("bar0"))]))],
            [hide()]))
bossbar.costumes = costumes_for("Boss Bar")
bossbar.sounds = []

# ------------------------------------------------------------- Pause button
pausebtn = Target("Pause Btn")
pausebtn.var("look", "pause")
px, py = GEO["pause_xy"]
p2x, p2y = GEO["pause_xy_2p"]
pausebtn.script(when_flag(), hide())
pausebtn.script(
    when_recv("Update Screen"),
    if_else(is_screen("playing"),
            [if_else(two_players(), [goto(round(p2x), round(p2y))], [goto(round(px), round(py))]), show(),
             repeat_until(not_(is_screen("playing")),
                          if_else(eq(v("paused"), 1), [setv("look", "play")], [setv("look", "pause")]),
                          if_else(touching_mouse(), [costume(join(v("look"), "_hover"))], [costume(v("look"))]))],
            [hide()]))
pausebtn.script(when_clicked(), broadcast("Toggle Pause"))
pausebtn.costumes = costumes_for("Pause Btn")
pausebtn.sounds = []

# ------------------------------------------------------------- Salju the snowman + speech bubble
salju = Target("Salju")
salju.var("face", "idle")
salju.var("blink", 0)
salju.var("look", "idle none")
salju.script(when_flag(), hide(), setv("face", "idle"))
salju.script(
    when_flag(),
    forever(changev("blink", 1),
            if_else(and_(eq(v("face"), "idle"), gt(mod(v("blink"), 90), 84)),
                    [setv("look", join("blink ", item("hat names", v("hat"))))],
                    [setv("look", join(join(v("face"), " "), item("hat names", v("hat"))))]),
            if_else(and_(is_screen("playing"), eq(v("mode"), "tutorial")),
                    [costume(join(v("look"), " big"))], [costume(v("look"))])),
    comment="Salju's face + the hat you bought in the SHOP.")
salju.script(
    when_recv("Update Screen"),
    setv("face", "idle"),
    if_else(is_screen("menu"),
            [goto(-190, -118), set_size(100), show()],
            [if_else(is_screen("playing"),
                     [if_else(eq(v("mode"), "tutorial"), [goto(-178, 0)], [goto(-212, -14)]), set_size(100),
                      show()],
                     [if_else(scene(), [goto(-170, -24), set_size(100), show()],
                              [hide()])])]))
salju.script(when_recv("Story Page"),
             if_(is_screen("story"), setv("face", item("story faces", v("story page")))),
             if_(is_screen("ending"), setv("face", item("ending faces", v("story page")))),
             if_(is_screen("lvstory"),
                 if_else(eq(v("story page"), 1),
                         [if_else(eq(v("level"), 5), [setv("face", "scared")], [setv("face", "sad")])],
                         [if_else(eq(v("level"), 5), [setv("face", "happy")], [setv("face", "talk")])])))
salju.script(when_recv("Throw Snowball"), if_(is_screen("playing"), setv("face", "happy"), wait(0.6), setv("face", "idle")))
salju.script(when_recv("Salju Say"), setv("face", v("salju mood")),
             if_(not_(eq(v("mode"), "tutorial")), wait(1.6), setv("face", "idle")))
salju.script(
    when_clicked(),
    if_else(and_(is_screen("playing"), eq(v("mode"), "tutorial")),
            [setv("tut event", "next")],
            [if_(is_screen("menu"),
                 if_else(eq(v("tutorial done"), 0), say("menuhi", "talk"), say("menu2", "happy")))]),
    comment="Click Salju: on the menu he talks, in the tutorial he goes to the next step.")
salju.costumes = costumes_for("Salju")
salju.sounds = []

bubble = Target("Bubble")
bubble.var("last", -9)
bubble.script(when_flag(), hide())
bubble.script(
    when_recv("Salju Say"),
    if_(and_(or_(eq(v("mode"), "tutorial"), gt(sub(timer(), v("last")), 1.2)),
             or_(not_(is_screen("playing")), gt(sub(timer(), v("tip time")), 2.2))),
        setv("last", timer()),
        costume(L(v("salju says"))),
        if_else(is_screen("menu"),
                [goto(add(of("x position", "Salju"), 24), sub(of("y position", "Salju"), 8))],
                [if_else(eq(v("mode"), "tutorial"),
                         [goto(add(of("x position", "Salju"), 56), add(of("y position", "Salju"), 28))],
                         [goto(add(of("x position", "Salju"), 28), add(of("y position", "Salju"), 14))])]),
        set_effect("ghost", 10), show(),
        if_(not_(and_(is_screen("playing"), eq(v("mode"), "tutorial"))), wait(1.8), hide())),
    comment="Salju's speech bubble (in the tutorial it stays until the next step). It waits while a tip is showing.")
bubble.script(when_recv("Update Screen"), hide())
bubble.script(when_recv("Show Tip"), hide())
bubble.script(when_clicked(), if_(and_(is_screen("playing"), eq(v("mode"), "tutorial")), setv("tut event", "next")))
bubble.costumes = costumes_for("Bubble")
bubble.sounds = []

# ------------------------------------------------------------- Dirt overlay, storm, birds, fish
dirt = Target("Dirt")
dirt.var("clone?", 0)


def show_dirt(where, clean):
    """the clone shows the gloom (fainter as you clean), the sprite itself shows the litter on top"""
    return if_else(eq(v("clone?"), 1),
                   [costume(join("gloom", where)), set_effect("ghost", mul(clean, 25)), goto(0, 0), show()],
                   [costume(join(join("litter", where), join("_", clean))), goto(0, 0), show()])


dirt.script(when_flag(), hide(), setv("clone?", 0), create_clone(),
            comment="The clone of this sprite is the grey gloom, the sprite itself is the litter on top of it.")
dirt.script(when_clone(), setv("clone?", 1))
for m in ("Update Screen", "Lights Up"):
    dirt.script(
        when_recv(m),
        if_else(and_(or_(is_screen("playing"), is_screen("gameover")), lt(v("clean level"), 4)),
                [show_dirt(v("place"), v("clean level"))],
                [hide()]),
        comment="Gloom + litter on top of the background. It fades away as you clean (clean level 0-4)."
        if m == "Update Screen" else None)
dirt.script(when_recv("Story Page"),
            if_else(is_screen("lvstory"), [show_dirt(v("level"), 0)],
                    [if_else(and_(is_screen("story"), gt(v("story page"), 1)),
                             [show_dirt(1, 0)], [hide()])]))
dirt.costumes = costumes_for("Dirt")
dirt.sounds = []

storm = Target("Storm")
storm.script(when_flag(), hide())
storm.script(when_recv("Volume"), set_volume(mul(v("sfx level"), 20)))
storm.script(
    when_recv("Storm Start"),
    goto(0, 0), show(), play("Thunder"),
    repeat_until(or_(eq(v("storm"), 0), not_(is_screen("playing"))),
                 if_(running(), next_costume()), wait(0.1)),
    hide())
storm.script(when_recv("Update Screen"), hide())
storm.costumes = costumes_for("Storm")
storm.sounds = [sound("Thunder")]


def nature_allowed(min_level, water=False):
    base = or_(not_(or_(is_screen("playing"), is_screen("gameover"))),
               and_(is_screen("playing"), and_(running(), gt(v("clean level"), min_level - 1))))
    if water:
        return and_(base, or_(or_(eq(v("place"), 1), eq(v("place"), 2)), eq(v("place"), 5)))
    return base


bird = Target("Bird")
for n in ["clone?", "dir", "vy", "ground"]:
    bird.var(n, 0)
bird.script(when_flag(), hide(), setv("clone?", 0), rot_style("left-right"))
bird.script(
    when_recv("Update Screen"),
    if_else(eq(v("clone?"), 1),
            [delete_clone()],
            [forever(wait(rand(2, 5)),
                     if_(nature_allowed(2), setv("dir", sub(mul(rand(0, 1), 2), 1)), *make_clone_with()))]),
    comment="Birds come back when a place is 50% clean (and always on the menus).")
bird.script(
    when_clone(),
    if_else(is_screen("playing"), [setv("ground", rand(-62, -50))], [setv("ground", -138)]),
    costume(join("bird", rand(1, 2))),
    goto(mul(-245, v("dir")), v("ground")), point(mul(90, v("dir"))), show(),
    repeat_until(gt(mul(xpos(), v("dir")), 244),
                 repeat(rand(2, 4),
                        setv("vy", 2.4),
                        repeat_until(and_(lt(ypos(), v("ground")), lt(v("vy"), 0)),
                                     if_(running(), changey(v("vy")), changex(mul(1.7, v("dir"))), changev("vy", -0.4))),
                        sety(v("ground"))),
                 wait(div(rand(2, 9), 10))),
    delete_clone(),
    comment="A cardinal or a blue jay hops across the snow, stops to look around, and hops on.")
bird.costumes = costumes_for("Bird")
bird.sounds = []

fish = Target("Bunny")
for n in ["clone?", "dir", "vy", "ground"]:
    fish.var(n, 0)
fish.script(when_flag(), hide(), setv("clone?", 0), rot_style("left-right"))
fish.script(
    when_recv("Update Screen"),
    if_else(eq(v("clone?"), 1),
            [delete_clone()],
            [forever(wait(rand(4, 8)),
                     if_(and_(nature_allowed(4), not_(scene())),
                         setv("dir", sub(mul(rand(0, 1), 2), 1)), *make_clone_with()))]),
    comment="Snow bunnies hop by when a place is 100% clean (and on the menus).")
fish.script(
    when_clone(),
    if_else(is_screen("playing"), [setv("ground", -128)], [setv("ground", -140)]),
    goto(mul(-235, v("dir")), v("ground")), point(mul(90, v("dir"))), costume("bunny"), show(),
    repeat_until(gt(mul(xpos(), v("dir")), 234),
                 setv("vy", 3.6),
                 repeat_until(and_(lt(ypos(), v("ground")), lt(v("vy"), 0)),
                              if_(running(), changey(v("vy")), changex(mul(2.2, v("dir"))), changev("vy", -0.45))),
                 sety(v("ground")), wait(0.15)),
    delete_clone())
fish.costumes = costumes_for("Bunny")
fish.sounds = []

# ------------------------------------------------------------- Title
title = Target("Title")
title.script(when_flag(), hide())
title.script(
    when_recv("Update Screen"),
    if_else(is_screen("menu"),
            [costume(L("logo")), goto(0, 121), show(),
             repeat_until(not_(is_screen("menu")), sety(add(121, mul(3, mathop("sin", mul(timer(), 180))))))],
            [if_else(any_of(is_screen("difficulty"), is_screen("device"), is_screen("mode"), is_screen("twop")),
                     [costume(L(v("screen"))), goto(0, 140), show()],
                     [hide()])]))
title.costumes = costumes_for("Title")
title.start = {"visible": True, "x": 0, "y": 116}
title.sounds = []

# ------------------------------------------------------------- Panel (big boards)
panel = Target("Panel")
panel.var("look", "")
PANELS = [("howto", 18), ("howto2", 18), ("howto3", 18), ("pedia", 18), ("badges", 18), ("map", 18),
          ("settings", 18), ("shop", 18), ("credits", 35)]
panel_logic = [hide()]
for scr, y in PANELS:
    panel_logic = [if_else(is_screen(scr), [costume(L(scr)), goto(0, y), show()], panel_logic)]
for scr, cos in (("controls pc", "controls_pc"), ("controls mobile", "controls_mobile")):
    panel_logic = [if_else(is_screen(scr), [costume(L(cos)), goto(0, 18), show()], panel_logic)]
best_sfx = if_else(eq(v("new best?"), 1), [setv("look", join(v("look"), "best"))], [])
panel_logic = [if_else(
    is_screen("gameover"),
    [if_(eq(v("result"), "over"),
         if_else(eq(v("mode"), "coop"), [setv("look", "gameover4")], [setv("look", join("gameover", v("difficulty")))]),
         best_sfx),
     if_(eq(v("result"), "timeup"), setv("look", "timeup"), best_sfx),
     if_(eq(v("result"), "clear"), setv("look", join("clear", v("level")))),
     if_(eq(v("result"), "fail"), setv("look", join("fail", v("level")))),
     if_(any_of(eq(v("result"), "p1win"), eq(v("result"), "p2win"), eq(v("result"), "draw")), setv("look", v("result"))),
     costume(L(v("look"))), goto(0, GEO["go_y"]), show()],
    panel_logic)]
story_panel = [
    if_(is_screen("story"), costume(L(join("story", v("story page")))), goto(0, -118), show()),
    if_(is_screen("lvstory"), costume(L(join(join(join("lvstory", v("level")), "_"), v("story page")))),
        goto(0, -118), show()),
    if_(is_screen("ending"),
        if_else(gt(v("story page"), N_END), [costume(L("theend")), goto(0, 26)],
                [costume(L(join("ending", v("story page")))), goto(0, -118)]),
        show())]
panel_logic = [if_else(scene(), story_panel, panel_logic)]
panel.script(when_flag(), hide())
panel.script(when_recv("Story Page"), *story_panel)
panel.script(when_clicked(), if_(scene(), broadcast("Story Next")))
panel.script(when_recv("Update Screen"), *panel_logic,
             comment="Big boards: How To Play (3 pages), Controls, Collection, Story map, Settings, Shop, "
                     "Credits and all the result screens.")
panel.script(when_recv("Pause Changed"),
             if_(and_(is_screen("playing"), eq(v("quiz on"), 0)),
                 if_else(eq(v("paused"), 1), [costume(L("paused")), goto(0, 18), show()], [hide()])))
panel.costumes = costumes_for("Panel")
panel.sounds = []

# ------------------------------------------------------------- Story map nodes
mapnode = Target("Map Node")
for n in ["clone?", "lv", "state"]:
    mapnode.var(n, 0)
mapnode.script(when_flag(), hide(), setv("clone?", 0))
mapnode.script(
    when_recv("Update Screen"),
    if_else(eq(v("clone?"), 1), [delete_clone()],
            [if_(is_screen("map"),
                 *[blk for i, (x, y) in enumerate(GEO["map_nodes"], start=1)
                   for blk in [goto(x, y)] + make_clone_with(lv=i)])]),
    comment="STORY map: a level is open when the one before it has at least 1 star.")
mapnode.script(
    when_clone(),
    if_else(and_(gt(v("lv"), 1), eq(item("stars", sub(v("lv"), 1)), 0)),
            [setv("state", "locked")], [setv("state", item("stars", v("lv")))]),
    costume(L(join(join("node", v("lv")), join("_", v("state"))))), show(),
    forever(if_else(and_(touching_mouse(), not_(eq(v("state"), "locked"))),
                    [set_effect("brightness", 20)], [set_effect("brightness", 0)])))
mapnode.script(
    when_clicked(),
    if_(eq(v("clone?"), 1),
        if_else(eq(v("state"), "locked"), sfx("Locked"),
                [broadcast("Click"), setv("level", v("lv")), setv("mode", "story"),
                 setv("story page", 1), *go_screen("lvstory"), broadcast("Story Page")])))
mapnode.costumes = costumes_for("Map Node")
mapnode.sounds = []

# ------------------------------------------------------------- Trash-o-pedia cards + info
card = Target("Card")
for n in ["clone?", "idx", "look"]:
    card.var(n, 0)
card.script(when_flag(), hide(), setv("clone?", 0))
card.script(
    when_recv("Update Screen"),
    if_else(eq(v("clone?"), 1), [delete_clone()],
            [if_(is_screen("pedia"),
                 *[blk for i, (x, y) in enumerate(GEO["card_xy"], start=1)
                   for blk in [goto(round(x), round(y))] + make_clone_with(idx=i)])]),
    comment="The Trash-o-pedia: a card unlocks the first time you sort that trash right "
            "(B3 cards unlock when you meet them).")
card.script(
    when_clone(), show(),
    forever(if_else(eq(item("pedia", v("idx")), 1), [setv("look", join("card", v("idx")))], [setv("look", "locked")]),
            if_else(touching_mouse(), [costume(join(v("look"), "_hover"))], [costume(v("look"))])))
card.script(
    when_clicked(),
    if_(eq(v("clone?"), 1),
        if_else(eq(item("pedia", v("idx")), 1), [setv("card", v("idx")), broadcast("Show Card"), broadcast("Click")],
                [*sfx("Locked")])))
card.costumes = costumes_for("Card")
card.sounds = []

cardinfo = Target("Card Info")
cardinfo.script(when_flag(), hide())
cardinfo.script(when_recv("Show Card"), costume(L(join("info", v("card")))), goto(0, 10), show())
cardinfo.script(when_clicked(), hide(), broadcast("Click"))
cardinfo.script(when_recv("Update Screen"), hide())
cardinfo.costumes = costumes_for("Card Info")
cardinfo.sounds = []

badgeicon = Target("Badge Icon")
badgeicon.var("clone?", 0)
badgeicon.var("idx", 0)
badgeicon.script(when_flag(), hide(), setv("clone?", 0))
badgeicon.script(
    when_recv("Update Screen"),
    if_else(eq(v("clone?"), 1), [delete_clone()],
            [if_(is_screen("badges"),
                 *[blk for i, (x, y) in enumerate(GEO["badge_icon_xy"], start=1)
                   for blk in [goto(round(x), round(y))] + make_clone_with(idx=i)])]))
badgeicon.script(when_clone(),
                 if_else(eq(item("badges", v("idx")), 1), [costume(join("badge", v("idx")))], [costume("badge_locked")]),
                 show())
badgeicon.costumes = costumes_for("Badge Icon")
badgeicon.sounds = []

# ------------------------------------------------------------- Shop
shop = Target("Shop Item")
for n in ["clone?", "cat", "idx", "name", "price", "owned", "state"]:
    shop.var(n, 0)
shop.script(when_flag(), hide(), setv("clone?", 0))
shop_clones = []
for cat, spots in GEO["shop"].items():
    for i, (x, y) in enumerate(spots, start=1):
        shop_clones += [goto(x, y)] + make_clone_with(cat=cat, idx=i)
shop.script(
    when_recv("Update Screen"),
    if_else(eq(v("clone?"), 1), [delete_clone()], [if_(is_screen("shop"), *shop_clones)]),
    comment="SHOP: bin skins, hats for Salju and sparkle colours. Coins come from playing (1 per 10 points).")


def per_cat(fn):
    return [if_(eq(v("cat"), c), *fn(c)) for c in ("skin", "hat", "spark")]


shop.script(
    when_clone(), show(),
    forever(*per_cat(lambda c: [setv("name", item(f"{c} names", v("idx"))), setv("price", item(f"{c} price", v("idx"))),
                                setv("owned", item(f"{c} owned", v("idx"))),
                                if_else(eq(v(c), v("idx")), [setv("state", "using")],
                                        [if_else(eq(v("owned"), 1), [setv("state", "owned")], [setv("state", "buy")])])]),
            costume(L(join(join(join(v("cat"), "_"), v("name")), join("_", v("state"))))),
            if_else(touching_mouse(), [set_effect("brightness", 15)], [set_effect("brightness", 0)])))
shop.script(
    when_clicked(),
    if_(eq(v("clone?"), 1),
        if_else(eq(v("owned"), 1),
                [*per_cat(lambda c: [setv(c, v("idx"))]), broadcast("Click")],
                [if_else(not_(lt(v("coins"), v("price"))),
                         [changev("coins", sub(0, v("price"))),
                          *per_cat(lambda c: [replace_item(f"{c} owned", v("idx"), 1), setv(c, v("idx"))]),
                          setv("banner", "bought"), broadcast("Banner"), *sfx("Power Up")],
                         [setv("banner", "nocoins"), broadcast("Banner"), *sfx("Locked")])])))
shop.costumes = costumes_for("Shop Item")
shop.sounds = []

volbar = Target("Vol Bar")
volbar.var("clone?", 0)
volbar.var("which", "")
volbar.script(when_flag(), hide(), setv("clone?", 0))
volbar.script(
    when_recv("Update Screen"),
    if_else(eq(v("clone?"), 1), [delete_clone()],
            [if_(is_screen("settings"), goto(110, 60), *make_clone_with(which="music"),
                 goto(110, 10), *make_clone_with(which="sfx"))]))
volbar.script(when_clone(), show(),
              forever(if_else(eq(v("which"), "music"), [costume(join("vol", v("music level")))],
                              [costume(join("vol", v("sfx level")))])))
volbar.costumes = costumes_for("Vol Bar")
volbar.sounds = []

# ------------------------------------------------------------- Coins, impact counter, stars
coin = Target("Coin")
cgx, cgy = GEO["coin_gain_xy"]
coin.script(when_flag(), hide())
coin.script(
    when_recv("Update Screen"),
    if_else(or_(is_screen("menu"), is_screen("shop")), [costume("coin"), goto(146, 162), show()],
            [if_else(is_screen("gameover"), [costume("coingain"), goto(cgx, round(cgy)), show()], [hide()])]))
coin.costumes = costumes_for("Coin")
coin.sounds = []

impact = Target("Impact")
impact.script(when_flag(), hide())
impact.script(when_recv("Update Screen"),
              if_else(is_screen("menu"), [costume(L("label")), goto(8, -156), show()], [hide()]),
              comment="'Trash sorted' counter on the menu (all the trash you ever sorted).")
impact.costumes = costumes_for("Impact")
impact.sounds = []

stars = Target("Stars")
sx_, sy_ = GEO["go_stars_xy"]
stars.script(when_flag(), hide())
stars.script(when_recv("Update Screen"),
             if_else(and_(is_screen("gameover"), eq(v("result"), "clear")),
                     [costume(join("stars", v("stars earned"))), goto(round(sx_), round(sy_)), show()], [hide()]))
stars.costumes = costumes_for("Stars")
stars.sounds = []

# ------------------------------------------------------------- Digit
digit = Target("Digit")
for n in ["clone?", "position", "shows", "value", "index", "ndig"]:
    digit.var(n, 0)


def digit_row(kind, positions):
    x0, y0 = positions[0]
    step = positions[1][0] - positions[0][0]
    n = len(positions)
    return [setv("shows", kind), setv("ndig", n), setv("position", 1), goto(round(x0), round(y0)),
            repeat(n, setv("clone?", 1), create_clone(), setv("clone?", 0), changev("position", 1), changex(step))]


menu_impact = [(24 + 16 * i, -156) for i in range(5)]
menu_coins = [(164 + 16 * i, 162) for i in range(5)]
hud_rows = [digit_row(1, GEO["score_digits"]),
            if_(eq(v("mode"), "versus"), *digit_row(7, GEO["score2_digits"])),
            if_(eq(v("has timer"), 1),
                if_else(eq(v("mode"), "versus"), digit_row(6, GEO["time_digits_2p"]), digit_row(6, GEO["time_digits"])))]
digit.script(when_flag(), hide(), setv("clone?", 0))
digit.script(when_recv("Update Screen"), if_else(eq(v("clone?"), 1), [delete_clone()], [call("make digits")]))
digit.script(
    define("make digits"),
    *[blk for blk in [
            if_(is_screen("menu"), *digit_row(3, menu_impact), *digit_row(4, menu_coins)),
             if_(is_screen("shop"), *digit_row(4, menu_coins)),
             if_(is_screen("playing"), *[b for r in hud_rows for b in (r if isinstance(r, list) else [r])]),
             if_(is_screen("gameover"),
                 *digit_row(1, GEO["go_score_digits"]),
                 if_(or_(eq(v("result"), "over"), eq(v("result"), "timeup")), *digit_row(2, GEO["go_best_digits"])),
                 if_(any_of(eq(v("result"), "p1win"), eq(v("result"), "p2win"), eq(v("result"), "draw")),
                     *digit_row(7, GEO["go_best_digits"])),
                 if_(and_(eq(v("result"), "fail"), lt(v("level"), 5)), *digit_row(8, GEO["go_best_digits"])),
                 *digit_row(5, GEO["coin_gain_digits"]))]],
    comment="(Runs without screen refresh, so every digit appears at once.) Pixel-font numbers. Each clone shows one digit of: 1 score, 2 best, 3 trash sorted, 4 coins, "
            "5 coins earned, 6 time left, 7 player 2 score, 8 story goal.")
digit.script(
    when_clone(),
    show(),
    forever(
        if_(eq(v("shows"), 1), setv("value", v("score"))),
        if_(eq(v("shows"), 2), setv("value", v("best"))),
        if_(eq(v("shows"), 3), setv("value", v("total sorted"))),
        if_(eq(v("shows"), 4), setv("value", v("coins"))),
        if_(eq(v("shows"), 5), setv("value", v("coins earned"))),
        if_(eq(v("shows"), 6), setv("value", mathop("ceiling", v("time left")))),
        if_(eq(v("shows"), 7), setv("value", v("score 2"))),
        if_(eq(v("shows"), 8), setv("value", v("goal"))),
        setv("index", sub(v("position"), sub(v("ndig"), length(v("value"))))),
        if_else(or_(eq(v("shows"), 4), eq(v("shows"), 5)),
                [if_else(lt(v("index"), 1), [costume("g0")], [costume(join("g", letter(v("index"), v("value"))))])],
                [if_else(lt(v("index"), 1), [costume("d0")], [costume(join("d", letter(v("index"), v("value"))))])])))
digit.costumes = costumes_for("Digit")
digit.sounds = []

# ------------------------------------------------------------- Game over extras
cleanbadge = Target("Clean Badge")
bbx, bby = GEO["beach_badge_xy"]
cleanbadge.script(when_flag(), hide())
cleanbadge.script(when_recv("Update Screen"),
                  if_else(and_(is_screen("gameover"), not_(eq(v("mode"), "versus"))),
                          [costume(L(join("beach", v("clean level")))), goto(bbx, round(bby)), show()], [hide()]))
cleanbadge.costumes = costumes_for("Clean Badge")
cleanbadge.sounds = []

fact = Target("Fact")
fact.script(when_flag(), hide())
fact.script(when_recv("Update Screen"),
            if_else(is_screen("gameover"), [costume(L(join("fact", v("fact")))), goto(0, -140), show()], [hide()]),
            comment="A random 'Did you know?' fact after every game.")
fact.costumes = costumes_for("Fact")
fact.sounds = []

# ------------------------------------------------------------- Tip / Banner / Badge pop / Flash
tip = Target("Tip")
tip.script(when_flag(), hide())
tip.script(
    when_recv("Show Tip"),
    costume(L(join("tip ", v("tip")))), goto(0, 36), set_effect("ghost", 0), show(),
    wait(1.8), repeat(10, change_effect("ghost", 10)), hide(),
    comment="When you make a mistake this tells you where that trash really goes.")
tip.script(when_recv("Update Screen"), if_(not_(is_screen("playing")), hide()))
tip.costumes = costumes_for("Tip")
tip.sounds = []

bannerspr = Target("Banner")
bannerspr.script(when_flag(), hide())
bannerspr.script(
    when_recv("Banner"),
    costume(L(v("banner"))), if_else(eq(v("quiz on"), 1), [goto(0, -78)], [goto(0, -20)]),
    set_size(60), set_effect("ghost", 0), show(),
    repeat(4, change_size(10)), wait(1.1), repeat(8, change_effect("ghost", 12.5)), hide(),
    comment="Big messages ('banner' = costume name).")
bannerspr.script(when_recv("Update Screen"), hide())
bannerspr.costumes = costumes_for("Banner")
bannerspr.sounds = []

badgepop = Target("Badge Pop")
badgepop.script(when_flag(), hide())
badgepop.script(when_recv("Volume"), set_volume(mul(v("sfx level"), 20)))
badgepop.script(
    when_recv("Badge Unlocked"),
    costume(L(join("pop", v("badge")))), if_else(is_screen("playing"), [goto(0, 92)], [goto(0, 150)]),
    set_effect("ghost", 100), show(), play("Badge"),
    repeat(5, change_effect("ghost", -20)), wait(2.2), repeat(5, change_effect("ghost", 20)), hide())
badgepop.script(when_recv("Update Screen"), if_(not_(is_screen("playing")), goto(0, 150)),
                comment="If the game ends while a badge is showing, move it up out of the results board.")
badgepop.costumes = costumes_for("Badge Pop")
badgepop.sounds = [sound("Badge")]

flash = Target("Flash")
flash.script(when_flag(), hide())
flash.script(when_recv("Ouch"), goto(0, 0), set_effect("ghost", 50), show(),
             repeat(6, change_effect("ghost", 8.4)), hide())
flash.costumes = costumes_for("Flash")
flash.sounds = []

# ------------------------------------------------------------- Quiz
quiz = Target("Quiz")
qx, qy = GEO["quiz_xy"]
quiz.script(when_flag(), hide())
quiz.script(when_recv("Quiz Show"), costume(L(join("q", v("quiz n")))), goto(qx, qy), show(),
            comment="QUICK QUIZ after a storm: click an answer or press 1 / 2 / 3.")
quiz.script(when_recv("Quiz End"), hide())
quiz.script(when_recv("Update Screen"), hide())
quiz.costumes = costumes_for("Quiz")
quiz.sounds = []

answer = Target("Answer")
answer.var("clone?", 0)
answer.var("idx", 0)
answer.script(when_flag(), hide(), setv("clone?", 0))
answer.script(
    when_recv("Quiz Show"),
    if_(eq(v("clone?"), 0),
        *[blk for i, y in enumerate(GEO["answer_y"], start=1) for blk in [goto(0, y)] + make_clone_with(idx=i)]))
answer.script(
    when_clone(), clear_effects(), show(),
    forever(if_else(and_(touching_mouse(), eq(v("quiz pick"), 0)),
                    [costume(L(join(join(join(join("q", v("quiz n")), "a"), v("idx")), "_hover")))],
                    [costume(L(join(join(join("q", v("quiz n")), "a"), v("idx"))))])))
answer.script(when_clicked(),
              if_(and_(eq(v("clone?"), 1), eq(v("quiz pick"), 0)), setv("quiz pick", v("idx")), broadcast("Quiz Answer")))
for k in ("1", "2", "3"):
    answer.script(when_key(k),
                  if_(and_(and_(eq(v("clone?"), 0), eq(v("quiz on"), 1)), eq(v("quiz pick"), 0)),
                      setv("quiz pick", int(k)), broadcast("Quiz Answer")))
answer.script(
    when_recv("Quiz Reveal"),
    if_(eq(v("clone?"), 1),
        if_else(eq(v("idx"), item("quiz answers", v("quiz n"))), [set_effect("color", -55)],
                [if_else(eq(v("idx"), v("quiz pick")), [set_effect("color", 80)], [set_effect("ghost", 60)])])),
    comment="Green = the right answer, red = your wrong pick.")
answer.script(when_recv("Quiz End"), if_(eq(v("clone?"), 1), delete_clone()))
answer.script(when_recv("Update Screen"), if_(eq(v("clone?"), 1), delete_clone()))
answer.costumes = costumes_for("Answer")
answer.sounds = []

# ------------------------------------------------------------- Button
button = Target("Button")
button.var("button id", "")
button.var("clone?", 0)
button.var("look", "")


def make_btn(bid, x, y):
    return [setv("button id", bid), goto(x, y), setv("clone?", 1), create_clone(), setv("clone?", 0)]


def on_btn(bid, *actions):
    return if_(eq(v("button id"), bid), *actions)


def tab_look(bid, screen):
    return if_(eq(v("button id"), bid),
               if_else(is_screen(screen), [setv("look", bid + "_on")], [setv("look", bid + "_off")]))


def start(mode):
    return [setv("mode", mode), broadcast("Start Game")]


button.script(when_flag(), hide(), setv("clone?", 0), setv("button id", ""))
button.script(
    when_recv("Update Screen"),
    if_else(eq(v("clone?"), 1),
            [delete_clone()],
            [if_(is_screen("menu"), make_btn("play", 0, 52), make_btn("howto", -80, 8), make_btn("collection", 80, 8),
                 make_btn("shop", -80, -32), make_btn("controls", 80, -32), make_btn("settings", -80, -72),
                 make_btn("credits", 80, -72)),
             if_(is_screen("device"), make_btn("pc", 0, 62), make_btn("mobile", 0, -8), make_btn("back", 0, -125)),
             if_(is_screen("mode"), make_btn("mode_tutorial", -105, 80), make_btn("mode_story", 105, 80),
                 make_btn("mode_endless", -105, 22), make_btn("mode_time", 105, 22), make_btn("mode_zen", -105, -36),
                 make_btn("mode_twop", 105, -36), make_btn("back", 0, -125)),
             if_(is_screen("twop"), make_btn("coop", 0, 62), make_btn("versus", 0, -8), make_btn("back", 0, -125)),
             if_(is_screen("difficulty"), make_btn("easy", 0, 72), make_btn("medium", 0, 10),
                 make_btn("hard", 0, -52), make_btn("back", 0, -125)),
             if_(is_screen("map"), make_btn("back", 0, -156)),
             if_(or_(is_screen("story"), is_screen("lvstory")), make_btn("skip", 190, 160)),
             if_(is_screen("howto"), make_btn("back", -70, -156), make_btn("page2", 110, -156)),
             if_(is_screen("howto2"), make_btn("back", -70, -156), make_btn("page3", 110, -156)),
             if_(is_screen("howto3"), make_btn("back", -70, -156), make_btn("page1", 110, -156)),
             if_(is_screen("credits"), make_btn("back", 0, -118)),
             if_(or_(is_screen("controls pc"), is_screen("controls mobile")),
                 make_btn("tab_pc", -80, 110), make_btn("tab_mobile", 80, 110),
                 make_btn("reset", 0, -112), make_btn("back", 0, -156)),
             if_(is_screen("controls mobile"),
                 make_btn("opt1", 100, 66), make_btn("opt2", 100, 32), make_btn("opt3", 100, -2),
                 make_btn("opt4", 100, -36)),
             if_(or_(is_screen("pedia"), is_screen("badges")),
                 make_btn("tab_pedia", -95, 110), make_btn("tab_badges", 95, 110), make_btn("back", 0, -156)),
             if_(is_screen("settings"), make_btn("mus_minus", 40, 60), make_btn("mus_plus", 180, 60),
                 make_btn("sfx_minus", 40, 10), make_btn("sfx_plus", 180, 10), make_btn("langbtn", 110, -40),
                 make_btn("back", 0, -156)),
             if_(is_screen("shop"), make_btn("back", 0, -156)),
             if_(is_screen("gameover"),
                 if_(any_of(eq(v("result"), "over"), eq(v("result"), "timeup"), eq(v("result"), "p1win"),
                            eq(v("result"), "p2win"), eq(v("result"), "draw")),
                     make_btn("retry", -105, -84), make_btn("menu", 105, -84)),
                 if_(eq(v("result"), "clear"), make_btn("next", -105, -84), make_btn("map", 105, -84)),
                 if_(eq(v("result"), "fail"), make_btn("retry", -105, -84), make_btn("map", 105, -84)))]),
    comment="Every button is a clone of this sprite. 'button id' tells each clone which button it is.")
button.script(
    when_recv("Story Page"),
    if_(and_(eq(v("clone?"), 0), and_(is_screen("ending"), gt(v("story page"), N_END))),
        make_btn("menu", 0, -132)))
button.script(
    when_recv("Pause Changed"),
    if_else(eq(v("clone?"), 1),
            [if_(any_of(eq(v("button id"), "resume"), eq(v("button id"), "restart"), eq(v("button id"), "quit")),
                 delete_clone())],
            [if_(and_(and_(is_screen("playing"), eq(v("paused"), 1)), eq(v("quiz on"), 0)),
                 make_btn("resume", 0, 40), make_btn("restart", 0, -6), make_btn("quit", 0, -52))]))
button.script(
    when_clone(),
    show(),
    forever(setv("look", v("button id")),
            tab_look("tab_pc", "controls pc"), tab_look("tab_mobile", "controls mobile"),
            tab_look("tab_pedia", "pedia"), tab_look("tab_badges", "badges"),
            if_(eq(v("button id"), "opt1"), setv("look", join("opt1_", v("move style")))),
            if_(eq(v("button id"), "opt2"), setv("look", join("opt2_", v("pad size")))),
            if_(eq(v("button id"), "opt3"), setv("look", join("opt3_", v("pad spot")))),
            if_(eq(v("button id"), "opt4"), setv("look", join("opt4_", v("swap spot")))),
            if_(or_(eq(v("button id"), "mus_minus"), eq(v("button id"), "sfx_minus")), setv("look", "vol_minus")),
            if_(or_(eq(v("button id"), "mus_plus"), eq(v("button id"), "sfx_plus")), setv("look", "vol_plus")),
            if_(and_(eq(v("button id"), "mode_twop"), eq(v("mobile"), 1)), setv("look", "mode_twop_locked")),
            if_else(touching_mouse(), [costume(L(join(v("look"), "_hover")))], [costume(L(v("look")))])))


def clamp_change(var, d, lo, hi):
    return [changev(var, d), if_(lt(v(var), lo), setv(var, lo)), if_(gt(v(var), hi), setv(var, hi)), broadcast("Volume")]


button.script(
    when_clicked(),
    broadcast("Click"),
    on_btn("play", *go_screen("device")),
    on_btn("pc", setv("mobile", 0), *go_screen("mode")),
    on_btn("mobile", setv("mobile", 1), *go_screen("mode")),
    on_btn("mode_tutorial", *start("tutorial")),
    on_btn("mode_story", setv("story page", 1), *go_screen("story"), broadcast("Story Page")),
    on_btn("skip", if_else(is_screen("lvstory"), [setv("mode", "story"), broadcast("Start Game")], go_screen("map"))),
    on_btn("mode_endless", *go_screen("difficulty")),
    on_btn("mode_time", *start("time")),
    on_btn("mode_zen", *start("zen")),
    on_btn("mode_twop", if_else(eq(v("mobile"), 1), [setv("banner", "pconly"), broadcast("Banner")], go_screen("twop"))),
    on_btn("coop", *start("coop")),
    on_btn("versus", *start("versus")),
    on_btn("easy", setv("difficulty", 1), *start("endless")),
    on_btn("medium", setv("difficulty", 2), *start("endless")),
    on_btn("hard", setv("difficulty", 3), *start("endless")),
    on_btn("back", if_else(any_of(is_screen("difficulty"), is_screen("twop"), is_screen("story")), go_screen("mode"),
                           [if_else(is_screen("mode"), go_screen("device"),
                                    [if_else(is_screen("map"), go_screen("mode"), go_screen("menu"))])])),
    on_btn("howto", *go_screen("howto")),
    on_btn("page2", *go_screen("howto2")),
    on_btn("page3", *go_screen("howto3")),
    on_btn("page1", *go_screen("howto")),
    on_btn("collection", *go_screen("pedia")),
    on_btn("tab_pedia", *go_screen("pedia")),
    on_btn("tab_badges", *go_screen("badges")),
    on_btn("shop", *go_screen("shop")),
    on_btn("settings", *go_screen("settings")),
    on_btn("credits", *go_screen("credits")),
    on_btn("controls", *go_screen("controls pc")),
    on_btn("tab_pc", *go_screen("controls pc")),
    on_btn("tab_mobile", *go_screen("controls mobile")),
    on_btn("menu", *go_screen("menu")),
    on_btn("map", *go_screen("map")),
    on_btn("retry", broadcast("Start Game")),
    on_btn("next", if_else(eq(v("level"), 5),
                           [setv("story page", 1), *go_screen("ending"), broadcast("Story Page")],
                           [changev("level", 1), setv("story page", 1), *go_screen("lvstory"),
                            broadcast("Story Page")])),
    on_btn("resume", setv("paused", 0), broadcast("Pause Changed")),
    on_btn("restart", setv("paused", 0), broadcast("Pause Changed"), broadcast("Start Game")),
    on_btn("quit", setv("paused", 0), broadcast("Pause Changed"), setv("result", "quit")),
    on_btn("mus_minus", *clamp_change("music level", -1, 0, 5)),
    on_btn("mus_plus", *clamp_change("music level", 1, 0, 5)),
    on_btn("sfx_minus", *clamp_change("sfx level", -1, 0, 5)),
    on_btn("sfx_plus", *clamp_change("sfx level", 1, 0, 5)),
    on_btn("langbtn", if_else(eq(v("lang"), "en"), [setv("lang", "id"), setv("lang sfx", "@id")],
                              [setv("lang", "en"), setv("lang sfx", "")]), broadcast("Update Screen")),
    on_btn("opt1", setv("move style", add(mod(v("move style"), 3), 1))),
    on_btn("opt2", setv("pad size", add(mod(v("pad size"), 3), 1))),
    on_btn("opt3", setv("pad spot", add(mod(v("pad spot"), 3), 1))),
    on_btn("opt4", setv("swap spot", add(mod(v("swap spot"), 2), 1))),
    on_btn("reset",
           if_else(is_screen("controls pc"),
                   [setv("waiting for key", 0), delete_all("keybinds")] + [add_to("keybinds", k) for k in GEO["default_keys"]],
                   [setv("move style", 1), setv("pad size", 2), setv("pad spot", 1), setv("swap spot", 1)])),
    comment="What happens when you click a button.")
button.costumes = costumes_for("Button")
button.sounds = []

# ------------------------------------------------------------- Music + language buttons
music = Target("Music")
music.script(when_flag(), goto(210, -155), hide(),
             forever(if_else(eq(v("music"), 1), [costume("on")], [costume("off")])))
music.script(when_recv("Update Screen"),
             if_else(or_(is_screen("playing"), scene()), [hide()], [show()]))
music.script(when_clicked(), setv("music", sub(1, v("music"))), broadcast("Click"))
music.costumes = costumes_for("Music")
music.sounds = []

lang = Target("Lang")
lang.script(when_flag(), goto(-206, -155), hide())
lang.script(when_recv("Update Screen"),
            if_else(or_(is_screen("playing"), scene()), [hide()],
                    [costume(v("lang")), show()]))
lang.script(
    when_clicked(),
    if_else(eq(v("lang"), "en"), [setv("lang", "id"), setv("lang sfx", "@id")], [setv("lang", "en"), setv("lang sfx", "")]),
    broadcast("Click"), broadcast("Update Screen"),
    comment="Switches every word in the game between English (EN) and Bahasa Indonesia (ID). "
            "Costumes with words have an English version and one ending in @id.")
lang.costumes = costumes_for("Lang")
lang.sounds = []

# ------------------------------------------------------------- Touch Controls
touch = Target("Touch Controls")
for n in ["clone?", "kind", "pressed", "spot index", "look"]:
    touch.var(n, 0)


def make_pad(kind, xlist, ylist):
    return [setv("kind", kind), goto(item(xlist, v("spot index")), item(ylist, v("spot index"))),
            setv("clone?", 1), create_clone(), setv("clone?", 0)]


touch.script(when_flag(), hide(), setv("clone?", 0))
touch.script(
    when_recv("Update Screen"),
    if_else(eq(v("clone?"), 1),
            [delete_clone()],
            [setv("pad left", 0), setv("pad right", 0), setv("pad swap", 0), setv("drag dir", 0),
             setv("bin min x", -196), setv("bin max x", 196),
             if_(and_(and_(is_screen("playing"), eq(v("mobile"), 1)), not_(two_players())),
                 setv("spot index", add(mul(sub(v("pad spot"), 1), 3), v("pad size"))),
                 if_(not_(eq(v("move style"), 3)),
                     make_pad("left", "pad lx", "pad y"), make_pad("right", "pad rx", "pad y")),
                 if_(eq(v("swap spot"), 2), make_pad("swap", "pad sx", "pad sy")),
                 repeat_until(not_(is_screen("playing")),
                              setv("drag dir", 0),
                              if_(and_(and_(not_(eq(v("move style"), 2)), and_(mouse_down(), running())),
                                       and_(lt(mouse_y(), 100),
                                            eq(add(add(v("pad left"), v("pad right")), v("pad swap")), 0))),
                                  if_(gt(mouse_x(), add(bin_x, 8)), setv("drag dir", 1)),
                                  if_(lt(mouse_x(), sub(bin_x, 8)), setv("drag dir", -1)))),
                 setv("drag dir", 0))]),
    comment="MOBILE only. Touch buttons where CONTROLS says; drag = keep your finger on the sky/grass. "
            "The buttons are see-through and never block the bin: it can slide behind them all the way to the edge, "
            "and a button fades even more while the bin is behind it.")
touch.script(
    when_clone(),
    show(),
    forever(if_else(and_(mouse_down(), touching_mouse()), [setv("pressed", 1)], [setv("pressed", 0)]),
            if_(eq(v("kind"), "left"), setv("pad left", v("pressed"))),
            if_(eq(v("kind"), "right"), setv("pad right", v("pressed"))),
            if_(eq(v("kind"), "swap"), setv("pad swap", v("pressed"))),
            setv("look", join(v("kind"), v("pad size"))),
            if_(eq(v("pressed"), 1), setv("look", join(v("look"), "_on"))),
            if_else(eq(v("kind"), "swap"), [costume(L(v("look")))], [costume(v("look"))]),
            if_else(touching("Bin"), [set_effect("ghost", 70)], [set_effect("ghost", 0)])))
touch.script(when_clicked(),
             if_(and_(and_(eq(v("clone?"), 1), eq(v("kind"), "swap")), running()), broadcast("Swap Next")))
touch.costumes = costumes_for("Touch Controls")
touch.sounds = []

# ------------------------------------------------------------- Key Box (CONTROLS screen + key hints)
keybox = Target("Key Box")
for n in ["clone?", "slot", "kind", "look", "found", "i", "j", "old", "wait time"]:
    keybox.var(n, 0)
keybox.script(when_flag(), hide(), setv("clone?", 0), setv("waiting for key", 0))
keybox.script(when_recv("Update Screen"),
              if_else(eq(v("clone?"), 1), [delete_clone()], [setv("waiting for key", 0), call("make boxes")]))
keybox.script(
    define("make boxes"),
    *[blk for blk in [
             if_(is_screen("controls pc"),
                 setv("slot", 1),
                 repeat(14,
                        setv("kind", "box"),
                        goto(add(40, mul(100, mod(sub(v("slot"), 1), 2))),
                             sub(70, mul(24, floor_(div(sub(v("slot"), 1), 2))))),
                        setv("clone?", 1), create_clone(), setv("clone?", 0),
                        changev("slot", 1))),
             if_(and_(and_(is_screen("playing"), eq(v("mobile"), 0)), not_(two_players())),
                 *[blk for slot, (x, y) in GEO["hud_keys"].items()
                   for blk in [setv("slot", int(slot)), goto(round(x), round(y))] + make_clone_with(kind="hud")])]],
    comment="CONTROLS screen: one clickable box per key slot (2 per action). In a PC game it also shows "
            "your keys in the top bar.")
keybox.script(
    when_clone(),
    show(),
    forever(if_else(eq(v("kind"), "hud"),
                    [costume(join("hud_", item("keybinds", v("slot"))))],
                    [if_else(eq(v("waiting for key"), v("slot")),
                             [setv("look", "key_wait")],
                             [setv("look", join("key_", item("keybinds", v("slot"))))]),
                     if_else(touching_mouse(), [costume(L(join(v("look"), "_hover")))], [costume(L(v("look")))])])))
keybox.script(
    when_clicked(),
    if_(and_(eq(v("clone?"), 1), eq(v("kind"), "box")),
        broadcast("Click"),
        if_else(eq(v("waiting for key"), v("slot")),
                [setv("waiting for key", 0)],
                [setv("waiting for key", v("slot")), broadcast("Capture Key")])))
keybox.script(
    when_recv("Capture Key"),
    if_(eq(v("clone?"), 0),
        wait_until(not_(key("any"))),
        setv("wait time", 0),
        repeat_until(or_(or_(key("any"), eq(v("waiting for key"), 0)), gt(v("wait time"), 240)),
                     changev("wait time", 1)),
        if_(and_(gt(v("waiting for key"), 0), key("any")),
            call("save the pressed key"),
            wait_until(not_(key("any")))),
        setv("waiting for key", 0)))
keybox.script(
    define("save the pressed key"),
    setv("found", ""),
    setv("i", 1),
    repeat(length_of("key names"),
           if_(and_(eq(v("found"), ""), key(item("key names", v("i")))), setv("found", item("key names", v("i")))),
           changev("i", 1)),
    if_(not_(eq(v("found"), "")),
        setv("old", item("keybinds", v("waiting for key"))),
        setv("j", 1),
        repeat(length_of("keybinds"),
               if_(eq(item("keybinds", v("j")), v("found")), replace_item("keybinds", v("j"), v("old"))),
               changev("j", 1)),
        replace_item("keybinds", v("waiting for key"), v("found")),
        broadcast("Click")),
    comment="Runs without screen refresh, so it checks all 41 keys instantly. If another action "
            "already used that key, the two swap so no key does two jobs.")
keybox.costumes = costumes_for("Key Box")
keybox.sounds = []

# =====================================================================
#  Assemble project.json
# =====================================================================
# ------------------------------------------------------------- Christmas lights (they come on as you clean)
lights = Target("Lights")
lights.var("tw", "a")
lights.var("lit", 0)
lights.script(
    when_flag(), hide(), goto(0, 0),
    forever(if_else(eq(v("tw"), "a"), [setv("tw", "b")], [setv("tw", "a")]),
            if_else(or_(is_screen("playing"), is_screen("gameover")), [setv("lit", v("clean level"))],
                    [if_else(or_(and_(is_screen("story"), gt(v("story page"), 1)), is_screen("lvstory")),
                             [setv("lit", 0)], [setv("lit", 4)])]),
            if_else(gt(v("lit"), 0),
                    [costume(join(join(join(join("lights", v("place")), "_"), v("lit")), v("tw"))), goto(0, 0), show()],
                    [hide()]),
            wait(0.45)),
    comment="The Christmas lights of each place. Every 25% cleaner switches more of them on "
            "('clean level' 0-4), and they twinkle (costumes a / b).")
lights.costumes = costumes_for("Lights")
lights.sounds = []

# ------------------------------------------------------------- falling snow
snow = Target("Snow")
for n in ["clone?", "speed", "r"]:
    snow.var(n, 0)
snow.script(when_flag(), hide(), setv("clone?", 0), repeat(30, *make_clone_with()),
            comment="30 snowflake clones fall all the time. In a Blizzard they fall 3x faster and blow sideways.")
snow.script(
    when_clone(),
    setv("r", rand(1, 20)),
    if_else(lt(v("r"), 11), [costume("flake1"), setv("speed", div(rand(5, 9), 10))],
            [if_else(lt(v("r"), 18), [costume("flake2"), setv("speed", div(rand(9, 14), 10))],
                     [costume("flake3"), setv("speed", div(rand(13, 18), 10))])]),
    goto(rand(-240, 240), rand(-180, 180)), show(),
    forever(changey(sub(0, mul(v("speed"), add(1, mul(2, v("storm")))))),
            changex(add(mul(0.4, mathop("sin", mul(ypos(), 3))), mul(-2.5, v("storm")))),
            if_(lt(ypos(), -176), sety(178), setx(rand(-240, 240))),
            if_(lt(xpos(), -238), setx(238))))
snow.costumes = costumes_for("Snow")
snow.sounds = []

# ------------------------------------------------------------- Santa
santa = Target("Santa")
for n in ["clone?", "dir", "frame", "gifts", "gift n", "vy", "dropped", "fly y", "floor"]:
    santa.var(n, 0)


def santa_anim(base_y, wave=False):
    return [changev("frame", 1),
            costume(join("wave" if wave else "fly", add(1, mod(floor_(div(v("frame"), 4)), 4)))),
            sety(add(base_y, mul(4, mathop("sin", mul(v("frame"), 9)))))]


santa.script(when_flag(), hide(), setv("clone?", 0), rot_style("left-right"))
santa.script(when_recv("Volume"), set_volume(mul(v("sfx level"), 20)))
santa.script(
    when_recv("Update Screen"),
    if_else(eq(v("clone?"), 1), [delete_clone()],
            [hide(),
             if_(and_(is_screen("playing"), not_(or_(eq(v("mode"), "tutorial"), boss_level()))),
                 wait(7),
                 repeat_until(not_(is_screen("playing")),
                              wait_until(or_(and_(and_(running(), eq(v("result"), "")), eq(v("sky busy"), 0)),
                                             not_(is_screen("playing")))),
                              if_(is_screen("playing"),
                                  setv("sky busy", 1),
                                  setv("dir", sub(mul(rand(0, 1), 2), 1)), point(mul(90, v("dir"))),
                                  setv("fly y", SANTA_Y),
                                  goto(mul(-236, v("dir")), v("fly y")), show(), play("Sleigh Bells"),
                                  *say("santa", "happy"),
                                  setv("dropped", 0), setv("drop x", rand(v("bin min x"), v("bin max x"))),
                                  repeat_until(or_(gt(mul(xpos(), v("dir")), 235), not_(is_screen("playing"))),
                                               if_(running(), changex(mul(3.5, v("dir"))), *santa_anim(v("fly y")),
                                                   if_(and_(eq(v("dropped"), 0),
                                                            gt(mul(sub(xpos(), v("drop x")), v("dir")), 0)),
                                                       setv("dropped", 1), broadcast("Santa Drop")))),
                                  hide(), setv("sky busy", 0)),
                              wait(rand(14, 20))))]),
    comment="Every 14-20 seconds Santa flies over the town and drops a present: a power-up ornament. "
            "(Not in the boss level - the Junk Sleigh is up there, so ornaments fall from the sky.)")
santa.script(
    when_recv("Santa Deliver"),
    if_(eq(v("clone?"), 0),
        point(90), goto(-236, 56), show(), play("Sleigh Bells"), setv("gifts", 0), setv("floor", -132),
        repeat_until(gt(xpos(), 235),
                     changex(5), *santa_anim(56),
                     if_(and_(lt(v("gifts"), 4), gt(xpos(), add(-150, mul(100, v("gifts"))))),
                         changev("gifts", 1), setv("gift n", v("gifts")),
                         setv("clone?", 1), create_clone(), setv("clone?", 0))),
        hide()),
    comment="Level clear: Santa flies over the clean place and drops 4 presents for the families.")
santa.script(
    when_clone(),
    costume(join("gift", v("gift n"))), point(90), setv("vy", 0), show(), play("Gift"),
    repeat_until(lt(ypos(), v("floor")), changey(v("vy")), changev("vy", -0.45)),
    sety(v("floor")))
santa.script(
    when_recv("Story Page"),
    if_(eq(v("clone?"), 0),
        if_else(or_(and_(is_screen("story"), gt(v("story page"), 3)),
                    and_(is_screen("lvstory"), and_(eq(v("level"), 5), eq(v("story page"), 2)))),
                [if_(or_(eq(v("story page"), 4), is_screen("lvstory")), point(90), goto(-236, 105), show(),
                     play("Sleigh Bells"), glide(1.2, -95, 105)),
                 goto(-95, 105), point(90), show(),
                 repeat_until(not_(or_(is_screen("story"), is_screen("lvstory"))), *santa_anim(105, wave=True))],
                [if_else(and_(is_screen("ending"), eq(v("story page"), 2)),
                         [point(90), goto(-236, 60), show(), play("Sleigh Bells"), setv("gifts", 0), setv("floor", -50),
                          repeat_until(gt(xpos(), 235),
                                       changex(4), *santa_anim(60),
                                       if_(and_(lt(v("gifts"), 4), gt(xpos(), add(-130, mul(90, v("gifts"))))),
                                           changev("gifts", 1), setv("gift n", v("gifts")),
                                           setv("clone?", 1), create_clone(), setv("clone?", 0))),
                          hide()],
                         [if_else(and_(is_screen("ending"), gt(v("story page"), 2)),
                                  [point(-90), goto(110, 112), show(),
                                   repeat_until(not_(is_screen("ending")), *santa_anim(112, wave=True))],
                                  [hide()])])])),
    comment="In the story Santa arrives on page 4 and waves; in the ending he delivers presents.")
santa.costumes = costumes_for("Santa")
santa.sounds = [sound("Sleigh Bells"), sound("Gift")]

# ------------------------------------------------------------- the family
family = Target("Family")
family.var("pose", "stand")
family.var("t", 0)
family.var("look", "stand")
family.script(when_flag(), hide())
family.script(
    when_recv("Update Screen"),
    if_else(is_screen("menu"),
            [goto(165, -110), set_size(100), setv("pose", "wave"), show()],
            [if_else(scene(),
                     [goto(40, -34), set_size(100), show(), if_(and_(is_screen("lvstory"), eq(v("level"), 5)), hide())],
                     [if_else(is_screen("playing"),
                              [goto(60, -56), set_size(100), setv("pose", "wave"), hide(),
                               repeat_until(not_(is_screen("playing")),
                                            if_else(gt(v("clean level"), 1), [show()], [hide()]), wait(0.25))],
                              [hide()])])]),
    comment="Menu: the family waves. In a game they come outside and cheer once the place is 50% clean.")
family.script(when_recv("Story Page"),
              if_(is_screen("story"), setv("pose", item("story poses", v("story page")))),
              if_(is_screen("ending"), setv("pose", item("ending poses", v("story page")))),
              if_(is_screen("lvstory"), if_else(eq(v("story page"), 1), [setv("pose", "sad")], [setv("pose", "stand")])))
family.script(
    when_flag(),
    forever(changev("t", 1),
            if_else(eq(v("pose"), "wave"),
                    [if_else(lt(mod(v("t"), 60), 30),
                             [setv("look", join("wave", add(1, mod(floor_(div(v("t"), 6)), 2))))], [setv("look", "stand")])],
                    [setv("look", v("pose"))]),
            if_else(is_screen("playing"), [costume(join(v("look"), " small"))], [costume(v("look"))]),
            wait(0.05)),
    comment="The family waves on the menu and acts out the story (sad when the town is messy).")
family.script(when_clicked(), if_(is_screen("menu"), *say("family", "happy")))
family.costumes = costumes_for("Family")
family.sounds = []


# ------------------------------------------------------------- snowballs (Salju throws them at the Junk Sleigh)
snowball = Target("Snowball")
for n in ["clone?", "t"]:
    snowball.var(n, 0)
snowball.script(when_flag(), hide(), setv("clone?", 0))
snowball.script(
    when_recv("Throw Snowball"),
    if_(and_(eq(v("clone?"), 0), is_screen("playing")),
        goto(add(of("x position", "Salju"), 18), add(of("y position", "Salju"), 8)), *make_clone_with()),
    comment="3 right catches in a row while the Junk Sleigh is out: Salju throws a snowball.")
snowball.script(
    when_clone(),
    costume("ball"), show(), play("Throw"), setv("t", 0),
    repeat_until(or_(touching("Boss"), gt(v("t"), 80)),
                 if_(running(), point_towards("Boss"), move(10), changev("t", 1))),
    if_(touching("Boss"),
        setv("fx x", xpos()), setv("fx y", ypos()), broadcast("Sparkle"), broadcast("Sleigh Hit")),
    delete_clone(),
    comment="The snowball turns towards the Junk Sleigh every frame (homing) until it touches it.")
snowball.script(when_recv("Sleigh Hit"), if_(eq(v("clone?"), 0), play("Splat")))
snowball.script(when_recv("Update Screen"), if_(eq(v("clone?"), 1), delete_clone()))
snowball.costumes = costumes_for("Snowball")
snowball.sounds = [sound("Throw"), sound("Splat")]

SPRITES = [dirt, lights, storm, bird, fish, snow, family, salju, trash, sparkle, boss, santa, snowball, aura, binspr,
           bin2, ptag,
           bubble, touch, hud,
           hudlabel, hearts, minis[0], minis[1], minis[2], combo, status, cleanbar, bossbar, pausebtn, title, panel,
           mapnode, card, badgeicon, shop, volbar, coin, impact, stars, keybox, digit, cleanbadge, fact, tip,
           bannerspr, badgepop, flash, quiz, answer, cardinfo, button, music, lang, sfxspr]

# ---- Layer repair. In the Scratch editor you can drag any sprite on the stage, and dragging moves it to the
# front for good (it is saved in the project). So every time the screen changes, each sprite goes to the front
# in the order above: "layer 01" is the bottom, the last one is the top. Each message starts the next one,
# and Scratch runs them all in the same frame.
for _i, _t in enumerate(SPRITES, start=1):
    _next = [broadcast(f"layer {_i + 1:02d}")] if _i < len(SPRITES) else []
    _body = [front(), if_(eq(v("clone?"), 0), *_next)] if ("clone?" in _t.vars and _next) else [front(), *_next]
    if _t is dirt:   # the gloom clone always sits at the very back, under the litter
        _body = [if_else(eq(v("clone?"), 1), [back()], [front(), *_next])]
    _t.script(when_recv(f"layer {_i:02d}"), *_body,
              comment="Keeps the layers in order, even if a sprite was dragged in the editor "
                      "(see the 'layer' messages)." if _i == 1 else None)
stage.script(when_recv("Update Screen"), broadcast("layer 01"),
             comment="Puts every sprite back in its layer (layer 01 = bottom).")


def target_json(t, layer):
    blocks = serialise(t)
    d = {
        "isStage": t.is_stage,
        "name": t.name,
        "variables": {vid: [name, val] for name, (vid, val) in t.vars.items()},
        "lists": {lid: [name, vals] for name, (lid, vals) in t.lists.items()},
        "broadcasts": {},
        "blocks": blocks,
        "comments": t.comments,
        "currentCostume": 0,
        "costumes": t.costumes,
        "sounds": t.sounds,
        "volume": 100,
        "layerOrder": layer,
    }
    if t.is_stage:
        d.update({"tempo": 60, "videoTransparency": 50, "videoState": "on", "textToSpeechLanguage": None})
    else:
        d.update({"visible": False, "x": 0, "y": 0, "size": 100, "direction": 90, "draggable": False,
                  "rotationStyle": "don't rotate"})
        d.update(t.start)
    return d



# ---- Friendly variable names. The scripts above use short working names; these are the names you see in
# the editor ("for all sprites" variables and lists in Title Case, "this sprite only" variables in lowercase).
NICE_GLOBALS = {
    "screen": "Screen", "mode": "Mode", "level": "Level", "place": "Place", "score": "Score",
    "score 2": "Score P2", "lives": "Lives", "max lives": "Max Lives", "use hearts": "Hearts On",
    "difficulty": "Difficulty", "bin": "My Bin", "slot 1": "Mini Bin 1", "slot 2": "Mini Bin 2",
    "slot 3": "Mini Bin 3", "bin 2": "P2 Bin", "fall speed": "Fall Speed", "spawn delay": "Spawn Time",
    "wind": "Wind", "tip": "Tip", "music": "Music On", "best": "High Score", "new best?": "New High Score?",
    "base speed": "Start Speed", "speed ramp": "Speed Up", "base delay": "Start Spawn Time",
    "min delay": "Fastest Spawn", "bin speed": "Bin Speed", "hazard chance": "B3 Chance",
    "storms": "Blizzards On", "goal": "Goal", "has timer": "Timer On", "time left": "Time Left",
    "mobile": "Mobile?", "waiting for key": "Waiting For Key", "move style": "Move Style",
    "pad size": "Button Size", "pad spot": "Button Place", "swap spot": "Swap Button Place",
    "pad left": "Left Button Down", "pad right": "Right Button Down", "pad swap": "Swap Button Down",
    "drag dir": "Drag", "lang": "Language", "lang sfx": "Language Tag", "paused": "Paused",
    "combo": "Combo", "mult": "Multiplier", "combo 2": "Combo P2", "mult 2": "Multiplier P2",
    "slow timer": "Slow Timer", "magnet timer": "Magnet Timer", "shield": "Shield", "time scale": "Game Speed",
    "storm": "Blizzard", "storm timer": "Next Blizzard", "storm left": "Blizzard Left",
    "storm hurt": "Hurt In Blizzard", "storm won": "Blizzard Survived", "clean level": "Clean Level",
    "clean target": "Clean Goal", "fx x": "Effect X", "fx y": "Effect Y", "banner": "Banner", "badge": "Badge",
    "badge cooldown": "Badge Wait", "fact": "Fact", "sfx": "Sound", "card": "Card", "power": "Powerup",
    "power index": "Powerup Number", "total sorted": "Total Sorted", "b3 dodged": "B3 Dodged",
    "compost sorted": "Compost Sorted", "quiz right": "Quiz Right", "boss beaten": "Boss Beaten",
    "last time": "Last Time", "dt": "Frame Time", "result": "Result", "stars earned": "Stars Got",
    "coins": "Coins", "coins earned": "Coins Got", "boss health": "Boss HP", "boss angry": "Boss Angry",
    "quiz on": "Quiz Open", "quiz n": "Quiz Number", "quiz pick": "Quiz Answer", "skin": "Bin Skin",
    "hat": "Hat", "spark": "Sparkle Colour", "music level": "Music Volume", "sfx level": "SFX Volume",
    "salju says": "Salju Says", "salju mood": "Salju Face", "tut event": "Tutorial Step Done",
    "tut kind": "Tutorial Trash", "tut x": "Tutorial X", "tut catch": "Tutorial Catch",
    "tutorial done": "Tutorial Done", "bin min x": "Bin Left Edge", "bin max x": "Bin Right Edge",
    "tip time": "Tip Time", "story page": "Story Page", "drop x": "Drop X", "sky busy": "Sky Busy",
    "sleigh out": "Sleigh Flying", "track": "Song", "want": "Next Song",
    # lists
    "item keys": "Trash Names", "trash bins": "Trash Bins", "bin order": "Bin Order", "places": "Places",
    "story faces": "Story Faces", "ending faces": "Ending Faces", "story poses": "Story Poses",
    "ending poses": "Ending Poses", "best scores": "High Scores", "keybinds": "Keys", "key names": "Key Names",
    "pad lx": "Left Button X", "pad rx": "Right Button X", "pad y": "Button Y", "pad sx": "Swap Button X",
    "pad sy": "Swap Button Y", "lv speed": "Level Speed", "lv ramp": "Level Speed Up",
    "lv delay": "Level Spawn Time", "lv min delay": "Level Fastest Spawn", "lv wind": "Level Wind",
    "lv hazard": "Level B3 Chance", "lv storms": "Level Blizzards", "lv target": "Level Goal",
    "lv time": "Level Time", "stars": "Stars", "pedia": "Trash-o-pedia", "badges": "Badges",
    "power used": "Powerups Used", "quiz answers": "Quiz Answers", "skin names": "Skin Names",
    "skin price": "Skin Prices", "skin owned": "Skins Owned", "hat names": "Hat Names", "hat price": "Hat Prices",
    "hat owned": "Hats Owned", "spark names": "Sparkle Names", "spark price": "Sparkle Prices",
    "spark owned": "Sparkles Owned", "skin sfx": "Skin Tags",
}
NICE_LOCALS = {"d1": "distance 1", "d2": "distance 2", "m": "old multiplier", "tw": "twinkle", "vy": "y speed",
               "ndig": "digits", "idx": "my number", "index": "letter number", "r": "random", "t": "timer"}


def friendly_names(targets):
    import random
    rnd = random.Random(2512)
    soup = "!#%()*+,-./:;=?@[]^_`{|}~ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
    new_ids = {}

    def fresh(old):
        new_ids[old] = "".join(rnd.choice(soup) for _ in range(20))
        return new_ids[old]

    globals_new = set()
    for t in targets:
        names = NICE_GLOBALS if t["isStage"] else NICE_LOCALS
        for table in ("variables", "lists"):
            t[table] = {fresh(vid): [names.get(n, n), val] for vid, (n, val) in t[table].items()}
            if t["isStage"]:
                globals_new |= {n.lower() for n, _ in t[table].values()}
            else:
                clash = [n for n, _ in t[table].values() if n.lower() in globals_new]
                assert not clash, (t["name"], clash)

    def fix(x):
        if isinstance(x, list):
            if len(x) >= 3 and x[0] in (12, 13) and x[2] in new_ids:
                x[2] = new_ids[x[2]]
                x[1] = name_of[x[2]]
            for y in x:
                fix(y)
    name_of = {}
    for t in targets:
        for table in ("variables", "lists"):
            name_of.update({vid: n for vid, (n, _) in t[table].items()})
    for t in targets:
        for c in t["comments"].values():
            for o, n in NICE_GLOBALS.items():
                c["text"] = c["text"].replace(f"'{o}'", f"'{n}'")
        for b in t["blocks"].values():
            if not isinstance(b, dict):
                fix(b)
                continue
            for f in ("VARIABLE", "LIST"):
                if f in b["fields"] and b["fields"][f][1] in new_ids:
                    vid = new_ids[b["fields"][f][1]]
                    b["fields"][f] = [name_of[vid], vid]
            for inp in b["inputs"].values():
                fix(inp)


targets = [target_json(stage, 0)] + [target_json(t, i + 1) for i, t in enumerate(SPRITES)]
friendly_names(targets)
targets[0]["broadcasts"] = {bid: name for name, bid in BROADCASTS.items()}

project = {
    "targets": targets,
    "monitors": [],
    "extensions": [],
    "meta": {"semver": "3.0.0", "vm": "0.2.0", "agent": "Trash Rain builder (Python)"},
}

with zipfile.ZipFile(OUTFILE, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("project.json", json.dumps(project, separators=(",", ":")))
    for name, data in ASSETS.items():
        z.writestr(name, data)

nblocks = sum(len(t["blocks"]) for t in targets)
print(f"wrote {OUTFILE}: {len(targets) - 1} sprites, {nblocks} blocks, {len(ASSETS)} assets, "
      f"{os.path.getsize(OUTFILE) // 1024} KB")
