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


def costumes_for(sprite, only=None):
    out = []
    for c in MAN["costumes"][sprite]:
        if only and c["name"] not in only:
            continue
        md5, ext = add_asset(os.path.join(BUILD, c["file"]))
        out.append({"name": c["name"], "bitmapResolution": 2, "dataFormat": ext, "assetId": md5,
                    "md5ext": f"{md5}.{ext}", "rotationCenterX": c["cx"], "rotationCenterY": c["cy"]})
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
ITEMS = GEO["items"]                        # 1-12 normal trash, 13-15 B3 waste, 16-19 power-ups
N_CARDS = 15
N_BADGES = GEO["badges"]
STORM_EVERY = 30                            # seconds between trash storms
STORM_LENGTH = 6                            # seconds a storm lasts


def move(n): return Blk("motion_movesteps", {"STEPS": (NUM, n)})
def point(d): return Blk("motion_pointindirection", {"DIRECTION": (NUM, d)})
def next_costume(): return Blk("looks_nextcostume")
def stop_this(): return Blk("control_stop", fields={"STOP_OPTION": ("this script", None)},
                            mutation={"tagName": "mutation", "children": [], "hasnext": "false"})
def sound_effect(e, val): return Blk("sound_seteffectto", {"VALUE": (NUM, val)}, {"EFFECT": (e, None)})
def round_(x): return Blk("operator_round", {"NUM": (NUM, x)})


def L(name):
    """costume name in the chosen language ('lang sfx' is "" for English, "@id" for Bahasa Indonesia)"""
    return join(name, v("lang sfx"))


def sfx(name):
    return [setv("sfx", name), broadcast("Play SFX")]


def is_screen(name):
    return eq(v("screen"), name)


def go_screen(name):
    return [setv("screen", name), broadcast("Update Screen")]


def running():
    return eq(v("paused"), 0)


def make_clone_with(**local):
    out = [setv(k.replace("_", " "), val) for k, val in local.items()]
    return out + [setv("clone?", 1), create_clone(), setv("clone?", 0)]


# ------------------------------------------------------------- Stage
stage = Target("Stage", is_stage=True)
STAGE = stage
for name, val in [("screen", "menu"), ("score", 0), ("lives", 3), ("max lives", 3), ("difficulty", 1),
                  ("bin", "recycle"), ("slot 1", "reuse"), ("slot 2", "reduce"), ("fall speed", 2),
                  ("spawn delay", 1.5), ("wind", 0), ("tip", "soda"), ("music", 1), ("best", 0),
                  ("new best?", 0), ("base speed", 2), ("speed ramp", 0.003), ("base delay", 1.5),
                  ("min delay", 0.8), ("bin speed", 7), ("hazard chance", 6), ("mobile", 0),
                  ("waiting for key", 0), ("move style", 1), ("pad size", 2), ("pad spot", 1), ("swap spot", 1),
                  ("pad left", 0), ("pad right", 0), ("pad swap", 0), ("drag dir", 0),
                  ("lang", "en"), ("lang sfx", ""), ("paused", 0), ("combo", 0), ("mult", 1),
                  ("slow timer", 0), ("magnet timer", 0), ("shield", 0), ("time scale", 1),
                  ("storm", 0), ("storm timer", STORM_EVERY), ("storm left", 0), ("storm hurt", 0),
                  ("storm won", 0), ("beach level", 4), ("beach target", 0), ("fx x", 0), ("fx y", 0),
                  ("banner", "combo2"), ("badge", 1), ("badge cooldown", 0), ("fact", 1), ("sfx", "Click"),
                  ("card", 1), ("power", "slow"), ("power index", 1), ("total sorted", 0), ("b3 dodged", 0),
                  ("last time", 0), ("dt", 0)]:
    stage.var(name, val)
stage.list("item keys", [it["key"] for it in ITEMS])
stage.list("trash bins", [it["bin"] for it in ITEMS])
stage.list("best scores", [0, 0, 0])
stage.list("keybinds", GEO["default_keys"])       # 2 keys each: left, right, next bin, swap 1, swap 2, pause
stage.list("key names", GEO["key_names"])          # every key the CONTROLS screen can use
for lname, vals in GEO["pads"].items():           # where the touch buttons go (spot x size)
    stage.list(lname, [round(x, 1) for x in vals])
stage.list("pedia", [0] * N_CARDS)                # 1 = card unlocked in the Trash-o-pedia
stage.list("badges", [0] * N_BADGES)              # 1 = badge unlocked
stage.list("power used", [0, 0, 0, 0])            # slow, magnet, heart, shield ever collected

stage.script(
    when_flag(),
    setv("music", 1), setv("difficulty", 1), setv("paused", 0),
    if_else(eq(v("lang"), "id"), [setv("lang sfx", "@id")], [setv("lang sfx", "")]),
    backdrop("Beach 4"),
    *go_screen("menu"),
    forever(play_until("Music")),
    comment="Green flag: show the main menu and loop the 8-bit music forever.")
stage.script(
    when_flag(),
    forever(set_volume(mul(v("music"), sub(60, mul(v("paused"), 40))))),
    comment="Music on/off (M or the speaker button). Quieter while paused.")
stage.script(when_key("m"),
             if_(and_(eq(v("waiting for key"), 0), not_(list_has("keybinds", "m"))),
                 setv("music", sub(1, v("music")))),
             comment="M = music on/off (unless you gave M to a game action in CONTROLS).")
stage.script(when_recv("Update Screen"),
             if_(not_(or_(is_screen("playing"), is_screen("gameover"))), backdrop("Beach 4")),
             comment="Menus always show the clean beach.")
stage.script(when_recv("Toggle Pause"),
             if_(is_screen("playing"),
                 setv("paused", sub(1, v("paused"))), broadcast("Pause Changed"), *sfx("Pause")))
stage.script(
    when_recv("Power Up"),
    replace_item("power used", v("power index"), 1),
    if_(eq(v("power"), "slow"), setv("slow timer", 5), setv("banner", "slow")),
    if_(eq(v("power"), "magnet"), setv("magnet timer", 6), setv("banner", "magnet")),
    if_(eq(v("power"), "heart"),
        if_else(lt(v("lives"), v("max lives")),
                [changev("lives", 1), setv("banner", "heart")],
                [changev("score", 50), setv("banner", "heartfull")])),
    if_(eq(v("power"), "shield"), setv("shield", 1), setv("banner", "shield")),
    broadcast("Banner"), *sfx("Power Up"),
    comment="Power-ups: SLOW = 5 s slow motion, MAGNET = 6 s, HEART = +1 life, SHIELD = next mistake is free.")


def difficulty_setup(d, lives, speed, ramp, delay, mindelay, wind, binspeed, hazard):
    return if_(eq(v("difficulty"), d),
               setv("max lives", lives), setv("base speed", speed), setv("speed ramp", ramp),
               setv("base delay", delay), setv("min delay", mindelay), setv("wind", wind),
               setv("bin speed", binspeed), setv("hazard chance", hazard))


storm_logic = if_else(
    eq(v("storm"), 0),
    [changev("storm timer", sub(0, v("dt"))),
     if_(lt(v("storm timer"), 0),
         setv("storm", 1), setv("storm left", STORM_LENGTH), setv("storm hurt", 0),
         broadcast("Storm Start"), setv("banner", "storm"), broadcast("Banner"), *sfx("Storm Warning"))],
    [changev("storm left", sub(0, v("dt"))),
     if_(lt(v("storm left"), 0),
         setv("storm", 0), setv("storm timer", STORM_EVERY), broadcast("Storm End"),
         if_(eq(v("storm hurt"), 0),
             changev("score", mul(50, v("difficulty"))), setv("storm won", 1),
             setv("banner", join("stormend", v("difficulty"))), broadcast("Banner"), *sfx("Beach Up")))])
beach_logic = [
    setv("beach target", 0),
    if_(gt(v("score"), 99), setv("beach target", 1)),
    if_(gt(v("score"), 249), setv("beach target", 2)),
    if_(gt(v("score"), 449), setv("beach target", 3)),
    if_(gt(v("score"), 699), setv("beach target", 4)),
    if_(gt(v("beach target"), v("beach level")),
        setv("beach level", v("beach target")),
        backdrop(join("Beach ", v("beach level"))),
        setv("banner", join("beach", v("beach level"))), broadcast("Banner"), *sfx("Beach Up")),
]

stage.script(
    when_recv("Start Game"),
    setv("score", 0),
    difficulty_setup(1, 5, 1.5, 0.002, 2.0, 1.1, 0, 7, 6),
    difficulty_setup(2, 3, 2.2, 0.003, 1.5, 0.8, 0, 8, 9),
    difficulty_setup(3, 3, 3.0, 0.004, 1.1, 0.55, 2, 9, 12),
    setv("lives", v("max lives")),
    setv("bin", "recycle"), setv("slot 1", "reuse"), setv("slot 2", "reduce"),
    setv("fall speed", v("base speed")), setv("spawn delay", v("base delay")),
    setv("combo", 0), setv("mult", 1), setv("slow timer", 0), setv("magnet timer", 0), setv("shield", 0),
    setv("time scale", 1), setv("storm", 0), setv("storm timer", STORM_EVERY), setv("storm left", 0),
    setv("beach level", 0), setv("badge cooldown", 0), setv("paused", 0),
    backdrop("Beach 0"), setv("last time", timer()),
    *sfx("Start"),
    *go_screen("playing"),
    repeat_until(lt(v("lives"), 1),
                 setv("dt", sub(timer(), v("last time"))), setv("last time", timer()),
                 if_(gt(v("dt"), 0.2), setv("dt", 0.2)),
                 if_(running(),
                     setv("fall speed", add(v("base speed"), mul(v("score"), v("speed ramp")))),
                     setv("spawn delay", sub(v("base delay"), mul(v("score"), 0.002))),
                     if_(lt(v("spawn delay"), v("min delay")), setv("spawn delay", v("min delay"))),
                     if_else(gt(v("slow timer"), 0),
                             [changev("slow timer", sub(0, v("dt"))), setv("time scale", 0.5)],
                             [setv("time scale", 1)]),
                     if_(gt(v("magnet timer"), 0), changev("magnet timer", sub(0, v("dt")))),
                     storm_logic,
                     *beach_logic,
                     if_else(gt(v("badge cooldown"), 0), [changev("badge cooldown", sub(0, v("dt")))],
                             [call("check badges")])),
                 wait(0)),
    setv("screen", "gameover"), setv("paused", 0), setv("storm", 0),
    if_else(gt(v("score"), item("best scores", v("difficulty"))),
            [replace_item("best scores", v("difficulty"), v("score")), setv("new best?", 1), *sfx("New Best")],
            [setv("new best?", 0), *sfx("Game Over")]),
    setv("best", item("best scores", v("difficulty"))),
    setv("fact", rand(1, GEO["facts"])),
    broadcast("Update Screen"),
    repeat(N_BADGES, call("check badges")),
    comment="The game itself. Every frame (unless paused): speed up with the score, count down power-ups "
            "(timers are in seconds: 'dt' = time since the last frame), "
            "run the Trash Storm, clean the beach as the score grows and check for new badges. "
            "When all hearts are gone it saves the best score and shows GAME OVER.")

BADGE_RULES = [
    gt(v("total sorted"), 0),                                # 1 first catch
    gt(v("score"), 99),                                      # 2 100 club
    gt(v("score"), 499),                                     # 3 500 club
    gt(v("combo"), 19),                                      # 4 combo king
    eq(v("storm won"), 1),                                   # 5 storm chaser
    not_(list_has("power used", 0)),                         # 6 power player
    gt(v("b3 dodged"), 9),                                   # 7 B3 hero
    eq(v("beach level"), 4),                                 # 8 clean beach
    and_(eq(v("difficulty"), 3), gt(v("score"), 299)),       # 9 hard survivor
    not_(list_has("pedia", 0)),                              # 10 collector
]
stage.script(
    define("check badges"),
    *[if_(and_(eq(item("badges", i), 0), rule),
          replace_item("badges", i, 1), setv("badge", i), setv("badge cooldown", 2.5),
          broadcast("Badge Unlocked"), stop_this())
      for i, rule in enumerate(BADGE_RULES, start=1)],
    comment="Gives at most one new badge at a time (the game waits 2.5 s before checking again).")
stage.costumes = costumes_for("Stage")
stage.sounds = [sound("Music")]

# ------------------------------------------------------------- SFX (plays sounds for everyone)
sfxspr = Target("SFX")
sfxspr.script(when_recv("Play SFX"), play(v("sfx")),
              comment="Other sprites set 'sfx' to a sound name and broadcast Play SFX.")
sfxspr.script(when_recv("Click"), play("Click"))
sfxspr.costumes = costumes_for("SFX")
sfxspr.sounds = [sound(s) for s in ["Click", "Start", "Game Over", "New Best", "Power Up", "Shield Break", "Dodge",
                                    "Storm Warning", "Combo Up", "Beach Up", "Pause", "Locked", "Swap"]]

# ------------------------------------------------------------- Trash
trash = Target("Trash")
for n in ["clone?", "deco?", "kind", "key", "category", "fall", "phase", "checked?", "roll", "new mult", "pitch"]:
    trash.var(n, 0)


def spawn(deco):
    return [setv("deco?", deco), setv("clone?", 1), create_clone(), setv("clone?", 0)]


def fade_and_delete(dy):
    return [front(), repeat(12, changey(dy), change_effect("ghost", 8)), delete_clone()]


def hurt(sound_name, popup):
    return [setv("tip", v("key")), broadcast("Show Tip"), point(90), set_effect("brightness", 0),
            if_else(eq(v("shield"), 1),
                    [setv("shield", 0), setv("banner", "saved"), broadcast("Banner"), *sfx("Shield Break"),
                     costume(L("block"))],
                    [changev("lives", -1), setv("combo", 0), setv("mult", 1),
                     if_(eq(v("storm"), 1), setv("storm hurt", 1)),
                     broadcast("Ouch"), play(sound_name), costume(popup)])] + fade_and_delete(1)


def correct():
    return [changev("combo", 1), changev("total sorted", 1),
            setv("new mult", add(1, mathop("floor", div(v("combo"), 5)))),
            if_(gt(v("new mult"), 5), setv("new mult", 5)),
            if_(gt(v("new mult"), v("mult")),
                setv("mult", v("new mult")), setv("banner", join("combo", v("mult"))), broadcast("Banner"),
                *sfx("Combo Up")),
            changev("score", mul(10, v("mult"))),
            replace_item("pedia", v("kind"), 1),
            setv("fx x", xpos()), setv("fx y", ypos()), broadcast("Sparkle"), broadcast("Caught"),
            setv("pitch", mul(12, v("combo"))), if_(gt(v("pitch"), 240), setv("pitch", 240)),
            sound_effect("PITCH", v("pitch")), play("Correct"),
            costume(join("plus", mul(10, v("mult")))), point(90), set_effect("ghost", 0)] + fade_and_delete(2)


bin_x = of("x position", "Bin")
trash.script(when_flag(), hide(), setv("clone?", 0), rot_style("all around"), point(90))
trash.script(
    when_recv("Update Screen"),
    if_else(eq(v("clone?"), 0),
            [if_else(is_screen("playing"),
                     [wait(0.8),
                      repeat_until(not_(is_screen("playing")),
                                   wait_until(running()),
                                   setv("roll", rand(1, 100)),
                                   if_else(lt(v("roll"), 6), [setv("kind", rand(16, 19))],
                                           [if_else(lt(v("roll"), add(6, v("hazard chance"))),
                                                    [setv("kind", rand(13, 15))], [setv("kind", rand(1, 12))])]),
                                   spawn(0),
                                   wait(div(div(v("spawn delay"), v("time scale")), add(1, v("storm")))))],
                     [if_(not_(is_screen("gameover")),
                          forever(setv("kind", rand(1, 12)), spawn(1), wait(div(rand(6, 12), 10))))])],
            [if_else(eq(v("deco?"), 1), [if_(is_screen("playing"), delete_clone())], [delete_clone()])]),
    comment="The hidden Trash sprite is a spawner. In a game: about 5% power-ups, a few % B3 waste "
            "(more on harder levels), the rest normal trash; 2x faster during a Trash Storm. "
            "On the menus it drops see-through trash for decoration.")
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
            [if_else(and_(eq(v("difficulty"), 1), lt(v("kind"), 16)),
                     [costume(join(join(v("key"), " tag"), v("lang sfx")))], [costume(v("key"))]),
             goto(rand(-205, 205), SPAWN_Y),
             setv("fall", mul(v("fall speed"), div(rand(90, 110), 100))),
             if_(eq(v("category"), "power"), setv("fall", mul(v("fall"), 0.75))),
             setv("phase", rand(0, 359)), setv("checked?", 0), show(),
             repeat_until(
                 not_(is_screen("playing")),
                 if_(running(),
                     changey(sub(0, mul(v("fall"), v("time scale")))),
                     if_(gt(v("wind"), 0),
                         changex(mul(v("wind"), mathop("sin", add(v("phase"), mul(ypos(), 2)))))),
                     if_(and_(gt(v("magnet timer"), 0), lt(ypos(), 90)),
                         if_else(eq(v("category"), "b3"),
                                 [if_else(lt(xpos(), bin_x), [changex(-2.5)], [changex(2.5)])],
                                 [changex(mul(sub(bin_x, xpos()), 0.08))])),
                     if_(and_(gt(v("difficulty"), 1), not_(eq(v("category"), "power"))),
                         point(add(90, mul(7, mathop("sin", add(v("phase"), mul(ypos(), 4))))))),
                     if_(eq(v("category"), "b3"),
                         set_effect("brightness", mul(30, mod(round_(mul(timer(), 5)), 2)))),
                     if_(and_(eq(v("checked?"), 0), lt(ypos(), CATCH_Y)),
                         setv("checked?", 1),
                         if_(lt(mathop("abs", sub(xpos(), bin_x)), CATCH_W),
                             if_else(eq(v("category"), "power"),
                                     [setv("power", v("key")), setv("power index", sub(v("kind"), 15)),
                                      broadcast("Power Up"), setv("fx x", xpos()), setv("fx y", ypos()),
                                      broadcast("Sparkle"), delete_clone()],
                                     [if_else(eq(v("category"), "b3"),
                                              [replace_item("pedia", v("kind"), 1)] + hurt("B3 Alarm", "wrong"),
                                              [if_else(eq(v("category"), v("bin")), correct(),
                                                       hurt("Wrong", "wrong"))])]))),
                     if_(lt(ypos(), GROUND_Y),
                         if_else(eq(v("category"), "power"),
                                 [delete_clone()],
                                 [if_else(eq(v("category"), "b3"),
                                          [replace_item("pedia", v("kind"), 1), changev("b3 dodged", 1),
                                           changev("score", 5), *sfx("Dodge"), point(90),
                                           set_effect("brightness", 0), costume(L("safe"))] + fade_and_delete(1),
                                          hurt("Miss", L("miss")))]))))]),
    comment="One piece of falling trash. Right bin: combo + points. Wrong bin, B3 waste in a bin or trash "
            "on the ground: lose a heart (unless you have a SHIELD). B3 waste that reaches the ground = +5. "
            "Power-ups: catch them with any bin.")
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
        repeat(8, point(rand(0, 359)), costume(join("star", rand(1, 2))),
               setv("clone?", 1), create_clone(), setv("clone?", 0))),
    comment="Little stars that fly out when you sort something right.")
sparkle.script(when_clone(), front(), show(),
               repeat(10, move(4), change_effect("ghost", 10)), delete_clone())
sparkle.costumes = costumes_for("Sparkle")
sparkle.sounds = []

# ------------------------------------------------------------- Bin
binspr = Target("Bin")
binspr.var("temp", "")
for n in ["held next", "held 1", "held 2", "held pause", "squash"]:
    binspr.var(n, 0)


def bound(slot):
    """is the key stored in 'keybinds' item <slot> pressed?"""
    return key(item("keybinds", slot))


def tap_action(a, b, held, message):
    return if_else(or_(bound(a), bound(b)),
                   [if_(eq(v(held), 0), broadcast(message)), setv(held, 1)],
                   [setv(held, 0)])


def swap_script(slot):
    return [when_recv(f"Swap {slot}"),
            if_(running(),
                setv("temp", v("bin")), setv("bin", v(f"slot {slot}")), setv(f"slot {slot}", v("temp")),
                *sfx("Swap"), set_size(85), repeat(5, change_size(3)))]


binspr.script(when_flag(), hide(), rot_style("don't rotate"))
binspr.script(
    when_recv("Update Screen"),
    if_else(is_screen("playing"),
            [costume(L(v("bin"))), set_size(100), goto(0, BIN_Y), show(), setv("squash", 0),
             setv("held next", 1), setv("held 1", 1), setv("held 2", 1), setv("held pause", 1),
             repeat_until(not_(is_screen("playing")),
                          tap_action(11, 12, "held pause", "Toggle Pause"),
                          if_(running(),
                              if_(or_(or_(bound(1), bound(2)), or_(eq(v("pad left"), 1), eq(v("drag dir"), -1))),
                                  changex(sub(0, v("bin speed")))),
                              if_(or_(or_(bound(3), bound(4)), or_(eq(v("pad right"), 1), eq(v("drag dir"), 1))),
                                  changex(v("bin speed"))),
                              if_(lt(xpos(), -196), setx(-196)),
                              if_(gt(xpos(), 196), setx(196)),
                              tap_action(5, 6, "held next", "Swap Next"),
                              tap_action(7, 8, "held 1", "Swap 1"),
                              tap_action(9, 10, "held 2", "Swap 2")),
                          if_else(gt(v("squash"), 0),
                                  [changev("squash", -1), costume(L(join(v("bin"), " squash")))],
                                  [costume(L(v("bin")))]))],
            [hide()]),
    comment="The player's bin. The keys come from the 'keybinds' list (CONTROLS screen): items 1-2 left, "
            "3-4 right, 5-6 next bin, 7-8 swap mini 1, 9-10 swap mini 2, 11-12 pause. On MOBILE the touch "
            "buttons set 'pad left' / 'pad right' / 'drag dir'.")
binspr.script(*swap_script(1), comment="Swap: the main bin and mini bin 1 trade places.")
binspr.script(*swap_script(2), comment="Swap: the main bin and mini bin 2 trade places.")
binspr.script(
    when_recv("Swap Next"),
    if_(running(),
        setv("temp", v("bin")), setv("bin", v("slot 1")), setv("slot 1", v("slot 2")), setv("slot 2", v("temp")),
        *sfx("Swap"), set_size(85), repeat(5, change_size(3))),
    comment="Next bin: mini bin 1 becomes the main bin, mini bin 2 moves to slot 1, and the old main bin "
            "goes to slot 2.")
binspr.script(when_recv("Caught"), setv("squash", 4), comment="Squash a little when trash lands in the bin.")
binspr.costumes = costumes_for("Bin")
binspr.sounds = []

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
    comment="Shows a bubble around the bin while you have a SHIELD, or a pink ring while the MAGNET works.")
aura.costumes = costumes_for("Aura")
aura.sounds = []

# ------------------------------------------------------------- Mini bins
minis = []
for slot in (1, 2):
    t = Target(f"Mini Bin {slot}")
    x, y = GEO[f"slot{slot}_xy"]
    t.script(when_flag(), hide())
    t.script(
        when_recv("Update Screen"),
        if_else(is_screen("playing"),
                [goto(round(x), round(y)), set_size(100), show(),
                 repeat_until(not_(is_screen("playing")), costume(L(v(f"slot {slot}"))))],
                [if_(not_(is_screen("gameover")), hide())]),
        comment=f"Small picture of the bin waiting in slot {slot}. Click / tap it to swap.")
    t.script(when_clicked(), if_(and_(is_screen("playing"), running()), broadcast(f"Swap {slot}")))
    for m in (f"Swap {slot}", "Swap Next"):
        t.script(when_recv(m), set_effect("brightness", 40), repeat(5, change_effect("brightness", -8)))
    t.costumes = costumes_for(f"Mini Bin {slot}")
    t.sounds = []
    minis.append(t)

# ------------------------------------------------------------- HUD
hud = Target("HUD")
SX1, SX2, SY1, SY2 = GEO["swap_pad"]
hud.script(when_flag(), hide(), goto(0, 0))
hud.script(
    when_recv("Update Screen"),
    if_else(is_screen("playing"),
            [if_else(eq(v("mobile"), 1),
                     [costume(L(join(join("hud", v("difficulty")), "m")))],
                     [costume(L(join(join("hud", v("difficulty")), "p")))]),
             goto(0, 0), show()],
            [if_(not_(is_screen("gameover")), hide())]),
    comment="Top bar: score, hearts and the mini bins. PC shows key hints, MOBILE shows a big SWAP button.")
hud.script(
    when_clicked(),
    if_(and_(and_(is_screen("playing"), running()),
             and_(and_(gt(mouse_x(), SX1), lt(mouse_x(), SX2)), and_(gt(mouse_y(), SY1), lt(mouse_y(), SY2)))),
        broadcast("Swap Next")),
    comment="Tapping the SWAP button in the top bar changes to the next bin.")
hud.script(when_recv("Ouch"), repeat(2, changex(3), wait(0.03), changex(-6), wait(0.03), changex(3)), goto(0, 0),
           comment="Shake when you make a mistake.")
hud.costumes = costumes_for("HUD")
hud.sounds = []

# ------------------------------------------------------------- Hearts
hearts = Target("Hearts")


def heart_costume():
    return if_else(lt(v("lives"), 1),
                   [costume(join("h0of", v("max lives")))],
                   [costume(join(join("h", v("lives")), join("of", v("max lives"))))])


hx, hy = GEO["hearts_xy"]
hearts.script(when_flag(), hide())
hearts.script(
    when_recv("Update Screen"),
    if_else(is_screen("playing"),
            [goto(round(hx), round(hy)), show(),
             repeat_until(not_(is_screen("playing")), heart_costume())],
            [if_else(is_screen("gameover"), [heart_costume()], [hide()])]))
hearts.script(when_recv("Ouch"),
              repeat(2, changex(4), wait(0.03), changex(-8), wait(0.03), changex(4)),
              goto(round(hx), round(hy)))
hearts.costumes = costumes_for("Hearts")
hearts.sounds = []

# ------------------------------------------------------------- Combo label
combo = Target("Combo")
cx, cy = GEO["combo_xy"]
combo.script(when_flag(), hide())
combo.script(
    when_recv("Update Screen"),
    if_else(is_screen("playing"),
            [goto(round(cx), round(cy)),
             repeat_until(not_(is_screen("playing")),
                          if_else(gt(v("mult"), 1), [costume(L(join("combo", v("mult")))), show()], [hide()]))],
            [hide()]),
    comment="Shows COMBO x2 ... x5 under the hearts.")
combo.costumes = costumes_for("Combo")
combo.sounds = []

# ------------------------------------------------------------- Status icons (active power-ups)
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

# ------------------------------------------------------------- Pause button
pausebtn = Target("Pause Btn")
pausebtn.var("look", "pause")
px, py = GEO["pause_xy"]
pausebtn.script(when_flag(), hide())
pausebtn.script(
    when_recv("Update Screen"),
    if_else(is_screen("playing"),
            [goto(px, py), show(),
             repeat_until(not_(is_screen("playing")),
                          if_else(eq(v("paused"), 1), [setv("look", "play")], [setv("look", "pause")]),
                          if_else(touching_mouse(), [costume(join(v("look"), "_hover"))], [costume(v("look"))]))],
            [hide()]),
    comment="II button in the top bar (works with a mouse or a finger).")
pausebtn.script(when_clicked(), broadcast("Toggle Pause"))
pausebtn.costumes = costumes_for("Pause Btn")
pausebtn.sounds = []

# ------------------------------------------------------------- Title
title = Target("Title")
title.script(when_flag(), hide())
title.script(
    when_recv("Update Screen"),
    if_else(is_screen("menu"),
            [costume(L("logo")), goto(0, 118), show(),
             repeat_until(not_(is_screen("menu")), sety(add(118, mul(4, mathop("sin", mul(timer(), 180))))))],
            [if_else(or_(is_screen("difficulty"), is_screen("device")),
                     [if_else(is_screen("device"), [costume(L("device"))], [costume(L("difficulty"))]),
                      goto(0, 140), show()],
                     [hide()])]))
title.costumes = costumes_for("Title")
title.start = {"visible": True, "x": 0, "y": 118}
title.sounds = []

# ------------------------------------------------------------- Panel
panel = Target("Panel")
PANELS = [("howto", "howto", 18), ("howto2", "howto2", 18), ("controls pc", "controls_pc", 18),
          ("controls mobile", "controls_mobile", 18), ("pedia", "pedia", 18), ("badges", "badges", 18),
          ("credits", "credits", 35)]
panel_logic = [hide()]
for scr, cos, y in PANELS:
    panel_logic = [if_else(is_screen(scr), [costume(L(cos)), goto(0, y), show()], panel_logic)]
panel_logic = [if_else(is_screen("gameover"),
                       [if_else(eq(v("new best?"), 1),
                                [costume(L(join(join("gameover", v("difficulty")), "best")))],
                                [costume(L(join("gameover", v("difficulty"))))]),
                        goto(0, GEO["go_y"]), show()],
                       panel_logic)]
panel.script(when_flag(), hide())
panel.script(when_recv("Update Screen"), *panel_logic,
             comment="Big boards: How To Play (2 pages), Controls, Collection, Credits and Game Over.")
panel.script(when_recv("Pause Changed"),
             if_(is_screen("playing"),
                 if_else(eq(v("paused"), 1), [costume(L("paused")), goto(0, 18), show()], [hide()])),
             comment="The PAUSED board.")
panel.costumes = costumes_for("Panel")
panel.sounds = []

# ------------------------------------------------------------- Trash-o-pedia cards
card = Target("Card")
for n in ["clone?", "idx", "look"]:
    card.var(n, 0)
card.script(when_flag(), hide(), setv("clone?", 0))
card.script(
    when_recv("Update Screen"),
    if_else(eq(v("clone?"), 1),
            [delete_clone()],
            [if_(is_screen("pedia"),
                 *[blk for i, (x, y) in enumerate(GEO["card_xy"], start=1)
                   for blk in [goto(round(x), round(y))] + make_clone_with(idx=i)])]),
    comment="The Trash-o-pedia: one card per kind of trash. A card unlocks the first time you sort it right "
            "(B3 cards unlock when you meet them).")
card.script(
    when_clone(),
    show(),
    forever(if_else(eq(item("pedia", v("idx")), 1), [setv("look", join("card", v("idx")))], [setv("look", "locked")]),
            if_else(touching_mouse(), [costume(join(v("look"), "_hover"))], [costume(v("look"))])))
card.script(
    when_clicked(),
    if_(eq(v("clone?"), 1),
        if_else(eq(item("pedia", v("idx")), 1),
                [setv("card", v("idx")), broadcast("Show Card"), broadcast("Click")],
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

# ------------------------------------------------------------- Badge icons
badgeicon = Target("Badge Icon")
badgeicon.var("clone?", 0)
badgeicon.var("idx", 0)
badgeicon.script(when_flag(), hide(), setv("clone?", 0))
badgeicon.script(
    when_recv("Update Screen"),
    if_else(eq(v("clone?"), 1),
            [delete_clone()],
            [if_(is_screen("badges"),
                 *[blk for i, (x, y) in enumerate(GEO["badge_icon_xy"], start=1)
                   for blk in [goto(round(x), round(y))] + make_clone_with(idx=i)])]))
badgeicon.script(when_clone(),
                 if_else(eq(item("badges", v("idx")), 1), [costume(join("badge", v("idx")))],
                         [costume("badge_locked")]),
                 show())
badgeicon.costumes = costumes_for("Badge Icon")
badgeicon.sounds = []

# ------------------------------------------------------------- Digit
digit = Target("Digit")
for n in ["clone?", "position", "shows", "value", "index"]:
    digit.var(n, 0)


def digit_row(kind, positions):
    x0, y0 = positions[0]
    step = positions[1][0] - positions[0][0]
    return [setv("shows", kind), setv("position", 1), goto(round(x0), round(y0)),
            repeat(5, setv("clone?", 1), create_clone(), setv("clone?", 0),
                   changev("position", 1), changex(step))]


digit.script(when_flag(), hide(), setv("clone?", 0))
digit.script(
    when_recv("Update Screen"),
    if_else(eq(v("clone?"), 1),
            [delete_clone()],
            [if_(or_(is_screen("playing"), is_screen("gameover")), digit_row(1, GEO["score_digits"])),
             if_(is_screen("gameover"),
                 digit_row(1, GEO["go_score_digits"]) + digit_row(2, GEO["go_best_digits"]))]),
    comment="Pixel-font numbers. Each clone shows one digit of the score (or best score).")
digit.script(
    when_clone(),
    show(),
    forever(
        if_else(eq(v("shows"), 1), [setv("value", v("score"))], [setv("value", v("best"))]),
        setv("index", sub(v("position"), sub(5, length(v("value"))))),
        if_else(lt(v("index"), 1), [costume("d0")], [costume(join("d", letter(v("index"), v("value"))))])))
digit.costumes = costumes_for("Digit")
digit.sounds = []

# ------------------------------------------------------------- Game over extras
beachbadge = Target("Beach Badge")
bbx, bby = GEO["beach_badge_xy"]
beachbadge.script(when_flag(), hide())
beachbadge.script(when_recv("Update Screen"),
                  if_else(is_screen("gameover"),
                          [costume(L(join("beach", v("beach level")))), goto(bbx, round(bby)), show()], [hide()]),
                  comment="How clean you made the beach.")
beachbadge.costumes = costumes_for("Beach Badge")
beachbadge.sounds = []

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
    costume(L(join("tip ", v("tip")))), goto(0, 48), set_effect("ghost", 0), show(),
    wait(1.8), repeat(10, change_effect("ghost", 10)), hide(),
    comment="When you make a mistake this tells you where that trash really goes.")
tip.script(when_recv("Update Screen"), if_(not_(is_screen("playing")), hide()))
tip.costumes = costumes_for("Tip")
tip.sounds = []

bannerspr = Target("Banner")
bannerspr.script(when_flag(), hide())
bannerspr.script(
    when_recv("Banner"),
    costume(L(v("banner"))), goto(0, -8), set_size(60), set_effect("ghost", 0), show(),
    repeat(4, change_size(10)), wait(1.1), repeat(8, change_effect("ghost", 12.5)), hide(),
    comment="Big messages: COMBO, TRASH STORM, BEACH CLEAN, power-ups ... ('banner' = costume name).")
bannerspr.script(when_recv("Update Screen"), hide())
bannerspr.costumes = costumes_for("Banner")
bannerspr.sounds = []

badgepop = Target("Badge Pop")
badgepop.script(when_flag(), hide())
badgepop.script(
    when_recv("Badge Unlocked"),
    costume(L(join("pop", v("badge")))), goto(0, 96), set_effect("ghost", 100), show(), play("Badge"),
    repeat(5, change_effect("ghost", -20)), wait(2.2), repeat(5, change_effect("ghost", 20)), hide(),
    comment="'BADGE UNLOCKED!' message.")
badgepop.costumes = costumes_for("Badge Pop")
badgepop.sounds = [sound("Badge")]

flash = Target("Flash")
flash.script(when_flag(), hide())
flash.script(when_recv("Ouch"), goto(0, 0), set_effect("ghost", 50), show(),
             repeat(6, change_effect("ghost", 8.4)), hide(), comment="Red flash when you lose a heart.")
flash.costumes = costumes_for("Flash")
flash.sounds = []

# ------------------------------------------------------------- Storm overlay
storm = Target("Storm")
storm.script(when_flag(), hide())
storm.script(
    when_recv("Storm Start"),
    goto(0, 0), show(), play("Thunder"),
    repeat_until(or_(eq(v("storm"), 0), not_(is_screen("playing"))),
                 if_(running(), next_costume()), wait(0.1)),
    hide(),
    comment="Dark sky and rain during a Trash Storm.")
storm.script(when_recv("Update Screen"), hide())
storm.costumes = costumes_for("Storm")
storm.sounds = [sound("Thunder")]

# ------------------------------------------------------------- Birds and fish (clean beach life)
critters = []


def nature_allowed(min_level):
    return or_(not_(or_(is_screen("playing"), is_screen("gameover"))),
               and_(is_screen("playing"), and_(running(), gt(v("beach level"), min_level - 1))))


bird = Target("Bird")
for n in ["clone?", "dir"]:
    bird.var(n, 0)
bird.script(when_flag(), hide(), setv("clone?", 0), rot_style("left-right"))
bird.script(
    when_recv("Update Screen"),
    if_else(eq(v("clone?"), 1),
            [delete_clone()],
            [forever(wait(rand(2, 5)),
                     if_(nature_allowed(2),
                         setv("dir", sub(mul(rand(0, 1), 2), 1)),
                         *make_clone_with()))]),
    comment="Birds come back when the beach is 50% clean (and always on the menus).")
bird.script(
    when_clone(),
    goto(mul(-250, v("dir")), rand(30, 110)), point(mul(90, v("dir"))), show(),
    repeat(330, if_(running(), changex(mul(1.6, v("dir")))),
           if_else(eq(mod(round_(mul(timer(), 6)), 2), 0), [costume("bird1")], [costume("bird2")])),
    delete_clone())
bird.costumes = costumes_for("Bird")
bird.sounds = []

fish = Target("Fish")
for n in ["clone?", "dir", "vy"]:
    fish.var(n, 0)
fish.script(when_flag(), hide(), setv("clone?", 0), rot_style("left-right"))
fish.script(
    when_recv("Update Screen"),
    if_else(eq(v("clone?"), 1),
            [delete_clone()],
            [forever(wait(rand(3, 7)),
                     if_(nature_allowed(4),
                         setv("dir", sub(mul(rand(0, 1), 2), 1)),
                         *make_clone_with()))]),
    comment="Fish jump out of the sea when the beach is 100% clean (and on the menus).")
fish.script(
    when_clone(),
    goto(rand(-200, 200), -48), point(mul(90, v("dir"))), setv("vy", div(rand(55, 75), 10)), show(),
    repeat_until(and_(lt(ypos(), -47), lt(v("vy"), 0)),
                 if_(running(), changey(v("vy")), changex(mul(1.2, v("dir"))), changev("vy", -0.45))),
    delete_clone())
fish.costumes = costumes_for("Fish")
fish.sounds = []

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


button.script(when_flag(), hide(), setv("clone?", 0), setv("button id", ""))
button.script(
    when_recv("Update Screen"),
    if_else(eq(v("clone?"), 1),
            [delete_clone()],
            [if_(is_screen("menu"), make_btn("play", 0, 34), make_btn("howto", 0, -10),
                 make_btn("collection", 0, -54), make_btn("controls", 0, -98), make_btn("credits", 0, -142)),
             if_(is_screen("device"), make_btn("pc", 0, 62), make_btn("mobile", 0, -8), make_btn("back", 0, -125)),
             if_(is_screen("difficulty"), make_btn("easy", 0, 72), make_btn("medium", 0, 10),
                 make_btn("hard", 0, -52), make_btn("back", 0, -125)),
             if_(is_screen("howto"), make_btn("back", -70, -156), make_btn("page2", 110, -156)),
             if_(is_screen("howto2"), make_btn("back", -70, -156), make_btn("page1", 110, -156)),
             if_(is_screen("credits"), make_btn("back", 0, -118)),
             if_(or_(is_screen("controls pc"), is_screen("controls mobile")),
                 make_btn("tab_pc", -80, 110), make_btn("tab_mobile", 80, 110),
                 make_btn("reset", 0, -110), make_btn("back", 0, -156)),
             if_(is_screen("controls mobile"),
                 make_btn("opt1", 100, 66), make_btn("opt2", 100, 32), make_btn("opt3", 100, -2),
                 make_btn("opt4", 100, -36)),
             if_(or_(is_screen("pedia"), is_screen("badges")),
                 make_btn("tab_pedia", -95, 110), make_btn("tab_badges", 95, 110), make_btn("back", 0, -156)),
             if_(is_screen("gameover"), make_btn("retry", -105, -84), make_btn("menu", 105, -84))]),
    comment="Every button is a clone of this sprite. 'button id' tells each clone which button it is.")
button.script(
    when_recv("Pause Changed"),
    if_else(eq(v("clone?"), 1),
            [if_(or_(or_(eq(v("button id"), "resume"), eq(v("button id"), "restart")), eq(v("button id"), "quit")),
                 delete_clone())],
            [if_(and_(is_screen("playing"), eq(v("paused"), 1)),
                 make_btn("resume", 0, 40), make_btn("restart", 0, -6), make_btn("quit", 0, -52))]),
    comment="Buttons on the PAUSED board.")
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
            if_else(touching_mouse(),
                    [costume(L(join(v("look"), "_hover")))],
                    [costume(L(v("look")))])),
    comment="Tabs light up on their own screen; the MOBILE option buttons show the current choice; "
            "everything uses the chosen language.")
button.script(
    when_clicked(),
    broadcast("Click"),
    on_btn("play", *go_screen("device")),
    on_btn("pc", setv("mobile", 0), *go_screen("difficulty")),
    on_btn("mobile", setv("mobile", 1), *go_screen("difficulty")),
    on_btn("howto", *go_screen("howto")),
    on_btn("page2", *go_screen("howto2")),
    on_btn("page1", *go_screen("howto")),
    on_btn("collection", *go_screen("pedia")),
    on_btn("tab_pedia", *go_screen("pedia")),
    on_btn("tab_badges", *go_screen("badges")),
    on_btn("credits", *go_screen("credits")),
    on_btn("back", if_else(is_screen("difficulty"), go_screen("device"), go_screen("menu"))),
    on_btn("menu", *go_screen("menu")),
    on_btn("easy", setv("difficulty", 1), broadcast("Start Game")),
    on_btn("medium", setv("difficulty", 2), broadcast("Start Game")),
    on_btn("hard", setv("difficulty", 3), broadcast("Start Game")),
    on_btn("retry", broadcast("Start Game")),
    on_btn("resume", setv("paused", 0), broadcast("Pause Changed")),
    on_btn("restart", setv("paused", 0), broadcast("Pause Changed"), broadcast("Start Game")),
    on_btn("quit", setv("paused", 0), broadcast("Pause Changed"), *go_screen("menu")),
    on_btn("controls", *go_screen("controls pc")),
    on_btn("tab_pc", *go_screen("controls pc")),
    on_btn("tab_mobile", *go_screen("controls mobile")),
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
music.script(when_recv("Update Screen"), if_else(is_screen("playing"), [hide()], [show()]))
music.script(when_clicked(), setv("music", sub(1, v("music"))), broadcast("Click"),
             comment="Turns the music on / off.")
music.costumes = costumes_for("Music")
music.sounds = []

lang = Target("Lang")
lang.script(when_flag(), goto(-206, -155), hide())
lang.script(when_recv("Update Screen"),
            if_else(is_screen("playing"), [hide()], [costume(v("lang")), show()]))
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
             if_(and_(is_screen("playing"), eq(v("mobile"), 1)),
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
    comment="MOBILE only. Makes the touch buttons (as clones) where CONTROLS says: 'pad spot' and "
            "'pad size' pick a position from the pad lists. 'move style' 1 = arrows + drag, 2 = arrows, "
            "3 = drag. Drag: keep your finger on the sky/grass and the bin slides to it.")
touch.script(
    when_clone(),
    show(),
    forever(if_else(and_(mouse_down(), touching_mouse()), [setv("pressed", 1)], [setv("pressed", 0)]),
            if_(eq(v("kind"), "left"), setv("pad left", v("pressed"))),
            if_(eq(v("kind"), "right"), setv("pad right", v("pressed"))),
            if_(eq(v("kind"), "swap"), setv("pad swap", v("pressed"))),
            setv("look", join(v("kind"), v("pad size"))),
            if_(eq(v("pressed"), 1), setv("look", join(v("look"), "_on"))),
            if_else(eq(v("kind"), "swap"), [costume(L(v("look")))], [costume(v("look"))])))
touch.script(when_clicked(),
             if_(and_(and_(eq(v("clone?"), 1), eq(v("kind"), "swap")), running()), broadcast("Swap Next")))
touch.costumes = costumes_for("Touch Controls")
touch.sounds = []

# ------------------------------------------------------------- Key Box (CONTROLS screen + key hints)
keybox = Target("Key Box")
for n in ["clone?", "slot", "kind", "look", "found", "i", "j", "old", "wait time"]:
    keybox.var(n, 0)

keybox.script(when_flag(), hide(), setv("clone?", 0), setv("waiting for key", 0))
keybox.script(
    when_recv("Update Screen"),
    if_else(eq(v("clone?"), 1),
            [delete_clone()],
            [setv("waiting for key", 0),
             if_(is_screen("controls pc"),
                 setv("slot", 1),
                 repeat(12,
                        setv("kind", "box"),
                        goto(add(40, mul(100, mod(sub(v("slot"), 1), 2))),
                             sub(66, mul(26, mathop("floor", div(sub(v("slot"), 1), 2))))),
                        setv("clone?", 1), create_clone(), setv("clone?", 0),
                        changev("slot", 1))),
             if_(and_(or_(is_screen("playing"), is_screen("gameover")), eq(v("mobile"), 0)),
                 *[blk for slot, (x, y) in GEO["hud_keys"].items()
                   for blk in [setv("slot", int(slot)), goto(round(x), round(y))] + make_clone_with(kind="hud")])]),
    comment="CONTROLS screen: one clickable box per key slot (2 per action). In a PC game it also shows "
            "the current keys in the top bar.")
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
                [setv("waiting for key", v("slot")), broadcast("Capture Key")])),
    comment="Click a box: it says PRESS KEY. Click it again to cancel.")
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
        setv("waiting for key", 0)),
    comment="Waits (up to 8 seconds) for you to press a key, then saves it.")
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
# bottom layer first
SPRITES = [storm, bird, fish, trash, sparkle, binspr, aura, touch, hud, hearts, minis[0], minis[1], combo, status,
           pausebtn, title, panel, card, badgeicon, keybox, digit, beachbadge, fact, tip, bannerspr, badgepop, flash,
           cardinfo, button, music, lang, sfxspr]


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
        d.update({"tempo": 60, "videoTransparency": 50, "videoState": "on", "textToSpeechLanguage": None,
                  "currentCostume": 4})
    else:
        d.update({"visible": False, "x": 0, "y": 0, "size": 100, "direction": 90, "draggable": False,
                  "rotationStyle": "don't rotate"})
        d.update(t.start)
    return d


targets = [target_json(stage, 0)] + [target_json(t, i + 1) for i, t in enumerate(SPRITES)]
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
